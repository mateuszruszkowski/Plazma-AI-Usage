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
