#!/usr/bin/env python3
"""Hook PreToolUse que barra o merge de branch de tarefa sem o gate verde.

Disparado por `hooks/hooks.json` antes de `Bash` ou `PowerShell`. So age quando
o comando faz `git merge` de uma branch `task/PLAN-XXX-T-XX`; qualquer outro
sai com 0. No piloto, 3 de 18 merges entraram com o `--integrate` em ERROR,
porque gate e merge iam no mesmo comando e o erro nao interrompia.

Exige:

- nada que mude a branch antes do merge, no mesmo comando: so `git
  switch/checkout/status/log/branch`, `cd`, `echo` e afins podem vir na frente. O
  hook roda antes do comando inteiro, entao commit feito ali entraria sem
  conferencia. O que vem depois do merge nao entra nele, e passa;
- um merge de tarefa por comando: so o primeiro seria conferido;
- relatorio da tarefa commitado na branch, aprovado por `validate_review.py
  --integrate`. Plano com `**Urgência:** sim` integra antes da review. Branch
  que so leva documento nao passa pela comparacao de codigo: a base pode ter
  andado por conta de outras tarefas.

O hook so barra. Com tudo certo, o merge segue para a confirmacao de permissao.

Limite conhecido: a leitura do comando e textual. Nome de branch montado por
variavel so e barrado quando `task/` aparece no comando.

Uso:
    python scripts/hook_merge.py < evento.json

Exit: 0 segue, 2 barrado (o stderr volta ao modelo).
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = "hook_merge"

HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1(?P<rest>[^\n]*)\n.*?\n\s*\2(?=\s|\)|$)", re.DOTALL)
HERE_STRING = re.compile(r"@(['\"])\r?\n.*?\n\1@", re.DOTALL)
QUOTED = re.compile(r"'([^']*)'|\"((?:\\.|[^\"\\])*)\"", re.DOTALL)
SEPARATOR = re.compile(r"\n|;|&&|\|\||\||&")
MERGE = re.compile(r"^git\s+(?:-\S+\s+(?:[^\s-]\S*\s+)?)*merge\b(?P<args>.*)$")
TASK_BRANCH = re.compile(r"(?<!\S)(?P<ref>[\w./-]*task/PLAN-(?P<plan>\d+)-(?P<task>T-\d+))(?!\S)")
HARMLESS = re.compile(
    r"^(#|cd\s|set\s|echo\b|head\b|tail\b|\w+=\S*$|(?:git\s+(?:-C\s+\S+\s+)?(?:switch|checkout|status|log|branch|merge)\b))"
)
REDIRECT = re.compile(r"\d?>{1,2}\s*(?:&\d|[^\s;&|]+)")
SWITCH = re.compile(r"^git\s+(?:-C\s+\S+\s+)?(?:switch|checkout)\s+(?:-\S+\s+)*([^\s-]\S*)\s*$")
MOVED_TO = re.compile(r"^(?:cd|git\s+-C)\s+(\S+)")


def segments(command):
    """Comandos simples da linha, sem heredoc e sem texto entre aspas."""
    text = command.replace("\r\n", "\n")
    text = HERE_STRING.sub("TEXTO", text)
    text = HEREDOC.sub(lambda m: m.group("rest"), text)

    def bare(match):
        content = match.group(1) if match.group(1) is not None else match.group(2)
        return content if content and not re.search(r"[\s;&|]", content) else "TEXTO"

    text = QUOTED.sub(bare, text)
    text = re.sub(r"[\\`]\n", " ", text)
    text = REDIRECT.sub(" ", text)
    return [part.strip() for part in SEPARATOR.split(text) if part.strip()]


def merge_target(parts):
    """(posicao, alvo) do primeiro merge de tarefa: alvo e (ref, plano, tarefa), ou
    "variavel" quando o nome vem de variavel. (None, None) quando nao ha."""
    for position, part in enumerate(parts):
        found = MERGE.match(part)
        if not found:
            continue
        branch = TASK_BRANCH.search(found.group("args"))
        if branch:
            return position, (branch.group("ref"), branch.group("plan"), branch.group("task"))
        if "$" in found.group("args"):
            return position, "variavel"
    return None, None


def git(root, *args):
    done = subprocess.run(
        ["git", "-C", str(root), "-c", "core.quotepath=off"] + list(args),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        encoding="utf-8", errors="replace",
    )
    return done.stdout if done.returncode == 0 else None


def repository(cwd, parts, ref):
    """Pasta em que a branch existe: o destino de `cd`/`git -C`, ou o cwd."""
    folder = Path(cwd or ".")
    for part in parts:
        moved = MOVED_TO.match(part)
        if moved:
            target = re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:", moved.group(1))
            folder = folder / target
    for candidate in (folder, Path(cwd or ".")):
        if candidate.is_dir() and git(candidate, "rev-parse", "--verify", "-q", ref + "^{commit}"):
            top = git(candidate, "rev-parse", "--show-toplevel")
            return Path(top.strip()) if top else candidate
    return None


def only_documents(root, parts, ref):
    """A branch nao leva codigo novo para a base (destino do switch, ou HEAD)."""
    base = "HEAD"
    for part in parts:
        if MERGE.match(part):
            break
        moved = SWITCH.match(part)
        if moved:
            base = moved.group(1)
    # Branch ja contida na base: ou a base foi lida errado, ou nao ha o que juntar.
    if git(root, "merge-base", "--is-ancestor", ref, base) is not None:
        return False
    names = git(root, "diff", "--name-only", "{}...{}".format(base, ref))
    return names is not None and all(
        name.startswith("docs/") or name.endswith(".md") for name in names.splitlines()
    )


def latest_report(root, ref, plan, task):
    """(nome, conteudo) do ultimo relatorio da tarefa commitado na branch."""
    from _common import parse_review_name, review_plan_number, unwrap_envelope

    best = None
    for name in (git(root, "ls-tree", "-r", "--name-only", ref) or "").splitlines():
        if not re.search(r"(^|/)docs/reviews/", name):
            continue
        parsed = parse_review_name(name)
        if parsed is None or parsed[1] != task or parsed[0] not in (plan, None):
            continue
        content = git(root, "show", "{}:{}".format(ref, name)) or ""
        if parsed[0] is None and review_plan_number(
            unwrap_envelope(content.splitlines())
        ) != plan:
            continue
        key = (parsed[3], parsed[2])
        if best is None or key > best[0]:
            best = (key, Path(name).name, content)
    return best[1:] if best else None


def urgent_plan(root, ref, plan):
    from _common import fence_mask, is_urgent, plan_header, unwrap_envelope

    for name in (git(root, "ls-tree", "-r", "--name-only", ref) or "").splitlines():
        if re.search(r"(^|/)docs/plans/PLAN-{}\D[^/]*\.md$".format(plan), name):
            lines = unwrap_envelope((git(root, "show", "{}:{}".format(ref, name)) or "").splitlines())
            if is_urgent(plan_header(lines, fence_mask(lines))):
                return True
    return False


def refusal(command, cwd):
    """Motivo para barrar, ou None."""
    parts = segments(command)
    position, target = merge_target(parts)
    if target is None or (target == "variavel" and "task/" not in command):
        return None
    if target == "variavel":
        return "escrever o nome da branch de tarefa por extenso no git merge"

    ref, plan, task = target
    if merge_target(parts[position + 1:])[1] is not None:
        return "fazer um merge de tarefa por comando: o gate so confere o primeiro"
    extra = [part for part in parts[:position] if not HARMLESS.match(part)]
    if extra or "$(" in command.replace("$(cat <<", ""):
        return (
            "fazer o merge de {} num comando separado do que vem antes dele: so git "
            "switch pode vir na frente. O gate e conferido antes do comando; commit ou "
            "edicao ali entraria sem conferencia".format(ref)
        )
    root = repository(cwd, parts, ref)
    if root is None:
        return "branch {} nao encontrada a partir de {}".format(ref, cwd or ".")

    report = latest_report(root, ref, plan, task)
    if report is None:
        if urgent_plan(root, ref, plan):
            return None
        return (
            "a branch {} nao tem o relatorio de review commitado "
            "(docs/reviews/REVIEW-PLAN-{}-{}-AAAA-MM-DD.md)".format(ref, plan, task)
        )

    from _common import Diagnostics, UsageError
    from validate_review import validate

    name, content = report
    diagnostics = Diagnostics()
    with tempfile.TemporaryDirectory(prefix="leanwork-merge-") as folder:
        path = Path(folder) / name
        path.write_text(content, encoding="utf-8")
        try:
            validate(path, diagnostics, None if only_documents(root, parts, ref) else ref,
                     str(root))
        except UsageError as exc:
            return str(exc)
    errors = [message for level, message in diagnostics.items if level == "ERROR"]
    if errors:
        return "{} reprovado em {}:\n  {}".format(name, ref, "\n  ".join(errors))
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
    if not isinstance(command, str) or "merge" not in command:
        return 0

    reason = refusal(command, event.get("cwd") or "")
    if reason is None:
        return 0
    sys.stderr.write(
        "{}: merge barrado - {}\nCorrigir (Fechamento, Passo 4b do /leanwork-review), "
        "commitar na branch e repetir o merge.\n".format(SCRIPT, reason)
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
