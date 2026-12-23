# my-tasks

[![CI](https://github.com/simon123h/my-tasks/actions/workflows/ci.yml/badge.svg)](https://github.com/simon123h/my-tasks/actions/workflows/ci.yml)
[![Latest Release](https://badgen.net/github/release/simon123h/my-tasks?color=orange)](https://github.com/simon123h/my-tasks/releases/latest)
[![Python Version](https://img.shields.io/badge/Python-v3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Vue Version](https://img.shields.io/badge/Vue.js-v3.5+-4FC08D?logo=vue.js&logoColor=white)](https://vuejs.org/)
[![Lines of Code](https://img.shields.io/endpoint?url=https%3A%2F%2Ftokei.kojix2.net%2Fbadge%2Fgithub%2Fsimon123h%2Fmy-tasks%2Flines)](https://github.com/simon123h/my-tasks)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

A minimal, local-first Kanban web UI for managing a Markdown task vault.

## Features

- **Kanban board:** Flat-lane columns with 1/2/3-column card grids, drag-and-drop reordering (tasks, columns, projects) with ghost previews, and hidden `done` / `archive` toggles.
- **Task editor:** Markdown notes, `Ctrl+Space` checklist toggle, `Add checklist item` input, `Ctrl+Enter` save, colors, priorities, due/planned dates, and tags.
- **Keyboard-driven:** `↑`/`↓`/`←`/`→` navigation, `Space` multi-select + marquee selection, bulk action bar (`m`, `⇧P`, `p`, `c`, `t`, `⇧V`, `⇧A`), and `?` shortcut cheatsheet.
- **Filtering:** Instant search by text, `#tag`, `!priority` / `!p0`–`!p4` / `!important`, `recent:<N>d`, `review:<N>d`, `plan:<N>d`, `due:<N>d`, plus quick-filter pills.
- **Themes & i18n:** 9 color themes and English / German UI (`localStorage`).

## Quick Start (Release Zip)

Download `my-tasks-vX.Y.Z.zip` from GitHub Releases (includes pre-built `frontend/dist/` and vendored pure-Python `pyyaml`—no `npm` or `pip` required), or `my-tasks-vX.Y.Z-slim.zip` if `pyyaml` is already installed (e.g. Anaconda):

```bash
unzip my-tasks-vX.Y.Z.zip
cd my-tasks
python3 backend/server.py --vault /path/to/your/vault
```

Open `http://127.0.0.1:8080` in your browser.

## Run from Source

Requires Python 3.10+ (with `pyyaml`) and Node.js 24+:

```bash
npm install
npm run dev     # starts backend (:8080) + Vite dev server (:5173)
npm run build   # builds frontend/dist/
npm run serve   # serves backend + frontend/dist/ on :8080
```

## Documentation

- [Application Specification](docs/specs/spec.md)
- [Architecture (arc42)](docs/architecture.md)
- [ADRs](docs/adr/0001-minimal-stack.md)
