#!/usr/bin/env python3
"""Minimal HTTP API for managing a Jotter-compatible Markdown vault."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import random
import re
import string
import sys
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


def atomic_write(path: Path, content: str) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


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


def list_projects(vault_dir: Path) -> list[dict[str, Any]]:
    projects: list[dict[str, Any]] = []
    for entry in sorted(vault_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        index_path = entry / "index.md"
        title = entry.name
        buckets = ["todo", "doing", "done"]
        pos = 1000.0
        if index_path.is_file():
            meta, _ = parse_frontmatter(index_path.read_text(encoding="utf-8"))
            if meta.get("archived") is True:
                continue
            if meta.get("title"):
                title = str(meta["title"])
            if isinstance(meta.get("buckets"), list) and meta["buckets"]:
                buckets = [
                    str(b["name"]) if isinstance(b, dict) and b.get("name") else str(b)
                    for b in meta["buckets"]
                ]
            try:
                pos = float(meta.get("position", 1000.0))
            except (TypeError, ValueError):
                pos = 1000.0
        projects.append({"id": entry.name, "title": title, "buckets": buckets, "position": pos})
    projects.sort(key=lambda p: (p["position"], p["title"].lower()))
    return projects


_TASK_CACHE: dict[Path, tuple[int, dict[str, Any]]] = {}
_CACHE_LOCK = threading.Lock()


def list_tasks(proj_dir: Path, project_id: str) -> list[dict[str, Any]]:
    entries: list[tuple[Path, int]] = []
    with os.scandir(proj_dir) as it:
        for entry in it:
            name = entry.name
            if not name.endswith(".md") or name.startswith(".") or name.lower() in IGNORED_FILES:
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

    if misses:
        if len(misses) > 1:
            with ThreadPoolExecutor(max_workers=min(8, len(misses))) as pool:
                loaded = list(pool.map(lambda item: (item[0], item[1], read_task_file(item[0], project_id)), misses))
        else:
            path, mtime = misses[0]
            loaded = [(path, mtime, read_task_file(path, project_id))]
        with _CACHE_LOCK:
            for path, mtime, task in loaded:
                _TASK_CACHE[path] = (mtime, task)
                tasks.append(dict(task))

    return tasks


def read_task_cached(path: Path, project_id: str) -> dict[str, Any]:
    mtime = path.stat().st_mtime_ns
    with _CACHE_LOCK:
        cached = _TASK_CACHE.get(path)
    if cached and cached[0] == mtime:
        return dict(cached[1])
    task = read_task_file(path, project_id)
    with _CACHE_LOCK:
        _TASK_CACHE[path] = (mtime, task)
    return dict(task)


def read_task_file(path: Path, project_id: str) -> dict[str, Any]:
    meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
    due = meta.get("due_date") or meta.get("dueDate")
    planned = meta.get("planned_date") or meta.get("plannedDate")
    tags = meta.get("tags") if isinstance(meta.get("tags"), list) else []
    pos_raw = meta.get("position", 1000)
    try:
        pos = float(pos_raw)
        if pos == 0:
            pos = 1000.0
    except (TypeError, ValueError):
        pos = 1000.0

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


def write_task_file(path: Path, data: dict[str, Any], existing_meta: dict[str, Any] | None = None) -> None:
    meta: dict[str, Any] = dict(existing_meta or {})
    now = datetime.now(UTC).isoformat(timespec="seconds")
    meta["type"] = "task"
    meta["id"] = data["id"]
    meta["project_id"] = data["project_id"]
    meta["title"] = data["title"]
    meta["status"] = data["status"]
    meta["position"] = data["position"]
    if data.get("tags"):
        meta["tags"] = data["tags"]
    else:
        meta.pop("tags", None)
    if data.get("due_date"):
        meta["due_date"] = data["due_date"]
    else:
        meta.pop("due_date", None)
    if data.get("planned_date"):
        meta["planned_date"] = data["planned_date"]
    else:
        meta.pop("planned_date", None)
    if data.get("priority") and data["priority"] != "none":
        meta["priority"] = data["priority"]
    else:
        meta.pop("priority", None)
    if data.get("color"):
        meta["color"] = data["color"]
    else:
        meta.pop("color", None)
    meta.setdefault("created_at", now)
    meta["updated_at"] = now

    ordered = {k: meta[k] for k in KNOWN_TASK_KEYS if k in meta}
    for k, v in meta.items():
        if k not in ordered:
            ordered[k] = v

    yaml_text = yaml.safe_dump(ordered, sort_keys=False, allow_unicode=True).strip()
    body = data.get("body", "").strip("\n")
    content = f"---\n{yaml_text}\n---\n\n{body}\n" if body else f"---\n{yaml_text}\n---\n"
    atomic_write(path, content)


class VaultHandler(BaseHTTPRequestHandler):
    vault_dir: Path
    static_dir: Path | None = None

    def log_message(self, format: str, *args: Any) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        use_color = sys.stderr.isatty() and "NO_COLOR" not in os.environ
        if len(args) >= 2 and isinstance(args[0], str) and " " in args[0]:
            parts = args[0].split(" ", 2)
            req = f"{parts[0]} {parts[1]}" if len(parts) >= 2 else args[0]
            code_str = str(args[1])
            if use_color:
                code_num = int(code_str) if code_str.isdigit() else 0
                color = "\033[32m" if 200 <= code_num < 300 else "\033[33m" if 300 <= code_num < 500 else "\033[31m"
                sys.stderr.write(f"\033[2m[{ts}]\033[0m {req} {color}{code_str}\033[0m\n")
            else:
                sys.stderr.write(f"[{ts}] {req} {code_str}\n")
        else:
            msg = format % args if args else format
            prefix = f"\033[2m[{ts}]\033[0m" if use_color else f"[{ts}]"
            sys.stderr.write(f"{prefix} {msg}\n")

    def _send_json(self, status: int, payload: Any) -> None:
        self.send_response(status)
        self.send_header("Access-Control-Allow-Origin", "*")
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

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send_json(HTTPStatus.NO_CONTENT, {})

    def do_GET(self) -> None:  # noqa: N802
        parts = [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]
        if parts == ["api", "projects"]:
            self._send_json(HTTPStatus.OK, list_projects(self.vault_dir))
            return
        if len(parts) == 4 and parts[:2] == ["api", "projects"] and parts[3] == "tasks":
            proj_dir = self.vault_dir / parts[2]
            if not proj_dir.is_dir():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Project not found"})
                return
            query = parse_qs(urlparse(self.path).query)
            excluded = {s.strip().lower() for s in query.get("exclude", [""])[0].split(",") if s.strip()}
            tasks = list_tasks(proj_dir, parts[2])
            if excluded:
                tasks = [t for t in tasks if t["status"].lower() not in excluded]
            tasks.sort(key=lambda t: (t["position"], t["title"].lower()))
            self._send_json(HTTPStatus.OK, tasks)
            return
        if self.static_dir and not parts[:1] == ["api"]:
            rel = "/".join(parts) or "index.html"
            target = (self.static_dir / rel).resolve()
            if not target.is_file() or self.static_dir.resolve() not in target.parents:
                target = self.static_dir / "index.html"
            if target.is_file():
                mime, _ = mimetypes.guess_type(str(target))
                raw = target.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", mime or "application/octet-stream")
                self.send_header("Content-Length", str(len(raw)))
                if target.name == "index.html":
                    self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(raw)
                return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:  # noqa: N802
        parts = [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]
        if parts == ["api", "projects"]:
            payload = self._read_json()
            title = str(payload.get("title") or "Untitled Project").strip() or "Untitled Project"
            used_ids = {p.name.lower() for p in self.vault_dir.iterdir() if p.is_dir()}
            project_id = slugify(title, used_ids)
            proj_dir = self.vault_dir / project_id
            proj_dir.mkdir(parents=True, exist_ok=True)
            buckets = ["todo", "doing", "done"]
            yaml_text = yaml.safe_dump({"title": title, "buckets": buckets}, sort_keys=False, allow_unicode=True).strip()
            atomic_write(proj_dir / "index.md", f"---\n{yaml_text}\n---\n")
            self._send_json(HTTPStatus.CREATED, {"id": project_id, "title": title, "buckets": buckets})
            return
        if len(parts) == 4 and parts[:2] == ["api", "projects"] and parts[3] == "tasks":
            proj_dir = self.vault_dir / parts[2]
            if not proj_dir.is_dir():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Project not found"})
                return
            payload = self._read_json()
            used_ids = {p.stem.lower() for p in self.vault_dir.glob("*/*.md")}
            title = str(payload.get("title") or "Untitled Task").strip() or "Untitled Task"
            task_id = slugify(title, used_ids)
            task = {
                "id": task_id,
                "project_id": parts[2],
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
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_PATCH(self) -> None:  # noqa: N802
        parts = [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]
        if len(parts) == 3 and parts[:2] == ["api", "projects"]:
            proj_dir = self.vault_dir / parts[2]
            if not proj_dir.is_dir():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Project not found"})
                return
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
            if isinstance(updates.get("buckets"), list):
                meta["buckets"] = [str(b) for b in updates["buckets"]]
            rename = updates.get("rename_bucket")
            if isinstance(rename, dict) and rename.get("from") and rename.get("to"):
                old_b, new_b = str(rename["from"]), str(rename["to"])
                for p in proj_dir.glob("*.md"):
                    if p.name.startswith(".") or p.name.lower() in IGNORED_FILES:
                        continue
                    t_meta, _ = parse_frontmatter(p.read_text(encoding="utf-8"))
                    t = read_task_file(p, parts[2])
                    if t["status"] == old_b:
                        t["status"] = new_b
                        write_task_file(p, t, t_meta)
            yaml_text = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True).strip()
            content = f"---\n{yaml_text}\n---\n\n{body}" if body else f"---\n{yaml_text}\n---\n"
            atomic_write(index_path, content)
            self._send_json(HTTPStatus.OK, {"id": parts[2], "buckets": meta.get("buckets", [])})
            return
        if len(parts) == 5 and parts[:2] == ["api", "projects"] and parts[3] == "tasks":
            task_path = self.vault_dir / parts[2] / f"{parts[4]}.md"
            if not task_path.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Task not found"})
                return
            existing_meta, _ = parse_frontmatter(task_path.read_text(encoding="utf-8"))
            current = read_task_file(task_path, parts[2])
            updates = self._read_json()
            for key in ("title", "status", "position", "tags", "due_date", "planned_date", "priority", "color", "body"):
                if key in updates:
                    current[key] = updates[key]
            target_proj = str(updates.get("project_id") or parts[2])
            if target_proj != parts[2]:
                target_dir = self.vault_dir / target_proj
                if not target_dir.is_dir():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Target project not found"})
                    return
                target_buckets = ["todo", "doing", "done"]
                target_index = target_dir / "index.md"
                if target_index.is_file():
                    idx_meta, _ = parse_frontmatter(target_index.read_text(encoding="utf-8"))
                    if isinstance(idx_meta.get("buckets"), list) and idx_meta["buckets"]:
                        target_buckets = [
                            str(b["name"]) if isinstance(b, dict) and b.get("name") else str(b)
                            for b in idx_meta["buckets"]
                        ]
                if current["status"] not in target_buckets:
                    current["status"] = target_buckets[0]
                current["project_id"] = target_proj
                write_task_file(target_dir / f"{parts[4]}.md", current, existing_meta)
                task_path.unlink()
            else:
                write_task_file(task_path, current, existing_meta)
            self._send_json(HTTPStatus.OK, current)
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_DELETE(self) -> None:  # noqa: N802
        parts = [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]
        if len(parts) == 5 and parts[:2] == ["api", "projects"] and parts[3] == "tasks":
            task_path = self.vault_dir / parts[2] / f"{parts[4]}.md"
            if not task_path.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Task not found"})
                return
            task_path.unlink()
            self._send_json(HTTPStatus.NO_CONTENT, {})
            return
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


def purge_old_done(vault_dir: Path, days: int) -> tuple[int, int, float, float]:
    t0 = time.perf_counter()
    cutoff = datetime.now(UTC).timestamp() - days * 86_400 if days > 0 else None
    loaded = 0
    purged = 0
    purge_elapsed = 0.0
    for proj_dir in vault_dir.iterdir():
        if not proj_dir.is_dir() or proj_dir.name.startswith("."):
            continue
        for md_file in proj_dir.glob("*.md"):
            if md_file.name.startswith(".") or md_file.name.lower() in IGNORED_FILES:
                continue
            try:
                task = read_task_cached(md_file, proj_dir.name)
            except yaml.YAMLError:
                continue
            if cutoff and task["status"].lower() == "done" and task.get("updated_at"):
                try:
                    if datetime.fromisoformat(task["updated_at"]).timestamp() < cutoff:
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
    default_vault = os.environ.get("VAULT_PATH") or os.environ.get("JOTTER_VAULT") or "./vault"
    default_static = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    default_purge = int(os.environ.get("PURGE_DONE_DAYS") or 90)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", type=Path, default=Path(default_vault), help="Path to the vault")
    parser.add_argument("--static", type=Path, default=default_static, help="Optional static dist directory")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--purge-done-days", type=int, default=default_purge, help="Purge done tasks older than N days on startup (default: 90, 0 = off)")
    args = parser.parse_args()

    VaultHandler.vault_dir = args.vault.resolve()
    VaultHandler.vault_dir.mkdir(parents=True, exist_ok=True)
    VaultHandler.static_dir = args.static.resolve() if args.static and args.static.is_dir() else None
    server = QuietHTTPServer((args.host, args.port), VaultHandler)
    print(f"Serving {VaultHandler.vault_dir} on http://{args.host}:{args.port}")

    def _startup_scan() -> None:
        loaded, purged, load_elapsed, purge_elapsed = purge_old_done(
            VaultHandler.vault_dir, args.purge_done_days
        )
        print(f"Loaded {loaded} tasks in {load_elapsed:.2f}s")
        if purged:
            print(f"Purged {purged} done tasks older than {args.purge_done_days} days in {purge_elapsed:.2f}s")

    threading.Thread(target=_startup_scan, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.server_close()


if __name__ == "__main__":
    main()
