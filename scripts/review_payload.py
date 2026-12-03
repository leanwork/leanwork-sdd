#!/usr/bin/env python3
"""Monta o payload do verificador (ou do implementador) de uma tarefa do plano.

O sub-agente que revisa nao herda a conversa: o payload precisa ser
autossuficiente. Este script o gera a partir do que esta escrito - plano,
artefatos de origem e git - no lugar da copia a mao que o Passo 4 de
`/leanwork-review` descrevia:

    1. a tarefa `T-XX` na integra, como esta no plano
    2. o texto de cada `RN`/`CA`/`ADR`/`UI` declarado, resolvido na origem
       (mesmas origens e mesma regra de existencia de `validate_ids.py`)
    3. a branch, a base, o `git diff --stat <base>...<branch>` e o commit revisado
    4. o `check_commit.py` de cada commit da branch que cita a `T-XX`
    5. com `--round N` (N > 1), o relatorio do round anterior, o commit revisado
       nele e o `git diff --stat` do delta desde ele
    6. a instrucao do sensor de discriminacao para o round

Do commit, so o hash e o assunto entram: o corpo da mensagem e onde o autor
explica a escolha, e o raciocinio da implementacao nao vai ao verificador.

Com `--implementador`, monta o payload de quem implementa: tarefa,
especificacao, branch e contexto, e, com `--round N`, o relatorio cujos
findings ele corrige. Sem diff, sem trailers, sem sensor.

Uso:
    python scripts/review_payload.py T-XX --plan PLANO [--root DIR] [--base B]
        [--branch B] [--round N] [--implementador] [--stack TEXTO]
        [--output ARQ] [--json]

Exit: 0 payload gerado, 1 ID declarado inexistente na origem, 2 erro de uso.
O payload sai no stdout (ou em `--output`); os diagnosticos, no stderr.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from _common import (
    TASK_ID,
    THEMATIC_BREAK,
    Diagnostics,
    UsageError,
    enable_utf8_output,
    fail_usage,
    finish,
    is_quick_track,
    load_document,
    parse_review_name,
    parse_tasks,
    plan_key,
    read_lines,
    resolve_target,
    unwrap_envelope,
)
from check_commit import check as check_message
from validate_ids import check_references, collect_references, load_sources, screen_section

SCRIPT = "review_payload"

COMMIT_FIELD = re.compile(r"\*\*Commit revisado:\*\*\s*(?P<value>.*?)\s*$")
HEADING = re.compile(r"^(?P<hashes>#{1,6})\s")
FENCE = re.compile(r"^\s*`{3,}")
LIST_OR_HEADING = re.compile(r"^\s*(?:[-*+]\s|\d+\.\s|#{1,6}\s|\|)")
KIND_LABEL = {"RN": "regra", "CA": "cenário", "ADR": "decisão", "UI": "tela"}


# --------------------------------------------------------------------------
# Plano e especificacao
# --------------------------------------------------------------------------


def task_text(lines, task):
    """O bloco `#### T-XX` como esta no plano, sem o separador que o fecha."""
    end = task.body[-1][0] if task.body else task.line
    block = lines[task.line - 1 : end]
    while block and (not block[-1].strip() or THEMATIC_BREAK.match(block[-1])):
        block.pop()
    return "\n".join(block)


def indent_of(line):
    return len(line) - len(line.lstrip())


def extract_rn(identifier, lines):
    """A linha que define a regra e as continuacoes dela (sub-itens, quebras)."""
    definition = re.compile(
        r"^\s*[-*>|#\s]*\**" + re.escape(identifier) + r"\**\s*[:—–-]"
    )
    mention = re.compile(r"(?<![\w-])" + re.escape(identifier) + r"(?![\w.-])")
    start = next((i for i, line in enumerate(lines) if definition.match(line)), None)
    if start is None:
        start = next((i for i, line in enumerate(lines) if mention.search(line)), None)
    if start is None:
        return None
    first = lines[start]
    if first.lstrip().startswith("|"):
        return first.strip()
    block = [first]
    for line in lines[start + 1 :]:
        if not line.strip() or FENCE.match(line):
            break
        if indent_of(line) <= indent_of(first) and LIST_OR_HEADING.match(line):
            break
        block.append(line)
    return "\n".join(block).strip()


def extract_ca(identifier, lines):
    """O cenario Gherkin inteiro: passos e, num esquema, os exemplos."""
    pattern = re.compile(r"Cen[áa]rio\s*\[" + re.escape(identifier) + r"\]")
    start = next((i for i, line in enumerate(lines) if pattern.search(line)), None)
    if start is None:
        return None
    base = indent_of(lines[start])
    block = [lines[start]]
    for line in lines[start + 1 :]:
        stripped = line.strip()
        if FENCE.match(line) or HEADING.match(line):
            break
        if stripped and indent_of(line) <= base and not stripped.lower().startswith(
            ("exemplos", "examples")
        ):
            break
        block.append(line)
    while block and not block[-1].strip():
        block.pop()
    return "\n".join(line[base:] if line[:base].strip() == "" else line for line in block)


def extract_section(identifier, lines):
    """A secao aberta pelo heading do ID, ate o proximo heading de mesmo nivel."""
    pattern = re.compile(r"^(#{1,6})\s*\**" + re.escape(identifier) + r"\b")
    for index, line in enumerate(lines):
        match = pattern.match(line)
        if not match:
            continue
        level = len(match.group(1))
        block = [line]
        in_fence = False
        for following in lines[index + 1 :]:
            if FENCE.match(following):
                in_fence = not in_fence
            heading = HEADING.match(following)
            if heading and not in_fence and len(heading.group("hashes")) <= level:
                break
            block.append(following)
        while block and (not block[-1].strip() or THEMATIC_BREAK.match(block[-1])):
            block.pop()
        return "\n".join(block)
    return None


def extract(kind, identifier, lines):
    if kind == "RN":
        return extract_rn(identifier, lines)
    if kind == "CA":
        return extract_ca(identifier, lines)
    if kind == "UI":
        return screen_section(identifier, "\n".join(lines))
    return extract_section(identifier, lines)


def resolve_ids(task, sources, root, diagnostics):
    """Cada ID citado pela tarefa, em ordem, com a origem e o texto dela.

    ID que existe na origem fora do formato esperado (ADR so numa tabela, por
    exemplo) nao tem secao para recortar: vai a linha que o cita, com WARN.
    """
    references, _ = collect_references([task], Diagnostics())
    resolved = []
    seen = set()
    for kind in ("RN", "CA", "ADR", "UI"):
        source = sources[kind]
        for identifier, _, _ in references[kind]:
            if identifier in seen:
                continue
            seen.add(identifier)
            entry = {"id": identifier, "tipo": kind, "origem": None, "texto": None,
                     "recorte": None}
            documents = [(path, unwrap_envelope(read_lines(path))) for path in source.paths]
            for extractor, cut in ((lambda lines: extract(kind, identifier, lines), "secao"),
                                   (lambda lines: extract_rn(identifier, lines), "mencao")):
                for path, lines in documents:
                    text = extractor(lines)
                    if text:
                        entry.update(origem=relative(path, root), texto=text, recorte=cut)
                        break
                if entry["texto"]:
                    break
            if entry["recorte"] == "mencao" and kind != "RN":
                diagnostics.warn(
                    "{}: texto nao recortado em {} - fora do formato esperado, vai a "
                    "linha que o cita".format(identifier, entry["origem"])
                )
            resolved.append(entry)
    return resolved


def relative(path, root):
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(path).as_posix()


# --------------------------------------------------------------------------
# Git
# --------------------------------------------------------------------------


def run_git(root, args):
    """Saida do git, ou None se o comando falhou ou o git nao existe."""
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "-c", "core.quotepath=off"] + args,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            universal_newlines=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError:
        return None
    return completed.stdout if completed.returncode == 0 else None


def has_git(root):
    return (run_git(root, ["rev-parse", "--is-inside-work-tree"]) or "").strip() == "true"


def ref_exists(root, ref):
    return run_git(root, ["rev-parse", "--verify", "--quiet", ref + "^{commit}"]) is not None


def default_base(root):
    """Base pela convencao de `id-conventions.md`: branch padrao do remoto, e
    sem remoto `main` ou `master`, a que existir."""
    remote = (run_git(root, ["symbolic-ref", "--short", "refs/remotes/origin/HEAD"]) or "").strip()
    if remote:
        return remote
    for candidate in ("main", "master"):
        if ref_exists(root, candidate):
            return candidate
    return None


def task_commits(root, base, branch, task_id, plan_path):
    """Commits de `base..branch` que citam a tarefa, com o `check_commit` de cada."""
    log = run_git(root, ["log", "--reverse", "--format=%h%x1f%s%x1f%B%x1e",
                         "{}..{}".format(base, branch)]) or ""
    mention = re.compile(r"(?<![\w-])" + re.escape(task_id) + r"(?!\d)")
    lines, mask = load_document(plan_path)
    known = {task.id for task in parse_tasks(lines, mask)}
    commits = []
    for record in log.split("\x1e"):
        parts = record.strip("\n").split("\x1f")
        if len(parts) < 3 or not mention.search(parts[2]):
            continue
        diagnostics = Diagnostics()
        check_message(parts[2], diagnostics, known)
        output = []
        for level, message in diagnostics.items:
            output.append("  {} {}".format(level, message))
        errors, warnings = diagnostics.counts()
        output.append("check_commit: {} error(s), {} warning(s) in {}".format(
            errors, warnings, parts[0]))
        commits.append({"hash": parts[0], "assunto": parts[1],
                        "exit": 1 if errors else 0, "saida": "\n".join(output)})
    return commits


def context_files(root, changed):
    """`CLAUDE.md` da raiz e dos diretorios que o diff toca."""
    root = Path(root)
    found = []
    candidates = [root / "CLAUDE.md"]
    for name in changed:
        for parent in reversed((root / name).parents):
            if parent != root and root in parent.parents:
                candidates.append(parent / "CLAUDE.md")
    for candidate in candidates:
        rel = relative(candidate, root)
        if candidate.is_file() and rel not in found:
            found.append(rel)
    return found


# --------------------------------------------------------------------------
# Round anterior
# --------------------------------------------------------------------------


def previous_report(root, plan, task_id, wanted_round):
    """Relatorio do round `wanted_round` da tarefa: o que traz o plano no nome,
    e na falta dele o do formato antigo, sem o plano."""
    directory = Path(root) / "docs" / "reviews"
    named, legacy = [], []
    for path in sorted(directory.glob("REVIEW-*.md")) if directory.is_dir() else []:
        parsed = parse_review_name(path)
        if not parsed or parsed[0] != task_id or parsed[2] != wanted_round:
            continue
        if parsed[3] == plan and plan is not None:
            named.append(path)
        elif parsed[3] is None:
            legacy.append(path)
    candidates = named or legacy
    return candidates[-1] if candidates else None


def revised_commit(lines):
    for line in lines:
        match = COMMIT_FIELD.search(line)
        if match:
            value = match.group("value").replace("`", "").strip()
            token = value.split()[0] if value.split() else ""
            if re.match(r"^[0-9a-fA-F]{4,40}$", token):
                return token
    return None


# --------------------------------------------------------------------------
# Montagem
# --------------------------------------------------------------------------


def sensor_instruction(round_number, rn_ids):
    risk = ", ".join(rn_ids) if rn_ids else "nenhuma RN declarada em `Implementa:`"
    if round_number == 1:
        body = (
            "Executar o sensor de discriminação do eixo 4: o round 1 é a única busca "
            "ampla. Enumerar todos os pontos de decisão do código novo que realizam as "
            "`RN-XX` e os `CA-XX` desta tarefa, mutar cada um e reportar todos os "
            "sobreviventes de uma vez — não haverá nova busca no round seguinte "
            "(`discrimination-sensor.md`)."
        )
    else:
        body = (
            "Executar o sensor de discriminação do eixo 4 sobre o delta: a busca ampla "
            "já foi feita no round 1. Mutar de novo só os pontos que sobreviveram no "
            "round anterior, para conferir os findings, e os pontos de decisão novos do "
            "delta (`discrimination-sensor.md`, passo 3)."
        )
    return body + " Risco derivado de: {}.".format(risk)


def build_payload(args, root, plan_path, diagnostics):
    lines, mask = load_document(plan_path)
    tasks = parse_tasks(lines, mask)
    task = next((t for t in tasks if t.id == args.task), None)
    if task is None:
        raise UsageError("{} nao encontrada em {}".format(args.task, plan_path))

    quick = is_quick_track(lines, mask)
    sources = load_sources(root, plan_path if quick else None)
    references, states = collect_references([task], diagnostics)
    check_references(references, states, sources, diagnostics)

    plan = plan_key(plan_path)
    implementer = args.implementador
    report = {
        "modo": "implementador" if implementer else "verificador",
        "plano": relative(plan_path, root),
        "round": args.round,
        "tarefa": {"id": task.id, "titulo": task.title, "texto": task_text(lines, task)},
        "ids": resolve_ids(task, sources, root, diagnostics),
        "git": False,
        "branch": None,
        "base": None,
        "diff_stat": None,
        "commit_revisado": None,
        "commits": [],
        "contexto": [],
        "stack": args.stack,
        "round_anterior": None,
        "sensor": None,
    }

    if args.round > 1:
        previous = previous_report(root, plan, task.id, args.round - 1)
        if previous is None:
            raise UsageError(
                "nenhum relatorio do round {} da {} em docs/reviews - o round {} parte "
                "dele".format(args.round - 1, task.id, args.round)
            )
        content = read_lines(previous)
        report["round_anterior"] = {
            "arquivo": relative(previous, root),
            "commit_revisado": revised_commit(content),
            "conteudo": "\n".join(content).strip(),
            "delta_stat": None,
        }

    branch = args.branch or ("task/{}-{}".format(plan, task.id) if plan else None)
    report["branch"] = branch
    git = has_git(root)
    report["git"] = git

    changed = []
    if git:
        base = args.base or default_base(root)
        report["base"] = base
        if not implementer:
            if branch is None:
                raise UsageError(
                    "o nome do plano nao traz PLAN-XXX - informe a branch com --branch"
                )
            for label, ref in (("branch", branch), ("base", base)):
                if not ref or not ref_exists(root, ref):
                    raise UsageError(
                        "{} nao encontrada no git: {} - informe com --{}".format(
                            label, ref or "(nenhuma detectada)", label)
                    )
            span = "{}...{}".format(base, branch)
            report["diff_stat"] = (run_git(root, ["diff", "--stat", span]) or "").rstrip()
            changed = (run_git(root, ["diff", "--name-only", span]) or "").split()
            report["commit_revisado"] = (
                run_git(root, ["log", "-1", "--format=%h", branch]) or "").strip()
            report["commits"] = task_commits(root, base, branch, task.id, plan_path)
            previous = report["round_anterior"]
            if previous is not None:
                if previous["commit_revisado"]:
                    delta = run_git(root, [
                        "diff", "--stat", "{}..{}".format(previous["commit_revisado"], branch)
                    ])
                    if delta is None:
                        diagnostics.warn(
                            "commit revisado {} nao encontrado no git: delta nao calculado; "
                            "deduzir pelo git log e avisar no chat".format(
                                previous["commit_revisado"])
                        )
                    else:
                        previous["delta_stat"] = delta.rstrip()
                else:
                    diagnostics.warn(
                        "relatorio anterior sem **Commit revisado:** - o delta nao foi "
                        "calculado; deduzir pelo git log e avisar no chat"
                    )
    elif not implementer:
        diagnostics.warn(
            "sem git: diff, commit revisado e trailers dos commits ficam fora do payload"
        )

    report["contexto"] = context_files(root, changed)
    if not implementer:
        rn_ids = [item["id"] for item in report["ids"] if item["tipo"] == "RN"]
        report["sensor"] = sensor_instruction(args.round, rn_ids)
        if not args.stack:
            diagnostics.warn(
                "stack nao informada (--stack): o orquestrador a acrescenta ao payload, "
                "com a fonte"
            )
    return report


def fenced(text, language="text"):
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    ticks = "`" * max(3, longest + 1)
    return "{}{}\n{}\n{}".format(ticks, language, text, ticks)


def render_markdown(report):
    task = report["tarefa"]
    implementer = report["modo"] == "implementador"
    plan = plan_key(report["plano"]) or report["plano"]
    title = "Payload do {} — {} ({})".format(report["modo"], task["id"], plan)
    if report["round"] > 1 or not implementer:
        title += ", round {}".format(report["round"])
    out = [
        "# " + title,
        "",
        "Gerado por `review_payload.py` a partir do plano, dos artefatos de origem e do "
        "git. Não traz nada da conversa de implementação.",
        "",
        "## Tarefa",
        "",
        task["texto"],
        "",
        "## Especificação declarada",
        "",
    ]
    if not report["ids"]:
        out += ["A tarefa não declara `RN`, `CA`, `ADR` nem `UI`.", ""]
    for item in report["ids"]:
        origin = "`{}`".format(item["origem"]) if item["origem"] else "origem não encontrada"
        out += ["### {} ({}) — {}".format(item["id"], KIND_LABEL[item["tipo"]], origin), ""]
        if item["texto"] is None:
            out += ["Texto não resolvido: artefato de origem ausente, ID não verificado.", ""]
            continue
        if item["recorte"] == "mencao" and item["tipo"] != "RN":
            out += ["Fora do formato esperado: segue a linha que cita o ID.", ""]
        if item["tipo"] == "CA":
            out += [fenced(item["texto"], "gherkin"), ""]
        else:
            out += [item["texto"], ""]

    out += ["## Branch e diff", ""]
    out.append("- **Branch:** `{}`".format(report["branch"]) if report["branch"]
               else "- **Branch:** não definida")
    if report["base"]:
        out.append("- **Base:** `{}`".format(report["base"]))
    if report["commit_revisado"]:
        out.append("- **Commit revisado:** `{}` — vai no cabeçalho do relatório".format(
            report["commit_revisado"]))
    if not report["git"]:
        out.append("- Sem git: diff e commits não disponíveis.")
    out.append("")
    if report["diff_stat"] is not None:
        out += ["`git diff --stat {}...{}`:".format(report["base"], report["branch"]), "",
                fenced(report["diff_stat"] or "(diff vazio)"), "",
                "Ler os arquivos inteiros na branch, não só o diff.", ""]

    out += ["## Contexto do projeto", ""]
    if report["contexto"]:
        out += ["- Ler na íntegra: `{}`".format(path) for path in report["contexto"]]
    else:
        out.append("- Nenhum `CLAUDE.md` na raiz nem nos diretórios do diff.")
    if report["stack"]:
        out.append("- **Stack:** {}".format(report["stack"]))
    out.append("")

    if not implementer and report["git"]:
        out += ["## Trailer dos commits", ""]
        if not report["commits"]:
            out += ["Sem commit que cite {} — trailer não verificável.".format(task["id"]), ""]
        for commit in report["commits"]:
            out += ["### `{}` — {}".format(commit["hash"], commit["assunto"]), "",
                    fenced(commit["saida"]), ""]

    previous = report["round_anterior"]
    if previous is not None:
        heading = "Findings a corrigir" if implementer else "Round anterior"
        out += ["## " + heading, "", "- **Relatório:** `{}`".format(previous["arquivo"])]
        out.append("- **Commit revisado nele:** {}".format(
            "`{}`".format(previous["commit_revisado"]) if previous["commit_revisado"]
            else "ausente — delta deduzido pelo `git log`"))
        out.append("")
        if previous["delta_stat"] is not None:
            out += ["Delta (`git diff --stat {}..{}`):".format(
                previous["commit_revisado"], report["branch"]), "",
                fenced(previous["delta_stat"] or "(delta vazio)"), ""]
        elif previous["commit_revisado"] and report["git"] and not implementer:
            out += ["Delta não calculado: o commit `{}` não existe no git. Deduzir pelo "
                    "`git log`.".format(previous["commit_revisado"]), ""]
        out += [fenced(previous["conteudo"], "markdown"), ""]

    if report["sensor"]:
        out += ["## Sensor de discriminação", "", report["sensor"], ""]
    return "\n".join(out).rstrip() + "\n"


def main(argv=None):
    enable_utf8_output()
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Monta o payload do verificador ou do implementador."
    )
    parser.add_argument("task", help="tarefa do plano, ex.: T-04")
    parser.add_argument("--plan", required=True, help="arquivo do plano")
    parser.add_argument("--root", default=".", help="raiz do projeto consumidor")
    parser.add_argument("--base", default=None, help="branch base (padrao: id-conventions)")
    parser.add_argument("--branch", default=None, help="branch da tarefa (padrao: task/PLAN-XXX-T-XX)")
    parser.add_argument("--round", type=int, default=1, help="round da review (padrao: 1)")
    parser.add_argument("--implementador", action="store_true",
                        help="payload de quem implementa, sem diff, trailers nem sensor")
    parser.add_argument("--stack", default=None, help="stack detectada e a fonte dela")
    parser.add_argument("--output", default=None, help="grava o payload neste arquivo")
    parser.add_argument("--json", action="store_true", help="saida em JSON")
    args = parser.parse_args(argv)

    args.task = args.task.upper()
    if not TASK_ID.match(args.task):
        return fail_usage(SCRIPT, "tarefa invalida: {} - o padrao e T-NN".format(args.task))
    if args.round < 1:
        return fail_usage(SCRIPT, "--round precisa ser 1 ou mais")
    root = Path(args.root)
    if not root.is_dir():
        return fail_usage(SCRIPT, "raiz nao encontrada: {}".format(args.root))

    diagnostics = Diagnostics()
    try:
        plan_path = resolve_target(args.plan, root, ["docs/plans", "."],
                                   ["PLAN-*.md", "*.md"], "plano")
        report = build_payload(args, root, plan_path, diagnostics)
    except UsageError as exc:
        return fail_usage(SCRIPT, str(exc))

    errors, _ = diagnostics.counts()
    if args.json:
        result = {"diagnosticos": [{"nivel": level, "mensagem": message}
                                   for level, message in diagnostics.items]}
        if not errors:
            result.update(report)
        text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    else:
        text = "" if errors else render_markdown(report)

    if args.output and text:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
        sys.stdout.flush()

    if args.json:
        return 1 if errors else 0
    return finish(SCRIPT, args.output or plan_path, diagnostics, stream=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
