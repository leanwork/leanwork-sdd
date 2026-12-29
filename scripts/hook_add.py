#!/usr/bin/env python3
"""Hook PreToolUse que barra `git add` de pasta com arquivo nao rastreado.

Disparado por `hooks/hooks.json` antes de `Bash` ou `PowerShell`. So age numa
branch de tarefa (`task/PLAN-XXX-T-XX`), que e onde o pipeline commita. Um
`git add` de pasta leva ao commit arquivos deixados fora do git de proposito; a
regra de adicionar arquivo por arquivo ja estava escrita no comando, e nao bastou.

Barra `git add` com `-A`, `.`, pasta ou curinga quando ele levaria arquivo nao
rastreado, e lista esses arquivos. Passam: arquivo citado pelo nome, pasta em que
tudo ja e rastreado, `-u` e `--dry-run`.

Limites conhecidos: a leitura do comando e textual. Caminho montado por variavel
ou com espaco, e arquivo criado no mesmo comando, nao sao vistos.

Uso:
    python scripts/hook_add.py < evento.json

Exit: 0 segue, 2 barrado (o stderr volta ao modelo).
"""

import json
import re
import sys
from pathlib import Path

from hook_merge import MOVED_TO, SWITCH, TASK_BRANCH, git, segments

SCRIPT = "hook_add"
SHOWN = 20

ADD = re.compile(r"^git\s+(?:-C\s+(?P<folder>\S+)\s+)?(?:-c\s+\S+\s+)*(?:add|stage)(?P<args>(?:\s.*)?)$")
MSYS_DRIVE = re.compile(r"^/([A-Za-z])(?=/|$)")


def moved(folder, target):
    """Pasta depois do `cd`; a mesma quando o destino nao da para ler."""
    destination = folder / MSYS_DRIVE.sub(r"\1:", target.replace("\\", "/"))
    return destination if destination.is_dir() else folder


def short_flags(args):
    return "".join(arg[1:] for arg in args if re.match(r"^-[A-Za-z]+$", arg))


def untracked(folder, args):
    """Arquivos nao rastreados que o `git add` levaria sem citar pelo nome."""
    flags = short_flags(args)
    if "n" in flags or "--dry-run" in args or "u" in flags or "--update" in args:
        return []
    paths = [arg.replace("\\", "/") for arg in args if not arg.startswith("-")]
    if not paths:
        if "A" not in flags and "--all" not in args:
            return []
        paths = [":/"]
    found = []
    for path in paths:
        path = MSYS_DRIVE.sub(r"\1:", path)
        if (folder / path).is_file():
            continue
        names = git(folder, "ls-files", "--others", "--exclude-standard", "--full-name", "--", path)
        found += [name for name in (names or "").splitlines() if name not in found]
    return found


def refusal(command, cwd):
    """Motivo para barrar, ou None."""
    folder = Path(cwd or ".")
    switched = None
    for part in segments(command):
        add = ADD.match(part)
        if add:
            here = moved(folder, add.group("folder")) if add.group("folder") else folder
            branch = switched or (git(here, "branch", "--show-current") or "").strip()
            if not TASK_BRANCH.search(branch):
                continue
            names = untracked(here, add.group("args").split())
            if names:
                listed = "\n  ".join(names[:SHOWN])
                if len(names) > SHOWN:
                    listed += "\n  ... e mais {}".format(len(names) - SHOWN)
                return (
                    "git add barrado - '{}' levaria {} arquivo(s) nao rastreado(s) sem "
                    "citar pelo nome:\n  {}\nAdicionar pelo caminho completo so os que a "
                    "tarefa criou. Os outros ficam fora do git e vao citados no "
                    "chat.".format(part, len(names), listed)
                )
            continue
        switch = SWITCH.match(part)
        if switch:
            switched = switch.group(1)
            continue
        change = MOVED_TO.match(part)
        if change and part.startswith("cd"):
            folder = moved(folder, change.group(1))
    return None


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    tool_input = event.get("tool_input") if isinstance(event, dict) else None
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str) or not re.search(r"\bgit\b.*\b(add|stage)\b", command, re.DOTALL):
        return 0

    reason = refusal(command, event.get("cwd") or "")
    if reason is None:
        return 0
    sys.stderr.write("{}: {}\n".format(SCRIPT, reason))
    return 2


if __name__ == "__main__":
    sys.exit(main())
