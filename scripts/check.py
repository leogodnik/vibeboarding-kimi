#!/usr/bin/env python3
"""Структурная проверка скилла VIBEBOARDING для Kimi Code. Запуск: python3 scripts/check.py"""
import pathlib
import re
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
errors = []


def check(cond, msg):
    print(("✓ " if cond else "✖ ") + msg)
    if not cond:
        errors.append(msg)


def read(rel):
    path = ROOT / rel
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def section(text, heading):
    """Текст раздела от заголовка до следующего заголовка того же или более высокого уровня."""
    level = len(heading) - len(heading.lstrip("#"))
    m = re.search(rf"^{re.escape(heading)}[^\n]*\n", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    stop = re.search(rf"^#{{1,{level}}} ", rest, re.M)
    return rest[: stop.start()] if stop else rest


# Строки из чужих сред: Claude Code и Codex. Не должно остаться ни одной в файлах скилла.
# Единственное место, где они стоят по делу, — PORTING.md, левая колонка карты расхождений.
# AskUserQuestion, disable-model-invocation и Bash( сюда не входят: в Kimi они законны.
FOREIGN = [
    "CLAUDE.md",
    ".claude/",
    "settings.local.json",
    "/vibeboarding:start",
    "Клод",
    "Claude Code",
    "Claude",
    ".codex/",
    "$vibeboarding",
    "approval_policy",
    "sandbox_mode",
    "acceptEdits",
]

# Сам check.py не сканируется: он содержит эти строки как образцы поиска.
# PORTING.md не сканируется по существу дела, .gitignore и docs/ — не часть скилла.
SCANNED = [
    "SKILL.md",
    "README.md",
    "references/templates.md",
    "references/scaffolds.md",
]


def scan(root):
    found = []
    for rel in SCANNED:
        path = pathlib.Path(root) / rel
        if not path.is_file():
            continue
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for needle in FOREIGN:
                if needle in line:
                    found.append(f"{rel}:{line_no} — {needle}")
    return found


if len(sys.argv) == 3 and sys.argv[1] == "--scan":
    hits = scan(sys.argv[2])
    for hit in hits:
        print("✖ " + hit)
    print(f"\nНАЙДЕНО: {len(hits)}")
    sys.exit(1 if hits else 0)

# --- Task 1: файлы на месте, чужих строк нет ---

for rel in ["SKILL.md", "references/templates.md", "references/scaffolds.md",
            "LICENSE", ".gitignore"]:
    check((ROOT / rel).is_file(), f"есть файл {rel}")

hits = scan(ROOT)
check(not hits, "строк из Claude Code и Codex нет ни в одном файле скилла")
for hit in hits[:15]:
    print("   " + hit)
if len(hits) > 15:
    print(f"   … и ещё {len(hits) - 15}")

# --- Task 2: фронтматтер и вызов ---

skill = read("SKILL.md")
front_match = re.match(r"^---\n(.*?)\n---\n", skill, re.S)
check(bool(front_match), "SKILL.md: есть YAML-фронтматтер")
front = front_match.group(1) if front_match else ""
check(re.search(r"^name:\s*vibeboarding-kimi\s*$", front, re.M) is not None,
      "SKILL.md: name = vibeboarding-kimi (не vibeboarding из Codex-порта и не start)")
desc = re.search(r"^description:\s*(.+)$", front, re.M)
check(bool(desc), "SKILL.md: есть description")
check(bool(desc) and "AGENTS.md" in desc.group(1), "description: называет AGENTS.md")
check(bool(desc) and "/skill:vibeboarding-kimi" in desc.group(1),
      "description: называет /skill:vibeboarding-kimi")
check(re.search(r"^disable-model-invocation:\s*true\s*$", front, re.M) is not None,
      "SKILL.md: disable-model-invocation: true")
check(re.search(r"^type:", front, re.M) is None, "SKILL.md: без type (не flow)")

print()
if errors:
    print(f"ОШИБОК: {len(errors)}")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
