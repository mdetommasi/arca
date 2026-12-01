"""Automatic CortexDB index of canonical ARCA records, and read-only recall.

When the CortexDB integration is installed, `arca checkpoint` and
`arca experiment new` save short pointers to repository records through the
pinned `cortexdb-mcp` server. Records name files, IDs, commit and status; they
never contain conversation text, and Git-tracked files stay canonical.
A failed save is reported and never undoes the checkpoint or experiment.
`arca recall` searches the project's memory for leads during resume; it skips
ARCA's own index records, which repeat what the files already say.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import queue
import re
import subprocess
import threading
import time
import uuid

from . import core, integrations

PROTOCOL_VERSION = "2025-06-18"
TIMEOUT_SECONDS = 30
DISABLED_VALUES = {"0", "off", "false", "no"}
EPISTEMIC_STATUS = "pointer: verify against the canonical files before use"


def installation(root):
    """Return the CortexDB server ARCA installed for this project, or None.

    Project scope wins over user scope, matching how the agents resolve their
    own configuration.
    """
    for scope in ("project", "user"):
        paths = integrations.locations(root, scope)
        manifest = integrations.load_manifest(paths["state"] / "manifest.json")
        if "cortexdb" not in manifest["integrations"]:
            continue
        if scope == "project" and manifest.get("root", str(root)) != str(root):
            raise core.ArcaError("Project moved: reinstall the CortexDB integration to refresh its paths.")
        binaries = [Path(name) for name in manifest["files"]
                    if Path(name).parent == paths["state"] / "bin"
                    and Path(name).name.startswith("cortexdb-mcp")]
        if not binaries or not binaries[0].is_file():
            raise core.ArcaError("CortexDB is recorded as installed but its binary is missing; "
                                 "rerun arca integrations install cortexdb.")
        return {"scope": scope, "binary": str(binaries[0]), "database": str(paths["database"])}
    return None


def read_namespace(root):
    path = root / ".local/arca/memory.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (ValueError, UnicodeError) as exc:
        raise core.ArcaError(f"Invalid {path}; repair or delete it to create a new namespace.") from exc
    return value.get("namespace") if isinstance(value, dict) else None


def project_namespace(root):
    """A stable namespace for this project, kept in untracked `.local/arca/`.

    It separates projects that share a user-scope database and survives moving
    the project directory.
    """
    path = root / ".local/arca/memory.json"
    namespace = read_namespace(root)
    if not namespace:
        slug = re.sub(r"[^a-z0-9]+", "-", root.name.lower()).strip("-") or "project"
        namespace = f"arca:{slug}-{uuid.uuid4().hex[:8]}"
        integrations.atomic_write(path, integrations.json_bytes({"namespace": namespace}), 0o600)
    return namespace


class McpSession:
    """Newline-delimited JSON-RPC over the server's stdin/stdout."""

    def __init__(self, binary, database):
        env = {**os.environ, "CORTEXDB_PATH": database, "CORTEXDB_REMOTE": ""}
        self.deadline = time.monotonic() + TIMEOUT_SECONDS
        self.next_id = 0
        self.messages = queue.Queue()
        self.process = subprocess.Popen(
            [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", env=env,
        )
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for line in self.process.stdout:
            self.messages.put(line)
        self.messages.put(None)

    def send(self, message):
        try:
            self.process.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
            self.process.stdin.flush()
        except BrokenPipeError as exc:
            raise core.ArcaError("CortexDB server exited before answering.") from exc

    def request(self, method, params):
        self.next_id += 1
        self.send({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params})
        while True:
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise core.ArcaError("CortexDB did not answer in time.")
            try:
                line = self.messages.get(timeout=remaining)
            except queue.Empty as exc:
                raise core.ArcaError("CortexDB did not answer in time.") from exc
            if line is None:
                raise core.ArcaError("CortexDB server exited before answering.")
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if message.get("id") != self.next_id:
                continue
            if "error" in message:
                raise core.ArcaError(f"CortexDB {method} failed: {message['error'].get('message')}")
            return message.get("result", {})

    def initialize(self):
        self.request("initialize", {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                                    "clientInfo": {"name": "arca", "version": "1"}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def tool(self, name, arguments, label):
        result = self.request("tools/call", {"name": name, "arguments": arguments})
        if result.get("isError"):
            text = " ".join(item.get("text", "") for item in result.get("content", []))
            raise core.ArcaError(f"{name} rejected {label}: {text.strip()}")
        return result

    def save(self, record):
        self.tool("memory_save", record, record["memory_id"])

    def search(self, arguments):
        result = self.tool("memory_search", arguments, "the query")
        data = result.get("structuredContent")
        if not isinstance(data, dict):
            try:
                data = json.loads(result["content"][0]["text"])
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                raise core.ArcaError("memory_search returned an unreadable result.") from exc
        return data.get("results") or []

    def close(self):
        try:
            self.process.stdin.close()
            self.process.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            self.process.kill()
            self.process.wait()
        self.reader.join(timeout=5)
        if not self.reader.is_alive():
            self.process.stdout.close()


def short(value, limit=300):
    value = " ".join((value or "").split())
    return value if len(value) <= limit else value[:limit - 1] + "…"


def experiment_record(namespace, row):
    eid = row["experiment_id"].strip()
    title = short(row.get("title"), 200)
    status = (row.get("status") or "unknown").strip() or "unknown"
    files = [row[key].strip() for key in ("report_path", "config_path") if (row.get(key) or "").strip()]
    lines = [f"ARCA experiment {eid}: {title}. Status: {status}."]
    if files:
        lines.append("Records: " + ", ".join(files) + "; registry row in experiments/REGISTRY.csv.")
    if (row.get("git_commit") or "").strip():
        lines.append(f"Allocated at commit {row['git_commit'].strip()}.")
    if (row.get("decision") or "").strip():
        lines.append("Decision: " + short(row["decision"], 200))
    lines.append("This is a pointer; read the experiment records before relying on it.")
    metadata = {"arca_record": "experiment", "experiment_id": eid, "status": status,
                "source": "experiments/REGISTRY.csv", "epistemic_status": EPISTEMIC_STATUS}
    if (row.get("git_commit") or "").strip():
        metadata["git_commit"] = row["git_commit"].strip()
    entity = f"{namespace}:{eid}"
    return {
        "memory_id": f"{namespace}:experiment:{eid}", "namespace": namespace,
        "content": " ".join(lines), "metadata": metadata,
        "entities": [{"name": namespace, "type": "arca_project"},
                     {"name": entity, "type": "experiment", "description": title}],
        "relations": [{"from": entity, "to": namespace, "type": "part_of"}],
    }


def checkpoint_record(root, namespace, checkpoint):
    try:
        snapshot = core.status(root)
    except core.ArcaError:
        snapshot = {"objective": None, "next_action": None, "git": core.git_snapshot(root),
                    "experiments": {"total": None, "by_status": {}}}
    git = snapshot["git"]
    path = Path(checkpoint["path"])
    relative = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
    counts = ", ".join(f"{key}={value}" for key, value in sorted(snapshot["experiments"]["by_status"].items()))
    dirty = {True: "with uncommitted changes", False: "clean"}.get(git["dirty"], "state unknown")
    lines = [
        f"Latest ARCA checkpoint of project {root.name}: {relative}.",
        f"Git: branch {git['branch'] or 'unknown'}, commit {git['commit'] or 'unknown'}, {dirty}.",
        "Objective: " + (short(snapshot["objective"]) if snapshot["objective"] else "not initialized") + ".",
        "Next action: " + (short(snapshot["next_action"]) if snapshot["next_action"] else "not recorded") + ".",
    ]
    if checkpoint.get("agent"):
        lines.append(f"Agent: {short(checkpoint['agent'])}.")
    if checkpoint.get("summary"):
        lines.append("Session summary: " + short(checkpoint["summary"]))
    if snapshot["experiments"]["total"] is not None:
        lines.append(f"Experiments: {snapshot['experiments']['total']}" + (f" ({counts})." if counts else "."))
    lines.append("Canonical records: context/STATE.md, context/NEXT.md, experiments/REGISTRY.csv. "
                 "This is a pointer; read them before relying on it.")
    metadata = {"arca_record": "checkpoint", "source": relative, "project_root": str(root),
                "epistemic_status": EPISTEMIC_STATUS}
    for key in ("branch", "commit"):
        if git[key]:
            metadata[f"git_{key}"] = git[key]
    return {
        "memory_id": f"{namespace}:checkpoint:latest", "namespace": namespace,
        "content": " ".join(lines), "metadata": metadata,
        "entities": [{"name": namespace, "type": "arca_project", "description": str(root)}],
    }


def disabled():
    return os.environ.get("ARCA_MEMORY", "").strip().lower() in DISABLED_VALUES


def sync(root, build):
    """Save the records produced by ``build(namespace)``; never raises."""
    if disabled():
        return {"status": "skipped", "reason": "disabled by ARCA_MEMORY"}
    try:
        server = installation(root)
    except (core.ArcaError, OSError) as exc:
        return {"status": "failed", "error": str(exc)}
    if server is None:
        return {"status": "skipped", "reason": "CortexDB integration not installed"}
    result = {"status": "failed", "scope": server["scope"], "database": server["database"], "saved": []}
    session = None
    try:
        result["namespace"] = namespace = project_namespace(root)
        records = build(namespace)
        session = McpSession(server["binary"], server["database"])
        session.initialize()
        for record in records:
            session.save(record)
            result["saved"].append(record["memory_id"])
        result["status"] = "saved"
    except (core.ArcaError, OSError, ValueError) as exc:
        result["error"] = str(exc)
    finally:
        if session is not None:
            session.close()
    return result


def after_checkpoint(root, checkpoint):
    def build(namespace):
        rows = [row for row in core.experiment_rows(root) if (row.get("experiment_id") or "").strip()]
        return [checkpoint_record(root, namespace, checkpoint),
                *(experiment_record(namespace, row) for row in rows)]
    return sync(root, build)


def after_experiment(root, experiment):
    def build(namespace):
        rows = [row for row in core.experiment_rows(root)
                if (row.get("experiment_id") or "").strip() == experiment["experiment_id"]]
        return [experiment_record(namespace, row) for row in rows]
    return sync(root, build)


STOPWORDS = {
    "about", "after", "before", "from", "into", "that", "their", "then", "these", "this", "with",
    "without", "which", "while", "what", "when", "where", "della", "delle", "degli", "dello",
    "nella", "nelle", "sulla", "sulle", "con", "per", "come", "dopo", "prima", "quale", "questo",
    "questa",
}


def keywords(*texts, ids=()):
    """Search terms for CortexDB's lexical mode, which needs nearly every query
    term to appear in a note: a whole sentence rarely matches, a single word does.
    Short upper-case acronyms such as ECE are kept."""
    words = list(ids)
    for text in texts:
        for word in re.findall(r"[\w./-]+", text or ""):
            word = word.strip("./-")
            acronym = 2 <= len(word) <= 5 and word.isupper() and word.isalpha()
            if (len(word) >= 4 or acronym) and word.lower() not in STOPWORDS and not word.isdigit():
                words.append(word)
    unique = {}
    for word in words:
        unique.setdefault(word.lower(), word)
    return list(unique.values())[:12]


def active_experiment_ids(root):
    ids = []
    for relative, heading in (("context/NEXT.md", "Now"), ("context/STATE.md", "Current experiment")):
        try:
            ids += re.findall(r"\bE-\d{4}\b", core.section(core.read_text(root, relative), heading))
        except core.ArcaError:
            continue
    return list(dict.fromkeys(ids))


def availability(root):
    """Whether recall can run, without starting the server or writing anything."""
    if disabled():
        return {"status": "disabled", "reason": "disabled by ARCA_MEMORY"}
    try:
        server = installation(root)
        namespace = read_namespace(root)
    except (core.ArcaError, OSError) as exc:
        return {"status": "error", "error": str(exc)}
    if server is None:
        return {"status": "not_installed"}
    return {"status": "available", "scope": server["scope"], "namespace": namespace,
            "database_exists": Path(server["database"]).is_file()}


def recall(root, query=None, limit=5):
    """Search this project's memory; read-only, and results are leads only."""
    note = "Leads only: open the file or ID each lead names and verify it before relying on it."
    state = availability(root)
    if state["status"] in ("disabled", "not_installed"):
        return {"status": "skipped", "reason": state.get("reason", "CortexDB integration not installed")}
    if state["status"] == "error":
        return {"status": "failed", "error": state["error"]}
    if not state["database_exists"]:
        return {"status": "skipped", "reason": "no CortexDB database yet"}
    namespace = state["namespace"]
    # Notes saved without a namespace land in the shared "default" bucket. In a
    # project database that bucket belongs to this project; in a user database
    # it mixes projects, so it is not searched.
    buckets = ([namespace] if namespace else []) + ([None] if state["scope"] == "project" else [])
    if not buckets:
        return {"status": "skipped", "reason": "no project namespace yet; run arca checkpoint once"}
    ids = active_experiment_ids(root)
    if query:
        terms = keywords(query, ids=ids)
    else:
        try:
            snapshot = core.status(root)
        except core.ArcaError:
            snapshot = {"next_action": None, "objective": None}
        query = snapshot["next_action"] or snapshot["objective"] or "project state"
        terms = keywords(snapshot["next_action"], snapshot["objective"], ids=ids)
    result = {"status": "failed", "scope": state["scope"], "namespace": namespace, "query": query,
              "keywords": terms, "leads": [], "excluded_index_records": 0, "note": note}
    session, leads = None, {}
    try:
        server = installation(root)
        session = McpSession(server["binary"], server["database"])
        session.initialize()
        excluded = set()
        searches = list(dict.fromkeys([query, *terms]))
        for bucket in buckets:
            for term in searches:
                arguments = {"query": term, "top_k": limit * 2}
                if bucket:
                    arguments["namespace"] = bucket
                for hit in session.search(arguments):
                    item = hit.get("memory") or {}
                    metadata = item.get("metadata") or {}
                    if not item.get("id"):
                        continue
                    if metadata.get("arca_record"):
                        excluded.add(item["id"])
                        continue
                    lead = leads.setdefault(item["id"], {
                        "id": item["id"], "namespace": item.get("namespace"),
                        "content": short(item.get("content"), 500), "score": 0,
                        "created_at": item.get("created_at"), "source": metadata.get("source"),
                        "matched": [],
                    })
                    lead["score"] = max(lead["score"], hit.get("score") or 0)
                    if term not in lead["matched"]:
                        lead["matched"].append(term)
        result["excluded_index_records"] = len(excluded)
        result["leads"] = sorted(leads.values(),
                                 key=lambda lead: (-len(lead["matched"]), -lead["score"]))[:limit]
        result["status"] = "recalled"
    except (core.ArcaError, OSError, ValueError) as exc:
        result["error"] = str(exc)
    finally:
        if session is not None:
            session.close()
    return result
