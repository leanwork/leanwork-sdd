#!/usr/bin/env python3
"""Gate de integridade da matriz de rastreabilidade do pipeline SDD Leanwork.

Confere que todo `RN-XX`, `CA-XX`, `ADR-XX` e `UI-XX` citado pelas tarefas do
plano existe no artefato onde aquele ID nasce. Substitui por mecanismo a
conferencia manual que o Passo 2 de `/leanwork-execute` descreve em prosa.

    RN-XX / CA-XX  -> o PRD do cabecalho do plano (sem ele, docs/prds/PRD-*.md)
    PRD-003/RN-82  -> aquele PRD, quando a regra e de outro
    ADR-XX         -> docs/architecture/proposta-arquitetural.md + adrs/
    UI-XX[.estado] -> docs/prototype/SPEC-UI-*.md

Plano curto sem PRD no cabecalho: `CA-XX` resolve contra o proprio plano, no
bloco `**Cenarios:**` da tarefa. Plano curto que cita um PRD resolve contra ele.

Artefato de origem ausente nao reprova: a verificacao daquela classe de ID e
pulada e declarada em WARN. Projeto sem SPEC-UI e sem campo `Telas:` e o estado
correto e nao gera diagnostico.

RN, CA ou ADR revogado (`~~RN-05~~ (revogada por RN-09)`) citado por tarefa que ainda
nao foi concluida e ERROR: a tarefa implementaria o que deixou de valer. Em plano
ja em execucao e WARN, menos para a tarefa de `--task`, que e a que vai rodar.
Tarefa concluida e historico e nao gera nada.

`R-XX` nao entra aqui de proposito: e o unico ID cujo namespace e o arquivo, e
reinicia a cada relatorio. Quem o valida e `validate_review.py`.

Uso:
    python scripts/validate_ids.py [plano] [--root DIR] [--task T-XX] [--strict]

Exit: 0 aprovado, 1 erro de conteudo, 2 erro de uso.
"""

import argparse
import re
import sys
from pathlib import Path

from _common import (
    Diagnostics,
    UsageError,
    enable_utf8_output,
    fail_usage,
    finish,
    read_lines,
    resolve_target,
    unwrap_envelope,
)
from _common import is_quick_track, load_document, parse_tasks, plan_header, plan_prd, revoked_ids

SCRIPT = "validate_ids"

ID_PATTERN = re.compile(r"^(RN|CA|ADR|UI)-\d{2,}(\.[a-zA-Z][a-zA-Z0-9]*)?$")
ID_TOKEN = re.compile(r"[A-Za-z]+-[A-Za-z0-9.]+")

TASK_FIELDS = (
    ("Implementa", "RN"),
    ("Valida", "CA"),
    ("Decisões base", "ADR"),
    ("Telas", "UI"),
)

SCREEN_WITH_STATES = re.compile(
    r"(?P<screen>UI-\d{2,})\s*(?:\((?P<states>[^)]*)\))?"
)

RN_DEFINITION = re.compile(r"^\s*[-*>|#\s]*\**(RN-\d{2,})\**\s*[:—–-]", re.MULTILINE)
CA_DEFINITION = re.compile(r"Cen[áa]rio\s*\[(CA-\d{2,})\]")
ADR_DEFINITION = re.compile(r"^\s*#{1,6}\s*[*~]*(ADR-\d{2,})[*~]*\s*[:—–(-]", re.MULTILINE)
UI_DEFINITION = re.compile(r"^\s*#{1,6}\s*\**(UI-\d{2,})\**\s*[:—–-]", re.MULTILINE)


class Source:
    """Um artefato de origem: o texto concatenado e se ele existe."""

    def __init__(self, label, paths, origin="PRD"):
        self.label = label
        self.paths = paths
        self.origin = origin
        self.text = ""
        for path in paths:
            self.text += "\n".join(unwrap_envelope(read_lines(path))) + "\n"

    @property
    def available(self):
        return bool(self.paths)

    @property
    def where(self):
        return ", ".join(p.name for p in self.paths)


QUALIFIER = re.compile(r"PRD-(\d{3,})/$")


def split_reference(reference):
    """`PRD-003/RN-82` -> ("003", "RN-82"); `RN-82` -> (None, "RN-82")."""
    prefix, _, identifier = reference.rpartition("/")
    return (prefix.split("-")[1] if prefix else None), identifier


def gather(root, relative_dir, patterns):
    directory = Path(root) / relative_dir
    if not directory.is_dir():
        return []
    found = []
    for pattern in patterns:
        found.extend(sorted(p for p in directory.glob(pattern) if p.is_file()))
    return found


def load_sources(root, plan_path=None, own_prd=None):
    """Artefatos de origem por classe. Com `plan_path`, o plano e curto, sem PRD,
    e e ele a origem dos `CA-XX`. Com `own_prd`, RN e CA nascem naquele PRD, e
    os demais ficam em `PRDS`, por numero."""
    everything = gather(root, "docs/prds", ["PRD-*.md"])
    by_number = {}
    for path in everything:
        found = re.match(r"PRD-(\d{3,})", path.name)
        if found:
            by_number.setdefault(found.group(1), []).append(path)
    prd = by_number.get(own_prd, everything)
    architecture = gather(root, "docs/architecture", ["proposta-arquitetural.md"])
    architecture += gather(root, "docs/architecture/adrs", ["*.md"])
    spec_ui = gather(root, "docs/prototype", ["SPEC-UI-*.md"])
    return {
        "RN": Source("docs/prds/PRD-*.md", prd),
        "CA": (
            Source(Path(plan_path).name, [Path(plan_path)], origin="plano")
            if plan_path is not None
            else Source("docs/prds/PRD-*.md", prd)
        ),
        "ADR": Source(
            "docs/architecture/proposta-arquitetural.md + adrs/", architecture
        ),
        "UI": Source("docs/prototype/SPEC-UI-*.md", spec_ui),
        "PRDS": {
            number: Source("docs/prds/PRD-{}-*.md".format(number), paths)
            for number, paths in by_number.items()
        },
    }


def collect_references(tasks, diagnostics):
    """Extrai os IDs citados por cada tarefa, por classe.

    Devolve {classe: [(id, task_id, line)]} e, separadamente, os estados de tela
    declarados em `Telas:`.
    """
    references = {"RN": [], "CA": [], "ADR": [], "UI": []}
    states = []

    for task in tasks:
        for field_name, expected_class in TASK_FIELDS:
            raw = task.field(field_name)
            if raw is None:
                continue
            value = raw.strip()
            if not value or value.lower().startswith(("nenhum", "n/a", "—", "-")):
                continue

            if expected_class == "UI":
                for match in SCREEN_WITH_STATES.finditer(value):
                    screen = match.group("screen")
                    references["UI"].append((screen, task.id, task.line))
                    raw_states = match.group("states") or ""
                    for state in (s.strip() for s in raw_states.split(",")):
                        if state:
                            states.append((screen, state, task.id, task.line))
                continue

            for found in ID_TOKEN.finditer(value):
                token = found.group(0)
                if not token.startswith(expected_class + "-"):
                    continue
                if not ID_PATTERN.match(token):
                    diagnostics.error(
                        "{} (linha {}): ID malformado em '{}:' -> '{}'".format(
                            task.id, task.line, field_name, token
                        )
                    )
                    continue
                qualifier = QUALIFIER.search(value[: found.start()])
                if qualifier and expected_class in ("RN", "CA"):
                    token = "PRD-{}/{}".format(qualifier.group(1), token)
                references[expected_class].append((token, task.id, task.line))

    return references, states


def is_defined(identifier, source, kind):
    if kind == "CA":
        return identifier in CA_DEFINITION.findall(source.text)
    pattern = re.compile(
        r"(?<![\w-])" + re.escape(identifier) + r"(?![\w.-])"
    )
    return bool(pattern.search(source.text))


def screen_section(screen, text):
    """Recorta a secao da SPEC-UI que descreve uma tela."""
    lines = text.split("\n")
    start = None
    level = None
    for index, line in enumerate(lines):
        heading = re.match(r"^(#{1,6})\s+\**" + re.escape(screen) + r"\b", line)
        if heading:
            start = index
            level = len(heading.group(1))
            break
    if start is None:
        return None
    for index in range(start + 1, len(lines)):
        heading = re.match(r"^(#{1,6})\s", lines[index])
        if heading and len(heading.group(1)) <= level:
            return "\n".join(lines[start:index])
    return "\n".join(lines[start:])


def check_references(references, states, sources, diagnostics):
    for kind in ("RN", "CA", "ADR", "UI"):
        cited = references[kind]
        source = sources[kind]

        if not cited:
            continue

        if not source.available:
            diagnostics.warn(
                "verificacao de {} pulada: artefato de origem nao encontrado ({}) "
                "- {} ID(s) citado(s) no plano seguem nao verificados".format(
                    kind, source.label, len(cited)
                )
            )
            continue

        for reference, task_id, line in cited:
            number, identifier = split_reference(reference)
            if number is not None:
                other = sources["PRDS"].get(number)
                if other is None or not is_defined(identifier, other, kind):
                    diagnostics.error(
                        "{} (linha {}): {} nao existe em PRD-{}".format(
                            task_id, line, identifier, number
                        )
                    )
                continue
            if not is_defined(identifier, source, kind):
                elsewhere = [
                    n for n, other in sorted(sources["PRDS"].items())
                    if kind in ("RN", "CA") and source.origin == "PRD"
                    and is_defined(identifier, other, kind)
                ]
                if elsewhere:
                    diagnostics.warn(
                        "{} (linha {}): {} nao e do PRD deste plano - citar com o PRD "
                        "de origem: {}".format(
                            task_id, line, identifier,
                            " ou ".join("PRD-{}/{}".format(n, identifier) for n in elsewhere),
                        )
                    )
                    continue
                diagnostics.error(
                    "{} (linha {}): {} nao existe em {}".format(
                        task_id, line, identifier, source.where
                    )
                )

    check_states(states, sources["UI"], diagnostics)


def revoked_reference(reference, kind, sources, cache):
    """Substituto ("" sem ele) do item revogado, ou None se ele vale."""
    number, identifier = split_reference(reference)
    source = sources[kind] if number is None else sources["PRDS"].get(number)
    if source is None:
        return None
    if id(source) not in cache:
        cache[id(source)] = revoked_ids(source.text)
    return cache[id(source)].get(identifier)


def check_revoked(tasks, references, header, sources, target, diagnostics):
    """Item revogado citado por tarefa aberta, e ADR do cabecalho que nao vale."""
    status = {task.id: (task.field("Status") or "").strip() for task in tasks}
    started = any(value != "Pendente" for value in status.values())
    cache = {}
    for kind in ("RN", "CA", "ADR"):
        for identifier, task_id, line in references[kind]:
            by = revoked_reference(identifier, kind, sources, cache)
            if by is None or status.get(task_id) == "Concluído":
                continue
            hard = not started or task_id == target
            (diagnostics.error if hard else diagnostics.warn)(
                "{} (linha {}): cita {}, revogad{}{} - atualizar a tarefa antes de "
                "executar".format(
                    task_id, line, identifier, "o" if kind == "ADR" else "a",
                    " por " + by if by else "",
                )
            )
    if not sources["ADR"].available:
        return
    value = header.get("decisao arquitetural") or ""
    for identifier in dict.fromkeys(re.findall(r"ADR-\d{2,}", value)):
        if not is_defined(identifier, sources["ADR"], "ADR"):
            (diagnostics.warn if started else diagnostics.error)(
                "'Decisão arquitetural' cita {}, que nao existe em {} - criar o ADR "
                "pela architect-leanwork antes do plano".format(identifier, sources["ADR"].where)
            )


def check_states(states, source, diagnostics):
    if not states:
        return
    if not source.available:
        diagnostics.warn(
            "verificacao de estados de tela pulada: artefato de origem nao "
            "encontrado ({})".format(source.label)
        )
        return

    for screen, state, task_id, line in states:
        section = screen_section(screen, source.text)
        if section is None:
            continue
        token = re.compile(r"\." + re.escape(state) + r"(?![\w])")
        if not token.search(section):
            diagnostics.error(
                "{} (linha {}): estado '{}.{}' nao esta definido na SPEC-UI - a "
                "tela existe, o estado nao".format(task_id, line, screen, state)
            )


def cited_by_siblings(root, plan_path, number):
    """RN e CA que os outros planos do mesmo PRD ja citam."""
    result = {"RN": set(), "CA": set()}
    for path in gather(root, "docs/plans", ["PLAN-*.md"]):
        if path.name == Path(plan_path).name:
            continue
        lines, mask = load_document(path)
        if plan_prd(lines, mask) != number:
            continue
        found, _ = collect_references(parse_tasks(lines, mask), Diagnostics())
        for kind in result:
            result[kind].update(identifier for identifier, _, _ in found[kind])
    return result


def check_coverage_gaps(references, sources, diagnostics, siblings=None):
    """Regra de negocio do PRD que nenhuma tarefa cita e gap de cobertura.

    E WARN, nao ERROR: quem reporta gap como analise e `/leanwork-trace`, e um
    plano que cobre so parte do PRD e legitimo.
    """
    for kind, pattern in (("RN", RN_DEFINITION), ("CA", CA_DEFINITION)):
        source = sources[kind]
        if not source.available:
            continue
        defined = sorted(set(pattern.findall(source.text)))
        cited = {identifier for identifier, _, _ in references[kind]}
        cited |= (siblings or {}).get(kind, set()) | set(revoked_ids(source.text))
        missing = [identifier for identifier in defined if identifier not in cited]
        if missing:
            diagnostics.warn(
                "{} definido(s) no {} que nenhuma tarefa do plano cita: {}".format(
                    kind, source.origin, ", ".join(missing)
                )
            )


def validate(plan_path, root, diagnostics, target=None):
    lines, mask = load_document(plan_path)
    tasks = parse_tasks(lines, mask)
    if not tasks:
        diagnostics.error("nenhuma tarefa '#### T-XX' encontrada no plano")
        return

    references, states = collect_references(tasks, diagnostics)
    quick = is_quick_track(lines, mask)
    own_scenarios = quick and plan_prd(lines, mask) is None
    number = plan_prd(lines, mask)
    sources = load_sources(root, plan_path if own_scenarios else None, number)
    check_references(references, states, sources, diagnostics)
    if target is not None and target not in {task.id for task in tasks}:
        raise UsageError("{} nao existe em {}".format(target, plan_path))
    check_revoked(tasks, references, plan_header(lines, mask), sources, target, diagnostics)
    # Plano curto cobre uma regra, nao o PRD: o resto do PRD nao e lacuna dele.
    if not quick or own_scenarios:
        siblings = cited_by_siblings(root, plan_path, number) if number else None
        check_coverage_gaps(references, sources, diagnostics, siblings)


def main(argv=None):
    enable_utf8_output()
    parser = argparse.ArgumentParser(
        prog=SCRIPT,
        description="Valida a integridade dos IDs citados pelo plano de execucao.",
    )
    parser.add_argument("target", nargs="?", help="arquivo ou diretorio do plano")
    parser.add_argument("--root", default=".", help="raiz do projeto consumidor")
    parser.add_argument("--task", default=None, metavar="T-XX",
                        help="tarefa que vai ser executada: item revogado nela reprova")
    parser.add_argument("--strict", action="store_true", help="promove warning a erro")
    args = parser.parse_args(argv)

    try:
        path = resolve_target(
            args.target,
            args.root,
            ["docs/plans", "docs/plan", "."],
            ["PLAN-*.md", "*.md"],
            "plano",
        )
    except UsageError as exc:
        return fail_usage(SCRIPT, str(exc))

    diagnostics = Diagnostics()
    try:
        validate(path, args.root, diagnostics, args.task)
    except UsageError as exc:
        return fail_usage(SCRIPT, str(exc))

    return finish(SCRIPT, path, diagnostics, strict=args.strict)


if __name__ == "__main__":
    sys.exit(main())
