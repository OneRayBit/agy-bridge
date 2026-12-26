"""Native CLI and Agent Client Protocol transport for a single desktop project."""
import json
import os
import re
import select
import shutil
import sqlite3
import subprocess
import time
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

HOME = Path.home()
STORE = HOME / ".gemini/antigravity"
PROJECTS = HOME / ".gemini/config/projects"
STATE = Path(os.environ.get("AGY_BRIDGE_STATE_DIR") or
             Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state") / "agy-bridge").expanduser().resolve()


def registered(file):
    info = json.loads(file.read_text())
    resources = info.get("projectResources", {}).get("resources", [])
    if info.get("id") != file.stem or len(resources) != 1:
        return None
    uri = urlsplit(resources[0].get("folderUri", ""))
    if uri.scheme != "file" or uri.netloc not in ("", "localhost"):
        return None
    folder = Path(unquote(uri.path))
    if not folder.is_dir():
        return None
    return dict(name=info["name"], project=file.stem, cwd=str(folder.resolve()))


def native_cli():
    override = os.environ.get("AGY_BRIDGE_CLI")
    if override:
        candidates = [Path(override).expanduser()]
    else:
        found = shutil.which("agy")
        candidates = [Path(found)] if found else []
        root = HOME / ".local/opt/antigravity-cli"
        candidates.extend(sorted(root.glob("*/antigravity"), key=lambda p: p.stat().st_mtime, reverse=True))
    for path in candidates:
        if path.is_absolute() and path.is_file() and os.access(path, os.X_OK):
            with path.open("rb") as f:
                # Skip shell wrappers which can silently select a different profile.
                if f.read(4) in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
                    return path.resolve()
    raise SystemExit("Set AGY_BRIDGE_CLI to the absolute path of the native macOS agy binary.")


def inspect(sid):
    idx = STORE / "conversation_summaries.db"
    with closing(sqlite3.connect(idx.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("""SELECT project_id, step_count, app_data_dir, workspace_uris, title,
            status, non_top_level, not_fully_idle, has_waiting_steps
            FROM conversation_summaries WHERE conversation_id=?""", (sid,)).fetchone()
        return dict(row) if row else None


@contextmanager
def launch(writable=None):
    env = {k: v for k, v in os.environ.items() if k in (
        "LOGNAME", "USER", "SHELL", "__CF_USER_TEXT_ENCODING", "XPC_FLAGS",
        "XPC_SERVICE_NAME", "COMMAND_MODE", "TERM", "LC_CTYPE", "LANG", "PATH")}
    # Only AGY persists conversations. Protect the other IDs and the CLI-only store.
    protected = {f.stem for d in ("conversations", "annotations", "brain")
                 for f in (STORE / d).glob("*")
                 if f.stem != writable and re.fullmatch(r"[a-f0-9-]{36}", f.stem)}
    policy = """(version 1)(allow default)
        (deny file-write* (require-not (require-any
          (subpath (param "TEMP")) (subpath (param "STORE")))))
        (deny file-read* (subpath (param "CLI_STORE")))"""
    if protected:
        policy += '(deny file-write* (regex #"(' + "|".join(sorted(protected)) + ')"))'
    with TemporaryDirectory(dir=STATE) as tmp:
        env.update(HOME=str(HOME), TMPDIR=tmp + "/", XDG_CONFIG_HOME=tmp + "/.config")
        args = ["/usr/bin/sandbox-exec", "-D", "TEMP=" + tmp, "-D", "STORE=" + str(STORE),
                "-D", "CLI_STORE=" + str(HOME / ".gemini/antigravity-cli"), "-p", policy, native_cli()]
        yield args, env


def create_empty(project, cwd):
    # EOF before the first NDJSON prompt reserves a project-bound ID without a model turn.
    with launch() as (args, env):
        args.extend(["--gemini_dir=.gemini", "--app_data_dir=antigravity", "--no-server",
                     "--sandbox", "--project=" + project, "--input-format=stream-json",
                     "--output-format=stream-json"])
        result = subprocess.run(args, cwd=cwd, env=env, input="", capture_output=True,
                                text=True, timeout=90)
        if result.returncode:
            raise SystemExit("Project initialization failed. Inspect the receipt and project.")
        init = json.loads(result.stdout)
        if init.get("event") != "init":
            raise SystemExit("Unexpected initialization event. No business message sent.")
        return init["conversation_id"]


@contextmanager
def client(project, cwd, writable=None):
    with launch(writable) as (args, env):
        args.extend(["--project=" + project, "acp", "--app-data-dir", "antigravity",
                     "--gemini-dir", ".gemini", "--sandbox", "--disable-telemetry",
                     "--include-default-customizations=false"])
        p = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, bufsize=0)
        buf = b""
        seq = 0

        def call(method, params, events=None):
            nonlocal buf, seq
            seq += 1
            req = dict(jsonrpc="2.0", id=seq, method=method, params=params)
            p.stdin.write((json.dumps(req) + "\n").encode())
            end = time.monotonic() + 100
            while True:
                if b"\n" not in buf:
                    if not select.select([p.stdout], [], [], max(0, end - time.monotonic()))[0]:
                        raise TimeoutError(method)
                    chunk = os.read(p.stdout.fileno(), 65536)
                    if not chunk:
                        raise EOFError(method)
                    buf += chunk
                    continue
                line, buf = buf.split(b"\n", 1)
                obj = json.loads(line)
                if "method" in obj:
                    if "id" in obj:
                        raise RuntimeError("Unsupported agent request: " + obj["method"])
                    data = obj.get("params", {})
                    if events is not None and data.get("sessionId") == params.get("sessionId"):
                        update = data["update"]
                        kind = update.get("sessionUpdate")
                        if kind in ("user_message_chunk", "agent_message_chunk", "tool_call"):
                            events.append([kind, update.get("content", {}).get("text", "")])
                elif obj.get("id") == seq:
                    if "error" in obj:
                        raise RuntimeError(method, obj["error"]["code"])
                    return obj["result"]

        try:
            call("initialize", dict(protocolVersion=1, clientCapabilities={},
                                    clientInfo=dict(name="agy-bridge", version="0.2.1")))
            yield call
        finally:
            p.stdin.close()
            try:
                p.wait(timeout=6)
            except subprocess.TimeoutExpired:
                p.terminate()
                p.wait()
            p.stdout.close()
