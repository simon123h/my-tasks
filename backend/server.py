"""Minimal HTTP API for managing a Jotter-compatible Markdown vault."""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import sys
import threading
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from vault import (
    VaultConflictError,
    VaultNotFoundError,
    create_project,
    create_task,
    delete_task,
    list_projects,
    list_tasks,
    purge_old_done,
    resolve_within,
    update_project,
    update_task,
)

_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def _host_without_port(raw_host: str) -> str:
    host = raw_host.strip().lower()
    if host.startswith("["):
        end = host.find("]")
        return host[1:end] if end != -1 else host
    return host.split(":", 1)[0]


_LOOPBACK_ORIGIN_HOSTS = {"127.0.0.1": "127.0.0.1", "localhost": "localhost", "::1": "[::1]"}


def _safe_loopback_origin(origin: str | None) -> str | None:
    """Return a sanitized loopback Origin string, or None if invalid/non-loopback."""
    if not origin or "\r" in origin or "\n" in origin:
        return None
    parsed = urlparse(origin)
    scheme = "https" if parsed.scheme == "https" else "http" if parsed.scheme == "http" else None
    safe_host = _LOOPBACK_ORIGIN_HOSTS.get((parsed.hostname or "").lower())
    if scheme is None or safe_host is None:
        return None
    try:
        port = f":{int(parsed.port)}" if parsed.port is not None else ""
    except ValueError:
        return None
    return f"{scheme}://{safe_host}{port}"


def is_local_request_allowed(
    bind_host: str, host_header: str | None, origin_header: str | None
) -> bool:
    if _host_without_port(bind_host) not in _LOOPBACK_HOSTS:
        return True
    if host_header and _host_without_port(host_header) not in _LOOPBACK_HOSTS:
        return False
    return not (origin_header and _safe_loopback_origin(origin_header) is None)


class VaultHandler(BaseHTTPRequestHandler):
    vault_dir: Path
    static_dir: Path | None = None

    def log_message(self, format: str, *args: Any) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        if len(args) >= 2 and isinstance(args[0], str) and " " in args[0]:
            req = " ".join(args[0].split(" ", 2)[:2])
            sys.stderr.write(f"[{ts}] {req} {args[1]}\n")
        else:
            sys.stderr.write(f"[{ts}] {format % args if args else format}\n")

    def _send_json(self, status: int, payload: Any) -> None:
        self.send_response(status)
        safe_origin = _safe_loopback_origin(self.headers.get("Origin"))
        if safe_origin:
            self.send_header("Access-Control-Allow-Origin", safe_origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        if status == HTTPStatus.NO_CONTENT:
            self.end_headers()
            return
        raw = json.dumps(payload).encode("utf-8")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _guard_local(self) -> bool:
        bind_host = str(self.server.server_address[0])
        if not is_local_request_allowed(
            bind_host, self.headers.get("Host"), self.headers.get("Origin")
        ):
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden"})
            return False
        return True

    def _parts(self) -> list[str]:
        return [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _run(self, fn: Any, ok_status: int = HTTPStatus.OK) -> None:
        try:
            self._send_json(ok_status, fn())
        except ValueError as err:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(err)})
        except VaultNotFoundError as err:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": str(err)})
        except VaultConflictError as err:
            self._send_json(
                HTTPStatus.CONFLICT,
                {"error": "conflict", "current_body_hash": err.current_body_hash},
            )

    def _serve_static(self, parts: list[str]) -> None:
        assert self.static_dir is not None
        rel = "/".join(parts) or "index.html"
        target = (self.static_dir / rel).resolve()
        if not target.is_file() or self.static_dir.resolve() not in target.parents:
            target = self.static_dir / "index.html"
        if not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        mime, _ = mimetypes.guess_type(str(target))
        raw = target.read_bytes()
        etag = None if target.name == "index.html" else f'"{hashlib.sha256(raw).hexdigest()[:16]}"'
        not_modified = etag is not None and self.headers.get("If-None-Match") == etag
        self.send_response(HTTPStatus.NOT_MODIFIED if not_modified else HTTPStatus.OK)
        self.send_header("Cache-Control", "no-store" if etag is None else "no-cache")
        if etag is not None:
            self.send_header("ETag", etag)
        if not not_modified:
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        if not not_modified:
            self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        if self._guard_local():
            self._send_json(HTTPStatus.NO_CONTENT, {})

    def do_GET(self) -> None:
        if not self._guard_local():
            return
        match self._parts():
            case ["api", "projects"]:
                self._send_json(HTTPStatus.OK, list_projects(self.vault_dir))
            case ["api", "projects", pid, "tasks"]:

                def _list() -> list[dict[str, Any]]:
                    proj_dir = resolve_within(self.vault_dir, pid)
                    if not proj_dir.is_dir():
                        raise VaultNotFoundError("Project not found")
                    query = parse_qs(urlparse(self.path).query)
                    excluded = {
                        s.strip().lower()
                        for s in query.get("exclude", [""])[0].split(",")
                        if s.strip()
                    }
                    tasks = list_tasks(proj_dir, pid)
                    if excluded:
                        tasks = [t for t in tasks if t["status"].lower() not in excluded]
                    tasks.sort(key=lambda t: (t["position"], t["title"].lower()))
                    return tasks

                self._run(_list)
            case parts if self.static_dir and parts[:1] != ["api"]:
                self._serve_static(parts)
            case _:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        if not self._guard_local():
            return
        match self._parts():
            case ["api", "projects"]:
                self._run(
                    lambda: create_project(self.vault_dir, self._read_json().get("title")),
                    HTTPStatus.CREATED,
                )
            case ["api", "projects", pid, "tasks"]:
                self._run(
                    lambda: create_task(self.vault_dir, pid, self._read_json()),
                    HTTPStatus.CREATED,
                )
            case _:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_PATCH(self) -> None:
        if not self._guard_local():
            return
        match self._parts():
            case ["api", "projects", pid]:
                self._run(lambda: update_project(self.vault_dir, pid, self._read_json()))
            case ["api", "projects", pid, "tasks", tid]:
                self._run(lambda: update_task(self.vault_dir, pid, tid, self._read_json()))
            case _:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_DELETE(self) -> None:
        if not self._guard_local():
            return
        match self._parts():
            case ["api", "projects", pid, "tasks", tid]:
                self._run(
                    lambda: (delete_task(self.vault_dir, pid, tid), {})[1], HTTPStatus.NO_CONTENT
                )
            case _:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})


class QuietHTTPServer(ThreadingHTTPServer):
    def handle_error(self, request: Any, client_address: Any) -> None:
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


def load_dotenv(path: Path = Path(".env")) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def main() -> None:
    load_dotenv()
    default_vault = os.environ.get("VAULT_PATH") or "./vault"
    here = Path(__file__).resolve().parent
    default_static = (
        here / "static" if (here / "static").is_dir() else here.parent / "frontend" / "dist"
    )
    default_purge = int(os.environ.get("PURGE_DONE_DAYS") or 90)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", type=Path, default=Path(default_vault), help="Path to the vault")
    parser.add_argument(
        "--static", type=Path, default=default_static, help="Optional static dist directory"
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument(
        "--purge-done-days",
        type=int,
        default=default_purge,
        help="Purge done tasks older than N days on startup (default: 90, 0 = off)",
    )
    args = parser.parse_args()

    VaultHandler.vault_dir = args.vault.resolve()
    VaultHandler.vault_dir.mkdir(parents=True, exist_ok=True)
    VaultHandler.static_dir = (
        args.static.resolve() if args.static and args.static.is_dir() else None
    )
    server = QuietHTTPServer((args.host, args.port), VaultHandler)
    print(f"Serving {VaultHandler.vault_dir} on http://{args.host}:{args.port}")

    def _startup_scan() -> None:
        loaded, purged, load_elapsed, purge_elapsed = purge_old_done(
            VaultHandler.vault_dir, args.purge_done_days
        )
        print(f"Loaded {loaded} tasks in {load_elapsed:.2f}s")
        if purged:
            print(
                f"Purged {purged} done tasks older than {args.purge_done_days} days in {purge_elapsed:.2f}s"
            )

    threading.Thread(target=_startup_scan, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.server_close()


if __name__ == "__main__":
    main()
