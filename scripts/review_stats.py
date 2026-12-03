#!/usr/bin/env python3
"""Estatisticas das reviews de um projeto que usa o pipeline SDD Leanwork.

Le `docs/reviews/` e, com git, os merges de integracao das branches de tarefa,
e mede o custo da review: rounds por tarefa, recomendacao do round 1, findings
por severidade e por eixo e o tempo entre implementacao e integracao. Serve para
medir o pipeline num projeto real antes e depois de uma mudanca.

Relatorio, nao gate: sai com 0 sempre que consegue ler.

Nome do relatorio: `REVIEW-T-XX-AAAA-MM-DD[-roundN].md`, ou com o plano no nome,
`REVIEW-PLAN-XXX-T-XX-...`. Sem o plano no nome, as tarefas ficam no grupo
`sem plano no nome`: `T-XX` recomeca a cada plano e o nome nao diz de qual e.

Tempo, com git: para cada merge cuja mensagem comeca com `Integra T-XX`, os
commits da branch integrada (`merge^1..merge^2`). Implementacao vai do commit
base da branch (`merge-base`) ao primeiro commit dela; review, do primeiro commit
ao merge. O plano vem do arquivo `docs/plans/PLAN-XXX-*.md` que esses commits
tocam. E tempo de relogio, com pausas do usuario incluidas.

Uso:
    python scripts/review_stats.py [--root DIR] [--json]

Exit: 0 leu os artefatos, 2 erro de uso.
"""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from _common import enable_utf8_output, fail_usage, fence_mask, read_lines, unwrap_envelope

SCRIPT = "review_stats"
NO_PLAN = "sem plano no nome"

REVIEW_NAME = re.compile(
    r"^REVIEW-(?:(?P<plan>PLAN-\d+)-)?(?P<task>T-\d{2,})-(?P<date>\d{4}-\d{2}-\d{2})"
    r"(?:-round(?P<round>\d+))?\.md$",
    re.IGNORECASE,
)
FINDING = re.compile(r"^#{2,6}\s+R-\d+\b\s*(?:[—–-]\s*(?P<rest>.*))?$")
SECTION = re.compile(r"^#{2,3}\s+(?P<text>.*)$")
SEVERITY_FIELD = re.compile(r"^\s*[-*]\s*\*\*Severidade:\*\*\s*(?P<value>.*)$", re.IGNORECASE)
AXIS_FIELD = re.compile(r"^\s*[-*]\s*\*\*Eixo:\*\*\s*(?P<value>.*)$", re.IGNORECASE)
AXIS_NUMBER = re.compile(r"\b([1-6])\b")
INTEGRATION = re.compile(r"^Integra\s+(?P<task>T-\d{2,})\b")
PLAN_FILE = re.compile(r"(?:^|/)docs/plans/(?P<plan>PLAN-\d+)[^/]*\.md$")

SEVERITIES = ("Bloqueante", "Importante", "Sugestão")
VERDICTS = ("Bloqueado", "Aprovado com ressalvas", "Aprovado")


def severity_in(text):
    lowered = text.lower()
    if "bloqueante" in lowered:
        return "Bloqueante"
    if "importante" in lowered:
        return "Importante"
    if "sugest" in lowered:
        return "Sugestão"
    return None


def verdict_in(text):
    lowered = text.lower()
    if "bloqueado" in lowered:
        return "Bloqueado"
    if "ressalva" in lowered:
        return "Aprovado com ressalvas"
    if "aprovado" in lowered:
        return "Aprovado"
    return None


def find_verdict(lines, mask):
    """`**Recomendação final:** X`, ou o heading `## Recomendação final` com o
    valor nas linhas seguintes. Fica com a primeira ocorrencia."""
    for index, line in enumerate(lines):
        if mask[index] or "recomendação final" not in line.lower():
            continue
        tail = line.lower().split("recomendação final", 1)[1]
        verdict = verdict_in(tail)
        if verdict:
            return verdict
        for following in lines[index + 1:index + 4]:
            verdict = verdict_in(following)
            if verdict:
                return verdict
    return None


def parse_findings(lines, mask):
    """Cada finding `R-XX` com a severidade e o eixo principal.

    A severidade vem do titulo (`#### R-01 — Bloqueante — ...`), do campo
    `**Severidade:**` ou da secao que o contem (`### Bloqueantes`). O eixo
    principal e o primeiro numero de 1 a 6 do campo `**Eixo:**`."""
    findings = []
    section = None
    current = None
    for index, line in enumerate(lines):
        if mask[index]:
            continue
        finding = FINDING.match(line)
        if finding:
            head = (finding.group("rest") or "").split("—")[0].strip(" *`")
            title_severity = severity_in(head) if len(head.split()) == 1 else None
            current = {"severidade": title_severity or section, "eixo": None}
            findings.append(current)
            continue
        heading = SECTION.match(line)
        if heading:
            section = severity_in(heading.group("text"))
            current = None
            continue
        if current is None:
            continue
        severity = SEVERITY_FIELD.match(line)
        if severity and severity_in(severity.group("value")):
            current["severidade"] = severity_in(severity.group("value"))
        axis = AXIS_FIELD.match(line)
        if axis and current["eixo"] is None:
            number = AXIS_NUMBER.search(axis.group("value"))
            current["eixo"] = int(number.group(1)) if number else None
    return findings


def collect_reports(root):
    directory = root / "docs" / "reviews"
    reports = []
    ignored = []
    if not directory.is_dir():
        return reports, ignored
    for path in sorted(directory.glob("REVIEW-*.md")):
        match = REVIEW_NAME.match(path.name)
        if not match:
            ignored.append(path.name)
            continue
        lines = unwrap_envelope(read_lines(path))
        mask = fence_mask(lines)
        reports.append(
            {
                "arquivo": path.name,
                "plano": match.group("plan").upper() if match.group("plan") else NO_PLAN,
                "tarefa": match.group("task").upper(),
                "round": int(match.group("round") or 1),
                "recomendacao": find_verdict(lines, mask),
                "findings": parse_findings(lines, mask),
            }
        )
    return reports, ignored


def summarize(reports):
    tasks = {}
    for report in reports:
        tasks.setdefault((report["plano"], report["tarefa"]), []).append(report)
    rounds = {task: max(r["round"] for r in items) for task, items in tasks.items()}
    first = {}
    for task, items in tasks.items():
        candidates = [r for r in items if r["round"] == 1]
        first[task] = candidates[0]["recomendacao"] if candidates else None
    severity = {name: 0 for name in SEVERITIES}
    unknown = 0
    blocking_axis = {}
    for report in reports:
        for finding in report["findings"]:
            if finding["severidade"] in severity:
                severity[finding["severidade"]] += 1
            else:
                unknown += 1
            if finding["severidade"] == "Bloqueante":
                key = str(finding["eixo"]) if finding["eixo"] else "?"
                blocking_axis[key] = blocking_axis.get(key, 0) + 1
    task_count = len(tasks)
    return {
        "tarefas": task_count,
        "relatorios": len(reports),
        "rounds_por_tarefa": round(len(reports) / task_count, 2) if task_count else 0,
        "max_rounds": max(rounds.values()) if rounds else 0,
        "tarefas_3_rounds_ou_mais": sorted(label(k) for k, n in rounds.items() if n >= 3),
        "round1_bloqueado": sum(1 for v in first.values() if v == "Bloqueado"),
        "round1_sem_relatorio": sorted(label(k) for k, v in first.items() if v is None),
        "findings": dict(severity, **({"sem severidade": unknown} if unknown else {})),
        "bloqueantes_por_eixo": dict(sorted(blocking_axis.items())),
        "rounds": {label(k): n for k, n in sorted(rounds.items())},
    }


def label(key):
    plan, task = key
    return task if plan == NO_PLAN else "{} {}".format(plan, task)


def median(values):
    ordered = sorted(values)
    if not ordered:
        return 0
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return round((ordered[middle - 1] + ordered[middle]) / 2)


def run_git(root, args):
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "-c", "core.quotepath=off"] + args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError:
        return None
    return completed.stdout if completed.returncode == 0 else None


def minutes(start, end):
    return round((end - start).total_seconds() / 60)


def collect_timings(root):
    """Uma entrada por merge `Integra T-XX`, ou None sem git."""
    log = run_git(root, ["log", "--merges", "--first-parent", "HEAD",
                         "--format=%H%x1f%P%x1f%cI%x1f%s"])
    if log is None:
        return None
    timings = []
    for line in log.splitlines():
        parts = line.split("\x1f")
        if len(parts) < 4:
            continue
        sha, parents, merged_at, subject = parts
        match = INTEGRATION.match(subject)
        parents = parents.split()
        if not match or len(parents) < 2:
            continue
        base, branch = parents[0], parents[1]
        branch_log = run_git(root, ["log", "--reverse", "--name-only",
                                    "--format=%x1e%cI", "{}..{}".format(base, branch)])
        fork = run_git(root, ["merge-base", base, branch])
        fork_at = run_git(root, ["log", "-1", "--format=%cI", (fork or "").strip()]) if fork else None
        if not branch_log or not fork_at:
            continue
        records = [r for r in branch_log.split("\x1e") if r.strip()]
        first_commit = datetime.fromisoformat(records[0].splitlines()[0].strip())
        plans = set()
        for record in records:
            for name in record.splitlines()[1:]:
                found = PLAN_FILE.search(name.strip())
                if found:
                    plans.add(found.group("plan").upper())
        merged = datetime.fromisoformat(merged_at)
        timings.append(
            {
                "tarefa": match.group("task").upper(),
                "plano": sorted(plans)[0] if len(plans) == 1 else "?",
                "merge": sha[:7],
                "commits": len(records),
                "implementacao_min": minutes(datetime.fromisoformat(fork_at.strip()), first_commit),
                "review_min": minutes(first_commit, merged),
            }
        )
    timings.reverse()
    return timings


def build_report(root):
    reports, ignored = collect_reports(root)
    plans = {}
    for report in reports:
        plans.setdefault(report["plano"], []).append(report)
    timings = collect_timings(root)
    result = {
        "total": summarize(reports),
        "planos": {plan: summarize(items) for plan, items in sorted(plans.items())},
        "ignorados": ignored,
        "git": timings is not None,
        "tempos": timings or [],
    }
    if timings:
        implementation = [t["implementacao_min"] for t in timings]
        review = [t["review_min"] for t in timings]
        result["tempo_total"] = {
            "implementacao_min": sum(implementation),
            "review_min": sum(review),
            "implementacao_mediana_min": median(implementation),
            "review_mediana_min": median(review),
        }
    return result


def render_summary(name, data):
    severity = data["findings"]
    axis = ", ".join("eixo {}: {}".format(k, v) for k, v in data["bloqueantes_por_eixo"].items())
    return [
        "| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            name,
            data["tarefas"],
            data["relatorios"],
            data["rounds_por_tarefa"],
            data["round1_bloqueado"],
            len(data["tarefas_3_rounds_ou_mais"]),
            data["max_rounds"],
            severity.get("Bloqueante", 0),
            severity.get("Importante", 0),
            severity.get("Sugestão", 0),
        ),
    ], axis


def render_markdown(report):
    out = ["# Estatísticas de review", ""]
    out.append("| Grupo | Tarefas | Relatórios | Rounds/tarefa | Round 1 bloqueado | 3+ rounds | Máx. rounds | Bloqueante | Importante | Sugestão |")
    out.append("|---|---|---|---|---|---|---|---|---|---|")
    axes = []
    for name, data in list(report["planos"].items()) + [("Total", report["total"])]:
        rows, axis = render_summary(name, data)
        out.extend(rows)
        axes.append((name, axis, data["tarefas_3_rounds_ou_mais"]))
    out.append("")
    out.append("## Bloqueantes por eixo e tarefas com 3+ rounds")
    out.append("")
    for name, axis, many in axes:
        out.append("- **{}:** {} — 3+ rounds: {}".format(name, axis or "nenhum", ", ".join(many) or "nenhuma"))
    out.append("")
    if report["ignorados"]:
        out.append("Relatórios fora da convenção de nome, ignorados: {}".format(", ".join(report["ignorados"])))
        out.append("")
    if not report["git"]:
        out.append("Sem git: o tempo de implementação e de review não foi medido.")
        out.append("")
        return "\n".join(out) + "\n"
    out.append("## Tempo por integração (relógio, com pausas)")
    out.append("")
    out.append("| Plano | Tarefa | Merge | Commits | Implementação (min) | Review (min) |")
    out.append("|---|---|---|---|---|---|")
    for item in report["tempos"]:
        out.append("| {plano} | {tarefa} | {merge} | {commits} | {implementacao_min} | {review_min} |".format(**item))
    if report["tempos"]:
        total = report["tempo_total"]
        out.append("| Total | | | | {} | {} |".format(total["implementacao_min"], total["review_min"]))
        out.append("| Mediana | | | | {} | {} |".format(
            total["implementacao_mediana_min"], total["review_mediana_min"]))
        out.append("")
        out.append("O total inclui pausas longas (noite, fim de semana); a mediana não se deixa levar por elas.")
    else:
        out.append("| — | nenhum merge `Integra T-XX` | | | | |")
    out.append("")
    return "\n".join(out) + "\n"


def main(argv=None):
    enable_utf8_output()
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Mede rounds, findings e tempo das reviews de um projeto."
    )
    parser.add_argument("--root", default=".", help="raiz do projeto consumidor")
    parser.add_argument("--json", action="store_true", help="saida estruturada")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        return fail_usage(SCRIPT, "raiz nao encontrada: {}".format(args.root))

    report = build_report(root)
    if args.json:
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write(render_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
