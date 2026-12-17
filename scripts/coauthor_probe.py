#!/usr/bin/env python3
"""Read-only runtime observation of an official Coauthor release on ephemeral macOS."""
import csv
import datetime as dt
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import signal
import subprocess as sp
import sys
import time
from urllib.parse import urlsplit

VERSION = '0.1.2'
DMG_URL = 'https://github.com/shobhit99/coauthor-releases/releases/download/v0.1.2/Coauthor-0.1.2.dmg'
DMG_SHA = '9649d32dac130d979e0e1c5acc0cf333cdecf418633c51966f972edd0d55b2a9'
TEAM = 'T7HT4U4666'
BUNDLE = 'com.coauthor.Coauthor'
URL = re.compile(r'https?://[^\s\x00-\x1f<>"\'\\]+', re.I)
SECRET = re.compile(r'(?i)\b(authorization|cookie|license[ _-]?key|api[ _-]?key|token|password)\s*[:=]\s*[^\n]*')
CONTROLS = re.compile(r'[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]')
PRIVATE_KEY = re.compile(r'(?i)\b(gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|hf_[A-Za-z0-9]+)\b')
PKT_PAIR = re.compile(r'\bIP6?\s+(\S+)\s+>\s+(\S+?):\s')
DNS_RECORD = re.compile(r'\b([a-z0-9_-]+(?:\.[a-z0-9_-]+)+)\.?\.?\s+\[.*?\]\s+(?:IN\s+)?(AAAA|A|CNAME)\s+([a-z0-9:._-]+)', re.I)
DNS_QUERY = re.compile(r'\b(?:HTTPS|SVCB|AAAA|A)\?\s+([a-z0-9_-]+(?:\.[a-z0-9_-]+)+)\.?', re.I)
APP_PATH = re.compile(r'coauthor|typeassist', re.I)
WEIGHT = re.compile(r'\.(gguf|safetensors|mlx|mlmodelc|bin|gguf\.part|safetensors\.part|gguf\.tmp|partial|download|incomplete)$', re.I)
MODEL_CONFIG = re.compile(r'(tokenizer.*\.json|config\.json|generation_config\.json|model\.safetensors\.index\.json)$', re.I)
LLAMA_SIGNAL = re.compile(r'\[Coauthor\]\[(?:SmartCompose\]\[Llama|engine)\]|llama_model_load\b|llama_model_loader\b', re.I)
MLX_SIGNAL = re.compile(r'\[Coauthor\]\[SmartCompose\]\[MLX\]|(?:MLX.{0,25}(?:loading|generating)|(?:loading|generating).{0,25}MLX)', re.I)
APPLE_SIGNAL = re.compile(r'LanguageModelSession|\[Coauthor\]\[AppleIntelligence\]', re.I)
CAPTURE_LIMIT = 2_000_000
WORK = ARTS = RAW = HOME = None


def timestamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def init():
    global WORK, ARTS, RAW, HOME
    WORK = Path(os.environ['PROBE_ROOT']).resolve()
    ARTS, RAW, HOME = WORK / 'artifacts', WORK / 'raw', Path.home()
    for p in (ARTS, RAW, WORK / 'apptmp'):
        p.mkdir(parents=True, mode=0o700, exist_ok=True)


def host(url):
    try:
        h = urlsplit(url).hostname
        return h if h and re.fullmatch(r'[a-zA-Z0-9.:-]{1,253}', h) else None
    except ValueError:
        return None


def redacted(text):
    text = PRIVATE_KEY.sub('[redacted]', text)
    text = SECRET.sub(lambda m: m.group(1) + '=[redacted]', text)
    text = URL.sub(lambda m: f'https://{host(m.group()) or "[redacted-host]"}/[redacted-path]', text)
    text = CONTROLS.sub('', text)
    for value, replacement in ((WORK, '$PROBE_ROOT'), (HOME, '$HOME')):
        if value:
            text = text.replace(str(value), replacement)
    return text


def jsonout(name, obj):
    (ARTS / name).write_text(json.dumps(obj, indent=2, ensure_ascii=True) + '\n', encoding='utf-8')


def tsv(name, columns, entries):
    with (ARTS / name).open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, delimiter='\t')
        writer.writerow(columns)
        for row in entries:
            writer.writerow([redacted(str(c)) for c in row])


def cmd(args, timeout=20):
    try:
        p = sp.run(args, stdin=sp.DEVNULL, capture_output=True, text=True, errors='replace', timeout=timeout)
        return p.returncode, p.stdout + p.stderr
    except (OSError, sp.TimeoutExpired) as e:
        return 125, str(e)


def hash_file(path):
    with path.open('rb') as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(2**20), b''):
            h.update(block)
        return h.hexdigest()


def prepare():
    trace = ARTS / 'prepare.txt'
    dmg, mount, app = WORK / 'Coauthor.dmg', WORK / 'mount', WORK / 'Coauthor.app'
    ready = WORK / 'verified'
    ready.unlink(missing_ok=True)
    mount.mkdir(exist_ok=True)
    attach = False
    trace.write_text(f'{timestamp()} Official release {VERSION}\nDMG: {DMG_URL}\n')

    def stage(name, args, timeout=40, required=True):
        code, output = cmd(args, timeout)
        with trace.open('a') as fd:
            fd.write(f'\n[{name}] exit={code}\n{redacted(output)[:32000]}\n')
        if code and required:
            raise RuntimeError(name + ' failed; see prepare.txt')
        return code, output

    try:
        _, arch = stage('architecture', ['/usr/bin/uname', '-m'])
        if arch.strip() != 'arm64':
            raise RuntimeError('This probe requires an arm64 Apple Silicon runner')
        stage('download', ['/usr/bin/curl', '--fail', '--silent', '--show-error', '--location', '--proto', '=https', '--proto-redir', '=https', '--max-time', '90', '--output', str(dmg), DMG_URL], 95)
        actual = hash_file(dmg)
        with trace.open('a') as f:
            f.write(f'dmg_sha256={actual}\n')
        if actual != DMG_SHA:
            raise RuntimeError('DMG SHA-256 mismatch; nothing will be mounted or executed')
        stage('mount read-only', ['/usr/bin/hdiutil', 'attach', str(dmg), '-readonly', '-nobrowse', '-mountpoint', str(mount)], 40)
        attach = True
        stage('copy signed bundle', ['/usr/bin/ditto', str(mount / 'Coauthor.app'), str(app)])
        stage('verify code and nested code', ['/usr/bin/codesign', '--verify', '--deep', '--strict', '--verbose=2', str(app)])
        _, ident = stage('identify signer', ['/usr/bin/codesign', '-d', '--verbose=4', str(app)])
        if f'Identifier={BUNDLE}\n' not in ident or f'TeamIdentifier={TEAM}\n' not in ident:
            raise RuntimeError('Unexpected app identifier or signing team; refusing to launch')
        stage('Gatekeeper assessment', ['/usr/sbin/spctl', '--assess', '--type', 'execute', '--verbose=2', str(app)], 45)
        plist = plistlib.loads((app / 'Contents' / 'Info.plist').read_bytes())
        jsonout('bundle.json', {k: plist.get(k) for k in ('CFBundleIdentifier', 'CFBundleVersion', 'CFBundleShortVersionString', 'LSMinimumSystemVersion', 'LSUIElement', 'SUFeedURL')})
        ready.touch()
        return 0
    except (RuntimeError, OSError, ValueError) as e:
        with trace.open('a') as f:
            f.write(f'\nPREPARE FAILED: {redacted(str(e))}\n')
        return 1
    finally:
        if attach:
            stage('detach volume', ['/usr/bin/hdiutil', 'detach', str(mount)], required=False)


def list_paths():
    roots = {WORK / 'apptmp', HOME / '.cache' / 'huggingface', HOME / 'Documents' / 'huggingface'}
    lib = HOME / 'Library'
    for dirname in ('Application Support', 'Caches', 'Preferences', 'HTTPStorages', 'Saved Application State', 'Logs', 'Containers'):
        base = lib / dirname
        try:
            for p in base.iterdir():
                if APP_PATH.search(p.name) or p.name.lower() in {'huggingface', 'mlx'}:
                    roots.add(p)
        except OSError:
            pass
    for home_temp in (os.environ.get('TMPDIR'), os.environ.get('DARWIN_USER_CACHE_DIR')):
        if home_temp:
            try:
                roots.update(p for p in Path(home_temp).iterdir() if APP_PATH.search(p.name))
            except OSError:
                pass
    return roots


def snapshot():
    results = {}
    for root in sorted(list_paths()):
        paths = [root]
        if root.is_dir() and not root.is_symlink():
            for parent, dirs, files in os.walk(root, followlinks=False):
                paths.extend(Path(parent) / name for name in sorted(dirs + files))
                if len(paths) >= 12000:
                    break
        for p in paths:
            try:
                st = p.lstat()
                typ = 'symlink' if p.is_symlink() else 'file' if p.is_file() else 'directory' if p.is_dir() else 'other'
                results[p] = (typ, st.st_size, st.st_mtime_ns)
            except OSError:
                continue
    return results


def bounded_read(path):
    if not path.exists():
        return ''
    with path.open('rb') as fd:
        blob = fd.read(CAPTURE_LIMIT + 1)
    notice = '\n[truncated at size limit]\n' if len(blob) > CAPTURE_LIMIT else ''
    return blob[:CAPTURE_LIMIT].decode('utf-8', 'replace') + notice


def ip(value):
    try:
        return str(ipaddress.ip_address(value.split('%')[0]))
    except ValueError:
        return None


def endpoint(value):
    if value.startswith('['):
        v = value.rsplit(']:', 1)
        return (ip(v[0][1:]), v[1]) if len(v) == 2 else (None, '')
    # tcpdump appends a numeric port after a dot to both IPv4 and IPv6.
    for sep in ('.', ':'):
        a, _, port = value.rpartition(sep)
        if port.isdecimal() and ip(a):
            return ip(a), port
    return ip(value), ''


def process_matches(line, known):
    return bool(re.search(r'\b(?:e?proc|pid)\s+Coauthor(?:[:.]\d+)?\b', line)
                or any(re.search(r'\b(?:e?proc|pid)\s+[^,)\s]+[:.]' + str(p) + r'\b', line) for p in known))


def capture(raw_name, args):
    with (RAW / raw_name).open('wb') as out, (RAW / (raw_name + '.err')).open('wb') as err:
        return sp.Popen(args, stdin=sp.DEVNULL, stdout=out, stderr=err, start_new_session=True)


def stop(p, signum=signal.SIGINT):
    if p is None or p.poll() is not None:
        return
    try:
        os.killpg(p.pid, signum)
        p.wait(timeout=4)
    except (PermissionError, sp.TimeoutExpired):
        cmd(['/usr/bin/sudo', '-n', '/bin/kill', '-KILL', '--', str(-p.pid)], 5)
    except ProcessLookupError:
        pass


def running_app_pids(app, primary):
    _, table = cmd(['/bin/ps', '-ax', '-o', 'pid=,command='], 4)
    # Do not publish the general process list or any unrelated command lines.
    result = {primary}
    for line in table.splitlines():
        fields = line.strip().split(maxsplit=1)
        if len(fields) == 2 and fields[0].isdigit() and fields[1].startswith(str(app) + '/Contents/'):
            result.add(int(fields[0]))
    return result


def sockets(pid_set):
    pids = ','.join(str(n) for n in sorted(pid_set))
    _, inet = cmd(['/usr/sbin/lsof', '-nP', '-a', '-p', pids, '-i', '-FpcfPntT'], 5)
    _, unix = cmd(['/usr/sbin/lsof', '-nP', '-a', '-p', pids, '-U', '-FpcfPntT'], 5)
    pid, comm, fields = '', '', {}
    rows = []

    def add():
        if fields.get('n'):
            rows.append((pid, comm, fields.get('f', ''), fields.get('P', fields.get('t', '')), fields['n'], fields.get('T', '')))

    for line in (inet + '\n' + unix).splitlines():
        if not line or line[0] not in 'pcfPntT':
            continue
        k, v = line[0], line[1:]
        if k in ('f', 'p'):
            add()
            fields = {}
        if k == 'p':
            pid = v
        elif k == 'c':
            comm = v
        elif k == 'T':
            if v.startswith('ST='):
                fields['T'] = v[3:]
        else:
            fields[k] = v
    add()
    return rows


def model_opens(pid_set):
    pids = ','.join(str(n) for n in sorted(pid_set))
    _, files = cmd(['/usr/sbin/lsof', '-nP', '-p', pids, '-Fpcfan'], 5)
    pid, name, mode, access = '', '', '', ''
    result = []
    for line in files.splitlines():
        if not line:
            continue
        k, v = line[0], line[1:]
        if k == 'p':
            pid = v
        elif k == 'c':
            name = v
        elif k == 'f':
            mode, access = v, ''
        elif k == 'a':
            access = v
        elif k == 'n' and (WEIGHT.search(v) or re.search(r'/huggingface/.+/blobs/[a-fA-F0-9]{40,64}$', v)):
            result.append((pid, name, mode + access, v))
    return result


def isolate_app_lines(name, known, match_mode='process'):
    value = bounded_read(RAW / name)
    if match_mode == 'fs':
        id_re = '|'.join(map(str, sorted(known))) or '0'
        return '\n'.join(line for line in value.splitlines() if re.search(r'\bCoauthor\.\d+\b|\.(?:' + id_re + r')\s*$', line))
    return '\n'.join(line for line in value.splitlines() if process_matches(line, known))


def network(known, sock_rows, app_logs):
    app_pkt = isolate_app_lines('net-live.txt', known)
    (ARTS / 'network-pktap.txt').write_text(redacted(app_pkt) + '\n')
    peers = set()
    for _, _, _, _, _, name, _ in sock_rows:
        if '->' in name:
            value, port = endpoint(name.rsplit('->', 1)[1])
            if value:
                peers.add((value, port, 'lsof remote socket; direction not asserted'))
    for line in app_pkt.splitlines():
        pair = PKT_PAIR.search(line)
        if pair and re.search(r'\bout\b', line.split(' IP', 1)[0], re.I):
            value, port = endpoint(pair[2])
            if value:
                peers.add((value, port, 'PKTAP outbound packet'))
    tsv('remote-endpoints.tsv', ['ip', 'port', 'evidence'], sorted(peers))
    ips = {i for i, _, _ in peers}
    known_hosts = {(h, 'app log URL; request not independently confirmed') for m in URL.finditer(app_logs) if (h := host(m.group()))}
    app_dns = bounded_read(RAW / 'dns.txt')
    for line in app_dns.splitlines():
        if process_matches(line, known):
            known_hosts.update((h.lower(), 'app-attributed DNS lookup; connection not implied') for h in DNS_QUERY.findall(line))
        for name, kind, address in DNS_RECORD.findall(line):
            if kind.upper() != 'CNAME' and ip(address.rstrip('.')) in ips:
                known_hosts.add((name.lower().rstrip('.'), 'DNS answer matched remote IP; hostname not certain on a shared CDN'))
    tsv('hosts.tsv', ['hostname', 'evidence'], sorted(known_hosts))
    return len(peers), sorted(known_hosts)


def model_report(before, after, weight_opens, file_trace):
    changes, models = [], []
    baseline = set(before)
    for p in sorted(set(after) | baseline):
        old, new = before.get(p), after.get(p)
        if old == new:
            continue
        change = 'added' if old is None else 'removed' if new is None else 'modified'
        changes.append((change, (new or old)[0], str(p), '' if old is None else old[1], '' if new is None else new[1]))
    # lsof can identify files outside the domain-specific snapshot, but hashes only
    # files underneath this job's probe root or the current user's Library/cache.
    candidates = {Path(x[-1]) for x in weight_opens}
    candidates |= {p for p, stat in after.items() if (WEIGHT.search(p.name) or MODEL_CONFIG.search(p.name) or (stat[0] == 'file' and stat[1] >= 100_000_000 and before.get(p) != stat))}
    start_hash = time.monotonic()
    for p in sorted(candidates):
        if not p.is_absolute() or p.is_symlink():
            continue
        try:
            if not p.is_file():
                continue
            actual = p.resolve()
            safe = any(actual.is_relative_to(root) for root in (WORK, HOME / 'Library', HOME / '.cache', HOME / 'Documents' / 'huggingface'))
            if not safe:
                continue
            before_stat = p.stat()
            with p.open('rb') as f:
                magic = f.read(4)
            if magic == b'GGUF':
                kind = 'GGUF (header present, completeness not proven)'
            elif WEIGHT.search(p.name):
                kind = 'safetensors candidate' if '.safetensors' in p.name else 'weight/partial candidate'
            elif MODEL_CONFIG.search(p.name):
                kind = 'model/tokenizer config'
            else:
                kind = 'large changed cache file; format unconfirmed'
            sha = ''
            if time.monotonic() - start_hash < 65 and before_stat.st_size <= 8 * 2**30:
                sha = hash_file(p)
                end_stat = p.stat()
                if (before_stat.st_size, before_stat.st_mtime_ns) != (end_stat.st_size, end_stat.st_mtime_ns):
                    sha = 'changed while hashing'
            markers = []
            if p in after and p not in before:
                markers.append('new in snapshot')
            elif p in after and after.get(p) != before.get(p):
                markers.append('modified')
            if any(x[-1] == str(p) for x in weight_opens):
                markers.append('open observed')
            if str(p) in file_trace:
                markers.append('filesystem trace')
            if not markers:
                continue
            models.append((kind, str(p), before_stat.st_size, sha or 'not hashed: budget', '; '.join(markers)))
        except OSError:
            continue
    tsv('files-changed.tsv', ['change', 'type', 'path', 'before_bytes', 'after_bytes'], changes)
    tsv('model-files.tsv', ['kind', 'path', 'bytes', 'sha256', 'runtime_evidence'], models)
    return len(changes), models


def apple_provider_status():
    # Ask the public framework about availability without starting inference,
    # touching settings, or turning on Apple Intelligence.
    swift = WORK / 'apple-availability.swift'
    swift.write_text('import FoundationModels\nif #available(macOS 26.0, *) {\n print(SystemLanguageModel.default.availability)\n} else { print("unsupported OS") }\n')
    code, output = cmd(['/usr/bin/swift', str(swift)], 80)
    evidence = redacted(output)[:8000]
    (ARTS / 'apple-provider.txt').write_text(f'Framework availability check exit={code}\n{evidence}\n')
    clean = [s.strip() for s in evidence.splitlines() if re.fullmatch(r'(?:available|unsupported OS|unavailable\([A-Za-z0-9_.()]+\))', s.strip())]
    return clean[-1] if code == 0 and clean else f'not verified (framework check exit={code}; see apple-provider.txt)'


def observe():
    if not (WORK / 'verified').exists():
        jsonout('runtime.json', {'status': 'not executed: DMG verification/preparation failed'})
        return 1
    try:
        limit = int(os.getenv('OBSERVE_SECONDS') or '180')
        if not 30 <= limit <= 600:
            raise ValueError
    except ValueError:
        jsonout('runtime.json', {'status': 'not executed: invalid observation window (30 to 600 seconds required)'})
        return 1
    apple_availability = apple_provider_status()
    monitors, sock_rows, weight_opens, known = {}, [], [], set()
    app = WORK / 'Coauthor.app'
    before = snapshot()
    p = None
    capture_cmd = [
        ('fs.txt', ['/usr/bin/sudo', '-n', '/usr/bin/fs_usage', '-w', '-f', 'filesys', 'Coauthor']),
        ('net-live.txt', ['/usr/bin/sudo', '-n', '/usr/sbin/tcpdump', '-i', 'pktap,all', '-nn', '-K', '-l', '-s', '180', '-k', 'NPD', '-q', 'tcp or udp']),
        ('dns.txt', ['/usr/bin/sudo', '-n', '/usr/sbin/tcpdump', '-i', 'pktap,all', '-nn', '-K', '-l', '-s', '768', '-k', 'NPD', '-vv', '(udp or tcp) and port 53']),
        ('unified.txt', ['/usr/bin/log', 'stream', '--style', 'compact', '--info', '--predicate', 'process == "Coauthor"']),
    ]
    error = ''
    termination = ''
    try:
        for name, args in capture_cmd:
            try:
                monitors[name] = [capture(name, args), 'started']
            except OSError as e:
                monitors[name] = [None, redacted(str(e))]
        # Start tracing before execution. Do not touch TCC, intercept encrypted traffic,
        # click through onboarding, install profiles, or pass the runner's secrets/env.
        time.sleep(2)
        identity = HOME.name
        clean_env = {'HOME': str(HOME), 'USER': identity, 'LOGNAME': identity,
                     'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'TMPDIR': str(WORK / 'apptmp') + '/', 'LANG': 'en_US.UTF-8'}
        with (RAW / 'stdout.txt').open('wb') as out, (RAW / 'stderr.txt').open('wb') as err:
            p = sp.Popen([str(app / 'Contents' / 'MacOS' / 'Coauthor')], stdin=sp.DEVNULL,
                         stdout=out, stderr=err, cwd=app / 'Contents' / 'MacOS', env=clean_env, start_new_session=True)
        known.add(p.pid)
        start = time.monotonic()
        next_lsof = start
        while time.monotonic() - start < limit and p.poll() is None:
            now = time.monotonic()
            for name, (proc, status) in monitors.items():
                raw_path = RAW / name
                if proc is not None and status == 'started' and (raw_path.stat().st_size if raw_path.exists() else 0) > 12_000_000:
                    stop(proc)
                    monitors[name][1] = 'stopped: local trace size cap'
            if now >= next_lsof:
                live = running_app_pids(app, p.pid)
                known.update(live)
                sock_rows.extend((timestamp(),) + x for x in sockets(live))
                if len(weight_opens) < 5000:
                    weight_opens.extend(model_opens(live))
                next_lsof = now + 2
            time.sleep(.2)
        termination = 'observation window completed' if p.poll() is None else f'app exited during observation: {p.returncode}'
    except (OSError, RuntimeError, KeyboardInterrupt) as e:
        error = redacted(str(e)) or type(e).__name__
    finally:
        if p:
            stop(p, signal.SIGTERM)
        for name, (proc, status) in monitors.items():
            if proc is not None:
                if proc.poll() is not None and status == 'started':
                    monitors[name][1] = f'exited before end ({proc.returncode})'
                stop(proc)
        time.sleep(.5)

    capture_status = {}
    for name, (proc, status) in monitors.items():
        code = None if proc is None else proc.poll()
        stderr = bounded_read(RAW / (name + '.err'))
        capture_status[name] = {'status': status, 'exit': code, 'contains_trace': (RAW / name).exists() and (RAW / name).stat().st_size > 0,
                                'diagnostic': redacted(stderr)[:2500]}
    jsonout('capture-status.json', capture_status)
    logs = ''
    for name in ('stdout.txt', 'stderr.txt', 'unified.txt'):
        text = bounded_read(RAW / name)
        logs += text + '\n'
        (ARTS / ('app-' + name)).write_text(redacted(text), encoding='utf-8')
    fs_lines = isolate_app_lines('fs.txt', known, 'fs')
    (ARTS / 'filesystem-events.txt').write_text(redacted(fs_lines) + '\n', encoding='utf-8')
    tsv('sockets.tsv', ['time_utc', 'pid', 'process', 'fd', 'protocol', 'socket', 'state'], sock_rows)
    listeners = sorted({(proc, proto, name, state) for _, _, proc, _, proto, name, state in sock_rows
                        if state == 'LISTEN' or proto in ('UDP', 'unix') and '->' not in name})
    tsv('listen-and-local.tsv', ['process', 'protocol', 'socket', 'state'], listeners)
    all_opens = sorted(set(weight_opens))
    tsv('open-model-files.tsv', ['pid', 'process', 'fd_or_map', 'path'], all_opens)
    peers, hosts = network(known, sock_rows, logs)
    n_changes, model_files = model_report(before, snapshot(), all_opens, fs_lines)
    backend = []
    backend_lines = []
    for label, match in [('llama.cpp', LLAMA_SIGNAL), ('MLX', MLX_SIGNAL), ('Apple Foundation Models', APPLE_SIGNAL)]:
        evidence = [line for line in logs.splitlines() if match.search(line)]
        if evidence:
            backend.append(label + ': runtime log markers (see backend-evidence.txt)')
            backend_lines.extend(f'{label}\t{redacted(line)[:4000]}' for line in evidence[:40])
    loaded = [x for x in all_opens if re.search(r'\.(gguf|safetensors)$', x[-1], re.I) and (x[2] == 'mem' or x[2].endswith('r'))]
    if loaded:
        backend_lines.append('Completed-name weights opened read-only/mapped; not proof that generation completed.')
    (ARTS / 'backend-evidence.txt').write_text('\n'.join(backend_lines) + '\n', encoding='utf-8')
    jsonout('runtime.json', {'status': termination or 'launch/observation failed', 'error': error, 'primary_pid': p.pid if p else None,
                            'seconds': limit, 'last_app_exit_code': p.poll() if p else None, 'peer_count': peers,
                            'host_candidates': hosts, 'file_changes': n_changes, 'model_files': [[redacted(str(c)) for c in row] for row in model_files],
                            'listeners_or_local_socket_rows': len(listeners), 'backends_with_log_markers': backend,
                            'apple_framework_availability': apple_availability,
                            'weight_files_opened_read_only_or_mapped': len(loaded), 'monitor_status': {k: v['status'] for k, v in capture_status.items()}})
    return 0 if termination == 'observation window completed' and not error else 1


def summarize():
    path = ARTS / 'runtime.json'
    results = json.loads(path.read_text()) if path.exists() else {}
    lines = ['## Coauthor macOS runtime probe', '', f'- Status: {results.get("status", "no runtime result; see prepare/runner evidence")}.']
    if results.get('primary_pid'):
        lines += [f'- App PID: {results["primary_pid"]}; requested window: {results["seconds"]} s.',
                  f'- Changed filesystem entries: {results["file_changes"]}. Listener or local socket rows: {results["listeners_or_local_socket_rows"]}. Remote IP/port/evidence rows: {results["peer_count"]}.',
                  f'- Apple Foundation Models framework availability: {results["apple_framework_availability"]}. This is not proof that Coauthor used it.',
                  f'- Backend markers: {"; ".join(results["backends_with_log_markers"]) or "none observed"}. Read-only or mapped weight rows: {results["weight_files_opened_read_only_or_mapped"]}.',
                  f'- Changed or opened candidate model files: {len(results["model_files"])}. See `model-files.tsv` for local paths, byte sizes and SHA-256.',
                  f'- Host candidates: {", ".join(sorted({h for h, _ in results["host_candidates"]})[:25]) or "none attributed"}. See `hosts.tsv` for evidence classes.']
        lines.extend(f'- Monitor `{name}`: {value}.' for name, value in results['monitor_status'].items())
    lines += ['', 'This is unattended first launch on macOS 26. Framework availability and actual Coauthor backend use are reported separately. A permission prompt, onboarding gate, lack of a GUI session or failure to select a model can leave inference unexercised. Do not infer no model or no network from an empty trace. DNS-to-IP mappings can be ambiguous; cached DNS, encrypted DNS, QUIC/ECH and traffic delegated to system services can limit attribution. Payloads, complete URLs, raw DNS and packet captures, private process lists, configs/databases, and model contents are not uploaded.']
    summary = '\n'.join(lines) + '\n'
    (ARTS / 'summary.md').write_text(summary, encoding='utf-8')
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write(summary)
    print(summary, end='')
    return 0


def self_test():
    assert endpoint('127.0.0.1.8080') == ('127.0.0.1', '8080')
    assert endpoint('[::1]:8765') == ('::1', '8765')
    assert endpoint('2001:db8::2.443') == ('2001:db8::2', '443')
    assert endpoint('192.0.2.11:443') == ('192.0.2.11', '443')
    assert process_matches('(en0, proc Coauthor:419, out) IP 192.0.2.1.1 > 192.0.2.2.1: UDP', set())
    assert process_matches('(en0, eproc nsurlsessiond:419, out) IP foo', {419})
    assert not process_matches('(en0, proc unrelated:418, out) IP foo', {419})
    assert DNS_RECORD.findall(' cdn.example.org. [5m] A 192.0.2.11,') == [('cdn.example.org', 'A', '192.0.2.11')]
    assert 'super-secret' not in redacted('https://example.org/model?key=super-secret')
    assert 'test-secret' not in redacted('authorization: test-secret')
    print('Parser self-test passed')
    return 0


if __name__ == '__main__':
    stage = sys.argv[1]
    if stage == 'self-test':
        sys.exit(self_test())
    init()
    sys.exit({'prepare': prepare, 'observe': observe, 'summarize': summarize}[stage]())
