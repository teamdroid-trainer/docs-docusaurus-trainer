# saga-live-coding: sample requests

- "Prepara la sesión 3 (miércoles): compensación, outbox, idempotencia y DLQ."
  Branches `session3-live`/`session3` in every repo, Tema 11 with its three pages, `sessions/sesion-03.py`, `sessions/sesion-03-e2e.py`, and `scripts/replay.py` printing `REPLAY OK`.
- "En la sesión 2 el PASO 14 es muy largo, divídelo en dos."
  Change the comments in `session2` (and rebase `session2` work forward if later sessions exist), renumber, regenerate the guide, run `livecode.py check` and `replay.py`.
- "Arma el orquestador para el día 4."
  New repo `cja-msa-cr-orchestrator`, alias in `REPOS`, topics/DB in `saga-infra`, Tema 12.
- "Verifica que la sesión 2 sigue funcionando."
  Run the verification section of SKILL.md against `session2`, `replay.py` included.
