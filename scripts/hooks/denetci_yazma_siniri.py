#!/usr/bin/env python3
"""basari-denetcisi agent'ı için yazma sınırı (Claude Code PreToolUse kancası).

Denetçi yalnızca docs/ilerleme.md dosyasına ve results/ altına yazabilir. Başka bir dosyaya
Write/Edit denemesi engellenir: çıkış kodu 2, açıklama stderr'e yazılır ve agent'a iletilir.
Girdi okunamazsa güvenli tarafta kalıp engeller.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ALLOWED_FILES = {"docs/ilerleme.md"}
ALLOWED_DIRS = ("results/",)
WRITING_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def decide(event: dict, project_dir: str | None) -> tuple[int, str]:
    tool_input = event.get("tool_input") or {}
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not raw:
        if event.get("tool_name") in WRITING_TOOLS:
            return 2, "kanca: yazma aracında dosya yolu bulunamadı; engelliyorum"
        return 0, ""
    # Oturum başka klasörden taşınmışsa CLAUDE_PROJECT_DIR eski klasörü gösterebilir;
    # bu yüzden kancanın kendi deposunun kökü de geçerli sayılır.
    roots = [Path(project_dir or event.get("cwd") or ".").resolve(), Path(__file__).resolve().parents[2]]
    for root in roots:
        target = Path(raw)
        if not target.is_absolute():
            target = root / target
        try:
            rel = target.resolve().relative_to(root).as_posix()
        except ValueError:
            continue
        if rel in ALLOWED_FILES or rel.startswith(ALLOWED_DIRS):
            return 0, ""
    return 2, f"basari-denetcisi yalnızca docs/ilerleme.md ve results/ altına yazabilir; engellendi: {raw}"


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        print("kanca: girdi okunamadı; engelliyorum", file=sys.stderr)
        return 2
    code, message = decide(event, os.environ.get("CLAUDE_PROJECT_DIR"))
    if message:
        print(message, file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
