# AGENTS.md

Instructions for AI coding agents working in this repository.

## Project

Docusaurus 3.9 documentation site for the ATOMKODE trainer (content mostly in Spanish).
Pages live in `docs/` and `blog/`, written in `.md` / `.mdx`. Diagrams are made
with Archify (see below); math (KaTeX) is not enabled.

```bash
npm install            # first time
npm start              # dev server with hot reload at http://localhost:3000
npm run build          # production build, also catches broken links and MDX errors
npm run diagrams:check # Archify diagrams in sync with their sources
```

## Skills

This repository versions its agent skills in `.claude/skills/`. Before writing
or editing documentation or diagrams, read the `SKILL.md` of every skill that
matches the task and follow it.

| Skill | Use when | File |
|---|---|---|
| `docusaurus-pro-docs` | Creating or editing any `.md`/`.mdx` page in `docs/` or `blog/`: architecture docs, API references, tutorials, runbooks, guides. Base rules and templates. | `.claude/skills/docusaurus-pro-docs/SKILL.md` |
| `docusaurus-section-enhancer` | Improving, restructuring or expanding an existing section, or creating a new didactic section for a topic. Depends on `docusaurus-pro-docs` and `docusaurus-diagrams`. | `.claude/skills/docusaurus-section-enhancer/SKILL.md` |
| `docusaurus-diagrams` | Any diagram on the site: architecture, flow, sequence, states, schema, hierarchy, timings. Mandatory Archify pipeline and project conventions; replaces Mermaid. | `.claude/skills/docusaurus-diagrams/SKILL.md` |
| `archify` | Authoring the Archify JSON itself (types, schemas, layout, repair). Vendored upstream v3.3.4; do not edit. | `.claude/skills/archify/SKILL.md` |
| `saga-live-coding` | Preparing a code day (sesión 2-10) of the Saga lab: Quarkus services on `sessionN` branches with numbered `SESIÓN N · PASO M` comments, and the matching Docusaurus topic generated from those branches. | `.claude/skills/saga-live-coding/SKILL.md` |

Each project skill folder also holds an `example.md` with sample requests.

## Diagrams

Every diagram is an Archify diagram. Do not add new Mermaid blocks; existing
ones are legacy and are migrated when their section is rewritten.

```bash
npm run diagrams:new -- <topic>/<slug> <type> "<Título>"  # scaffold diagrams/<topic>/<slug>.<type>.json
npm run diagrams:build -- <topic>/<slug>                   # validate + render static/diagrams/...html
npm run diagrams:check                                     # fail if a source changed without a rebuild
```

```mdx
<ArchifyDiagram id="<topic>/<slug>.<type>" />
```

`ArchifyDiagram` is global in MDX (no import). The full workflow, type choice,
props and lessons learned are in `.claude/skills/docusaurus-diagrams/SKILL.md`.
Reference page: `docs/backend-java-quarkus/09-patron-saga/02-coreografia-orquestacion.mdx`.

Generated files, never edited by hand: `static/diagrams/**` and
`src/components/ArchifyDiagram/diagrams.generated.json`. The build needs
Node 18+ and Chrome or Edge.

## Conventions

- Use Docusaurus admonitions (`:::tip`, `:::info`, `:::note`, `:::warning`), never `>` blockquotes, for highlighted ideas.
- Every code block declares its language.
- Never skip heading levels.
- After changing docs run `npm run build`; after changing diagrams also run `npm run diagrams:check`.
- Every topic of the sidebar is wrapped in `...topic('temaNN', {...})` and has an entry in `topics.ts`. A topic with `hiddenInProduction: true` shows in `npm start` but `npm run build` leaves it out (no sidebar entry, no pages).
