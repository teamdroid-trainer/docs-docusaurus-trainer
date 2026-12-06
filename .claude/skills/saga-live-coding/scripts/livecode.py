"""Helpers to keep the live-coding guides identical to the session branches.

Library (imported by a session's page generator):
    code(repo_alias, rel_path, branch, upto=None, highlight=None, lang=None, title_suffix='')

CLI (run before every docs commit):
    python livecode.py check <guide.mdx> <backend-root> <branch>
        Every code block titled "<alias> › <path>" must match the file in
        <branch>: its lines must appear in the file, in order (a partial block
        may omit lines, never change them). Files and properties lines the
        guide deletes ("Borra el archivo", "Borra la línea") must be gone.
"""
import re
import subprocess
import sys
from pathlib import Path

# alias -> (repo folder, java package path)
REPOS = {
    'accounts': ('cja-msa-cr-accounts', 'cja/msa/cr/accounts'),
    'transfers': ('cja-msa-cr-transfers', 'cja/msa/cr/transfers'),
    'orchestrator': ('cja-msa-cr-orchestrator', 'cja/msa/cr/orchestrator'),
    'red-pagos': ('red-pagos', 'paymentnetwork'),
}
LANG = {'.java': 'java', '.properties': 'properties', '.sql': 'sql', '.kts': 'kotlin', '.yml': 'yaml', '.json': 'json'}
PASO = re.compile(r'PASO (\d+)(?:\.\d+)?\b')


def repo_path(alias, rel):
    folder, pkg = REPOS[alias]
    if rel.startswith('resources/'):
        return folder, 'src/main/' + rel
    if rel.startswith(('build.gradle', 'settings.gradle', 'gradle.properties')):
        return folder, rel
    return folder, f'src/main/java/{pkg}/{rel}'


def git_show(backend, alias, rel, branch):
    folder, path = repo_path(alias, rel)
    out = subprocess.run(['git', '-C', str(Path(backend) / folder), 'show', f'{branch}:{path}'],
                         capture_output=True, check=True)
    return out.stdout.decode('utf-8').replace('\r\n', '\n')


def _segments(lines):
    """(paso, start, end) for every line block that starts with a PASO comment."""
    segs, i = [], 0
    while i < len(lines):
        m = PASO.search(lines[i])
        head = lines[i].lstrip()
        is_marker = head.startswith(('//', '#')) or re.match(r'/\*\* PASO \d', head)
        if m and is_marker and 'SESIÓN' not in lines[i]:
            n, j = int(m.group(1)), i + 1
            while j < len(lines):
                s = lines[j].strip()
                if not s or PASO.search(lines[j]) or s.startswith('default') or s == '}':
                    break
                j += 1
            # a block that opens a method or class ends with its closing brace
            opened = sum(l.count('{') - l.count('}') for l in lines[i:j])
            if opened > 0 and j < len(lines) and lines[j].strip() == '}':
                j += 1
            segs.append((n, i, j))
            i = j
        else:
            i += 1
    return segs


def without_later(text, upto):
    """Drop the PASO blocks greater than `upto` and the imports they used."""
    lines = text.split('\n')
    drop = set()
    for n, a, b in _segments(lines):
        if n > upto:
            drop.update(range(a, b))
    kept = [l for k, l in enumerate(lines) if k not in drop]
    body = '\n'.join(l for l in kept if not l.startswith('import '))
    out = []
    for l in kept:
        if l.startswith('import ') and not l.startswith('import static'):
            simple = l.rstrip(';').split('.')[-1]
            if not re.search(r'\b%s\b' % re.escape(simple), body):
                continue
        if out and not l.strip() and not out[-1].strip():
            continue
        if l == '}' and out and not out[-1].strip():
            out.pop()
        out.append(l)
    return '\n'.join(out)


def highlight_lines(text, pasos):
    lines = text.split('\n')
    ranges = [(a + 1, b) for n, a, b in _segments(lines) if n in pasos]
    return ','.join(f'{a}-{b}' if b > a else str(a) for a, b in ranges)


def code(backend, alias, rel, branch, upto=None, highlight=None, lang=None, title_suffix='', snippet=None):
    text = git_show(backend, alias, rel, branch).rstrip('\n')
    if snippet:
        start = text.index(snippet[0])
        end = text.index(snippet[1], start) if snippet[1] else len(text)  # end marker excluded
        text = text[start:end].rstrip('\n')
    if upto is not None:
        text = without_later(text, upto)
    lang = lang or LANG.get(Path(rel).suffix, 'text')
    meta = f'title="{alias} › {rel}{title_suffix}"'
    if highlight:
        meta += ' {%s}' % highlight_lines(text, set(highlight))
    return f'```{lang} {meta}\n{text}\n```'


def check(mdx, backend, branch):
    src = Path(mdx).read_text(encoding='utf-8')
    blocks = re.findall(r'```\w+ title="([\w-]+) › ([^"]+?)(?: · [^"]*)?"[^\n]*\n(.*?)\n```', src, re.S)
    bad = 0
    for alias, rel, body in blocks:
        try:
            lines = git_show(backend, alias, rel, branch).split('\n')
        except Exception as e:  # noqa: BLE001
            print(f'MISSING {alias} › {rel}: {e}')
            bad += 1
            continue
        it = iter(l.rstrip() for l in lines)
        for want in (l.rstrip() for l in body.split('\n')):
            if not want:
                continue
            if not any(have == want for have in it):
                print(f'DRIFT   {alias} › {rel}: "{want.strip()[:80]}"')
                bad += 1
                break
    # "Borra el archivo" / "Borra la línea": gone from the branch
    for alias, rel in re.findall(r'Borra el archivo `([\w-]+) › ([^`]+)`', src):
        try:
            git_show(backend, alias, rel, branch)
            print(f'STILL   {alias} › {rel}: the guide deletes it, but {branch} has it')
            bad += 1
        except subprocess.CalledProcessError:
            pass
    for line, alias in re.findall(r'Borra la línea `([^`]+)` de `application.properties` de `([\w-]+)`', src):
        props = git_show(backend, alias, 'resources/application.properties', branch)
        if line in (l.rstrip() for l in props.split('\n')):
            print(f'STILL   {alias} › application.properties: the guide deletes "{line}", but {branch} has it')
            bad += 1
    print(f'{len(blocks)} code blocks checked, {bad} problems')
    return bad


if __name__ == '__main__' and len(sys.argv) == 5 and sys.argv[1] == 'check':
    sys.exit(1 if check(sys.argv[2], sys.argv[3], sys.argv[4]) else 0)
