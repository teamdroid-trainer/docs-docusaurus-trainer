"""Replays a live-coding guide on the `sessionN-live` branches, as the trainer would.

    python replay.py <guide.mdx> <backend-root> <N> [--services red-pagos,...] [--profile orchestration] [--keep]

What it proves, in this order (exit code 0 only if all of it holds):
1. The untouched `sessionN-live` of every service builds and starts.
2. Every `### PASO M` of the guide, applied in order on fresh worktrees of
   `sessionN-live`, leaves each service it touched building and starting
   (`quarkusBuild`, then `java -jar` against verify-infra.compose.yml, no ERROR
   in the log). Quarkus dev mode never breaks between two steps.
3. After the last PASO every repo is identical to `sessionN` (`git diff` empty).
4. `./gradlew test` is green on every replayed repo.
5. If `sessions/sesion-NN-e2e.py` exists, its `run(urls)` passes against the
   replayed services.

How the guide is applied (the guide must follow these rules). Every code
block is preceded by its lead-in sentence, which says what to do with it:
- "Crea el archivo en `x`:" creates the file; it must not exist yet;
- "Agrega las líneas resaltadas; ...:" replaces the file with the block, and the
  block without its highlighted lines (and imports) must be the current file:
  the trainer only types the highlighted lines;
- "Agrega al final de `application.properties` de `x`:" appends the block after
  one blank line;
- "Borra el archivo `x › path`." deletes a file that exists;
- "Borra la línea `...` de `application.properties` de `x`." deletes that line,
  which must appear exactly once.

--quick applies the guide and runs every check on the files (lead-ins,
additive edits, final diff) without Docker, builds, tests or the e2e.

It never touches the trainer's checkouts or lab: worktrees live in a temp
folder, the infra uses other ports (Postgres 5441, Kafka 19192) and services
run on 1808x / 18090.
"""
import argparse
import importlib.util
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import livecode as L  # noqa: E402

COMPOSE = HERE / 'verify-infra.compose.yml'
# Quarkus profile every service starts with (--profile), e.g. orchestration from session 4
PROFILE = None
PORTS = {'accounts': 18081, 'transfers': 18082, 'orchestrator': 18083, 'red-pagos': 18090}
DATABASES = {'accounts': 'db_cr_accounts', 'transfers': 'db_cr_transfers', 'orchestrator': 'db_cr_orchestrator'}
WIN = os.name == 'nt'
BLOCK = re.compile(r'```(\w+) title="([\w-]+) › ([^"]+?)(?: · [^"]*)?"([^\n]*)\n(.*?)\n```', re.S)
DEL_FILE = re.compile(r'Borra el archivo `([\w-]+) › ([^`]+)`')
DEL_LINE = re.compile(r'Borra la línea `([^`]+)` de `application.properties` de `([\w-]+)`')
STEP = re.compile(r'^### PASO (\d+)\b', re.M)
LEADS = (('Crea el archivo en `', 'create'),
         ('Agrega las líneas resaltadas', 'edit'),
         ('Agrega al final de `application.properties`', 'append'))


def sh(cmd, cwd=None, env=None, check=True):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, capture_output=True,
                       text=True, encoding='utf-8', errors='replace')
    if check and r.returncode:
        raise RuntimeError(f'{" ".join(map(str, cmd))} failed:\n{(r.stdout + r.stderr)[-4000:]}')
    return r


def gradle(repo, *tasks):
    # Single-use daemon with a capped heap: the trainer's IDE and quarkusDev already use most of the RAM
    cmd = ([str(Path(repo).resolve() / ('gradlew.bat' if WIN else 'gradlew'))] + list(tasks)
           + ['--no-daemon', '-Dorg.gradle.jvmargs=-Xmx768m', '--console=plain', '-q'])
    return sh(cmd, cwd=repo)


def parse(guide):
    """[(paso, [op, ...]), ...] in page order. An op is a dict with kind, alias and
    rel or line, plus body and highlight for code blocks."""
    text = Path(guide).read_text(encoding='utf-8')
    marks = list(STEP.finditer(text))
    plan = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        seg, ops = text[m.end():end], []
        for b in BLOCK.finditer(seg):
            before = [l.strip() for l in seg[:b.start()].split('\n') if l.strip()]
            lead = before[-1] if before else ''
            kind = next((k for prefix, k in LEADS if lead.startswith(prefix)), None)
            if kind is None:
                raise RuntimeError(f'PASO {m.group(1)}: the block {b.group(2)} › {b.group(3)} has no known '
                                   f'lead-in sentence (found: "{lead[:80]}")')
            hl = re.search(r'\{([\d,-]+)\}', b.group(4))
            ops.append((b.start(), dict(kind=kind, alias=b.group(2), rel=b.group(3), body=b.group(5),
                                        highlight=highlighted(hl.group(1)) if hl else set())))
        for d in DEL_FILE.finditer(seg):
            ops.append((d.start(), dict(kind='delete', alias=d.group(1), rel=d.group(2))))
        for d in DEL_LINE.finditer(seg):
            ops.append((d.start(), dict(kind='drop', alias=d.group(2), rel='resources/application.properties',
                                        line=d.group(1))))
        plan.append((int(m.group(1)), [op for _, op in sorted(ops, key=lambda x: x[0])]))
    numbers = [n for n, _ in plan]
    if numbers != list(range(1, len(numbers) + 1)):
        raise RuntimeError(f'PASO numbers are not 1..n in order: {numbers}')
    return plan


def highlighted(spec):
    lines = set()
    for part in spec.split(','):
        a, _, b = part.partition('-')
        lines.update(range(int(a), int(b or a) + 1))
    return lines


def meaningful(lines):
    """Lines the trainer reads: no blank lines, no imports (the IDE adds those)."""
    return [l.rstrip() for l in lines if l.strip() and not l.startswith('import ')]


def check_additive(n, path, current, body, highlight):
    """The block minus its highlighted lines must be the current file."""
    kept = meaningful(l for i, l in enumerate(body.split('\n'), 1) if i not in highlight)
    have = meaningful(current.split('\n'))
    if kept == have:
        return []
    if len(kept) == len(have):
        changed = [(a, b) for a, b in zip(have, kept) if a != b]
        # a statement that continues on the new lines loses its ';' or gains a ')': the compiler says so
        if all(a.rstrip(';),') == b.rstrip(';),') for a, b in changed):
            return [f'PASO {n} {path}: line ending changes with the new lines: "{a.strip()}" -> "{b.strip()}"'
                    for a, b in changed]
    for k, (a, b) in enumerate(zip(have + [''] * len(kept), kept + [''] * len(have))):
        if a != b:
            raise RuntimeError(f'PASO {n} {path}: the block changes lines that are not highlighted '
                               f'(the trainer would not type them). First difference at line {k + 1}:\n'
                               f'  file:  {a.strip()}\n  block: {b.strip()}')
    raise RuntimeError(f'PASO {n} {path}: block and file differ')


def apply(n, repos, op):
    folder, path = L.repo_path(op['alias'], op['rel'])
    target = repos[op['alias']] / path
    kind = op['kind']
    if kind == 'delete':
        if not target.exists():
            raise RuntimeError(f'PASO {n}: the guide deletes {path}, which does not exist')
        target.unlink()
        return f'deleted {path}', []
    current = target.read_text(encoding='utf-8').replace('\r\n', '\n') if target.exists() else None
    if kind == 'drop':
        lines = (current or '').split('\n')
        hits = [i for i, l in enumerate(lines) if l.rstrip() == op['line']]
        if len(hits) != 1:
            raise RuntimeError(f'PASO {n}: the line to delete appears {len(hits)} times in {path}: {op["line"]}')
        del lines[hits[0]]
        target.write_text('\n'.join(lines), encoding='utf-8', newline='\n')
        return f'deleted a line of {path}', []
    if kind == 'append':
        if current is None:
            raise RuntimeError(f'PASO {n}: the guide appends to {path}, which does not exist')
        if not current.endswith('\n'):
            current += '\n'
        target.write_text(current + '\n' + op['body'] + '\n', encoding='utf-8', newline='\n')
        return f'appended to {path}', []
    notes = []
    if kind == 'create' and current is not None:
        raise RuntimeError(f'PASO {n}: the guide says "Crea el archivo" but {path} already exists')
    if kind == 'edit':
        if current is None:
            raise RuntimeError(f'PASO {n}: the guide edits {path}, which does not exist')
        if not op['highlight']:
            raise RuntimeError(f'PASO {n}: the edit of {path} highlights no line')
        notes = check_additive(n, path, current, op['body'], op['highlight'])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(op['body'] + '\n', encoding='utf-8', newline='\n')
    return f'{"edited" if kind == "edit" else "created"} {path}', notes


def env_for(alias):
    env = dict(os.environ)
    env.update({
        'HTTP_PORT': str(PORTS[alias]),
        'KAFKA_BOOTSTRAP_SERVERS': 'localhost:19192',
        'ACCOUNTS_URL': f'http://localhost:{PORTS["accounts"]}',
        'PAYMENT_NETWORK_URL': f'http://localhost:{PORTS["red-pagos"]}',
        'REDIS_HOSTS': 'redis://localhost:16379',
    })
    if alias in DATABASES:
        env['DB_URL'] = f'postgresql://localhost:5441/{DATABASES[alias]}'
    if PROFILE:
        env['QUARKUS_PROFILE'] = PROFILE
    return env


def port_busy(port):
    with socket.socket() as s:
        return s.connect_ex(('127.0.0.1', port)) == 0


class Service:
    def __init__(self, alias, repo, logs):
        self.alias, self.repo, self.logs, self.proc, self.log = alias, repo, logs, None, None

    def start(self, label, settle=6):
        if port_busy(PORTS[self.alias]):
            raise RuntimeError(f'port {PORTS[self.alias]} is busy before starting {self.alias}')
        self.log = self.logs / f'{label}-{self.alias}.log'
        out = open(self.log, 'w', encoding='utf-8')
        self.proc = subprocess.Popen(['java', '-Xmx256m', '-jar', 'build/quarkus-app/quarkus-run.jar'], cwd=self.repo,
                                     env=env_for(self.alias), stdout=out, stderr=subprocess.STDOUT)
        deadline = time.time() + 120
        while time.time() < deadline:
            time.sleep(1)
            if ' started in ' in self.text():
                time.sleep(settle)  # Kafka consumers join after the start line
                break
            if self.proc.poll() is not None:
                break
        text = self.text()
        errors = [l for l in text.splitlines() if ' ERROR ' in l or ('Exception' in l and ' WARN ' not in l)]
        if ' started in ' not in text or self.proc.poll() is not None or errors:
            self.stop()
            raise RuntimeError(f'{self.alias} did not start cleanly ({self.log}):\n' + '\n'.join(text.splitlines()[-40:]))
        return [l.strip() for l in text.splitlines() if ' WARN ' in l]

    def text(self):
        return self.log.read_text(encoding='utf-8', errors='replace')

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
        deadline = time.time() + 20
        while port_busy(PORTS[self.alias]) and time.time() < deadline:
            time.sleep(0.5)


def build_and_start(service, label):
    gradle(service.repo, 'quarkusBuild')
    warnings = service.start(label)
    service.stop()
    return warnings


def infra(up, backend):
    env = dict(os.environ, SAGA_INFRA_DIR=str(Path(backend) / 'saga-infra'))
    base = ['docker', 'compose', '-f', COMPOSE]
    if not up:
        sh(base + ['down', '-v'], env=env, check=False)
        return
    sh(base + ['down', '-v'], env=env, check=False)
    sh(base + ['up', '-d'], env=env)
    code = sh(['docker', 'wait', 'saga-verify-kafka-init']).stdout.strip()
    if code != '0':
        raise RuntimeError(f'kafka-init exited with {code}')
    for _ in range(60):
        if sh(['docker', 'inspect', '-f', '{{.State.Health.Status}}', 'saga-verify-postgres']).stdout.strip() == 'healthy':
            return
        time.sleep(1)
    raise RuntimeError('postgres of the verify infra is not healthy')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('guide')
    ap.add_argument('backend')
    ap.add_argument('session', type=int)
    ap.add_argument('--services', default='', help='extra aliases to run in the e2e (e.g. red-pagos)')
    ap.add_argument('--profile', default=None, help='Quarkus profile for every service (e.g. orchestration)')
    ap.add_argument('--keep', action='store_true', help='keep the worktrees and logs')
    ap.add_argument('--quick', action='store_true', help='apply and check the guide only: no Docker, builds or tests')
    a = ap.parse_args()
    global PROFILE
    PROFILE = a.profile

    live, full = f'session{a.session}-live', f'session{a.session}'
    plan = parse(a.guide)
    touched = {op['alias'] for _, ops in plan for op in ops}
    aliases = sorted(touched | set(filter(None, a.services.split(','))))
    work = Path(tempfile.mkdtemp(prefix='saga-replay-'))
    logs = work / 'logs'
    logs.mkdir()
    print(f'workdir {work}')

    repos, services, ok = {}, {}, False
    try:
        for alias in aliases:
            src = Path(a.backend) / L.REPOS[alias][0]
            repos[alias] = work / L.REPOS[alias][0]
            sh(['git', '-C', src, 'worktree', 'add', '--detach', repos[alias], live])
            services[alias] = Service(alias, repos[alias], logs)
        if not a.quick:
            infra(True, a.backend)
            for alias in aliases:
                warns = build_and_start(services[alias], 'paso-00')
                print(f'PASO 0  {alias}: {live} builds and starts' + (f' ({len(warns)} WARN)' if warns else ''))

        notes = []
        for n, ops in plan:
            if not any(op['kind'] in ('create', 'edit', 'append') for op in ops):
                raise RuntimeError(f'PASO {n} has no code block')
            for op in ops:
                done, more = apply(n, repos, op)
                notes += more
                print(f'PASO {n:<2} {op["alias"]}: {done}')
            if a.quick:
                continue
            for alias in dict.fromkeys(op['alias'] for op in ops):
                warns = build_and_start(services[alias], f'paso-{n:02d}')
                print(f'PASO {n:<2} {alias}: builds and starts' + (f' ({len(warns)} WARN, see logs)' if warns else ''))
        for note in notes:
            print(f'NOTE {note}')

        for alias in sorted(touched):
            sh(['git', '-C', repos[alias], 'add', '-A'])
            diff = sh(['git', '-C', repos[alias], 'diff', '--cached', '--stat', full]).stdout.strip()
            if diff:
                raise RuntimeError(f'{alias}: the replayed guide differs from {full}:\n{diff}')
            print(f'{alias}: identical to {full}')

        if a.quick:
            ok = True
            return 0
        for alias in sorted(touched):
            gradle(repos[alias], 'test')
            print(f'{alias}: ./gradlew test green')

        e2e = HERE.parent / 'sessions' / f'sesion-{a.session:02d}-e2e.py'
        if e2e.exists():
            for alias in aliases:
                services[alias].start('e2e')
            spec = importlib.util.spec_from_file_location('e2e', e2e)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.run({alias: f'http://localhost:{PORTS[alias]}' for alias in aliases})
            print('e2e: passed')
        ok = True
    finally:
        for service in services.values():
            service.stop()
        if not a.quick:
            infra(False, a.backend)
        if not a.keep and ok:
            for alias, repo in repos.items():
                sh(['git', '-C', Path(a.backend) / L.REPOS[alias][0], 'worktree', 'remove', '--force', repo], check=False)
        print(('REPLAY OK' if ok else 'REPLAY FAILED') + f' (logs and worktrees: {work})' * (not ok or a.keep))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
