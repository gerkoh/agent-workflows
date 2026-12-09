#!/usr/bin/env python3
"""Serve a status tracker and a shared canvas as a live local web page.

    trackweb.py <tracker.md> [--canvas <canvas.json>] [--port 8765]

Open http://localhost:<port>/ (WSL2 forwards localhost to the Windows browser).

Tracker tab: the tracker markdown, re-rendered within ~0.5s of the file changing.
Media: reference files next to the tracker with relative paths:
    ![login page](shots/login.png)   image (click for full size)
    ![demo](shots/demo.mp4)          inline video player (.mp4 .webm .mov .m4v)

Canvas tab: boxes and arrows on an infinite canvas, stored in <canvas.json>
(default: <tracker name>.canvas.json beside the tracker). Both sides edit it:
  - the agent edits the JSON file directly; the page updates live;
  - the user edits in the page; each edit is a small operation the server
    applies to the current file (so it never overwrites the agent's edits),
    and appends to <canvas.json>.log.jsonl so the agent can see what changed.

Canvas file format:
    {"nodes": [{"id": "api", "title": "presign()", "kind": "API",
                "summary": "one line", "details": "markdown, may embed media",
                "status": "done", "x": 0, "y": 0}],
     "edges": [{"id": "e1", "from": "api", "to": "s3", "label": "PUT"}]}
Only "id" is required on a node; nodes without x/y are laid out automatically.

Only files under the tracker's folder are served, and only on 127.0.0.1.
"""
import argparse
import json
import mimetypes
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

PAGE = Path(__file__).with_name("trackweb.html")
LOCK = threading.Lock()


def read_canvas(path: Path):
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        data = {}
    data.setdefault("nodes", [])
    data.setdefault("edges", [])
    return data


def edge_key(e):
    return e.get("id") or f"{e.get('from')}>{e.get('to')}"


def apply_op(data, o):
    """Apply one user operation to the canvas dict, in place."""
    nodes = {n["id"]: n for n in data["nodes"]}
    kind = o.get("op")
    if kind == "move":
        nodes[o["id"]].update(x=round(o["x"]), y=round(o["y"]))
    elif kind == "layout":
        for nid, (x, y) in o["positions"].items():
            if nid in nodes:
                nodes[nid].update(x=round(x), y=round(y))
    elif kind == "upsert_node":
        n = o["node"]
        if n["id"] in nodes:
            nodes[n["id"]].update(n)
        else:
            data["nodes"].append(n)
    elif kind == "delete_node":
        data["nodes"] = [n for n in data["nodes"] if n["id"] != o["id"]]
        data["edges"] = [e for e in data["edges"] if o["id"] not in (e.get("from"), e.get("to"))]
    elif kind == "add_edge":
        if o["from"] not in nodes or o["to"] not in nodes:
            raise KeyError("edge end not found")
        data["edges"].append({"id": f"e-{int(time.time() * 1000):x}", "from": o["from"],
                              "to": o["to"], "label": o.get("label", "")})
    elif kind == "update_edge":
        for e in data["edges"]:
            if edge_key(e) == o["id"]:
                e["label"] = o.get("label", "")
                break
        else:
            raise KeyError("edge not found")
    elif kind == "delete_edge":
        data["edges"] = [e for e in data["edges"] if edge_key(e) != o["id"]]
    else:
        raise ValueError(f"unknown op {kind!r}")


def make_handler(tracker: Path, canvas: Path):
    root = tracker.parent.resolve()
    log = canvas.with_name(canvas.name + ".log.jsonl")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # keep the terminal quiet

        def _local_host(self):
            # Refuse requests that arrive under another host name (DNS rebinding).
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            return host in ("localhost", "127.0.0.1", "[::1]")

        def do_GET(self):
            if not self._local_host():
                return self._send(403, "text/plain", b"forbidden")
            path = unquote(urlparse(self.path).path)
            if path == "/":
                body = PAGE.read_text().replace("__TITLE__", tracker.stem).encode()
                return self._send(200, "text/html; charset=utf-8", body)
            if path == "/events":
                return self._events()
            return self._file(path.lstrip("/"))

        def do_POST(self):
            # JSON content type forces a CORS preflight, which we never grant, so
            # other websites cannot post here from the user's browser.
            if (not self._local_host() or urlparse(self.path).path != "/api/canvas"
                    or self.headers.get("Content-Type") != "application/json"):
                return self._send(403, "text/plain", b"forbidden")
            try:
                o = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                with LOCK:
                    data = read_canvas(canvas)
                    apply_op(data, o)
                    tmp = canvas.with_name(canvas.name + ".tmp")
                    tmp.write_text(json.dumps(data, indent=2) + "\n")
                    os.replace(tmp, canvas)
                    with open(log, "a") as f:
                        f.write(json.dumps({"t": time.strftime("%H:%M:%S"), "by": "user", **o}) + "\n")
            except (ValueError, KeyError, TypeError) as e:
                return self._send(400, "text/plain", str(e).encode())
            return self._send(204, "text/plain", b"")

        def _send(self, code, ctype, body, extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _events(self):
            # Server-sent events: push a file whenever its mtime changes.
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            last = {}

            def mtime(p):
                try:
                    return p.stat().st_mtime_ns
                except FileNotFoundError:
                    return None  # editors may briefly replace the file

            idle = 0
            try:
                while True:
                    sent = False
                    for kind, p in (("tracker", tracker), ("canvas", canvas)):
                        m = mtime(p)
                        if m is None or m == last.get(kind):
                            continue
                        last[kind] = m
                        msg = {"kind": kind}
                        if kind == "tracker":
                            msg["text"] = p.read_text(errors="replace")
                        else:
                            try:
                                msg["data"] = read_canvas(p)
                            except ValueError as e:  # agent mid-edit, or a typo
                                msg["error"] = f"{p.name}: {e}"
                        self.wfile.write(f"data: {json.dumps(msg)}\n\n".encode())
                        sent = True
                    idle = 0 if sent else idle + 1
                    if idle >= 30:                       # every 15 s: detects a closed tab
                        self.wfile.write(b": ping\n\n")
                        idle = 0
                    self.wfile.flush()
                    time.sleep(0.5)
            except (BrokenPipeError, ConnectionResetError):
                return

        def _file(self, rel):
            target = (root / rel).resolve()
            if root not in target.parents or not target.is_file():
                return self._send(404, "text/plain", b"not found")
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            size = target.stat().st_size
            # Range support, so videos can be scrubbed.
            rng = self.headers.get("Range", "")
            if rng.startswith("bytes="):
                a, _, b = rng[6:].split(",")[0].partition("-")
                start = int(a) if a else max(size - int(b), 0)
                end = int(b) if a and b else size - 1
                end = min(end, size - 1)
                if start > end:
                    return self._send(416, "text/plain", b"", {"Content-Range": f"bytes */{size}"})
                with open(target, "rb") as f:
                    f.seek(start)
                    body = f.read(end - start + 1)
                return self._send(206, ctype, body, {
                    "Content-Range": f"bytes {start}-{end}/{size}", "Accept-Ranges": "bytes"})
            return self._send(200, ctype, target.read_bytes(), {"Accept-Ranges": "bytes"})

    return Handler


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("tracker", type=Path)
    p.add_argument("--canvas", type=Path, help="default: <tracker name>.canvas.json beside the tracker")
    p.add_argument("--port", type=int, default=8765, help="0 picks a free port")
    args = p.parse_args()
    tracker = args.tracker.resolve()
    if not tracker.exists():
        sys.exit(f"trackweb: {tracker} does not exist")
    canvas = (args.canvas or tracker.with_name(tracker.stem + ".canvas.json")).resolve()
    if not canvas.exists():
        canvas.write_text('{\n  "nodes": [],\n  "edges": []\n}\n')
    ThreadingHTTPServer.daemon_threads = True
    handler = make_handler(tracker, canvas)
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    except OSError:
        srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)  # port busy
    print(f"http://localhost:{srv.server_address[1]}/  pid: {os.getpid()}  canvas: {canvas}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
