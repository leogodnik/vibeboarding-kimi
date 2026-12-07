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
    "`.claude`",
]

# Сам check.py не сканируется: он содержит эти строки как образцы поиска.
# PORTING.md не сканируется по существу дела, .gitignore и docs/ — не часть скилла.
README_ALLOWED = {"Claude", "Claude Code"}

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
                # README называет оригинал по имени — «версия для Claude Code» и ссылка на неё.
                # Имя продукта там законно, имена файлов и команд — нет.
                if rel == "README.md" and needle in README_ALLOWED:
                    continue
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

# --- Task 3: права в .kimi-code/local.toml ---

templates = read("references/templates.md")
perm = section(templates, "## Permissions")
check("`.kimi-code/local.toml`" in perm, "templates.md: права пишутся в .kimi-code/local.toml")
block = re.search(r"```toml\n(.*?)```", perm, re.S)
check(bool(block), "templates.md: в разделе прав есть TOML-блок базы")
rules = []
if block:
    try:
        data = tomllib.loads(block.group(1))
        rules = data.get("permission", {}).get("rules", [])
        check(isinstance(rules, list) and rules, "TOML базы разбирается, есть permission.rules")
    except tomllib.TOMLDecodeError as exc:
        check(False, f"TOML базы разбирается ({exc})")
check(all(r.get("decision") in {"allow", "deny", "ask"} and r.get("pattern") for r in rules),
      "у каждого правила decision ∈ allow/deny/ask и есть pattern")
check(all("scope" not in r for r in rules), "в правилах нет scope (в проекте он по умолчанию project)")
have = {(r.get("decision"), r.get("pattern")) for r in rules}
# Форма «команда{, *, */**}»: голая команда, с аргументами, с аргументами через «/».
# В Kimi шаблон — picomatch по всей строке, и «*» не переходит через «/».
EXPECTED = [("allow", p) for p in [
    "Write(./**)", "Edit(./**)",
    "Bash(open{, *, */**})", "Bash(start{, *, */**})", "Bash(xdg-open{, *, */**})",
    "Bash(git init{, *, */**})", "Bash(git config{, *, */**})",
    "Bash(git add{, *, */**})", "Bash(git commit{, *, */**})",
]] + [("deny", p) for p in [
    "Bash(rm{, *, */**})", "Bash(git reset --hard{, *, */**})", "Bash(git clean{, *, */**})",
    "Bash(git push --force{, *, */**})", "Bash(git push -f{, *, */**})",
    "Read(./secrets/**)", "Edit(./secrets/**)", "Write(./secrets/**)",
]] + [("ask", "Bash(git push{, *, */**})")]
for item in EXPECTED:
    check(item in have, f"в базе есть {item[0]} {item[1]}")
for p in ["Bash(npm install{, *, */**})", "Bash(npm run{, *, */**})", "Bash(node{, *, */**})",
          "Bash(python3{, *, */**})", "Bash(pip install{, *, */**})",
          "Bash(.venv/bin/python{, *, */**})", "Bash(.venv/bin/pip{, *, */**})"]:
    check(p in perm, f"в таблице добавок есть {p}")
check("Do not write `.gitignore` here" in perm, "правило «не писать .gitignore здесь» сохранено")

# --- Task 4: интервью цело, добавления Kimi на месте ---

scaffolds = read("references/scaffolds.md")
for n in range(17):
    check(re.search(rf"^## Step {n}\. ", skill, re.M) is not None, f"SKILL.md: есть «## Step {n}»")
for anchor in ["## Interview rules", "## Generation", "## Verification", "## Final report",
               "## Saving the plan instead of building", "## Now and later", "## Tone rules"]:
    check(re.search(rf"^{re.escape(anchor)}", skill, re.M) is not None, f"SKILL.md: есть «{anchor}»")
check("AskUserQuestion" in skill, "SKILL.md: виджет вопросов AskUserQuestion сохранён")
check("Never Ask" in section(skill, "## Step 0"), "Step 0: правило про режим «Never Ask»")
final = section(skill, "## Final report")
saving = section(skill, "## Saving the plan instead of building")
# Шаблон шпаргалки сам содержит заголовки «##», поэтому режем до следующего раздела файла.
cheat = templates.split("## Cheat sheet", 1)[-1].split("## Permissions", 1)[0]
generation = section(skill, "## Generation")
check("trust this folder" in final and "доверяете ли вы этой папке" in cheat,
      "отчёт и шпаргалка: фраза про доверие к папке")
check("спросит разрешения" in cheat and "Yes, for this session" in final
      and "Never promise that it will not ask" in final,
      "отчёт и шпаргалка: честная строчка про подтверждения")
check("ask for permission" in generation and "never promise" in generation,
      "Generation: предупредить до сборки, что Kimi будет спрашивать разрешения")
for name, text in [("Final report", final), ("Saving the plan", saving), ("шпаргалка", cheat)]:
    check("Открыть папку" in text, f"{name}: шаг «Файл → Открыть папку» для вложенной папки")
check("Откройте новый чат Kimi" in saving, "Saving the plan: «Откройте новый чат Kimi»")
vc = section(scaffolds, "## Version control")
check(".kimi-code/local.toml" in vc, "scaffolds.md: .kimi-code/local.toml в .gitignore проекта")
step15 = section(skill, "## Step 15")
check("`.kimi-code/`" in step15 and "home folder" in step15,
      "Step 15: не писать .kimi-code/ в домашнюю папку")
check("## AGENTS.md" in templates and "## Что говорить Kimi дальше" in templates,
      "templates.md: разделы AGENTS.md и «Что говорить Kimi дальше»")

# --- Task 5: PORTING.md и README.md ---

porting = read("PORTING.md")
readme = read("README.md")
check(bool(porting), "есть файл PORTING.md")
check(bool(readme), "есть файл README.md")
for needle in ["CLAUDE.md", "settings.local.json", "/vibeboarding:start", "local.toml",
               "Never Ask", "доверие", "AGENTS.md", "disable-model-invocation"]:
    check(needle in porting, f"PORTING.md: в карте расхождений есть «{needle}»")
for needle in ["/skill:vibeboarding-kimi", "~/.kimi-code/skills/vibeboarding-kimi",
               "moonshot-ai.kimi-code", "Git for Windows", "Never Ask",
               "https://github.com/leogodnik/vibeboarding-kimi", "PORTING.md"]:
    check(needle in readme, f"README.md: есть «{needle}»")
check("~/.agents/skills" not in readme, "README.md: не ставит в общую ~/.agents/skills")

# --- Финальное ревью: исправления ---

rules_text = section(skill, "## Interview rules")
start_sec = section(readme, "## Запуск")
# F1: Kimi может сам запустить Codex-версию (у неё нет запрета автозапуска).
check("skill:vibeboarding`" in start_sec and "Codex" in start_sec,
      "README/Запуск: предупреждает, что skill:vibeboarding — версия для Codex")
check("только из меню" in start_sec, "README/Запуск: запускать только из меню /, не обычной фразой")
# F2: «Never Ask» ловится на любом шаге и в любом виде, не только закрытым вопросом на Шаге 0.
check("Never Ask" in rules_text and "any step" in rules_text,
      "Interview rules: правило «Never Ask» действует на любом шаге")
check("never calls" in rules_text or "without calling" in rules_text or "unavailable" in rules_text,
      "Interview rules: «Never Ask» ловится и когда вопросы недоступны или сказано, что режим включён")
# F3: советовать только «Always Ask» (решение 7 спеки).
check("Ask When Needed" not in skill, "SKILL.md: не советует «Ask When Needed»")
check("Ask When Needed" not in start_sec, "README/Запуск: не советует «Ask When Needed»")
# F4: allow пропускает цепочки команд — убрать лишние allow и сказать честно.
for pat in ["Bash(git status{, *, */**})", "Bash(git diff{, *, */**})", "Bash(git log{, *, */**})"]:
    check(("allow", pat) not in have, f"нет лишнего allow {pat} (Kimi сам пропускает команды-чтения)")
check("chained" in perm, "templates.md/Why: сказано, что allow пропускает цепочки команд")
check("цепоч" in porting, "PORTING.md: сказано, что allow пропускает цепочки команд")
check("dot" in perm and "segment" in perm, "templates.md/Why: сказано, что пути с точкой после / deny не ловит")
# F5: Write/Edit только внутри проекта.
for pat in ["Write(./**)", "Edit(./**)", "Write(./.gitignore)", "Edit(./.gitignore)"]:
    check(("allow", pat) in have, f"в базе есть allow {pat}")
check(("allow", "Write") not in have and ("allow", "Edit") not in have,
      "нет голых allow Write / allow Edit")
result_sec = section(readme, "## Что получится")
check("со следующего чата" in result_sec, "README/Что получится: защита — со следующего чата, без безусловных обещаний")
# F8: ветка «сохранить план» тоже предупреждает о запросах разрешений.
check("ask for permission" in saving, "Saving the plan: предупредить о запросах разрешений")
# F9: в инструкции про @ — «чат», а не «сессия».
quote = "\n".join(l for l in saving.splitlines() if l.startswith(">"))
check("сесси" not in quote, "Saving the plan: в цитате инструкции нет слова «сессия»")
check("сделаю в другом чате" in skill and "сделаю в другой сессии" not in skill,
      "Step 16: вариант «сделаю в другом чате»")
# F7: шаг 1 Generation не обещает, что права уже действуют в этом чате.
check("raw approval prompts" not in generation, "Generation шаг 1: не утверждает, что права избавят от вопросов в этом чате")
# F11: Mac — после установки инструментов отправить фразу ещё раз.
check("ещё раз" in section(readme, "## Установка"), "README/Установка: после инструментов разработчика — фразу ещё раз")

print()
if errors:
    print(f"ОШИБОК: {len(errors)}")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
