# Architecture: local Mac host, portable SSD data

Offline Kit is a local browser UI plus Python CLI/backend—not Docker-first, a bootable OS or a hosted service. A compatible Mac runs ordinary applications; the removable SSD holds your AI weights, content, indexes, projects and user state.

~~~text
Mac browser
  -> FastAPI + built React/Vite UI (127.0.0.1:8011)
     -> SSD SQLite/FTS5 catalog and local content
     -> SSD runtime/ui/ conversation state
     -> managed Ollama (127.0.0.1:11435)
        -> SSD models/ollama/ weights
~~~

The `scripts/serve_ui_offline.sh` launcher requires a compatible SSD-local Python environment under `projects/offline-lab/.venv/` and compiled `frontend/dist`. Once built, Node/npm are not needed for the normal browser launch.

## Ownership and boundaries

| Mac host | SSD |
| --- | --- |
| macOS, compatible Command Line Tools, Git/Make | Project checkout, scripts and configuration |
| Ollama application/runtime and optional editor | Model weights (`models/ollama/`) |
| Browser/device integrations | Knowledge (`knowledge/`), SQLite catalog (`index/`) |
| Host tools installed after reviewed provisioning | Projects, Python/cache environments, `runtime/ui/` and logs |
| — | Staged installers and package caches |

Large assets are kept on SSD where possible; not every application is portable across Macs or user accounts. Python environments and caches may need rebuilding when paths or architectures change.

## Main subsystems

- `frontend/`: React, TypeScript, Vite UI; `src/offline_kit/`: FastAPI app.
- `scripts/index.py`: bounded extraction and search catalog.
- `scripts/ai.py`: local translation, optional semantic search, source-grounded answers and evaluation.
- `scripts/content.py` and `scripts/library.py`: opt-in content planning/acquisition with provenance.
- `bootstrap.sh` and `scripts/eject_offline.sh`: verified startup, recovery and safe stop.

Offline baseline chat/search is localhost-only. Explicit initial provisioning, model download, registered repo update and web handoffs can use the network. Do not add undisclosed hosted fallbacks or default LAN listeners.

## Extend safely

Start with [developer instructions](../AGENTS.md), [specification](SPEC.md), [contributing](contributing.md), [UI technical architecture](ui/TECHNICAL_ARCHITECTURE.md) and [content pipeline](CONTENT.md). Track new model dependencies, licenses, storage, memory, source trust, error states and disconnected behavior.

The accepted M1 evidence covers a particular setup and small workload, not arbitrary clean-machine portability or Pi/iPhone parity; see [offline recovery](OFFLINE_REBUILD.md).
