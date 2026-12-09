# Saga lab · Session 3 reorder: compensation first, outbox last

Objective: reorder the session 3 live coding (compensation, idempotency, DLQ, outbox) on the `session3` / `session3-live` branches and regenerate page 3 of Tema 11.
Branches: backend `session3-live` / `session3` (worktrees, commits on top, no force push); docs repo `dev`. Delivery: commit and push only when the user asks. Runner: `./gradlew test`, `scripts/replay.py`, `npm run build`.

## Specs

- S1 Order, as the user asked: "quiero comenzar primero mostrando la compensasion (cuando la red de pagos retorna un error, cuando el servicio de cuentas retorna un error), luego la idempotencia, luego el DLQ y al final el outbox".
- S2 "cuando el servicio de cuentas retorna un error": the user chose "Rechazo de reserva (Recomendado)". When there are not enough funds or the account does not exist, accounts publishes a FundsRejected event and transfers leaves the transfer FAILED. No money moved yet, so the saga ends without compensating. The DLQ is still shown with messages that cannot be processed.
- S3 "con esto actualiza la subseccion 3 del Tema 11 de docusaurus": regenerate `03-live-coding-compensacion.mdx` from the branches.
- S4 Everything from sessions 2 and 3 still applies (skill `saga-live-coding`):
  - `session3-live` + guide = `session3`, and every PASO builds and starts;
  - edits are additive;
  - code in English, comments in Spanish, `.properties` ASCII;
  - never name the institution;
  - no branches, comments or setup in the docs.
- S5 Done means:
  - `REPLAY OK`;
  - `livecode check` 0 problems;
  - `./gradlew test` green on both branches;
  - `npm run build` passes;
  - `saga-infra/http/sesion-03.http` and the e2e match the new behaviour.

## Tasks

| ID | Specs | Route | Status | Evidence |
|---|---|---|---|---|
| T1 | S2, S4 | inline | done | `session3-live`: accounts 357c23f (FundsRejected record, `BusinessRuleException`, reserve shaped), transfers ab388bd (FundsRejected record); contract tests 4/4 green on both |
| T2 | S1, S2, S4 | inline | done | `session3`: accounts 76e149c + merge 0f37d4f; transfers 40b87ac (A-G) + 185449c (H) + merge 7928e5d; `test quarkusBuild` green; saga-infra a71ab52 (http 4 = sin saldo FAILED, 5 = SLOW-) |
| T3 | S3, S4 | inline | done | `livecode` `commit_before` + check for deleted files; `sesion-03.py` 26 PASOs in 8 blocks; diagram 03 rebuilt; pages 1-2 aligned; check 29 blocks 0 problems; `--quick` REPLAY OK; dev build SUCCESS |
| T4 | S5 | inline | pending | e2e + `sesion-03.http` updated; replay REPLAY OK; build |

## Log

- L1 (2026-12-07) User: "Ubicate en la rama de la sesion 3, reorganiza los pasos del live coding, quiero comenzar primero mostrando la compensasion (cuando la red de pagos retorna un error, cuando el servicio de cuentas retorna un error), luego la idempotencia, luego el DLQ y al final el outbox, con esto actualiza la subseccion 3 del Tema 11 de docusaurus"
- L2 (2026-12-07) User chose "Rechazo de reserva (Recomendado)" for the accounts error case.
- L3 (2026-12-07) Design:
  - Blocks:
    - A: transfers rejects (PASO 1-2);
    - B: accounts releases (3-7);
    - C: transfers closes the compensation (8-11);
    - D: accounts rejects the reservation (12-13);
    - E: transfers FAILED (14-17);
    - F: idempotency (18-20);
    - G: retries and DLQ (21-24);
    - H: outbox in transfers (25-26) and accounts (27).
  - Until block H, transfers publishes with `KafkaTransferEventPublisher`, which gets `creditRejected` in PASO 1 and in PASO 26 becomes `@Deprecated` + `@Alternative` (kept, not deleted; see L5).
  - Insufficient funds no longer reaches the DLQ. The DLQ demo for `transfers.events.dlq` becomes a `TransferCredited` without a reservation.
- L4 (2026-12-07) Evidence: the production build excludes Tema 11 (hidden), so the MDX was checked with `docusaurus build --dev`. Full replay running.
- L5 (2026-12-07) User: "no deberias borrar esto del codigo KafkaTransferEventPublisher para reemplazarlo por OutboxTransferEventPublisher, solo deprecarlo, seria interesante mantenerlo en el proyecto para que se pueda tener trazabilidad de la implementacion"
- L6 (2026-12-07) User: "lo mismo en el servicio de account con OutboxAccountEventPublisher"
- L7 (2026-12-07) Done:
  - transfers 2bfcecb: PASO 26.6 adds `@Alternative` + `@Deprecated(since = "session3")` to `KafkaTransferEventPublisher`.
  - accounts session3-live ca44fc0: `KafkaAccountEventPublisher` restored as `@Deprecated`. It no longer implements the port, whose new events are added live. session3 merge f49325d.
  - `livecode._segments`: a PASO block ends before a top-level type declaration.
  - Evidence: `test quarkusBuild` green on both, check 30 blocks 0 problems, `--quick` REPLAY OK, dev build SUCCESS. Full replay still pending.
- L8 (2026-12-07) User: "esto del account tambien podria ir en la clase deprecada para efecto ilustrativos de ir mostrando el pasoa paso [PASO 12.2 fundsRejected] y cuando lleguemos al outbpx mostrar como deprecar la clase que ya no se va usar"; chose "Igual que transfers (Recomendado)".
- L9 (2026-12-07) Done:
  - accounts session3-live 86c74cd: `KafkaAccountEventPublisher` active; `OutboxAccountEventPublisher` removed from the prebuilt part; table, repository and relay stay.
  - accounts session3 c655ece: Kafka gets PASO 4.2 and 12.2. PASO 27 creates the outbox publisher (27.1-27.6) and deprecates Kafka (27.7).
  - Guide: 27 PASOs; page 1 and diagram 03 updated.
  - Evidence: `test quarkusBuild` green on both, check 32 blocks 0 problems, `--quick` REPLAY OK, `diagrams:check` 28 up to date.
