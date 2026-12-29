#!/usr/bin/env python3
"""Gate do PRD do pipeline SDD Leanwork: aprovacao registrada e rastro da origem.

O PRD alimenta o plano, o review e a matriz de rastreabilidade. Este gate fecha
tres modos de ele sair sem dono: aprovacao que o usuario nao deu, resposta do
usuario que nenhum criterio carrega e premissa que ninguem confirmou.

Rascunho (`**Status:** Rascunho` ou `Em revisao`) so recebe avisos. PRD com
`**Status:** Aprovado` e verificado de verdade:

- `**Aprovacao:** AAAA-MM-DD - usuario: "palavras do usuario"` presente. A
  aprovacao que o usuario nao deu nunca e escrita, e o plano nao parte sem ela
- secoes obrigatorias, ao menos uma `RN-XX` e um `CA-XX` definidos
- nenhuma premissa `⚠️` aberta: cada uma vira pergunta respondida, delegada
  (registrada em Respostas) ou item de fora do escopo
- secao `Respostas` presente; cada resposta cita a RN/CA que a carrega, ou
  `fora do escopo`, ou `delegada`; todo ID citado existe no PRD
- sem placeholder de template

Uso:
    python scripts/validate_prd.py [alvo] [--root DIR] [--strict]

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
    fence_mask,
    find_placeholders,
    finish,
    read_lines,
    resolve_target,
    strip_decoration,
    unwrap_envelope,
)
from validate_ids import CA_DEFINITION, RN_DEFINITION

SCRIPT = "validate_prd"

STATUS_LINE = re.compile(r"^[>\s]*\*\*Status:\*\*\s*(?P<value>.*?)\s*$")
APPROVAL_LINE = re.compile(r"^[>\s]*\*\*Aprova[çc][ãa]o:\*\*\s*(?P<value>.*?)\s*$")
APPROVAL_VALUE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})\s*[—–-]+\s*usu[aá]rio:\s*[\"“«](?P<words>[^\"”»]+)[\"”»]\s*$",
    re.IGNORECASE,
)
SECTION = re.compile(r"^##\s+(?:\d+\.\s+)?(?P<title>.+?)\s*(?:\*.*)?$")
ITEM = re.compile(r"^\s*[-*]\s+(?P<text>.*)$")
ID_TOKEN = re.compile(r"\b(?:RN|CA)-\d{2,}\b")
QUOTE = re.compile(r"[\"“«]")
OPEN_PREMISE = re.compile(r"⚠️?\s*\**\s*Premissa", re.IGNORECASE)
OPEN_QUESTION = re.compile(r"^\s*[-*]\s*\[ \]")

STATUS_VOCAB = ("Rascunho", "Em revisão", "Aprovado")
REQUIRED_TITLES = (
    ("Problema", "problema"),
    ("Objetivo", "objetivo"),
    ("Escopo", "escopo"),
    ("Regras de negócio", "regras de neg"),
    ("Critérios de aceite", "critérios de aceite"),
    ("Riscos", "riscos"),
)


def header_fields(lines, mask):
    """(status, aprovacao) do cabecalho, ou None quando a linha nao existe."""
    status = approval = None
    for index, line in enumerate(lines):
        if mask[index]:
            continue
        found = STATUS_LINE.match(line)
        if found and status is None:
            status = strip_decoration(found.group("value"))
        found = APPROVAL_LINE.match(line)
        if found and approval is None:
            approval = strip_decoration(found.group("value"))
    return status, approval


def approval_recorded(lines, mask):
    """True quando a aprovacao tem data e as palavras do usuario."""
    _, approval = header_fields(lines, mask)
    return bool(approval and APPROVAL_VALUE.match(approval))


def prd_approval_problem(path):
    """Motivo pelo qual o PRD nao pode alimentar um plano, ou None se aprovado."""
    lines = unwrap_envelope(read_lines(path))
    mask = fence_mask(lines)
    status, approval = header_fields(lines, mask)
    if status != "Aprovado":
        return "{} esta como '{}', nao 'Aprovado'".format(Path(path).name, status or "sem status")
    if not (approval and APPROVAL_VALUE.match(approval)):
        return "{} tem Status Aprovado sem a linha **Aprovação:** com data e palavras do usuário".format(
            Path(path).name
        )
    return None


def sections(lines, mask):
    """[(titulo, indice_inicial, indice_final)] das secoes `## `."""
    marks = []
    for index, line in enumerate(lines):
        if mask[index] or not line.startswith("## "):
            continue
        found = SECTION.match(line)
        if found:
            marks.append((found.group("title"), index))
    result = []
    for position, (title, start) in enumerate(marks):
        end = marks[position + 1][1] if position + 1 < len(marks) else len(lines)
        result.append((title, start, end))
    return result


def check_answers(lines, mask, found_sections, defined, diagnostics):
    block = next((s for s in found_sections if s[0].lower().startswith("respostas")), None)
    if block is None:
        diagnostics.error(
            "PRD aprovado sem secao 'Respostas do solicitante' - registrar as respostas "
            "literais com os IDs que as carregam, ou 'nenhuma - sem perguntas'"
        )
        return
    _, start, end = block
    body = [l for i, l in enumerate(lines[start + 1:end], start + 1) if l.strip() and not mask[i]]
    if body and body[0].strip().lstrip("-* ").lower().startswith("nenhuma"):
        return
    answers = [ITEM.match(l).group("text") for l in body if ITEM.match(l)]
    if not answers:
        diagnostics.error("secao 'Respostas' sem nenhuma resposta - usar 'nenhuma - sem perguntas' se for o caso")
    for text in answers:
        short = text[:60]
        if not QUOTE.search(text):
            diagnostics.warn("resposta sem as palavras do usuario entre aspas: {}".format(short))
        cited = ID_TOKEN.findall(text)
        lowered = text.lower()
        if not cited and "fora do escopo" not in lowered and "delegad" not in lowered:
            diagnostics.error(
                "resposta que nenhum criterio carrega (cite RN-XX/CA-XX, 'fora do escopo' ou 'delegada'): {}".format(short)
            )
        for ident in cited:
            if ident not in defined:
                diagnostics.error("resposta cita {}, que o PRD nao define: {}".format(ident, short))


def validate(path, diagnostics):
    lines = unwrap_envelope(read_lines(path))
    mask = fence_mask(lines)
    status, approval = header_fields(lines, mask)
    approved = status == "Aprovado"

    if status is None:
        diagnostics.warn("cabecalho sem '**Status:**' (Rascunho, Em revisão ou Aprovado)")
    elif status not in STATUS_VOCAB:
        diagnostics.warn("Status fora do vocabulario: '{}'".format(status))

    valid_approval = bool(approval and APPROVAL_VALUE.match(approval))
    if approved and not valid_approval:
        diagnostics.error(
            "Status Aprovado sem aprovacao registrada - escrever "
            "'**Aprovação:** AAAA-MM-DD — usuário: \"palavras do usuário\"' só depois de o usuário aprovar, nunca por ele"
        )
    elif valid_approval and not approved:
        diagnostics.warn("ha aprovacao registrada, mas o Status e '{}'".format(status))
    elif approval and not valid_approval and not approved and approval.lower() != "pendente":
        diagnostics.warn("linha Aprovação fora do formato 'AAAA-MM-DD — usuário: \"palavras\"'")

    found_sections = sections(lines, mask)
    text = "\n".join(lines)
    defined = set(CA_DEFINITION.findall(text))
    defined.update(m.group(1) for line in lines for m in [RN_DEFINITION.match(line)] if m)

    report = diagnostics.error if approved else diagnostics.warn
    for label, needle in REQUIRED_TITLES:
        if not any(needle in title.lower() for title, _, _ in found_sections):
            report("secao obrigatoria ausente: {}".format(label))
    if not any(i.startswith("RN-") for i in defined):
        report("nenhuma RN-XX definida")
    if not any(i.startswith("CA-") for i in defined):
        report("nenhum CA-XX definido")

    for number, snippet in find_placeholders(lines, mask):
        report("linha {}: placeholder de template nao preenchido: {}".format(number, snippet))

    if approved:
        for index, line in enumerate(lines):
            if not mask[index] and OPEN_PREMISE.search(line):
                diagnostics.error(
                    "linha {}: premissa aberta num PRD aprovado - confirmar com o usuario, "
                    "registrar como delegada em Respostas ou mover para fora do escopo".format(index + 1)
                )
        for title, start, end in found_sections:
            if title.lower().startswith("questões em aberto"):
                for index in range(start, end):
                    if not mask[index] and OPEN_QUESTION.match(lines[index]):
                        diagnostics.warn(
                            "linha {}: questao em aberto num PRD aprovado".format(index + 1)
                        )
        check_answers(lines, mask, found_sections, defined, diagnostics)


def main(argv=None):
    enable_utf8_output()
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Valida aprovacao e rastro de origem de um PRD SDD."
    )
    parser.add_argument("target", nargs="?", help="arquivo ou diretorio do PRD")
    parser.add_argument("--root", default=".", help="raiz do projeto consumidor")
    parser.add_argument("--strict", action="store_true", help="promove warning a erro")
    args = parser.parse_args(argv)

    try:
        path = resolve_target(
            args.target, args.root, ["docs/prds", "."], ["PRD-*.md", "*.md"], "PRD"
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
