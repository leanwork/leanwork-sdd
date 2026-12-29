#!/usr/bin/env python3
"""Trava contra enfraquecer teste para fazer a tarefa passar.

Compara o diff da branch da tarefa contra a base e avisa quando um arquivo de
teste foi apagado, perdeu declaracoes de teste ou assercoes, ou ganhou marca de
skip. So avisa (WARN): remover teste pode ser legitimo, e quem julga e o
verificador da review. O aviso sai no stdout porque vai no payload dele.

A deteccao e textual e conta por arquivo: um teste trocado por outro no mesmo
arquivo nao aparece.

Tambem avisa quando um arquivo de teste ganha testes sem nenhuma assercao nova.
Com `--plan` e `--task`, confere cada linha de prova da tarefa
(`CA-XX — ... — prova: \`nome\``): o teste nomeado tem de aparecer nas linhas
acrescentadas aos arquivos de teste do diff. E a parte mecanica da
autoverificacao do `/leanwork-execute`; se o teste afirma o valor da linha, so
quem le julga. Prova que ja esta na base por um commit da mesma tarefa
(correcao depois da integracao) nao gera aviso.

Sem `--head`, compara com a arvore de trabalho, inclusive arquivo de teste ainda
nao versionado: e como o `/leanwork-execute` roda, antes do commit. Com `--head`,
so o que esta commitado naquela ponta.

Uso:
    python scripts/check_tests.py --base main [--head task/PLAN-XXX-T-XX] [--root DIR]
        [--plan docs/plans/PLAN-XXX.md --task T-XX] [--strict]

Exit: 0 aprovado, 1 reprovado (so com --strict), 2 erro de uso.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

from _common import (
    Diagnostics,
    UsageError,
    enable_utf8_output,
    fail_usage,
    finish,
    load_document,
    parse_tasks,
)
from validate_plan import PROOF, RULE_REF, TESTS_MARKER

SCRIPT = "check_tests"

TEST_PATH = re.compile(
    r"(^|/)(tests?|__tests__|specs?)/"
    r"|\.(Tests?|IntegrationTests|UnitTests)/"
    r"|Tests?\.(cs|java|kt|php)$"
    r"|\.(test|spec)\.[cm]?[jt]sx?$"
    r"|(^|/)test_[^/]*\.py$"
    r"|_test\.(py|go)$"
    r"|_spec\.rb$"
)
DECLARATION = re.compile(
    r"\[(Fact|Theory|Test|TestMethod|TestCase)\b|@(Test|ParameterizedTest)\b"
    r"|^\s*(it|test)(\.each\b.*)?\(|^\s*(async\s+)?def\s+test_|^func\s+Test"
)
ASSERTION = re.compile(r"\bAssert\w*\b|\bassert\w*\b|\bexpect\(|\.Should\(|\bverify\(")
SKIP = re.compile(
    r"\bSkip\s*=|\b(it|test|describe)\.(skip|only|todo)\b|\bx(it|describe)\("
    r"|@(Disabled|Ignore)\b|\[Ignore\b|mark\.(skip|xfail)|\bt\.Skip\b"
)


def git(root, *args):
    return subprocess.run(
        ["git", "-C", root, "-c", "core.quotepath=false"] + list(args),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
    )


def check_file(status, path, diff, diagnostics):
    removed, added = [], []
    in_hunk = False
    for line in diff.split("\n"):
        if line.startswith("@@"):
            in_hunk = True
        elif in_hunk and line.startswith("-"):
            removed.append(line[1:])
        elif in_hunk and line.startswith("+"):
            added.append(line[1:])

    if status == "D":
        diagnostics.warn("{}: arquivo de teste apagado".format(path))
        return added

    for label, pattern in (("teste(s)", DECLARATION), ("asserção(ões)", ASSERTION)):
        lost = sum(1 for line in removed if pattern.search(line))
        lost -= sum(1 for line in added if pattern.search(line))
        if lost > 0:
            diagnostics.warn("{}: {} {} a menos".format(path, lost, label))

    new_tests = sum(1 for line in added if DECLARATION.search(line))
    new_tests -= sum(1 for line in removed if DECLARATION.search(line))
    new_asserts = sum(1 for line in added if ASSERTION.search(line))
    if new_tests > 0 and new_asserts == 0:
        diagnostics.warn(
            "{}: {} teste(s) novo(s) sem nenhuma asserção nova".format(path, new_tests)
        )

    skips = sum(1 for line in added if SKIP.search(line))
    skips -= sum(1 for line in removed if SKIP.search(line))
    if skips > 0:
        diagnostics.warn("{}: {} marca(s) de skip/only nova(s)".format(path, skips))
    return added


def untracked_tests(root, diagnostics):
    """Linhas dos arquivos de teste ainda nao versionados, conferidas como novas."""
    added = []
    for path in git(root, "ls-files", "--others", "--exclude-standard").stdout.splitlines():
        if TEST_PATH.search(path):
            text = (Path(root) / path).read_text(encoding="utf-8", errors="replace")
            diff = "@@\n" + "\n".join("+" + line for line in text.splitlines())
            added += check_file("A", path, diff, diagnostics)
    return added


def task_proofs(plan, task_id):
    """[(CA-XX ou RN-XX, nome do teste)] das linhas de prova da tarefa."""
    lines, mask = load_document(plan)
    tasks = {task.id: task for task in parse_tasks(lines, mask)}
    if task_id not in tasks:
        raise UsageError("{} nao existe em {}".format(task_id, plan))
    proofs = []
    for line in tasks[task_id].marker_lines(TESTS_MARKER) or []:
        found = PROOF.search(line)
        rule = RULE_REF.search(line)
        if found and rule:
            proofs.append((rule.group(0), found.group("name").strip()))
    return proofs


def test_files_with(root, ref, name):
    """Arquivos de teste que contem `name` em `ref`, ou na arvore se ref e None."""
    if ref is None:
        found = git(root, "grep", "-lF", "--untracked", "-e", name)
    else:
        found = git(root, "grep", "-lF", "-e", name, ref)
    paths = found.stdout.splitlines() if found.returncode == 0 else []
    if ref is not None:
        paths = [path[len(ref) + 1:] for path in paths]
    return [path for path in paths if TEST_PATH.search(path)]


def already_integrated(root, base, reference, name):
    """A prova chegou a base por um commit desta mesma tarefa."""
    paths = test_files_with(root, base, name)
    return bool(paths) and bool(
        git(root, "log", "-1", "--format=%h", "-F", "--grep", reference, base, "--",
            *paths).stdout.strip()
    )


def check_proofs(root, base, head, plan, task_id, proofs, added, diagnostics):
    text = "\n".join(added)
    number = re.match(r"PLAN-\d+", Path(plan).name)
    for ca, name in proofs:
        if name in text:
            continue
        if number and already_integrated(
            root, base, "{}/{}".format(number.group(0), task_id), name
        ):
            continue
        if test_files_with(root, head, name):
            diagnostics.warn(
                "{}: prova de {} '{}' ja existia e o nome nao mudou no diff - conferir "
                "se o corpo dela afirma a linha de prova".format(task_id, ca, name)
            )
            continue
        hint = ""
        if re.search(r"{}[_-]{}(?!\d)".format(*ca.split("-")), text, re.IGNORECASE):
            hint = " (ha teste com {} no diff, com outro nome)".format(ca)
        diagnostics.warn(
            "{}: prova de {} '{}' nao aparece em teste novo ou alterado do diff{}".format(
                task_id, ca, name, hint
            )
        )


def main(argv=None):
    enable_utf8_output()
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Avisa quando o diff enfraquece a suíte de testes."
    )
    parser.add_argument("--base", required=True, help="branch ou commit base")
    parser.add_argument("--head", help="ponta a comparar (padrão: a árvore de trabalho)")
    parser.add_argument("--root", default=".", help="raiz do repositório")
    parser.add_argument("--plan", help="plano da tarefa, para conferir as linhas de prova")
    parser.add_argument("--task", help="T-XX cujas provas conferir (exige --plan)")
    parser.add_argument("--strict", action="store_true", help="promove warning a erro")
    args = parser.parse_args(argv)

    proofs = []
    if bool(args.plan) != bool(args.task):
        return fail_usage(SCRIPT, "--plan e --task andam juntos")
    if args.plan:
        try:
            proofs = task_proofs(args.plan, args.task)
        except (UsageError, OSError) as exc:
            return fail_usage(SCRIPT, str(exc))

    span = "{}...{}".format(args.base, args.head or "árvore de trabalho")
    if args.head:
        compared = [span]
    else:
        common = git(args.root, "merge-base", args.base, "HEAD").stdout.strip()
        compared = [common or args.base]
    # -M: teste renomeado sem perda nao e teste apagado
    listing = git(args.root, "diff", "--name-status", "-M", *compared, "--")
    if listing.returncode != 0:
        return fail_usage(SCRIPT, "git diff falhou: " + listing.stderr.strip())

    diagnostics = Diagnostics()
    added = []
    for entry in listing.stdout.splitlines():
        parts = entry.split("\t")
        status, paths = parts[0][0], parts[1:]
        if not any(TEST_PATH.search(path) for path in paths):
            continue
        diff = git(args.root, "diff", "-M", *compared, "--", *paths).stdout
        added += check_file(status, paths[-1], diff, diagnostics)

    if not args.head:
        added += untracked_tests(args.root, diagnostics)

    if proofs:
        check_proofs(args.root, args.base, args.head, args.plan, args.task, proofs,
                     added, diagnostics)

    return finish(SCRIPT, span, diagnostics, strict=args.strict)


if __name__ == "__main__":
    sys.exit(main())
