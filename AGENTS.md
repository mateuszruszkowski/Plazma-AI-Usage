# Repository Guidelines

## Project Structure & Module Organization

This repository is currently a planning scaffold for a KDE Plasma 6 AI usage widget. The product requirements and research prompts live in `PROMPT.md`; treat that file as the source of truth until implementation starts. The workspace file is `ai-usage-widget.code-workspace`.

When code is added, keep the structure predictable:

- `plasmoid/` for QML, metadata, icons, and Plasma package files.
- `daemon/` for a local Python or Go usage-service backend, if the hybrid architecture is chosen.
- `tests/` for unit and integration tests with mocked provider APIs.
- `docs/` for research notes, implementation plans, screenshots, and release notes.
- `scripts/` for install, uninstall, packaging, and local smoke-test helpers.

## Build, Test, and Development Commands

No build system exists yet. Add commands as soon as tooling lands and document them here. Expected examples:

- `kpackagetool6 -i plasmoid/` installs the widget locally.
- `kpackagetool6 -r <package.id>` removes a local test install.
- `pytest` runs Python tests if the daemon uses Python.
- `go test ./...` runs Go tests if the daemon uses Go.

Prefer `podman` over `docker` on Fedora 44, but this native desktop widget should not require containers for normal development.

## Coding Style & Naming Conventions

Keep QML components in PascalCase, for example `UsagePanel.qml`. Use snake_case for Python modules and lowercase hyphenated names for shell scripts, for example `install-local.sh`. Prefer small provider adapters named by source, such as `claude`, `codex`, and `gemini`. Do not commit secrets, tokens, or local config files.

## Testing Guidelines

Provider integrations must be tested with mocked HTTP or mocked CLI output. Do not require real API keys in automated tests. Add a manual KDE Plasma 6 smoke checklist for install, refresh, error states, and uninstall behavior before the first release.

## Commit & Pull Request Guidelines

This directory is not currently a Git repository, so there is no project history to infer conventions from. Once initialized, use short imperative commits, preferably Conventional Commits such as `feat: add plasmoid skeleton` or `test: cover codex usage adapter`.

Pull requests should include scope, verification commands, linked issues if any, and screenshots or screen recordings for UI changes.

## Security & Agent-Specific Instructions

Keep all usage aggregation local. Store secrets under `~/.config/ai-usage-widget/` with restrictive permissions and scrub keys from logs. Follow the research-first workflow in `PROMPT.md` before implementation: compare architecture options, document findings in `docs/research.md`, then write an implementation plan before coding.
