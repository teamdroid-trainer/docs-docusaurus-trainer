---
name: docusaurus-diagrams
description: Creates every diagram of this Docusaurus site with Archify (architecture, workflow, sequence, dataflow, lifecycle/state, ERD, class, tree, timeline, waterfall) through the project pipeline (npm run diagrams:new / diagrams:build / diagrams:check) and embeds it with <ArchifyDiagram id="..." />. Use whenever a docs or blog page needs a diagram, flow, architecture view, sequence, state machine or schema, when adding or editing a Mermaid block, or when another skill asks for a diagram. Mermaid is legacy here; do not add new Mermaid diagrams.
author: AI Documentation Skill
version: 1.0
dependencies:
  - archify
---

# Docusaurus Diagrams with Archify

Every diagram on this platform is an **Archify** diagram. Archify turns a typed
JSON source into a validated, interactive HTML viewer (hover, focus, route
tracing, light/dark themes, PNG/SVG export). The project pipeline wraps it so
nobody reinvents paths, embedding or theme handling.

Read these before writing a diagram:

1. This file (project rules and pipeline).
2. `.claude/skills/archify/SKILL.md` (how to author Archify JSON).
3. `.claude/skills/archify/references/authoring-defaults.md`.

The Archify skill is vendored and versioned in `.claude/skills/archify/`.
Never edit its files; see [Updating Archify](#updating-archify).

---

## Rules

- **Archify only.** Do not add new ` ```mermaid ` blocks, images of diagrams or ASCII art diagrams.
- **Legacy Mermaid.** Existing Mermaid diagrams stay until their section is rewritten; when you rewrite or substantially enhance a section, migrate its Mermaid diagrams to Archify (Archify's SKILL.md has a "Mermaid input" mapping).
- **One source of truth.** Edit only `diagrams/**/*.json`. Never hand-edit `static/diagrams/**` or `src/components/ArchifyDiagram/diagrams.generated.json`; both are generated.
- **No `.archify/` scratch folders.** This project fixes the location: ignore the Archify skill's default `.archify/<type>-<slug>-<timestamp>/` folder.
- **Language.** Labels, sublabels, cards and explanations in Spanish; keep product, code, protocol, topic, class and API names exactly as in the code (`Order Service`, `saga.replies`, `POST /orders`).

---

## Pipeline

| Step | Command | Result |
|---|---|---|
| 1. Scaffold | `npm run diagrams:new -- <topic>/<slug> <type> "<Título>"` | `diagrams/<topic>/<slug>.<type>.json` with `meta` already set |
| 2. Author | edit the JSON | following Archify's SKILL.md, schema and example |
| 3. Build | `npm run diagrams:build -- <topic>/<slug>` | `static/diagrams/<topic>/<slug>.<type>.html` + manifest entry |
| 4. Embed | `<ArchifyDiagram id="<topic>/<slug>.<type>" />` | interactive viewer in the page |
| 5. Verify | `npm run diagrams:check` and `npm run build` | sources and HTML in sync, MDX valid |

- `<topic>` is the docs section in kebab case (`saga`, `kafka`, `cache-redis`); `<slug>` names the diagram (`03-orquestacion-transferencia`).
- The diagram id is the source path under `diagrams/` without `.json`, e.g. `saga/03-orquestacion-transferencia.architecture`.
- `diagrams:build` runs Archify `finalize`: schema validation, layout composition, artifact check and a real-browser check (needs Chrome or Edge). Any failure prints the diagnostic and exits non-zero. Without a filter it rebuilds everything.
- `diagrams:check` is fast and needs no browser: it fails when a source changed after its last build, an HTML is missing, or an output has no source.

### Meta fields

`diagrams:new` writes these; keep them:

```json
"meta": {
  "title": "Título visible del diagrama",
  "output": "static/diagrams/<topic>/<slug>.<type>.html",
  "locale": "es",
  "quality_profile": "showcase"
}
```

`meta.output` must match the file path or the build refuses it. Omit
`viewBox`, `animation`, `visual_preset`, `subtitle` and `column_fit` unless a
measured problem requires them (Archify's authoring defaults explain why).

---

## Choosing the type

| The section explains… | Type |
|---|---|
| Services, components, infrastructure, who talks to whom | `architecture` |
| A process, pipeline, CI/CD, runbook, approval steps | `workflow` |
| A request or message exchange over time, including failures and compensations | `sequence` |
| Where data goes: ETL, lineage, event streams to consumers | `dataflow` |
| States of an entity and their transitions (order, saga, circuit breaker) | `lifecycle` |
| Tables, keys and relationships | `erd` |
| Classes, interfaces and their relationships | `class` |
| A hierarchy: modules, packages, capabilities | `tree` |
| Timestamped events (incident, release history) | `timeline` |
| Where the time went in one request (spans) | `waterfall` |

Unsure? `node .claude/skills/archify/bin/archify.mjs guide "<scenario>" --json`.

A concept usually needs two or three diagrams, not one: for example architecture
(the parts), sequence (the happy path and the failure path) and lifecycle (the
states). See `docs/backend-java-quarkus/09-patron-saga/02-coreografia-orquestacion.mdx`.

---

## Embedding

`ArchifyDiagram` is registered globally (`src/theme/MDXComponents.tsx`): no
import is needed in `.md` or `.mdx`.

```mdx
<ArchifyDiagram id="saga/03-orquestacion-transferencia.architecture" />
```

| Prop | Default | Use |
|---|---|---|
| `id` | required | Diagram id from the manifest |
| `title` | `meta.title` | Override the caption |
| `minHeight` | `480` | Height reserved before the diagram measures itself; set it near the real height to avoid layout shift |
| `compact` | `false` | Hide the viewer toolbar and cards; keeps diagram and legend. Use for small supporting diagrams |

If a page fails with "Expected component `ArchifyDiagram` to be defined", the
dev server was started before `src/theme/MDXComponents.tsx` existed (for
example after pulling it): restart `npm start`. Docusaurus resolves `src/theme`
overrides only at startup.

The component already handles: light/dark sync with the site theme (in place,
no reload), automatic height, a **Pantalla completa** button, a **Nueva
pestaña** link, and a visible error box when the id does not exist.

Place the diagram where the reader needs it: the first section of a page
usually opens with its main diagram (visual first), and the text that follows
must still state the key facts, because the diagram complements it.

---

## Authoring lessons from this project

- **Legend wording.** In `sequence` and `dataflow` the legend names arrow variants with fixed meanings (`security` reads "seguridad" or "política / PII", `dashed` reads "traza asíncrona" or "lote asíncrono"). When a variant means something else, rename it in `meta`: `"legend": {"entries": {"security": {"label": "compensación / rechazo"}}}`. In `architecture`, `workflow` and `lifecycle` the legend names node or state types instead; rename those entries the same way when the default word misleads.
- **Sequence notes need room.** A note under a message needs 44px (1 line), 55px (2) or 66px (3) before the next message. The build prints the exact `y` to use; shift later messages, segments and activations together.
- **Narrow column.** The docs column is about 800px wide. Sequences with more than five participants and long lifecycles become small: keep labels short, split a long flow into two diagrams, and rely on **Pantalla completa** for detail.
- **Architecture layout.** Start with `"layout": {"mode": "auto"}` and no positions. A build "review hint" about extra bends is optional; fix only crossings that break the reading path.
- **Execution order on arrows.** Archify has no native step numbers on connections. Prefix the label with the step: `"label": "3 · ReservarFondos"`. Reuse one arrow for two steps when the same pair talks twice (`"2 · Solicitada · 6 · Acreditada"`), letter compensations `C1`, `C2`, and add a short table under the diagram that walks the numbers. Lifecycle states have a `step` field (`"01"`).
- **Explanations.** Add `explanation` (plain text, up to 1200 chars) to the two or three key nodes; readers open it from the node's Passport.
- **Cards.** Two or three cards (`cyan`, `rose`, `amber`…) summarise what the diagram teaches. Do not repeat what the arrows already say.
- **Hosting.** Some hosts (including `docusaurus serve`) redirect `x.html?query` to `x` and drop the query; the component configures the viewer directly, so never rely on URL parameters in links you write.

---

## Updating Archify

The vendored version is in `.claude/skills/archify/skill-release.json`.

1. Replace `.claude/skills/archify/` with the `archify/` folder of the new upstream tag from https://github.com/tt-a1i/archify (do not merge by hand).
2. `node .claude/skills/archify/bin/archify.mjs doctor`
3. `npm run diagrams:build` (all diagrams), then `npm run diagrams:check` and `npm run build`.
4. Review the pages with diagrams in `npm start`, light and dark.
5. Commit the skill, regenerated HTML and manifest together.
