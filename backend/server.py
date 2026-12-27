"""Minimal HTTP API for managing a Jotter-compatible Markdown vault."""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import random
import re
import string
import sys
import tempfile
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import yaml

IGNORED_FILES = {"index.md", "readme.md"}
DEFAULT_BUCKETS = ["todo", "doing", "done"]
RESERVED_NAMES = {
    "index",
    "readme",
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}
CHAR_REPLACEMENTS = str.maketrans(
    {
        "ä": "ae",
        "ö": "oe",
        "ü": "ue",
        "ß": "ss",
        "æ": "ae",
        "œ": "oe",
        "ø": "o",
        "ł": "l",
        "đ": "d",
    }
)
KNOWN_TASK_KEYS = (
    "type",
    "id",
    "project_id",
    "title",
    "status",
    "position",
    "tags",
    "due_date",
    "planned_date",
    "priority",
    "color",
    "created_at",
    "updated_at",
)


def is_task_file(name: str) -> bool:
    return name.endswith(".md") and not name.startswith(".") and name.lower() not in IGNORED_FILES


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip() != "---":
        return {}, text
    end_idx = next((i for i in range(1, len(lines)) if lines[i].rstrip() == "---"), None)
    if end_idx is None:
        return {}, text
    data = yaml.safe_load("".join(lines[1:end_idx]))
    if not isinstance(data, dict):
        data = {}
    body = "".join(lines[end_idx + 1 :]).lstrip("\r\n")
    return data, body


def dump_frontmatter(meta: dict[str, Any], body: str = "") -> str:
    yaml_text = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True).strip()
    return f"---\n{yaml_text}\n---\n\n{body}" if body else f"---\n{yaml_text}\n---\n"


_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def _host_without_port(raw_host: str) -> str:
    host = raw_host.strip().lower()
    if host.startswith("["):
        end = host.find("]")
        return host[1:end] if end != -1 else host
    return host.split(":", 1)[0]


def is_local_request_allowed(
    bind_host: str, host_header: str | None, origin_header: str | None
) -> bool:
    if _host_without_port(bind_host) not in _LOOPBACK_HOSTS:
        return True
    if host_header and _host_without_port(host_header) not in _LOOPBACK_HOSTS:
        return False
    if origin_header:
        parsed = urlparse(origin_header)
        origin_host = (parsed.hostname or "").lower()
        if origin_host not in _LOOPBACK_HOSTS:
            return False
    return True


def resolve_within(base: Path, *parts: str) -> Path:
    """Resolve `base / parts` and ensure the result stays strictly inside `base`."""
    base_resolved = base.resolve()
    for part in parts:
        if not part or "/" in part or "\\" in part or "\x00" in part or part in {".", ".."}:
            raise ValueError("Invalid path segment")
    candidate = base_resolved.joinpath(*parts).resolve()
    if not candidate.is_relative_to(base_resolved) or candidate == base_resolved:
        raise ValueError("Path escapes base directory")
    return candidate


def atomic_write(path: Path, content: str) -> None:
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        last_err: OSError | None = None
        for attempt in range(6):
            try:
                os.replace(tmp_path, path)
                return
            except PermissionError as err:
                last_err = err
                if attempt < 5:
                    time.sleep(0.01 * (2**attempt))
        if last_err is not None:
            raise last_err
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def slugify(title: str, used_ids: set[str]) -> str:
    text = title.lower().translate(CHAR_REPLACEMENTS)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if len(text) > 60:
        cut = text[:60].rsplit("-", 1)[0]
        text = cut if cut else text[:60]
    base = text or "task"
    candidate = base
    while candidate.lower() in used_ids or candidate.lower() in RESERVED_NAMES:
        suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=4))
        candidate = f"{base}-{suffix}"
    used_ids.add(candidate.lower())
    return candidate


def _to_float(value: Any, default: float = 1000.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _extract_buckets(meta: dict[str, Any]) -> list[str]:
    raw = meta.get("buckets")
    if isinstance(raw, list) and raw:
        return [str(b["name"]) if isinstance(b, dict) and b.get("name") else str(b) for b in raw]
    return list(DEFAULT_BUCKETS)


def _merge_buckets(
    existing_raw: Any,
    requested: list[Any],
    rename: tuple[str, str] | None = None,
) -> list[Any]:
    """Update bucket order/names while preserving rich dict metadata from Jotter index.md."""
    by_name = {
        str(b["name"]): b
        for b in (existing_raw if isinstance(existing_raw, list) else [])
        if isinstance(b, dict) and b.get("name")
    }
    if rename and rename[0] in by_name and rename[1] not in by_name:
        by_name[rename[1]] = {**by_name[rename[0]], "name": rename[1]}
    return [dict(by_name[str(b)]) if str(b) in by_name else str(b) for b in requested]


def list_projects(vault_dir: Path) -> list[dict[str, Any]]:
    projects: list[dict[str, Any]] = []
    for entry in sorted(vault_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        index_path = entry / "index.md"
        title = entry.name
        buckets = list(DEFAULT_BUCKETS)
        pos = 1000.0
        if index_path.is_file():
            meta, _ = parse_frontmatter(index_path.read_text(encoding="utf-8"))
            if meta.get("archived") is True:
                continue
            if meta.get("title"):
                title = str(meta["title"])
            buckets = _extract_buckets(meta)
            pos = _to_float(meta.get("position"))
        projects.append({"id": entry.name, "title": title, "buckets": buckets, "position": pos})
    projects.sort(key=lambda p: (p["position"], p["title"].lower()))
    return projects


_TASK_CACHE: dict[Path, tuple[int, dict[str, Any]]] = {}
_CACHE_LOCK = threading.Lock()


def list_tasks(proj_dir: Path, project_id: str, skip_errors: bool = False) -> list[dict[str, Any]]:
    entries: list[tuple[Path, int]] = []
    with os.scandir(proj_dir) as it:
        for entry in it:
            if not is_task_file(entry.name):
                continue
            entries.append((Path(entry.path), entry.stat(follow_symlinks=False).st_mtime_ns))

    tasks: list[dict[str, Any]] = []
    misses: list[tuple[Path, int]] = []
    with _CACHE_LOCK:
        for path, mtime in entries:
            cached = _TASK_CACHE.get(path)
            if cached and cached[0] == mtime:
                tasks.append(dict(cached[1]))
            else:
                misses.append((path, mtime))

    def _load(item: tuple[Path, int]) -> tuple[Path, int, dict[str, Any]] | None:
        path, mtime = item
        try:
            return (path, mtime, read_task_file(path, project_id))
        except yaml.YAMLError:
            if skip_errors:
                return None
            raise

    if misses:
        if len(misses) > 1:
            with ThreadPoolExecutor(max_workers=min(8, len(misses))) as pool:
                loaded = [res for res in pool.map(_load, misses) if res is not None]
        else:
            res = _load(misses[0])
            loaded = [res] if res is not None else []
        with _CACHE_LOCK:
            for path, mtime, task in loaded:
                _TASK_CACHE[path] = (mtime, task)
                tasks.append(dict(task))

    return tasks


def read_task_file(
    path: Path,
    project_id: str,
    parsed: tuple[dict[str, Any], str] | None = None,
) -> dict[str, Any]:
    meta, body = (
        parsed if parsed is not None else parse_frontmatter(path.read_text(encoding="utf-8"))
    )
    due = meta.get("due_date") or meta.get("dueDate")
    planned = meta.get("planned_date") or meta.get("plannedDate")
    tags = meta.get("tags") if isinstance(meta.get("tags"), list) else []
    pos = _to_float(meta.get("position")) or 1000.0

    created = meta.get("created_at") or meta.get("createdAt")
    updated = meta.get("updated_at") or meta.get("updatedAt")
    rec = meta.get("repeat") or meta.get("recurrence") or meta.get("rrule")
    return {
        "id": path.stem,
        "project_id": project_id,
        "title": str(meta.get("title") or "Untitled Task"),
        "status": str(meta.get("status") or meta.get("bucket") or "todo"),
        "position": pos,
        "tags": [str(t) for t in tags],
        "due_date": str(due)[:10] if due else None,
        "planned_date": str(planned) if planned else None,
        "priority": str(meta.get("priority") or "none").lower(),
        "color": str(meta["color"]) if meta.get("color") else None,
        "created_at": str(created) if created else None,
        "updated_at": str(updated) if updated else None,
        "recurrence": str(rec) if rec else None,
        "body": body,
    }


def write_task_file(
    path: Path, data: dict[str, Any], existing_meta: dict[str, Any] | None = None
) -> None:
    meta: dict[str, Any] = dict(existing_meta or {})
    now = datetime.now(UTC).isoformat(timespec="seconds")
    meta["type"] = "task"
    meta["id"] = data["id"]
    meta["project_id"] = data["project_id"]
    meta["title"] = data["title"]
    meta["status"] = data["status"]
    meta["position"] = data["position"]
    for key in ("tags", "due_date", "planned_date", "color"):
        if data.get(key):
            meta[key] = data[key]
        else:
            meta.pop(key, None)
    if data.get("priority") and data["priority"] != "none":
        meta["priority"] = data["priority"]
    else:
        meta.pop("priority", None)
    meta.setdefault("created_at", now)
    meta["updated_at"] = now

    ordered = {k: meta[k] for k in KNOWN_TASK_KEYS if k in meta}
    for k, v in meta.items():
        if k not in ordered:
            ordered[k] = v

    body = data.get("body", "").strip("\n")
    content = dump_frontmatter(ordered, f"{body}\n" if body else "")
    atomic_write(path, content)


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
        origin = self.headers.get("Origin")
        if origin and (urlparse(origin).hostname or "").lower() in _LOOPBACK_HOSTS:
            self.send_header("Access-Control-Allow-Origin", origin)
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

    def _bad_request(self, msg: str = "Invalid path") -> None:
        self._send_json(HTTPStatus.BAD_REQUEST, {"error": msg})

    def _parts(self) -> list[str]:
        return [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]

    def _not_found(self, msg: str = "Not found") -> None:
        self._send_json(HTTPStatus.NOT_FOUND, {"error": msg})

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_OPTIONS(self) -> None:
        if not self._guard_local():
            return
        self._send_json(HTTPStatus.NO_CONTENT, {})

    def do_GET(self) -> None:
        if not self._guard_local():
            return
        match self._parts():
            case ["api", "projects"]:
                self._send_json(HTTPStatus.OK, list_projects(self.vault_dir))
            case ["api", "projects", pid, "tasks"]:
                try:
                    proj_dir = resolve_within(self.vault_dir, pid)
                except ValueError:
                    return self._bad_request("Invalid project id")
                if not proj_dir.is_dir():
                    return self._not_found("Project not found")
                query = parse_qs(urlparse(self.path).query)
                excluded = {
                    s.strip().lower() for s in query.get("exclude", [""])[0].split(",") if s.strip()
                }
                tasks = list_tasks(proj_dir, pid)
                if excluded:
                    tasks = [t for t in tasks if t["status"].lower() not in excluded]
                tasks.sort(key=lambda t: (t["position"], t["title"].lower()))
                self._send_json(HTTPStatus.OK, tasks)
            case parts if self.static_dir and parts[:1] != ["api"]:
                rel = "/".join(parts) or "index.html"
                target = (self.static_dir / rel).resolve()
                if not target.is_file() or self.static_dir.resolve() not in target.parents:
                    target = self.static_dir / "index.html"
                if not target.is_file():
                    return self._not_found()
                mime, _ = mimetypes.guess_type(str(target))
                raw = target.read_bytes()
                etag = (
                    None
                    if target.name == "index.html"
                    else f'"{hashlib.sha256(raw).hexdigest()[:16]}"'
                )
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
            case _:
                self._not_found()

    def do_POST(self) -> None:
        if not self._guard_local():
            return
        match self._parts():
            case ["api", "projects"]:
                payload = self._read_json()
                title = (
                    str(payload.get("title") or "Untitled Project").strip() or "Untitled Project"
                )
                used_ids = {p.name.lower() for p in self.vault_dir.iterdir() if p.is_dir()}
                project_id = slugify(title, used_ids)
                proj_dir = resolve_within(self.vault_dir, project_id)
                proj_dir.mkdir(parents=True, exist_ok=True)
                buckets = list(DEFAULT_BUCKETS)
                atomic_write(
                    proj_dir / "index.md", dump_frontmatter({"title": title, "buckets": buckets})
                )
                self._send_json(
                    HTTPStatus.CREATED, {"id": project_id, "title": title, "buckets": buckets}
                )
            case ["api", "projects", pid, "tasks"]:
                try:
                    proj_dir = resolve_within(self.vault_dir, pid)
                except ValueError:
                    return self._bad_request("Invalid project id")
                if not proj_dir.is_dir():
                    return self._not_found("Project not found")
                payload = self._read_json()
                used_ids = {p.stem.lower() for p in self.vault_dir.glob("*/*.md")}
                title = str(payload.get("title") or "Untitled Task").strip() or "Untitled Task"
                task_id = slugify(title, used_ids)
                task = {
                    "id": task_id,
                    "project_id": pid,
                    "title": title,
                    "status": str(payload.get("status") or "todo"),
                    "position": float(payload.get("position") or 1000),
                    "tags": payload.get("tags") or [],
                    "due_date": payload.get("due_date"),
                    "planned_date": payload.get("planned_date"),
                    "priority": payload.get("priority") or "none",
                    "color": payload.get("color"),
                    "body": payload.get("body") or "",
                }
                write_task_file(proj_dir / f"{task_id}.md", task)
                self._send_json(HTTPStatus.CREATED, task)
            case _:
                self._not_found()

    def do_PATCH(self) -> None:
        if not self._guard_local():
            return
        match self._parts():
            case ["api", "projects", pid]:
                try:
                    proj_dir = resolve_within(self.vault_dir, pid)
                except ValueError:
                    return self._bad_request("Invalid project id")
                if not proj_dir.is_dir():
                    return self._not_found("Project not found")
                updates = self._read_json()
                index_path = proj_dir / "index.md"
                meta: dict[str, Any] = {}
                body = ""
                if index_path.is_file():
                    meta, body = parse_frontmatter(index_path.read_text(encoding="utf-8"))
                if isinstance(updates.get("title"), str) and updates["title"].strip():
                    meta["title"] = updates["title"].strip()
                if "position" in updates:
                    meta["position"] = float(updates["position"])
                rename = updates.get("rename_bucket")
                rename_pair: tuple[str, str] | None = None
                if isinstance(rename, dict) and rename.get("from") and rename.get("to"):
                    old_b, new_b = str(rename["from"]), str(rename["to"])
                    rename_pair = (old_b, new_b)
                    for p in proj_dir.glob("*.md"):
                        if not is_task_file(p.name):
                            continue
                        parsed = parse_frontmatter(p.read_text(encoding="utf-8"))
                        t = read_task_file(p, pid, parsed)
                        if t["status"] == old_b:
                            t["status"] = new_b
                            write_task_file(p, t, parsed[0])
                requested = updates.get("buckets")
                if isinstance(requested, list):
                    meta["buckets"] = _merge_buckets(meta.get("buckets"), requested, rename_pair)
                elif rename_pair:
                    old_b, new_b = rename_pair
                    renamed = [new_b if b == old_b else b for b in _extract_buckets(meta)]
                    meta["buckets"] = _merge_buckets(meta.get("buckets"), renamed, rename_pair)
                atomic_write(index_path, dump_frontmatter(meta, body))
                self._send_json(HTTPStatus.OK, {"id": pid, "buckets": _extract_buckets(meta)})
            case ["api", "projects", pid, "tasks", tid]:
                try:
                    task_path = resolve_within(self.vault_dir, pid, f"{tid}.md")
                except ValueError:
                    return self._bad_request("Invalid project or task id")
                if not task_path.is_file():
                    return self._not_found("Task not found")
                parsed = parse_frontmatter(task_path.read_text(encoding="utf-8"))
                existing_meta = parsed[0]
                current = read_task_file(task_path, pid, parsed)
                updates = self._read_json()
                for key in (
                    "title",
                    "status",
                    "position",
                    "tags",
                    "due_date",
                    "planned_date",
                    "priority",
                    "color",
                    "body",
                ):
                    if key in updates:
                        current[key] = updates[key]
                target_proj = str(updates.get("project_id") or pid)
                if target_proj != pid:
                    try:
                        target_dir = resolve_within(self.vault_dir, target_proj)
                        target_task_path = resolve_within(target_dir, f"{tid}.md")
                    except ValueError:
                        return self._bad_request("Invalid target project id")
                    if not target_dir.is_dir():
                        return self._not_found("Target project not found")
                    target_buckets = list(DEFAULT_BUCKETS)
                    target_index = target_dir / "index.md"
                    if target_index.is_file():
                        idx_meta, _ = parse_frontmatter(target_index.read_text(encoding="utf-8"))
                        target_buckets = _extract_buckets(idx_meta)
                    if current["status"] not in target_buckets:
                        current["status"] = target_buckets[0]
                    current["project_id"] = target_proj
                    write_task_file(target_task_path, current, existing_meta)
                    task_path.unlink()
                    with _CACHE_LOCK:
                        _TASK_CACHE.pop(task_path, None)
                else:
                    write_task_file(task_path, current, existing_meta)
                self._send_json(HTTPStatus.OK, current)
            case _:
                self._not_found()

    def do_DELETE(self) -> None:
        if not self._guard_local():
            return
        match self._parts():
            case ["api", "projects", pid, "tasks", tid]:
                try:
                    task_path = resolve_within(self.vault_dir, pid, f"{tid}.md")
                except ValueError:
                    return self._bad_request("Invalid project or task id")
                if not task_path.is_file():
                    return self._not_found("Task not found")
                task_path.unlink()
                with _CACHE_LOCK:
                    _TASK_CACHE.pop(task_path, None)
                self._send_json(HTTPStatus.NO_CONTENT, {})
            case _:
                self._not_found()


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


def purge_old_done(vault_dir: Path, days: int) -> tuple[int, int, float, float]:
    t0 = time.perf_counter()
    cutoff = datetime.now(UTC).timestamp() - days * 86_400 if days > 0 else None
    loaded = 0
    purged = 0
    purge_elapsed = 0.0
    for proj_dir in vault_dir.iterdir():
        if not proj_dir.is_dir() or proj_dir.name.startswith("."):
            continue
        for task in list_tasks(proj_dir, proj_dir.name, skip_errors=True):
            if cutoff and task["status"].lower() == "done" and task.get("updated_at"):
                try:
                    if datetime.fromisoformat(task["updated_at"]).timestamp() < cutoff:
                        md_file = proj_dir / f"{task['id']}.md"
                        tp0 = time.perf_counter()
                        md_file.unlink()
                        with _CACHE_LOCK:
                            _TASK_CACHE.pop(md_file, None)
                        purge_elapsed += time.perf_counter() - tp0
                        purged += 1
                        continue
                except ValueError:
                    pass
            loaded += 1
    load_elapsed = max(0.0, time.perf_counter() - t0 - purge_elapsed)
    return loaded, purged, load_elapsed, purge_elapsed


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
