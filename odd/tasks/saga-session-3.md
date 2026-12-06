# Saga lab · Session 3 (Tema 11): choreography with compensation and robustness

Objective: `session3` + `session3-live` branches in every lab repo, and the Docusaurus Tema 11 generated from them. Replay on `session3-live` must print `REPLAY OK`.
Branches: backend `session3-live` / `session3` (local commits; push only when the user says); docs repo on `dev` (no commit unless asked). Runner: `./gradlew test`, `scripts/replay.py`, `npm run build`.

## Specs

- S1 Scope from the plan (Día 3): "Compensación al rechazo, outbox, idempotencia con Redis, reintentos y DLQ". Verification: "Si la acreditación falla, los fondos reservados vuelven a la cuenta origen." and "Los mensajes repetidos no duplican efectos y los que no se pueden procesar quedan apartados."
- S2 Split, as the user chose: "Uno en vivo cada uno (Recomendado)". Outbox is written live in `transfers` and comes prebuilt in `accounts`. Idempotency is written live in `accounts` and comes prebuilt in `transfers`. Compensation, retries and the DLQ are written live in both services.
- S3 Everything from session 2 applies (L1 of `odd/tasks/saga-live-coding.md`, and the skill `saga-live-coding`):
  - `sessionN-live` plus the guide equals `sessionN`, and the project builds and starts after every PASO.
  - No placeholder comments.
  - Code in English, comments in Spanish; `.properties` pure ASCII.
  - Never name the institution; use "cliente", never "socio".
  - The docs never mention code comments or branches, and have no setup sections.
  - `FAIL-`/`SLOW-` prefixes stay as they are.
- S4 Tooling learned in session 2 stays strict. The replay must prove:
  - an edit block adds only its highlighted lines (and imports);
  - a file the guide creates does not exist yet;
  - lines and files the guide deletes are named in the guide.
- S5 Done means:
  - `REPLAY OK` for session 3;
  - `livecode check` passes on the pages;
  - `npm run diagrams:check` and `npm run build` pass;
  - `./gradlew test` is green on both branches.

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T1 | S4 | inline | done | Tooling: replay operations (create, edit, append, delete file, delete line), additive check, `--quick`, Redis in the verify infra. Quick replay of sessions 2 and 3: REPLAY OK |
| T2 | S1-S3 | inline | done | `session3-live`: transfers ec3d11e, accounts 4944289 + 39e8269 (relay waits for the running app) |
| T3 | S1-S3 | inline | done | `session3`: transfers 39ff0dc, accounts 181d580 + merge 535375a; `./gradlew test quarkusBuild` green |
| T4 | S3-S4 | inline | done | `sesion-03.py`, page 3; `livecode check` 22 blocks, 0 problems; `--quick` REPLAY OK |
| T5 | S5 | inline | done | `sesion-03-e2e.py` (adds SLOW- completes after retry, insufficient funds to DLQ); full replay: 23 PASO builds and starts, both repos identical to session3, tests green, e2e passed, REPLAY OK |
| T6 | S3, S5 | inline | done | Pages 1-2, 4 diagrams, sidebar Tema 11; `diagrams:check` 28 up to date; `npm run build` SUCCESS |
| T7 | S3 | inline | done | saga-infra d720a5c `http/sesion-03.http` (session3-live = session3); red-pagos session3/session3-live = session2 |
| T8 | S3 | inline | done | SKILL.md: additive edits, delete/drop, marker stripping, `--quick`, Redis 16379 |

## Log

- L1 (2026-12-06) User: "Continúa con la siguiente sesión. Aplica todo lo que hemos revisado en la sesión."
- L2 (2026-12-06) User chose "Uno en vivo cada uno (Recomendado)" for outbox and idempotency.
- L3 (2026-12-06) Design:
  - Order of the blocks: A outbox in transfers; B-D compensation (transfers rejects, accounts releases, transfers closes); E idempotency in accounts; F retries and DLQ in both services.
  - `session3-live` turns the inline PASO markers of session 2 into plain comments, so the PASO numbers of the two sessions do not collide (highlight/upto).
  - The PASO that changes the dead-letter settings deletes the line `failure-strategy=ignore`.
  - `CreditTransferService` is prebuilt as transactional steps (`@WithTransaction` with self-interception), so the outbox write is atomic.
- L4 (2026-12-06) Evidence and decisions:
  - The outbox relay needs `skipExecutionIf = Scheduled.ApplicationNotRunning.class`: its first run came before the Kafka channels were wired (SRMSG00019).
  - With Kafka stopped, `POST /transfers` answers 202 and the outbox row waits; the producer waits for the broker instead of failing, so no "Kafka unavailable" log appears quickly. After `docker start`, the saga completed in about 40 s.
  - red-pagos saves the credit before the SLOW- delay, so in the saga the retry gets the stored credit and the transfer COMPLETES. "Lo que todavía falta" now shows insufficient funds (DLQ, transfer stays INITIATED) instead.
  - The Kafka consumer commits a message it ignored, so the CreditRejected of block B is never re-read; block C verifies with a new request.
- L5 (2026-12-06) First full replay was killed by the system for low memory at PASO 6; the user said "listo, continua" and the rerun printed REPLAY OK. Worktrees removed; branches stay local, push pending the user's decision.
