#!/usr/bin/env node
// Archify diagram pipeline for this site.
//
//   npm run diagrams:new   -- <topic>/<slug> <type> "<Título>"   scaffold a source
//   npm run diagrams:build [-- <filter>]                          render sources to HTML
//   npm run diagrams:check                                        verify HTML is up to date
//
// Sources:   diagrams/<topic>/<slug>.<type>.json
// Output:    static/diagrams/<topic>/<slug>.<type>.html
// Manifest:  src/components/ArchifyDiagram/diagrams.generated.json
//            (id -> title, type, src, source hash) read by <ArchifyDiagram id="..." />
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {dirname, join, relative, sep} from 'node:path';

const ROOT = process.cwd();
const SOURCES = join(ROOT, 'diagrams');
const OUTPUT_DIR = join(ROOT, 'static', 'diagrams');
const MANIFEST = join(ROOT, 'src', 'components', 'ArchifyDiagram', 'diagrams.generated.json');
const SKILL = process.env.ARCHIFY_SKILL_DIR || join(ROOT, '.claude', 'skills', 'archify');
const ARCHIFY = process.env.ARCHIFY_BIN || join(SKILL, 'bin', 'archify.mjs');
const LOCALE = 'es';

// Type router of the Archify skill: schema version and reference example per type.
const TYPES = {
  architecture: {version: 1, example: 'web-app.architecture.json', extra: {layout: {mode: 'auto'}, components: [], connections: []}},
  workflow: {version: 2, example: 'agent-tool-call.workflow.json', extra: {lanes: [], nodes: [], edges: []}},
  sequence: {version: 1, example: 'cache-miss-request.sequence.json', extra: {participants: [], messages: []}},
  dataflow: {version: 1, example: 'product-analytics.dataflow.json', extra: {stages: [], nodes: [], flows: []}},
  lifecycle: {version: 3, example: 'deployment-release.lifecycle.json', extra: {mainPath: [], states: [], transitions: []}},
  erd: {version: 1, example: 'orders.erd.json', extra: {entities: []}},
  class: {version: 1, example: 'payments.class.json', extra: {types: []}},
  tree: {version: 1, example: 'payment-platform.tree.json', extra: {nodes: []}},
  timeline: {version: 1, example: 'payment-incident.timeline.json', extra: {events: []}},
  waterfall: {version: 1, example: 'checkout-request.waterfall.json', extra: {spans: []}},
};

const posix = (path) => path.split(sep).join('/');
const fail = (message) => {
  console.error(message);
  process.exit(1);
};

// Line endings are normalised so the hash is stable across Windows and Unix checkouts.
const sourceHash = (file) =>
  createHash('sha256').update(readFileSync(file, 'utf8').replace(/\r\n/g, '\n')).digest('hex');

const walk = (dir) =>
  existsSync(dir)
    ? readdirSync(dir, {withFileTypes: true}).flatMap((entry) =>
        entry.isDirectory() ? walk(join(dir, entry.name)) : [join(dir, entry.name)],
      )
    : [];

function describe(file) {
  const match = file.match(/\.([a-z]+)\.json$/);
  if (!match || !TYPES[match[1]]) return null;
  const id = posix(relative(SOURCES, file)).replace(/\.json$/, '');
  return {
    file,
    id,
    type: match[1],
    output: `static/diagrams/${id}.html`,
    src: `/diagrams/${id}.html`,
  };
}

const listSources = () => walk(SOURCES).map(describe).filter(Boolean);

const readManifest = () => (existsSync(MANIFEST) ? JSON.parse(readFileSync(MANIFEST, 'utf8')) : {});

function writeManifest(manifest) {
  const sorted = Object.fromEntries(Object.keys(manifest).sort().map((key) => [key, manifest[key]]));
  mkdirSync(dirname(MANIFEST), {recursive: true});
  writeFileSync(MANIFEST, `${JSON.stringify(sorted, null, 2)}\n`);
}

const archifyVersion = () => {
  try {
    return JSON.parse(readFileSync(join(SKILL, 'skill-release.json'), 'utf8')).version;
  } catch {
    return 'unknown';
  }
};

function requireArchify() {
  if (!existsSync(ARCHIFY)) {
    fail(`Archify not found at ${posix(relative(ROOT, ARCHIFY))}. It is versioned in .claude/skills/archify; restore it or set ARCHIFY_BIN.`);
  }
}

// --- new ---------------------------------------------------------------------

function create([id, type, ...titleWords]) {
  const title = titleWords.join(' ').trim();
  if (!id || !type || !title || !/^[a-z0-9-]+(\/[a-z0-9-]+)+$/.test(id) || !TYPES[type]) {
    fail(`Usage: npm run diagrams:new -- <topic>/<slug> <type> "<Título>"
  id:   lowercase kebab-case path, e.g. kafka/consumer-groups
  type: ${Object.keys(TYPES).join(' | ')}`);
  }
  const file = join(SOURCES, `${id}.${type}.json`);
  if (existsSync(file)) fail(`${posix(relative(ROOT, file))} already exists.`);
  const {version, example, extra} = TYPES[type];
  const skeleton = {
    schema_version: version,
    diagram_type: type,
    meta: {title, output: `static/diagrams/${id}.${type}.html`, locale: LOCALE, quality_profile: 'showcase'},
    ...extra,
  };
  mkdirSync(dirname(file), {recursive: true});
  writeFileSync(file, `${JSON.stringify(skeleton, null, 2)}\n`);
  const rel = (path) => posix(relative(ROOT, path));
  console.log(`Created ${rel(file)}
Fill it in following:
  ${rel(join(SKILL, 'SKILL.md'))}
  ${rel(join(SKILL, 'references', 'authoring-defaults.md'))}
  ${rel(join(SKILL, 'schemas', `${type}.schema.json`))}
  ${rel(join(SKILL, 'examples', example))}  (shape only, not content)
Then: npm run diagrams:build -- ${id}
Embed: <ArchifyDiagram id="${id}.${type}" />`);
}

// --- build -------------------------------------------------------------------

function build([filter]) {
  requireArchify();
  const all = listSources();
  const selected = all.filter(({id}) => !filter || id.includes(filter));
  if (selected.length === 0) fail(filter ? `No diagram source matches "${filter}".` : 'No diagram sources in diagrams/.');

  const manifest = readManifest();
  const receipts = mkdtempSync(join(tmpdir(), 'archify-receipts-'));
  const version = archifyVersion();
  let failed = 0;

  for (const entry of selected) {
    const spec = JSON.parse(readFileSync(entry.file, 'utf8'));
    if (spec.meta?.output !== entry.output) {
      failed += 1;
      console.error(`FAIL  ${entry.id}\n      meta.output must be "${entry.output}"`);
      continue;
    }
    const result = spawnSync(
      process.execPath,
      [ARCHIFY, 'finalize', entry.type, posix(relative(ROOT, entry.file)), entry.output,
        '--quality', spec.meta.quality_profile || 'showcase', '--no-update-notice', '--json',
        '--out-dir', join(receipts, entry.id.replace(/\//g, '__'))],
      {cwd: ROOT, encoding: 'utf8', env: {...process.env, ARCHIFY_UPDATE_CHECK_DISABLED: '1'}},
    );
    // Receipts hold absolute local paths: keep them out of the published site.
    rmSync(join(ROOT, entry.output.replace(/\.html$/, '.delivery.json')), {force: true});

    let receipt = null;
    try {
      receipt = JSON.parse(result.stdout);
    } catch {}
    if (result.status === 0 && receipt?.ok) {
      manifest[entry.id] = {
        title: spec.meta.title,
        type: entry.type,
        src: entry.src,
        sourceSha256: sourceHash(entry.file),
        archify: version,
      };
      const hint = receipt.visualReviewRecommendation?.hints?.[0];
      console.log(`ok    ${entry.id}${hint ? `\n      review hint: ${hint}` : ''}`);
    } else {
      failed += 1;
      console.error(`FAIL  ${entry.id}`);
      const diagnostics = receipt?.diagnostics ?? [];
      if (diagnostics.length) diagnostics.forEach((d) => console.error(`      ${d.message ?? JSON.stringify(d)}`));
      else console.error((result.stderr || result.stdout || '').trim().split('\n').slice(-10).join('\n'));
    }
  }

  // Forget manifest entries whose source was deleted.
  const known = new Set(all.map(({id}) => id));
  for (const id of Object.keys(manifest)) if (!known.has(id)) delete manifest[id];
  writeManifest(manifest);
  rmSync(receipts, {recursive: true, force: true});
  if (failed) fail(`${failed} diagram(s) failed. Fix the source and rerun.`);
}

// --- check -------------------------------------------------------------------

function check() {
  const manifest = readManifest();
  const sources = listSources();
  const problems = [];
  for (const entry of sources) {
    const record = manifest[entry.id];
    if (!existsSync(join(ROOT, entry.output))) problems.push(`${entry.id}: missing ${entry.output}`);
    else if (!record) problems.push(`${entry.id}: not in the manifest`);
    else if (record.sourceSha256 !== sourceHash(entry.file)) problems.push(`${entry.id}: source changed since the last build`);
  }
  const known = new Set(sources.map(({output}) => output));
  for (const file of walk(OUTPUT_DIR)) {
    const output = posix(relative(ROOT, file));
    if (!known.has(output)) problems.push(`${output}: no source in diagrams/ (orphan output)`);
  }
  for (const id of Object.keys(manifest)) {
    if (!sources.some((entry) => entry.id === id)) problems.push(`${id}: manifest entry without source`);
  }
  if (problems.length) {
    fail(`Diagrams out of date:\n${problems.map((p) => `  - ${p}`).join('\n')}\nRun: npm run diagrams:build`);
  }
  console.log(`ok    ${sources.length} diagram(s) up to date`);
}

const [command, ...args] = process.argv.slice(2);
const commands = {new: create, build, check};
if (!commands[command]) fail('Usage: node scripts/diagrams.mjs <new|build|check> [...]');
commands[command](args);
