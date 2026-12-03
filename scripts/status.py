#!/usr/bin/env python3
"""Estado do pipeline SDD Leanwork, lido dos artefatos em `docs/`.

Substitui por leitura deterministica o que `/leanwork-next` reconstruia lendo
cada arquivo: artefatos presentes, tarefas por status, tarefa `Em andamento`,
tarefa `Bloqueado` e o motivo, `Concluído` sem review, review `Bloqueado` sem
round seguinte, status fora do vocabulario e a proxima tarefa elegivel. O modelo
so interpreta a saida e escolhe a sugestao.

E relatorio, nao gate: sai com 0 sempre que consegue ler, mesmo com pendencias.

Reconciliacao com o git: o `Status` declarado e cruzado com os commits que citam
a tarefa no trailer `Refs:`. `Concluído` sem commit e estado sem lastro;
`Pendente` com commit e `Status` esquecido ou trabalho numa branch `task/*`.
Como `T-XX` recomeca a cada plano, so conta o commit que tambem muda o arquivo do
plano em analise. Sem git, ou plano sem historico, o campo `reconciliacao` diz
por que nao reconciliou.

Relatorio de review: `REVIEW-PLAN-XXX-T-XX-...` vale so para a tarefa daquele
plano. No formato anterior, sem o plano no nome (`REVIEW-T-XX-...`), o review de
`T-04` vale para toda `T-04` - o limite que a leitura manual tinha.

Uso:
    python scripts/status.py [--root DIR] [--json]

Exit: 0 leu os artefatos, 2 erro de uso.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from check_commit import extract_refs
from _common import (
    STATUS_VOCAB,
    UsageError,
    enable_utf8_output,
    fail_usage,
    fence_mask,
    find_recommendation,
    is_quick_track,
    load_document,
    parse_review_name,
    plan_key,
    review_for,
    parse_tasks,
    read_lines,
    unwrap_envelope,
)

SCRIPT = "status"

ADR_DEFINITION = re.compile(r"^\s*#{1,6}\s*\**(ADR-\d{2,})\**", re.MULTILINE)


def files(root, relative, pattern):
    directory = root / relative
    if not directory.is_dir():
        return []
    return sorted(p for p in directory.glob(pattern) if p.is_file())


def read_text(path):
    return "\n".join(unwrap_envelope(read_lines(path)))


def collect_artifacts(root):
    architecture = files(root, "docs/architecture", "proposta-arquitetural.md")
    adr_files = files(root, "docs/architecture/adrs", "*.md")
    adrs = set()
    for path in architecture + adr_files:
        adrs.update(ADR_DEFINITION.findall(read_text(path)))
    return {
        "arquitetura": bool(architecture),
        "adrs": sorted(adrs),
        "prds": [p.name for p in files(root, "docs/prds", "PRD-*.md")],
        "spec_ui": [p.name for p in files(root, "docs/prototype", "SPEC-UI-*.md")],
        "planos": [p.name for p in files(root, "docs/plans", "PLAN-*.md")],
        "reviews": [p.name for p in files(root, "docs/reviews", "REVIEW-*.md")],
        "claude_md": (root / "CLAUDE.md").is_file(),
    }


def collect_reviews(root):
    """Ultimo relatorio de cada tarefa, por round e depois por data.

    A chave e (plano, tarefa); o plano e None no formato sem plano no nome."""
    latest = {}
    unnamed = []
    for path in files(root, "docs/reviews", "REVIEW-*.md"):
        parsed = parse_review_name(path)
        if parsed is None:
            unnamed.append(path.name)
            continue
        task_id, date, round_number, plan = parsed
        lines = unwrap_envelope(read_lines(path))
        recommendation, _ = find_recommendation(lines, fence_mask(lines))
        entry = {
            "arquivo": path.name,
            "data": date,
            "round": round_number,
            "recomendacao": recommendation,
        }
        key = (plan, task_id)
        current = latest.get(key)
        if current is None or (round_number, date) > (current["round"], current["data"]):
            latest[key] = entry
    return latest, unnamed


def git_history(root):
    """Commits de todas as branches, com os `Refs:` e os arquivos de cada um.

    Devolve `{"commits": [(sha, refs, arquivos)], "na_base": {sha}}`, ou None
    sem git. `na_base` sao os commits alcancaveis de HEAD: o que fica fora dele
    vive numa branch de tarefa ainda nao integrada.
    """

    def run(args):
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

    log = run(["log", "--branches", "HEAD", "--relative", "--name-only",
               "--format=%x1e%h%x1f%B%x1f"])
    reachable = run(["log", "HEAD", "--format=%h"])
    if log is None or reachable is None:
        return None
    commits = []
    for record in log.split("\x1e"):
        parts = record.split("\x1f")
        if len(parts) < 3:
            continue
        sha, body, listing = parts[0].strip(), parts[1], parts[2]
        changed = {line.strip() for line in listing.splitlines() if line.strip()}
        commits.append((sha, set(extract_refs(body) or []), changed))
    return {"commits": commits, "na_base": set(reachable.split())}


def reconcile(path, tasks_status, history):
    """Cruza o `Status` declarado com os commits que citam a tarefa.

    A numeracao de T-XX recomeca a cada plano, entao o trailer sozinho nao diz
    de qual plano e o commit. Um commit so conta para este plano se, nele, o
    proprio arquivo do plano mudou - o que o `/leanwork-execute` ja faz ao
    commitar o `Status` junto com a tarefa.
    """
    empty = {"reconciliacao": "ok", "concluidas_sem_commit": [], "commit_sem_conclusao": []}
    if history is None:
        empty["reconciliacao"] = "indisponivel"
        return empty
    plan_file = "docs/plans/" + path.name
    own = [c for c in history["commits"] if plan_file in c[2]]
    if not own:
        empty["reconciliacao"] = "plano_sem_historico"
        return empty

    by_task = {}
    for sha, refs, _ in own:
        for ref in refs:
            if ref.startswith("T-"):
                by_task.setdefault(ref, []).append(sha)

    for task_id, value in tasks_status.items():
        shas = by_task.get(task_id, [])
        if value == "Concluído" and not shas:
            empty["concluidas_sem_commit"].append(task_id)
        elif value == "Pendente" and shas:
            empty["commit_sem_conclusao"].append({
                "id": task_id,
                "commits": sorted(shas),
                "em_branch": any(s not in history["na_base"] for s in shas),
            })
    return empty


def summarize_plan(path, reviews, history=None):
    lines, mask = load_document(path)
    tasks = parse_tasks(lines, mask)
    status = {task.id: (task.field("Status") or "").strip() for task in tasks}

    counts = {value: 0 for value in STATUS_VOCAB}
    in_progress, blocked, invalid = [], [], []
    done_without_review, open_blocking_reviews = [], []
    next_task = None

    for task in tasks:
        value = status[task.id]
        if value in counts:
            counts[value] += 1
        else:
            invalid.append({"id": task.id, "status": value})

        review = review_for(reviews, plan_key(path), task.id)
        if value == "Em andamento":
            in_progress.append(task.id)
        elif value == "Bloqueado":
            blocked.append({"id": task.id, "bloqueio": task.block_reason()})
        elif value == "Concluído" and review is None:
            done_without_review.append(task.id)

        if review is not None and review["recomendacao"] == "Bloqueado":
            open_blocking_reviews.append(
                {"id": task.id, "review": review["arquivo"], "status": value}
            )

        if (
            next_task is None
            and value == "Pendente"
            and all(status.get(dep) == "Concluído" for dep in task.dependencies())
        ):
            next_task = {"id": task.id, "titulo": task.title.strip()}

    reconciled = reconcile(path, status, history)
    return {
        "arquivo": path.name,
        "reconciliacao": reconciled["reconciliacao"],
        "concluidas_sem_commit": reconciled["concluidas_sem_commit"],
        "commit_sem_conclusao": reconciled["commit_sem_conclusao"],
        "trilha_rapida": is_quick_track(lines, mask),
        "tarefas": len(tasks),
        "por_status": counts,
        "em_andamento": in_progress,
        "bloqueadas": blocked,
        "concluidas_sem_review": done_without_review,
        "reviews_bloqueados_abertos": open_blocking_reviews,
        "status_fora_do_vocabulario": invalid,
        "proxima": next_task,
    }


def build_report(root):
    reviews, unnamed = collect_reviews(root)
    history = git_history(root)
    return {
        "raiz": str(root),
        "artefatos": collect_artifacts(root),
        "planos": [
            summarize_plan(p, reviews, history)
            for p in files(root, "docs/plans", "PLAN-*.md")
        ],
        "reviews_fora_da_convencao": unnamed,
    }


def yes(flag):
    return "sim" if flag else "não"


def render_markdown(report):
    art = report["artefatos"]
    out = [
        "# Estado do pipeline",
        "",
        "| Artefato | Estado |",
        "|---|---|",
        "| Arquitetura | {}{} |".format(
            yes(art["arquitetura"]),
            " — {}".format(", ".join(art["adrs"])) if art["adrs"] else "",
        ),
        "| PRDs | {} |".format(", ".join(art["prds"]) or "nenhum"),
        "| SPEC-UI | {} |".format(", ".join(art["spec_ui"]) or "nenhuma"),
        "| Planos | {} |".format(", ".join(art["planos"]) or "nenhum"),
        "| Reviews | {} |".format(len(art["reviews"])),
        "| CLAUDE.md | {} |".format(yes(art["claude_md"])),
    ]

    for plan in report["planos"]:
        counts = plan["por_status"]
        out += [
            "",
            "## {}{}".format(plan["arquivo"], " (trilha rápida)" if plan["trilha_rapida"] else ""),
            "",
            "Tarefas: {} — {}".format(
                plan["tarefas"],
                " · ".join("{} {}".format(counts[v], v) for v in STATUS_VOCAB),
            ),
            "",
        ]
        items = []
        if plan["reviews_bloqueados_abertos"]:
            items.append("- Review bloqueado sem round seguinte: " + ", ".join(
                "{} ({}, status {})".format(r["id"], r["review"], r["status"])
                for r in plan["reviews_bloqueados_abertos"]
            ))
        if plan["bloqueadas"]:
            items.append("- Bloqueado: " + "; ".join(
                "{} — {}".format(b["id"], b["bloqueio"] or "SEM MOTIVO REGISTRADO")
                for b in plan["bloqueadas"]
            ))
        if plan["concluidas_sem_review"]:
            items.append("- Concluído sem review: " + ", ".join(plan["concluidas_sem_review"]))
        if plan["concluidas_sem_commit"]:
            items.append("- Concluído sem nenhum commit `Refs:` (estado sem lastro): "
                         + ", ".join(plan["concluidas_sem_commit"]))
        if plan["commit_sem_conclusao"]:
            items.append("- Pendente com commit `Refs:`: " + "; ".join(
                "{} ({}{})".format(c["id"], ", ".join(c["commits"]),
                                   ", em branch de tarefa" if c["em_branch"] else "")
                for c in plan["commit_sem_conclusao"]
            ))
        if plan["reconciliacao"] != "ok":
            items.append("- Reconciliação com o git não feita: " + plan["reconciliacao"])
        if plan["em_andamento"]:
            items.append("- Em andamento: " + ", ".join(plan["em_andamento"]))
        if plan["status_fora_do_vocabulario"]:
            items.append("- Status fora do vocabulário: " + ", ".join(
                "{} ('{}')".format(i["id"], i["status"]) for i in plan["status_fora_do_vocabulario"]
            ))
        nxt = plan["proxima"]
        items.append(
            "- Próxima elegível: {}".format(
                "{} — {}".format(nxt["id"], nxt["titulo"]) if nxt else "nenhuma"
            )
        )
        out += items

    if report["reviews_fora_da_convencao"]:
        out += [
            "",
            "Reviews com nome fora da convenção `REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD[-roundN].md`: "
            + ", ".join(report["reviews_fora_da_convencao"]),
        ]
    return "\n".join(out) + "\n"


def main(argv=None):
    enable_utf8_output()
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Relata o estado do pipeline SDD a partir de docs/."
    )
    parser.add_argument("--root", default=".", help="raiz do projeto consumidor")
    parser.add_argument("--json", action="store_true", help="saida estruturada")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        return fail_usage(SCRIPT, "raiz nao encontrada: {}".format(args.root))

    try:
        report = build_report(root)
    except UsageError as exc:
        return fail_usage(SCRIPT, str(exc))

    if args.json:
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write(render_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
