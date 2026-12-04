#!/usr/bin/env python3
"""Gate do relatorio de review do pipeline SDD Leanwork.

Fecha os modos pelos quais um relatorio aprova sem ter verificado nada:
placeholder nao preenchido, recomendacao incoerente com a severidade dos
findings, e cobertura marcada com visto sem evidencia.

Estrutura de referencia:
`skills/reviewer-leanwork/references/review-template.md`.

Evidence-or-zero: uma entrada marcada como coberta precisa citar
`arquivo:linha` e, em RN e CA, reproduzir a assercao. Nome de metodo de teste
sozinho descreve intencao, nao comportamento verificado - e nao conta como
evidencia. Vale nos dois formatos de relatorio:

  - enxuto (PLAN-004, T-08): uma tabela `## Matriz de cobertura` (ou
    `## Matriz de cobertura do delta`, no round seguinte), com as colunas ID,
    Evidencia, Assercao e Status
  - 2.3.0: secoes `Cobertura por RN`, `Cobertura por CA` e `Verificação da
    Decisão Arquitetural`, uma entrada por heading

Excecao de ausencia objetiva
----------------------------
Um finding pode nao ter `arquivo:linha` quando aponta a ausencia de algo: nao
existe onde citar. A excecao e reconhecida de forma estreita, de proposito - ela
e a brecha por onde um relatorio preguicoso passaria. Para valer, a evidencia
precisa reunir as duas coisas:

  1. uma marca de ausencia do vocabulario fechado em ABSENCE_MARKERS
  2. o alvo ausente, nomeado - um ID do pipeline ou um caminho de arquivo

"Nao verificado", "nao deu tempo" ou "ausente" sozinho nao passam.

Uso:
    python scripts/validate_review.py [alvo] [--root DIR] [--strict]

Exit: 0 aprovado, 1 erro de conteudo, 2 erro de uso.
"""

import argparse
import re
import sys

from _common import (
    Diagnostics,
    UsageError,
    enable_utf8_output,
    fail_usage,
    fence_mask,
    find_placeholders,
    RECOMMENDATION_VOCAB,
    finish,
    find_recommendation,
    has_file_line,
    parse_field,
    read_lines,
    resolve_target,
    strip_decoration,
    unwrap_envelope,
)

SCRIPT = "validate_review"

SEVERITY_SECTIONS = (
    ("Bloqueante", ("bloqueante",)),
    ("Importante", ("importante",)),
    ("Sugestão", ("sugestão", "sugestao")),
)

COVERAGE_SECTIONS = (
    ("Cobertura por RN", ("cobertura por rn",)),
    ("Cobertura por CA", ("cobertura por ca",)),
    (
        "Verificação da Decisão Arquitetural",
        ("verificação da decisão arquitetural", "verificacao da decisao arquitetural"),
    ),
)

ABSENCE_MARKERS = (
    "não existe",
    "nao existe",
    "não há",
    "nao ha",
    "não encontrado",
    "nao encontrado",
    "não encontrada",
    "nao encontrada",
    "inexistente",
    "nenhum teste",
    "nenhuma cobertura",
)

NAMED_TARGET = re.compile(
    r"(?:(?:RN|CA|ADR|UI|T)-\d{2,})|(?:[\w./\\-]+\.[A-Za-z0-9]{1,6}\b)"
)

HEADING = re.compile(r"^(?P<hashes>#{1,6})\s+(?P<text>.*?)\s*$")
FINDING_HEADING = re.compile(r"^#{3,6}\s+\**(?P<id>R-[\w-]*)\**")
FINDING_ID = re.compile(r"^R-\d{2,}$")
ENTRY_HEADING = re.compile(r"^#{3,6}\s+\**(?P<id>(?:RN|CA|ADR|UI)-\d{2,})\**")
ASSERTION_FIELD = re.compile(r"\*\*Asser[çc][ãa]o:\*\*\s*\S")
ASSERTION_REQUIRED = ("Cobertura por RN", "Cobertura por CA")
COVERED = ("✅",)
NOT_COVERED = ("❌", "⚠")
SURVIVOR_ROW = re.compile(r"^\s*\|.*Sobreviveu", re.IGNORECASE)
REFERENCED_FINDING = re.compile(r"R-\d{2,}")
TABLE_ROW = re.compile(r"^\s*\|")
MATRIX_KEYWORDS = ("matriz de cobertura",)
NO_ASSERTION = ("", "—", "-", "–")
STRUCTURAL_ID = re.compile(r"^(?:ADR|UI)-\d{2,}")
ROUND_SUFFIX = re.compile(r"-round(\d+)", re.IGNORECASE)
REVIEWED_COMMIT = re.compile(r"\*\*Commit revisado:\*\*\s*`?[0-9a-fA-F]{7,40}\b")
USER_SPEECH = re.compile(r"[\"\u201c][^\"\u201d]{3,}[\"\u201d]")
CEILING_ROUND = 3
RULE_COLUMN = "rn/ca"
NO_RULE = "—"


class Block:
    """Um trecho do relatorio delimitado por um heading."""

    def __init__(self, identifier, line_number, level):
        self.id = identifier
        self.line = line_number
        self.level = level
        self.lines = []

    @property
    def text(self):
        return "\n".join(self.lines)


def is_absence_claim(text):
    lowered = text.lower()
    if not any(marker in lowered for marker in ABSENCE_MARKERS):
        return False
    return bool(NAMED_TARGET.search(text))


def section_of(lines, mask, keywords, levels=(2,)):
    """Recorta a secao de nivel `levels` cujo titulo casa com `keywords`."""
    start = None
    level = None
    for index, line in enumerate(lines):
        if mask[index]:
            continue
        heading = HEADING.match(line)
        if not heading:
            continue
        depth = len(heading.group("hashes"))
        title = strip_decoration(heading.group("text")).lower()
        if start is None:
            if depth in levels and any(word in title for word in keywords):
                start = index
                level = depth
            continue
        if depth <= level:
            return lines[start:index], start
    if start is None:
        return None, None
    return lines[start:], start


def collect_findings(lines, mask, diagnostics):
    """Le os findings R-XX e a severidade da secao que os contem."""
    findings = []
    current_severity = None
    current = None

    for index, line in enumerate(lines):
        if mask[index]:
            if current is not None:
                current.lines.append(line)
            continue

        heading = HEADING.match(line)
        if heading:
            finding = FINDING_HEADING.match(line)
            if finding:
                raw_id = finding.group("id")
                if not FINDING_ID.match(raw_id):
                    diagnostics.error(
                        "linha {}: ID de finding malformado '{}' - o padrao e "
                        "R-NN".format(index + 1, raw_id)
                    )
                    current = None
                    continue
                current = Block(raw_id, index + 1, len(heading.group("hashes")))
                current.severity = current_severity
                findings.append(current)
                continue

            title = strip_decoration(heading.group("text")).lower()
            for severity, keywords in SEVERITY_SECTIONS:
                if any(word in title for word in keywords):
                    current_severity = severity
                    break
            current = None
            continue

        if current is not None:
            current.lines.append(line)

    return findings


def check_finding_ids(findings, diagnostics):
    if not findings:
        diagnostics.warn(
            "relatorio sem nenhum finding R-XX - possivel, mas raro: confira se a "
            "verificacao realmente aconteceu"
        )
        return

    seen = {}
    for finding in findings:
        if finding.id in seen:
            diagnostics.error(
                "{} duplicado: linhas {} e {}".format(
                    finding.id, seen[finding.id], finding.line
                )
            )
            continue
        seen[finding.id] = finding.line

    numbers = sorted(int(identifier.split("-")[1]) for identifier in seen)
    if numbers and numbers[0] != 1:
        diagnostics.error(
            "numeracao de findings comeca em R-{:02d} - cada relatorio recomeca em "
            "R-01".format(numbers[0])
        )
    for position, number in enumerate(numbers, start=1):
        if number != position:
            diagnostics.error(
                "sequencia de findings com buraco: esperado R-{:02d}, encontrado "
                "R-{:02d}".format(position, number)
            )
            break


def check_finding_evidence(findings, diagnostics):
    for finding in findings:
        evidence = None
        for line in finding.lines:
            field = parse_field(line)
            if field and field[0].lower().startswith("evid"):
                evidence = field[1]
                break

        if evidence is None:
            diagnostics.error(
                "{} (linha {}): sem campo '**Evidência:**'".format(
                    finding.id, finding.line
                )
            )
            continue

        if has_file_line(evidence):
            continue

        if is_absence_claim(evidence) or is_absence_claim(finding.text):
            continue

        diagnostics.error(
            "{} (linha {}): evidencia sem citacao arquivo:linha - '{}'".format(
                finding.id, finding.line, evidence.strip() or "(vazia)"
            )
        )


def read_recommendation(lines, mask, diagnostics):
    value, index = find_recommendation(lines, mask)
    if index is not None:
        if "/" in value or not value:
            diagnostics.error(
                "linha {}: recomendacao final ainda no placeholder - escolha um "
                "valor de {}".format(index + 1, " / ".join(RECOMMENDATION_VOCAB))
            )
            return None
        if value not in RECOMMENDATION_VOCAB:
            diagnostics.error(
                "linha {}: recomendacao final '{}' fora do vocabulario {}".format(
                    index + 1, value, " / ".join(RECOMMENDATION_VOCAB)
                )
            )
            return None
        return value

    diagnostics.error("recomendacao final ausente: campo '**Recomendação final:**'")
    return None


def round_number(path):
    """Round pelo sufixo do arquivo: sem sufixo e round 1."""
    match = ROUND_SUFFIX.search(path.name)
    return int(match.group(1)) if match else 1


def accepted_after_ceiling(path, lines, mask, recommendation, blockers, diagnostics):
    """Bloqueante rebaixado pelo usuario depois do teto de rounds.

    Vale so a partir do round 3, so com 'Aprovado com ressalvas', e so se a
    secao 'Decisao do usuario' cita cada Bloqueante e traz a fala dele entre
    aspas. O verificador nao rebaixa: o finding fica com a severidade que ele
    deu, e a decisao registrada e o que explica a recomendacao.
    """
    section, _ = section_of(lines, mask, ("decisão do usuário", "decisao do usuario"))
    if section is None:
        return False
    title = strip_decoration(HEADING.match(section[0]).group("text")).lower()
    if not title.startswith(("decisão do usuário", "decisao do usuario")):
        return False
    if recommendation == "Bloqueado":
        # Nada e rebaixado: a secao so registra a decisao (parcial ou ainda por
        # vir). Antes do teto, e so aviso - checagem nova nasce como WARN.
        if round_number(path) < CEILING_ROUND:
            diagnostics.warn(
                "secao 'Decisão do usuário' no round {}: o usuario rebaixa "
                "Bloqueante so a partir do round 3".format(round_number(path))
            )
        return False
    if round_number(path) < CEILING_ROUND:
        diagnostics.error(
            "secao 'Decisão do usuário' no round {}: o usuario rebaixa Bloqueante "
            "so a partir do round 3 - antes disso, corrigir e revisar "
            "de novo".format(round_number(path))
        )
        return True
    if recommendation != "Aprovado com ressalvas":
        return False
    text = "\n".join(section)
    missing = [f.id for f in blockers if f.id not in text]
    if missing:
        diagnostics.error(
            "secao 'Decisão do usuário' nao cita {} - cada Bloqueante rebaixado "
            "precisa da decisao registrada".format(", ".join(missing))
        )
        return True
    if not USER_SPEECH.search(text):
        diagnostics.error(
            "secao 'Decisão do usuário' sem a fala do usuario entre aspas - o "
            "rebaixamento de Bloqueante registra o que ele disse, nao um resumo"
        )
        return True
    return True


def check_coherence(path, lines, mask, recommendation, findings, diagnostics):
    if recommendation is None:
        return

    blockers = [f for f in findings if getattr(f, "severity", None) == "Bloqueante"]

    if blockers and accepted_after_ceiling(
        path, lines, mask, recommendation, blockers, diagnostics
    ):
        blockers = []

    if blockers and recommendation != "Bloqueado":
        diagnostics.error(
            "incoerencia de severidade: {} finding(s) Bloqueante(s) ({}) e "
            "recomendacao '{}' - Bloqueante aberto exige 'Bloqueado'".format(
                len(blockers),
                ", ".join(f.id for f in blockers),
                recommendation,
            )
        )

    if recommendation == "Aprovado" and findings:
        diagnostics.error(
            "incoerencia de severidade: recomendacao 'Aprovado' com {} finding(s) "
            "aberto(s) ({}) - use 'Aprovado com ressalvas'".format(
                len(findings), ", ".join(f.id for f in findings)
            )
        )


def check_coverage(lines, mask, diagnostics):
    """Evidence-or-zero: entrada coberta cita arquivo:linha e reproduz a assercao.

    Os dois campos respondem perguntas diferentes: `arquivo:linha` diz onde
    olhar, a assercao diz o que foi verificado. Nome de teste declara intencao e
    diverge da assercao com frequencia - e assim que um teste que so confere
    `status == 200` passa por cobertura de um cenario sobre estoque.

    A assercao e exigida so em RN e CA. Conformidade de ADR e estrutural - a
    evidencia e o arquivo onde a decisao esta materializada, nao uma expressao
    de teste.
    """
    for label, keywords in COVERAGE_SECTIONS:
        section, offset = section_of(lines, mask, keywords)
        if section is None:
            continue

        entries = []
        current = None
        for position, line in enumerate(section):
            heading = HEADING.match(line)
            if heading:
                entry = ENTRY_HEADING.match(line)
                if entry:
                    current = Block(
                        entry.group("id"),
                        offset + position + 1,
                        len(heading.group("hashes")),
                    )
                    entries.append(current)
                else:
                    current = None
                continue
            if current is not None:
                current.lines.append(line)

        for entry in entries:
            body = entry.text
            if not any(mark in body for mark in COVERED):
                continue
            if any(mark in body for mark in NOT_COVERED):
                continue
            if not has_file_line(body):
                diagnostics.error(
                    "{} ({}, linha {}): marcado como coberto sem citacao arquivo:linha "
                    "- nome de teste nao e evidencia".format(entry.id, label, entry.line)
                )
                continue
            if label in ASSERTION_REQUIRED and not ASSERTION_FIELD.search(body):
                diagnostics.error(
                    "{} ({}, linha {}): marcado como coberto sem campo "
                    "'**Asserção:**' - arquivo:linha diz onde olhar, a assercao diz "
                    "o que foi verificado".format(entry.id, label, entry.line)
                )


def check_matrix(lines, mask, diagnostics):
    """Formato enxuto: a matriz de cobertura e uma tabela, uma linha por ID.

    Linha marcada com visto (sem marca de parcial ou ausente) precisa de
    `arquivo:linha` na coluna de evidencia e, salvo ADR e UI, da assercao
    reproduzida na coluna propria. Travessao na coluna de assercao conta como
    vazio: e assim que uma linha sem prova se disfarca de preenchida.
    """
    section, offset = section_of(lines, mask, MATRIX_KEYWORDS)
    if section is None:
        return
    columns = None
    for position, line in enumerate(section):
        number = offset + position + 1
        if not TABLE_ROW.match(line):
            continue
        cells = table_cells(line)
        if columns is None:
            normalized = [strip_decoration(cell).lower() for cell in cells]
            find = lambda prefix: next(
                (i for i, cell in enumerate(normalized) if cell.startswith(prefix)), None)
            columns = {"evidence": find("evid"), "assertion": find("asser"),
                       "status": find("status")}
            missing = [label for key, label in (("evidence", "Evidência"),
                                                 ("assertion", "Asserção"))
                       if columns[key] is None]
            if missing:
                diagnostics.error(
                    "Matriz de cobertura (linha {}): sem a coluna {} - "
                    "arquivo:linha diz onde olhar, a assercao diz o que foi "
                    "verificado".format(number, " e ".join("'{}'".format(m) for m in missing))
                )
                return
            continue
        identifier = strip_decoration(cells[0]) if cells else ""
        # Sem coluna de status, ou linha mais curta que o cabecalho, a marca e
        # procurada na linha inteira.
        index = columns["status"]
        status = cells[index] if index is not None and index < len(cells) else line
        if not any(mark in status for mark in COVERED):
            continue
        if any(mark in status for mark in NOT_COVERED):
            continue
        if not has_file_line(cell(cells, columns["evidence"])):
            diagnostics.error(
                "{} (Matriz de cobertura, linha {}): marcado como coberto sem citacao "
                "arquivo:linha - nome de teste nao e evidencia".format(identifier, number)
            )
            continue
        if STRUCTURAL_ID.match(identifier):
            continue
        if strip_decoration(cell(cells, columns["assertion"])) in NO_ASSERTION:
            diagnostics.error(
                "{} (Matriz de cobertura, linha {}): marcado como coberto sem a "
                "assercao reproduzida - arquivo:linha diz onde olhar, a assercao diz "
                "o que foi verificado".format(identifier, number)
            )


def cell(cells, index):
    """Celula `index` da linha; vazia quando a coluna nao existe ou a linha e
    mais curta que o cabecalho."""
    return cells[index] if index is not None and index < len(cells) else ""


def table_cells(line):
    """Celulas de uma linha de tabela markdown, sem as bordas."""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def check_sensor(lines, mask, findings, diagnostics):
    """Sensor de discriminacao: mutante sobrevivente exige finding Bloqueante,
    ou Importante quando a coluna RN/CA da linha diz que nenhuma regra da
    tarefa fixa aquele ponto.

    Secao ausente e WARN, nao ERROR: ha projeto legitimo sem suite executavel, e
    o gate nao inventa bloqueio onde nao ha o que medir.
    """
    section, offset = section_of(
        lines, mask, ("sensor de discriminação", "sensor de discriminacao", "sensor do delta")
    )
    if section is None:
        diagnostics.warn(
            "secao 'Sensor de discriminação' ausente - sem ela nao da para saber se "
            "os testes discriminam comportamento"
        )
        return

    blockers = {
        finding.id
        for finding in findings
        if getattr(finding, "severity", None) == "Bloqueante"
    }
    importants = {
        finding.id
        for finding in findings
        if getattr(finding, "severity", None) == "Importante"
    }

    # Tabela no formato com a coluna RN/CA: sobrevivente em ponto que nenhuma
    # RN/CA da tarefa fixa (travessao, e so ele) pode ser Importante. Celula
    # vazia nao conta: coluna esquecida em branco nao rebaixa ninguem.
    # Sem a coluna (formato anterior), todo sobrevivente segue Bloqueante.
    rule_index = None

    for position, line in enumerate(section):
        if TABLE_ROW.match(line) and not SURVIVOR_ROW.match(line):
            cells = table_cells(line)
            normalized = [cell.lower().replace(" ", "") for cell in cells]
            if RULE_COLUMN in normalized:
                rule_index = normalized.index(RULE_COLUMN)
            continue
        if not SURVIVOR_ROW.match(line):
            continue
        accepted = blockers
        kind = "Bloqueante"
        if rule_index is not None:
            cells = table_cells(line)
            if rule_index < len(cells) and cells[rule_index] == NO_RULE:
                accepted = blockers | importants
                kind = "Bloqueante nem Importante"
        referenced = REFERENCED_FINDING.findall(line)
        if not referenced:
            diagnostics.error(
                "Sensor de discriminação (linha {}): mutante sobrevivente sem R-XX "
                "correspondente - sobrevivente e Bloqueante".format(
                    offset + position + 1
                )
            )
            continue
        if not any(identifier in accepted for identifier in referenced):
            diagnostics.error(
                "Sensor de discriminação (linha {}): mutante sobrevivente aponta "
                "para {}, que nao e {}".format(
                    offset + position + 1, ", ".join(referenced), kind
                )
            )


def check_round(path, lines, mask, diagnostics):
    if round_number(path) < 2:
        return
    if not any(
        REVIEWED_COMMIT.search(line) for index, line in enumerate(lines) if not mask[index]
    ):
        diagnostics.warn(
            "round {} sem o campo '**Commit revisado:**' no cabecalho - sem ele o "
            "round seguinte nao sabe de onde parte o delta".format(round_number(path))
        )
    section, _ = section_of(lines, mask, ("round anterior",))
    if section is None:
        diagnostics.warn(
            "arquivo com sufixo de round sem secao 'Round anterior' - sem ela nao da "
            "para saber o que foi resolvido"
        )


def check_placeholders(lines, mask, diagnostics):
    for number, snippet in find_placeholders(lines, mask):
        diagnostics.error(
            "linha {}: placeholder de template nao preenchido: {}".format(
                number, snippet
            )
        )


def validate(path, diagnostics):
    lines = unwrap_envelope(read_lines(path))
    mask = fence_mask(lines)

    findings = collect_findings(lines, mask, diagnostics)
    check_finding_ids(findings, diagnostics)
    check_finding_evidence(findings, diagnostics)

    recommendation = read_recommendation(lines, mask, diagnostics)
    check_coherence(path, lines, mask, recommendation, findings, diagnostics)

    check_coverage(lines, mask, diagnostics)
    check_matrix(lines, mask, diagnostics)
    check_sensor(lines, mask, findings, diagnostics)
    check_round(path, lines, mask, diagnostics)
    check_placeholders(lines, mask, diagnostics)


def main(argv=None):
    enable_utf8_output()
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Valida um relatorio de review do pipeline SDD."
    )
    parser.add_argument("target", nargs="?", help="arquivo ou diretorio do relatorio")
    parser.add_argument("--root", default=".", help="raiz do projeto consumidor")
    parser.add_argument("--strict", action="store_true", help="promove warning a erro")
    args = parser.parse_args(argv)

    try:
        path = resolve_target(
            args.target,
            args.root,
            ["docs/reviews", "."],
            ["REVIEW-*.md", "*.md"],
            "relatorio de review",
        )
    except UsageError as exc:
        return fail_usage(SCRIPT, str(exc))

    diagnostics = Diagnostics()
    try:
        validate(path, diagnostics)
    except UsageError as exc:
        return fail_usage(SCRIPT, str(exc))

    return finish(SCRIPT, path, diagnostics, strict=args.strict)


if __name__ == "__main__":
    sys.exit(main())
