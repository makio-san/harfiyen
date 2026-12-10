"""Denetçinin yazma sınırı kancası: izin verilen ve engellenen yollar."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "scripts" / "hooks" / "denetci_yazma_siniri.py"
AGENT = ROOT / ".claude" / "agents" / "basari-denetcisi.md"


def _run(tmp_path, tool_input, cwd=None, tool_name="Write"):
    event = {"hook_event_name": "PreToolUse", "tool_name": tool_name, "tool_input": tool_input, "cwd": str(cwd or tmp_path)}
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(tmp_path))
    return subprocess.run(
        [sys.executable, "-I", str(HOOK)], input=json.dumps(event), capture_output=True, text=True, env=env
    )


def test_progress_log_and_results_are_allowed(tmp_path):
    assert _run(tmp_path, {"file_path": str(tmp_path / "docs" / "ilerleme.md")}).returncode == 0
    assert _run(tmp_path, {"file_path": str(tmp_path / "results" / "a0" / "audit.json")}).returncode == 0
    assert _run(tmp_path, {"file_path": "results/a0/meta.json"}).returncode == 0  # göreli yol


def test_criteria_code_and_tests_are_blocked(tmp_path):
    for rel in ("config/gates.json", "docs/basari-olcutleri.md", "src/harfiyen/gates.py", "tests/test_gates.py", "README.md"):
        proc = _run(tmp_path, {"file_path": str(tmp_path / rel)})
        assert proc.returncode == 2, rel
        assert "engellendi" in proc.stderr


def test_escaping_the_project_is_blocked(tmp_path):
    assert _run(tmp_path, {"file_path": str(tmp_path / "results" / ".." / "config" / "gates.json")}).returncode == 2
    assert _run(tmp_path, {"file_path": "/etc/hosts"}).returncode == 2


def test_tools_without_a_path_pass_and_bad_input_blocks(tmp_path):
    assert _run(tmp_path, {"command": "ls"}, tool_name="Bash").returncode == 0
    assert _run(tmp_path, {"content": "x"}, tool_name="Write").returncode == 2  # yol yoksa engelle
    assert _run(tmp_path, {"file_path": "results/x.json"}, tool_name="Edit").returncode == 0
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(tmp_path))
    proc = subprocess.run([sys.executable, "-I", str(HOOK)], input="bozuk", capture_output=True, text=True, env=env)
    assert proc.returncode == 2


def test_agent_hook_command_works_through_a_shell_from_the_project_root():
    # Agent dosyasındaki komutu, Claude Code'un kabuk biçiminde çalıştıracağı gibi çalıştırır.
    # Proje yolunda boşluk olsa da komut bölünmemeli ve yasak yazmayı engellemeli.
    match = re.search(r'^\s*command:\s*"(.+)"\s*$', AGENT.read_text(encoding="utf-8"), re.M)
    assert match, "agent dosyasında kanca komutu yok"
    command = match.group(1)
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}

    def run(rel_path):
        event = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Write",
            "tool_input": {"file_path": str(ROOT / rel_path)},
            "cwd": str(ROOT),
        }
        return subprocess.run(
            ["/bin/sh", "-c", command], cwd=ROOT, input=json.dumps(event), capture_output=True, text=True, env=env
        )

    blocked = run("config/gates.json")
    assert blocked.returncode == 2, blocked.stderr
    allowed = run("docs/ilerleme.md")
    assert allowed.returncode == 0, allowed.stderr


def test_repo_root_counts_when_the_project_dir_points_elsewhere(tmp_path):
    # Taşınmış oturum: CLAUDE_PROJECT_DIR eski klasörü gösterir, dosyalar bu depodadır.
    assert _run(tmp_path, {"file_path": str(ROOT / "docs" / "ilerleme.md")}).returncode == 0
    assert _run(tmp_path, {"file_path": str(ROOT / "results" / "x" / "audit.json")}).returncode == 0
    assert _run(tmp_path, {"file_path": str(ROOT / "config" / "gates.json")}).returncode == 2
    assert _run(tmp_path, {"file_path": str(ROOT / "docs" / "basari-olcutleri.md")}).returncode == 2
