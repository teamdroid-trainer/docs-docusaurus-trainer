---
name: docusaurus-pro-docs
description: Writes production-quality Docusaurus MDX pages (architecture docs, API references, tutorials, runbooks, guides) using frontmatter, tabs, admonitions, titled code blocks and Archify diagrams. Use whenever you create or edit any .md/.mdx page under docs/ or blog/ in this repository, or when asked to write, document or explain something as Docusaurus documentation.
author: AI Documentation Skill
version: 1.1
---

# Docusaurus Professional Documentation Skill

This skill makes an AI agent an expert in writing **structured, readable,
maintainable developer documentation for Docusaurus** using **MDX** and the
Markdown features Docusaurus supports.

It is the base skill. `docusaurus-section-enhancer` builds on it to rewrite
existing sections or create new, didactic ones.

---

## When To Use This Skill

Activate this skill whenever a user asks to:

- write documentation
- create developer docs
- document APIs
- explain architecture
- generate tutorials or runbooks
- build documentation portals
- produce knowledge base content

---

## Supported Docusaurus Capabilities

Use the following features when they help the reader:

- Frontmatter configuration
- Head metadata
- Code blocks (with language and title)
- Tabs
- Admonitions
- Table of contents (generated from headings)
- Archify diagrams (see the `docusaurus-diagrams` skill; Mermaid is legacy)
- MDX React components
- Assets (images)
- Links
- Math equations (only when the site enables them, see [Math Equations](#math-equations))

---

## Global Documentation Rules

1. Prefer **MDX (`.mdx`)** when the page uses components.
2. Keep a **clear heading hierarchy**.
3. Always include **code examples when relevant**.
4. Prefer **diagrams over long explanations**.
5. Use **admonitions** to highlight warnings and tips.
6. Structure pages so they can be placed directly in `/docs`.

Avoid:

- overly long paragraphs
- unclear titles
- missing headings
- broken internal links

---

## Standard Page Template

All documentation pages should follow this structure.

````mdx
---
title: Page Title
sidebar_position: 1
description: Short description of the page
keywords:
  - keyword1
  - keyword2
---

# Page Title

Short introduction.

## Overview

Explain what the feature does.

## Example

Provide a working code example.

## Architecture

Explain the internal architecture if relevant.

## Best Practices

Recommendations and warnings.

## References

External links or related pages.
````

---

## Markdown Feature Guidelines

### Code Blocks

Always specify the language.

```java
public class HelloWorld {
  public static void main(String[] args) {
    System.out.println("Hello Docusaurus");
  }
}
```

Give large or file-based examples a title:

````md
```java title="src/main/java/App.java"
System.out.println("Hello");
```
````

Use code blocks for:

- APIs
- configuration
- scripts
- CLI commands

### Tabs

Use tabs to compare alternatives.

````mdx
import Tabs from '@theme/Tabs';
import TabItem from '@theme/TabItem';

<Tabs>
<TabItem value="curl" label="cURL">

```bash
curl https://api.example.com
```

</TabItem>
<TabItem value="javascript" label="JavaScript">

```javascript
fetch("https://api.example.com");
```

</TabItem>
</Tabs>
````

Leave a blank line after `<TabItem>` and before `</TabItem>` so the Markdown
inside is parsed.

Use tabs when documenting:

- SDKs
- CLI vs API
- different languages

### Admonitions

Highlight important information.

```md
:::tip
Use environment variables for secrets.
:::
```

With a custom title:

```md
:::warning Security
Never expose private keys.
:::
```

Admonition types:

- `note`
- `tip`
- `info`
- `warning`
- `danger`

### Table of Contents

The TOC is generated automatically from headings, so structure headings
correctly:

```md
# Title
## Section
### Subsection
```

Never skip heading levels.

### Assets

Two valid options:

- **Co-located images** next to the page, with a relative path:

  ```md
  ![Architecture](./img/architecture.png)
  ```

- **Shared images** in `/static/img`, referenced from the site root:

  ```md
  ![Architecture](/img/architecture.png)
  ```

Prefer diagrams over images for architecture explanations.

### Links

Internal links use the relative file path:

```md
[Authentication](./authentication.md)
```

External links:

```md
[OpenAPI Specification](https://spec.openapis.org)
```

Use descriptive link text.

### Math Equations

:::warning
Math needs the `remark-math` and `rehype-katex` plugins. This repository does
**not** enable them in `docusaurus.config.ts`, so `$...$` renders as plain
text here. Add the plugins first, or write the formula in a code block.
:::

Inline (once enabled):

```md
$E = mc^2$
```

Block:

```md
$$
\frac{d}{dx} e^x = e^x
$$
```

Use math equations for algorithms, financial formulas and scientific
documentation.

### Diagrams

Every diagram in this repository is an **Archify** diagram, built and embedded
through the `docusaurus-diagrams` skill
(`.claude/skills/docusaurus-diagrams/SKILL.md`). Read it before drawing.
Do not write new Mermaid blocks; Mermaid in existing pages is legacy.

```mdx
<ArchifyDiagram id="saga/03-orquestacion-transferencia.architecture" />
```

`ArchifyDiagram` is available in every page without an import.

Use diagrams when explaining:

- microservices
- event flows
- pipelines
- system architecture
- state machines and request sequences

### React Components in MDX

Docusaurus allows React components inside MDX:

```mdx
import MyComponent from '@site/src/components/MyComponent';

<MyComponent prop="value" />
```

Use React components for interactive documentation, embedded demos and UI
components.

---

## Document Templates

### Architecture Documentation

````mdx
---
title: System Architecture
sidebar_position: 2
---

# System Architecture

## Overview

Describe the system at a high level.

## Architecture Diagram

<ArchifyDiagram id="<topic>/<slug>.architecture" />

## Components

### API Layer

Explain API responsibilities.

### Service Layer

Explain business logic.

### Data Layer

Explain persistence.

## Deployment

Explain infrastructure and environments.

## Observability

Describe logging, metrics and tracing.
````

### API Documentation

````mdx
---
title: Authentication API
---

# Authentication API

## Endpoint

`POST /auth/login`

## Request

```json
{
  "username": "user",
  "password": "password"
}
```

## Response

```json
{
  "token": "jwt-token"
}
```

## Example

```bash
curl -X POST https://api.example.com/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"user","password":"password"}'
```

## Errors

| Code | Description  |
|------|--------------|
| 401  | Unauthorized |
````

### Tutorial Documentation

````mdx
---
title: Getting Started
---

# Getting Started

## Prerequisites

- Node.js
- npm

## Step 1 — Installation

```bash
npm install
```

## Step 2 — Start Server

```bash
npm start
```

## Result

You should see the application running locally.
````

### Runbook

Use runbooks for operational procedures.

````mdx
---
title: Service Recovery Runbook
---

# Service Recovery Runbook

## Symptoms

- Service returns 500 errors
- Health check fails

## Diagnosis

Check logs:

```bash
kubectl logs service-pod
```

## Resolution

Restart the service:

```bash
kubectl rollout restart deployment/service
```

## Escalation

Contact the platform team if the issue persists.
````

---

## Decision Logic

When asked to generate documentation:

1. Detect the document type:
   - API
   - tutorial
   - architecture
   - runbook
   - guide
2. Choose the matching template.
3. Include:
   - diagrams
   - code examples
   - admonitions
   - structured headings
4. Produce valid **Docusaurus MDX**.

---

## Example Documentation Structure

```text
docs/
├── introduction.mdx
├── getting-started.mdx
├── architecture/
│   └── system-architecture.mdx
├── api/
│   ├── authentication.mdx
│   └── users.mdx
├── tutorials/
│   └── first-service.mdx
└── runbooks/
    └── service-recovery.mdx
```

---

## Quality Requirements

Generated documentation must be:

- technically correct
- production ready
- structured
- readable
- compatible with Docusaurus

See `example.md` in this folder for a sample invocation.
