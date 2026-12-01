"""Automatic CortexDB index, against a fake stdio MCP server in disposable homes."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from scripts.arca_cli import core, integrations as optional, memory
from scripts.arca_cli.cli import main


SOURCE = Path(__file__).resolve().parents[1]
FAKE_SERVER = f"""#!{sys.executable}
import json, os, sys
mode = os.environ.get("FAKE_CORTEX_MODE", "ok")
if mode == "exit":
    sys.exit(3)
log = os.environ["CORTEXDB_PATH"] + ".calls"
os.makedirs(os.path.dirname(log), exist_ok=True)
open(os.environ["CORTEXDB_PATH"], "a").close()

def search(arguments):
    stored = {{}}
    if os.path.exists(log):
        for entry in map(json.loads, open(log, encoding="utf-8")):
            if entry["tool"] == "memory_save":
                stored[entry["arguments"]["memory_id"]] = entry["arguments"]
    bucket = arguments.get("namespace", "default")
    terms = [t.lower() for t in arguments.get("keywords") or arguments["query"].split()]
    hits = []
    for item in stored.values():
        if item.get("namespace", "default") == bucket and any(t in item["content"].lower() for t in terms):
            hits.append({{"score": 0.5, "memory": {{"id": item["memory_id"], "content": item["content"],
                         "namespace": bucket, "metadata": item.get("metadata", {{}}),
                         "created_at": "2026-11-30T00:00:00Z"}}}})
    return hits

for line in sys.stdin:
    message = json.loads(line)
    if "id" not in message:
        continue
    if mode == "hang":
        continue
    if message["method"] == "initialize":
        result = {{"protocolVersion": "2025-06-18", "capabilities": {{"tools": {{}}}},
                  "serverInfo": {{"name": "fake", "version": "0"}}}}
    else:
        name, arguments = message["params"]["name"], message["params"]["arguments"]
        hits = search(arguments) if name == "memory_search" else None
        with open(log, "a", encoding="utf-8") as handle:
            handle.write(json.dumps({{"tool": name, "arguments": arguments,
                                     "env_remote": os.environ.get("CORTEXDB_REMOTE")}}) + "\\n")
        if mode == "reject":
            result = {{"isError": True, "content": [{{"type": "text", "text": "storage unavailable"}}]}}
        elif hits is not None:
            result = {{"content": [{{"type": "text", "text": json.dumps({{"results": hits}})}}]}}
        else:
            result = {{"content": [{{"type": "text", "text": "{{}}"}}]}}
    print(json.dumps({{"jsonrpc": "2.0", "id": message["id"], "result": result}}), flush=True)
""".encode()
STATE_NOTE = "Private reasoning that must stay out of memory."


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="arca-memory-test-")
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name).resolve()
        self.root, self.home = base / "project with spaces", base / "home"
        self.home.mkdir()
        for relative in (*core.CHECK_FILES, "experiments/templates/experiment.yaml",
                         "experiments/templates/report.md"):
            destination = self.root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE / relative, destination)
        (self.root / "experiments/REGISTRY.csv").write_text(
            (SOURCE / "experiments/REGISTRY.csv").read_text().splitlines()[0] + "\n")
        state = self.root / "context/STATE.md"
        state.write_text(state.read_text() + f"\n{STATE_NOTE}\n")
        for patcher in (
            mock.patch.object(Path, "home", return_value=self.home),
            mock.patch.dict(os.environ),
            mock.patch.object(optional.platform, "system", return_value="Linux"),
            mock.patch.object(optional.platform, "machine", return_value="x86_64"),
            mock.patch.dict(optional.CORTEX_HASHES, {"linux-amd64": optional.digest(FAKE_SERVER)}),
            mock.patch.object(optional, "download", return_value=FAKE_SERVER),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        for name in ("ARCA_MEMORY", "FAKE_CORTEX_MODE", "CODEX_HOME", "CLAUDE_CONFIG_DIR"):
            os.environ.pop(name, None)

    def cli(self, *args, expected=0):
        with mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            code = main(["--root", str(self.root), *args, "--json"])
        self.assertEqual(code, expected, output.getvalue())
        return json.loads(output.getvalue())

    def agent_note(self, database, content, namespace=None):
        """Save a note the way an agent would, through the installed server."""
        server = memory.installation(self.root)
        session = memory.McpSession(server["binary"], str(database))
        try:
            session.initialize()
            record = {"memory_id": f"note-{len(content)}", "content": content,
                      "metadata": {"source": "research/decisions/RDR-001.md"}}
            if namespace:
                record["namespace"] = namespace
            session.save(record)
        finally:
            session.close()

    def set_next_action(self, text):
        path = self.root / "context/NEXT.md"
        path.write_text(path.read_text().replace("1. [ ] ...", f"1. [ ] {text}", 1))

    def install(self, scope="project"):
        optional.install(self.root, ["cortexdb"], scope, ["claude", "codex"])
        return Path(optional.locations(self.root, scope)["database"])

    def calls(self, database):
        path = Path(str(database) + ".calls")
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def test_without_cortexdb_nothing_is_written(self):
        result = self.cli("checkpoint")
        self.assertEqual(result["memory"], {"status": "skipped", "reason": "CortexDB integration not installed"})
        self.assertTrue(Path(result["path"]).is_file())
        self.assertFalse((self.root / ".local/arca/memory.json").exists())

    def test_checkpoint_indexes_pointers_and_experiments(self):
        database = self.install()
        experiment = self.cli("experiment", "new", "calibration pilot")
        namespace = experiment["memory"]["namespace"]
        self.assertEqual(experiment["memory"]["saved"], [f"{namespace}:experiment:E-0001"])
        result = self.cli("checkpoint")
        self.assertEqual(result["memory"]["status"], "saved")
        self.assertEqual(result["memory"]["namespace"], namespace)
        self.assertEqual(result["memory"]["saved"],
                         [f"{namespace}:checkpoint:latest", f"{namespace}:experiment:E-0001"])
        calls = self.calls(database)
        self.assertEqual({call["tool"] for call in calls}, {"memory_save"})
        self.assertEqual({call["env_remote"] for call in calls}, {""})
        latest = calls[-2]["arguments"]
        self.assertEqual(latest["namespace"], namespace)
        self.assertIn(Path(result["path"]).relative_to(self.root).as_posix(), latest["content"])
        self.assertIn("pointer", latest["metadata"]["epistemic_status"])
        self.assertNotIn(STATE_NOTE, json.dumps(calls))
        pilot = calls[-1]["arguments"]
        self.assertIn("calibration pilot", pilot["content"])
        self.assertIn("experiments/E-0001-calibration-pilot/report.md", pilot["content"])
        self.assertEqual(pilot["relations"], [{"from": f"{namespace}:E-0001", "to": namespace, "type": "part_of"}])
        again = self.cli("checkpoint", "--agent", "Codex", "--summary", "Split protocol documented.")
        self.assertEqual(again["memory"]["saved"][0], f"{namespace}:checkpoint:latest")
        latest = self.calls(database)[-2]["arguments"]["content"]
        self.assertIn("Agent: Codex.", latest)
        self.assertIn("Session summary: Split protocol documented.", latest)

    def test_user_scope_installation_is_used_with_project_namespace(self):
        database = self.install(scope="user")
        result = self.cli("checkpoint")
        self.assertEqual(result["memory"]["scope"], "user")
        self.assertEqual(Path(result["memory"]["database"]), database)
        stored = json.loads((self.root / ".local/arca/memory.json").read_text())
        self.assertEqual(stored["namespace"], result["memory"]["namespace"])
        self.assertTrue(stored["namespace"].startswith("arca:project-with-spaces-"))

    def test_opt_outs_skip_the_server(self):
        database = self.install()
        self.assertNotIn("memory", self.cli("checkpoint", "--no-memory"))
        os.environ["ARCA_MEMORY"] = "off"
        self.assertEqual(self.cli("experiment", "new", "pilot")["memory"]["status"], "skipped")
        self.assertEqual(self.calls(database), [])

    def test_server_failures_keep_the_checkpoint(self):
        self.install()
        for mode, message in (("reject", "storage unavailable"), ("exit", "exited before answering")):
            os.environ["FAKE_CORTEX_MODE"] = mode
            result = self.cli("checkpoint")
            self.assertTrue(Path(result["path"]).is_file())
            self.assertEqual(result["memory"]["status"], "failed")
            self.assertIn(message, result["memory"]["error"])

    def test_unresponsive_server_times_out(self):
        self.install()
        os.environ["FAKE_CORTEX_MODE"] = "hang"
        with mock.patch.object(memory, "TIMEOUT_SECONDS", 1):
            result = self.cli("checkpoint")
        self.assertIn("did not answer in time", result["memory"]["error"])

    def test_status_reports_memory_without_starting_the_server(self):
        self.assertEqual(self.cli("status")["memory"], {"status": "not_installed"})
        database = self.install()
        state = self.cli("status")["memory"]
        self.assertEqual((state["status"], state["scope"], state["namespace"], state["database_exists"]),
                         ("available", "project", None, False))
        self.assertFalse(database.exists())
        self.assertFalse((self.root / ".local/arca/memory.json").exists())

    def test_recall_is_skipped_until_there_is_memory(self):
        self.assertEqual(self.cli("recall")["status"], "skipped")
        database = self.install()
        result = self.cli("recall")
        self.assertEqual(result["reason"], "no CortexDB database yet")
        self.assertFalse(database.exists())
        self.assertFalse((self.root / ".local/arca/memory.json").exists())

    def test_recall_returns_agent_notes_and_skips_arca_index(self):
        database = self.install()
        self.set_next_action("Compare temperature scaling for E-0001.")
        self.cli("experiment", "new", "temperature scaling baseline")
        namespace = self.cli("checkpoint")["memory"]["namespace"]
        self.agent_note(database, "Decision: temperature scaling chosen over isotonic.", namespace)
        self.agent_note(database, "Unscoped note: temperature drift seen in the 2025 split.")
        before = self.calls(database)
        result = self.cli("recall")
        self.assertEqual(result["status"], "recalled")
        self.assertEqual(result["query"], "Compare temperature scaling for E-0001.")
        self.assertIn("E-0001", result["keywords"])
        self.assertIn("temperature", result["keywords"])
        contents = [lead["content"] for lead in result["leads"]]
        self.assertEqual(len(contents), 2)
        self.assertTrue(any(text.startswith("Decision:") for text in contents))
        self.assertTrue(any(text.startswith("Unscoped note") for text in contents))
        self.assertEqual(result["leads"][0]["source"], "research/decisions/RDR-001.md")
        self.assertGreaterEqual(result["excluded_index_records"], 1)
        decision = next(lead for lead in result["leads"] if lead["content"].startswith("Decision:"))
        self.assertIn("temperature", decision["matched"])
        new_calls = self.calls(database)[len(before):]
        self.assertEqual({call["tool"] for call in new_calls}, {"memory_search"})
        self.assertEqual({call["arguments"].get("namespace") for call in new_calls}, {namespace, None})
        self.assertTrue(all(" " not in call["arguments"]["query"] for call in new_calls
                            if call["arguments"]["query"] != result["query"]))
        explicit = self.cli("recall", "isotonic", "--limit", "1")
        self.assertEqual(len(explicit["leads"]), 1)
        self.assertIn("isotonic", explicit["leads"][0]["content"])

    def test_keywords_keep_ids_and_acronyms(self):
        terms = memory.keywords("Run temperature scaling on E-0001 and compare ECE with the GPU.",
                                ids=["E-0001"])
        self.assertEqual(terms, ["E-0001", "temperature", "scaling", "compare", "ECE", "GPU"])

    def test_user_scope_recall_stays_in_the_project_namespace(self):
        database = self.install(scope="user")
        self.agent_note(database, "Another project's temperature notes.")
        self.assertIn("namespace", self.cli("recall", "temperature")["reason"])
        namespace = self.cli("checkpoint")["memory"]["namespace"]
        result = self.cli("recall", "temperature")
        self.assertEqual(result["leads"], [])
        searched = [call for call in self.calls(database) if call["tool"] == "memory_search"]
        self.assertEqual({call["arguments"].get("namespace") for call in searched}, {namespace})

    def test_recall_failure_exits_nonzero(self):
        self.install()
        self.cli("checkpoint")
        os.environ["FAKE_CORTEX_MODE"] = "reject"
        result = self.cli("recall", "anything", expected=1)
        self.assertEqual(result["status"], "failed")
        self.assertIn("storage unavailable", result["error"])

    def test_missing_binary_is_reported(self):
        self.install()
        binary = next(Path(name) for name in optional.load_manifest(
            Path(optional.locations(self.root, "project")["state"]) / "manifest.json")["files"]
            if "/bin/" in name)
        binary.unlink()
        result = self.cli("checkpoint")
        self.assertEqual(result["memory"]["status"], "failed")
        self.assertIn("binary is missing", result["memory"]["error"])


if __name__ == "__main__":
    unittest.main()
