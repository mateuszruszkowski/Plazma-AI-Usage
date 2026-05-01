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
