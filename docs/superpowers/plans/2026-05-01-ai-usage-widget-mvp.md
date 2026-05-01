# AI Usage Widget MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a KDE Plasma 6 panel widget that displays local subscription-oriented usage status for Claude Code, Codex CLI, and Gemini CLI without leaking secrets or pretending estimated data is exact.

**Architecture:** Use a hybrid architecture: QML Plasmoid for the panel/popup UI, Python daemon for provider discovery, parsing, caching, local state, security checks, and refresh scheduling. For MVP integration, expose a read-only localhost HTTP API on `127.0.0.1` because QML can consume it with `XMLHttpRequest`; keep the daemon boundary versioned so D-Bus can replace HTTP after the MVP without changing provider adapters.

**Tech Stack:** KDE Plasma 6 Plasmoid/QML, Python 3.12+, `pytest`, `ruff`, TOML config, JSON state cache, `systemd --user`, localhost HTTP, `kpackagetool6`, `plasmoidviewer`.

---

## Source Documents

- `PROMPT.md` is the product requirements source.
- `docs/research.md` is the research baseline and answers the 7 pre-code questions.
- `docs/plan.md` is the high-level project plan and checkpoint list.

## Data Rules

Every provider result must make precision explicit.

Allowed `source` values:

- `official_api`
- `official_cloud`
- `local_cli`
- `local_logs`
- `browser_sync_labs`
- `manual`
- `unavailable`

Allowed `confidence` values:

- `exact`
- `reported`
- `estimate`
- `unknown`

The UI must show `unavailable` and `estimate` states honestly. It must not convert local log estimates into official remaining subscription quota.

## File Map

- `daemon/pyproject.toml`: Python package, pytest, ruff configuration, console script.
- `daemon/ai_usage_widgetd/models.py`: dataclasses/enums and JSON serialization for provider results.
- `daemon/ai_usage_widgetd/config.py`: config/secrets path handling and permission validation.
- `daemon/ai_usage_widgetd/state.py`: persistent cache in `~/.local/state/ai-usage-widget/state.json`.
- `daemon/ai_usage_widgetd/redaction.py`: log redaction helpers for tokens, cookies, and keys.
- `daemon/ai_usage_widgetd/cli.py`: `ai-usage-widgetd --once`, `--serve`, `--version`.
- `daemon/ai_usage_widgetd/http_server.py`: localhost read-only API for QML.
- `daemon/ai_usage_widgetd/provider_registry.py`: provider adapter registration and ordering.
- `daemon/ai_usage_widgetd/providers/claude_code.py`: Claude Code local CLI/log adapter.
- `daemon/ai_usage_widgetd/providers/codex_cli.py`: Codex CLI local CLI/log adapter.
- `daemon/ai_usage_widgetd/providers/gemini_cli.py`: Gemini CLI local CLI/log adapter.
- `daemon/ai_usage_widgetd/browser_profiles.py`: browser profile scanner.
- `daemon/ai_usage_widgetd/desktop_entries.py`: `.desktop` and launcher parser.
- `plasmoid/package/metadata.json`: Plasma 6 widget metadata.
- `plasmoid/package/contents/ui/main.qml`: compact and popup root.
- `plasmoid/package/contents/ui/ProviderCard.qml`: provider row/card.
- `plasmoid/package/contents/ui/UsageBar.qml`: colored usage indicator.
- `plasmoid/package/contents/ui/DaemonClient.qml`: QML HTTP client and refresh timer.
- `plasmoid/package/contents/config/main.xml`: Plasmoid settings schema.
- `plasmoid/package/contents/config/config.qml`: settings tab registration.
- `plasmoid/package/contents/ui/configGeneral.qml`: settings UI.
- `scripts/install-local.sh`: local developer install.
- `scripts/uninstall-local.sh`: local developer uninstall.
- `packaging/systemd/ai-usage-widgetd.service`: user service template.
- `docs/manual-smoke-checklist.md`: manual KDE verification checklist.

## Commit Cadence

Commit after each task when repository history exists. Use short imperative messages, for example `feat: add daemon data contract` or `test: cover browser profile discovery`.

---

### Task 1: Python Package Skeleton

**Files:**

- Create: `daemon/pyproject.toml`
- Create: `daemon/ai_usage_widgetd/__init__.py`
- Create: `daemon/ai_usage_widgetd/cli.py`
- Create: `tests/daemon/test_cli.py`

- [ ] **Step 1: Write failing CLI version test**

Create `tests/daemon/test_cli.py` with this test:

```python
import json

from ai_usage_widgetd.cli import main


def test_version_prints_package_version(capsys):
    exit_code = main(["--version"])

    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.out.strip() == "ai-usage-widgetd 0.1.0"


def test_once_outputs_json(capsys):
    exit_code = main(["--once"])

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert payload["schema_version"] == "1.0"
    assert [provider["id"] for provider in payload["providers"]] == [
        "claude_code",
        "codex_cli",
        "gemini_cli",
    ]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_cli.py -v`

Expected: FAIL because `ai_usage_widgetd` does not exist.

- [ ] **Step 3: Add package metadata and minimal CLI**

Create `daemon/pyproject.toml`:

```toml
[project]
name = "ai-usage-widgetd"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = []

[project.scripts]
ai-usage-widgetd = "ai_usage_widgetd.cli:console_main"

[tool.pytest.ini_options]
testpaths = ["../tests/daemon"]

[tool.ruff]
line-length = 100
target-version = "py312"
```

Create `daemon/ai_usage_widgetd/__init__.py`:

```python
__version__ = "0.1.0"
```

Create `daemon/ai_usage_widgetd/cli.py`:

```python
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from ai_usage_widgetd import __version__


def build_mock_payload() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "daemon_version": __version__,
        "providers": [
            {
                "id": "claude_code",
                "label": "Claude Code",
                "enabled": True,
                "auth_status": "missing_auth",
                "source": "unavailable",
                "confidence": "unknown",
                "unit": "unknown",
                "usage_percent": None,
                "used": None,
                "limit": None,
                "window_reset_at": None,
                "updated_at": None,
                "error_code": "missing_auth",
                "message": "Claude Code usage is not configured yet.",
                "explanation": "Provider adapter has not collected local CLI or log data yet.",
            },
            {
                "id": "codex_cli",
                "label": "Codex CLI",
                "enabled": True,
                "auth_status": "missing_auth",
                "source": "unavailable",
                "confidence": "unknown",
                "unit": "unknown",
                "usage_percent": None,
                "used": None,
                "limit": None,
                "window_reset_at": None,
                "updated_at": None,
                "error_code": "missing_auth",
                "message": "Codex CLI usage is not configured yet.",
                "explanation": "Provider adapter has not collected local CLI or log data yet.",
            },
            {
                "id": "gemini_cli",
                "label": "Gemini CLI",
                "enabled": True,
                "auth_status": "missing_auth",
                "source": "unavailable",
                "confidence": "unknown",
                "unit": "unknown",
                "usage_percent": None,
                "used": None,
                "limit": None,
                "window_reset_at": None,
                "updated_at": None,
                "error_code": "missing_auth",
                "message": "Gemini CLI usage is not configured yet.",
                "explanation": "Provider adapter has not collected local CLI or log data yet.",
            },
        ],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ai-usage-widgetd")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)

    if args.version:
        print(f"ai-usage-widgetd {__version__}")
        return 0

    if args.once:
        print(json.dumps(build_mock_payload(), indent=2, sort_keys=True))
        return 0

    parser.print_help()
    return 0


def console_main() -> None:
    raise SystemExit(main(sys.argv[1:]))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_cli.py -v`

Expected: PASS with `2 passed`.

- [ ] **Step 5: Commit**

Run:

```bash
git add daemon/pyproject.toml daemon/ai_usage_widgetd/__init__.py daemon/ai_usage_widgetd/cli.py tests/daemon/test_cli.py
git commit -m "feat: add daemon cli skeleton"
```

---

### Task 2: Provider Data Contract

**Files:**

- Create: `daemon/ai_usage_widgetd/models.py`
- Modify: `daemon/ai_usage_widgetd/cli.py`
- Create: `tests/daemon/test_models.py`
- Modify: `tests/daemon/test_cli.py`

- [ ] **Step 1: Write failing data contract tests**

Create `tests/daemon/test_models.py`:

```python
from ai_usage_widgetd.models import Confidence, ProviderResult, Source


def test_unavailable_result_does_not_need_usage_percent():
    result = ProviderResult.unavailable(
        provider_id="claude_code",
        label="Claude Code",
        auth_status="missing_auth",
        error_code="missing_auth",
        message="Claude Code is not authenticated.",
        explanation="No safe local usage source is available.",
    )

    payload = result.to_dict()

    assert payload["source"] == Source.UNAVAILABLE.value
    assert payload["confidence"] == Confidence.UNKNOWN.value
    assert payload["usage_percent"] is None
    assert payload["error_code"] == "missing_auth"


def test_estimate_result_requires_unit_and_explanation():
    result = ProviderResult(
        id="claude_code",
        label="Claude Code",
        enabled=True,
        auth_status="ok",
        source=Source.LOCAL_LOGS,
        confidence=Confidence.ESTIMATE,
        unit="tokens",
        usage_percent=42,
        used=4200,
        limit=10000,
        window_reset_at="2026-05-01T16:00:00+02:00",
        updated_at="2026-05-01T14:00:00+02:00",
        error_code=None,
        message="Estimated usage from local logs.",
        explanation="This is not official subscription remaining quota.",
    )

    payload = result.to_dict()

    assert payload["source"] == "local_logs"
    assert payload["confidence"] == "estimate"
    assert payload["unit"] == "tokens"
    assert payload["explanation"] == "This is not official subscription remaining quota."
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_models.py -v`

Expected: FAIL because `ai_usage_widgetd.models` does not exist.

- [ ] **Step 3: Add contract model**

Create `daemon/ai_usage_widgetd/models.py`:

```python
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum


class Source(StrEnum):
    OFFICIAL_API = "official_api"
    OFFICIAL_CLOUD = "official_cloud"
    LOCAL_CLI = "local_cli"
    LOCAL_LOGS = "local_logs"
    BROWSER_SYNC_LABS = "browser_sync_labs"
    MANUAL = "manual"
    UNAVAILABLE = "unavailable"


class Confidence(StrEnum):
    EXACT = "exact"
    REPORTED = "reported"
    ESTIMATE = "estimate"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ProviderResult:
    id: str
    label: str
    enabled: bool
    auth_status: str
    source: Source
    confidence: Confidence
    unit: str
    usage_percent: int | None
    used: int | float | None
    limit: int | float | None
    window_reset_at: str | None
    updated_at: str | None
    error_code: str | None
    message: str
    explanation: str

    @classmethod
    def unavailable(
        cls,
        *,
        provider_id: str,
        label: str,
        auth_status: str,
        error_code: str,
        message: str,
        explanation: str,
    ) -> ProviderResult:
        return cls(
            id=provider_id,
            label=label,
            enabled=True,
            auth_status=auth_status,
            source=Source.UNAVAILABLE,
            confidence=Confidence.UNKNOWN,
            unit="unknown",
            usage_percent=None,
            used=None,
            limit=None,
            window_reset_at=None,
            updated_at=None,
            error_code=error_code,
            message=message,
            explanation=explanation,
        )

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["source"] = self.source.value
        payload["confidence"] = self.confidence.value
        return payload
```

- [ ] **Step 4: Refactor CLI mock payload to use `ProviderResult`**

Replace `build_mock_payload()` in `daemon/ai_usage_widgetd/cli.py` with:

```python
def build_mock_payload() -> dict[str, object]:
    from ai_usage_widgetd.models import ProviderResult

    providers = [
        ProviderResult.unavailable(
            provider_id="claude_code",
            label="Claude Code",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Claude Code usage is not configured yet.",
            explanation="Provider adapter has not collected local CLI or log data yet.",
        ),
        ProviderResult.unavailable(
            provider_id="codex_cli",
            label="Codex CLI",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Codex CLI usage is not configured yet.",
            explanation="Provider adapter has not collected local CLI or log data yet.",
        ),
        ProviderResult.unavailable(
            provider_id="gemini_cli",
            label="Gemini CLI",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Gemini CLI usage is not configured yet.",
            explanation="Provider adapter has not collected local CLI or log data yet.",
        ),
    ]
    return {
        "schema_version": "1.0",
        "daemon_version": __version__,
        "providers": [provider.to_dict() for provider in providers],
    }
```

- [ ] **Step 5: Run tests**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_models.py tests/daemon/test_cli.py -v`

Expected: PASS with `4 passed`.

- [ ] **Step 6: Commit**

Run:

```bash
git add daemon/ai_usage_widgetd/models.py daemon/ai_usage_widgetd/cli.py tests/daemon/test_models.py tests/daemon/test_cli.py
git commit -m "feat: add provider result contract"
```

---

### Task 3: Config, State, And Redaction

**Files:**

- Create: `daemon/ai_usage_widgetd/config.py`
- Create: `daemon/ai_usage_widgetd/state.py`
- Create: `daemon/ai_usage_widgetd/redaction.py`
- Create: `tests/daemon/test_config.py`
- Create: `tests/daemon/test_state.py`
- Create: `tests/daemon/test_redaction.py`

- [ ] **Step 1: Write failing config/state/redaction tests**

Create `tests/daemon/test_config.py`:

```python
from pathlib import Path

from ai_usage_widgetd.config import AppPaths, validate_secret_permissions


def test_app_paths_are_xdg_compatible(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))

    paths = AppPaths.from_environment()

    assert paths.config_dir == tmp_path / ".config" / "ai-usage-widget"
    assert paths.state_dir == tmp_path / ".local" / "state" / "ai-usage-widget"
    assert paths.secrets_file == paths.config_dir / "secrets.toml"


def test_secret_permissions_accept_owner_read_write(tmp_path):
    secrets_file = tmp_path / "secrets.toml"
    secrets_file.write_text("", encoding="utf-8")
    secrets_file.chmod(0o600)

    assert validate_secret_permissions(secrets_file) is None


def test_secret_permissions_reject_group_readable(tmp_path):
    secrets_file = tmp_path / "secrets.toml"
    secrets_file.write_text("", encoding="utf-8")
    secrets_file.chmod(0o640)

    assert validate_secret_permissions(secrets_file) == "secrets_file_too_permissive"
```

Create `tests/daemon/test_redaction.py`:

```python
from ai_usage_widgetd.redaction import redact_secret_text


def test_redacts_common_secret_shapes():
    text = "Authorization: Bearer sk-test GEMINI_API_KEY=abc cookie=sessionid"

    redacted = redact_secret_text(text)

    assert "sk-test" not in redacted
    assert "abc" not in redacted
    assert "sessionid" not in redacted
    assert "[REDACTED]" in redacted
```

Create `tests/daemon/test_state.py`:

```python
from ai_usage_widgetd.models import ProviderResult
from ai_usage_widgetd.state import read_state, write_state


def test_state_roundtrip(tmp_path):
    state_file = tmp_path / "state.json"
    provider = ProviderResult.unavailable(
        provider_id="claude_code",
        label="Claude Code",
        auth_status="missing_auth",
        error_code="missing_auth",
        message="Missing auth.",
        explanation="No local data source is available.",
    )

    write_state(state_file, [provider])
    state = read_state(state_file)

    assert state["schema_version"] == "1.0"
    assert state["providers"][0]["id"] == "claude_code"
    assert state["providers"][0]["source"] == "unavailable"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_config.py tests/daemon/test_redaction.py tests/daemon/test_state.py -v`

Expected: FAIL because modules are missing.

- [ ] **Step 3: Add config/state/redaction modules**

Create `daemon/ai_usage_widgetd/config.py`:

```python
from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppPaths:
    config_dir: Path
    state_dir: Path
    secrets_file: Path
    config_file: Path
    state_file: Path

    @classmethod
    def from_environment(cls) -> AppPaths:
        home = Path(os.environ["HOME"])
        config_dir = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")) / "ai-usage-widget"
        state_dir = Path(os.environ.get("XDG_STATE_HOME", home / ".local" / "state")) / "ai-usage-widget"
        return cls(
            config_dir=config_dir,
            state_dir=state_dir,
            secrets_file=config_dir / "secrets.toml",
            config_file=config_dir / "config.toml",
            state_file=state_dir / "state.json",
        )


def validate_secret_permissions(path: Path) -> str | None:
    if not path.exists():
        return None
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode != 0o600:
        return "secrets_file_too_permissive"
    return None
```

Create `daemon/ai_usage_widgetd/redaction.py`:

```python
from __future__ import annotations

import re


SECRET_PATTERNS = [
    re.compile(r"Bearer\s+[^\s]+", re.IGNORECASE),
    re.compile(r"(GEMINI_API_KEY|GOOGLE_API_KEY|OPENAI_API_KEY|ANTHROPIC_AUTH_TOKEN)=([^\s]+)"),
    re.compile(r"(cookie=)([^\s]+)", re.IGNORECASE),
]


def redact_secret_text(text: str) -> str:
    redacted = text
    redacted = SECRET_PATTERNS[0].sub("Bearer [REDACTED]", redacted)
    redacted = SECRET_PATTERNS[1].sub(r"\1=[REDACTED]", redacted)
    redacted = SECRET_PATTERNS[2].sub(r"\1[REDACTED]", redacted)
    return redacted
```

Create `daemon/ai_usage_widgetd/state.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from ai_usage_widgetd import __version__
from ai_usage_widgetd.models import ProviderResult


def build_state(providers: list[ProviderResult]) -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "daemon_version": __version__,
        "providers": [provider.to_dict() for provider in providers],
    }


def write_state(path: Path, providers: list[ProviderResult]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_state(providers), indent=2, sort_keys=True), encoding="utf-8")
    path.chmod(0o600)


def read_state(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))
```

- [ ] **Step 4: Run tests**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_config.py tests/daemon/test_redaction.py tests/daemon/test_state.py -v`

Expected: PASS with `5 passed`.

- [ ] **Step 5: Commit**

Run:

```bash
git add daemon/ai_usage_widgetd/config.py daemon/ai_usage_widgetd/state.py daemon/ai_usage_widgetd/redaction.py tests/daemon/test_config.py tests/daemon/test_state.py tests/daemon/test_redaction.py
git commit -m "feat: add config state and redaction"
```

---

### Task 4: Provider Registry And Mock Adapters

**Files:**

- Create: `daemon/ai_usage_widgetd/provider_registry.py`
- Create: `daemon/ai_usage_widgetd/providers/__init__.py`
- Modify: `daemon/ai_usage_widgetd/cli.py`
- Create: `tests/daemon/test_provider_registry.py`

- [ ] **Step 1: Write failing registry test**

Create `tests/daemon/test_provider_registry.py`:

```python
from ai_usage_widgetd.provider_registry import collect_provider_results


def test_registry_returns_three_providers_in_ui_order():
    payload = [provider.to_dict() for provider in collect_provider_results()]

    assert [provider["id"] for provider in payload] == [
        "claude_code",
        "codex_cli",
        "gemini_cli",
    ]
    assert all(provider["source"] == "unavailable" for provider in payload)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_provider_registry.py -v`

Expected: FAIL because `provider_registry` does not exist.

- [ ] **Step 3: Add registry**

Create `daemon/ai_usage_widgetd/providers/__init__.py`:

```python
"""Provider adapters for AI Usage Widget."""
```

Create `daemon/ai_usage_widgetd/provider_registry.py`:

```python
from __future__ import annotations

from ai_usage_widgetd.models import ProviderResult


def collect_provider_results() -> list[ProviderResult]:
    return [
        ProviderResult.unavailable(
            provider_id="claude_code",
            label="Claude Code",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Claude Code usage is not configured yet.",
            explanation="No local Claude Code usage source has been collected yet.",
        ),
        ProviderResult.unavailable(
            provider_id="codex_cli",
            label="Codex CLI",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Codex CLI usage is not configured yet.",
            explanation="No local Codex CLI usage source has been collected yet.",
        ),
        ProviderResult.unavailable(
            provider_id="gemini_cli",
            label="Gemini CLI",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Gemini CLI usage is not configured yet.",
            explanation="No local Gemini CLI usage source has been collected yet.",
        ),
    ]
```

Modify `build_mock_payload()` in `daemon/ai_usage_widgetd/cli.py` to call the registry:

```python
def build_mock_payload() -> dict[str, object]:
    from ai_usage_widgetd.provider_registry import collect_provider_results

    providers = collect_provider_results()
    return {
        "schema_version": "1.0",
        "daemon_version": __version__,
        "providers": [provider.to_dict() for provider in providers],
    }
```

- [ ] **Step 4: Run tests**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_provider_registry.py tests/daemon/test_cli.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

Run:

```bash
git add daemon/ai_usage_widgetd/provider_registry.py daemon/ai_usage_widgetd/providers/__init__.py daemon/ai_usage_widgetd/cli.py tests/daemon/test_provider_registry.py
git commit -m "feat: add provider registry"
```

---

### Task 5: Localhost HTTP API

**Files:**

- Create: `daemon/ai_usage_widgetd/http_server.py`
- Modify: `daemon/ai_usage_widgetd/cli.py`
- Create: `tests/daemon/test_http_server.py`

- [ ] **Step 1: Write failing HTTP tests**

Create `tests/daemon/test_http_server.py`:

```python
import json

from ai_usage_widgetd.http_server import build_response


def test_status_response_has_json_content_type():
    status, headers, body = build_response("/v1/status")
    payload = json.loads(body.decode("utf-8"))

    assert status == 200
    assert headers["Content-Type"] == "application/json; charset=utf-8"
    assert payload["schema_version"] == "1.0"


def test_unknown_path_returns_not_found_without_secret_data():
    status, headers, body = build_response("/missing")

    payload = json.loads(body.decode("utf-8"))

    assert status == 404
    assert headers["Content-Type"] == "application/json; charset=utf-8"
    assert payload == {"error": "not_found"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_http_server.py -v`

Expected: FAIL because `http_server` does not exist.

- [ ] **Step 3: Add read-only HTTP response builder and `--serve` flag**

Create `daemon/ai_usage_widgetd/http_server.py`:

```python
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ai_usage_widgetd.cli import build_mock_payload


Headers = dict[str, str]


def build_response(path: str) -> tuple[int, Headers, bytes]:
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if path == "/v1/status":
        body = json.dumps(build_mock_payload(), indent=2, sort_keys=True).encode("utf-8")
        return 200, headers, body
    body = json.dumps({"error": "not_found"}).encode("utf-8")
    return 404, headers, body


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        status, headers, body = build_response(self.path)
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    server = ThreadingHTTPServer((host, port), Handler)
    server.serve_forever()
```

Add to `main()` in `daemon/ai_usage_widgetd/cli.py`:

```python
parser.add_argument("--serve", action="store_true")
parser.add_argument("--host", default="127.0.0.1")
parser.add_argument("--port", type=int, default=8765)
```

Add this branch after `--once`:

```python
if args.serve:
    from ai_usage_widgetd.http_server import serve

    serve(host=args.host, port=args.port)
    return 0
```

- [ ] **Step 4: Run tests**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_http_server.py tests/daemon/test_cli.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

Run:

```bash
git add daemon/ai_usage_widgetd/http_server.py daemon/ai_usage_widgetd/cli.py tests/daemon/test_http_server.py
git commit -m "feat: add localhost status api"
```

---

### Task 6: Plasma 6 Plasmoid Skeleton

**Files:**

- Create: `plasmoid/package/metadata.json`
- Create: `plasmoid/package/contents/ui/main.qml`
- Create: `plasmoid/package/contents/ui/ProviderCard.qml`
- Create: `plasmoid/package/contents/ui/UsageBar.qml`
- Create: `plasmoid/package/contents/ui/DaemonClient.qml`
- Create: `plasmoid/package/contents/config/main.xml`
- Create: `plasmoid/package/contents/config/config.qml`
- Create: `plasmoid/package/contents/ui/configGeneral.qml`

- [ ] **Step 1: Add Plasma metadata**

Create `plasmoid/package/metadata.json`:

```json
{
  "KPlugin": {
    "Authors": [
      {
        "Email": "mateusz@example.invalid",
        "Name": "Mateusz Ruszkowski"
      }
    ],
    "Category": "System Information",
    "Description": "Shows local AI CLI subscription usage for Claude Code, Codex CLI, and Gemini CLI.",
    "Icon": "utilities-system-monitor",
    "Id": "com.github.mateuszruszkowski.ai-usage-widget",
    "Name": "AI Usage Widget",
    "Version": "0.1.0",
    "Website": "https://github.com/mateuszruszkowski/ai-usage-widget"
  },
  "KPackageStructure": "Plasma/Applet",
  "X-Plasma-API-Minimum-Version": "6.0"
}
```

- [ ] **Step 2: Add QML daemon client**

Create `plasmoid/package/contents/ui/DaemonClient.qml`:

```qml
import QtQuick

QtObject {
    id: root

    property string endpoint: "http://127.0.0.1:8765/v1/status"
    property var payload: ({"providers": []})
    property string errorMessage: ""

    signal refreshed()

    function refresh() {
        const request = new XMLHttpRequest()
        request.onreadystatechange = function() {
            if (request.readyState !== XMLHttpRequest.DONE) {
                return
            }
            if (request.status === 200) {
                root.payload = JSON.parse(request.responseText)
                root.errorMessage = ""
                root.refreshed()
                return
            }
            root.errorMessage = "Daemon returned HTTP " + request.status
            root.refreshed()
        }
        request.onerror = function() {
            root.errorMessage = "Daemon is not reachable"
            root.refreshed()
        }
        request.open("GET", root.endpoint)
        request.send()
    }
}
```

- [ ] **Step 3: Add usage bar and provider card**

Create `plasmoid/package/contents/ui/UsageBar.qml`:

```qml
import QtQuick
import org.kde.kirigami as Kirigami

Rectangle {
    id: root

    property int usagePercent: -1

    implicitHeight: Kirigami.Units.smallSpacing
    radius: height / 2
    color: Kirigami.Theme.disabledTextColor

    Rectangle {
        width: root.usagePercent < 0 ? 0 : parent.width * Math.min(root.usagePercent, 100) / 100
        height: parent.height
        radius: parent.radius
        color: root.usagePercent < 60 ? "#3daee9" : root.usagePercent < 85 ? "#fdbc4b" : "#da4453"
    }
}
```

Create `plasmoid/package/contents/ui/ProviderCard.qml`:

```qml
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents

ColumnLayout {
    id: root

    property var provider

    spacing: Kirigami.Units.smallSpacing

    PlasmaComponents.Label {
        text: root.provider.label + " · " + root.provider.auth_status
        font.bold: true
    }

    UsageBar {
        Layout.fillWidth: true
        usagePercent: root.provider.usage_percent === null ? -1 : root.provider.usage_percent
    }

    PlasmaComponents.Label {
        text: root.provider.message + " (" + root.provider.source + ", " + root.provider.confidence + ")"
        wrapMode: Text.WordWrap
    }

    PlasmaComponents.Label {
        text: root.provider.explanation
        opacity: 0.75
        wrapMode: Text.WordWrap
    }
}
```

- [ ] **Step 4: Add main QML**

Create `plasmoid/package/contents/ui/main.qml`:

```qml
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    preferredRepresentation: Plasmoid.compactRepresentation

    DaemonClient {
        id: daemonClient
    }

    Timer {
        interval: 300000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: daemonClient.refresh()
    }

    Plasmoid.compactRepresentation: MouseArea {
        implicitWidth: Kirigami.Units.iconSizes.smallMedium
        implicitHeight: Kirigami.Units.iconSizes.smallMedium
        onClicked: root.expanded = !root.expanded

        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: daemonClient.errorMessage.length > 0 ? "#da4453" : "#3daee9"
        }
    }

    Plasmoid.fullRepresentation: ColumnLayout {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 24
        Layout.preferredHeight: Kirigami.Units.gridUnit * 28
        spacing: Kirigami.Units.largeSpacing

        PlasmaComponents.Label {
            text: "AI Usage"
            font.bold: true
        }

        PlasmaComponents.Label {
            visible: daemonClient.errorMessage.length > 0
            text: daemonClient.errorMessage
            color: "#da4453"
            wrapMode: Text.WordWrap
        }

        Repeater {
            model: daemonClient.payload.providers || []
            delegate: ProviderCard {
                Layout.fillWidth: true
                provider: modelData
            }
        }

        PlasmaComponents.Button {
            text: "Refresh now"
            onClicked: daemonClient.refresh()
        }
    }
}
```

- [ ] **Step 5: Add config shell**

Create `plasmoid/package/contents/config/main.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<kcfg xmlns="http://www.kde.org/standards/kcfg/1.0"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.kde.org/standards/kcfg/1.0 http://www.kde.org/standards/kcfg/1.0/kcfg.xsd">
  <kcfgfile name=""/>
  <group name="General">
    <entry name="refreshMinutes" type="Int">
      <default>5</default>
    </entry>
  </group>
</kcfg>
```

Create `plasmoid/package/contents/config/config.qml`:

```qml
import org.kde.plasma.configuration

ConfigModel {
    ConfigCategory {
        name: "General"
        icon: "configure"
        source: "configGeneral.qml"
    }
}
```

Create `plasmoid/package/contents/ui/configGeneral.qml`:

```qml
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents

Kirigami.FormLayout {
    property alias cfg_refreshMinutes: refreshMinutes.value

    PlasmaComponents.SpinBox {
        id: refreshMinutes
        Kirigami.FormData.label: "Refresh interval in minutes:"
        from: 1
        to: 60
    }
}
```

- [ ] **Step 6: Verify Plasmoid loads**

Run: `plasmoidviewer -a plasmoid/package -l topedge -f horizontal`

Expected: widget opens; if daemon is not running, popup shows `Daemon is not reachable`.

- [ ] **Step 7: Commit**

Run:

```bash
git add plasmoid/package
git commit -m "feat: add plasma widget skeleton"
```

---

### Task 7: Claude Code Adapter

**Files:**

- Create: `daemon/ai_usage_widgetd/providers/claude_code.py`
- Modify: `daemon/ai_usage_widgetd/provider_registry.py`
- Create: `tests/daemon/providers/test_claude_code.py`
- Create: `tests/fixtures/claude/projects/example.jsonl`

- [ ] **Step 1: Write failing Claude adapter tests**

Create `tests/daemon/providers/test_claude_code.py`:

```python
from pathlib import Path

from ai_usage_widgetd.providers.claude_code import collect_claude_code


def test_missing_claude_directory_returns_missing_auth(tmp_path):
    result = collect_claude_code(home=tmp_path)

    payload = result.to_dict()

    assert payload["id"] == "claude_code"
    assert payload["auth_status"] == "missing_auth"
    assert payload["source"] == "unavailable"


def test_local_jsonl_tokens_are_reported_as_estimate(tmp_path):
    project_dir = tmp_path / ".claude" / "projects" / "demo"
    project_dir.mkdir(parents=True)
    log_file = project_dir / "session.jsonl"
    log_file.write_text(
        '{"usage":{"input_tokens":100,"output_tokens":50},"timestamp":"2026-05-01T12:00:00Z"}\n'
        '{"usage":{"input_tokens":25,"output_tokens":25},"timestamp":"2026-05-01T12:05:00Z"}\n',
        encoding="utf-8",
    )

    result = collect_claude_code(home=tmp_path)
    payload = result.to_dict()

    assert payload["source"] == "local_logs"
    assert payload["confidence"] == "estimate"
    assert payload["used"] == 200
    assert payload["unit"] == "tokens"
    assert "not official subscription remaining quota" in payload["explanation"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=daemon pytest tests/daemon/providers/test_claude_code.py -v`

Expected: FAIL because `providers.claude_code` does not exist.

- [ ] **Step 3: Add minimal Claude local log adapter**

Create `daemon/ai_usage_widgetd/providers/claude_code.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from ai_usage_widgetd.models import Confidence, ProviderResult, Source


def collect_claude_code(*, home: Path) -> ProviderResult:
    claude_dir = home / ".claude"
    projects_dir = claude_dir / "projects"
    if not claude_dir.exists():
        return ProviderResult.unavailable(
            provider_id="claude_code",
            label="Claude Code",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Claude Code local config was not found.",
            explanation="Expected ~/.claude. No tokens or credentials were read.",
        )

    total_tokens = 0
    for path in projects_dir.glob("**/*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            usage = payload.get("usage", {})
            total_tokens += int(usage.get("input_tokens", 0))
            total_tokens += int(usage.get("output_tokens", 0))

    if total_tokens == 0:
        return ProviderResult.unavailable(
            provider_id="claude_code",
            label="Claude Code",
            auth_status="unknown",
            error_code="usage_unavailable",
            message="Claude Code local usage logs were not found.",
            explanation="Official Claude Pro/Max remaining quota endpoint is not documented.",
        )

    return ProviderResult(
        id="claude_code",
        label="Claude Code",
        enabled=True,
        auth_status="ok",
        source=Source.LOCAL_LOGS,
        confidence=Confidence.ESTIMATE,
        unit="tokens",
        usage_percent=None,
        used=total_tokens,
        limit=None,
        window_reset_at=None,
        updated_at=None,
        error_code=None,
        message="Estimated Claude Code token usage from local logs.",
        explanation="This is not official subscription remaining quota.",
    )
```

- [ ] **Step 4: Connect registry to adapter**

Modify `collect_provider_results()` in `daemon/ai_usage_widgetd/provider_registry.py` so the Claude result calls the adapter:

```python
from pathlib import Path

from ai_usage_widgetd.providers.claude_code import collect_claude_code


def collect_provider_results(home: Path | None = None) -> list[ProviderResult]:
    current_home = home or Path.home()
    return [
        collect_claude_code(home=current_home),
        ProviderResult.unavailable(
            provider_id="codex_cli",
            label="Codex CLI",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Codex CLI usage is not configured yet.",
            explanation="No local Codex CLI usage source has been collected yet.",
        ),
        ProviderResult.unavailable(
            provider_id="gemini_cli",
            label="Gemini CLI",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Gemini CLI usage is not configured yet.",
            explanation="No local Gemini CLI usage source has been collected yet.",
        ),
    ]
```

- [ ] **Step 5: Run tests**

Run: `PYTHONPATH=daemon pytest tests/daemon/providers/test_claude_code.py tests/daemon/test_provider_registry.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

Run:

```bash
git add daemon/ai_usage_widgetd/providers/claude_code.py daemon/ai_usage_widgetd/provider_registry.py tests/daemon/providers/test_claude_code.py
git commit -m "feat: add claude code local log adapter"
```

---

### Task 8: Codex CLI Adapter

**Files:**

- Create: `daemon/ai_usage_widgetd/providers/codex_cli.py`
- Modify: `daemon/ai_usage_widgetd/provider_registry.py`
- Create: `tests/daemon/providers/test_codex_cli.py`

- [ ] **Step 1: Write failing Codex tests**

Create `tests/daemon/providers/test_codex_cli.py`:

```python
from ai_usage_widgetd.providers.codex_cli import collect_codex_cli


def test_missing_codex_directory_returns_missing_auth(tmp_path):
    result = collect_codex_cli(home=tmp_path)

    payload = result.to_dict()

    assert payload["id"] == "codex_cli"
    assert payload["auth_status"] == "missing_auth"
    assert payload["source"] == "unavailable"


def test_auth_file_without_usage_reports_subscription_quota_unavailable(tmp_path):
    codex_dir = tmp_path / ".codex"
    codex_dir.mkdir()
    auth_file = codex_dir / "auth.json"
    auth_file.write_text('{"access_token":"secret-token"}', encoding="utf-8")
    auth_file.chmod(0o600)

    result = collect_codex_cli(home=tmp_path)
    payload = result.to_dict()

    assert payload["auth_status"] == "ok"
    assert payload["source"] == "unavailable"
    assert payload["error_code"] == "usage_unavailable"
    assert "OpenAI API usage is not Codex subscription quota" in payload["explanation"]
    assert "secret-token" not in str(payload)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=daemon pytest tests/daemon/providers/test_codex_cli.py -v`

Expected: FAIL because `providers.codex_cli` does not exist.

- [ ] **Step 3: Add Codex adapter**

Create `daemon/ai_usage_widgetd/providers/codex_cli.py`:

```python
from __future__ import annotations

from pathlib import Path

from ai_usage_widgetd.models import ProviderResult


def collect_codex_cli(*, home: Path) -> ProviderResult:
    codex_dir = home / ".codex"
    auth_file = codex_dir / "auth.json"
    if not codex_dir.exists() or not auth_file.exists():
        return ProviderResult.unavailable(
            provider_id="codex_cli",
            label="Codex CLI",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Codex CLI auth cache was not found.",
            explanation="Expected ~/.codex/auth.json or keyring-backed credentials. No token values were read.",
        )

    return ProviderResult.unavailable(
        provider_id="codex_cli",
        label="Codex CLI",
        auth_status="ok",
        error_code="usage_unavailable",
        message="Codex CLI subscription usage is not available from a documented local API yet.",
        explanation="OpenAI API usage is not Codex subscription quota. Parse /status or local session logs in the next adapter step.",
    )
```

- [ ] **Step 4: Connect registry**

In `daemon/ai_usage_widgetd/provider_registry.py`, import `collect_codex_cli` and replace the Codex unavailable stub with `collect_codex_cli(home=current_home)`.

- [ ] **Step 5: Run tests**

Run: `PYTHONPATH=daemon pytest tests/daemon/providers/test_codex_cli.py tests/daemon/test_provider_registry.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

Run:

```bash
git add daemon/ai_usage_widgetd/providers/codex_cli.py daemon/ai_usage_widgetd/provider_registry.py tests/daemon/providers/test_codex_cli.py
git commit -m "feat: add codex cli availability adapter"
```

---

### Task 9: Gemini CLI Adapter

**Files:**

- Create: `daemon/ai_usage_widgetd/providers/gemini_cli.py`
- Modify: `daemon/ai_usage_widgetd/provider_registry.py`
- Create: `tests/daemon/providers/test_gemini_cli.py`

- [ ] **Step 1: Write failing Gemini tests**

Create `tests/daemon/providers/test_gemini_cli.py`:

```python
from ai_usage_widgetd.providers.gemini_cli import collect_gemini_cli


def test_missing_gemini_directory_returns_missing_auth(tmp_path):
    result = collect_gemini_cli(home=tmp_path, environment={})

    payload = result.to_dict()

    assert payload["id"] == "gemini_cli"
    assert payload["auth_status"] == "missing_auth"
    assert payload["source"] == "unavailable"


def test_api_key_environment_is_detected_without_exposing_value(tmp_path):
    result = collect_gemini_cli(home=tmp_path, environment={"GEMINI_API_KEY": "secret-key"})

    payload = result.to_dict()

    assert payload["auth_status"] == "ok"
    assert payload["source"] == "unavailable"
    assert payload["error_code"] == "usage_unavailable"
    assert "per-key remaining quota endpoint" in payload["explanation"]
    assert "secret-key" not in str(payload)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=daemon pytest tests/daemon/providers/test_gemini_cli.py -v`

Expected: FAIL because `providers.gemini_cli` does not exist.

- [ ] **Step 3: Add Gemini adapter**

Create `daemon/ai_usage_widgetd/providers/gemini_cli.py`:

```python
from __future__ import annotations

import os
from pathlib import Path
from collections.abc import Mapping

from ai_usage_widgetd.models import ProviderResult


def collect_gemini_cli(*, home: Path, environment: Mapping[str, str] | None = None) -> ProviderResult:
    env = environment if environment is not None else os.environ
    gemini_dir = home / ".gemini"
    has_api_key = bool(env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY"))
    has_oauth = (gemini_dir / "oauth_creds.json").exists()
    has_google_account = (gemini_dir / "google_accounts.json").exists()

    if not has_api_key and not has_oauth and not has_google_account:
        return ProviderResult.unavailable(
            provider_id="gemini_cli",
            label="Gemini CLI",
            auth_status="missing_auth",
            error_code="missing_auth",
            message="Gemini CLI auth was not found.",
            explanation="Expected ~/.gemini OAuth files or GEMINI_API_KEY/GOOGLE_API_KEY. No credential values were read.",
        )

    return ProviderResult.unavailable(
        provider_id="gemini_cli",
        label="Gemini CLI",
        auth_status="ok",
        error_code="usage_unavailable",
        message="Gemini CLI remaining usage is not available from a documented local API yet.",
        explanation="No simple official per-key remaining quota endpoint is documented. Parse /stats model or Google Cloud metrics in a later adapter step.",
    )
```

- [ ] **Step 4: Connect registry**

In `daemon/ai_usage_widgetd/provider_registry.py`, import `collect_gemini_cli` and replace the Gemini unavailable stub with `collect_gemini_cli(home=current_home)`.

- [ ] **Step 5: Run tests**

Run: `PYTHONPATH=daemon pytest tests/daemon/providers/test_gemini_cli.py tests/daemon/test_provider_registry.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

Run:

```bash
git add daemon/ai_usage_widgetd/providers/gemini_cli.py daemon/ai_usage_widgetd/provider_registry.py tests/daemon/providers/test_gemini_cli.py
git commit -m "feat: add gemini cli availability adapter"
```

---

### Task 10: Browser Profile Detection

**Files:**

- Create: `daemon/ai_usage_widgetd/desktop_entries.py`
- Create: `daemon/ai_usage_widgetd/browser_profiles.py`
- Create: `tests/daemon/test_desktop_entries.py`
- Create: `tests/daemon/test_browser_profiles.py`

- [ ] **Step 1: Write failing desktop parser tests**

Create `tests/daemon/test_desktop_entries.py`:

```python
from ai_usage_widgetd.desktop_entries import parse_desktop_entry


def test_parses_flatpak_chrome_custom_profile():
    text = """
[Desktop Entry]
Name=Chrome PRIV
Icon=chrome-priv
Exec=flatpak run com.google.Chrome --user-data-dir=/home/matt/.var/app/com.google.Chrome/config/chrome-priv --profile-directory=Default %U
StartupWMClass=chrome-priv
"""

    entry = parse_desktop_entry(text)

    assert entry.name == "Chrome PRIV"
    assert entry.icon == "chrome-priv"
    assert entry.flatpak_app_id == "com.google.Chrome"
    assert entry.user_data_dir == "/home/matt/.var/app/com.google.Chrome/config/chrome-priv"
    assert entry.profile_directory == "Default"
```

Create `tests/daemon/test_browser_profiles.py`:

```python
from ai_usage_widgetd.browser_profiles import discover_browser_profiles


def test_discovers_flatpak_chrome_and_custom_launcher(tmp_path):
    home = tmp_path
    flatpak_default = home / ".var" / "app" / "com.google.Chrome" / "config" / "google-chrome" / "Default"
    custom_default = home / ".var" / "app" / "com.google.Chrome" / "config" / "chrome-priv" / "Default"
    desktop_dir = home / ".local" / "share" / "applications"
    flatpak_default.mkdir(parents=True)
    custom_default.mkdir(parents=True)
    desktop_dir.mkdir(parents=True)
    (desktop_dir / "chrome-priv.desktop").write_text(
        "[Desktop Entry]\n"
        "Name=Chrome PRIV\n"
        "Icon=chrome-priv\n"
        "Exec=flatpak run com.google.Chrome --user-data-dir="
        f"{home}/.var/app/com.google.Chrome/config/chrome-priv --profile-directory=Default %U\n",
        encoding="utf-8",
    )

    profiles = discover_browser_profiles(home=home)
    names = {profile.display_name for profile in profiles}

    assert "Chrome Flatpak Default" in names
    assert "Chrome PRIV" in names
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_desktop_entries.py tests/daemon/test_browser_profiles.py -v`

Expected: FAIL because modules do not exist.

- [ ] **Step 3: Add desktop parser**

Create `daemon/ai_usage_widgetd/desktop_entries.py`:

```python
from __future__ import annotations

import shlex
from dataclasses import dataclass


@dataclass(frozen=True)
class DesktopEntry:
    name: str | None
    icon: str | None
    exec_line: str | None
    startup_wm_class: str | None
    flatpak_app_id: str | None
    user_data_dir: str | None
    profile_directory: str | None


def parse_desktop_entry(text: str) -> DesktopEntry:
    values: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("[") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key] = value

    exec_line = values.get("Exec")
    flatpak_app_id = None
    user_data_dir = None
    profile_directory = None
    if exec_line:
        args = [arg for arg in shlex.split(exec_line) if not arg.startswith("%")]
        if len(args) >= 3 and args[0] == "flatpak" and args[1] == "run":
            flatpak_app_id = args[2]
        for index, arg in enumerate(args):
            if arg.startswith("--user-data-dir="):
                user_data_dir = arg.split("=", 1)[1]
            if arg == "--user-data-dir" and index + 1 < len(args):
                user_data_dir = args[index + 1]
            if arg.startswith("--profile-directory="):
                profile_directory = arg.split("=", 1)[1]
            if arg == "--profile-directory" and index + 1 < len(args):
                profile_directory = args[index + 1]

    return DesktopEntry(
        name=values.get("Name"),
        icon=values.get("Icon"),
        exec_line=exec_line,
        startup_wm_class=values.get("StartupWMClass"),
        flatpak_app_id=flatpak_app_id,
        user_data_dir=user_data_dir,
        profile_directory=profile_directory,
    )
```

- [ ] **Step 4: Add browser profile discovery**

Create `daemon/ai_usage_widgetd/browser_profiles.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ai_usage_widgetd.desktop_entries import parse_desktop_entry


@dataclass(frozen=True)
class BrowserProfile:
    browser: str
    install_type: str
    display_name: str
    profile_dir: str
    user_data_dir: str
    desktop_file: str | None
    icon: str | None
    source_label: str
    readiness: str


def discover_browser_profiles(*, home: Path) -> list[BrowserProfile]:
    profiles: list[BrowserProfile] = []
    flatpak_root = home / ".var" / "app" / "com.google.Chrome" / "config" / "google-chrome"
    if (flatpak_root / "Default").exists():
        profiles.append(
            BrowserProfile(
                browser="Chrome",
                install_type="flatpak",
                display_name="Chrome Flatpak Default",
                profile_dir="Default",
                user_data_dir=str(flatpak_root),
                desktop_file=None,
                icon="com.google.Chrome",
                source_label="Chrome Flatpak",
                readiness="profile_found",
            )
        )

    desktop_dir = home / ".local" / "share" / "applications"
    for desktop_file in desktop_dir.glob("*.desktop"):
        entry = parse_desktop_entry(desktop_file.read_text(encoding="utf-8"))
        if not entry.user_data_dir:
            continue
        profile_dir = entry.profile_directory or "Default"
        if not (Path(entry.user_data_dir) / profile_dir).exists():
            continue
        profiles.append(
            BrowserProfile(
                browser="Chrome",
                install_type="custom_launcher",
                display_name=entry.name or "Chrome custom profile",
                profile_dir=profile_dir,
                user_data_dir=entry.user_data_dir,
                desktop_file=str(desktop_file),
                icon=entry.icon,
                source_label="Chrome Flatpak custom launcher",
                readiness="profile_found",
            )
        )
    return profiles
```

- [ ] **Step 5: Run tests**

Run: `PYTHONPATH=daemon pytest tests/daemon/test_desktop_entries.py tests/daemon/test_browser_profiles.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

Run:

```bash
git add daemon/ai_usage_widgetd/desktop_entries.py daemon/ai_usage_widgetd/browser_profiles.py tests/daemon/test_desktop_entries.py tests/daemon/test_browser_profiles.py
git commit -m "feat: discover browser profiles"
```

---

### Task 11: Local Install And User Service

**Files:**

- Create: `scripts/install-local.sh`
- Create: `scripts/uninstall-local.sh`
- Create: `packaging/systemd/ai-usage-widgetd.service`
- Create: `docs/manual-smoke-checklist.md`

- [ ] **Step 1: Add install script**

Create `scripts/install-local.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PACKAGE_DIR="$ROOT_DIR/plasmoid/package"
SERVICE_DIR="$HOME/.config/systemd/user"
BIN_DIR="$HOME/.local/bin"

mkdir -p "$SERVICE_DIR" "$BIN_DIR"
python -m pip install --user -e "$ROOT_DIR/daemon"
kpackagetool6 -t Plasma/Applet -u "$PACKAGE_DIR" || kpackagetool6 -t Plasma/Applet -i "$PACKAGE_DIR"
cp "$ROOT_DIR/packaging/systemd/ai-usage-widgetd.service" "$SERVICE_DIR/ai-usage-widgetd.service"
systemctl --user daemon-reload
systemctl --user enable --now ai-usage-widgetd.service
```

- [ ] **Step 2: Add uninstall script**

Create `scripts/uninstall-local.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

systemctl --user disable --now ai-usage-widgetd.service || true
rm -f "$HOME/.config/systemd/user/ai-usage-widgetd.service"
systemctl --user daemon-reload
kpackagetool6 -t Plasma/Applet -r com.github.mateuszruszkowski.ai-usage-widget || true
```

- [ ] **Step 3: Add systemd user service**

Create `packaging/systemd/ai-usage-widgetd.service`:

```ini
[Unit]
Description=AI Usage Widget daemon

[Service]
Type=simple
ExecStart=%h/.local/bin/ai-usage-widgetd --serve --host 127.0.0.1 --port 8765
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=default.target
```

- [ ] **Step 4: Add manual smoke checklist**

Create `docs/manual-smoke-checklist.md`:

```markdown
# Manual Smoke Checklist

- [ ] Run `PYTHONPATH=daemon pytest tests/daemon -v`.
- [ ] Run `ai-usage-widgetd --once` and confirm JSON contains three providers.
- [ ] Run `ai-usage-widgetd --serve --host 127.0.0.1 --port 8765`.
- [ ] Open `http://127.0.0.1:8765/v1/status` locally and confirm no tokens or cookies appear.
- [ ] Run `scripts/install-local.sh`.
- [ ] Add `AI Usage Widget` to a Plasma 6 panel.
- [ ] Open popup and confirm Claude Code, Codex CLI, and Gemini CLI sections appear.
- [ ] Stop daemon with `systemctl --user stop ai-usage-widgetd.service` and confirm UI shows daemon unreachable.
- [ ] Start daemon with `systemctl --user start ai-usage-widgetd.service` and confirm refresh recovers.
- [ ] Run `scripts/uninstall-local.sh` and confirm user config is not deleted.
```

- [ ] **Step 5: Make scripts executable and run static smoke**

Run:

```bash
chmod +x scripts/install-local.sh scripts/uninstall-local.sh
bash -n scripts/install-local.sh
bash -n scripts/uninstall-local.sh
```

Expected: both `bash -n` commands exit with code 0.

- [ ] **Step 6: Commit**

Run:

```bash
git add scripts/install-local.sh scripts/uninstall-local.sh packaging/systemd/ai-usage-widgetd.service docs/manual-smoke-checklist.md
git commit -m "feat: add local install workflow"
```

---

### Task 12: Full Verification Gate

**Files:**

- Modify: `docs/manual-smoke-checklist.md`
- Modify: `docs/plan.md`

- [ ] **Step 1: Run daemon tests**

Run: `PYTHONPATH=daemon pytest tests/daemon -v`

Expected: all daemon tests pass.

- [ ] **Step 2: Run daemon once**

Run: `PYTHONPATH=daemon python -m ai_usage_widgetd.cli --once`

Expected: valid JSON with `schema_version: "1.0"`, three providers, and no secret values.

- [ ] **Step 3: Run daemon HTTP API**

Run: `PYTHONPATH=daemon python -m ai_usage_widgetd.cli --serve --host 127.0.0.1 --port 8765`

Expected: process binds only to `127.0.0.1:8765`.

- [ ] **Step 4: Run Plasmoid viewer**

Run: `plasmoidviewer -a plasmoid/package -l topedge -f horizontal`

Expected: compact widget appears and popup renders provider cards.

- [ ] **Step 5: Update checklist with actual command outputs**

Record command names, pass/fail status, and KDE observations in `docs/manual-smoke-checklist.md`.

- [ ] **Step 6: Commit verification docs**

Run:

```bash
git add docs/manual-smoke-checklist.md docs/plan.md
git commit -m "docs: record mvp verification checklist"
```

---

## Self-Review

Spec coverage:

- KDE Plasma 6 widget: covered by Task 6 and Task 11.
- Three providers: covered by Task 4, Task 7, Task 8, and Task 9.
- Auth status and usage fields: covered by Task 2 and provider tasks.
- Auto-refresh and manual refresh: covered by Task 6.
- Security and privacy: covered by Task 3, Task 7, Task 8, Task 9, and Task 10.
- Browser profile advantage: covered by Task 10.
- Install/uninstall/update: covered by Task 11.
- Verification before release: covered by Task 12.

Known MVP boundaries:

- Exact official remaining quota is not promised unless a vendor documents it.
- Browser Sync cookie extraction is not implemented in this MVP plan; Browser Profile Detection is implemented first.
- D-Bus is not the MVP IPC path; localhost HTTP is the smallest QML-compatible integration boundary and remains read-only.
