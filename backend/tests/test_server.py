import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server import VaultHandler, list_projects, parse_frontmatter, slugify


def test_parse_frontmatter_and_slugify() -> None:
    meta, body = parse_frontmatter("---\ntitle: Hello\nstatus: todo\n---\n\nBody text\n")
    assert meta["title"] == "Hello"
    assert meta["status"] == "todo"
    assert body == "Body text\n"

    used: set[str] = set()
    assert slugify("Hello World!", used) == "hello-world"
    assert slugify("Hello World!", used).startswith("hello-world-")


def test_list_projects(tmp_path: Path) -> None:
    proj = tmp_path / "work"
    proj.mkdir()
    (proj / "index.md").write_text(
        "---\ntitle: Work\nbuckets: [todo, done]\n---\n", encoding="utf-8"
    )

    projects = list_projects(tmp_path)
    assert projects == [
        {"id": "work", "title": "Work", "buckets": ["todo", "done"], "position": 1000.0}
    ]


def _req(
    url: str, method: str = "GET", payload: dict | None = None
) -> tuple[int, dict | list | None]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = Request(url, data=data, headers=headers, method=method)
    with urlopen(req) as resp:
        raw = resp.read()
        return resp.status, json.loads(raw) if raw else None


def test_http_crud_exclude_and_cross_project_move(tmp_path: Path) -> None:
    (tmp_path / "p1").mkdir()
    (tmp_path / "p1" / "index.md").write_text("---\ntitle: P1\nbuckets: [todo, doing, done]\n---\n")
    (tmp_path / "p2").mkdir()
    (tmp_path / "p2" / "index.md").write_text("---\ntitle: P2\nbuckets: [inbox, done]\n---\n")

    VaultHandler.vault_dir = tmp_path
    VaultHandler.static_dir = None
    srv = ThreadingHTTPServer(("127.0.0.1", 0), VaultHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"
        status, created = _req(
            f"{base}/api/projects/p1/tasks", "POST", {"title": "My Task", "status": "doing"}
        )
        assert status == 201 and isinstance(created, dict)
        tid = created["id"]

        _req(f"{base}/api/projects/p1/tasks", "POST", {"title": "Done Task", "status": "done"})
        _, filtered = _req(f"{base}/api/projects/p1/tasks?exclude=done")
        assert isinstance(filtered, list) and len(filtered) == 1

        status, moved = _req(f"{base}/api/projects/p1/tasks/{tid}", "PATCH", {"project_id": "p2"})
        assert status == 200 and isinstance(moved, dict)
        assert moved["project_id"] == "p2" and moved["status"] == "inbox"
        assert (tmp_path / "p2" / f"{tid}.md").is_file()
        assert not (tmp_path / "p1" / f"{tid}.md").exists()

        status, body = _req(f"{base}/api/projects/p2/tasks/{tid}", "DELETE")
        assert status == 204 and body is None

        status, new_proj = _req(f"{base}/api/projects", "POST", {"title": "New Proj"})
        assert status == 201 and isinstance(new_proj, dict) and new_proj["id"] == "new-proj"

        _req(f"{base}/api/projects/new-proj/tasks", "POST", {"title": "T1", "status": "todo"})
        status, _ = _req(
            f"{base}/api/projects/new-proj",
            "PATCH",
            {
                "title": "Renamed",
                "buckets": ["backlog", "done"],
                "rename_bucket": {"from": "todo", "to": "backlog"},
            },
        )
        assert status == 200
        _, proj_tasks = _req(f"{base}/api/projects/new-proj/tasks")
        assert isinstance(proj_tasks, list) and proj_tasks[0]["status"] == "backlog"
    finally:
        srv.shutdown()
        srv.server_close()


def test_purge_old_done(tmp_path: Path) -> None:
    proj = tmp_path / "demo"
    proj.mkdir()
    (proj / "old-done.md").write_text(
        "---\ntitle: Old Done\nstatus: done\nupdated_at: '2020-01-01T00:00:00+00:00'\n---\n",
        encoding="utf-8",
    )
    (proj / "new-done.md").write_text(
        "---\ntitle: New Done\nstatus: done\nupdated_at: '2099-01-01T00:00:00+00:00'\n---\n",
        encoding="utf-8",
    )
    (proj / "old-todo.md").write_text(
        "---\ntitle: Old Todo\nstatus: todo\nupdated_at: '2020-01-01T00:00:00+00:00'\n---\n",
        encoding="utf-8",
    )

    from server import purge_old_done

    loaded, purged, load_s, purge_s = purge_old_done(tmp_path, 90)
    assert loaded == 2
    assert purged == 1
    assert load_s >= 0.0 and purge_s >= 0.0
    assert not (proj / "old-done.md").exists()
    assert (proj / "new-done.md").exists()
    assert (proj / "old-todo.md").exists()

    loaded2, purged2, _, _ = purge_old_done(tmp_path, 0)
    assert loaded2 == 2 and purged2 == 0


def test_list_tasks_skip_errors(tmp_path: Path) -> None:
    import pytest
    import yaml

    from server import list_tasks

    proj = tmp_path / "demo"
    proj.mkdir()
    (proj / "valid.md").write_text("---\ntitle: Valid\nstatus: todo\n---\n", encoding="utf-8")
    (proj / "broken.md").write_text("---\ntitle: [unclosed\n---\n", encoding="utf-8")

    tasks = list_tasks(proj, "demo", skip_errors=True)
    assert [t["id"] for t in tasks] == ["valid"]

    with pytest.raises(yaml.YAMLError):
        list_tasks(proj, "demo", skip_errors=False)


def test_static_serving_and_no_store(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    static = tmp_path / "dist"
    assets = static / "assets"
    assets.mkdir(parents=True)
    (static / "index.html").write_text("<html>app</html>", encoding="utf-8")
    (assets / "app.js").write_text("console.log('ok');", encoding="utf-8")

    VaultHandler.vault_dir = vault
    VaultHandler.static_dir = static
    srv = ThreadingHTTPServer(("127.0.0.1", 0), VaultHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urlopen(f"{base}/") as resp:
            assert resp.status == 200
            assert resp.headers.get("Cache-Control") == "no-store"
            assert resp.read() == b"<html>app</html>"

        # SPA fallback for client-side project routes also returns no-store index.html
        with urlopen(f"{base}/projects/demo") as resp:
            assert resp.status == 200
            assert resp.headers.get("Cache-Control") == "no-store"
            assert resp.read() == b"<html>app</html>"

        # Static assets use ETag + no-cache and return 304 when unchanged
        with urlopen(f"{base}/assets/app.js") as resp:
            assert resp.status == 200
            assert resp.headers.get("Cache-Control") == "no-cache"
            etag = resp.headers.get("ETag")
            assert etag
            assert resp.read() == b"console.log('ok');"

        from urllib.error import HTTPError

        try:
            urlopen(Request(f"{base}/assets/app.js", headers={"If-None-Match": etag}))
            raise AssertionError("Expected 304 Not Modified")
        except HTTPError as err:
            assert err.code == 304
    finally:
        srv.shutdown()
        srv.server_close()


def test_patch_project_preserves_index_metadata(tmp_path: Path) -> None:
    proj = tmp_path / "rich"
    proj.mkdir()
    index_path = proj / "index.md"
    index_path.write_text(
        "---\n"
        "title: Rich\n"
        "custom_key: keep-me\n"
        "buckets:\n"
        "  - name: todo\n"
        "    title: To Do\n"
        "    color: blue\n"
        "    max_tasks: 5\n"
        "    is_default: true\n"
        "  - name: done\n"
        "    title: Done\n"
        "    done_clean_period: 30d\n"
        "---\n\n"
        "Project notes.\n",
        encoding="utf-8",
    )

    VaultHandler.vault_dir = tmp_path
    VaultHandler.static_dir = None
    srv = ThreadingHTTPServer(("127.0.0.1", 0), VaultHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"
        status, body = _req(
            f"{base}/api/projects/rich",
            "PATCH",
            {
                "buckets": ["backlog", "done"],
                "rename_bucket": {"from": "todo", "to": "backlog"},
            },
        )
        assert status == 200 and body == {"id": "rich", "buckets": ["backlog", "done"]}
        meta, notes = parse_frontmatter(index_path.read_text(encoding="utf-8"))
        assert meta["custom_key"] == "keep-me"
        assert meta["buckets"][0] == {
            "name": "backlog",
            "title": "To Do",
            "color": "blue",
            "max_tasks": 5,
            "is_default": True,
        }
        assert meta["buckets"][1] == {
            "name": "done",
            "title": "Done",
            "done_clean_period": "30d",
        }
        assert notes.strip() == "Project notes."

        # Standalone rename_bucket without `buckets` updates index.md and keeps metadata
        status, body = _req(
            f"{base}/api/projects/rich",
            "PATCH",
            {"rename_bucket": {"from": "backlog", "to": "inbox"}},
        )
        assert status == 200 and body == {"id": "rich", "buckets": ["inbox", "done"]}
        meta, _ = parse_frontmatter(index_path.read_text(encoding="utf-8"))
        assert meta["buckets"][0]["name"] == "inbox"
        assert meta["buckets"][0]["color"] == "blue"

        # Renaming onto an existing bucket does not overwrite the target bucket's metadata
        status, body = _req(
            f"{base}/api/projects/rich",
            "PATCH",
            {"buckets": ["inbox", "done"], "rename_bucket": {"from": "inbox", "to": "done"}},
        )
        assert status == 200 and body == {"id": "rich", "buckets": ["inbox", "done"]}
        meta, _ = parse_frontmatter(index_path.read_text(encoding="utf-8"))
        assert meta["buckets"][1] == {
            "name": "done",
            "title": "Done",
            "done_clean_period": "30d",
        }
    finally:
        srv.shutdown()
        srv.server_close()


def test_resolve_within_and_local_guard(tmp_path: Path) -> None:
    import pytest

    from server import is_local_request_allowed, resolve_within

    proj = tmp_path / "work"
    proj.mkdir()
    assert resolve_within(tmp_path, "work") == proj.resolve()
    assert resolve_within(tmp_path, "work", "task.md") == (proj / "task.md").resolve()

    for bad in ("..", ".", "../etc", "a/b", "a\\b", ""):
        with pytest.raises(ValueError):
            resolve_within(tmp_path, bad)

    assert is_local_request_allowed("127.0.0.1", "127.0.0.1:8080", None) is True
    assert is_local_request_allowed("127.0.0.1", "localhost:8080", "http://localhost:5173") is True
    assert is_local_request_allowed("127.0.0.1", "evil.example:8080", None) is False
    assert is_local_request_allowed("127.0.0.1", "127.0.0.1:8080", "https://evil.example") is False
    assert is_local_request_allowed("0.0.0.0", "myhost.local:8080", "https://any.example") is True


def test_atomic_write_concurrent_and_cache_eviction(tmp_path: Path) -> None:
    from server import _TASK_CACHE, atomic_write, list_tasks

    target = tmp_path / "note.md"
    errors: list[Exception] = []

    def _writer(i: int) -> None:
        try:
            atomic_write(target, f"value-{i}")
        except OSError as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=_writer, args=(i,)) for i in range(12)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert not errors
    assert target.read_text(encoding="utf-8").startswith("value-")
    assert list(tmp_path.glob(".*.tmp")) == []

    # Cache eviction on delete and cross-project move
    (tmp_path / "p1").mkdir()
    (tmp_path / "p2").mkdir()
    (tmp_path / "p1" / "t1.md").write_text("---\ntitle: T1\nstatus: todo\n---\n", encoding="utf-8")
    (tmp_path / "p1" / "t2.md").write_text("---\ntitle: T2\nstatus: todo\n---\n", encoding="utf-8")
    list_tasks(tmp_path / "p1", "p1")
    t1_path = tmp_path / "p1" / "t1.md"
    t2_path = tmp_path / "p1" / "t2.md"
    assert t1_path in _TASK_CACHE and t2_path in _TASK_CACHE

    VaultHandler.vault_dir = tmp_path
    VaultHandler.static_dir = None
    srv = ThreadingHTTPServer(("127.0.0.1", 0), VaultHandler)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        base = f"http://127.0.0.1:{port}"
        _req(f"{base}/api/projects/p1/tasks/t1", "PATCH", {"project_id": "p2"})
        assert t1_path not in _TASK_CACHE
        _req(f"{base}/api/projects/p1/tasks/t2", "DELETE")
        assert t2_path not in _TASK_CACHE
    finally:
        srv.shutdown()
        srv.server_close()
