#!/usr/bin/env python3
"""Matriz de rastreabilidade ADR <-> RN <-> CA <-> UI <-> T <-> R do pipeline SDD.

Monta por leitura deterministica a matriz e as lacunas que `/leanwork-trace`
montava a mao. O modelo so interpreta: decide o que a lacuna significa e o que
fazer com ela.

Uma linha por `CA-XX` definido (no PRD, ou no proprio plano na trilha rapida):
as `RN-XX` citadas nos passos do cenario, os `ADR-XX` da regra e das tarefas,
as telas, as tarefas que o validam, o ultimo review de cada tarefa e - com git -
os commits cujo trailer `Refs:` cita a tarefa.

Lacunas mecanicas reportadas:
    rn_sem_cenario, ca_sem_tarefa, tarefa_sem_rastro, adr_citado_inexistente,
    adr_nunca_citado, concluida_sem_review, review_bloqueado_aberto,
    status_fora_do_vocabulario, bloqueio_sem_motivo, tarefa_cita_revogado (tarefa
    aberta sobre RN, CA ou ADR que deixou de valer) e, com SPEC-UI,
    tela_sem_tarefa e estado_sem_tarefa.

Ficam para o modelo, porque pedem julgamento: CA de interface sem tela, tela sem
respaldo no PRD e lacunas abertas da secao 8 da SPEC-UI.

`T`, `CA` e `RN` recomecam a cada plano ou PRD. Um PRD pode ter varios planos:
cada plano e pareado com o PRD do cabecalho (na falta, o que ele cita ou o de
mesmo numero). Tarefa cita regra de outro PRD como `PRD-003/RN-82`. Os grupos,
havendo mais de um, saem com os IDs qualificados (`002:CA-01`). O commit diz o plano pelo trailer
`Refs: PLAN-002/T-04`; sem o prefixo, vale o plano que o commit alterou, o que
tem naquela tarefa os `CA`/`RN` do trailer ou o unico que tem a tarefa, e o que sobrar e reportado como commit ambiguo.

Sem SPEC-UI, as colunas de UI somem e nao geram lacuna. Sem git, a coluna de
commits some com aviso.

Uso:
    python scripts/trace.py [--root DIR] [--prd ARQUIVO] [--json] [--mermaid]
    python scripts/trace.py --file CAMINHO[:LINHA]   # do codigo para os documentos
    python scripts/trace.py --impact ALVO            # o que uma mudanca alcanca

`--impact` recebe um arquivo, `RN-XX`, `CA-XX`, `ADR-XX` ou `PRD-XXX/RN-XX` e
lista regras, cenarios, tarefas, telas, codigo e testes ligados a ele. So enxerga
o que esta ligado por ID, trailer `Refs:` ou nome de teste.

Exit: 0 leu os artefatos, 2 erro de uso. E relatorio, nao gate.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from _common import (
    STATUS_VOCAB,
    enable_utf8_output,
    fail_usage,
    is_quick_track,
    load_document,
    parse_tasks,
    plan_number,
    plan_prd,
    plan_type,
    read_lines,
    revoked_ids,
    unwrap_envelope,
)
from check_commit import REFERENCEABLE_ID, extract_refs
from check_tests import TEST_PATH
from status import collect_reviews, files, review_of
from validate_ids import (
    ADR_DEFINITION,
    CA_DEFINITION,
    RN_DEFINITION,
    SCREEN_WITH_STATES,
    UI_DEFINITION,
)

SCRIPT = "trace"

RN_TOKEN = re.compile(r"RN-\d{2,}")
CA_TOKEN = re.compile(r"CA-\d{2,}")
ADR_TOKEN = re.compile(r"ADR-\d{2,}")
UI_STATE_TOKEN = re.compile(r"(UI-\d{2,})\.([a-zA-Z][a-zA-Z0-9]*)")
DOC_NUMBER = re.compile(r"^(?:PRD|PLAN|SPEC-UI)-(\d+)")
PRD_REFERENCE = re.compile(r"PRD-(\d{3,})")
RECORD = "\x1e"
FIELD_SEP = "\x1f"


def text_of(paths):
    return "\n".join("\n".join(unwrap_envelope(read_lines(p))) for p in paths)


def scenarios(text):
    """{CA-XX: [RN-XX citadas nos passos do cenario]}."""
    result = {}
    matches = list(CA_DEFINITION.finditer(text))
    for position, match in enumerate(matches):
        end = matches[position + 1].start() if position + 1 < len(matches) else len(text)
        block = text[match.end():end]
        fence = block.find("```")
        if fence != -1:
            block = block[:fence]
        result[match.group(1)] = sorted(set(RN_TOKEN.findall(block)))
    return result


def rules(text):
    """{RN-XX: [ADR-XX citados na regra]}.

    A regra e o bullet inteiro: linha da definicao mais as linhas de
    continuacao indentadas, onde o `(ADR-XX)` costuma cair quando o texto quebra.
    """
    result = {}
    current = None
    for line in text.split("\n"):
        match = RN_DEFINITION.match(line)
        if match:
            current = match.group(1)
            result.setdefault(current, set()).update(ADR_TOKEN.findall(line))
            continue
        stripped = line.strip()
        continuation = (
            current is not None
            and stripped
            and line[:1].isspace()
            and not stripped.startswith(("-", "*", "#", "|", ">", "```"))
        )
        if continuation:
            result[current].update(ADR_TOKEN.findall(line))
        else:
            current = None
    return {rn: sorted(adrs) for rn, adrs in result.items()}


def screens(text):
    """{UI-XX: [estados]} a partir da SPEC-UI."""
    result = {screen: set() for screen in UI_DEFINITION.findall(text)}
    for screen, state in UI_STATE_TOKEN.findall(text):
        result.setdefault(screen, set()).add(state)
    return {screen: sorted(states) for screen, states in result.items()}


def ids_in(task, field, pattern):
    raw = task.field(field) or ""
    return sorted(set(pattern.findall(raw)))


QUALIFIED = re.compile(r"(?:PRD-(?P<prd>\d{3,})/)?(?P<id>(?:RN|CA)-\d{2,})")


def refs_in(task, field, own):
    """{(grupo, ID)} de RN ou CA; sem prefixo, o ID e do grupo do plano."""
    return {
        (match.group("prd") or own, match.group("id"))
        for match in QUALIFIED.finditer(task.field(field) or "")
    }


def owner_of(key, scopes, kind):
    """Grupo onde o ID nasce. ID sem prefixo que o PRD do plano nao tem, e que um
    unico outro PRD tem, e daquele (projeto com numeracao corrida entre PRDs)."""
    own, ident = key
    if ident in scopes.get(own, {}).get(kind, {}):
        return key
    holders = [k for k, entry in scopes.items() if ident in entry[kind]]
    return (holders[0], ident) if len(holders) == 1 else key


def screens_in(task):
    raw = task.field("Telas") or ""
    result = {}
    for match in SCREEN_WITH_STATES.finditer(raw):
        states = [s.strip() for s in (match.group("states") or "").split(",") if s.strip()]
        result.setdefault(match.group("screen"), set()).update(states)
    return result


def git(root, *args):
    """Saida do git, ou None sem git ou em erro."""
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "-c", "core.quotepath=off"] + list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError:
        return None
    return completed.stdout if completed.returncode == 0 else None


def resolve_plan(task_id, touched, task_plans, cited=()):
    """Plano de uma tarefa citada sem prefixo, ou None se ambiguo.

    `task_plans` e {T-XX: {plano: IDs que a tarefa cita}}.
    """
    candidates = set(task_plans.get(task_id, {}))
    changed = {
        plan_number(name) for name in touched if name.startswith("docs/plans/")
    } & candidates
    if len(changed) == 1:
        return changed.pop()
    if len(candidates) == 1:
        return next(iter(candidates))
    matching = [p for p in candidates if cited and set(cited) <= task_plans[task_id][p]]
    return matching[0] if len(matching) == 1 else None


def commit_refs(message, touched, task_plans):
    """([(plano, T-XX)], [outros IDs], [T-XX ambiguas]) do trailer de um commit."""
    tasks, others, ambiguous = [], [], []
    tokens = extract_refs(message) or []
    cited = [t for t in tokens if t.startswith(("CA-", "RN-"))]
    for token in tokens:
        match = REFERENCEABLE_ID.match(token)
        if not match:
            continue
        ref = match.group("id")
        if not ref.startswith("T-"):
            others.append(token)
            continue
        plan = match.group("plan") or resolve_plan(ref, touched, task_plans, cited)
        if plan is None and len(task_plans.get(ref, ())) > 1:
            ambiguous.append(ref)
        else:
            tasks.append((plan, ref))
    return tasks, others, ambiguous


def git_commits(root, task_plans):
    """({(plano, T-XX): [hash]}, [commits ambiguos], {hash: arquivos}), ou None."""
    log = git(root, "log", "--name-only", "--format=" + "%x1e%h%x1f%B%x1f")
    if log is None:
        return None
    result, ambiguous, changed = {}, [], {}
    for record in log.split(RECORD):
        parts = record.split(FIELD_SEP)
        if len(parts) < 3:
            continue
        sha, message, names = parts[0], parts[1], parts[2]
        touched = [n.strip() for n in names.split("\n") if n.strip()]
        tasks, _, unclear = commit_refs(message, touched, task_plans)
        for key in tasks:
            result.setdefault(key, []).append(sha.strip())
            changed[sha.strip()] = touched
        ambiguous += ["{} ({})".format(sha.strip(), task) for task in unclear]
    return result, ambiguous, changed


def doc_number(path):
    match = DOC_NUMBER.match(path.name)
    return match.group(1) if match else path.stem


def select(root, prd_arg):
    prds = files(root, "docs/prds", "PRD-*.md")
    plans = files(root, "docs/plans", "PLAN-*.md")
    if prd_arg is None:
        return prds, plans
    chosen = [p for p in prds if p.name == Path(prd_arg).name]
    if not chosen:
        raise ValueError("PRD nao encontrado em docs/prds: {}".format(prd_arg))
    number = doc_number(chosen[0])
    paired = [p for p in plans if paired_prd(p, [number]) == number]
    return chosen, paired


def paired_prd(plan, numbers):
    """Numero do PRD que o plano atende: o que ele cita, senao o de mesmo numero."""
    lines, mask = load_document(plan)
    declared = plan_prd(lines, mask)
    if declared in numbers:
        return declared
    if is_quick_track(lines, mask):
        return "plano-" + doc_number(plan)
    for cited in PRD_REFERENCE.findall("\n".join(lines)):
        if cited in numbers:
            return cited
    number = doc_number(plan)
    return number if number in numbers else "plano-" + number


def load_scopes(root, prds, plans, spec_paths):
    """{grupo: {ca, rn, ui, tasks, prd}} - cada grupo tem numeracao propria."""
    scopes = {}

    def scope(key):
        return scopes.setdefault(key, {"ca": {}, "rn": {}, "ui": {}, "tasks": [], "prd": None,
                                      "revoked": {}})

    for prd in prds:
        text = text_of([prd])
        entry = scope(doc_number(prd))
        entry["prd"] = prd.name
        entry["revoked"].update(revoked_ids(text))
        entry["ca"].update(scenarios(text))
        entry["rn"].update(rules(text))
    numbers = [doc_number(p) for p in prds]
    for plan in plans:
        lines, mask = load_document(plan)
        entry = scope(paired_prd(plan, numbers))
        if is_quick_track(lines, mask) and plan_prd(lines, mask) is None:
            entry["ca"].update(scenarios("\n".join(lines)))
        kind = plan_type(lines, mask)
        for task in parse_tasks(lines, mask):
            task.kind = kind
            entry["tasks"].append((doc_number(plan), task))
    for spec in spec_paths:
        number = doc_number(spec)
        if number not in scopes and len(numbers) == 1:
            number = numbers[0]
        scope(number)["ui"].update(screens(text_of([spec])))
    return scopes


def read_project(root, prd_arg):
    prds, plans = select(root, prd_arg)
    spec_paths = files(root, "docs/prototype", "SPEC-UI-*.md")
    scopes = load_scopes(root, prds, plans, spec_paths)
    task_plans = {}
    for entry in scopes.values():
        for plan, task in entry["tasks"]:
            task_plans.setdefault(task.id, {})[plan] = {
                ident for name in ("Implementa", "Valida") for _, ident in refs_in(task, name, None)
            }
    return prds, plans, spec_paths, scopes, task_plans


def build(root, prd_arg=None):
    prds, plans, spec_paths, scopes, task_plans = read_project(root, prd_arg)
    architecture = files(root, "docs/architecture", "proposta-arquitetural.md")
    architecture += files(root, "docs/architecture/adrs", "*.md")
    defined_adr = sorted(set(ADR_DEFINITION.findall(text_of(architecture))))
    has_ui = bool(spec_paths)

    reviews, _ = collect_reviews(root)
    found = git_commits(root, task_plans)
    commits = found[0] if found else None

    # Qualifica o ID so quando ha mais de um grupo com aquele tipo de ID.
    with_docs = [k for k, e in scopes.items() if e["ca"] or e["rn"]]

    def label(key, ident):
        return "{}:{}".format(key.replace("plano-", "P"), ident) if len(with_docs) > 1 else ident

    def task_label(plan, task):
        return task.id if len(plans) == 1 else "{}:{}".format(plan, task.id)

    gaps = {}

    def gap(kind, item):
        gaps.setdefault(kind, []).append(item)

    revoked_adr = revoked_ids(text_of(architecture))
    all_tasks = [(key, plan, task) for key, entry in scopes.items() for plan, task in entry["tasks"]]
    validated = {}
    for key, plan, task in all_tasks:
        for ref in refs_in(task, "Valida", key):
            validated.setdefault(owner_of(ref, scopes, "ca"), []).append((plan, task))

    rows, edges_rn = [], {}
    cited_adr = set(ADR_TOKEN.findall(text_of(prds)))
    for key in sorted(scopes):
        entry = scopes[key]
        for rn in sorted(entry["rn"]):
            edges_rn[label(key, rn)] = entry["rn"][rn]
            if rn not in entry["revoked"] and not any(rn in cited for cited in entry["ca"].values()):
                gap("rn_sem_cenario", label(key, rn))

        for ca in sorted(entry["ca"]):
            validating = validated.get((key, ca), [])
            rns = entry["ca"][ca]
            adrs = set()
            for rn in rns:
                adrs.update(entry["rn"].get(rn, []))
            ui = set()
            for _, task in validating:
                adrs.update(ids_in(task, "Decisões base", ADR_TOKEN))
                ui.update(screens_in(task))
            found_reviews = [(task, review_of(reviews, plan, task.id)) for plan, task in validating]
            row = {
                "ca": label(key, ca),
                "rn": [label(key, rn) for rn in rns],
                "adr": sorted(adrs),
                "t": [task_label(plan, task) for plan, task in validating],
                "r": ["{} ({})".format(r["arquivo"], r["recomendacao"]) for _, r in found_reviews if r],
            }
            if has_ui:
                row["ui"] = sorted(ui)
            if commits is not None:
                row["commits"] = sorted(
                    {sha for plan, task in validating for sha in commits.get((plan, task.id), [])}
                )
            rows.append(row)
            if not row["t"] and ca not in entry["revoked"]:
                gap("ca_sem_tarefa", row["ca"])

        covered = {}
        for plan, task in entry["tasks"]:
            name = task_label(plan, task)
            cited_adr.update(ids_in(task, "Decisões base", ADR_TOKEN))
            if (
                task.kind != "Manutenção"
                and not ids_in(task, "Implementa", RN_TOKEN)
                and not ids_in(task, "Valida", CA_TOKEN)
            ):
                gap("tarefa_sem_rastro", name)
            status = (task.field("Status") or "").strip()
            if status != "Concluído":
                for kind, field in (("rn", "Implementa"), ("ca", "Valida")):
                    for ref in sorted(refs_in(task, field, key)):
                        owner, ident = owner_of(ref, scopes, kind)
                        if ident in scopes.get(owner, {}).get("revoked", {}):
                            gap("tarefa_cita_revogado", "{} ({})".format(name, label(owner, ident)))
                for adr in ids_in(task, "Decisões base", ADR_TOKEN):
                    if adr in revoked_adr:
                        gap("tarefa_cita_revogado", "{} ({})".format(name, adr))
            review = review_of(reviews, plan, task.id)
            if status not in STATUS_VOCAB:
                gap("status_fora_do_vocabulario", "{} ('{}')".format(name, status))
            if status == "Bloqueado" and not task.block_reason():
                gap("bloqueio_sem_motivo", name)
            if status == "Concluído" and review is None:
                gap("concluida_sem_review", name)
            if review is not None and review["recomendacao"] == "Bloqueado" and not review["fechado"]:
                gap("review_bloqueado_aberto", "{} ({}{})".format(
                    name, review["arquivo"], ", tarefa marcada Concluído" if status == "Concluído" else ""
                ))
            for screen, states in screens_in(task).items():
                covered.setdefault(screen, set()).update(states)

        for screen, states in sorted(entry["ui"].items()):
            if screen not in covered:
                gap("tela_sem_tarefa", label(key, screen))
                continue
            for state in states:
                if state not in covered[screen]:
                    gap("estado_sem_tarefa", label(key, "{}.{}".format(screen, state)))

    if architecture:
        for adr in sorted(cited_adr - set(defined_adr)):
            gap("adr_citado_inexistente", adr)
        for adr in defined_adr:
            if adr not in cited_adr and adr not in revoked_adr:
                gap("adr_nunca_citado", adr)
    if found:
        for item in found[1]:
            gap("commit_ambiguo", item)

    warnings = []
    if commits is None:
        warnings.append("sem git no projeto: coluna de commits omitida")
    if not prds and not any(is_quick_track(*load_document(p)) for p in plans):
        warnings.append("nenhum PRD em docs/prds: RN e CA vem so de planos de trilha rapida")

    return {
        "prds": [p.name for p in prds],
        "planos": [p.name for p in plans],
        "spec_ui": has_ui,
        "git": commits is not None,
        "matriz": rows,
        "lacunas": gaps,
        "avisos": warnings,
        "_rules": edges_rn,
    }


def origin(root, target):
    """Do codigo para os documentos: commits que tocaram o arquivo (ou a linha)
    e o que o trailer de cada um liga a tarefa, cenario, regra e decisao."""
    path, line = target, None
    match = re.match(r"^(?P<path>.+):(?P<line>\d+)$", target)
    if match:
        path, line = match.group("path"), match.group("line")
    path = path.replace("\\", "/")

    if line:
        blame = git(root, "blame", "--porcelain", "-L", "{0},{0}".format(line), "--", path)
        shas = [blame.split()[0]] if blame else None
    else:
        log = git(root, "log", "--follow", "--format=%H", "--", path)
        shas = log.split() if log else None
    if not shas:
        raise ValueError("sem historico no git para {}".format(target))

    _, _, _, scopes, task_plans = read_project(root, None)
    rows = []
    for sha in shas:
        shown = git(root, "show", "--name-only", "--format=%h%x1f%s%x1f%B%x1f", sha)
        if shown is None:
            rows.append({"commit": sha[:7], "assunto": "(ainda sem commit)", "t": [], "ca": [],
                         "rn": [], "adr": [], "prd": []})
            continue
        short, subject, message, names = shown.split(FIELD_SEP, 3)
        touched = [n.strip() for n in names.split("\n") if n.strip()]
        tasks, others, unclear = commit_refs(message, touched, task_plans)
        ca = {i for i in others if "CA-" in i}
        rn = {i for i in others if "RN-" in i}
        adr = {i for i in others if i.startswith("ADR-")}
        prd, names_t = set(), ["{} (ambigua)".format(t) for t in unclear]
        for plan, task_id in tasks:
            names_t.append("PLAN-{}/{}".format(plan, task_id) if plan else task_id)
            for key, entry in scopes.items():
                for number, task in entry["tasks"]:
                    if number != plan or task.id != task_id:
                        continue
                    adr.update(ids_in(task, "Decisões base", ADR_TOKEN))
                    if entry["prd"]:
                        prd.add(entry["prd"])

                    def shown(owner, ident):
                        return ident if owner == key else "PRD-{}/{}".format(owner, ident)

                    found_ca = {owner_of(r, scopes, "ca") for r in refs_in(task, "Valida", key)}
                    found_rn = {owner_of(r, scopes, "rn") for r in refs_in(task, "Implementa", key)}
                    for owner, scenario in found_ca:
                        for rule in scopes.get(owner, {}).get("ca", {}).get(scenario, []):
                            found_rn.add(owner_of((owner, rule), scopes, "rn"))
                    for owner, rule in found_rn:
                        adr.update(scopes.get(owner, {}).get("rn", {}).get(rule, []))
                    for owner, _ in found_ca | found_rn:
                        if scopes.get(owner, {}).get("prd"):
                            prd.add(scopes[owner]["prd"])
                    ca.update(shown(*ref) for ref in found_ca)
                    rn.update(shown(*ref) for ref in found_rn)
        rows.append({"commit": short.strip(), "assunto": subject, "t": names_t,
                     "ca": sorted(ca), "rn": sorted(rn), "adr": sorted(adr), "prd": sorted(prd)})
    return rows


def render_origin(target, rows):
    columns = [("Commit", "commit"), ("Assunto", "assunto"), ("T", "t"), ("CA", "ca"),
               ("RN", "rn"), ("ADR", "adr"), ("PRD", "prd")]
    out = ["# Origem de {}".format(target), "", "| " + " | ".join(t for t, _ in columns) + " |",
           "|" + "---|" * len(columns)]
    for row in rows:
        cells = []
        for _, key in columns:
            value = row[key]
            cells.append((", ".join(value) if isinstance(value, list) else value) or "—")
        out.append("| " + " | ".join(cells) + " |")
    if not any(row["t"] for row in rows):
        out += ["", "> Sem rastro: nenhum commit deste trecho tem trailer `Refs:`."]
    return "\n".join(out) + "\n"


IMPACT_ID = re.compile(r"^(?:PRD-(?P<prd>\d{3,})/)?(?P<id>(?P<kind>RN|CA|ADR)-\d{2,})$")
RULE_IN_TEST = re.compile(r"(?<![A-Za-z])(RN|CA)[_-](\d{2,})(?!\d)")
IMPACT_LIMIT = (
    "Só aparece o que está ligado por ID, trailer Refs: ou nome de teste. Dado "
    "compartilhado, integração externa e chamada indireta não aparecem: ler o código."
)


def impact(root, target):
    """O que uma mudanca em `target` (arquivo ou ID) alcanca, pelos elos escritos."""
    _, _, _, scopes, task_plans = read_project(root, None)
    tasks = {(plan, task.id): (key, task)
             for key, entry in scopes.items() for plan, task in entry["tasks"]}
    found = git_commits(root, task_plans)
    commits, _, changed = found if found else ({}, [], {})
    match = IMPACT_ID.match(target)
    rn, ca, adr, hit = set(), set(), set(), set()

    def links(key):
        """(RN, CA) da tarefa, com as regras dos cenarios que ela valida."""
        scope, task = tasks[key]
        cas = {owner_of(r, scopes, "ca") for r in refs_in(task, "Valida", scope)}
        rns = {owner_of(r, scopes, "rn") for r in refs_in(task, "Implementa", scope)}
        for owner, ident in cas:
            for rule in scopes.get(owner, {}).get("ca", {}).get(ident, []):
                rns.add(owner_of((owner, rule), scopes, "rn"))
        return rns, cas

    if match:
        ident, kind = match.group("id"), match.group("kind")
        if kind == "ADR":
            adr.add(ident)
            rn = {(k, r) for k, e in scopes.items() for r, cited in e["rn"].items() if ident in cited}
        else:
            holders = [k for k, e in scopes.items() if ident in e[kind.lower()] or ident in e["revoked"]]
            if match.group("prd"):
                holders = [k for k in holders if k == match.group("prd")]
            if not holders:
                raise ValueError("{} nao existe nos PRDs nem nos planos curtos".format(target))
            if len(holders) > 1:
                raise ValueError("{} existe em mais de um documento: informe {}".format(
                    ident, " ou ".join("PRD-{}/{}".format(h, ident) for h in sorted(holders))))
            (rn if kind == "RN" else ca).add((holders[0], ident))
        for owner, entry in scopes.items():
            for scenario, cited in entry["ca"].items():
                if any(owner_of((owner, rule), scopes, "rn") in rn for rule in cited):
                    ca.add((owner, scenario))
        for key, (_, task) in tasks.items():
            task_rn, task_ca = links(key)
            direct = {owner_of(r, scopes, "rn") for r in refs_in(task, "Implementa", tasks[key][0])}
            if direct & rn or task_ca & ca or adr & set(ids_in(task, "Decisões base", ADR_TOKEN)):
                hit.add(key)
    else:
        path = target.replace("\\", "/")
        log = git(root, "log", "--follow", "--format=%h", "--", path)
        if not log:
            raise ValueError("'{}' nao e ID do pipeline nem arquivo com historico no git".format(target))
        shas = set(log.split())
        hit = {key for key, own in commits.items() if shas & set(own) and key in tasks}
        for key in hit:
            task_rn, task_ca = links(key)
            rn |= task_rn
            ca |= task_ca
            adr.update(ids_in(tasks[key][1], "Decisões base", ADR_TOKEN))
    for owner, rule in rn:
        adr.update(scopes.get(owner, {}).get("rn", {}).get(rule, []))

    touched = {name for key in hit for sha in commits.get(key, []) for name in changed.get(sha, [])}
    wanted = {}
    for owner, ident in rn | ca:
        wanted.setdefault(ident, set()).add(owner)
    sure, maybe = [], []
    tracked = (git(root, "ls-files") or "").split("\n")
    for name in tracked:
        if not TEST_PATH.search(name) or not (root / name).is_file():
            continue
        text = (root / name).read_text(encoding="utf-8", errors="replace")
        cited = {"{}-{}".format(*m) for m in RULE_IN_TEST.findall(text)} & set(wanted)
        if not cited:
            continue
        unique = any(
            sum(1 for e in scopes.values() if i in e[i[:2].lower()]) == 1 for i in cited
        )
        (sure if name in touched or unique else maybe).append(
            "{} ({})".format(name, ", ".join(sorted(cited)))
        )
    code = sorted(n for n in touched if not n.startswith("docs/") and not n.endswith(".md")
                  and not TEST_PATH.search(n) and (root / n).is_file())

    def shown(pairs):
        many = sum(1 for e in scopes.values() if e["ca"] or e["rn"]) > 1
        return sorted(
            "{}{}".format(("PRD-{}/".format(o) if o.isdigit() else o + "/") if many else "", i)
            + (" (revogada)" if i in scopes.get(o, {}).get("revoked", {}) else "")
            for o, i in pairs)

    return {
        "alvo": target,
        "rn": shown(rn),
        "ca": shown(ca),
        "adr": sorted(adr),
        "tarefas": ["PLAN-{}/{} ({})".format(p, t, (tasks[(p, t)][1].field("Status") or "?").strip())
                    for p, t in sorted(hit)],
        "telas": sorted({s for key in hit for s in screens_in(tasks[key][1])}),
        "codigo": code,
        "testes": sorted(sure),
        "testes_a_conferir": sorted(maybe),
        "limite": IMPACT_LIMIT if found else IMPACT_LIMIT + " Sem git: código, commits e testes omitidos.",
    }


def render_impact(report):
    out = ["# Impacto de {}".format(report["alvo"]), ""]
    for title, key in (
        ("Regras", "rn"), ("Cenários", "ca"), ("Decisões", "adr"), ("Tarefas", "tarefas"),
        ("Telas", "telas"), ("Código", "codigo"), ("Testes", "testes"),
        ("Testes a conferir (o ID existe em mais de um PRD)", "testes_a_conferir"),
    ):
        items = report[key]
        if key in ("codigo", "testes", "testes_a_conferir") and items:
            out += ["", "**{}:** {}".format(title, len(items))] + ["- " + item for item in items] + [""]
        else:
            out.append("**{}:** {}  ".format(title, ", ".join(items) or "—"))
    return "\n".join(out) + "\n> " + report["limite"] + "\n"


GAP_LABELS = (
    ("rn_sem_cenario", "RN sem cenário"),
    ("ca_sem_tarefa", "CA sem tarefa"),
    ("tarefa_sem_rastro", "Tarefa sem Implementa nem Valida (legítimo se estrutural)"),
    ("adr_citado_inexistente", "ADR citado e inexistente na arquitetura"),
    ("adr_nunca_citado", "ADR nunca citado"),
    ("tarefa_cita_revogado", "Tarefa aberta cita item revogado"),
    ("concluida_sem_review", "Concluído sem review"),
    ("review_bloqueado_aberto", "Review bloqueado sem round seguinte"),
    ("status_fora_do_vocabulario", "Status fora do vocabulário"),
    ("bloqueio_sem_motivo", "Bloqueado sem motivo"),
    ("tela_sem_tarefa", "Tela sem tarefa"),
    ("estado_sem_tarefa", "Estado de tela sem tarefa"),
    ("commit_ambiguo", "Commit cuja tarefa existe em mais de um plano"),
)


def render_markdown(report, mermaid=False):
    columns = [("CA", "ca"), ("RN", "rn"), ("ADR", "adr")]
    if report["spec_ui"]:
        columns.append(("UI", "ui"))
    columns += [("T", "t"), ("Review", "r")]
    if report["git"]:
        columns.append(("Commits", "commits"))

    def cell(value):
        if isinstance(value, list):
            return ", ".join(value) or "—"
        return value or "—"

    out = ["# Matriz de rastreabilidade", ""]
    out.append("| " + " | ".join(title for title, _ in columns) + " |")
    out.append("|" + "---|" * len(columns))
    for row in report["matriz"]:
        out.append("| " + " | ".join(cell(row[key]) for _, key in columns) + " |")
    if not report["matriz"]:
        out.append("| " + " | ".join("—" for _ in columns) + " |")

    out += ["", "## Lacunas", ""]
    listed = False
    for key, label in GAP_LABELS:
        if key in report["lacunas"]:
            out.append("- **{}:** {}".format(label, ", ".join(report["lacunas"][key])))
            listed = True
    if not listed:
        out.append("Nenhuma lacuna mecânica.")

    for warning in report["avisos"]:
        out += ["", "> Aviso: {}".format(warning)]

    if mermaid:
        out += ["", "```mermaid", "graph LR"]
        edges = set()
        for rn, adrs in report["_rules"].items():
            for adr in adrs:
                edges.add("    {} --> {}".format(adr.replace("-", ""), rn.replace("-", "").replace(":", "_")))
        for row in report["matriz"]:
            for rn in row["rn"]:
                edges.add("    {} --> {}".format(rn.replace("-", "").replace(":", "_"), row["ca"].replace("-", "").replace(":", "_")))
            for t in row["t"]:
                edges.add("    {} --> {}".format(row["ca"].replace("-", "").replace(":", "_"), t.replace("-", "").replace(":", "_")))
        out += sorted(edges) + ["```"]
    return "\n".join(out) + "\n"


def main(argv=None):
    enable_utf8_output()
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Gera a matriz de rastreabilidade do pipeline SDD."
    )
    parser.add_argument("--root", default=".", help="raiz do projeto consumidor")
    parser.add_argument("--prd", default=None, help="restringe a um PRD e aos planos dele")
    parser.add_argument("--json", action="store_true", help="saida estruturada")
    parser.add_argument("--file", default=None, metavar="CAMINHO[:LINHA]",
                        help="mostra os documentos que originaram o arquivo ou a linha")
    parser.add_argument("--impact", default=None, metavar="ALVO",
                        help="o que uma mudanca alcanca: arquivo, RN-XX, CA-XX, ADR-XX ou PRD-XXX/RN-XX")
    parser.add_argument("--mermaid", action="store_true", help="inclui o diagrama Mermaid")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        return fail_usage(SCRIPT, "raiz nao encontrada: {}".format(args.root))
    try:
        if args.file:
            rows = origin(root, args.file)
            if args.json:
                sys.stdout.write(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
            else:
                sys.stdout.write(render_origin(args.file, rows))
            return 0
        if args.impact:
            report = impact(root, args.impact)
            sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n"
                             if args.json else render_impact(report))
            return 0
        report = build(root, args.prd)
    except ValueError as exc:
        return fail_usage(SCRIPT, str(exc))

    if args.json:
        public = {k: v for k, v in report.items() if not k.startswith("_")}
        sys.stdout.write(json.dumps(public, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write(render_markdown(report, mermaid=args.mermaid))
    return 0


if __name__ == "__main__":
    sys.exit(main())
