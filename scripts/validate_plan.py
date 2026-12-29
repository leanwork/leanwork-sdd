#!/usr/bin/env python3
"""Gate estrutural do plano de execucao do pipeline SDD Leanwork.

Converte em verificacao deterministica o que hoje e prosa em
`skills/planner-leanwork/SKILL.md` e `references/plan-template.md`. A fonte
canonica das regras de ID e de vocabulario e `templates/id-conventions.md`.

Uso:
    python scripts/validate_plan.py [alvo] [--root DIR] [--strict] [--execute]

`alvo` aceita arquivo, diretorio, ou nada - neste caso o plano e auto-detectado
em `docs/plans/` a partir de `--root` (padrao: diretorio corrente).

Decisao de calibragem: "tarefa com mais de 5 criterios de aceite" e WARN, nunca
ERROR. O limiar subiu de 3 para 5 com a fatia vertical por CA-XX (PLAN-002,
T-07). A heuristica vale como sinal de tarefa grande demais
(`templates/id-conventions.md`, T-XX), mas quebrar a tarefa e julgamento de quem
planeja - o gate aponta, nao decide.

O campo `**Status:**` da tarefa e a unica fonte de estado. Plano antigo com
tabela de Historico de execucao continua passando: a tabela e ignorada, nem
comparada nem proibida.

Plano curto (`**Tipo:**` Manutenção, Correção ou Rápida, ou o cabecalho antigo
`**PRD de referencia:** nenhum - trilha rapida`) dispensa as secoes do plano
completo e mantem o rigor da tarefa. Mais de uma tarefa, ou porta de mao unica,
e ERROR: e o sinal de que a mudanca pede pelo menos a trilha Evolução.

Por tipo:
- Correção: `**Sintoma:**`, a regra violada em `Implementa:` ou `Valida:` e uma
  linha `prova:`. Ao concluir, tambem `**Causa:**`, `**Origem:**` e
  `**Falhou antes:**` preenchidos.
- Manutenção: `**Comportamento preservado:**` e nenhuma RN/CA - se cita regra,
  o comportamento muda e a trilha e outra.
- Rápida: com PRD no projeto, a regra vai para ele; `nenhum` gera WARN.
Todo plano com `**Tipo:**` declara `**Decisão arquitetural:**` no cabecalho:
`nenhuma`, ou o ADR que a demanda criou ou trocou, ja escrito e citado em
`Decisões base:` de alguma tarefa. `pendente` reprova: o ADR vem antes do plano.
`**Urgência:** sim — usuário: "..."` so existe em Correção e leva as palavras de
quem autorizou publicar antes da review.
Plano novo sem `**Tipo:**` recebe WARN; plano ja em execucao, nada.

PRD de referencia: o plano so parte de PRD aprovado (`validate_prd.py`). Plano
ainda sem nenhuma tarefa iniciada recebe ERROR quando o PRD citado nao tem a
aprovacao registrada; com tarefa ja iniciada vira WARN, para nao travar projeto
em andamento cujo PRD e anterior a esta regra. PRD que nao se localiza e WARN.

Regras da 2.3.0 (a partir do `tlc-spec-driven`), com a mesma calibragem: ERROR
em plano sem tarefa iniciada, WARN em plano ja em execucao, que e anterior a
elas.
- Prova por CA: cada `CA-XX` de `Valida:` tem, em `Testes a escrever`, uma
  linha com o CA e `prova: \`nome_do_teste\``. Nome fora de `CA_XX_*` e WARN.
- Secao `Padrao de testes` no plano completo.
- Aprovacao: Status do plano alem de `Rascunho` exige
  `**Aprovação:** AAAA-MM-DD — usuário: "..."`. Com `--execute` (rodado pelo
  `/leanwork-execute`), a aprovacao e exigida qualquer que seja o Status.
Sempre WARN: teste adiado para outra tarefa, seta do mapa de dependencias sem
`Depende de` correspondente (e o inverso) e caminho de `Reaproveita:` que nao
existe.

Exit: 0 aprovado, 1 erro de conteudo, 2 erro de uso.
"""

import argparse
import re
import sys
from pathlib import Path

from _common import (
    HEADING,
    PLAN_TYPES,
    STATUS_VOCAB,
    Diagnostics,
    UsageError,
    enable_utf8_output,
    fail_usage,
    find_placeholders,
    finish,
    is_quick_track,
    is_urgent,
    load_document,
    parse_tasks,
    plain,
    plan_header,
    plan_prd,
    plan_type,
    resolve_target,
)
from validate_prd import APPROVAL_VALUE, header_fields, prd_approval_problem
from validate_review import USER_WORDS

SCRIPT = "validate_plan"

PRD_HEADER = re.compile(r"^[>\s]*\*\*PRD de refer[eê]ncia:\*\*\s*(?P<value>.*?)\s*$")
PRD_FILE = re.compile(r"(?P<path>[\w./\\-]*PRD-[\w.-]*?\.md)")

REQUIRED_SECTIONS = (
    "Resumo executivo",
    "Estratégia de entrega",
    "Fases",
    "Pontos de validação humana",
)

REQUIRED_FIELDS = (
    "Status",
    "Complexidade",
    "Depende de",
    "Portas de mão única",
)

CA_MARKER = "Critério de aceite"
TESTS_MARKER = "Testes a escrever"

MAX_ACCEPTANCE_CRITERIA = 5

LIST_ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)\s+\S")
STATUS_AS_CHECKBOX = re.compile(r"^\s*[-*]\s*\[[ xX]\]\s*\*\*Status")
BLOCK_FIELD = "Bloqueio"
DOORS_FIELD = "Portas de mão única"
LEGACY_SCOPE_FIELD = "Camadas/arquivos afetados"
REUSE_FIELD = "Reaproveita"

PLAN_STATUS_VOCAB = ("Rascunho", "Aprovado", "Em execução", "Concluído")
TEST_STANDARD_TITLE = "padrão de testes"
MAP_TITLE = "mapa de dependências"

PRESERVED_FIELD = "Comportamento preservado"
FIX_CLOSING_FIELDS = ("Causa", "Origem", "Falhou antes")
ADR_REF = re.compile(r"\bADR-\d{2,}\b")
RULE_REF = re.compile(r"\b(?:RN|CA)-\d{2,}\b")
CA_REF = re.compile(r"\bCA-(\d{2,})\b")
PROOF = re.compile(r"prova:\s*`(?P<name>[^`]+)`", re.IGNORECASE)
DEFERRAL = re.compile(
    r"\b(?:testad|cobert|verificad|provad)[oa]s?\s+(?:\S+\s+){0,3}?(?:na|no|em|pela|pelo)\s+T-\d+",
    re.IGNORECASE,
)
BACKTICK_PATH = re.compile(r"`(?P<path>[\w.\\/-]+/[\w.-]+\.[A-Za-z0-9]+)(?::\d+)?`")

MERMAID_ARROW = re.compile(r"\s*(?:-->|==>|-\.->|---)\s*(?:\|[^|]*\|\s*)?")
MERMAID_NODE = re.compile(r"^\s*(?P<id>[A-Za-z0-9_-]+)\s*(?:[\[\(\{>]+(?P<label>.*?)[\]\)\}]+)?\s*$")
MERMAID_SKIP = re.compile(r"^\s*(?:graph|flowchart|subgraph|end\b|classDef|class\b|style|linkStyle|%%)")
TASK_IN_TEXT = re.compile(r"T-?0*(\d+)")


def normalize_task(reference):
    found = TASK_IN_TEXT.search(reference)
    return "T-{:02d}".format(int(found.group(1))) if found else None


def has_started(tasks):
    return any((task.field("Status") or "").strip() != "Pendente" for task in tasks)



def collect_sections(lines, mask):
    sections = []
    for index, line in enumerate(lines):
        if mask[index]:
            continue
        heading = HEADING.match(line)
        if heading and len(heading.group("hashes")) == 2:
            text = re.sub(r"^\d+\.\s*", "", heading.group("text"))
            text = re.sub(r"\*\(.*?\)\*", "", text).strip()
            sections.append((index + 1, text))
    return sections


def check_quick_track_size(tasks, diagnostics):
    if len(tasks) > 1:
        diagnostics.error(
            "plano de trilha rapida com {} tarefas - plano curto (Manutenção, "
            "Correção ou Rápida) tem uma tarefa so; mudanca maior vai pela trilha "
            "Evolução".format(len(tasks))
        )
    for task in tasks:
        doors = task.field(DOORS_FIELD)
        if doors is not None and not doors.strip().lower().startswith("nenhuma"):
            diagnostics.error(
                "{} (linha {}): trilha rapida com porta de mao unica declarada - "
                "migration, contrato publico, schema ou permissao vai no minimo pela "
                "trilha Evolução".format(task.id, task.line)
            )


def filled(value):
    """Campo com conteudo: nem vazio, nem `pendente`, nem placeholder."""
    text = plain(value)
    return bool(text) and not text.startswith(("pendente", "[", "-", "—"))


def check_type(kind, tasks, started, root, prd, report, diagnostics):
    if kind is None:
        if not started:
            diagnostics.warn(
                "plano sem '**Tipo:**' no cabecalho - um de {}".format(" / ".join(PLAN_TYPES))
            )
        return
    if kind not in PLAN_TYPES:
        report("Tipo '{}' fora de {}".format(kind, " / ".join(PLAN_TYPES)))
        return
    if kind == "Rápida" and prd is None and any((Path(root) / "docs" / "prds").glob("PRD-*.md")):
        diagnostics.warn(
            "trilha Rápida sem PRD de referencia num projeto que tem PRD - a regra "
            "que muda e atualizada no PRD de origem, e o plano cita esse PRD"
        )
    for task in tasks:
        where = "{} (linha {})".format(task.id, task.line)
        cites_rule = any(
            RULE_REF.search(task.field(name) or "") for name in ("Implementa", "Valida")
        )
        if kind == "Manutenção":
            if cites_rule:
                report(
                    "{}: Manutenção citando RN/CA - se a regra muda, e Rápida ou "
                    "Evolução; se o codigo a descumpre, e Correção".format(where)
                )
            if not filled(task.field(PRESERVED_FIELD)):
                report(
                    "{}: Manutenção sem '**{}:**' - o que prova que nada mudou para "
                    "o usuario (comando e testes)".format(where, PRESERVED_FIELD)
                )
        if kind == "Correção":
            if not filled(task.field("Sintoma")):
                report("{}: Correção sem '**Sintoma:**'".format(where))
            if not cites_rule:
                report(
                    "{}: Correção sem a regra violada em 'Implementa:' ou 'Valida:' - "
                    "sem regra escrita, decidir a regra primeiro (trilha "
                    "Rápida)".format(where)
                )
            if not any(PROOF.search(line) for line in task.marker_lines(TESTS_MARKER) or []):
                report(
                    "{}: Correção sem linha 'prova:' - o teste que falha antes da "
                    "correcao".format(where)
                )
            if (task.field("Status") or "").strip() == "Concluído":
                for name in FIX_CLOSING_FIELDS:
                    if not filled(task.field(name)):
                        diagnostics.error(
                            "{}: Correção concluída sem '**{}:**'".format(where, name)
                        )


def check_sections(sections, diagnostics):
    titles = [title.lower() for _, title in sections]
    for required in REQUIRED_SECTIONS:
        if not any(required.lower() in title for title in titles):
            diagnostics.error("secao obrigatoria ausente: '{}'".format(required))


def check_task_fields(task, diagnostics):
    for required in REQUIRED_FIELDS:
        if required == DOORS_FIELD and task.field(required) is None:
            if task.field(LEGACY_SCOPE_FIELD) is not None:
                diagnostics.warn(
                    "{} (linha {}): campo '**{}:**' e do formato anterior a 2.0.0 - "
                    "substituir por '**{}:**' (nenhuma, ou o que e caro de "
                    "reverter)".format(task.id, task.line, LEGACY_SCOPE_FIELD, DOORS_FIELD)
                )
                continue
        if task.field(required) is None:
            diagnostics.error(
                "{} (linha {}): campo obrigatorio ausente: '**{}:**'".format(
                    task.id, task.line, required
                )
            )

    if not task.has_marker(CA_MARKER):
        diagnostics.error(
            "{} (linha {}): bloco obrigatorio ausente: '**{} (testável):**'".format(
                task.id, task.line, CA_MARKER
            )
        )
    if not task.has_marker(TESTS_MARKER):
        diagnostics.error(
            "{} (linha {}): bloco obrigatorio ausente: '**{}:**'".format(
                task.id, task.line, TESTS_MARKER
            )
        )


def check_status(task, diagnostics):
    for number, text in task.body:
        if STATUS_AS_CHECKBOX.match(text):
            diagnostics.error(
                "{} (linha {}): Status representado como checkbox - o estado da "
                "tarefa vive so no campo '**Status:**', por extenso".format(
                    task.id, number
                )
            )
            return

    value = task.field("Status")
    if value is None:
        return
    if value not in STATUS_VOCAB:
        diagnostics.error(
            "{} (linha {}): Status '{}' fora do vocabulario fixo {}".format(
                task.id, task.line, value, " / ".join(STATUS_VOCAB)
            )
        )


def check_urgency(kind, header, report):
    if not is_urgent(header):
        return
    if kind != "Correção":
        report("'**Urgência:**' so vale na trilha Correção")
    if not USER_WORDS.search(header["urgencia"]):
        report(
            "urgencia sem as palavras de quem autorizou: '**Urgência:** sim — "
            "usuário: \"palavras dele\"'"
        )


def check_impact(kind, sections, started, diagnostics):
    if kind not in ("Correção", "Rápida", "Evolução") or started:
        return
    if not any("impacto" in title.lower() for _, title in sections):
        diagnostics.warn(
            "secao ausente: 'Impacto' - o que o trace.py --impact comprova e o que e "
            "so suspeita"
        )


def check_decision(header, tasks, report, diagnostics):
    value = header.get("decisao arquitetural")
    if value is None:
        report(
            "cabecalho sem '**Decisão arquitetural:**' - 'nenhuma', ou o ADR que a "
            "demanda criou ou trocou"
        )
        return
    if plain(value).startswith("nenhum"):
        return
    cited = ADR_REF.findall(value)
    if not cited:
        report(
            "'Decisão arquitetural: {}' sem ADR - a decisao passa pela "
            "architect-leanwork antes do plano".format(value)
        )
        return
    based = " ".join(task.field("Decisões base") or "" for task in tasks)
    if not any(adr in based for adr in cited):
        diagnostics.warn(
            "{} da 'Decisão arquitetural' nao aparece em 'Decisões base' de nenhuma "
            "tarefa".format(", ".join(cited))
        )


def check_acceptance_criteria(task, diagnostics):
    content = task.marker_lines(CA_MARKER)
    if content is None:
        return
    items = [line for line in content if LIST_ITEM.match(line)]
    if not items:
        diagnostics.error(
            "{} (linha {}): '{}' sem nenhum item de lista".format(
                task.id, task.line, CA_MARKER
            )
        )
        return
    if len(items) > MAX_ACCEPTANCE_CRITERIA:
        diagnostics.warn(
            "{} (linha {}): {} criterios de aceite (limiar {}) - sinal de tarefa "
            "grande demais".format(
                task.id, task.line, len(items), MAX_ACCEPTANCE_CRITERIA
            )
        )


def check_tests_section(task, diagnostics):
    content = task.marker_lines(TESTS_MARKER)
    if content is None:
        return
    body = "\n".join(content).strip()
    if not body:
        diagnostics.warn(
            "{} (linha {}): '{}' vazio - declare os cenarios ou marque "
            "'Não aplicável' com a razao".format(task.id, task.line, TESTS_MARKER)
        )


def check_ids_and_dependencies(tasks, diagnostics):
    seen = {}
    for task in tasks:
        if task.id in seen:
            diagnostics.error(
                "{} duplicado: linhas {} e {}".format(task.id, seen[task.id], task.line)
            )
            continue
        seen[task.id] = task.line

    numbers = sorted(task.number for task in tasks)
    for position, number in enumerate(numbers, start=1):
        if number != position:
            diagnostics.error(
                "sequencia de tarefas com buraco: esperado T-{:02d}, encontrado "
                "T-{:02d}".format(position, number)
            )
            break

    known = set(seen)
    for task in tasks:
        for reference in task.dependencies():
            if reference not in known:
                diagnostics.error(
                    "{} (linha {}): depende de {}, que nao existe no plano".format(
                        task.id, task.line, reference
                    )
                )
                continue
            if int(reference.split("-")[1]) > task.number:
                diagnostics.error(
                    "{} (linha {}): dependencia para frente - depende de {}, que "
                    "vem depois dela".format(task.id, task.line, reference)
                )


def check_block_reason(task, diagnostics):
    if task.field("Status") != "Bloqueado":
        return
    if not task.block_reason():
        diagnostics.error(
            "{} (linha {}): Status 'Bloqueado' sem campo '**{}:**' com o motivo".format(
                task.id, task.line, BLOCK_FIELD
            )
        )


def check_dependency_map(sections, tasks, diagnostics):
    if len(tasks) <= 5:
        return
    titles = [title.lower() for _, title in sections]
    if not any("mapa de dependências" in title for title in titles):
        diagnostics.warn(
            "plano com {} tarefas sem secao 'Mapa de dependências'".format(len(tasks))
        )


def check_placeholders(lines, mask, diagnostics):
    for number, snippet in find_placeholders(lines, mask):
        diagnostics.warn(
            "linha {}: placeholder de template nao preenchido: {}".format(
                number, snippet
            )
        )


def check_prd_approval(lines, mask, tasks, root, diagnostics, only_warn=False):
    for index, line in enumerate(lines):
        if mask[index]:
            continue
        found = PRD_HEADER.match(line)
        if not found:
            continue
        value = found.group("value")
        cited = PRD_FILE.search(value)
        if value.lower().lstrip("[ ").startswith("nenhum") or not cited:
            return
        reference = cited.group("path").replace("\\", "/")
        candidates = [Path(root) / reference, Path(root) / "docs" / "prds" / Path(reference).name]
        prd = next((c for c in candidates if c.is_file()), None)
        if prd is None:
            diagnostics.warn("PRD citado nao encontrado: {}".format(reference))
            return
        problem = prd_approval_problem(prd)
        if problem is None:
            return
        started = any((t.field("Status") or "").strip() != "Pendente" for t in tasks)
        message = "plano sem PRD aprovado: {}".format(problem)
        (diagnostics.warn if started or only_warn else diagnostics.error)(message)
        return


def check_proofs(task, report, diagnostics):
    """Cada CA de `Valida:` tem uma linha de prova em `Testes a escrever`."""
    promised = CA_REF.findall(task.field("Valida") or "")
    content = task.marker_lines(TESTS_MARKER) or []
    for number in dict.fromkeys(promised):
        ca = "CA-{}".format(number)
        proofs = [
            PROOF.search(line).group("name")
            for line in content
            if re.search(r"\b{}\b".format(ca), line) and PROOF.search(line)
        ]
        if not proofs:
            report(
                "{} (linha {}): {} de 'Valida' sem prova em '{}' - escreva "
                "'- {} — <o que se observa, com o valor concreto> — prova: "
                "`CA_{}_nome_do_teste`'".format(
                    task.id, task.line, ca, TESTS_MARKER, ca, number
                )
            )
            continue
        convention = re.compile(r"CA[_-]{}(?!\d)".format(number), re.IGNORECASE)
        for name in proofs:
            if not convention.search(name):
                diagnostics.warn(
                    "{} (linha {}): prova de {} '{}' fora da convencao "
                    "CA_{}_descricao - o nome e o elo CA -> teste do "
                    "/leanwork-trace".format(task.id, task.line, ca, name, number)
                )


def check_deferral(task, diagnostics):
    for line in task.marker_lines(TESTS_MARKER) or []:
        if DEFERRAL.search(line):
            diagnostics.warn(
                "{} (linha {}): teste adiado para outra tarefa ('{}') - a tarefa "
                "testa o que cria; mover os testes para onde passam a rodar ou "
                "trazer a dependencia para esta tarefa".format(
                    task.id, task.line, line.strip()
                )
            )
            return


def check_reuse(task, root, diagnostics):
    value = task.field(REUSE_FIELD)
    if not value:
        return
    for found in BACKTICK_PATH.finditer(value):
        reference = found.group("path").replace("\\", "/")
        if not (Path(root) / reference).exists():
            diagnostics.warn(
                "{} (linha {}): '{}' cita {}, que nao existe a partir de {}".format(
                    task.id, task.line, REUSE_FIELD, reference, root
                )
            )


def check_test_standard(sections, report):
    if not any(TEST_STANDARD_TITLE in title.lower() for _, title in sections):
        report(
            "secao ausente: 'Padrão de testes' - camada, tipo de teste, "
            "profundidade esperada e comando, com a fonte (CLAUDE.md, amostra "
            "dos testes ou padrao forte)"
        )


def check_plan_approval(lines, mask, started, execute, diagnostics):
    status, approval = header_fields(lines, mask)
    valid = bool(approval and APPROVAL_VALUE.match(approval))
    report = diagnostics.warn if started else diagnostics.error
    if status is not None and status not in PLAN_STATUS_VOCAB:
        diagnostics.warn(
            "Status do plano '{}' fora de {}".format(status, " / ".join(PLAN_STATUS_VOCAB))
        )
    if valid:
        if status == "Rascunho":
            diagnostics.warn("ha aprovacao registrada, mas o Status do plano e 'Rascunho'")
        return
    if approval and approval.lower() != "pendente":
        diagnostics.warn("linha Aprovação fora do formato 'AAAA-MM-DD — usuário: \"palavras\"'")
    if execute:
        report(
            "plano sem aprovacao registrada - a execucao so parte de plano que o "
            "usuario aprovou: '**Aprovação:** AAAA-MM-DD — usuário: \"palavras dele\"'"
        )
    elif status not in (None, "Rascunho"):
        report(
            "Status do plano '{}' sem aprovacao registrada - escrever "
            "'**Aprovação:** AAAA-MM-DD — usuário: \"palavras dele\"' só depois de o "
            "usuário aprovar, nunca por ele".format(status)
        )


def mermaid_lines(lines, mask):
    """Linhas dos blocos mermaid da secao 'Mapa de dependencias'."""
    inside_section = False
    inside_block = False
    result = []
    for index, line in enumerate(lines):
        heading = HEADING.match(line)
        if not mask[index] and heading and len(heading.group("hashes")) == 2:
            inside_section = MAP_TITLE in heading.group("text").lower()
            continue
        if not inside_section:
            continue
        stripped = line.strip()
        if stripped.startswith("```"):
            inside_block = stripped.lower().startswith("```mermaid")
            continue
        if inside_block:
            result.append(line)
    return result


def parse_mermaid_edges(block):
    """{tarefa: {tarefas de que ela depende}} segundo as setas do diagrama."""
    names = {}
    chains = []
    for line in block:
        if not line.strip() or MERMAID_SKIP.match(line):
            continue
        groups = []
        for part in MERMAID_ARROW.split(line.strip().rstrip(";")):
            group = []
            for token in part.split("&"):
                node = MERMAID_NODE.match(token)
                if not node:
                    continue
                label = node.group("label") or ""
                task = normalize_task(label) or names.get(node.group("id")) or normalize_task(node.group("id"))
                if task:
                    names[node.group("id")] = task
                group.append(node.group("id"))
            groups.append(group)
        if len(groups) > 1:
            chains.append(groups)
    edges = {}
    for groups in chains:
        for before, after in zip(groups, groups[1:]):
            for target in after:
                for source in before:
                    if source in names and target in names:
                        edges.setdefault(names[target], set()).add(names[source])
    return edges, set(names.values())


def check_map_matches_dependencies(lines, mask, tasks, diagnostics):
    block = mermaid_lines(lines, mask)
    if not block:
        return
    edges, drawn = parse_mermaid_edges(block)
    if not drawn:
        return
    for task in tasks:
        declared = {normalize_task(ref) for ref in task.dependencies()}
        arrows = edges.get(task.id, set())
        for missing in sorted(declared - arrows):
            diagnostics.warn(
                "mapa de dependencias sem a seta {} --> {}, que '{}' declara em "
                "'Depende de'".format(missing, task.id, task.id)
            )
        for extra in sorted(arrows - declared):
            diagnostics.warn(
                "mapa de dependencias tem a seta {} --> {}, mas {} nao declara "
                "'Depende de: {}'".format(extra, task.id, task.id, extra)
            )


def validate(path, diagnostics, root=".", execute=False):
    lines, mask = load_document(path)
    sections = collect_sections(lines, mask)
    quick = is_quick_track(lines, mask)

    if not quick:
        check_sections(sections, diagnostics)
    tasks = parse_tasks(lines, mask, diagnostics)

    if not tasks:
        diagnostics.error("nenhuma tarefa '#### T-XX' encontrada no plano")
        return

    started = has_started(tasks)
    report = diagnostics.warn if started else diagnostics.error

    for task in tasks:
        check_task_fields(task, diagnostics)
        check_status(task, diagnostics)
        check_acceptance_criteria(task, diagnostics)
        check_tests_section(task, diagnostics)
        check_proofs(task, report, diagnostics)
        check_deferral(task, diagnostics)
        check_reuse(task, root, diagnostics)
        check_block_reason(task, diagnostics)

    check_ids_and_dependencies(tasks, diagnostics)
    check_plan_approval(lines, mask, started, execute, diagnostics)
    kind = plan_type(lines, mask)
    check_type(kind, tasks, started, root, plan_prd(lines, mask), report, diagnostics)
    check_impact(kind, sections, started, diagnostics)
    check_urgency(kind, plan_header(lines, mask), report)
    if kind is not None:
        check_decision(plan_header(lines, mask), tasks, report, diagnostics)
    # Correção e Manutenção nao mudam o PRD: o estado dele nao as trava.
    check_prd_approval(
        lines, mask, tasks, root, diagnostics, only_warn=kind in ("Correção", "Manutenção")
    )
    if not quick:
        check_test_standard(sections, report)
    if quick:
        check_quick_track_size(tasks, diagnostics)
    else:
        check_dependency_map(sections, tasks, diagnostics)
        check_map_matches_dependencies(lines, mask, tasks, diagnostics)
    check_placeholders(lines, mask, diagnostics)


def main(argv=None):
    enable_utf8_output()
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Valida a estrutura de um plano de execucao SDD."
    )
    parser.add_argument("target", nargs="?", help="arquivo ou diretorio do plano")
    parser.add_argument("--root", default=".", help="raiz do projeto consumidor")
    parser.add_argument(
        "--strict", action="store_true", help="promove warning a erro"
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="antes de executar: exige a aprovacao do plano qualquer que seja o Status",
    )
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
        validate(path, diagnostics, args.root, execute=args.execute)
    except UsageError as exc:
        return fail_usage(SCRIPT, str(exc))

    return finish(SCRIPT, path, diagnostics, strict=args.strict)


if __name__ == "__main__":
    sys.exit(main())
