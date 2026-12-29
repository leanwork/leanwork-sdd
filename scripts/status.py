#!/usr/bin/env python3
"""Estado do pipeline SDD Leanwork, lido dos artefatos em `docs/`.

Substitui por leitura deterministica o que `/leanwork-next` reconstruia lendo
cada arquivo: artefatos presentes, tarefas por status, tarefa `Em andamento`,
tarefa `Bloqueado` e o motivo, `Concluído` sem review, review `Bloqueado` sem
round seguinte nem Fechamento completo, status fora do vocabulario e a proxima tarefa elegivel. O modelo
so interpreta a saida e escolhe a sugestao.

E relatorio, nao gate: sai com 0 sempre que consegue ler, mesmo com pendencias.

Plano encerrado - toda tarefa `Concluído`, revisada e sem pendencia - sai numa
linha so; `--todos` traz o detalhe dele tambem. Reviews arquivadas em
`docs/reviews/archive/` contam como as outras.

Item `- [ ]` das secoes de validacao humana, testes transversais e questoes em
aberto de um plano encerrado sai em `pendencias_abertas`: as tarefas acabaram,
aquilo nao.

Plano com `**Urgência:** sim` fica em `urgencias_abertas` ate a tarefa estar
concluida, revisada e sem finding a corrigir.

Limite conhecido: relatorio no nome antigo (`REVIEW-T-XX-...`) e sem o plano no
cabecalho vale para toda tarefa com aquele numero.

Uso:
    python scripts/status.py [--root DIR] [--json] [--todos]

Exit: 0 leu os artefatos, 2 erro de uso.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from _common import (
    STATUS_VOCAB,
    UsageError,
    enable_utf8_output,
    fail_usage,
    fence_mask,
    find_recommendation,
    is_quick_track,
    is_urgent,
    load_document,
    parse_review_name,
    parse_tasks,
    plain,
    plan_header,
    plan_number,
    plan_type,
    read_lines,
    review_plan_number,
    revoked_ids,
    unwrap_envelope,
)
from validate_review import pending_fixes, review_closed

SCRIPT = "status"

OPEN_ITEM = re.compile(r"^\s*[-*]\s+\[ \]\s+(.*)$")
PENDING_SECTIONS = ("validacao humana", "testes transversais", "questoes em aberto")
ADR_DEFINITION = re.compile(r"^\s*#{1,6}\s*[*~]*(ADR-\d{2,})", re.MULTILINE)


def files(root, relative, pattern):
    directory = root / relative
    if not directory.is_dir():
        return []
    return sorted(p for p in directory.glob(pattern) if p.is_file())


def read_text(path):
    return "\n".join(unwrap_envelope(read_lines(path)))


def next_number(root):
    """Proximo `XXX` livre entre PRDs e planos, que dividem a numeracao."""
    used = [0]
    for path in files(root, "docs/prds", "PRD-*.md") + files(root, "docs/plans", "PLAN-*.md"):
        found = re.match(r"(?:PRD|PLAN)-(\d+)", path.name)
        if found:
            used.append(int(found.group(1)))
    return "{:03d}".format(max(used) + 1)


def collect_artifacts(root):
    architecture = files(root, "docs/architecture", "proposta-arquitetural.md")
    adr_files = files(root, "docs/architecture/adrs", "*.md")
    adrs, revoked = set(), {}
    for path in architecture + adr_files:
        text = read_text(path)
        adrs.update(ADR_DEFINITION.findall(text))
        revoked.update(revoked_ids(text))
    return {
        "arquitetura": bool(architecture),
        "adrs": sorted(adrs - set(revoked)),
        "adrs_revogados": revoked,
        "prds": [p.name for p in files(root, "docs/prds", "PRD-*.md")],
        "spec_ui": [p.name for p in files(root, "docs/prototype", "SPEC-UI-*.md")],
        "planos": [p.name for p in files(root, "docs/plans", "PLAN-*.md")],
        "reviews": len(review_files(root)),
        "claude_md": (root / "CLAUDE.md").is_file(),
        "review_md": (root / "REVIEW.md").is_file(),
    }


def review_files(root):
    return files(root, "docs/reviews", "REVIEW-*.md") + files(
        root, "docs/reviews/archive", "REVIEW-*.md"
    )


def collect_reviews(root):
    """Ultimo relatorio de cada (plano, tarefa), por round e depois por data.

    A numeracao `T-XX` recomeca a cada plano; o plano vem do nome do arquivo ou,
    no nome antigo, do cabecalho do relatorio, e relatorio sem nenhum dos dois fica sob a chave (None, tarefa).
    """
    latest = {}
    unnamed = []
    for path in review_files(root):
        parsed = parse_review_name(path)
        if parsed is None:
            unnamed.append(path.name)
            continue
        name_plan, task_id, date, round_number = parsed
        lines = unwrap_envelope(read_lines(path))
        mask = fence_mask(lines)
        recommendation, _ = find_recommendation(lines, mask)
        entry = {
            "arquivo": path.name,
            "data": date,
            "round": round_number,
            "recomendacao": recommendation,
            "fechado": recommendation == "Bloqueado" and review_closed(lines, mask),
            "correcoes": [] if recommendation == "Bloqueado" else pending_fixes(lines, mask),
        }
        key = (name_plan or review_plan_number(lines), task_id)
        current = latest.get(key)
        if current is None or (round_number, date) > (current["round"], current["data"]):
            latest[key] = entry
    return latest, unnamed


def review_of(reviews, plan, task_id):
    """O relatorio da tarefa daquele plano; sem plano no cabecalho, o generico."""
    return reviews.get((plan, task_id)) or reviews.get((None, task_id))


def open_items(lines, mask):
    """Itens `- [ ]` das secoes que dependem de gente, com o que bloqueiam."""
    items, inside = [], False
    for index, line in enumerate(lines):
        if mask[index]:
            continue
        if re.match(r"^##\s", line):
            inside = any(word in plain(line) for word in PENDING_SECTIONS)
            continue
        found = OPEN_ITEM.match(line) if inside else None
        if found:
            text = re.sub(r"[*`]", "", found.group(1)).strip()
            blocks = re.search(r"bloqueia:\s*([^—|]+)", text, re.IGNORECASE)
            short = text if len(text) <= 140 else text[:139].rstrip() + "…"
            items.append({"item": short, "bloqueia": blocks.group(1).strip() if blocks else None})
    return items


def summarize_plan(path, reviews):
    lines, mask = load_document(path)
    tasks = parse_tasks(lines, mask)
    status = {task.id: (task.field("Status") or "").strip() for task in tasks}

    counts = {value: 0 for value in STATUS_VOCAB}
    in_progress, blocked, invalid = [], [], []
    done_without_review, open_blocking_reviews, open_fixes = [], [], []
    next_task = None

    for task in tasks:
        value = status[task.id]
        if value in counts:
            counts[value] += 1
        else:
            invalid.append({"id": task.id, "status": value})

        review = review_of(reviews, plan_number(path), task.id)
        if value == "Em andamento":
            in_progress.append(task.id)
        elif value == "Bloqueado":
            blocked.append({"id": task.id, "bloqueio": task.block_reason()})
        elif value == "Concluído" and review is None:
            done_without_review.append(task.id)

        if review is not None and review["recomendacao"] == "Bloqueado" and not review["fechado"]:
            open_blocking_reviews.append(
                {"id": task.id, "review": review["arquivo"], "status": value}
            )

        if review is not None and review["correcoes"]:
            open_fixes.append(
                {"id": task.id, "review": review["arquivo"], "findings": review["correcoes"]}
            )

        if (
            next_task is None
            and value == "Pendente"
            and all(status.get(dep) == "Concluído" for dep in task.dependencies())
        ):
            next_task = {"id": task.id, "titulo": task.title.strip()}

    settled = not (
        done_without_review or open_blocking_reviews or open_fixes or invalid
    ) and counts["Concluído"] == len(tasks) > 0
    return {
        "arquivo": path.name,
        "encerrado": settled,
        "pendencias": open_items(lines, mask),
        "urgente": is_urgent(plan_header(lines, mask)),
        "tipo": plan_type(lines, mask),
        "trilha_rapida": is_quick_track(lines, mask),
        "tarefas": len(tasks),
        "por_status": counts,
        "em_andamento": in_progress,
        "bloqueadas": blocked,
        "concluidas_sem_review": done_without_review,
        "reviews_bloqueados_abertos": open_blocking_reviews,
        "correcoes_abertas": open_fixes,
        "status_fora_do_vocabulario": invalid,
        "proxima": next_task,
    }


def build_report(root, everything=False):
    reviews, unnamed = collect_reviews(root)
    plans = [summarize_plan(p, reviews) for p in files(root, "docs/plans", "PLAN-*.md")]
    return {
        "raiz": str(root),
        "artefatos": collect_artifacts(root),
        "proximo_numero": next_number(root),
        "planos": [p for p in plans if everything or not p["encerrado"]],
        "planos_encerrados": [
            {"arquivo": p["arquivo"], "tipo": p["tipo"], "tarefas": p["tarefas"]}
            for p in plans if p["encerrado"]
        ],
        "pendencias_abertas": [
            {"arquivo": p["arquivo"], "itens": p["pendencias"]}
            for p in plans if p["encerrado"] and p["pendencias"]
        ],
        "urgencias_abertas": [
            p["arquivo"] for p in plans if p["urgente"] and not p["encerrado"]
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
        "| Próximo número livre | {} |".format(report["proximo_numero"]),
        "| Reviews | {} |".format(art["reviews"]),
        "| CLAUDE.md | {} |".format(yes(art["claude_md"])),
        "| REVIEW.md | {} |".format(yes(art["review_md"])),
    ]

    if report["urgencias_abertas"]:
        out += ["", "**Urgência em aberto (falta review ou correção):** "
                + ", ".join(report["urgencias_abertas"])]
    if report["planos_encerrados"]:
        out += ["", "**Encerrados:** " + ", ".join(
            "{} ({} tarefa{})".format(p["arquivo"], p["tarefas"], "" if p["tarefas"] == 1 else "s")
            for p in report["planos_encerrados"]
        )]

    if report["pendencias_abertas"]:
        out += ["", "**Encerrados com pendência fora das tarefas:**", ""]
        for plan in report["pendencias_abertas"]:
            out += ["- {}: {}{}".format(
                plan["arquivo"], i["item"],
                " **(bloqueia: {})**".format(i["bloqueia"]) if i["bloqueia"] else "",
            ) for i in plan["itens"]]

    for plan in report["planos"]:
        counts = plan["por_status"]
        out += [
            "",
            "## {}{}".format(
                plan["arquivo"],
                " ({})".format(plan["tipo"]) if plan["tipo"]
                else " (trilha rápida)" if plan["trilha_rapida"] else "",
            ),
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
        if plan["correcoes_abertas"]:
            items.append("- Correção pendente antes de integrar: " + ", ".join(
                "{} ({}: {})".format(r["id"], r["review"], ", ".join(r["findings"]))
                for r in plan["correcoes_abertas"]
            ))
        if plan["bloqueadas"]:
            items.append("- Bloqueado: " + "; ".join(
                "{} — {}".format(b["id"], b["bloqueio"] or "SEM MOTIVO REGISTRADO")
                for b in plan["bloqueadas"]
            ))
        if plan["concluidas_sem_review"]:
            items.append("- Concluído sem review: " + ", ".join(plan["concluidas_sem_review"]))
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
    parser.add_argument("--todos", action="store_true",
                        help="detalha tambem os planos encerrados")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        return fail_usage(SCRIPT, "raiz nao encontrada: {}".format(args.root))

    try:
        report = build_report(root, args.todos)
    except UsageError as exc:
        return fail_usage(SCRIPT, str(exc))

    if args.json:
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write(render_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
