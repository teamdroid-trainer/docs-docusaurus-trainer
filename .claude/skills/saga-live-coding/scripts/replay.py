"""Replays a live-coding guide on the `sessionN-live` branches, as the trainer would.

    python replay.py <guide.mdx> <backend-root> <N> [--services red-pagos,...] [--keep]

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

How the guide's blocks are applied (the guide must follow these rules):
- a `.properties` block is appended at the end of the file, after one blank line;
- any other block is the whole file: it creates the file or replaces it.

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
PORTS = {'accounts': 18081, 'transfers': 18082, 'orchestrator': 18083, 'red-pagos': 18090}
DATABASES = {'accounts': 'db_cr_accounts', 'transfers': 'db_cr_transfers', 'orchestrator': 'db_cr_orchestrator'}
WIN = os.name == 'nt'
BLOCK = re.compile(r'```(\w+) title="([\w-]+) › ([^"]+?)(?: · [^"]*)?"[^\n]*\n(.*?)\n```', re.S)
STEP = re.compile(r'^### PASO (\d+)\b', re.M)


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
    """[(paso, [(lang, alias, rel, body), ...]), ...] in page order."""
    text = Path(guide).read_text(encoding='utf-8')
    marks = list(STEP.finditer(text))
    plan = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        plan.append((int(m.group(1)), BLOCK.findall(text[m.end():end])))
    numbers = [n for n, _ in plan]
    if numbers != list(range(1, len(numbers) + 1)):
        raise RuntimeError(f'PASO numbers are not 1..n in order: {numbers}')
    return plan


def apply(repos, lang, alias, rel, body):
    folder, path = L.repo_path(alias, rel)
    target = repos[alias] / path
    if target.suffix == '.properties':
        current = target.read_text(encoding='utf-8').replace('\r\n', '\n')
        if not current.endswith('\n'):
            current += '\n'
        target.write_text(current + '\n' + body + '\n', encoding='utf-8', newline='\n')
        return f'appended to {path}'
    existed = target.exists()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(body + '\n', encoding='utf-8', newline='\n')
    return f'{"replaced" if existed else "created"} {path}'


def env_for(alias):
    env = dict(os.environ)
    env.update({
        'HTTP_PORT': str(PORTS[alias]),
        'KAFKA_BOOTSTRAP_SERVERS': 'localhost:19192',
        'ACCOUNTS_URL': f'http://localhost:{PORTS["accounts"]}',
        'PAYMENT_NETWORK_URL': f'http://localhost:{PORTS["red-pagos"]}',
    })
    if alias in DATABASES:
        env['DB_URL'] = f'postgresql://localhost:5441/{DATABASES[alias]}'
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
    ap.add_argument('--keep', action='store_true', help='keep the worktrees and logs')
    a = ap.parse_args()

    live, full = f'session{a.session}-live', f'session{a.session}'
    plan = parse(a.guide)
    touched = {alias for _, blocks in plan for _, alias, _, _ in blocks}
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
        infra(True, a.backend)

        for alias in aliases:
            warns = build_and_start(services[alias], 'paso-00')
            print(f'PASO 0  {alias}: {live} builds and starts' + (f' ({len(warns)} WARN)' if warns else ''))

        for n, blocks in plan:
            if not blocks:
                raise RuntimeError(f'PASO {n} has no code block')
            for lang, alias, rel, body in blocks:
                print(f'PASO {n:<2} {alias}: {apply(repos, lang, alias, rel, body)}')
            for alias in dict.fromkeys(b[1] for b in blocks):
                warns = build_and_start(services[alias], f'paso-{n:02d}')
                print(f'PASO {n:<2} {alias}: builds and starts' + (f' ({len(warns)} WARN, see logs)' if warns else ''))

        for alias in sorted(touched):
            sh(['git', '-C', repos[alias], 'add', '-A'])
            diff = sh(['git', '-C', repos[alias], 'diff', '--cached', '--stat', full]).stdout.strip()
            if diff:
                raise RuntimeError(f'{alias}: the replayed guide differs from {full}:\n{diff}')
            print(f'{alias}: identical to {full}')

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
        infra(False, a.backend)
        if not a.keep and ok:
            for alias, repo in repos.items():
                sh(['git', '-C', Path(a.backend) / L.REPOS[alias][0], 'worktree', 'remove', '--force', repo], check=False)
        print(('REPLAY OK' if ok else 'REPLAY FAILED') + f' (logs and worktrees: {work})' * (not ok or a.keep))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
