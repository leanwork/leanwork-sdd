#!/usr/bin/env python3
"""Gate do relatorio de review do pipeline SDD Leanwork.

Fecha os modos pelos quais um relatorio aprova sem ter verificado nada:
placeholder nao preenchido, recomendacao incoerente com a severidade dos
findings, e cobertura marcada com visto sem evidencia.

Estrutura de referencia:
`skills/reviewer-leanwork/references/review-template.md`.

Evidence-or-zero: em `Cobertura por RN`, `Cobertura por CA` e `Verificação da
Decisão Arquitetural`, uma entrada marcada como coberta precisa citar
`arquivo:linha`. Nome de metodo de teste sozinho descreve intencao, nao
comportamento verificado - e nao conta como evidencia.

Excecao de ausencia objetiva
----------------------------
Um finding pode nao ter `arquivo:linha` quando aponta a ausencia de algo: nao
existe onde citar. A excecao e reconhecida de forma estreita, de proposito - ela
e a brecha por onde um relatorio preguicoso passaria. Para valer, a evidencia
precisa reunir as duas coisas:

  1. uma marca de ausencia do vocabulario fechado em ABSENCE_MARKERS
  2. o alvo ausente, nomeado - um ID do pipeline ou um caminho de arquivo

"Nao verificado", "nao deu tempo" ou "ausente" sozinho nao passam.

Regras da 2.3.0
---------------
- `Cobertura por CA` marcada como coberta responde, no campo
  `**Falharia se a afirmação fosse falsa?**`, com sim ou nao e o motivo.
- `Exemplos próprios`: linha que quebrou aponta um R-XX Bloqueante. Secao
  ausente e WARN, como a do sensor.
- `Fechamento`: escrito pelo orquestrador depois da correcao, no lugar do round
  2 com verificador. Cada Bloqueante tem uma linha com o commit que o corrige,
  a prova e o resultado; `**Testes rodados:**` registra o comando. Resultado
  vermelho e WARN: vai ao usuario, a branch nao integra. `Importante` com
  `**Corrigir antes de integrar:** sim` segue a mesma regra, e so ele pode ser
  adiado, com as palavras do usuario na coluna da prova. `review_closed()` diz
  se o relatorio esta fechado, e status/trace o leem.

- `> **Commit revisado:** \`hash\`` no cabecalho: a ponta da branch que o
  verificador leu. Ausente e WARN (relatorio anterior nao tem).
- Com `--integrate REF`, rodado antes do merge: finding que segura a integracao
  ainda aberto e ERROR, e codigo que mudou em REF depois do commit conferido
  tambem. O commit conferido e o de `**Testes rodados:**` no Fechamento ou, sem
  ele, o revisado. `docs/` e `*.md` nao contam.
- Ainda com `--integrate`: todo `Importante` tem linha no Fechamento, corrigido ou
  adiado com as palavras do usuario; e correcao que mexeu em codigo de producao tem
  `**Review da correção:**` com um commit que a contenha, ou a dispensa do usuario.
  So antes do merge: relatorio ja integrado nao e cobrado por isso.
- Ainda com `--integrate`: todo finding fica numa secao de severidade reconhecida.
  Fora dela a severidade seria herdada da secao anterior, ou nenhuma, e um
  Bloqueante passaria sem ser visto.

Uso:
    python scripts/validate_review.py [alvo] [--root DIR] [--integrate REF] [--strict]

Exit: 0 aprovado, 1 erro de conteudo, 2 erro de uso.
"""

import argparse
import re
import subprocess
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
    plain,
    read_lines,
    resolve_target,
    strip_decoration,
    unwrap_envelope,
)

SCRIPT = "validate_review"

# Sem acento: o titulo passa por `plain()`. O plural de "sugestao" nao contem o
# singular, entao os dois entram.
SEVERITY_SECTIONS = (
    ("Bloqueante", ("bloqueante",)),
    ("Importante", ("importante",)),
    ("Sugestão", ("sugestao", "sugestoes")),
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
WOULD_FAIL_FIELD = re.compile(
    r"\*\*Falharia se a afirma[çc][ãa]o fosse falsa\?\*\*\s*(?P<value>\S.*)$", re.IGNORECASE
)
TABLE_ROW = re.compile(r"^\s*\|(?P<cells>.*)\|\s*$")
TABLE_RULE = re.compile(r"^\s*\|[\s:|-]+\|\s*$")
COMMIT_HASH = re.compile(r"\b[0-9a-f]{7,40}\b")
FIX_FIRST_LINE = re.compile(r"\*\*Corrigir antes de integrar:\*\*\s*sim\b", re.IGNORECASE)
USER_WORDS = re.compile(r"usu[áa]rio:\s*[\"“].+[\"”]", re.IGNORECASE)
TESTS_RUN_LINE = re.compile(r"\*\*Testes rodados:\*\*\s*\S")
CORRECTION_REVIEW = re.compile(r"\*\*Review da corre[çc][ãa]o:\*\*(?P<value>.*)$", re.IGNORECASE)
CLOSED_OK = "✅"
CLOSED_FAIL = "❌"


def table_rows(section):
    """Celulas das linhas de tabela de uma secao, sem cabecalho nem regua."""
    rows = []
    header_seen = False
    for line in section or []:
        if TABLE_RULE.match(line):
            header_seen = True
            continue
        found = TABLE_ROW.match(line)
        if found and header_seen:
            rows.append([cell.strip() for cell in found.group("cells").split("|")])
        elif not found:
            header_seen = False
    return rows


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
    severity_level = 0
    # Titulo da secao atual quando ele nao diz a severidade; None quando diz.
    unknown_section = ""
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
                current.unknown_section = unknown_section
                findings.append(current)
                continue

            title = plain(strip_decoration(heading.group("text")))
            for severity, keywords in SEVERITY_SECTIONS:
                if any(word in title for word in keywords):
                    current_severity = severity
                    severity_level = len(heading.group("hashes"))
                    unknown_section = None
                    break
            else:
                # Subtitulo dentro da secao de severidade nao muda nada.
                if unknown_section is not None or len(heading.group("hashes")) <= severity_level:
                    unknown_section = strip_decoration(heading.group("text"))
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


def check_coherence(recommendation, findings, diagnostics):
    if recommendation is None:
        return

    blockers = [f for f in findings if getattr(f, "severity", None) == "Bloqueante"]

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
    current_format = section_of(lines, mask, ("exemplos próprios", "exemplos proprios"))[0] is not None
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
            if label == "Cobertura por CA":
                check_would_fail(entry, diagnostics, current_format)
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


def check_would_fail(entry, diagnostics, current_format=True):
    """CA coberto diz se o teste falharia com a afirmacao falsa - e diz que sim.

    Relatorio anterior a 2.3.0 (sem a secao 'Exemplos próprios') recebe so WARN
    pela falta do campo: o Fechamento escrito sobre ele nao pode reprovar por uma
    regra que nao existia quando o verificador rodou.
    """
    answer = None
    for line in entry.lines:
        found = WOULD_FAIL_FIELD.search(line)
        if found:
            answer = strip_decoration(found.group("value")).lower()
            break
    if answer is None:
        (diagnostics.error if current_format else diagnostics.warn)(
            "{} (Cobertura por CA, linha {}): marcado como coberto sem "
            "'**Falharia se a afirmação fosse falsa?**' - sim ou não, com o "
            "motivo".format(entry.id, entry.line)
        )
    elif answer.startswith(("não", "nao")):
        diagnostics.error(
            "{} (Cobertura por CA, linha {}): marcado como coberto, mas o teste "
            "nao falharia com a afirmacao falsa - e cobertura parcial, com "
            "finding".format(entry.id, entry.line)
        )


def check_own_examples(lines, mask, findings, diagnostics):
    """Exemplo proprio que quebrou a regra aponta um Bloqueante."""
    section, offset = section_of(lines, mask, ("exemplos próprios", "exemplos proprios"))
    if section is None:
        diagnostics.warn(
            "secao 'Exemplos próprios' ausente - sem ela nao da para saber se a "
            "regra foi provada fora dos casos que alguem lembrou"
        )
        return
    blockers = {f.id for f in findings if getattr(f, "severity", None) == "Bloqueante"}
    for cells in table_rows(section):
        broke = cells[-1] if cells else ""
        if not broke.lower().startswith(("sim", "❌")):
            continue
        referenced = REFERENCED_FINDING.findall(broke)
        if not any(identifier in blockers for identifier in referenced):
            diagnostics.error(
                "Exemplos próprios: '{}' quebrou a regra e nao aponta um R-XX "
                "Bloqueante - regra quebrada por exemplo executado e comportamento "
                "errado demonstrado".format(" | ".join(cells))
            )


def must_fix(finding):
    """Segura a integracao: Bloqueante, ou Importante de comportamento errado."""
    severity = getattr(finding, "severity", None)
    if severity == "Bloqueante":
        return True
    return severity == "Importante" and any(
        FIX_FIRST_LINE.search(line) for line in finding.lines
    )


def row_postponed(finding, row):
    """Adiado pelo usuario: so vale para Importante, com as palavras dele."""
    _, proof, result = row
    return (
        getattr(finding, "severity", None) != "Bloqueante"
        and "adiado" in result.lower()
        and bool(USER_WORDS.search(proof))
    )


def row_closed(finding, row):
    if row is None:
        return False
    if row_postponed(finding, row):
        return True
    commit, proof, result = row
    return bool(COMMIT_HASH.search(commit) and proof.strip(" `-—") and CLOSED_OK in result)


def pending_fixes(lines, mask):
    """IDs dos findings que ainda seguram a integracao."""
    rows, _ = closure_rows(lines, mask)
    return [
        f.id
        for f in collect_findings(lines, mask, Diagnostics())
        if must_fix(f) and not row_closed(f, (rows or {}).get(f.id))
    ]


def closure_rows(lines, mask):
    """{R-XX: (commit, prova, resultado)} da secao Fechamento, ou None sem ela."""
    section, _ = section_of(lines, mask, ("fechamento",))
    if section is None:
        return None, None
    rows = {}
    for cells in table_rows(section):
        if len(cells) < 4:
            continue
        found = REFERENCED_FINDING.search(cells[0])
        if found:
            rows[found.group(0)] = (cells[1], cells[2], cells[3])
    return rows, section


def check_closure(lines, mask, recommendation, findings, diagnostics):
    rows, section = closure_rows(lines, mask)
    if rows is None:
        return
    if not rows and recommendation != "Bloqueado" and not any(must_fix(f) for f in findings):
        diagnostics.warn("secao 'Fechamento' sem nenhuma linha de finding - nada a fechar")
    if not any(TESTS_RUN_LINE.search(line) for line in section):
        diagnostics.error(
            "Fechamento sem '**Testes rodados:**' - o comando, o resultado e o commit "
            "em que rodaram"
        )
    known = {f.id for f in findings}
    for identifier in rows:
        if identifier not in known:
            diagnostics.error("Fechamento cita {}, que nao e finding deste relatorio".format(identifier))
    for finding in findings:
        # Correcao opcional, pedida pelo usuario: sem a linha, nada a cobrar; com
        # ela, commit, prova e resultado valem como nos outros.
        if not must_fix(finding) and finding.id not in rows:
            continue
        row = rows.get(finding.id)
        if row is None:
            diagnostics.error(
                "Fechamento sem linha para {} ({})".format(finding.id, finding.severity)
            )
            continue
        if row_postponed(finding, row):
            continue
        if "adiado" in row[2].lower():
            diagnostics.error(
                "Fechamento de {}: so Importante pode ser adiado, e com as palavras do "
                "usuario na coluna da prova (usuário: \"...\")".format(finding.id)
            )
            continue
        commit, proof, result = row
        if not COMMIT_HASH.search(commit):
            diagnostics.error("Fechamento de {}: sem o commit que corrige".format(finding.id))
        if not proof.strip(" `-—"):
            diagnostics.error("Fechamento de {}: sem a prova (o teste que agora falharia)".format(finding.id))
        if CLOSED_FAIL in result:
            diagnostics.warn(
                "Fechamento de {}: a prova continua falhando - vai ao usuario, a "
                "branch nao integra".format(finding.id)
            )
        elif CLOSED_OK not in result:
            diagnostics.error(
                "Fechamento de {}: resultado sem ✅ ou ❌".format(finding.id)
            )


def review_closed(lines, mask):
    """True quando ha Bloqueante e tudo que segura a integracao esta fechado."""
    findings = collect_findings(lines, mask, Diagnostics())
    if not any(getattr(f, "severity", None) == "Bloqueante" for f in findings):
        return False
    return not pending_fixes(lines, mask)


def check_sensor(lines, mask, findings, diagnostics):
    """Sensor de discriminacao: mutante sobrevivente exige finding que o registre,
    Importante ou Bloqueante.

    Secao ausente e WARN, nao ERROR: ha projeto legitimo sem suite executavel, e
    o gate nao inventa bloqueio onde nao ha o que medir.
    """
    section, offset = section_of(lines, mask, ("sensor de discriminação", "sensor de discriminacao"))
    if section is None:
        diagnostics.warn(
            "secao 'Sensor de discriminação' ausente - sem ela nao da para saber se "
            "os testes discriminam comportamento"
        )
        return

    accepted = {
        finding.id
        for finding in findings
        if getattr(finding, "severity", None) in ("Bloqueante", "Importante")
    }

    for position, line in enumerate(section):
        if not SURVIVOR_ROW.match(line):
            continue
        referenced = REFERENCED_FINDING.findall(line)
        if not referenced:
            diagnostics.error(
                "Sensor de discriminação (linha {}): mutante sobrevivente sem R-XX "
                "correspondente - sobrevivente e no minimo Importante".format(
                    offset + position + 1
                )
            )
            continue
        if not any(identifier in accepted for identifier in referenced):
            diagnostics.error(
                "Sensor de discriminação (linha {}): mutante sobrevivente aponta "
                "para {}, que nao e Importante nem Bloqueante".format(
                    offset + position + 1, ", ".join(referenced)
                )
            )


REVIEWED_LINE = re.compile(r"\*\*Commit revisado:\*\*(?P<value>.*)$")


def reviewed_commit(lines):
    for line in lines:
        found = REVIEWED_LINE.search(line)
        if found:
            commit = COMMIT_HASH.search(found.group("value"))
            return commit.group(0) if commit else None
    return None


def check_reviewed_commit(lines, diagnostics):
    if reviewed_commit(lines) is None:
        diagnostics.warn(
            "cabecalho sem '**Commit revisado:**' com o hash - sem ele nao da para "
            "conferir que o codigo integrado e o que foi lido"
        )


def git(root, *args):
    """Saida do git, ou None sem git ou em erro."""
    try:
        done = subprocess.run(
            ["git", "-C", str(root), "-c", "core.quotepath=off"] + list(args),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            universal_newlines=True, encoding="utf-8", errors="replace",
        )
    except OSError:
        return None
    return done.stdout if done.returncode == 0 else None


def production_files(names):
    """Arquivos que nao sao documento nem teste."""
    from check_tests import TEST_PATH

    return [
        n for n in names
        if n and not n.startswith("docs/") and not n.endswith(".md") and not TEST_PATH.search(n)
    ]


def check_severity_sections(findings, diagnostics):
    """Finding fora de secao de severidade: o gate nao sabe se ele segura o merge."""
    unknown = [f for f in findings if f.unknown_section is not None]
    if unknown:
        diagnostics.error(
            "finding sem severidade reconhecida: {} - mover para uma secao "
            "'### Bloqueantes', '### Importantes' ou '### Sugestões'".format(
                ", ".join("{} (secao '{}')".format(f.id, f.unknown_section) for f in unknown)
            )
        )


def check_untreated(lines, mask, rows, waiting, diagnostics):
    """Importante sem destino: nem corrigido, nem adiado pelo usuario."""
    untreated = [
        f.id for f in collect_findings(lines, mask, Diagnostics())
        if getattr(f, "severity", None) == "Importante"
        and f.id not in (rows or {}) and f.id not in waiting
    ]
    if untreated:
        diagnostics.error(
            "{}: Importante sem linha no Fechamento - corrigir antes de integrar, ou "
            "registrar adiado com as palavras do usuario".format(", ".join(untreated))
        )


def check_correction_review(rows, section, root, diagnostics):
    """Correcao que mexeu em producao foi lida por outro contexto."""
    touched = {}
    for commit_cell, _, _ in (rows or {}).values():
        for commit in COMMIT_HASH.findall(commit_cell):
            names = git(root, "show", "--name-only", "--format=", commit)
            files = production_files((names or "").split("\n"))
            if files:
                touched[commit] = files
    if not touched:
        return
    value = None
    for line in section:
        found = CORRECTION_REVIEW.search(line)
        if found:
            value = found.group("value")
    if value is None:
        diagnostics.error(
            "correcao mexeu em producao ({}) sem '**Review da correção:**' no "
            "Fechamento".format(", ".join(sorted({n for f in touched.values() for n in f})[:10]))
        )
        return
    if USER_WORDS.search(value):
        return
    if CLOSED_FAIL in value or CLOSED_OK not in value:
        diagnostics.error("Review da correção sem ✅: o problema achado ainda segura a integracao")
        return
    reviewed = COMMIT_HASH.findall(value)
    missing = [
        commit for commit in touched
        if not any(git(root, "merge-base", "--is-ancestor", commit, tip) is not None
                   for tip in reviewed)
    ]
    if missing:
        diagnostics.error(
            "Review da correção nao cobre {}: citar o commit da ponta que foi "
            "lida".format(", ".join(missing))
        )


def check_integration(lines, mask, ref, root, diagnostics):
    """O que vai para a base e o que foi conferido, e nada ficou por corrigir."""
    check_severity_sections(collect_findings(lines, mask, Diagnostics()), diagnostics)
    waiting = pending_fixes(lines, mask)
    if waiting:
        diagnostics.error(
            "{} ainda segura(m) a integracao: sem linha fechada no Fechamento".format(
                ", ".join(waiting)
            )
        )
    rows, section = closure_rows(lines, mask)
    failing = [i for i, row in (rows or {}).items() if CLOSED_FAIL in row[2] and i not in waiting]
    if failing:
        diagnostics.error(
            "{}: a prova continua falhando no Fechamento".format(", ".join(failing))
        )
    check_untreated(lines, mask, rows, waiting, diagnostics)
    check_correction_review(rows, section or [], root, diagnostics)
    commits = [reviewed_commit(lines)]
    for line in section or []:
        if TESTS_RUN_LINE.search(line):
            commits = COMMIT_HASH.findall(line) or commits
    if commits == [None]:
        return
    # A linha pode citar mais de um commit, em qualquer ordem (suites diferentes):
    # basta que um deles tenha o mesmo codigo da ponta.
    for checked in reversed(commits):
        names = git(root, "diff", "--name-only", checked, ref)
        if names is None:
            diagnostics.error(
                "nao foi possivel comparar o commit conferido ({}) com {}".format(checked, ref)
            )
            return
        found = [
            n for n in names.split("\n")
            if n and not n.startswith("docs/") and not n.endswith(".md")
        ]
        if not found:
            return
        if checked == commits[-1]:
            changed = found
    checked = commits[-1]
    if changed:
        diagnostics.error(
            "codigo mudou depois do commit conferido ({}): {} - fazer o Fechamento "
            "dessas mudancas, ou uma review nova".format(checked, ", ".join(changed[:10]))
        )


def check_round(path, lines, mask, diagnostics):
    if not re.search(r"-round\d+", path.name, re.IGNORECASE):
        return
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


def validate(path, diagnostics, integrate=None, root="."):
    lines = unwrap_envelope(read_lines(path))
    mask = fence_mask(lines)

    findings = collect_findings(lines, mask, diagnostics)
    check_finding_ids(findings, diagnostics)
    check_finding_evidence(findings, diagnostics)

    recommendation = read_recommendation(lines, mask, diagnostics)
    check_coherence(recommendation, findings, diagnostics)

    check_coverage(lines, mask, diagnostics)
    check_sensor(lines, mask, findings, diagnostics)
    check_own_examples(lines, mask, findings, diagnostics)
    check_closure(lines, mask, recommendation, findings, diagnostics)
    check_round(path, lines, mask, diagnostics)
    check_reviewed_commit(lines, diagnostics)
    if integrate is not None:
        check_integration(lines, mask, integrate, root, diagnostics)
    check_placeholders(lines, mask, diagnostics)


def main(argv=None):
    enable_utf8_output()
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Valida um relatorio de review do pipeline SDD."
    )
    parser.add_argument("target", nargs="?", help="arquivo ou diretorio do relatorio")
    parser.add_argument("--root", default=".", help="raiz do projeto consumidor")
    parser.add_argument("--integrate", default=None, metavar="REF",
                        help="antes do merge: confere que REF e o codigo revisado")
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
        validate(path, diagnostics, args.integrate, args.root)
    except UsageError as exc:
        return fail_usage(SCRIPT, str(exc))

    return finish(SCRIPT, path, diagnostics, strict=args.strict)


if __name__ == "__main__":
    sys.exit(main())
