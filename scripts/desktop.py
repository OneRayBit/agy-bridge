"""A single local Antigravity desktop instance. No proxy, URL scheme or app launch."""
import http.client
import json
import os
from pathlib import Path
import subprocess
from contextlib import closing

APPS = {str(root / 'Antigravity.app/Contents') for root in (Path('/Applications'), Path.home() / 'Applications')}
SERVICE = '/exa.language_server_pb.LanguageServerService/'


def instance(store):
    candidates = []
    for path in (store / 'daemon').glob('hub_*.json'):
        info = path.stat()
        if path.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
            continue
        server = json.loads(path.read_text())
        pid, port = int(server['pid']), int(server['httpPort'])
        if path.name != f'hub_{port}.json':
            continue
        process = subprocess.run(['/bin/ps', '-p', str(pid), '-o', 'ppid=,comm='],
                                 capture_output=True, text=True).stdout.strip().split(None, 1)
        if len(process) != 2:
            continue
        app = process[1].removesuffix('/Resources/bin/language_server')
        if app not in APPS:
            continue
        parent = subprocess.run(['/bin/ps', '-p', process[0], '-o', 'comm='],
                                capture_output=True, text=True).stdout.strip()
        if parent != app + '/MacOS/Antigravity':
            continue
        listeners = subprocess.run(['/usr/sbin/lsof', '-nP', '-a', '-p', str(pid),
                                    '-iTCP:' + str(port), '-sTCP:LISTEN', '-Fn'],
                                   capture_output=True, text=True).stdout.splitlines()
        if f'n127.0.0.1:{port}' in listeners:
            candidates.append((process[0], port, server['csrfToken']))
    if len(candidates) != 1:
        raise SystemExit('Expected one running local AGY desktop. No app was launched.')
    return candidates[0]


def request(store, method, payload):
    app_pid, port, csrf = instance(store)
    with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=15)) as conn:
        conn.request('POST', SERVICE + method, json.dumps(payload), {
            'content-type': 'application/json', 'connect-protocol-version': '1',
            'x-codeium-csrf-token': csrf})
        response = conn.getresponse()
        response.read()
    return app_pid, response.status


def refresh(store, sid, project_name, verify_sidebar):
    app_pid, status = request(store, 'LoadTrajectory', {'cascadeId': sid})
    result = dict(session=sid, http=status, sidebar=None)
    if status == 200 and verify_sidebar:
        probe = Path(__file__).with_name('sidebar.swift')
        result['sidebar'] = json.loads(subprocess.check_output(
            ['/usr/bin/swift', str(probe), app_pid, sid, project_name], timeout=45))
    return result
