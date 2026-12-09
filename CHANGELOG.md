# Changelog

## Unreleased

- Stato `withdrawn` per i claim e definizione di ogni stato in `paper/CLAIMS.md`;
  nuovo campo `Decisions:`. `arca check` segnala ora, come avvisi, stati di claim
  sconosciuti, claim indeboliti/confutati/ritirati/obsoleti senza contraddizione o
  decisione citata, riferimenti a `F-`/`X-`/`RDR-` inesistenti e claim supportati
  o verificati che citano contraddizioni aperte. `AGENTS.md` e la skill di
  checkpoint chiedono di registrare i cambi di stato delle conclusioni.
- Licenza Apache 2.0: testo integrale in `LICENSE`, dichiarata in
  `pyproject.toml` (`license = "Apache-2.0"`) e inclusa in wheel e sdist.
  Titolare del copyright in `NOTICE`: Maurizio De Tommasi.
- Test del framework spostati in `scripts/arca_cli/tests/` (`make test`) e resi
  indipendenti dai record del progetto ospite: usano template vuoti in
  `fixtures/records/`, quindi passano anche in un progetto di ricerca
  inizializzato. `tests/` resta ai test della ricerca; il wheel esclude i test.
- `checkpoint --agent --summary`: lo snapshot registra agente/modello e un
  breve riassunto della sessione ed è l'unico handoff; rimosso
  `context/HANDOFF_TEMPLATE.md`, che nessun workflow usava.
- Con CortexDB installato, `checkpoint` ed `experiment new` salvano record
  puntatore in memoria; nuovo `recall` in sola lettura usato dal resume;
  autorizzazione MCP per Claude in `.claude/settings.local.json` (scope progetto).
- Installazione opzionale CortexDB/Feynman da `init --with` o dal nuovo
  `integrations install`, con scope progetto/utente e supporto Claude/Codex.
  CortexDB via MCP locale; Feynman come workflow upstream con adattatore skill.
  Versioni fissate, SHA-256, anteprima offline, stato locale, backup,
  protezione delle configurazioni esistenti e ripristino su errori di scrittura.
- Implementazione CLI raccolta in `scripts/arca_cli/` insieme agli strumenti
  del repository; launcher `./arca` e comando installato `arca` invariati.
  Avvio dal sorgente con `python3 arca` o `python3 -m scripts.arca_cli`.
- Packaging CLI con Hatchling e output locale in `.local/dist/`; installazioni
  normali/editable senza residui `build/` o `*.egg-info/` nella root.
- CLI comune `arca`: `init`, `status`, `check`, `experiment new`, `checkpoint`;
  avvio diretto dal checkout o installazione come comando Python.
- Output JSON e selezione del progetto dalla directory corrente o `--root`.
- Logica condivisa con gli script legacy; warning strutturali ora visibili,
  senza eccezioni per riferimenti a `E-0001` non registrati.
- Inizializzazione che preserva le note esistenti, provenance Git dirty/unknown
  nei nuovi esperimenti e snapshot distinti anche in rapida successione.
- Skill `arca` per Codex/Claude e adattatori Claude per i workflow canonici;
  guida CLI, esempi aggiornati e test di integrazione isolati.
- README, documentazione e guida PDF aggiornati con esempi distinti per chat
  dell'estensione, terminale e Remote SSH; troubleshooting delle skill e
  sorgente HTML versionato per rigenerare la guida illustrata.

## 2.0.0 — 2026-10-22

- Nome ARCA — Agentic Research Context Architecture.
- CortexDB adapter **opzionale** documentato (senza dipendenza forzata, senza integrazione runtime non verificata).
- Skills on-demand con una sola skill di esempio + generatore portabile per Codex/Claude Code.
- `AGENTS.md` ridotto e task-aware; niente pre-reading estensivo per ogni edit.
- Memo privacy/scope, strategia di rollout e compatibilità aggiornata coding agents.
- Preservato il modello di provenance, confutazioni, esperimenti, claim/paper della v1.
