# my-tasks Specification

## 1. Goal

Provide a minimal, zero-database Kanban web application for managing a Jotter-compatible Markdown vault. The application reads and writes `<vault>/<project>/<task>.md` files directly on disk while preserving full compatibility with Jotter Vault Format v1.

## 2. Tech Stack & Constraints

- **Backend:** Python 3.10+ using stdlib `http.server` (`ThreadingHTTPServer`) + `pyyaml` (no web framework). Defaults to port `8080` and serves `../frontend/dist` when present.
- **Frontend:** Vue 3 (Composition API) + TypeScript + Vite (`build.minify: false`).
  - **Runtime dependencies:** `vue`, `@lucide/vue`.
  - **Dev dependencies:** `vite` (^8.4.4), `@vitejs/plugin-vue`, `esbuild`, `oxlint`, `typescript`, `vue-tsc` (^3.3.13), `vitest`, `@vitest/coverage-v8`, `@vue/test-utils`.
- **Node.js:** **Node 24+** for frontend development and CI (`engines.node >= 24.0.0`).
- **Storage:** Direct filesystem reads/writes to the configured vault directory. No SQLite index (`tasks.db`), no background file watchers.
- **UI Preferences (`localStorage`):** Color theme (`my-notes-theme`), language `en`/`de` (`my-notes-lang`), per-column 1/2/3-col grid (`my-notes-col-grid:*`), sidebar project order (`my-notes-project-order`), and planning horizon (`my-notes-horizon`).

## 3. Scope

### 3.1 Included Features

1. **Projects Sidebar**
   - Lists all project folders in the vault (skipping `.`-prefixed folders and `tasks.db`).
   - Reads `<project>/index.md` for project display name and bucket definitions (falls back to `todo`, `doing`, `done` or task statuses if missing).
2. **Kanban Board**
   - Displays one column per bucket.
   - Drag-and-drop (and/or quick-move) tasks between buckets, updating `status` and `position`.
   - Tasks sorted by `position` ascending.
3. **Task CRUD & Editor**
   - Create, edit, and delete tasks.
   - Editable fields: `title`, `status`, `due_date`, `planned_date`, `priority`, `tags`, and Markdown `body`.
   - Preserves unknown frontmatter keys when updating a task file.
   - Generates unique slug-based task IDs on creation.
4. **Smart Quick-Add**
   - Parses inline tokens from the quick-add input:
     - `#tag` → `tags`
     - `!low` / `!medium` / `!high` / `!urgent` → `priority`
     - `due:YYYY-MM-DD` → `due_date`
     - `plan:YYYY-MM-DD` / `YYYY-Www` / `YYYY-MM` → `planned_date`
5. **Clickable Checklists**
   - Renders `- [ ]` and `- [x]` items in the task body as interactive checkboxes that toggle and persist directly to the Markdown body.
6. **Quick Filter**
   - Client-side text, `#tag`, and `!priority` filter in the board header.
7. **Keyboard Shortcuts (v1)**
   - `q`: focus/open quick-add
   - `/`: focus quick filter
   - `Esc`: close modal/editor or clear focus
8. **Phase 2: Keyboard Navigation & Bulk Actions**
   - Arrow-key navigation across cards/columns, `Space` to toggle multi-selection, and a bulk action bar (move bucket, delete, tag).

### 3.2 Excluded Features

- Planning view
- Live reload / file-system polling
- SQLite index (`tasks.db`) & background sync
- Git / Time Machine integration
- Canvas & Timeboxing / Timeblocks
- Multi-vault switcher & intricate settings
- Reminders / desktop notifications
- Recurring task automation
- Attachment upload UI (existing attachment files/links are left untouched)

## 4. Backend API

| Method   | Path                                         | Description                                   |
| :------- | :------------------------------------------- | :-------------------------------------------- |
| `GET`    | `/api/projects`                              | List all projects (`id`, `title`, `buckets`)  |
| `GET`    | `/api/projects/{project_id}/tasks`           | List all tasks in a project                   |
| `POST`   | `/api/projects/{project_id}/tasks`           | Create a new task                             |
| `PATCH`  | `/api/projects/{project_id}/tasks/{task_id}` | Update task fields, status, position, or body |
| `DELETE` | `/api/projects/{project_id}/tasks/{task_id}` | Delete a task file                            |

## 5. Vault & Frontmatter Rules

- **Vault path:** Configured via `--vault` CLI argument or `VAULT_PATH` environment variable (defaults to `./vault`).
- **Frontmatter:** YAML between `---` lines. Known keys (`type`, `id`, `project_id`, `title`, `status`, `position`, `tags`, `due_date`, `planned_date`, `priority`, `created_at`, `updated_at`) are updated; unknown keys are preserved as-is.
- **Atomic writes:** Write to a temporary file in the same directory and `os.replace()` to prevent partial writes.
