---
name: saga-live-coding
description: Builds one code day (sesión 2 to 10) of the Saga lab end to end - the Quarkus microservices on their session branches with numbered "SESIÓN N · PASO M" guide comments, and the matching Docusaurus topic (concepts, Archify diagrams, step-by-step guide generated from the branch). Use whenever the user asks to prepare, build, extend or fix a session/day/clase of the Saga training (transfers, accounts, orchestrator, Temporal, Restate, red-pagos), its live-coding code, its branches or its Docusaurus topic.
---

# Saga lab: live-coding sessions

One code day = two deliverables that must match line by line:

1. **Code**: the microservices on branch `sessionN`, with guide comments numbered in implementation order.
2. **Docs**: a new Docusaurus topic that explains the concepts and shows every file the instructor types, in the same order and with the same numbers. The instructor reads it on a second screen while live coding.

Read `docs/backend-java-quarkus/10-saga-sesion-02/` and `sessions/sesion-02.py` before starting: they are the reference implementation of this skill.

## Hard rules

- Never name the client institution nor its kind of entity. Write only "la institución", even though the plan PDF and the Excel name it.
- Commit only inside the backend session work the user authorized; push and remote creation only when the user asks. The docs repo commits only when asked.
- **Code always in English, comments in Spanish.** English for every identifier (packages, classes, methods, fields, records, enum values), REST paths, JSON fields, tables and columns, Kafka topics and channels, EventBus addresses, config keys, env vars, log and exception messages, test names and `@DisplayName`, error codes and special test accounts. Spanish only inside comments (`//`, `/** */`, `#` in properties, `--` in SQL), the `SESIÓN N · PASO M` guide comments, READMEs and the Docusaurus prose.
- Commit messages in English.
- Classes are 2 hours of live coding. Never start from zero: everything that is not the day's key idea is prebuilt in `sessionN-live`.
- **`sessionN-live` + the Docusaurus guide must give exactly `sessionN`, and the project must build and start after every PASO.** `scripts/replay.py` proves it; a day is not done until it prints `REPLAY OK`.
- Docs show the code of the branch, generated from git (`scripts/livecode.py`), never retyped.

## Source of truth

| What | Where |
|---|---|
| Plan per day (topic, verification, deliverable) | `TRAINER/PLAN/ATOMKODE-SAGA-JA/Plan de Capacitacion Saga.pdf`, `Plan_Estudio_Saga_10_sesiones.xlsx` |
| Domain, states, fault injection, four modes | `TRAINER/PLAN/ATOMKODE-SAGA-JA/prompt_laboratorio_saga.md` (use its domain; ignore its Maven/monorepo/Spanish-package choices, superseded below) |
| Theory already given (día 1) | `docs/backend-java-quarkus/09-patron-saga/` (Tema 9) |
| Reference services (scaffold, style) | `TRAINER/BACKEND/cja-msa-sc-security`, `cja-msa-sc-audit`, `cja-msa-pp-clients` |
| Lab services | `TRAINER/BACKEND/saga-infra`, `red-pagos`, `cja-msa-cr-accounts`, `cja-msa-cr-transfers`, later `cja-msa-cr-orchestrator`, `temporal-worker`, `restate-service` |

`TRAINER` = `C:\Users\XAVIER GARNICA\Desktop\ATOMKODE\TRAINER`.

## Day ↔ branch ↔ topic

| Día | Rama | Tema Docusaurus | Contenido (plan) |
|---|---|---|---|
| 1 | — | Tema 9 | Teoría |
| 2 | `session2` | Tema 10 | Base reactiva y coreografía: camino feliz |
| 3 | `session3` | Tema 11 | Coreografía: compensación, outbox, idempotencia Redis, reintentos y DLQ |
| 4 | `session4` | Tema 12 | Orquestador propio: máquina de estados, comando/respuesta, camino feliz |
| 5 | `session5` | Tema 13 | Orquestador: compensación inversa, idempotencia y DLQ en accounts, auditoría de la saga (`saga_step`) |
| 6 | `session6` | Tema 14 | Fallos y observabilidad (OpenTelemetry, Jaeger) en ambas variantes |
| 7 | `session7` | Tema 15 | Temporal: workflow y activities, reintentos y timeouts |
| 8 | `session8` | Tema 16 | Temporal: Saga, queries, signals, fallos del worker |
| 9 | `session9` | Tema 17 | Restate: handler durable y objeto virtual por cuenta |
| 10 | `session10` | Tema 18 | Taller de cierre: comparación de las cuatro variantes |

## Repositories and branches

One Gradle repo per service under `TRAINER/BACKEND`, prefix `cja-msa-cr-` (cr = core) plus the English service name, like the reference repos (`cja-msa-cr-accounts`, `cja-msa-cr-transfers`, `cja-msa-cr-orchestrator`). `red-pagos` and `saga-infra` keep their names without prefix; the code inside `red-pagos` is English too (package `paymentnetwork`, `POST /credits`).
Every repo (services, `red-pagos`, `saga-infra`) has a remote `origin` in the GitHub organization `teamdroid-trainer`, private like the other service repos. A new repo is created there with `gh repo create teamdroid-trainer/<repo> --private --source . --remote origin`, and branches are pushed with `git push -u origin --all`, only when the user asks.

| Branch | Content |
|---|---|
| `main` | Base before the first code day (same commit as `session2-live`) |
| `sessionN` | Complete code of day N: `session(N-1)` + what is prebuilt for day N + the live code, with the `SESIÓN N · PASO M` guide comments |
| `sessionN-live` | Parallel branch of `sessionN` **without the live code**. The trainer types the live code on it during the class, following the Docusaurus guide, until it equals `sessionN`. Compiles, starts and its tests pass |

`git diff sessionN-live sessionN` is exactly the live code: only what the guide's blocks add. `sessionN-live` has **no placeholder comments** (no `Aquí va ...` lines): where each block goes is said by the guide ("Crea el archivo", "Agrega las líneas resaltadas", "Agrega al final de `application.properties`").

Build day N: `git checkout -b sessionN-live sessionN-1` (day 2 starts from `main`), add the prebuilt part, commit; `git checkout -b sessionN`, add the live part, commit. A later fix to the prebuilt part goes on `sessionN-live` (worktree, commit) and is merged into `sessionN` (`git merge --no-ff -X ours` when it touches lines the live code replaced; check `git diff <old sessionN> sessionN` changes only what you meant). Services a day does not touch still get both branches (pointing at the previous state), so every repo has every session branch.

Rules that keep the replay exact (the guide is applied literally):
- Live `.properties` sections go at the **end** of the file, in PASO order, separated by one blank line, and `sessionN-live` ends right before them.
- A Java block is always the whole file. A file the class touches twice shows first a `versión del PASO K` (`upto=K`) and later the whole file with the new lines highlighted.
- An implementation replaced by a new one is never deleted: keep it for traceability, marked `@Deprecated(since = "sessionN")`. If it still implements the port, add `@Alternative` too, so CDI injects only the new one. In live code this is an additive edit: the PASO comment goes between `@ApplicationScoped` and the new annotations (session 3: `KafkaTransferEventPublisher` in PASO 26, `KafkaAccountEventPublisher` in PASO 27). Until then the old class stays active and gets the port's new methods live, so the class shows the step-by-step history.
- A file the guide edits and a later PASO deletes (avoid it, see above) is no longer in `sessionN`: build `sessionN` as first-parent commits (for example one commit before the block that deletes it) and render the edit from that commit with `ref=L.commit_before(BACKEND, alias, BRANCH, '<subject>')`. `livecode check` accepts a block of a deleted file when it matches one of those commits. Rebuilding `sessionN` keeps the old history with `git merge -s ours <old sessionN>`, so the push needs no force.
- Every intermediate state must build and start: a channel configured in properties before its emitter or consumer exists must still start, a class must not reference a type a later PASO creates.
- Edits are additive: a block minus its highlighted lines must equal the file before the PASO (blank lines and imports ignored; only a line end of `;` `)` `,` may change). Shape the prebuilt code for growth: a `default` case where cases will be added, a `Uni` kept in a variable (`processing = ...; return processing;`) where steps will wrap it, blank lines between the cases.
- A PASO segment starts at its comment and ends at a blank line, the next PASO comment, a `default`, or the closing `}` of a block it opened (brace depth). A PASO may hold several code blocks (an interface method and its implementation); the replay builds after all of them.
- An edit block only adds lines: the block minus its highlighted lines (and imports and blank lines) must equal the file before the PASO. To change a chain of calls additively, build it in a variable and add layers (`Uni<Void> processing = react(event);` then a PASO adds `processing = onlyOnce(event, processing);`). Keep each PASO's lines in their own blank-line-separated block.
- A PASO may delete a whole file (replaced by another adapter of the same port) or one line of `application.properties` (for example `failure-strategy=ignore` before the DLQ block). The guide says so with `delete()` / `drop()`; nothing else may disappear.
- In `sessionN-live`, the inline `// PASO M.K` markers of earlier sessions become plain comments (the `SESIÓN N · PASO M` headers stay), so the PASO numbers of two sessions never collide in `upto`/`highlight`.

## Service conventions (from the reference services)

- Quarkus `3.34.1` (BOM in `gradle.properties`), Java 21 toolchain, Gradle 9 Kotlin DSL, Lombok `1.18.42`, MapStruct `1.6.3`, ArchUnit `1.4.1`. Copy `build.gradle.kts`/`settings.gradle.kts`/wrapper from `cja-msa-cr-accounts`.
- Packages `cja.msa.cr.<service>` (`accounts`, `transfers`, `orchestrator`): `domain/{model,exception}`, `application/{port/in,port/out,service}`, `infrastructure/{adapters/in/{rest,kafka,eventbus},adapters/out/{persistence,kafka,rest,redis},contract}`.
- Domain: plain Java + Lombok (`@Getter @Builder @AllArgsConstructor`), behaviour methods that validate state transitions. No Quarkus, Jakarta, Kafka, Hibernate (ArchUnit test enforces it).
- Use cases: `XxxUseCase` interface with nested `record Command`; `XxxService` with `@ApplicationScoped @RequiredArgsConstructor`, constructor-injected ports; `@WithTransaction` when it only touches the DB; no transaction around calls to third parties.
- Persistence adapters implement the port and `PanacheRepositoryBase`, use `Panache.withSession`/`withTransaction` (they join the use case's transaction), MapStruct mapper `componentModel = JAKARTA_CDI`.
- Sessions 2-3 (choreography): entry adapters never call use cases directly: Kafka/REST → `eventBus.request(ADDRESS, command)` → `@ConsumeEvent(ADDRESS)` adapter → use case. Addresses are constants in the eventbus adapter (`accounts.reserve-funds`).
- From session 4 on (the user asked for it): new code does not use the EventBus. Kafka and REST adapters call the use case directly; a reactive `@Incoming` method runs on the Vert.x context, so Hibernate Reactive works there. A command consumer is `@Incoming` + `@Outgoing` and returns `Uni<Record<transferId, reply>>`; returning `null` publishes nothing.
- Modes: `accounts` and `transfers` are the same services in every mode. No profile = choreography. The Quarkus profile `orchestration` (`QUARKUS_PROFILE=orchestration`) turns off the choreography (`%orchestration.saga.events.enabled=false` and the event channels `enabled=false`) and turns on the command channels (`enabled=false` by default, `%orchestration....enabled=true`). The `SRMSG00207` warning of the disabled channel is expected.
- Events: `infrastructure/contract/XxxEvent.java` sealed interface + nested records (`TransferRequested`, `FundsReserved`...), Jackson `"type"` discriminator, `Unknown` default; identical copy in every service; `EventContractTest` pins the JSON. Topics `transfers.events`, `accounts.events` (`.dlq`), `accounts.commands`, `transfers.commands`, `saga.replies`. Kafka key = `transferId`; every event carries `messageId`.
- Config: every external endpoint is `${ENV:local-default}` (DB_URL, DB_USER, DB_PASSWORD, DB_SCHEMA_STRATEGY, KAFKA_BOOTSTRAP_SERVERS, PAYMENT_NETWORK_URL, ACCOUNTS_URL, REDIS_HOSTS...). Dev Services off. Databases `db_cr_<service>`. Ports: accounts 8081, transfers 8082, orchestrator 8083, red-pagos 8090; Postgres 5440, Kafka 9092, Kafka UI 8091, Redis 6379, Redis UI 8092, Jaeger 16686. Kafka and Redis always run on their default ports.
- Logs with a bracketed prefix that tells the story: `[KAFKA] ->`, `[KAFKA] <-`, `[EVENTBUS]`, `[REST] ->`, `[SAGA]`, `[NO SAGA]`, `[PAYMENT-NETWORK]`; the message after the prefix in English.
- Tests that need no infrastructure: domain JUnit, contract test, ArchUnit. `./gradlew test` must pass on both branches.

## Test data of the lab

- Accounts of the institution: `001-0001` (1000), `001-0002` (500), `001-0003` (50). Never use them as targets of `red-pagos`.
- `red-pagos` is the interbank network: target accounts belong to other institutions, format `<institution, 3 digits>-<account, 10 digits>`. `002-1234567890` is accepted, the prefixes `FAIL-` and `SLOW-` inject the demo failures: `FAIL-002-1234567890` answers `422 ACCOUNT_NOT_FOUND`, `SLOW-002-1234567890` answers late (`transfers` answers `504 PAYMENT_NETWORK_TIMEOUT`), `001-...` answers `422 SAME_INSTITUTION`.

## Guide comments (the most important part)

Every class, interface, record, method or config block written live carries its step number, in the order the instructor types it. Numbering is global for the session and follows the saga flow, switching services when the flow does.

```java
/**
 * ════════════════════════════════════════════════════════════════
 * SESIÓN 2 · PASO 9 · accounts-service
 * Caso de uso T1: reservar fondos.
 * ════════════════════════════════════════════════════════════════
 * Why it exists, in one or two lines.
 */
public class ReserveFundsService implements ReserveFundsUseCase {

    // PASO 9.1 — Dependencias: solo puertos de salida
    ...
        // PASO 9.2 — Buscar la cuenta origen
```

- Header `SESIÓN N · PASO M · <service>-service` on each new type; `/** PASO M.K — ... */` on interface methods and record components; `// PASO M.K — ...` before each meaningful line group.
- A file touched again later gets the later number on the added lines (`// PASO 19.1 — Nueva dirección para T3`). Keep those additions in their own blank-line-separated block: the generator relies on it.
- Properties: `# -- SESION N - PASO M - <que> --` then `# M.1 ...` lines. `.properties` files are pure ASCII: IntelliJ reads them as ISO-8859-1 and ignores the `.editorconfig` charset, so comments go without accents (`sesion`, `conexion`) and values use `\uXXXX` escapes (`institución`). Every repo still has `.editorconfig` (`charset = utf-8`) for the other files.
- Prebuilt code gets normal Javadoc, never PASO numbers.
- Group steps in blocks of 3-7 steps that end with something visible (a message in Kafka UI, a state in `GET`), so the class can verify after each block.

## Docusaurus topic for day N

Folder `docs/backend-java-quarkus/<NN>-saga-sesion-<NN>/`, ids `sNN-...`, sidebar category `Tema <T> - SAGA: <tema>` added to `sidebars.ts` after the previous topic, wrapped in `...topic('tema<T>', {...})`, and its entry in `topics.ts` (`docsDirs` = the folder, `hiddenInProduction: true` until the user says to publish it). Three pages:

1. `01-...mdx` Punto de partida: objective, 2-hour agenda table, architecture diagram of the day, lab interfaces (URLs and ports), service architecture, what is prebuilt vs live, the demo that motivates the day.
2. `02-...mdx` Concepts the live code uses, with diagrams and tables (follow `docusaurus-pro-docs` and `docusaurus-diagrams`).
3. `03-live-coding-...mdx` **Generated** by `sessions/sesion-NN.py`: diagram mapping arrows to step blocks, one `###` per PASO with 1-3 sentences and the code, an `:::info Verifica el bloque X` after each block, final verification table, "Lo que todavía falta" (bridge to the next day), troubleshooting table.

The docs never mention code comments, PASO comments or branches (no "each step matches the comment `SESIÓN N · PASO M`", no "the code is the one of branch `sessionN`", no block titles like "reemplaza el comentario del PASO M"). Page 3 opens by explaining what the session builds: the flow the live code adds, step by step, and how the blocks are grouped. The code blocks themselves keep the code as it is.

The docs never include a "Repositorios y ramas" section, nor a "Antes de empezar" / setup section (checkout of branches, `docker compose up`, `./gradlew quarkusDev`, "Si te pierdes" tips): branches and setup live in the READMEs of the repos.

In the prose, name services by their code name in backticks (`accounts`, `transfers`) and use the English identifiers of the code; explain in Spanish.

Diagrams go to `diagrams/saga-sesion-NN/` (Archify, `npm run diagrams:new|build`). Sequence participants: at most 5, short sublabels (about 22 characters) or the build rejects them.

### Generating the live-coding page

Copy `sessions/sesion-02.py` to `sessions/sesion-NN.py` and edit the narrative. Helpers in `scripts/livecode.py`:

| Call | Shows |
|---|---|
| `new(alias, rel)` | "Crea el archivo" + whole file from `sessionN` |
| `new(alias, rel, upto=K, title_suffix=' · versión del PASO X')` | "Crea el archivo" + file without the PASO blocks greater than K (first appearance of a file revisited later) |
| `edit(alias, rel, highlight=[K])` | "Agrega las líneas resaltadas" + whole file, PASO K lines highlighted (an existing or revisited file) |
| `props(alias, start_marker, end_marker, suffix)` | "Agrega al final de `application.properties`" + that block |
| `delete(alias, rel)` | "Borra el archivo `alias › rel`." (define it in the session generator, see `sesion-03.py`) |
| `drop(alias, line)` | "Borra la línea `line` de `application.properties` de `alias`." (same) |

Every code block of the page goes through one of these: the lead-in sentence is what tells the trainer where the block goes.

Code-block titles are `<alias> › <path>`; aliases are in `REPOS` (add new services there).

```bash
python .claude/skills/saga-live-coding/sessions/sesion-NN.py "C:/Users/XAVIER GARNICA/Desktop/ATOMKODE/TRAINER/BACKEND"
python .claude/skills/saga-live-coding/scripts/livecode.py check docs/backend-java-quarkus/<folder>/<page>.mdx "<BACKEND>" sessionN
```

Set `PYTHONIOENCODING=utf-8` on Windows. Run `check` on all three pages: any block titled `<alias> › <path>` must match the branch.

## Verification before reporting a day as done

1. `./gradlew test` green on `sessionN-live` and `sessionN` of every touched repo.
2. Replay the guide on `sessionN-live` (Docker needed; it never touches the running lab, ports or checkouts):
   ```bash
   PYTHONIOENCODING=utf-8 python .claude/skills/saga-live-coding/scripts/replay.py docs/backend-java-quarkus/<folder>/03-live-coding-<...>.mdx "<BACKEND>" N --services red-pagos [--profile orchestration]
   ```
   First run it with `--quick`: it applies the guide without Docker or builds and checks the operations and the final diff in a minute. Then the full run: it starts `scripts/verify-infra.compose.yml` (Postgres 5441, Kafka 19192, Redis 16379, removed at the end), builds and starts every service of `sessionN-live`, applies each PASO and builds and starts the touched service again (no `ERROR` in the log), checks the result equals `sessionN`, runs `./gradlew test`, and runs `sessions/sesion-NN-e2e.py` (write one per day: the "Verifica" boxes as HTTP assertions). About 25 minutes: run it in the background. It must print `REPLAY OK`.
3. `saga-infra`: `docker compose up -d`, then run the services from `sessionN` (`./gradlew quarkusBuild` + `java -jar build/quarkus-app/quarkus-run.jar`, or `quarkusDev`) and execute `saga-infra/http/sesion-NN.http`: every "Verifica" box of the guide must hold. Kafka (9092) and Redis (6379) run on their default ports: if other Docker containers hold them, stop those containers (`docker ps --filter publish=9092 --filter publish=6379`, `docker stop <name>`) and start ours; tell the user which ones you stopped.
4. `livecode.py check` on the three pages, `npm run diagrams:check`, `npm run build`.
5. Stop the services you started.

Windows quirks: Archify builds can fail with "Browser cleanup could not safely finish": set `TMP`/`TEMP` to the session scratchpad and retry the single diagram. Console output of `java -jar` is cp1252: accents look broken in redirected logs only.

## New service checklist (orquestador, temporal-worker, restate-service)

- Repo `cja-msa-cr-<name>` with the same scaffold, `README.md`, branches from the day it appears (earlier session branches are not needed for a repo that did not exist yet; say so in its README).
- Add its database to `saga-infra/postgres/01-databases.sql` and topics to `kafka-init` in the `sessionN-live` of `saga-infra` (and to `scripts/verify-infra.compose.yml`).
- Add its alias to `PORTS` and `DATABASES` in `scripts/replay.py`.
- Add its alias to `REPOS` in `scripts/livecode.py`.
