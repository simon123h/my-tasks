# Architecture (`my-tasks`)

This document follows the **arc42** template.

## 1. Introduction and Goals

`my-tasks` is a minimal, local-first Kanban web UI for managing a Jotter-compatible Markdown vault.

- **Quality Goals:**
  - **Simplicity:** Minimal dependency footprint and small, auditable codebase.
  - **Compatibility:** Full read/write compatibility with Jotter Vault Format v1 (including preserving unknown frontmatter keys).
  - **Portability:** Python 3.10+ backend and Node.js 24+ frontend (build/CI).

## 2. Architecture Constraints

- **Backend:** Python 3.10+ using stdlib `http.server` and `pyyaml` only.
- **Frontend:** Vue 3 (Composition API), TypeScript, Vite, `@lucide/vue`.
- **Node.js:** Node.js 24+ for frontend development and CI (`engines.node >= 24.0.0`).
- **Storage:** Direct filesystem access to `<vault>/<project>/<task>.md`—no SQLite index or background sync.

## 3. System Scope and Context

```mermaid
flowchart LR
    User["User (Browser)"] -->|"HTTP / JSON"| Frontend["Vue 3 + Vite SPA"]
    Frontend -->|"/api/* (Vite proxy)"| Backend["Python ThreadingHTTPServer"]
    Backend -->|"Read / Atomic Write (.md)"| Vault["Jotter Markdown Vault"]
```

## 4. Solution Strategy

- **Zero-database backend:** Scans project folders and `.md` files on demand, using `os.replace()` for atomic writes.
- **Kanban-first frontend:** Single-project Kanban board with client-side `#tag`, `!priority`, and text filtering, smart quick-add, and clickable `- [ ]` / `- [x]` checklists.

## 5. Building Block View

- `backend/server.py`: HTTP request handler (`VaultHandler`), YAML frontmatter parser/writer, and slug generator.
- `frontend/src/stores/vault.ts`: Plain Vue `ref()`/`reactive()` store managing projects, tasks, and API calls.
- `frontend/src/App.vue`: Sidebar + Kanban board layout.
- `frontend/src/router.ts`: Minimal History API helper for `/projects/:projectId`.

## 6. Runtime View

1. On load, `App.vue` calls `store.loadProjects()` (`GET /api/projects`).
2. Selecting a project fetches its tasks (`GET /api/projects/{id}/tasks`).
3. Creating, editing, moving, or deleting a task sends `POST`, `PATCH`, or `DELETE` to `/api/projects/{id}/tasks/...`, which atomically updates the corresponding `.md` file.

## 7. Deployment View

- **Development:** Run `python3 backend/server.py --vault /path/to/vault` and `npm run dev` in `frontend/`.
- **Production:** Build `frontend/` with `npm run build` and serve static assets.

## 8. Cross-cutting Concepts

- **Atomic writes:** Writes go to a temporary file in the same directory before `os.replace()`.
- **Frontmatter preservation:** Known keys are ordered; unknown keys are preserved untouched.

## 9. Architecture Decisions

See [docs/adr/](adr/0001-minimal-stack.md).
