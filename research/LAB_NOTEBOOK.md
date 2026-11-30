# Research Lab Notebook

Append-only. Ogni sessione significativa aggiunge una voce.

---

## YYYY-MM-DD HH:MM — Session title

Agent/model:
Branch:
Commit:
Active question/hypothesis:
Active experiment:

### Intent

...

### Actions

- ...

### Observations

- FACT:
- FACT:

### Interpretations

- INTERPRETATION:

### Failures / dead ends

- ...

### Decisions

- RDR-...

### Files/artifacts produced

- ...

### Next

- ...

---

## 2026-10-30 — Unified CLI implementation (framework maintenance)

Agent: Codex
Branch: main
Base commit: eb8b0cf
Scientific question/experiment: not applicable; no ML run.

### Intent and implementation

- DECISION: prioritize one user interface before the other harness proposals.
- Implemented the standard-library `arca_cli` core, checkout launcher, and
  optional installable `arca` command. Commands: init, status, check,
  experiment new, checkpoint; JSON output and explicit project selection.
- Legacy scripts call the same implementation. Added the `arca` skill and
  thin Claude adapters; documented commands in `docs/CLI.md` and the README.
- Initialization preserves existing notes and preflights target sections.
  New experiment records preserve title/CSV encoding and Git dirty/unknown
  provenance. Checkpoint filenames include microseconds and use exclusive creation.

### Verification

- FACT: 21 isolated unittest integration tests passed, including initialization
  conflicts/idempotency, read-only operations, project discovery, JSON output,
  reordered registries, ID reuse protection, real Git provenance, and legacy helpers.
- FACT: a regular package installation exposed the console command and passed
  structural validation in a temporary virtual environment, without fetching dependencies.
- FACT: editable installation also exposed the console command and passed strict
  validation. A disposable copy of the current template passed init/status/check.
- FACT: changed Codex and Claude skill files passed skill structural validation.
- No claim of scientific validity or scheduler/process monitoring is made by these checks.

### Handoff

- Research objective and queue remain initializable template sections.
- Framework context is recorded in STATE/NEXT; completed plan:
  `research/plans/completed/PLAN-001-unified-cli.md`.
- Next: run `./arca status --full` for a user review of the interface.

## 2026-10-30 — Documentation and publication preparation

- User requested updated README/documentation and commit/push of the unified CLI.
- Clarified extension chat skill invocation (`/arca` in Claude Code, `$arca`
  in Codex), direct terminal commands, optional installation, and Remote SSH.
- SOURCE CLAIM: official Codex/Claude documentation supports the described
  invocation and discovery mechanisms; references and access date are in
  `docs/CLI.md`. Interactive extension behavior was not tested locally.
- FACT: regenerated the Quick Start PDF as four pages and inspected all pages;
  the editable HTML source is now tracked alongside the PDF.
- FACT: all 21 CLI integration tests and strict structural validation passed
  again during this documentation update.
- DECISION: publish the CLI implementation, agent adapters, documentation,
  tests, and continuity records together. Git HEAD/upstream records the
  resulting publication revision.

## 2026-11-02 — Keep CLI packaging products out of the project root

- FACT: root-level `build/` and `arca_research_cli.egg-info/` were ignored
  packaging products left by the earlier setuptools installation tests.
- Moved those two directories recoverably into ignored
  `.local/packaging-archive.GpfTyu/`. Kept the CLI source and scientific
  artifact registry in their canonical locations.
- DECISION: use Hatchling for packaging, keep local distribution output under
  `.local/dist/`, and expose `make package` for a wheel build to that location.
- FACT: a wheel install and an editable install in a disposable virtual
  environment exposed a working `arca` entry point without recreating either
  root-level directory. All 21 CLI integration tests and strict structural
  validation passed. The source distribution was also generated under `.local/dist/`.
- No ML experiment, scientific claim, or artifact manifest was changed.
- Packaging changes remain local; next: review the packaging diff.

## 2026-11-02 — Group the CLI implementation with repository tools

- User prefers a lean top-level folder structure and proposed `scripts/` for
  the CLI when technically appropriate.
- DECISION: move the implementation into `scripts/arca_cli/`, leave the small
  root `arca` launcher, and reserve `src/` for research implementations.
- Updated helper imports, package selection, Make targets, test fixtures,
  canonical skills, README, CLI documentation, and the illustrated guide.
- Source execution is `./arca`, `python3 arca`, or
  `python3 -m scripts.arca_cli`. The installed command remains `arca` and the
  installed import name remains `arca_cli`. Older editable copies need one reinstall.
- FACT: all 21 CLI integration tests passed, including module execution,
  nested-directory use, and legacy helpers. Three changed canonical skills
  passed structural validation. The regenerated PDF has four pages.
- FACT: an older editable installation was reinstalled and resolved the new
  source path; the wheel installation resolved site-packages and passed the
  strict project check. A wheel was also rebuilt successfully from the sdist.
- Only stale bytecode remained in the old root directory after moving sources;
  archived it recoverably at `.local/packaging-archive.GpfTyu/old-cli-import-cache/`.
- Changes remain local; no scientific results, dataset records, or artifacts
  were changed. Next: `python3 arca status --full`.

## 2026-11-02 — Publish packaging cleanup and CLI source relocation

- User explicitly requested commit and push of the completed local changes.
- Reviewed the changed paths and reran strict structural validation and the
  whitespace check successfully. The earlier 21 tests and packaging checks
  remain applicable; no implementation changes followed them.
- Publication revision and upstream alignment are recorded by Git.

## 2026-11-02 — Optional CortexDB and Feynman installation

- REQUEST: design and implement automatic installation for user/project scope,
  available to both Claude Code and Codex, including integration with init.
- DECISION: plain init remains offline. `init --with cortexdb feynman` opts in;
  `integrations install` adds components later without editing research notes.
  Default scope is project and both hosts; user scope shares memory across projects.
- DECISION: use CortexDB's pinned stdio MCP binary and native host configuration.
  Feynman uses original workflow prompts/roles with a host adapter, preserving
  the current agent's tools and ARCA evidence rules. No Pi-only skills are
  exposed directly, no full Feynman runtime or automatic memory hooks are installed.
- Implemented SHA-256 verification, offline preview, manifest/integrity status,
  conflict preservation, backups, rollback for caught write failures, an install
  lock, verified cache reuse, and project-path refresh after relocation.
- FACT: 46 tests passed (21 existing CLI + 25 installer tests). Tests cover
  both scopes/hosts, config merging, conflicts, cache/idempotence, network/write
  failures, concurrent edits, init preflight, relocation, and archive validation.
- FACT: actual CortexDB 2.142.0 and Feynman 0.5.61 downloads verified and installed
  in a disposable macOS ARM64 project; repeated install changed no files.
  CortexDB initialized over MCP, exposed 115 tools, and saved a synthetic memory
  that a second server process recalled from the same temporary database.
- FACT: Claude Code 2.1.292 read the generated server config and reported pending
  approval, as expected. Codex configuration follows official docs and passed TOML
  parsing; interactive Codex loading and model-driven Feynman workflows were not run.
- FACT: the built wheel initialized a disposable project with both integrations,
  passed installation status, and repeated installation without writes. The four
  installed skill entrypoints and both ARCA skill adapters passed validation.
- FACT: README, integration/CLI/agent/memory guides and illustrated HTML/PDF were
  updated; the PDF is five pages. Research placeholders remain intact and no live
  user agent profiles, experiments, findings, or scientific claims were changed.
- Completed plan: `research/plans/completed/PLAN-002-integrations.md`. Changes
  remain local; next action is the offline installation preview in `context/NEXT.md`.

## 2026-11-02 — Publish optional integration installation

- User explicitly requested commit and push of the completed feature.
- Strict structural validation and whitespace checks passed. The 46 tests,
  installed-wheel verification, and real MCP smoke test from implementation
  remain applicable; no implementation changes followed those checks.
- Publication revision and remote alignment are recorded by Git HEAD/upstream.

## 2026-11-30 — Automatic CortexDB index and Claude project authorization

- REQUEST: CortexDB memory was only updated on explicit request; make updates
  implicit once CortexDB is installed, and authorize the project MCP in Claude.
- DECISION: write from `arca checkpoint` and `arca experiment new`, not from
  conversation hooks. Records are pointers (latest checkpoint, one per registry
  experiment) with stable IDs replaced on each save; history stays in Git and
  `context/session_archive/`. Namespace per project in `.local/arca/memory.json`.
  `--no-memory` / `ARCA_MEMORY=off` opt out; a failed save never fails the command.
- DECISION: project-scope Claude installs merge `enabledMcpjsonServers: cortexdb`
  and `permissions.allow: mcp__cortexdb` (all tools, including writes) into the
  untracked `.claude/settings.local.json`.
- FACT: CortexDB 2.142.0 `memory_save` replaces records with the same ID,
  filters by namespace, rejects `supersedes` for unknown IDs, overwrites the
  `kind` metadata key, and accepts concurrent writers in a disposable database.
- FACT: 58 tests passed (7 new memory tests with a fake stdio server, 3 new
  installer tests). A disposable project with the real pinned binary indexed
  E-0001 and the latest checkpoint; both were recalled lexically and via the graph.
- Not indexed automatically: findings, decisions, contradictions, paper claims.

## 2026-11-30 — Read-only CortexDB recall during resume

- REQUEST: read CortexDB memory automatically during resume.
- DECISION: new read-only `arca recall [query]`; `arca status` reports memory
  availability without starting the server; `arca-resume` runs recall when
  available and verifies each lead it uses. Recall searches the project
  namespace, plus the unscoped `default` bucket only in project scope, and
  drops ARCA's own index records.
- FACT: CortexDB 2.142.0 lexical search needs nearly all query terms in a note;
  a full next-action sentence matched no agent note, single keywords did.
  Recall therefore runs one search per keyword and ranks by matches.
- FACT: 64 tests passed. With the real binary, the default recall returned the
  two relevant agent notes (matched `calibration`, `ECE`), excluded two index
  records and left out an unrelated note.
