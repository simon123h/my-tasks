# my-tasks: notes for agents

Minimal, local-first Kanban web UI for managing a Markdown task vault.

## Structure

- `backend/server.py`: Python 3.10+ stdlib `ThreadingHTTPServer` + `pyyaml` API and static server.
- `backend/tests/`: `pytest` unit tests and golden vault-format fixture tests (`tests/fixtures/`).
- `frontend/src/`: Vue 3 (Composition API) + TypeScript + `@lucide/vue` (plain `ref()`/`reactive()` stores, minimal History API `router.ts`, shared CSS in `styles/`, `composables/`, `utils/`, `components/`).
- `docs/`: `architecture.md` (arc42), `specs/spec.md`, and `adr/`.
- `.github/workflows/`: `ci.yml` (`pytest`, `npm ci`, build, `vitest`) and `release.yml` (zip with `frontend/dist/` and pure-Python `pyyaml`, stripping `_yaml` binaries).

## Constraints & Conventions

- **Node.js 24+** for frontend development/CI (`engines.node >= 24.0.0`); runtime deployment via release `.zip` requires Python 3.10+ only.
- **Vite build:** `build.minify` is `false` for readable output.
- **No database/index:** Reads and writes `<vault>/<project>/<task>.md` directly using atomic writes (`os.replace()`), preserving unknown frontmatter keys.
- **Commits:** Use Conventional Commits (`feat`, `fix`, `style`, `refactor`, `test`, `docs`, `chore`, `ci`).

## Commands

- `npm install` (root): installs `frontend/` dependencies via npm workspaces.
- `npm run dev`: starts `backend/server.py` (:8080) and Vite (:5173).
- `npm run build`: runs `vue-tsc -b && vite build`.
- `npm run serve`: serves `backend/server.py` + `frontend/dist/` on :8080.
- `pytest` (backend), `npm --prefix frontend run lint` (`oxlint`), and `npm --prefix frontend test` (frontend).
