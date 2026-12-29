#!/usr/bin/env python3
"""Selftest dos validadores do pipeline SDD Leanwork.

Gera artefatos-fixture em diretorio temporario, roda cada validador e confere o
exit code e a mensagem esperada. Os casos correm em processos reaproveitados,
chamando `main(argv)`; o primeiro caso de cada script, e todo caso com stdin ou
variavel de ambiente, roda como subprocesso, que e como o plugin o chama.
`--isolado` roda todos assim. Cobre, para cada
validador, um fixture valido e um fixture por modo de falha declarado, mais as
quatro rotas de resolucao de alvo do harness.

Todo fixture invalido carrega, na primeira linha, a regra que ele viola -
fixture sem explicacao vira fixture que ninguem sabe se ainda testa algo.

Uso:
    python scripts/selftest.py [--verbose] [--isolado]

Exit: 0 se todos os casos passaram, 1 se algum falhou.
"""

import argparse
import contextlib
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

SCRIPT = "selftest"
SCRIPTS_DIR = Path(__file__).resolve().parent


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------


def built_once(build, name=None):
    """Monta o projeto-fixture uma vez e copia nos casos seguintes. Cada caso
    continua com a sua copia; so o `git init` e os commits nao se repetem."""
    model = {}

    def setup(workspace):
        if "path" not in model:
            model["path"] = workspace.parent / "_modelo_{}_{}".format(name or build.__name__, os.getpid())
            model["path"].mkdir()
            build(model["path"])
        shutil.copytree(str(model["path"]), str(workspace), dirs_exist_ok=True)

    return setup


def marker(rule):
    return "<!-- FIXTURE INVÁLIDO: viola {} -->\n\n".format(rule)


def build_plan(task_count=3, with_map=False):
    """Plano minimo e valido, com `task_count` tarefas sequenciais."""
    header = [
        "# Plano de Execução: Fixture de selftest",
        "",
        "**Cliente/Produto:** Fixture",
        "**Tipo:** Completa",
        "**Decisão arquitetural:** nenhuma",
        "**Status:** Rascunho",
        "",
        "## 1. Resumo executivo",
        "",
        "Plano sintetico usado pelo selftest dos validadores.",
        "",
        "## 2. Estratégia de entrega",
        "",
        "**Modelo de entrega:** incremental por fase.",
        "",
        "## 3. Padrão de testes",
        "",
        "**Fonte:** amostra de `tests/`",
        "",
        "| Camada | Tipo | Profundidade esperada | Onde ficam | Comando |",
        "|---|---|---|---|---|",
        "| Domínio | unit | 1:1 com os CA | `tests/` | `pytest` |",
        "",
    ]

    if with_map:
        header += ["## 4. Mapa de dependências", "", "```mermaid", "graph TD"]
        header += [
            "    T{:02d}[T-{:02d} parte] --> T{:02d}[T-{:02d} parte]".format(n - 1, n - 1, n, n)
            for n in range(2, task_count + 1)
        ]
        header += ["```", ""]

    body = ["## 5. Fases", "", "### Fase 1 — Fundação", "", "**Objetivo da fase:** uma frase.", ""]

    for number in range(1, task_count + 1):
        depends = "nenhuma" if number == 1 else "T-{:02d}".format(number - 1)
        body += [
            "---",
            "",
            "#### T-{:02d} — Tarefa número {}".format(number, number),
            "",
            "- **Status:** Pendente",
            "- **Complexidade:** Baixa",
            "- **Depende de:** {}".format(depends),
            "- **Portas de mão única:** nenhuma",
            "",
            "**Descrição:**",
            "Faz a parte {} do trabalho.".format(number),
            "",
            "**Critério de aceite (testável):**",
            "- [ ] O módulo {} responde ao caso principal".format(number),
            "",
            "**Testes a escrever:**",
            "- *Unit:* módulo {} rejeita entrada vazia".format(number),
            "",
        ]

    footer = [
        "## 8. Pontos de validação humana",
        "",
        "- [ ] Após a Fase 1 — revisar com o time",
        "",
    ]

    return "\n".join(header + body + footer)


def build_quick_plan(task_count=1):
    """Plano de trilha rapida: sem PRD, sem secoes do plano completo, com o
    cenario CA-01 definido dentro da propria tarefa."""
    lines = [
        "# Plano de Execução: Fixture de trilha rápida",
        "",
        "**PRD de referência:** nenhum — trilha rápida",
        "**Tipo:** Rápida",
        "**Decisão arquitetural:** nenhuma",
        "**Cliente/Produto:** Fixture",
        "**Status:** Rascunho",
        "",
        "## Motivo",
        "",
        "Ajuste pequeno e reversível no saque.",
        "",
        "## Impacto",
        "",
        "- **Comprovado:** nenhum outro cenário cita o saque",
        "- **Suspeita:** nenhuma",
        "",
    ]
    for number in range(1, task_count + 1):
        lines += [
            "#### T-{:02d} — Ajusta o saque {}".format(number, number),
            "",
            "- **Status:** Pendente",
            "- **Complexidade:** Baixa",
            "- **Depende de:** nenhuma",
            "- **Valida:** CA-01",
            "- **Portas de mão única:** nenhuma",
            "",
            "**Cenários:**",
            "",
            "```gherkin",
            "  Cenário [CA-01]: saque dentro do saldo",
            "    Dado que o cliente tem saldo",
            "    Quando ele saca um valor menor",
            "    Então o saque é aceito",
            "```",
            "",
            "**Critério de aceite (testável):**",
            "- Cenário CA-01 passa",
            "",
            "**Testes a escrever:**",
            "- *Unit:* CA-01 — saque de 50 com saldo 100 é aceito e deixa saldo 50 — "
            "prova: `CA_01_saque_dentro_do_saldo`",
            "",
        ]
    return "\n".join(lines)


STATUS_FIXTURE = {
    # tarefa: (status, depende de, extra)
    1: ("Concluído", "nenhuma", ""),  # review bloqueado no round 1, aprovado no round 2
    2: ("Concluído", "nenhuma", ""),  # sem review
    3: ("Concluído", "nenhuma", ""),  # review bloqueado, sem round seguinte
    4: ("Em andamento", "nenhuma", ""),
    5: ("Bloqueado", "nenhuma", "- **Bloqueio:** R-01 (REVIEW-T-05-2026-09-20)\n"),
    6: ("Pendente", "T-04", ""),  # dependencia nao concluida: nao elegivel
    7: ("Pendente", "T-02", ""),  # elegivel
    8: ("Done", "nenhuma", ""),  # fora do vocabulario
}


def build_status_project(workspace):
    plan = build_plan(task_count=len(STATUS_FIXTURE), with_map=True)
    for number, (status, depends, extra) in STATUS_FIXTURE.items():
        previous = "nenhuma" if number == 1 else "T-{:02d}".format(number - 1)
        plan = plan.replace(
            "#### T-{0:02d} — Tarefa número {0}\n\n- **Status:** Pendente\n"
            "- **Complexidade:** Baixa\n- **Depende de:** {1}\n".format(number, previous),
            "#### T-{0:02d} — Tarefa número {0}\n\n- **Status:** {1}\n{3}"
            "- **Complexidade:** Baixa\n- **Depende de:** {2}\n".format(
                number, status, depends, extra
            ),
        )
    write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", plan)
    write(workspace / "docs" / "prds" / "PRD-001-fixture.md", PRD)
    write(workspace / "docs" / "architecture" / "proposta-arquitetural.md", ARCHITECTURE)
    write(workspace / "CLAUDE.md", "# Fixture\n")

    def review(recommendation):
        return REVIEW.replace("⚠️ Aprovado com ressalvas", recommendation)

    reviews = workspace / "docs" / "reviews"
    write(reviews / "REVIEW-T-01-2026-09-20.md", review("⛔ Bloqueado"))
    write(reviews / "REVIEW-T-01-2026-09-21-round2.md", review("✅ Aprovado"))
    write(reviews / "REVIEW-T-03-2026-09-21.md", review("⛔ Bloqueado"))
    write(reviews / "notas-soltas-do-review.md", "fora da convenção\n")
    write(reviews / "REVIEW-sem-tarefa.md", "fora da convenção\n")


def blocking_review(closure=None):
    """REVIEW com R-01 Bloqueante e, quando vem, a secao Fechamento."""
    text = REVIEW.replace("⚠️ Aprovado com ressalvas", "⛔ Bloqueado").replace(
        "### 🟡 Importantes", "### 🔴 Bloqueantes"
    )
    if closure is None:
        return text
    return text.replace("## Conclusão", closure + "\n---\n\n## Conclusão")


CLOSURE = """## Fechamento

**Testes rodados:** `pytest tests/test_modulo1.py` — 3 passaram, 0 falharam, no commit `abc1234`

| Finding | Commit | Prova | Resultado |
|---|---|---|---|
| R-01 | `abc1234` | `CA_01_saque_dentro_do_saldo` | ✅ verde |
"""


def build_status_closed(workspace):
    build_status_project(workspace)
    write(workspace / "docs" / "reviews" / "REVIEW-T-03-2026-09-21.md", blocking_review(CLOSURE))


def build_status_suggestion(workspace):
    """T-03 bloqueada, com o Bloqueante fechado e uma sugestao sem linha."""
    build_status_project(workspace)
    blockers, _, suggestions = template_severity_titles()[:3]
    write(workspace / "docs" / "reviews" / "REVIEW-T-03-2026-09-21.md",
          sectioned_review([(blockers, 1), (suggestions, 1)], CLOSURE).replace(
              "⚠️ Aprovado com ressalvas", "⛔ Bloqueado"))


def check_status_closed(report):
    found = report["planos"][0]["reviews_bloqueados_abertos"]
    return [] if found == [] else ["review fechado ainda aberto: {!r}".format(found)]


FIX_FIRST = "- **Corrigir antes de integrar:** sim\n"


def behavior_review(closure=None):
    """REVIEW com R-01 Importante de comportamento e, quando vem, o Fechamento."""
    heading = next(l for l in REVIEW.split("\n") if l.startswith("#### R-01"))
    text = REVIEW.replace(heading + "\n", heading + "\n\n" + FIX_FIRST, 1)
    if closure is None:
        return text
    return text.replace("## Conclusão", closure + "\n---\n\n## Conclusão")


# O mesmo Fechamento, com a correcao de producao lida por outro contexto.
CLOSURE_READ = CLOSURE.replace(
    "no commit `abc1234`\n", "no commit `abc1234`\n**Review da correção:** ✅ sem problema, no commit `abc1234`\n"
)


POSTPONED = CLOSURE.replace("| `abc1234` | `CA_01_saque_dentro_do_saldo` | ✅ verde |",
                            '| — | usuário: "fica para depois" | adiado |')


def build_status_named(closure=None):
    """Relatorio com o plano no nome; o de outro plano nao pode valer para este."""
    def setup(workspace):
        build_status_project(workspace)
        reviews = workspace / "docs" / "reviews"
        plan = next((workspace / "docs" / "plans").glob("PLAN-*.md")).name[:8]
        write(reviews / "REVIEW-{}-T-02-2026-09-22.md".format(plan), behavior_review(closure))
        write(reviews / "REVIEW-PLAN-999-T-02-2026-09-23.md", blocking_review())
    return setup


def check_status_named(expected):
    def check(report):
        plan = report["planos"][0]
        problems = []
        if plan["concluidas_sem_review"]:
            problems.append("sem review: {!r}".format(plan["concluidas_sem_review"]))
        if [r["findings"] for r in plan["correcoes_abertas"]] != expected:
            problems.append("correcoes: {!r}".format(plan["correcoes_abertas"]))
        if any(r["id"] == "T-02" for r in plan["reviews_bloqueados_abertos"]):
            problems.append("review de outro plano valeu para este")
        return problems
    return check


def check_status_json(report):
    plan = report["planos"][0]
    expected = {
        "concluidas_sem_review": ["T-02"],
        "em_andamento": ["T-04"],
        "bloqueadas": [{"id": "T-05", "bloqueio": "R-01 (REVIEW-T-05-2026-09-20)"}],
        "reviews_bloqueados_abertos": [
            {"id": "T-03", "review": "REVIEW-T-03-2026-09-21.md", "status": "Concluído"}
        ],
        "status_fora_do_vocabulario": [{"id": "T-08", "status": "Done"}],
        "proxima": {"id": "T-07", "titulo": "Tarefa número 7"},
        "trilha_rapida": False,
    }
    problems = []
    for key, value in expected.items():
        if plan[key] != value:
            problems.append("{}: {!r} (esperado {!r})".format(key, plan[key], value))
    art = report["artefatos"]
    if not (art["arquitetura"] and art["adrs"] == ["ADR-01"] and art["claude_md"]):
        problems.append("artefatos: {!r}".format(art))
    if report["reviews_fora_da_convencao"] != ["REVIEW-sem-tarefa.md"]:
        problems.append("reviews_fora_da_convencao: {!r}".format(report["reviews_fora_da_convencao"]))
    return problems


TRACE_PRD = """# PRD-001 — Fixture de trace

## 8. Regras de negócio

- **RN-01:** o saldo nunca fica negativo (ADR-01)
- **RN-02:** saque noturno tem limite

## 9. Critérios de aceite

```gherkin
Funcionalidade: Saque

  Cenário [CA-01]: saque dentro do saldo
    Dado que o cliente tem saldo (RN-01)
    Então o saque é aceito

  Cenário [CA-02]: extrato após o saque
    Dado que houve saque
    Então o extrato mostra o lançamento
```
"""

TRACE_ARCHITECTURE = """# Proposta Arquitetural — Fixture

## 5. Decisões arquiteturais

### ADR-01: Separar domínio de infraestrutura

### ADR-02: Cache distribuído
"""

TRACE_SPEC_UI = """# SPEC-UI-001 — Fixture

## 3. Telas

### UI-01 — Tela de saque

| Estado | ID |
|---|---|
| Padrão | `UI-01.default` |
| Vazio | `UI-01.vazio` |

### UI-02 — Extrato

| Estado | ID |
|---|---|
| Padrão | `UI-02.default` |
"""


def build_trace_project(workspace, with_gaps=True):
    """Com `with_gaps`, uma lacuna de cada categoria mecanica; sem, nenhuma."""
    plan = build_plan(task_count=3)
    if with_gaps:
        fields = {
            1: "- **Status:** Concluído\n- **Implementa:** RN-01\n- **Valida:** CA-01\n"
               "- **Decisões base:** ADR-01\n- **Telas:** UI-01 (default)\n",
            2: "- **Status:** Bloqueado\n- **Decisões base:** ADR-09\n",
            3: "- **Status:** Feito\n- **Implementa:** RN-01\n",
        }
    else:
        fields = {
            1: "- **Status:** Concluído\n- **Implementa:** RN-01\n- **Valida:** CA-01\n"
               "- **Decisões base:** ADR-01\n",
            2: "- **Status:** Pendente\n- **Valida:** CA-02\n",
            3: "- **Status:** Pendente\n- **Implementa:** RN-01\n",
        }
    for number, block in fields.items():
        plan = plan.replace(
            "#### T-0{0} — Tarefa número {0}\n\n- **Status:** Pendente\n".format(number),
            "#### T-0{0} — Tarefa número {0}\n\n{1}".format(number, block),
        )
    write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", plan)
    prd = TRACE_PRD if with_gaps else TRACE_PRD.replace(
        "- **RN-02:** saque noturno tem limite\n", ""
    )
    write(workspace / "docs" / "prds" / "PRD-001-fixture.md", prd)
    architecture = TRACE_ARCHITECTURE if with_gaps else TRACE_ARCHITECTURE.replace(
        "\n### ADR-02: Cache distribuído\n", ""
    )
    write(workspace / "docs" / "architecture" / "proposta-arquitetural.md", architecture)
    reviews = workspace / "docs" / "reviews"
    if with_gaps:
        write(workspace / "docs" / "prototype" / "SPEC-UI-001-fixture.md", TRACE_SPEC_UI)
        write(reviews / "REVIEW-T-03-2026-09-21.md",
              REVIEW.replace("⚠️ Aprovado com ressalvas", "⛔ Bloqueado"))
    else:
        write(reviews / "REVIEW-T-01-2026-09-21.md", REVIEW)


TRACE_EXPECTED_GAPS = {
    "rn_sem_cenario": ["RN-02"],
    "ca_sem_tarefa": ["CA-02"],
    "tarefa_sem_rastro": ["T-02"],
    "adr_citado_inexistente": ["ADR-09"],
    "adr_nunca_citado": ["ADR-02"],
    "concluida_sem_review": ["T-01"],
    "review_bloqueado_aberto": ["T-03 (REVIEW-T-03-2026-09-21.md)"],
    "status_fora_do_vocabulario": ["T-03 ('Feito')"],
    "bloqueio_sem_motivo": ["T-02"],
    "tela_sem_tarefa": ["UI-02"],
    "estado_sem_tarefa": ["UI-01.vazio"],
}


def check_trace_gaps(report):
    problems = []
    for key in sorted(set(TRACE_EXPECTED_GAPS) | set(report["lacunas"])):
        got = report["lacunas"].get(key)
        if got != TRACE_EXPECTED_GAPS.get(key):
            problems.append("{}: {!r} (esperado {!r})".format(key, got, TRACE_EXPECTED_GAPS.get(key)))
    row = report["matriz"][0]
    if row != {"ca": "CA-01", "rn": ["RN-01"], "adr": ["ADR-01"], "ui": ["UI-01"],
               "t": ["T-01"], "r": []}:
        problems.append("linha CA-01: {!r}".format(row))
    return problems


def check_trace_clean(report):
    problems = []
    if report["lacunas"]:
        problems.append("lacunas inesperadas: {!r}".format(report["lacunas"]))
    if report["spec_ui"] or any("ui" in row for row in report["matriz"]):
        problems.append("colunas de UI presentes sem SPEC-UI")
    if report["git"] or any("commits" in row for row in report["matriz"]):
        problems.append("coluna de commits presente sem git")
    if not any("sem git" in warning for warning in report["avisos"]):
        problems.append("sem aviso de git ausente: {!r}".format(report["avisos"]))
    return problems


def build_trace_git_project(workspace):
    build_trace_project(workspace, with_gaps=False)
    git = ["git", "-C", str(workspace), "-c", "user.name=selftest",
           "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgsign=false"]
    subprocess.run(git[:3] + ["init", "-q"], check=True)
    subprocess.run(git + ["add", "."], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "Saque dentro do saldo\n\nRefs: T-01, CA-01"],
                   check=True)


def check_trace_git(report):
    commits = report["matriz"][0].get("commits")
    if not report["git"] or not commits or len(commits) != 1:
        return ["commits de CA-01: {!r}".format(commits)]
    return []


@built_once
def build_two_plans_project(workspace):
    """Dois PRDs e dois planos, cada um com T-01 e CA-01 proprios, e commits que
    citam a tarefa com prefixo, sem prefixo (plano inferido pelos arquivos) e
    sem prefixo nem pista (ambiguo)."""
    for number in ("001", "002"):
        plan = build_plan(task_count=1).replace(
            "- **Depende de:** nenhuma\n",
            "- **Depende de:** nenhuma\n- **Implementa:** RN-01\n- **Valida:** CA-01\n"
            "- **Decisões base:** ADR-01\n",
            1,
        )
        write(workspace / "docs" / "plans" / "PLAN-{}-fixture.md".format(number), plan)
        write(workspace / "docs" / "prds" / "PRD-{}-fixture.md".format(number),
              TRACE_PRD.replace("PRD-001", "PRD-" + number)
              .replace("- **RN-02:** saque noturno tem limite\n", "")
              .replace("  Cenário [CA-02]: extrato após o saque\n    Dado que houve saque\n"
                       "    Então o extrato mostra o lançamento\n", ""))
    write(workspace / "docs" / "architecture" / "proposta-arquitetural.md",
          TRACE_ARCHITECTURE.replace("\n### ADR-02: Cache distribuído\n", ""))
    write(workspace / "docs" / "reviews" / "REVIEW-T-01-2026-09-22.md", REVIEW)
    git = ["git", "-C", str(workspace), "-c", "user.name=selftest",
           "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgsign=false"]

    def commit(message, *paths):
        for path in paths:
            write(workspace / path, "// {}\n".format(message))
        subprocess.run(git + ["add", "."], check=True)
        subprocess.run(git + ["commit", "-q", "-m", message], check=True)

    subprocess.run(git[:3] + ["init", "-q"], check=True)
    commit("Base", "README.md")
    commit("Saque\n\nRefs: PLAN-001/T-01, CA-01", "src/saque.py")
    commit("Extrato\n\nRefs: T-01", "src/extrato.py", "docs/plans/PLAN-002-fixture.md.touch")
    commit("Ajuste\n\nRefs: T-01", "src/ajuste.py")


def check_two_plans(report):
    problems = []
    rows = {row["ca"]: row for row in report["matriz"]}
    if sorted(rows) != ["001:CA-01", "002:CA-01"]:
        return ["linhas: {!r}".format(sorted(rows))]
    first, second = rows["001:CA-01"], rows["002:CA-01"]
    if first["t"] != ["001:T-01"] or second["t"] != ["002:T-01"]:
        problems.append("tarefas: {!r} / {!r}".format(first["t"], second["t"]))
    if len(first["commits"]) != 1 or len(second["commits"]) != 1:
        problems.append("commits: {!r} / {!r}".format(first["commits"], second["commits"]))
    if len(first["r"]) != 1 or second["r"]:
        problems.append("reviews: {!r} / {!r}".format(first["r"], second["r"]))
    if len(report["lacunas"].get("commit_ambiguo", [])) != 1:
        problems.append("commit_ambiguo: {!r}".format(report["lacunas"].get("commit_ambiguo")))
    return problems


def build_traceable_plan():
    """Plano que cita IDs das quatro classes, para exercitar validate_ids."""
    plan = build_plan(task_count=2)
    return plan.replace(
        "- **Depende de:** nenhuma\n",
        "- **Depende de:** nenhuma\n"
        "- **Implementa:** RN-01\n"
        "- **Valida:** CA-01\n"
        "- **Decisões base:** ADR-01\n"
        "- **Telas:** UI-01 (default, vazio)\n",
        1,
    )


PRD = """# PRD-001 — Fixture

## 8. Regras de negócio

- **RN-01:** o saldo nunca fica negativo

## 9. Critérios de aceite

```gherkin
Funcionalidade: Saque

  Cenário [CA-01]: saque dentro do saldo
    Dado que o cliente tem saldo (RN-01)
    Quando ele saca um valor menor
    Então o saque é aceito
```
"""

ARCHITECTURE = """# Proposta Arquitetural — Fixture

## 5. Decisões arquiteturais

### ADR-01: Separar domínio de infraestrutura

Contexto, decisão e consequências.
"""

SPEC_UI = """# SPEC-UI-001 — Fixture

## 3. Telas

### UI-01 — Tela de saque

| Estado | ID | Condição | Comportamento | Origem |
|---|---|---|---|---|
| Padrão | `UI-01.default` | Saldo disponível | Formulário de saque | Protótipo |
| Vazio | `UI-01.vazio` | Sem conta ativa | Mensagem orientando abertura | Protótipo |
"""


REVIEW = """# Review: T-01 — Tarefa número 1

> **Plano de referência:** docs/plans/PLAN-001-fixture.md
> **PRD de referência:** docs/prds/PRD-001-fixture.md
> **Reviewer:** Claude (skill `reviewer-leanwork`)
> **Data:** 2026-09-22
> **Commit revisado:** `abc1234`
> **Round:** 1
> **Recomendação final:** ⚠️ Aprovado com ressalvas

---

## Sumário executivo

A tarefa entrega o escopo prometido, com uma ressalva de legibilidade.

---

## Findings detalhados

### 🟡 Importantes

#### R-01 — Nome de variável não descreve o que guarda

- **Eixo:** 5. Qualidade do código
- **Evidência:** `src/modulo1.py:42`
- **Descrição:** a variável `x` guarda o saldo disponível.
- **Sugestão de correção:** renomear para `saldoDisponivel`.

---

## Cobertura por RN (Implementa)

### RN-01 — o saldo nunca fica negativo

- **Como foi implementada:** guarda no serviço de saque.
- **Evidência:** `src/modulo1.py:30`
- **Asserção:** `assert saldo - valor >= 0`
- **Status:** ✅ Implementada corretamente

---

## Cobertura por CA (Valida)

### CA-01 — saque dentro do saldo

- **Teste:** `tests/test_modulo1.py:12`
- **Asserção:** `assert resposta.status == 200`
- **Cobre o cenário completo?** Sim — Dado/Quando/Então mapeados
- **Falharia se a afirmação fosse falsa?** Sim — confere o status devolvido pelo saque
- **Status:** ✅

---

## Exemplos próprios

| RN | Valor testado | Esperado pela regra | Obtido | Quebrou? |
|---|---|---|---|---|
| RN-01 | saque igual ao saldo | aceito, saldo 0 | aceito, saldo 0 | não |

---

## Verificação da Decisão Arquitetural

### ADR-01 — Separar domínio de infraestrutura

- **Decisão original:** domínio não conhece infraestrutura.
- **Implementação:** `src/modulo1.py:1`
- **Conformidade:** ✅ respeitada

---

## Sensor de discriminação

**Profundidade:** padrão (1-3)
**Isolamento:** git worktree
**Resultado:** 2/2 mortos

| # | Arquivo:linha | Mutação aplicada | Morto? |
|---|---|---|---|
| 1 | `src/modulo1.py:42` | Condição `saldo > 0` invertida para `saldo >= 0` | ✅ Morto |
| 2 | `src/modulo1.py:30` | Retorno trocado de 200 para 204 | ✅ Morto |

---

## Conclusão

Endereçar R-01 antes do merge.
"""


# --------------------------------------------------------------------------
# Montagem dos casos
# --------------------------------------------------------------------------


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def write_crlf(path, content):
    """Grava com CRLF explicito, independente da plataforma que roda o selftest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = content.replace("\r\n", "\n").replace("\n", "\r\n")
    path.write_bytes(body.encode("utf-8"))


def envelope(content, language="markdown"):
    """Embrulha o conteudo no envelope de quatro crases dos arquivos de template.

    A prosa antes do envelope e instrucao para o agente e nao faz parte do
    documento: se `unwrap_envelope` nao a descartasse, todo template seria
    acusado de secao obrigatoria ausente.
    """
    return "\n".join(
        [
            "# Template de fixture",
            "",
            "Instrução para o agente, fora do envelope — não é o documento.",
            "",
            "````" + language,
            content,
            "````",
            "",
        ]
    )


def plan_setup(content):
    def setup(workspace):
        write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", content)

    return setup


def traceable_setup(plan_content, prd=PRD, architecture=ARCHITECTURE, spec_ui=SPEC_UI):
    def setup(workspace):
        write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", plan_content)
        if prd is not None:
            write(workspace / "docs" / "prds" / "PRD-001-fixture.md", prd)
        if architecture is not None:
            write(
                workspace / "docs" / "architecture" / "proposta-arquitetural.md",
                architecture,
            )
        if spec_ui is not None:
            write(workspace / "docs" / "prototype" / "SPEC-UI-001-fixture.md", spec_ui)

    return setup


def review_setup(content, name="REVIEW-T-01-2026-09-22.md"):
    def setup(workspace):
        write(workspace / "docs" / "reviews" / name, content)

    return setup


PLAN_ARGV = lambda w: [str(w / "docs" / "plans" / "PLAN-001-fixture.md")]
IDS_ARGV = lambda w: [
    str(w / "docs" / "plans" / "PLAN-001-fixture.md"),
    "--root",
    str(w),
]
REVIEW_ARGV = lambda w: [str(w / "docs" / "reviews" / "REVIEW-T-01-2026-09-22.md")]


def plan_case(name, rule, mutate, exit_code, expect, argv=PLAN_ARGV, base=None):
    content = base if base is not None else build_plan()
    content = mutate(content) if mutate else content
    if exit_code == 1:
        content = marker(rule) + content
    return {
        "name": name,
        "rule": rule,
        "script": "validate_plan.py",
        "setup": plan_setup(content),
        "argv": argv,
        "exit": exit_code,
        "expect": expect,
    }


def ids_case(name, rule, plan_content, exit_code, expect, **sources):
    if exit_code == 1:
        plan_content = marker(rule) + plan_content
    return {
        "name": name,
        "rule": rule,
        "script": "validate_ids.py",
        "setup": traceable_setup(plan_content, **sources),
        "argv": IDS_ARGV,
        "exit": exit_code,
        "expect": expect,
    }


def review_case(name, rule, mutate, exit_code, expect, filename=None):
    content = mutate(REVIEW) if mutate else REVIEW
    if exit_code == 1:
        content = marker(rule) + content
    file_name = filename or "REVIEW-T-01-2026-09-22.md"
    return {
        "name": name,
        "rule": rule,
        "script": "validate_review.py",
        "setup": review_setup(content, file_name),
        "argv": lambda w: [str(w / "docs" / "reviews" / file_name)],
        "exit": exit_code,
        "expect": expect,
    }


def commit_case(name, rule, message, exit_code, expect, as_file=False,
                with_plan=False, strict=False):
    """Caso do check_commit. O fixture invalido e a propria mensagem, entao a
    regra violada vai no campo `rule` em vez de na primeira linha."""

    def setup(workspace):
        if as_file:
            write(workspace / "COMMIT_EDITMSG", message)
        if with_plan:
            write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", build_plan())

    def argv(workspace):
        args = (
            [str(workspace / "COMMIT_EDITMSG")] if as_file else ["--message", message]
        )
        if with_plan:
            args += ["--plan", str(workspace / "docs" / "plans" / "PLAN-001-fixture.md")]
        if strict:
            args.append("--strict")
        return args

    return {
        "name": name,
        "rule": rule,
        "script": "check_commit.py",
        "setup": setup,
        "argv": argv,
        "exit": exit_code,
        "expect": expect,
    }


EXAMPLE = SCRIPTS_DIR.parent / "stacks" / "dotnet" / "pipeline-example.md"
EXAMPLE_TARGETS = {
    "1": "docs/architecture/proposta-arquitetural.md",
    "2": "docs/prds/PRD-001-ofertas-relampago.md",
    "3": "docs/prototype/SPEC-UI-001-ofertas-relampago.md",
    "4": "docs/plans/PLAN-001-ofertas-relampago.md",
    "5": "docs/reviews/REVIEW-PLAN-001-T-03-2026-06-15.md",
}
MATRIX_START = "<!-- trace:start -->"
MATRIX_END = "<!-- trace:end -->"


def example_fragments():
    """{numero: conteudo} de cada `## Fragmento N`, sem o envelope de quatro crases."""
    fragments = {}
    current = None
    body = None
    for line in EXAMPLE.read_text(encoding="utf-8").split("\n"):
        if line.startswith("## Fragmento "):
            current = line.split()[2]
            continue
        if current is not None and body is None and line.startswith("````markdown"):
            body = []
            continue
        if body is not None:
            if line.startswith("````"):
                fragments[current] = "\n".join(body) + "\n"
                current, body = None, None
            else:
                body.append(line)
    return fragments


def example_matrix():
    """A matriz publicada no exemplo, entre os marcadores de trace."""
    text = EXAMPLE.read_text(encoding="utf-8")
    start = text.index(MATRIX_START) + len(MATRIX_START)
    return text[start : text.index(MATRIX_END)].strip("\n") + "\n"


def example_setup(workspace):
    for number, content in example_fragments().items():
        write(workspace / EXAMPLE_TARGETS[number], content)


def example_fix_setup(workspace):
    """O plano de Correção do exemplo, ao lado do PRD e do plano originais."""
    example_setup(workspace)
    text = EXAMPLE.read_text(encoding="utf-8")
    text = text[text.index("## Um bug"):]
    body = text[text.index("````markdown\n") + len("````markdown\n"):]
    write(workspace / "docs" / "plans" / "PLAN-002-limite.md", body[:body.index("\n````")] + "\n")


def example_fix_case(script):
    return {
        "name": "exemplo_correcao_" + script.split(".")[0], "rule": "—", "script": script,
        "setup": example_fix_setup,
        "argv": lambda w: [str(w / "docs" / "plans" / "PLAN-002-limite.md"), "--root", str(w)],
        "exit": 0, "expect": "0 error(s)",
    }


def hook_case(name, rule, setup, file_path, exit_code, expect, raw=None):
    """Caso do hook_gate. O evento do harness chega por stdin; `file_path` e
    relativo ao workspace, que faz o papel do `cwd` da sessao."""

    def stdin(workspace):
        if raw is not None:
            return raw
        return json.dumps(
            {
                "hook_event_name": "PostToolUse",
                "tool_name": "Edit",
                "cwd": str(workspace),
                "tool_input": {"file_path": file_path},
            }
        )

    return {
        "name": name,
        "rule": rule,
        "script": "hook_gate.py",
        "setup": setup,
        "argv": lambda w: [],
        "stdin": stdin,
        "exit": exit_code,
        "expect": expect,
    }


def drop(needle):
    return lambda text: "\n".join(
        line for line in text.split("\n") if needle not in line
    )


def swap(old, new, count=1):
    return lambda text: text.replace(old, new, count)


TESTS_BASES = {}


def fixture_git(workspace):
    return ["git", "-C", str(workspace), "-c", "user.name=selftest",
            "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgsign=false"]


def tests_case(name, rule, change, exit_code, expect, argv=(), plan=None):
    """Caso do check_tests: repositorio com um teste na base e `change` na ponta.

    Com `plan`, grava o plano em docs/plans/ na base e acrescenta
    `--plan ... --task T-01` aos argumentos."""

    def base(workspace):
        target = workspace / "tests" / "test_saldo.py"
        write(target, "def test_a():\n    assert saldo() == 9\n\n\ndef test_b():\n    assert saldo() == 1\n")
        if plan is not None:
            write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", plan)
        subprocess.run(fixture_git(workspace) + ["init", "-q"], check=True)
        subprocess.run(fixture_git(workspace) + ["add", "."], check=True)
        subprocess.run(fixture_git(workspace) + ["commit", "-q", "-m", "base"], check=True)

    def setup(workspace):
        key = plan or ""
        if key not in TESTS_BASES:
            TESTS_BASES[key] = built_once(base, "tests{}".format(len(TESTS_BASES)))
        TESTS_BASES[key](workspace)
        git = fixture_git(workspace)
        change(workspace / "tests" / "test_saldo.py")
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-q", "--allow-empty", "-m", "tarefa"], check=True)

    return {
        "name": name,
        "rule": rule,
        "script": "check_tests.py",
        "setup": setup,
        "argv": lambda w: ["--base", "HEAD~1", "--root", str(w)] + list(argv) + (
            ["--plan", str(w / "docs" / "plans" / "PLAN-001-fixture.md"), "--task", "T-01"]
            if plan is not None else []),
        "exit": exit_code,
        "expect": expect,
    }


def add_test(body):
    """Mudanca que acrescenta um teste ao arquivo da base."""
    return lambda f: write(f, f.read_text(encoding="utf-8") + "\n\n" + body)


PRD_APROVADO = """# PRD: Saque

**Cliente/Produto:** Fixture
**Autor:** Fixture
**Data:** 2026-12-20
**Status:** Aprovado
**Aprovação:** 2026-12-20 — usuário: "pode seguir, está certo"

---

## 1. Visão geral

Permite sacar dentro do saldo.

## 2. Problema e contexto

**Problema:** hoje o saque é manual.

## 3. Objetivo

Permitir saque dentro do saldo.

## 4. Escopo

### 4.1. Dentro do escopo

- Saque dentro do saldo

### 4.2. Fora do escopo

| Item | Motivo |
|---|---|
| Saque agendado | O cliente não pediu |

## 8. Regras de negócio

- **RN-01:** o saldo nunca fica negativo

## 9. Critérios de aceite

```gherkin
Funcionalidade: Saque

  Cenário [CA-01]: saque dentro do saldo
    Dado que o cliente tem saldo (RN-01)
    Então o saque é aceito
```

## 14. Riscos e dependências

| Tipo | Descrição | Mitigação |
|---|---|---|
| Risco | Saldo defasado | Ler do banco |

## 17. Respostas do solicitante

- P1 limite de saque: "sem limite por enquanto" → RN-01, CA-01
- P2 horário: "você decide" → delegada: sem restrição de horário
"""


def prd_case(name, rule, mutate, exit_code, expect, plan=None, root_prd=True):
    """Caso do validate_prd (e do validate_plan quando `plan` vem)."""
    content = mutate(PRD_APROVADO) if mutate else PRD_APROVADO

    def setup(workspace):
        write(workspace / "docs" / "prds" / "PRD-001-fixture.md", content)
        if plan is not None:
            write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", plan)

    def argv(workspace):
        if plan is not None:
            return [str(workspace / "docs" / "plans" / "PLAN-001-fixture.md"), "--root", str(workspace)]
        return [str(workspace / "docs" / "prds" / "PRD-001-fixture.md")]

    return {
        "name": name,
        "rule": rule,
        "script": "validate_plan.py" if plan is not None else "validate_prd.py",
        "setup": setup,
        "argv": argv,
        "exit": exit_code,
        "expect": expect,
    }


def plan_with_proof(plan):
    """Primeira tarefa valida CA-01, com a linha de prova."""
    return plan.replace(
        "- **Depende de:** nenhuma\n", "- **Depende de:** nenhuma\n- **Valida:** CA-01\n", 1
    ).replace(
        "- *Unit:* módulo 1 rejeita entrada vazia",
        "- *Unit:* CA-01 — saque de 50 com saldo 100 deixa saldo 50 — prova: "
        "`CA_01_saque_dentro_do_saldo`",
        1,
    )


APPROVED = '**Status:** Aprovado\n**Aprovação:** 2026-12-20 — usuário: "pode executar"\n'


def plan_citing_prd(started=False):
    plan = build_plan(task_count=1).replace(
        "**Status:** Rascunho\n", "**Status:** Rascunho\n**PRD de referência:** docs/prds/PRD-001-fixture.md\n", 1
    )
    return plan.replace("- **Status:** Pendente", "- **Status:** Em andamento") if started else plan


PRD_HEADER = "**PRD de referência:** docs/prds/PRD-001-fixture.md\n"


def build_fix_plan(done=False):
    """Plano de Correção: um bug contra a RN-01 / CA-01 do PRD-001."""
    plan = build_quick_plan().replace(
        "**PRD de referência:** nenhum — trilha rápida\n", PRD_HEADER
    ).replace("**Tipo:** Rápida", "**Tipo:** Correção").replace(
        "- **Valida:** CA-01\n",
        "- **Implementa:** RN-01\n- **Valida:** CA-01\n"
        "- **Sintoma:** saque de 50 com saldo 50 é recusado\n"
        "- **Causa:** pendente\n- **Origem:** pendente\n- **Falhou antes:** pendente\n",
    )
    start = plan.index("**Cenários:**")
    plan = plan[:start] + plan[plan.index("**Critério de aceite"):]
    if done:
        plan = plan.replace("- **Status:** Pendente", "- **Status:** Concluído")
    return plan


def build_upkeep_plan():
    """Plano de Manutenção: nenhuma regra citada, e o que prova que nada mudou."""
    plan = build_quick_plan().replace("**Tipo:** Rápida", "**Tipo:** Manutenção").replace(
        "- **Valida:** CA-01\n",
        "- **Comportamento preservado:** `pytest` inteiro verde, sem teste alterado\n",
    )
    start = plan.index("**Cenários:**")
    plan = plan[:start] + plan[plan.index("**Critério de aceite"):]
    return plan.replace("- Cenário CA-01 passa", "- A suíte passa sem teste alterado").replace(
        "- *Unit:* CA-01 — saque de 50 com saldo 100 é aceito e deixa saldo 50 — "
        "prova: `CA_01_saque_dentro_do_saldo`",
        "- *Não aplicável* — a suíte existente é a prova",
    )


def type_cases():
    """Trilhas da 2.3.0: Tipo, Correção, Manutenção e Rápida."""
    no_sources = {"prd": None, "architecture": None, "spec_ui": None}
    valid = "0 error(s), 0 warning(s)"

    def with_prd(case, prd=PRD_APROVADO):
        inner = case["setup"]

        def setup(workspace):
            inner(workspace)
            write(workspace / "docs" / "prds" / "PRD-001-fixture.md", prd)

        case["setup"] = setup
        case["argv"] = lambda w: [
            str(w / "docs" / "plans" / "PLAN-001-fixture.md"), "--root", str(w)]
        return case

    def upkeep_trace(workspace):
        write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", build_upkeep_plan())

    return [
        plan_case("tipo_ausente_avisa", "—", drop("**Tipo:**"), 0, "plano sem '**Tipo:**'"),
        plan_case("tipo_ausente_em_execucao", "—",
                  lambda p: drop("**Tipo:**")(p).replace(
                      "- **Status:** Pendente", "- **Status:** Em andamento", 1), 0, valid),
        plan_case("tipo_fora_do_vocabulario", "Tipo inventado",
                  swap("**Tipo:** Completa", "**Tipo:** Urgente"), 1, "Tipo 'Urgente' fora de"),
        with_prd(plan_case("correcao_valida", "—", None, 0, valid, base=build_fix_plan())),
        with_prd(plan_case("correcao_prd_sem_aprovacao_so_avisa", "—", None, 0,
                           "plano sem PRD aprovado", base=build_fix_plan()),
                 prd=PRD_APROVADO.replace("**Status:** Aprovado", "**Status:** Em revisão")),
        with_prd(plan_case("rapida_prd_sem_aprovacao_reprova", "regra mudada sem aprovação do PRD",
                           lambda p: p.replace(
                               "**PRD de referência:** nenhum — trilha rápida\n", PRD_HEADER),
                           1, "plano sem PRD aprovado", base=build_quick_plan()),
                 prd=PRD_APROVADO.replace("**Status:** Aprovado", "**Status:** Em revisão")),
        with_prd(plan_case("rapida_sem_citar_o_prd", "—", None, 0,
                           "trilha Rápida sem PRD de referencia", base=build_quick_plan())),
        plan_case("correcao_sem_regra", "Correção sem RN/CA",
                  lambda p: drop("- **Valida:**")(drop("- **Implementa:**")(p)), 1,
                  "Correção sem a regra violada", base=build_fix_plan()),
        plan_case("correcao_sem_sintoma", "Correção sem Sintoma", drop("- **Sintoma:**"), 1,
                  "Correção sem '**Sintoma:**'", base=build_fix_plan()),
        plan_case("correcao_sem_prova", "Correção sem teste que falha antes",
                  lambda p: drop("- **Valida:**")(p).replace("prova: `CA_01_saque_dentro_do_saldo`", "ok"),
                  1, "Correção sem linha 'prova:'", base=build_fix_plan()),
        plan_case("correcao_concluida_sem_causa", "Correção concluída sem causa registrada", None, 1,
                  "Correção concluída sem '**Causa:**'", base=build_fix_plan(done=True)),
        with_prd(plan_case("correcao_concluida_completa", "—",
                  lambda p: p.replace("- **Causa:** pendente", "- **Causa:** comparação com < no lugar de <=")
                  .replace("- **Origem:** pendente", "- **Origem:** `abc1234`, PLAN-001/T-04")
                  .replace("- **Falhou antes:** pendente", "- **Falhou antes:** `pytest -k CA_01` — 1 falhou"),
                  0, valid, base=build_fix_plan(done=True))),
        plan_case("correcao_duas_tarefas", "Correção com mais de uma tarefa",
                  lambda p: p + build_fix_plan()[build_fix_plan().index("#### T-01"):].replace("T-01", "T-02"),
                  1, "plano de trilha rapida com 2 tarefas", base=build_fix_plan()),
        plan_case("manutencao_valida", "—", None, 0, valid, base=build_upkeep_plan()),
        plan_case("manutencao_citando_regra", "Manutenção que muda regra",
                  swap("- **Comportamento", "- **Implementa:** RN-01\n- **Comportamento"), 1,
                  "Manutenção citando RN/CA", base=build_upkeep_plan()),
        plan_case("manutencao_sem_prova", "Manutenção sem prova de que nada mudou",
                  drop("- **Comportamento preservado:**"), 1,
                  "sem '**Comportamento preservado:**'", base=build_upkeep_plan()),
        plan_case("manutencao_com_porta", "Manutenção com porta de mão única",
                  swap("- **Portas de mão única:** nenhuma", "- **Portas de mão única:** migration — índice"),
                  1, "no minimo pela trilha Evolução", base=build_upkeep_plan()),
        ids_case("correcao_ids_no_prd", "—", build_fix_plan(), 0, valid),
        ids_case("correcao_ids_inexistente", "Correção citando RN que não existe",
                 build_fix_plan().replace("**Implementa:** RN-01", "**Implementa:** RN-77"), 1,
                 "RN-77 nao existe"),
        ids_case("manutencao_ids", "—", build_upkeep_plan(), 0, valid, **no_sources),
        {"name": "manutencao_nao_e_lacuna", "rule": "—", "script": "trace.py",
         "setup": upkeep_trace, "argv": lambda w: ["--root", str(w), "--json"],
         "exit": 0, "expect": "matriz",
         "check_json": lambda r: ["lacunas: {!r}".format(r["lacunas"])] if r["lacunas"] else []},
        tests_case("tests_prova_por_rn", "—",
                   add_test("def test_RN_01_saldo():\n    assert saldo() == 50\n"), 0, valid,
                   plan=build_fix_plan().replace("CA-01 — saque", "RN-01 — saque").replace(
                       "`CA_01_saque_dentro_do_saldo`", "`RN_01_saldo`")),
    ]


REVOKED_ADR = """# Proposta Arquitetural — Fixture

## 5. Decisões arquiteturais

### ADR-01: ~~Separar domínio de infraestrutura~~ (revogada por ADR-02)

### ADR-02: Domínio e infraestrutura no mesmo projeto
"""


def adr_cases():
    """Decisão arquitetural no plano e ADR revogado."""
    valid = "0 error(s), 0 warning(s)"
    decided = swap("**Decisão arquitetural:** nenhuma", "**Decisão arquitetural:** ADR-02 (substitui ADR-01)")
    based = lambda adr, status="Pendente": build_upkeep_plan().replace(
        "- **Status:** Pendente", "- **Status:** " + status
    ).replace("- **Portas", "- **Decisões base:** {}\n- **Portas".format(adr))
    only_adr = {"prd": None, "spec_ui": None, "architecture": REVOKED_ADR}
    standalone = "# ADR-01: Separar domínio\n\n> **Status:** Substituída por ADR-02\n\n## Contexto\n\nx\n\n" \
                 "# ADR-02: Juntar\n\n> **Status:** Aceita\n"
    in_progress = based("ADR-01", "Em andamento")
    targeted = ids_case("adr_revogado_na_tarefa_que_vai_rodar", "ADR revogado com --task", in_progress, 1,
                        "cita ADR-01, revogado por ADR-02", **only_adr)
    targeted["argv"] = lambda w: IDS_ARGV(w) + ["--task", "T-01"]
    return [
        plan_case("decisao_ausente", "plano novo sem Decisão arquitetural",
                  drop("**Decisão arquitetural:**"), 1, "sem '**Decisão arquitetural:**'"),
        plan_case("decisao_pendente", "plano antes do ADR",
                  swap("**Decisão arquitetural:** nenhuma", "**Decisão arquitetural:** pendente"), 1,
                  "sem ADR - a decisao passa pela architect-leanwork"),
        plan_case("decisao_sem_tarefa", "—", decided, 0, "nao aparece em 'Decisões base'"),
        plan_case("decisao_com_tarefa", "—", decided, 0, valid, base=based("ADR-02")),
        ids_case("decisao_adr_inexistente", "Decisão arquitetural citando ADR que não existe",
                 build_upkeep_plan().replace("arquitetural:** nenhuma", "arquitetural:** ADR-07 (nova)"),
                 1, "cita ADR-07, que nao existe", **only_adr),
        ids_case("adr_vigente", "—", based("ADR-02"), 0, valid, **only_adr),
        ids_case("adr_revogado", "tarefa citando ADR revogado", based("ADR-01"), 1,
                 "cita ADR-01, revogado por ADR-02", **only_adr),
        ids_case("adr_revogado_em_execucao", "—", in_progress, 0,
                 "WARN T-01 (linha 18): cita ADR-01, revogado por ADR-02", **only_adr),
        targeted,
        ids_case("adr_revogado_tarefa_concluida", "—", based("ADR-01", "Concluído"), 0, valid, **only_adr),
        ids_case("adr_revogado_pelo_status", "ADR em arquivo próprio substituído", based("ADR-01"), 1,
                 "cita ADR-01, revogado por ADR-02",
                 **dict(only_adr, architecture=standalone)),
    ]


PRD_REVOKED = PRD_APROVADO.replace(
    "- **RN-01:** o saldo nunca fica negativo",
    "- ~~RN-01~~ (revogada por RN-02): o saldo nunca fica negativo\n"
    "- **RN-02:** o saldo pode ficar até 100 negativo",
)
PRD_OTHER = """# PRD: Extrato

## 8. Regras de negócio

- **RN-01:** o extrato mostra 30 dias (ADR-01)
- **RN-09:** o extrato mostra o saque

## 9. Critérios de aceite

```gherkin
  Cenário [CA-01]: extrato do mês
    Então o extrato mostra 30 dias (RN-01)

  Cenário [CA-09]: saque no extrato
    Então o saque aparece (RN-09)
```
"""


@built_once
def build_linked_project(workspace):
    """PRD-001 com dois planos (o segundo, de Correção, com outro numero) e o
    PRD-002, cuja RN-09 a T-01 do PLAN-003 tambem implementa."""
    docs = workspace / "docs"
    write(docs / "prds" / "PRD-001-fixture.md", PRD_APROVADO)
    write(docs / "prds" / "PRD-002-extrato.md", PRD_OTHER)
    write(docs / "architecture" / "proposta-arquitetural.md",
          "# P\n\n### ADR-01: Extrato em tabela própria\n")
    header = "**Tipo:** Completa"
    first = build_plan(task_count=1).replace(header, PRD_HEADER + header).replace(
        "- **Portas", "- **Implementa:** RN-01\n- **Valida:** CA-01\n- **Portas", 1)
    write(docs / "plans" / "PLAN-001-fixture.md", first)
    write(docs / "plans" / "PLAN-003-correcao.md",
          build_fix_plan().replace("**Implementa:** RN-01", "**Implementa:** RN-01, PRD-002/RN-09"))
    git = ["git", "-C", str(workspace), "-c", "user.name=selftest",
           "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgsign=false"]
    subprocess.run(git[:3] + ["init", "-q"], check=True)

    def commit(message, **contents):
        for name, content in contents.items():
            write(workspace / name.replace("__", "/").replace("_py", ".py"), content)
        subprocess.run(git + ["add", "."], check=True)
        subprocess.run(git + ["commit", "-q", "-m", message], check=True)

    commit("Base")
    commit("Saque\n\nRefs: PLAN-001/T-01, CA-01", src__saque_py="x\n",
           tests__test_saque_py="def test_CA_01_saque(): assert 1\n")
    commit("Corrige\n\nRefs: PLAN-003/T-01, PRD-002/RN-09", src__extrato_py="y\n",
           tests__test_extrato_py="def test_RN_09_extrato(): assert 1\n")
    commit("Outro", tests__test_outro_py="def test_CA_01_outro(): assert 1\n")


def expect_json(expected):
    def check(report):
        return ["{}: {!r} (esperado {!r})".format(k, report.get(k), v)
                for k, v in expected.items() if report.get(k) != v]
    return check


def link_cases():
    """Regra revogada, citacao entre PRDs, varios planos por PRD e impacto."""
    valid = "0 error(s), 0 warning(s)"

    def linked(name, argv, exit_code, expect, check=None, script="trace.py"):
        case = {"name": name, "rule": "—", "script": script, "setup": build_linked_project,
                "argv": lambda w: ["--root", str(w)] + argv, "exit": exit_code, "expect": expect}
        if check:
            case["check_json"] = check
        return case

    def revoked_trace(workspace):
        write(workspace / "docs" / "prds" / "PRD-001-fixture.md", PRD_REVOKED)
        write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", build_fix_plan())

    def two_prds(plan):
        def setup(workspace):
            traceable_setup(plan, prd=PRD_APROVADO, architecture=None, spec_ui=None)(workspace)
            write(workspace / "docs" / "prds" / "PRD-002-extrato.md", PRD_OTHER)
        return setup

    def two_prds_case(name, implements, exit_code, expect):
        plan = build_fix_plan().replace("**Implementa:** RN-01", "**Implementa:** " + implements)
        case = ids_case(name, "citação entre PRDs", plan, exit_code, expect)
        case["setup"] = two_prds(plan)
        return case

    def check_matrix(report):
        rows = {row["ca"]: row["t"] for row in report["matriz"]}
        if rows.get("001:CA-01") != ["001:T-01", "003:T-01"]:
            return ["CA-01 do PRD-001: {!r}".format(rows)]
        return []

    return [
        ids_case("rn_revogada", "tarefa citando RN revogada", build_fix_plan(), 1,
                 "cita RN-01, revogada por RN-02", prd=PRD_REVOKED),
        ids_case("ca_revogado", "tarefa citando CA revogado", build_fix_plan(), 1,
                 "cita CA-01, revogada por CA-02", prd=PRD_APROVADO.replace(
                     "Cenário [CA-01]: saque dentro do saldo",
                     "Cenário [CA-01]: ~~saque dentro do saldo~~ (revogada por CA-02)")),
        ids_case("rn_que_revoga_outra_vale", "—",
                 build_fix_plan().replace("**Implementa:** RN-01", "**Implementa:** RN-02"), 0, valid,
                 prd=PRD_REVOKED),
        two_prds_case("rn_de_outro_prd", "RN-01, PRD-002/RN-09", 0, valid),
        two_prds_case("rn_de_outro_prd_sem_prefixo", "RN-09", 0, "citar com o PRD de origem: PRD-002/RN-09"),
        two_prds_case("rn_de_outro_prd_inexistente", "PRD-002/RN-77", 1, "RN-77 nao existe em PRD-002"),
        two_prds_case("prd_citado_inexistente", "PRD-008/RN-01", 1, "RN-01 nao existe em PRD-008"),
        commit_case("commit_rn_de_outro_prd", "—", "Corrige\n\nRefs: PLAN-001/T-01, PRD-002/RN-09", 0, valid),
        {"name": "trace_tarefa_cita_revogado", "rule": "—", "script": "trace.py", "setup": revoked_trace,
         "argv": lambda w: ["--root", str(w), "--json"], "exit": 0, "expect": "tarefa_cita_revogado",
         "check_json": lambda r: [] if r["lacunas"]["tarefa_cita_revogado"] == ["T-01 (RN-01)"]
         else [repr(r["lacunas"])]},
        linked("dois_planos_no_mesmo_prd", ["--json"], 0, "matriz", check_matrix),
        linked("impacto_de_regra", ["--impact", "PRD-001/RN-01", "--json"], 0, "alvo", expect_json({
            "ca": ["PRD-001/CA-01"],
            "tarefas": ["PLAN-001/T-01 (Pendente)", "PLAN-003/T-01 (Pendente)"],
            "codigo": ["src/extrato.py", "src/saque.py"],
            "testes": ["tests/test_saque.py (CA-01)"],
            "testes_a_conferir": ["tests/test_outro.py (CA-01)"]})),
        linked("impacto_de_adr", ["--impact", "ADR-01", "--json"], 0, "alvo", expect_json({
            "rn": ["PRD-002/RN-01"], "ca": ["PRD-002/CA-01"], "tarefas": []})),
        linked("impacto_de_arquivo", ["--impact", "src/extrato.py", "--json"], 0, "alvo", expect_json({
            "rn": ["PRD-001/RN-01", "PRD-002/RN-09"], "tarefas": ["PLAN-003/T-01 (Pendente)"]})),
        linked("impacto_ambiguo", ["--impact", "RN-01"], 2, "informe PRD-001/RN-01 ou PRD-002/RN-01"),
        linked("impacto_de_alvo_inexistente", ["--impact", "src/nada.py"], 2, "nem arquivo com historico"),
        linked("proximo_numero_livre", ["--json"], 0, "proximo_numero",
               expect_json({"proximo_numero": "004"}), script="status.py"),
        plan_case("impacto_ausente_avisa", "—", drop("## Impacto"), 0, "secao ausente: 'Impacto'",
                  base=build_quick_plan()),
    ]


def urgent(plan, words='sim — usuário: "publica já, o cliente parou"'):
    return plan.replace("**Decisão arq", "**Urgência:** {}\n**Decisão arq".format(words), 1)


def status_cases():
    """Urgência, plano encerrado e reviews arquivadas."""
    valid = "0 error(s), 0 warning(s)"
    done = build_fix_plan(done=True)

    def project(plan, review_folder=None, review=None):
        def setup(workspace):
            write(workspace / "docs" / "plans" / "PLAN-002-correcao.md", plan)
            if review_folder:
                write(workspace / "docs" / review_folder / "REVIEW-PLAN-002-T-01-2026-12-23.md",
                      review or REVIEW)
        return setup

    def status(name, setup, expected, argv=("--json",)):
        return {"name": name, "rule": "—", "script": "status.py", "setup": setup,
                "argv": lambda w: ["--root", str(w)] + list(argv), "exit": 0,
                "expect": "planos_encerrados", "check_json": expected}

    def closed(report):
        return expect_json({
            "planos": [], "urgencias_abertas": [],
            "planos_encerrados": [
                {"arquivo": "PLAN-002-correcao.md", "tipo": "Correção", "tarefas": 1}],
        })(report)

    still_open = expect_json({"planos_encerrados": [], "urgencias_abertas": ["PLAN-002-correcao.md"]})
    fix = plan_case("urgencia_valida", "—", urgent, 0, "PRD citado nao encontrado", base=build_fix_plan())
    return [
        fix,
        plan_case("urgencia_sem_palavras", "urgência sem quem autorizou",
                  lambda p: urgent(p, "sim"), 1, "urgencia sem as palavras", base=build_fix_plan()),
        plan_case("urgencia_fora_da_correcao", "urgência em Manutenção", urgent, 1,
                  "so vale na trilha Correção", base=build_upkeep_plan()),
        plan_case("urgencia_nao", "—", lambda p: urgent(p, "não"), 0, valid, base=build_upkeep_plan()),
        status("urgencia_sem_review_fica_aberta", project(urgent(done)), still_open),
        status("urgencia_com_correcao_pendente", project(urgent(done), "reviews", behavior_review()),
               still_open),
        status("urgencia_revisada_encerra", project(urgent(done), "reviews"), closed),
        status("review_arquivada_conta", project(done, "reviews/archive"), closed),
        status("encerrado_com_pendencia",
               project(done + "\n## Pontos de validação humana\n\n- [x] Conferir a tela\n"
                       "- [ ] Testar o desligamento — *bloqueia: push*\n\n## Fora do escopo\n\n- [ ] Outra coisa\n",
                       "reviews"),
               expect_json({"planos": [], "pendencias_abertas": [{
                   "arquivo": "PLAN-002-correcao.md",
                   "itens": [{"item": "Testar o desligamento — bloqueia: push", "bloqueia": "push"}]}]})),
        status("encerrado_com_todos", project(done, "reviews"),
               lambda r: [] if [p["arquivo"] for p in r["planos"]] == ["PLAN-002-correcao.md"]
               else [repr(r["planos"])], ("--json", "--todos")),
    ]


def build_integration(report, late=None, source="src/saque.py"):
    """Branch com o codigo revisado, a correcao e, com `late`, um commit depois."""
    def setup(workspace):
        git = fixture_git(workspace)

        def commit(name, content):
            write(workspace / name, content)
            subprocess.run(git + ["add", "."], check=True)
            subprocess.run(git + ["commit", "-q", "-m", name], check=True)
            return subprocess.run(git + ["rev-parse", "--short", "HEAD"], check=True,
                                  stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()

        subprocess.run(git + ["init", "-q"], check=True)
        reviewed = commit(source, "1\n")
        fixed = commit(source, "2\n") if "## Fechamento" in report else reviewed
        text = report.replace("> **Commit revisado:** `abc1234`",
                              "> **Commit revisado:** `{}`".format(reviewed)).replace("abc1234", fixed)
        text = text.replace("{velho}", reviewed)
        commit("docs/reviews/REVIEW-T-01-2026-09-22.md", text)
        if late:
            commit(late, "3\n")
    return setup


def optional_review(closure):
    """R-01 Importante que nao segura a integracao, corrigido a pedido do usuario."""
    return behavior_review(closure).replace(FIX_FIRST, "")


REVIEW_TEMPLATE = SCRIPTS_DIR.parent / "skills" / "reviewer-leanwork" / "references" / "review-template.md"


def template_severity_titles():
    """Titulos de nivel 3 de 'Findings detalhados', como estao no template."""
    text = REVIEW_TEMPLATE.read_text(encoding="utf-8")
    section = text.split("\n## Findings detalhados\n", 1)[1].split("\n## ", 1)[0]
    return [line for line in section.split("\n") if line.startswith("### ")]


def sectioned_review(sections, closure=None):
    """REVIEW com as secoes dadas, [(titulo, quantos findings)], numeradas em sequencia."""
    start = REVIEW.index("### 🟡 Importantes")
    end = REVIEW.index("---\n\n## Cobertura por RN")
    finding = REVIEW[REVIEW.index("#### R-01"):end]
    body, number = "", 0
    for title, count in sections:
        body += title + "\n\n"
        for _ in range(count):
            number += 1
            body += finding.replace("R-01", "R-{:02d}".format(number))
    text = REVIEW[:start] + body + REVIEW[end:]
    if closure is None:
        return text
    return text.replace("## Conclusão", closure + "\n---\n\n## Conclusão")


def closure_for(count):
    """Fechamento com linha corrigida para R-01 a R-NN."""
    row = CLOSURE_READ[CLOSURE_READ.index("| R-01 |"):]
    return CLOSURE_READ.replace(
        row, "".join(row.replace("R-01", "R-{:02d}".format(n)) for n in range(1, count + 1))
    )


def check_template_titles(workspace):
    """Cada titulo do template, sozinho, da a severidade ao finding que vem nele."""
    from validate_review import Diagnostics, collect_findings

    found = []
    for title in template_severity_titles():
        lines = [title, "", "#### R-01 — x"]
        found.append(collect_findings(lines, [False] * 3, Diagnostics())[0].severity)
    expected = ["Bloqueante", "Importante", "Sugestão"]
    if found == expected:
        return []
    return ["titulos {!r} lidos como {!r}".format(template_severity_titles(), found)]


def severity_title_cases():
    """O titulo da secao decide a severidade: o do template, e as variantes dele."""
    blockers, important, suggestions = template_severity_titles()[:3]
    survivor = "| 2 | `src/modulo1.py:30` | Retorno trocado de 200 para 204 | {} |"
    cases = [
        {"name": "integra_sugestao_sem_linha", "rule": "—", "script": "validate_review.py",
         "setup": build_integration(sectioned_review([(important, 2), (suggestions, 3)], closure_for(4))),
         "argv": lambda w: REVIEW_ARGV(w) + ["--root", str(w), "--integrate", "HEAD"],
         "exit": 0, "expect": "0 error(s), 0 warning(s)"},
        dict(review_case("review_titulos_do_template", "título do template que o validador não reconhece",
                         None, 0, "0 error(s)"), check=check_template_titles),
        review_case("review_sugestao_nao_herda_bloqueante", "—",
                    lambda t: sectioned_review([(blockers, 0), (suggestions, 1)]), 0, "0 error(s)"),
        review_case("review_sensor_sugestao_depois_de_importante",
                    "mutante sobrevivente apontando para Sugestão, com Importante no relatório",
                    lambda t: sectioned_review([(important, 1), (suggestions, 1)]).replace(
                        survivor.format("✅ Morto"), survivor.format("❌ Sobreviveu → R-02")),
                    1, "aponta para R-02, que nao e Importante nem Bloqueante"),
        review_case("review_exemplo_quebrou_so_sugestao",
                    "exemplo que quebrou a regra apontando para Sugestão, com Bloqueante no relatório",
                    lambda t: sectioned_review([(blockers, 1), (suggestions, 1)])
                    .replace("⚠️ Aprovado com ressalvas", "⛔ Bloqueado")
                    .replace("| aceito, saldo 0 | não |", "| recusado | sim — ver R-02 |"),
                    1, "quebrou a regra e nao aponta um R-XX Bloqueante"),
        review_case("review_fechamento_sem_sugestao_do_bloqueado", "—",
                    lambda t: sectioned_review([(blockers, 1), (suggestions, 1)], CLOSURE)
                    .replace("⚠️ Aprovado com ressalvas", "⛔ Bloqueado"),
                    0, "0 error(s), 0 warning(s)"),
        review_case("review_sugestao_adiada_do_bloqueado", "—",
                    lambda t: sectioned_review(
                        [(blockers, 1), (suggestions, 1)],
                        CLOSURE + '| R-02 | — | usuário: "fica para depois" | adiado |\n')
                    .replace("⚠️ Aprovado com ressalvas", "⛔ Bloqueado"),
                    0, "0 error(s), 0 warning(s)"),
    ]
    def integrating(name, rule, sections, exit_code, expect, mutate=lambda t: t):
        count = sum(c for _, c in sections)
        report = mutate(sectioned_review(sections, closure_for(count)))
        return {"name": name, "rule": rule, "script": "validate_review.py",
                "setup": build_integration(report),
                "argv": lambda w: REVIEW_ARGV(w) + ["--root", str(w), "--integrate", "HEAD"],
                "exit": exit_code, "expect": expect}

    in_title = [("Achados da tarefa:", 1)]  # paragrafo, nao titulo
    by_group = lambda t: t.replace("#### R-", "##### R-").replace("##### R-01", "#### Módulo de saque\n\n##### R-01")
    cases += [
        integrating("integra_titulo_desconhecido", "finding em seção de severidade desconhecida",
                    [(important, 1), ("### Observações", 1)], 1,
                    "R-02 (secao 'Observações')"),
        integrating("integra_finding_sem_secao", "finding sem seção de severidade",
                    in_title, 1, "R-01 (secao 'Findings detalhados')",
                    lambda t: t.replace("#### R-01 — ", "#### R-01 — Bloqueante — ")),
        integrating("integra_subtitulo_dentro_da_severidade", "—", [(important, 2)], 0,
                    "0 error(s), 0 warning(s)", by_group),
        integrating("integra_titulo_desconhecido_sem_finding", "—",
                    [("### Resumo do round", 0), (important, 1)], 0, "0 error(s), 0 warning(s)"),
        review_case("review_titulo_desconhecido_sem_integrate", "—",
                    lambda t: sectioned_review([(important, 1), ("### Observações", 1)]), 0, "0 error(s)"),
    ]
    # Depois de Bloqueantes vazia: titulo nao reconhecido herda e exige 'Bloqueado'.
    for name, title in (("singular", "Sugestão"), ("singular_sem_acento", "Sugestao"),
                        ("plural_sem_acento", "Sugestoes"), ("maiusculas", "SUGESTÕES")):
        cases.append(review_case(
            "review_titulo_sugestao_" + name, "—",
            lambda t, title=title: sectioned_review([(blockers, 0), ("### " + title, 1)]),
            0, "0 error(s)"))
    for name, title in (("singular", "Importante"), ("plural", "Importantes")):
        cases.append(review_case(
            "review_titulo_importante_" + name, "—",
            lambda t, title=title: sectioned_review([(blockers, 0), ("### " + title, 1)]),
            0, "0 error(s)"))
    cases.append(review_case(
        "review_titulo_bloqueante_singular", "finding Bloqueante com título no singular",
        lambda t: sectioned_review([(suggestions, 0), ("### Bloqueante", 1)]),
        1, "1 finding(s) Bloqueante(s) (R-01)"))
    return cases


BRANCH = "task/PLAN-002-T-01"
REPORT = "docs/reviews/REVIEW-PLAN-002-T-01-2026-12-26.md"


def merge_hook_cases():
    """git merge de branch de tarefa: so com relatorio commitado e aprovado."""
    def project(report=None, late=False, plan=None):
        def setup(workspace):
            git = fixture_git(workspace)

            def commit(name, content):
                write(workspace / name, content)
                subprocess.run(git + ["add", "."], check=True)
                subprocess.run(git + ["commit", "-q", "-m", name], check=True)

            subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
            commit("src/base.py", "0\n")
            subprocess.run(git + ["switch", "-q", "-c", BRANCH], check=True)
            if plan:
                write(workspace / "docs" / "plans" / "PLAN-002-correcao.md", plan)
            commit("src/saque.py", "1\n")
            if report:
                tip = subprocess.run(git + ["rev-parse", "--short", "HEAD"], check=True,
                                     stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()
                commit(REPORT, report.replace("`abc1234`", "`{}`".format(tip)))
            if late:
                commit("src/saque.py", "2\n")
            subprocess.run(git + ["switch", "-q", "main"], check=True)
        return setup

    def documents_after(workspace):
        """Tarefa integrada, base alterada por fora, e a branch volta so com documento."""
        good(workspace)
        git = fixture_git(workspace)
        for args in (["merge", "-q", "--no-ff", "-m", "T-01", BRANCH], ["branch", "-q", "-D", BRANCH]):
            subprocess.run(git + args, check=True)
        for name, branch in (("src/outra.py", None), ("docs/nota.md", BRANCH)):
            if branch:
                subprocess.run(git + ["switch", "-q", "-c", branch], check=True)
            write(workspace / name, "x\n")
            subprocess.run(git + ["add", "."], check=True)
            subprocess.run(git + ["commit", "-q", "-m", name], check=True)

    def case(name, rule, setup, command, exit_code, expect=""):
        return {"name": "merge_" + name, "rule": rule, "script": "hook_merge.py", "setup": setup,
                "argv": lambda w: [], "exit": exit_code, "expect": expect,
                "stdin": lambda w: json.dumps({
                    "hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(w),
                    "tool_input": {"command": command.replace("{cwd}", w.as_posix())}})}

    merge = 'git merge --no-ff {} -m "Integra T-01: saque; ajuste\n\nRefs: PLAN-002/T-01"'.format(BRANCH)
    full = "git switch -q main && " + merge + " 2>&1 | tail -3 && git branch -d " + BRANCH
    heredoc = ("git merge --no-ff -m \"$(cat <<'EOF'\nIntegra T-01: d'água\n\nRefs: PLAN-002/T-01\nEOF\n)\" "
               + BRANCH)
    good = project(optional_review(CLOSURE_READ))
    alone = "num comando separado"
    return [
        case("aprovado", "—", good, full, 0),
        case("aprovado_heredoc", "—", good, heredoc, 0),
        case("aprovado_de_outra_pasta", "—", good, 'cd "{cwd}" && ' + merge, 0),
        case("sem_relatorio", "merge sem relatório", project(), merge, 2, "nao tem o relatorio"),
        case("heredoc_sem_relatorio", "merge sem relatório", project(), heredoc, 2, "nao tem o relatorio"),
        case("urgente_sem_relatorio", "—", project(plan=urgent(build_fix_plan())), merge, 0),
        case("so_documento_com_base_alterada", "—", documents_after, full, 0),
        case("codigo_novo", "código mudou depois da review", project(REVIEW, late=True), full, 2,
             "codigo mudou depois do commit conferido"),
        case("correcao_pendente", "Importante a corrigir aberto", project(behavior_review()), merge, 2,
             "ainda segura(m) a integracao"),
        case("com_commit_junto", "commit e merge no mesmo comando", good,
             'git commit -qm "fecha"\n' + full, 2, alone),
        case("com_outro_comando_depois", "—", good,
             full + "\nsed -i 's/a/b/' memoria.md; git rev-list --count main | head -1", 0),
        case("dois_merges", "dois merges de tarefa no mesmo comando", good,
             merge + " && git merge --no-ff task/PLAN-002-T-02", 2, "um merge de tarefa por comando"),
        case("com_gate_junto", "gate e merge no mesmo comando", good,
             "python validate_review.py R --integrate x | tail -3; " + merge, 2, alone),
        case("branch_por_variavel", "branch por variável", good,
             "B=" + BRANCH + "; git merge --no-ff $B", 2, "por extenso"),
        case("outra_branch", "—", project(), "git merge origin/main", 0),
        case("abort", "—", project(), "git merge --abort && git switch " + BRANCH, 0),
        case("so_citado", "—", project(),
             "git commit -m \"nota: git merge " + BRANCH + "\"", 0),
        case("evento_ilegivel", "—", project(), "", 0),
    ]


def add_hook_cases():
    """git add em branch de tarefa: arquivo nao rastreado so entra pelo nome."""
    def project(branch=BRANCH):
        def setup(workspace):
            git = fixture_git(workspace)
            subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
            write(workspace / "src" / "saque.py", "0\n")
            write(workspace / "docs" / "prototype" / "index.html", "x\n")
            write(workspace / ".gitignore", "*.log\n")
            subprocess.run(git + ["add", "."], check=True)
            subprocess.run(git + ["commit", "-q", "-m", "base"], check=True)
            if branch != "main":
                subprocess.run(git + ["switch", "-q", "-c", branch], check=True)
            write(workspace / "src" / "saque.py", "1\n")
            write(workspace / "src" / "saida.log", "x\n")
            write(workspace / "docs" / "prototype" / "index.html", "y\n")
            write(workspace / "docs" / "prototype" / "reference" / "clientes.png", "x\n")
        return setup

    def case(name, rule, command, exit_code, expect="", setup=None):
        return {"name": "add_" + name, "rule": rule, "script": "hook_add.py",
                "setup": setup or project(), "argv": lambda w: [], "exit": exit_code, "expect": expect,
                "stdin": lambda w: json.dumps({
                    "hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(w),
                    "tool_input": {"command": command.replace("{cwd}", w.as_posix())}})}

    rule, listed = "git add de pasta com arquivo não rastreado", "docs/prototype/reference/clientes.png"
    return [
        case("pasta", rule, "git add src docs/prototype && git commit -m x", 2, listed),
        case("tudo", rule, "git add -A", 2, listed),
        case("ponto", rule, "cd docs && git add .", 2, listed),
        case("curinga", rule, "git add docs/prototype/*", 2, listed),
        case("outra_pasta", rule, "git -C docs add prototype", 2, listed),
        case("barra_invertida", rule, "git add docs\\prototype", 2, listed),
        case("branch_criada_no_comando", rule, "git switch -c " + BRANCH + "; git add docs", 2, listed,
             project("main")),
        case("arquivo_pelo_nome", "—", "git add docs/prototype/index.html " + listed, 0),
        case("pasta_so_com_rastreado", "—", 'cd "{cwd}" && git add src', 0),
        case("so_rastreados", "—", "git add -u && git add -n .", 0),
        case("fora_da_tarefa", "—", "git add -A", 0, "", project("main")),
        case("so_citado", "—", 'echo "git add -A"', 0),
    ]


def late_proof_cases():
    """check_tests antes do commit, e a prova que ja estava la."""
    plan = plan_with_proof(build_plan())
    proof = "def CA_01_saque_dentro_do_saldo():\n    assert saldo() == 50\n"

    def case(name, rule, prepare, expect, argv=()):
        def setup(workspace):
            git = fixture_git(workspace)

            def commit(message):
                subprocess.run(git + ["add", "-A"], check=True)
                subprocess.run(git + ["commit", "-q", "--allow-empty", "-m", message], check=True)

            subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
            write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", plan)
            commit("plano\n\nRefs: PLAN-001/T-01")
            prepare(workspace, commit)
        return {"name": name, "rule": rule, "script": "check_tests.py", "setup": setup,
                "argv": lambda w: ["--base", "main", "--root", str(w), "--plan",
                                   str(w / "docs" / "plans" / "PLAN-001-fixture.md"),
                                   "--task", "T-01"] + list(argv),
                "exit": 0, "expect": expect}

    def new_file(workspace, commit):
        write(workspace / "tests" / "test_saque.py", proof)

    def empty_file(workspace, commit):
        write(workspace / "tests" / "test_saque.py", "def test_x():\n    pass\n")

    def edited(workspace, commit):
        write(workspace / "tests" / "test_saque.py", "")
        commit("base")
        write(workspace / "tests" / "test_saque.py", proof)

    def integrated(message):
        def prepare(workspace, commit):
            write(workspace / "tests" / "test_saque.py", proof)
            commit(message)
            subprocess.run(fixture_git(workspace) + ["switch", "-q", "-c", "task/PLAN-001-T-01"], check=True)
            write(workspace / "src" / "saque.py", "2\n")
            commit("correção")
        return prepare

    clean = "0 error(s), 0 warning(s)"
    return [
        case("tests_prova_nao_versionada", "—", new_file, clean),
        case("tests_prova_nao_commitada", "—", edited, clean),
        case("tests_nao_versionado_sem_assercao", "teste novo sem asserção", empty_file,
             "sem nenhuma asserção nova"),
        case("tests_head_ignora_a_arvore", "prova fora do commit", new_file,
             "nao aparece em teste novo", ("--head", "HEAD")),
        case("tests_prova_ja_integrada", "—", integrated("feat\n\nRefs: PLAN-001/T-01, CA-01"), clean,
             ("--head", "task/PLAN-001-T-01")),
        case("tests_prova_de_outra_tarefa", "prova que já existia", integrated("feat\n\nRefs: PLAN-001/T-02"),
             "ja existia e o nome nao mudou", ("--head", "task/PLAN-001-T-01")),
    ]


def integration_cases():
    """Commit revisado antes do merge e arquivo nao versionado antes do commit."""
    def case(name, rule, report, exit_code, expect, late=None, source="src/saque.py"):
        return {"name": name, "rule": rule, "script": "validate_review.py",
                "setup": build_integration(report, late, source),
                "argv": lambda w: REVIEW_ARGV(w) + ["--root", str(w), "--integrate", "HEAD"],
                "exit": exit_code, "expect": expect}

    def forgotten(workspace):
        subprocess.run(fixture_git(workspace) + ["init", "-q"], check=True)
        write(workspace / "src" / "novo.py", "x\n")

    def commit_argv(extra):
        return lambda w: ["--message", "Saque\n\nRefs: T-01", "--root", str(w)] + extra

    return [
        review_case("review_sem_commit_revisado", "—", drop("> **Commit revisado:**"), 0,
                    "sem '**Commit revisado:**'"),
        case("integra_o_que_foi_revisado", "—", optional_review(POSTPONED), 0, "0 error(s)"),
        case("integra_importante_sem_destino", "Importante sem linha no Fechamento", REVIEW, 1,
             "R-01: Importante sem linha no Fechamento"),
        case("integra_correcao_sem_review", "correção de produção sem review",
             optional_review(CLOSURE), 1, "sem '**Review da correção:**'"),
        case("integra_correcao_com_problema", "review da correção com problema",
             optional_review(CLOSURE_READ.replace("✅ sem problema", "❌ a corrida continua")), 1,
             "o problema achado ainda segura"),
        case("integra_correcao_de_outro_commit", "review da correção de commit anterior",
             optional_review(CLOSURE_READ.replace("problema, no commit `abc1234`", "problema, no commit `{velho}`")),
             1, "Review da correção nao cobre"),
        case("integra_correcao_dispensada", "—",
             optional_review(CLOSURE_READ.replace("✅ sem problema, no commit `abc1234`",
                                                  'dispensada — usuário: "pode integrar"')), 0, "0 error(s)"),
        case("integra_correcao_so_de_teste", "—", optional_review(CLOSURE), 0, "0 error(s)",
             source="tests/test_saque.py"),
        case("integra_com_codigo_novo", "código mudou depois da review", REVIEW, 1,
             "codigo mudou depois do commit conferido", late="src/saque.py"),
        case("integra_com_documento_novo", "—", optional_review(POSTPONED), 0, "0 error(s)", late="docs/plans/nota.md"),
        case("integra_com_correcao_pendente", "Importante a corrigir sem Fechamento",
             behavior_review(), 1, "R-01 ainda segura(m) a integracao"),
        case("integra_correcao_opcional", "—", optional_review(CLOSURE_READ), 0, "0 error(s), 0 warning(s)"),
        case("integra_correcao_opcional_vermelha", "prova falhando no Fechamento",
             optional_review(CLOSURE.replace("✅ verde", "❌")), 1, "R-01: a prova continua falhando"),
        case("integra_testado_citado_primeiro", "—",
             behavior_review(CLOSURE_READ.replace("falharam, no commit `abc1234`\n",
                                             "falharam, no commit `abc1234`; o front em `HEAD~2`, `{velho}`\n")),
             0, "0 error(s)"),
        case("integra_depois_do_fechamento", "—", behavior_review(CLOSURE_READ), 0, "0 error(s)"),
        case("integra_com_codigo_depois_do_fechamento", "código mudou depois do Fechamento",
             behavior_review(CLOSURE_READ), 1, "codigo mudou depois do commit conferido", late="src/outro.py"),
        {"name": "commit_arquivo_esquecido", "rule": "—", "script": "check_commit.py", "setup": forgotten,
         "argv": commit_argv(["--untracked"]), "exit": 0, "expect": "nao versionado, fica fora do commit: src/"},
        {"name": "commit_sem_untracked", "rule": "—", "script": "check_commit.py", "setup": forgotten,
         "argv": commit_argv([]), "exit": 0, "expect": "0 error(s), 0 warning(s)"},
    ]


def build_cases():
    cases = type_cases() + adr_cases() + link_cases() + status_cases() + integration_cases()
    cases += merge_hook_cases() + add_hook_cases() + late_proof_cases()
    cases += severity_title_cases()
    cases += [example_fix_case("validate_plan.py"), example_fix_case("validate_ids.py")]

    # -- validate_plan: caso valido ---------------------------------------
    cases.append(
        plan_case("plan_valido", "—", None, 0, "0 error(s), 0 warning(s)")
    )

    # -- validate_plan: forma de arquivo (envelope e fim de linha) --------
    cases.append(
        plan_case(
            "plan_com_envelope",
            "—",
            None,
            0,
            "0 error(s), 0 warning(s)",
            base=envelope(build_plan()),
        )
    )
    # Nenhum mutante de `read_lines` morre neste caso: toda regex dos
    # validadores termina em `\s*$`, que ja absorve o `\r`. O caso fica como
    # guarda de regressao da propriedade que importa ao usuario Windows - um
    # arquivo CRLF valida limpo - e nao como prova de que a normalizacao pesa.
    cases.append(
        {
            "name": "plan_crlf",
            "rule": "—",
            "script": "validate_plan.py",
            "setup": lambda w: write_crlf(
                w / "docs" / "plans" / "PLAN-001-fixture.md", build_plan()
            ),
            "argv": PLAN_ARGV,
            "exit": 0,
            "expect": "0 error(s), 0 warning(s)",
        }
    )

    # -- validate_plan: um caso por ERROR declarado em T-02 ---------------
    cases.append(
        plan_case(
            "plan_secao_ausente",
            "seção obrigatória ausente",
            drop("## 8. Pontos de validação humana"),
            1,
            "secao obrigatoria ausente: 'Pontos de validação humana'",
        )
    )
    cases.append(
        plan_case(
            "plan_status_ausente",
            "tarefa sem campo Status",
            drop("- **Status:** Pendente"),
            1,
            "campo obrigatorio ausente: '**Status:**'",
        )
    )
    cases.append(
        plan_case(
            "plan_status_fora_do_vocabulario",
            "Status fora do vocabulário fixo",
            swap("- **Status:** Pendente", "- **Status:** Feito"),
            1,
            "Status 'Feito' fora do vocabulario fixo",
        )
    )
    cases.append(
        plan_case(
            "plan_status_como_checkbox",
            "Status representado como checkbox",
            swap("- **Status:** Pendente", "- [ ] **Status:** Pendente"),
            1,
            "Status representado como checkbox",
        )
    )
    cases.append(
        plan_case(
            "plan_complexidade_ausente",
            "tarefa sem campo Complexidade",
            drop("- **Complexidade:** Baixa"),
            1,
            "campo obrigatorio ausente: '**Complexidade:**'",
        )
    )
    cases.append(
        plan_case(
            "plan_depende_de_ausente",
            "tarefa sem campo Depende de",
            drop("- **Depende de:**"),
            1,
            "campo obrigatorio ausente: '**Depende de:**'",
        )
    )
    cases.append(
        plan_case(
            "plan_camadas_ausente",
            "tarefa sem campo Portas de mão única",
            drop("- **Portas de mão única:** nenhuma"),
            1,
            "campo obrigatorio ausente: '**Portas de mão única:**'",
        )
    )
    cases.append(
        plan_case(
            "plan_warn_campo_antigo_de_arquivos",
            "—",
            swap(
                "- **Portas de mão única:** nenhuma",
                "- **Camadas/arquivos afetados:**\n  - `src/modulo1` *(novo)*",
            ),
            0,
            "campo '**Camadas/arquivos afetados:**' e do formato anterior a 2.0.0",
        )
    )
    cases.append(
        plan_case(
            "plan_portas_com_lista",
            "—",
            swap(
                "- **Portas de mão única:** nenhuma",
                "- **Portas de mão única:**\n  - migration — coluna `saldo` nova",
            ),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        plan_case(
            "quick_plan_com_porta_de_mao_unica",
            "trilha rápida declarando porta de mão única",
            swap(
                "- **Portas de mão única:** nenhuma",
                "- **Portas de mão única:** migration — coluna `saldo` nova",
            ),
            1,
            "trilha rapida com porta de mao unica declarada",
            base=build_quick_plan(),
        )
    )
    cases.append(
        plan_case(
            "plan_bloco_criterio_ausente",
            "tarefa sem bloco Critério de aceite",
            drop("**Critério de aceite (testável):**"),
            1,
            "bloco obrigatorio ausente: '**Critério de aceite (testável):**'",
        )
    )
    cases.append(
        plan_case(
            "plan_bloco_testes_ausente",
            "tarefa sem bloco Testes a escrever",
            drop("**Testes a escrever:**"),
            1,
            "bloco obrigatorio ausente: '**Testes a escrever:**'",
        )
    )
    cases.append(
        plan_case(
            "plan_criterio_sem_itens",
            "Critério de aceite sem nenhum item de checkbox",
            swap(
                "- [ ] O módulo 1 responde ao caso principal",
                "O módulo 1 precisa funcionar.",
            ),
            1,
            "sem nenhum item de lista",
        )
    )
    cases.append(
        plan_case(
            "plan_criterio_vazio",
            "Critério de aceite sem conteúdo",
            swap("- [ ] O módulo 1 responde ao caso principal\n", ""),
            1,
            "sem nenhum item de lista",
        )
    )
    cases.append(
        plan_case(
            "plan_criterio_lista_simples",
            "—",
            lambda plan: plan.replace("- [ ] O módulo", "- O módulo"),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        plan_case(
            "plan_id_malformado",
            "ID de tarefa fora do padrão T-NN",
            swap("#### T-03 — Tarefa número 3", "#### T-3 — Tarefa número 3"),
            1,
            "ID de tarefa malformado 'T-3'",
        )
    )
    cases.append(
        plan_case(
            "plan_id_duplicado",
            "ID de tarefa repetido",
            swap("#### T-03 — Tarefa número 3", "#### T-02 — Tarefa número 3"),
            1,
            "T-02 duplicado",
        )
    )
    cases.append(
        plan_case(
            "plan_sequencia_com_buraco",
            "sequência de tarefas com buraco",
            swap("#### T-03 — Tarefa número 3", "#### T-05 — Tarefa número 3"),
            1,
            "sequencia de tarefas com buraco",
        )
    )
    cases.append(
        plan_case(
            "plan_dependencia_inexistente",
            "Depende de aponta para tarefa inexistente",
            swap("- **Depende de:** T-02", "- **Depende de:** T-09"),
            1,
            "depende de T-09, que nao existe no plano",
        )
    )
    cases.append(
        plan_case(
            "plan_dependencia_para_frente",
            "dependência para frente",
            swap("- **Depende de:** nenhuma", "- **Depende de:** T-03"),
            1,
            "dependencia para frente",
        )
    )
    blocked_heading = "#### T-02 — Tarefa número 2\n\n- **Status:** "
    cases.append(
        plan_case(
            "plan_bloqueado_sem_motivo",
            "Status Bloqueado sem campo Bloqueio",
            swap(blocked_heading + "Pendente", blocked_heading + "Bloqueado"),
            1,
            "Status 'Bloqueado' sem campo '**Bloqueio:**'",
        )
    )
    cases.append(
        plan_case(
            "plan_bloqueado_motivo_vazio",
            "campo Bloqueio sem motivo",
            swap(
                blocked_heading + "Pendente",
                blocked_heading + "Bloqueado\n- **Bloqueio:**",
            ),
            1,
            "sem campo '**Bloqueio:**'",
        )
    )
    cases.append(
        plan_case(
            "plan_bloqueado_com_motivo",
            "—",
            swap(
                blocked_heading + "Pendente",
                blocked_heading + "Bloqueado\n"
                "- **Bloqueio:** R-01 (REVIEW-T-02-2026-09-22)",
            ),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        plan_case(
            "plan_historico_legado_ignorado",
            "—",
            lambda plan: plan
            + "\n## 11. Histórico de execução\n\n"
            "| Tarefa | Status | Concluída em | Commit | Observação |\n"
            "|--------|--------|--------------|--------|------------|\n"
            "| T-02 | Concluído | — | — | — |\n",
            0,
            "0 error(s), 0 warning(s)",
        )
    )

    # -- validate_plan: WARNs nao mudam o exit code -----------------------
    cases.append(
        plan_case(
            "plan_warn_muitos_criterios",
            "—",
            swap(
                "- [ ] O módulo 1 responde ao caso principal",
                "- [ ] Critério um\n- [ ] Critério dois\n- [ ] Critério três\n"
                "- [ ] Critério quatro\n- [ ] Critério cinco\n- [ ] Critério seis",
            ),
            0,
            "6 criterios de aceite (limiar 5)",
        )
    )
    cases.append(
        plan_case(
            "plan_warn_sem_mapa_de_dependencias",
            "—",
            None,
            0,
            "sem secao 'Mapa de dependências'",
            base=build_plan(task_count=6),
        )
    )
    cases.append(
        plan_case(
            "plan_warn_placeholder",
            "—",
            swap("**Status:** Rascunho", "**Status:** Rascunho\n**Data:** AAAA-MM-DD"),
            0,
            "placeholder de template nao preenchido: AAAA-MM-DD",
        )
    )
    cases.append(
        plan_case(
            "plan_link_com_barra_nao_e_placeholder",
            "—",
            swap(
                "**Status:** Rascunho",
                "**Status:** Rascunho\n**Fonte:** [code.claude.com/docs/en/hooks](https://code.claude.com/docs/en/hooks)",
            ),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        plan_case(
            "plan_warn_testes_vazio",
            "—",
            swap("- *Unit:* módulo 1 rejeita entrada vazia", ""),
            0,
            "'Testes a escrever' vazio",
        )
    )
    cases.append(
        plan_case(
            "plan_strict_promove_warn",
            "—",
            swap("**Status:** Rascunho", "**Status:** Rascunho\n**Data:** AAAA-MM-DD"),
            1,
            "1 error(s), 0 warning(s)",
            argv=lambda w: PLAN_ARGV(w) + ["--strict"],
        )
    )
    cases.append(
        plan_case(
            "plan_com_mapa_nao_avisa",
            "—",
            None,
            0,
            "0 error(s), 0 warning(s)",
            base=build_plan(task_count=6, with_map=True),
        )
    )

    # -- validate_plan: regras da 2.3.0 (prova, padrao, aprovacao, mapa) --
    with_valida = swap("- **Depende de:** nenhuma\n", "- **Depende de:** nenhuma\n- **Valida:** CA-01\n")
    cases.append(plan_case(
        "plan_ca_com_prova", "—", None, 0, "0 error(s), 0 warning(s)",
        base=plan_with_proof(build_plan())))
    cases.append(plan_case(
        "plan_ca_sem_prova", "CA de Valida sem prova em Testes a escrever",
        with_valida, 1, "CA-01 de 'Valida' sem prova"))
    cases.append(plan_case(
        "plan_iniciado_ca_sem_prova_so_avisa", "—",
        lambda p: with_valida(p).replace("- **Status:** Pendente", "- **Status:** Em andamento", 1),
        0, "WARN T-01 (linha"))
    cases.append(plan_case(
        "plan_warn_prova_fora_da_convencao", "—",
        swap("`CA_01_saque_dentro_do_saldo`", "`saque_ok`"),
        0, "fora da convencao CA_01_descricao", base=plan_with_proof(build_plan())))
    cases.append(plan_case(
        "plan_sem_padrao_de_testes", "plano completo sem seção Padrão de testes",
        lambda p: p.replace("## 3. Padrão de testes", "## 3. Notas"),
        1, "secao ausente: 'Padrão de testes'"))
    cases.append(plan_case(
        "plan_warn_teste_adiado", "—",
        swap("- *Unit:* módulo 1 rejeita entrada vazia", "- *Integration:* coberto na T-03"),
        0, "teste adiado para outra tarefa"))
    cases.append(plan_case(
        "plan_aprovado_sem_aprovacao", "Status do plano além de Rascunho sem aprovação",
        swap("**Status:** Rascunho", "**Status:** Aprovado"),
        1, "Status do plano 'Aprovado' sem aprovacao registrada"))
    cases.append(plan_case(
        "plan_aprovado_valido", "—",
        swap("**Status:** Rascunho\n", APPROVED), 0, "0 error(s), 0 warning(s)"))
    cases.append(plan_case(
        "plan_execute_sem_aprovacao", "execução só parte de plano aprovado",
        None, 1, "plano sem aprovacao registrada",
        argv=lambda w: PLAN_ARGV(w) + ["--execute"]))
    cases.append(plan_case(
        "plan_execute_aprovado", "—",
        swap("**Status:** Rascunho\n", APPROVED), 0, "0 error(s), 0 warning(s)",
        argv=lambda w: PLAN_ARGV(w) + ["--execute"]))
    cases.append(plan_case(
        "plan_execute_iniciado_so_avisa", "—",
        swap("- **Status:** Pendente", "- **Status:** Concluído"),
        0, "WARN plano sem aprovacao registrada",
        argv=lambda w: PLAN_ARGV(w) + ["--execute"]))
    cases.append(plan_case(
        "quick_execute_sem_aprovacao", "trilha rápida também passa pela aprovação",
        None, 1, "plano sem aprovacao registrada",
        argv=lambda w: PLAN_ARGV(w) + ["--execute"], base=build_quick_plan()))
    cases.append(plan_case(
        "plan_warn_mapa_sem_seta", "—",
        drop("    T02[T-02 parte] --> T03[T-03 parte]"),
        0, "sem a seta T-02 --> T-03", base=build_plan(task_count=6, with_map=True)))
    cases.append(plan_case(
        "plan_warn_mapa_seta_extra", "—",
        swap("graph TD\n", "graph TD\n    T01 --> T04\n"),
        0, "tem a seta T-01 --> T-04, mas T-04 nao declara",
        base=build_plan(task_count=6, with_map=True)))
    cases.append(plan_case(
        "plan_mapa_com_e_comercial", "—",
        lambda p: p.replace("- **Depende de:** T-03", "- **Depende de:** T-02, T-03").replace(
            "    T03[T-03 parte] --> T04[T-04 parte]", "    T02 & T03 --> T04[T-04 parte]"),
        0, "0 error(s), 0 warning(s)", base=build_plan(task_count=4, with_map=True)))
    cases.append(plan_case(
        "plan_warn_reaproveita_inexistente", "—",
        swap("- **Depende de:** nenhuma\n", "- **Depende de:** nenhuma\n- **Reaproveita:** `src/nao/existe.py`\n"),
        0, "'Reaproveita' cita src/nao/existe.py, que nao existe",
        argv=lambda w: PLAN_ARGV(w) + ["--root", str(w)]))

    # -- rotas de resolucao de alvo (harness de T-01) ---------------------
    cases.append(
        plan_case(
            "rota_diretorio",
            "—",
            None,
            0,
            "0 error(s), 0 warning(s)",
            argv=lambda w: [str(w / "docs" / "plans")],
        )
    )
    cases.append(
        plan_case(
            "rota_auto_deteccao",
            "—",
            None,
            0,
            "0 error(s), 0 warning(s)",
            argv=lambda w: ["--root", str(w)],
        )
    )
    cases.append(
        {
            "name": "rota_ambiguidade",
            "rule": "dois planos candidatos no mesmo diretório",
            "script": "validate_plan.py",
            "setup": lambda w: (
                write(w / "docs" / "plans" / "PLAN-001-fixture.md", build_plan()),
                write(w / "docs" / "plans" / "PLAN-002-outro.md", build_plan()),
            ),
            "argv": lambda w: ["--root", str(w)],
            "exit": 2,
            "expect": "mais de um plano encontrado",
        }
    )
    cases.append(
        {
            "name": "rota_alvo_inexistente",
            "rule": "alvo informado não existe",
            "script": "validate_plan.py",
            "setup": lambda w: None,
            "argv": lambda w: [str(w / "docs" / "plans" / "NAO-EXISTE.md")],
            "exit": 2,
            "expect": "plano nao encontrado",
        }
    )

    # -- validate_ids -----------------------------------------------------
    cases.append(
        ids_case(
            "ids_valido",
            "—",
            build_traceable_plan(),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        ids_case(
            "ids_sem_spec_ui_e_sem_telas",
            "—",
            build_plan(task_count=2),
            0,
            "0 error(s), 0 warning(s)",
            prd=None,
            architecture=None,
            spec_ui=None,
        )
    )
    cases.append(
        ids_case(
            "ids_rn_inexistente",
            "RN citado no plano não existe no PRD",
            build_traceable_plan().replace("- **Implementa:** RN-01", "- **Implementa:** RN-09"),
            1,
            "RN-09 nao existe em PRD-001-fixture.md",
        )
    )
    cases.append(
        ids_case(
            "ids_ca_inexistente",
            "CA citado no plano não existe no PRD",
            build_traceable_plan().replace("- **Valida:** CA-01", "- **Valida:** CA-09"),
            1,
            "CA-09 nao existe em PRD-001-fixture.md",
        )
    )
    cases.append(
        ids_case(
            "ids_adr_inexistente",
            "ADR citado no plano não existe na arquitetura",
            build_traceable_plan().replace(
                "- **Decisões base:** ADR-01", "- **Decisões base:** ADR-09"
            ),
            1,
            "ADR-09 nao existe em proposta-arquitetural.md",
        )
    )
    cases.append(
        ids_case(
            "ids_tela_inexistente",
            "tela citada no plano não existe na SPEC-UI",
            build_traceable_plan().replace(
                "- **Telas:** UI-01 (default, vazio)", "- **Telas:** UI-09 (default)"
            ),
            1,
            "UI-09 nao existe em SPEC-UI-001-fixture.md",
        )
    )
    cases.append(
        ids_case(
            "ids_estado_de_tela_inexistente",
            "estado de tela citado não é definido pela SPEC-UI",
            build_traceable_plan().replace(
                "- **Telas:** UI-01 (default, vazio)",
                "- **Telas:** UI-01 (default, esgotado)",
            ),
            1,
            "estado 'UI-01.esgotado' nao esta definido na SPEC-UI",
        )
    )
    cases.append(
        ids_case(
            "ids_malformado",
            "ID fora do padrão de numeração",
            build_traceable_plan().replace("- **Implementa:** RN-01", "- **Implementa:** RN-1"),
            1,
            "ID malformado em 'Implementa:' -> 'RN-1'",
        )
    )
    cases.append(
        ids_case(
            "ids_warn_artefato_ausente",
            "—",
            build_traceable_plan(),
            0,
            "verificacao de RN pulada",
            prd=None,
        )
    )
    cases.append(
        ids_case(
            "ids_warn_gap_de_cobertura",
            "—",
            build_traceable_plan(),
            0,
            "RN definido(s) no PRD que nenhuma tarefa do plano cita: RN-02",
            prd=PRD.replace(
                "- **RN-01:** o saldo nunca fica negativo",
                "- **RN-01:** o saldo nunca fica negativo\n"
                "- **RN-02:** o extrato registra todo saque",
            ),
        )
    )

    # -- validate_review --------------------------------------------------
    cases.append(review_case("review_valido", "—", None, 0, "0 error(s), 0 warning(s)"))
    cases.append(
        review_case(
            "review_com_envelope",
            "—",
            lambda _: envelope(REVIEW),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        review_case(
            "review_recomendacao_placeholder",
            "recomendação final ainda no placeholder",
            swap(
                "**Recomendação final:** ⚠️ Aprovado com ressalvas",
                "**Recomendação final:** [✅ Aprovado / ⚠️ Aprovado com ressalvas / ⛔ Bloqueado]",
            ),
            1,
            "recomendacao final ainda no placeholder",
        )
    )
    cases.append(
        review_case(
            "review_recomendacao_fora_do_vocabulario",
            "recomendação final fora do vocabulário",
            swap(
                "**Recomendação final:** ⚠️ Aprovado com ressalvas",
                "**Recomendação final:** Aprovadíssimo",
            ),
            1,
            "fora do vocabulario",
        )
    )
    cases.append(
        review_case(
            "review_recomendacao_ausente",
            "recomendação final ausente",
            drop("**Recomendação final:**"),
            1,
            "recomendacao final ausente",
        )
    )
    cases.append(
        review_case(
            "review_bloqueante_sem_bloqueado",
            "finding Bloqueante com recomendação diferente de Bloqueado",
            swap("### 🟡 Importantes", "### 🔴 Bloqueantes"),
            1,
            "incoerencia de severidade: 1 finding(s) Bloqueante(s)",
        )
    )
    cases.append(
        review_case(
            "review_aprovado_com_finding",
            "recomendação Aprovado com finding aberto",
            swap(
                "**Recomendação final:** ⚠️ Aprovado com ressalvas",
                "**Recomendação final:** ✅ Aprovado",
            ),
            1,
            "recomendacao 'Aprovado' com 1 finding(s)",
        )
    )
    cases.append(
        review_case(
            "review_finding_sem_evidencia",
            "finding sem campo de evidência",
            drop("- **Evidência:** `src/modulo1.py:42`"),
            1,
            "R-01 (linha 25): sem campo '**Evidência:**'",
        )
    )
    cases.append(
        review_case(
            "review_evidencia_sem_arquivo_linha",
            "evidência de finding sem citação arquivo:linha",
            swap(
                "- **Evidência:** `src/modulo1.py:42`",
                "- **Evidência:** o handler de saque",
            ),
            1,
            "evidencia sem citacao arquivo:linha",
        )
    )
    cases.append(
        review_case(
            "review_ausencia_objetiva_aceita",
            "—",
            swap(
                "- **Evidência:** `src/modulo1.py:42`",
                "- **Evidência:** não existe teste cobrindo CA-01",
            ),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        review_case(
            "review_ausencia_generica_recusada",
            "ausência declarada sem nomear o alvo",
            lambda text: text.replace(
                "- **Evidência:** `src/modulo1.py:42`", "- **Evidência:** ausente"
            ).replace("a variável `x` guarda o saldo disponível.", "não deu tempo."),
            1,
            "evidencia sem citacao arquivo:linha",
        )
    )
    cases.append(
        review_case(
            "review_ca_sem_evidencia",
            "CA marcado como coberto citando só o nome do teste",
            lambda text: text.replace(
                "- **Teste:** `tests/test_modulo1.py:12`",
                "- **Teste correspondente:** `tests/test_modulo1.py::CA_01_saque_ok`",
            ).replace("- **Asserção:** `assert resposta.status == 200`\n", ""),
            1,
            "CA-01 (Cobertura por CA",
        )
    )
    cases.append(
        review_case(
            "review_rn_sem_evidencia",
            "RN marcado como coberto sem citação arquivo:linha",
            lambda text: text.replace(
                "- **Evidência:** `src/modulo1.py:30`",
                "- **Evidência:** serviço de saque",
            ).replace("- **Asserção:** `assert saldo - valor >= 0`\n", ""),
            1,
            "RN-01 (Cobertura por RN",
        )
    )
    cases.append(
        review_case(
            "review_ca_sem_assercao",
            "CA com arquivo:linha mas sem a asserção reproduzida",
            drop("- **Asserção:** `assert resposta.status == 200`"),
            1,
            "CA-01 (Cobertura por CA, linha 47): marcado como coberto sem campo "
            "'**Asserção:**'",
        )
    )
    cases.append(
        review_case(
            "review_rn_sem_assercao",
            "RN com arquivo:linha mas sem a asserção reproduzida",
            drop("- **Asserção:** `assert saldo - valor >= 0`"),
            1,
            "RN-01 (Cobertura por RN",
        )
    )
    # A excecao do ADR - conformidade arquitetural nao exige assercao - ja e
    # guardada por `review_valido`, cuja entrada de ADR nao tem o campo.
    cases.append(
        review_case(
            "review_adr_sem_evidencia",
            "ADR marcado como conforme sem citação arquivo:linha",
            swap(
                "- **Implementação:** `src/modulo1.py:1`",
                "- **Implementação:** respeitada no serviço",
            ),
            1,
            "ADR-01 (Verificação da Decisão Arquitetural",
        )
    )
    cases.append(
        review_case(
            "review_finding_malformado",
            "ID de finding fora do padrão R-NN",
            swap("#### R-01 —", "#### R-1 —"),
            1,
            "ID de finding malformado 'R-1'",
        )
    )
    cases.append(
        review_case(
            "review_finding_duplicado",
            "ID de finding repetido",
            swap(
                "#### R-01 — Nome de variável não descreve o que guarda",
                "#### R-01 — Primeiro finding\n\n"
                "- **Eixo:** 5. Qualidade do código\n"
                "- **Evidência:** `src/modulo1.py:50`\n\n"
                "#### R-01 — Nome de variável não descreve o que guarda",
            ),
            1,
            "R-01 duplicado",
        )
    )
    cases.append(
        review_case(
            "review_finding_nao_comeca_em_r01",
            "numeração de findings não começa em R-01",
            swap("#### R-01 —", "#### R-02 —"),
            1,
            "numeracao de findings comeca em R-02",
        )
    )
    cases.append(
        review_case(
            "review_placeholder",
            "placeholder de template remanescente",
            swap(
                "A tarefa entrega o escopo prometido, com uma ressalva de legibilidade.",
                "[resumo do que foi entregue nesta tarefa]",
            ),
            1,
            "placeholder de template nao preenchido",
        )
    )
    survivor = swap(
        "| 2 | `src/modulo1.py:30` | Retorno trocado de 200 para 204 | ✅ Morto |",
        "| 2 | `src/modulo1.py:30` | Retorno trocado de 200 para 204 | ❌ Sobreviveu → R-01 |",
    )
    cases.append(
        review_case(
            "review_sensor_sobrevivente_importante_aprova",
            "nenhuma - sobrevivente como Importante é aceito",
            survivor,
            0,
            "0 error(s)",
        )
    )
    cases.append(
        review_case(
            "review_sensor_sobrevivente_so_sugestao",
            "mutante sobrevivente apontando para Sugestão",
            lambda text: swap("### 🟡 Importantes", "### 🟢 Sugestões")(survivor(text)),
            1,
            "aponta para R-01, que nao e Importante nem Bloqueante",
        )
    )
    cases.append(
        review_case(
            "review_sensor_sobrevivente_sem_finding",
            "mutante sobrevivente sem finding correspondente",
            swap(
                "| 2 | `src/modulo1.py:30` | Retorno trocado de 200 para 204 | ✅ Morto |",
                "| 2 | `src/modulo1.py:30` | Retorno trocado de 200 para 204 | ❌ Sobreviveu |",
            ),
            1,
            "mutante sobrevivente sem R-XX correspondente",
        )
    )
    cases.append(
        review_case(
            "review_sensor_ausente_apenas_avisa",
            "—",
            lambda text: text.split("## Sensor de discriminação")[0]
            + "## Conclusão\n\nEndereçar R-01 antes do merge.\n",
            0,
            "secao 'Sensor de discriminação' ausente",
        )
    )
    cases.append(
        review_case(
            "review_sem_findings_avisa",
            "—",
            lambda text: text.replace(
                text[text.index("### 🟡 Importantes") : text.index("---\n\n## Cobertura por RN")],
                "",
            ).replace("**Recomendação final:** ⚠️ Aprovado com ressalvas", "**Recomendação final:** ✅ Aprovado"),
            0,
            "relatorio sem nenhum finding R-XX",
        )
    )
    cases.append(
        review_case(
            "review_round_sem_secao_anterior",
            "—",
            None,
            0,
            "sem secao 'Round anterior'",
            filename="REVIEW-T-01-2026-09-22-round2.md",
        )
    )

    # -- validate_review: regras da 2.3.0 (julgamento por CA, exemplos, fechamento)
    would_fail = "- **Falharia se a afirmação fosse falsa?** Sim — confere o status devolvido pelo saque\n"
    cases.append(review_case(
        "review_ca_sem_falharia", "CA coberto sem dizer se o teste falharia",
        swap(would_fail, ""), 1, "sem '**Falharia se a afirmação fosse falsa?**'"))
    cases.append(review_case(
        "review_ca_coberto_que_nao_falharia", "CA coberto com teste que não falharia",
        swap("fosse falsa?** Sim", "fosse falsa?** Não"), 1, "nao falharia com a afirmacao falsa"))
    cases.append(review_case(
        "review_formato_antigo_sem_falharia_avisa", "—",
        lambda t: swap(would_fail, "")(t.split("## Exemplos próprios")[0] + "## Sensor" + t.split("## Sensor", 1)[1]),
        0, "WARN CA-01"))
    cases.append(review_case(
        "review_sem_exemplos_avisa", "—",
        lambda t: t.split("## Exemplos próprios")[0] + "## Sensor" + t.split("## Sensor", 1)[1],
        0, "secao 'Exemplos próprios' ausente"))
    cases.append(review_case(
        "review_exemplo_quebrou_sem_bloqueante", "exemplo que quebrou a regra sem Bloqueante",
        swap("| aceito, saldo 0 | não |", "| recusado | sim — ver R-01 |"),
        1, "quebrou a regra e nao aponta um R-XX Bloqueante"))
    cases.append(review_case(
        "review_exemplo_quebrou_com_bloqueante", "—",
        lambda t: blocking_review().replace("| aceito, saldo 0 | não |", "| recusado | sim — ver R-01 |"),
        0, "0 error(s)"))
    cases.append(review_case(
        "review_fechamento_completo", "—",
        lambda t: blocking_review(CLOSURE), 0, "0 error(s), 0 warning(s)"))
    cases.append(review_case(
        "review_fechamento_sem_linha", "Bloqueante sem linha no Fechamento",
        lambda t: blocking_review(CLOSURE.replace("| R-01 |", "| R-09 |")),
        1, "Fechamento sem linha para R-01"))
    cases.append(review_case(
        "review_fechamento_sem_commit", "fechamento sem o commit que corrige",
        lambda t: blocking_review(CLOSURE.replace("| `abc1234` |", "| — |")),
        1, "Fechamento de R-01: sem o commit"))
    cases.append(review_case(
        "review_fechamento_sem_testes_rodados", "fechamento sem o comando que rodou",
        lambda t: blocking_review(CLOSURE.replace("**Testes rodados:**", "Rodei:")),
        1, "Fechamento sem '**Testes rodados:**'"))
    cases.append(review_case(
        "review_fechamento_vermelho_avisa", "—",
        lambda t: blocking_review(CLOSURE.replace("✅ verde", "❌ ainda falha")),
        0, "a prova continua falhando"))

    cases.append(review_case(
        "review_importante_a_corrigir_fechado", "—",
        lambda t: behavior_review(CLOSURE), 0, "0 error(s), 0 warning(s)"))
    cases.append(review_case(
        "review_importante_a_corrigir_sem_linha", "Importante a corrigir sem linha no Fechamento",
        lambda t: behavior_review(CLOSURE.replace("| R-01 |", "| R-09 |")),
        1, "Fechamento sem linha para R-01 (Importante)"))
    cases.append(review_case(
        "review_importante_adiado_pelo_usuario", "—",
        lambda t: behavior_review(POSTPONED), 0, "0 error(s), 0 warning(s)"))
    cases.append(review_case(
        "review_importante_adiado_sem_usuario", "adiamento sem as palavras do usuário",
        lambda t: behavior_review(POSTPONED.replace("usuário: ", "")),
        1, "so Importante pode ser adiado"))
    cases.append(review_case(
        "review_bloqueante_nao_se_adia", "Bloqueante adiado",
        lambda t: blocking_review(POSTPONED), 1, "so Importante pode ser adiado"))
    for name, closure, expected in (
        ("status_correcao_aberta", None, [["R-01"]]),
        ("status_correcao_fechada", CLOSURE, []),
        ("status_correcao_adiada", POSTPONED, []),
    ):
        cases.append({
            "name": name, "rule": "—", "script": "status.py",
            "setup": build_status_named(closure),
            "argv": lambda w: ["--root", str(w), "--json"],
            "exit": 0, "expect": "correcoes_abertas",
            "check_json": check_status_named(expected),
        })

    # -- trilha rapida: validate_plan e validate_ids -----------------------
    no_sources = {"prd": None, "architecture": None, "spec_ui": None}
    cases.append(
        plan_case("quick_plan_valido", "—", None, 0, "0 error(s), 0 warning(s)",
                  base=build_quick_plan())
    )
    cases.append(
        plan_case(
            "quick_plan_duas_tarefas",
            "trilha rápida com mais de uma tarefa",
            None,
            1,
            "plano de trilha rapida com 2 tarefas",
            base=build_quick_plan(task_count=2),
        )
    )
    cases.append(
        plan_case(
            "quick_plan_mantem_rigor_da_tarefa",
            "tarefa da trilha rápida sem Testes a escrever",
            drop("**Testes a escrever:**"),
            1,
            "bloco obrigatorio ausente: '**Testes a escrever:**'",
            base=build_quick_plan(),
        )
    )
    cases.append(
        plan_case(
            "plan_trilha_rapida_so_no_cabecalho",
            "plano completo sem seção obrigatória, com trilha rápida citada no corpo",
            lambda plan: drop("## 8. Pontos de validação humana")(plan).replace(
                "## 1. Resumo executivo\n",
                "## 1. Resumo executivo\n\n"
                "**PRD de referência:** nenhum — trilha rápida\n",
            ),
            1,
            "secao obrigatoria ausente: 'Pontos de validação humana'",
        )
    )
    cases.append(
        ids_case("quick_ids_valido", "—", build_quick_plan(), 0,
                 "0 error(s), 0 warning(s)", **no_sources)
    )
    cases.append(
        ids_case(
            "quick_ids_ca_indefinido",
            "CA citado em Valida e não definido no plano de trilha rápida",
            build_quick_plan().replace("**Valida:** CA-01", "**Valida:** CA-01, CA-02"),
            1,
            "CA-02 nao existe em PLAN-001-fixture.md",
            **no_sources
        )
    )
    cases.append(
        ids_case(
            "quick_ids_ca_definido_nao_citado",
            "—",
            build_quick_plan().replace(
                "    Então o saque é aceito\n",
                "    Então o saque é aceito\n\n"
                "  Cenário [CA-02]: saque acima do saldo\n"
                "    Dado que o cliente tem saldo\n"
                "    Quando ele saca um valor maior\n"
                "    Então o saque é recusado\n",
            ),
            0,
            "CA definido(s) no plano que nenhuma tarefa do plano cita: CA-02",
            **no_sources
        )
    )

    # -- exemplo end-to-end: fragmentos nao podem apodrecer -------------------
    example_root = lambda w: ["--root", str(w)]
    cases.append(
        {
            "name": "exemplo_plano_passa_no_gate",
            "rule": "—",
            "script": "validate_plan.py",
            "setup": example_setup,
            "argv": lambda w: [str(w / EXAMPLE_TARGETS["4"])],
            "exit": 0,
            "expect": "validate_plan: 0 error(s)",
        }
    )
    cases.append(
        {
            "name": "exemplo_ids_existem_na_origem",
            "rule": "—",
            "script": "validate_ids.py",
            "setup": example_setup,
            "argv": lambda w: [str(w / EXAMPLE_TARGETS["4"])] + example_root(w),
            "exit": 0,
            "expect": "validate_ids: 0 error(s)",
        }
    )
    cases.append(
        {
            "name": "exemplo_review_passa_no_gate",
            "rule": "—",
            "script": "validate_review.py",
            "setup": example_setup,
            "argv": lambda w: [str(w / EXAMPLE_TARGETS["5"])],
            "exit": 0,
            "expect": "validate_review: 0 error(s)",
        }
    )
    cases.append(
        {
            "name": "exemplo_matriz_e_saida_do_trace",
            "rule": "—",
            "script": "trace.py",
            "setup": example_setup,
            "argv": example_root,
            "env": lambda w: {"GIT_CEILING_DIRECTORIES": str(w.parent)},
            "exit": 0,
            "expect": example_matrix(),
        }
    )

    # -- hook_gate: gate disparado pelo harness ------------------------------
    plan_path = "docs/plans/PLAN-001-fixture.md"
    cases.append(
        hook_case(
            "hook_plano_valido",
            "—",
            plan_setup(build_plan()),
            plan_path,
            0,
            "",
        )
    )
    cases.append(
        hook_case(
            "hook_plano_invalido_bloqueia",
            "Status fora do vocabulario fixo",
            plan_setup(marker("vocabulario de Status") + swap("Pendente", "Feito")(build_plan())),
            plan_path,
            2,
            "hook_gate: validate_plan.py reprovou PLAN-001-fixture.md",
        )
    )
    cases.append(
        hook_case(
            "hook_review_invalido_bloqueia",
            "Recomendacao fora do vocabulario",
            review_setup(
                marker("vocabulario de recomendacao")
                + REVIEW.replace("Aprovado com ressalvas", "Talvez", 1)
            ),
            "docs/reviews/REVIEW-T-01-2026-09-22.md",
            2,
            "hook_gate: validate_review.py reprovou",
        )
    )
    cases.append(
        hook_case(
            "hook_fora_do_escopo",
            "—",
            plan_setup(marker("vocabulario de Status") + swap("Pendente", "Feito")(build_plan())),
            "README.md",
            0,
            "",
        )
    )
    cases.append(
        hook_case(
            "hook_entrada_ilegivel",
            "—",
            lambda w: None,
            plan_path,
            0,
            "",
            raw="isto nao e json",
        )
    )

    # -- status: relatorio, nao gate -----------------------------------------
    cases.append(
        {
            "name": "status_json_categorias",
            "rule": "—",
            "script": "status.py",
            "setup": build_status_project,
            "argv": lambda w: ["--root", str(w), "--json"],
            "exit": 0,
            "expect": '"planos"',
            "check_json": check_status_json,
        }
    )
    cases.append(
        {
            "name": "status_review_fechado_nao_fica_aberto",
            "rule": "—",
            "script": "status.py",
            "setup": build_status_closed,
            "argv": lambda w: ["--root", str(w), "--json"],
            "exit": 0,
            "expect": '"planos"',
            "check_json": check_status_closed,
        }
    )
    cases.append(
        {
            "name": "status_sugestao_nao_segura_bloqueado",
            "rule": "—",
            "script": "status.py",
            "setup": build_status_suggestion,
            "argv": lambda w: ["--root", str(w), "--json"],
            "exit": 0,
            "expect": '"planos"',
            "check_json": check_status_closed,
        }
    )
    cases.append(
        {
            "name": "status_markdown",
            "rule": "—",
            "script": "status.py",
            "setup": build_status_project,
            "argv": lambda w: ["--root", str(w)],
            "exit": 0,
            "expect": "- Próxima elegível: T-07 — Tarefa número 7",
        }
    )
    cases.append(
        {
            "name": "status_projeto_vazio",
            "rule": "—",
            "script": "status.py",
            "setup": lambda w: None,
            "argv": lambda w: ["--root", str(w)],
            "exit": 0,
            "expect": "| Planos | nenhum |",
        }
    )
    cases.append(
        {
            "name": "status_raiz_inexistente",
            "rule": "—",
            "script": "status.py",
            "setup": lambda w: None,
            "argv": lambda w: ["--root", str(w / "nao-existe")],
            "exit": 2,
            "expect": "raiz nao encontrada",
        }
    )

    # -- trace: matriz e lacunas ---------------------------------------------
    no_git = lambda w: {"GIT_CEILING_DIRECTORIES": str(w.parent)}
    cases.append(
        {
            "name": "trace_uma_lacuna_de_cada",
            "rule": "—",
            "script": "trace.py",
            "setup": build_trace_project,
            "argv": lambda w: ["--root", str(w), "--json"],
            "env": no_git,
            "exit": 0,
            "expect": '"lacunas"',
            "check_json": check_trace_gaps,
        }
    )
    cases.append(
        {
            "name": "trace_sem_lacunas_sem_ui_sem_git",
            "rule": "—",
            "script": "trace.py",
            "setup": lambda w: build_trace_project(w, with_gaps=False),
            "argv": lambda w: ["--root", str(w), "--json"],
            "env": no_git,
            "exit": 0,
            "expect": '"lacunas"',
            "check_json": check_trace_clean,
        }
    )
    cases.append(
        {
            "name": "trace_markdown_mermaid",
            "rule": "—",
            "script": "trace.py",
            "setup": build_trace_project,
            "argv": lambda w: ["--root", str(w), "--mermaid"],
            "env": no_git,
            "exit": 0,
            "expect": "    RN01 --> CA01",
        }
    )
    if shutil.which("git"):
        cases.append(
            {
                "name": "trace_commits_pelo_trailer",
                "rule": "—",
                "script": "trace.py",
                "setup": build_trace_git_project,
                "argv": lambda w: ["--root", str(w), "--json"],
                "env": no_git,
                "exit": 0,
                "expect": '"commits"',
                "check_json": check_trace_git,
            }
        )

    if shutil.which("git"):
        cases.append(
            {
                "name": "trace_dois_planos_nao_se_misturam",
                "rule": "T-XX e CA-XX recomecam a cada plano e PRD",
                "script": "trace.py",
                "setup": build_two_plans_project,
                "argv": lambda w: ["--root", str(w), "--json"],
                "env": no_git,
                "exit": 0,
                "expect": '"commit_ambiguo"',
                "check_json": check_two_plans,
            }
        )
        cases.append(
            {
                "name": "trace_do_codigo_para_o_documento",
                "rule": "—",
                "script": "trace.py",
                "setup": build_two_plans_project,
                "argv": lambda w: ["--root", str(w), "--file", "src/saque.py"],
                "env": no_git,
                "exit": 0,
                "expect": "PLAN-001/T-01 | CA-01 | RN-01 | ADR-01 | PRD-001-fixture.md",
            }
        )
        cases.append(
            {
                "name": "trace_arquivo_sem_historico",
                "rule": "—",
                "script": "trace.py",
                "setup": build_two_plans_project,
                "argv": lambda w: ["--root", str(w), "--file", "src/nao-existe.py"],
                "env": no_git,
                "exit": 2,
                "expect": "sem historico no git",
            }
        )

    # -- validate_prd e a trava de aprovacao no plano ------------------------
    cases.append(prd_case("prd_aprovado_valido", "—", None, 0, "0 error(s), 0 warning(s)"))
    cases.append(prd_case(
        "prd_rascunho_so_avisa", "rascunho nao bloqueia",
        lambda t: t.replace("**Status:** Aprovado", "**Status:** Rascunho")
                   .replace('**Aprovação:** 2026-12-20 — usuário: "pode seguir, está certo"', "**Aprovação:** pendente")
                   .replace("## 3. Objetivo", "## 3. Meta"), 0, "secao obrigatoria ausente: Objetivo"))
    cases.append(prd_case(
        "prd_aprovado_sem_aprovacao", "Status Aprovado sem a linha de aprovacao",
        lambda t: t.replace('**Aprovação:** 2026-12-20 — usuário: "pode seguir, está certo"\n', ""),
        1, "Status Aprovado sem aprovacao registrada"))
    cases.append(prd_case(
        "prd_aprovacao_sem_palavras", "aprovacao precisa das palavras do usuario",
        lambda t: t.replace(' — usuário: "pode seguir, está certo"', ""),
        1, "Status Aprovado sem aprovacao registrada"))
    cases.append(prd_case(
        "prd_aprovado_com_premissa_aberta", "premissa nao confirmada",
        lambda t: t.replace("Permitir saque dentro do saldo.", "Permitir saque.\n\n> ⚠️ **Premissa:** o saldo é em reais."),
        1, "premissa aberta num PRD aprovado"))
    cases.append(prd_case(
        "prd_resposta_sem_criterio", "resposta que nenhum criterio carrega",
        lambda t: t.replace("→ RN-01, CA-01", "→ anotado"), 1, "nenhum criterio carrega"))
    cases.append(prd_case(
        "prd_resposta_cita_id_inexistente", "ID citado nas respostas deve existir",
        lambda t: t.replace("→ RN-01, CA-01", "→ RN-09"), 1, "RN-09, que o PRD nao define"))
    cases.append(prd_case(
        "prd_sem_secao_respostas", "aprovado exige a secao de respostas",
        lambda t: t.split("## 17. Respostas")[0], 1, "sem secao 'Respostas"))
    cases.append(prd_case(
        "prd_sem_respostas_declarado", "'nenhuma' e resposta valida",
        lambda t: t.split("## 17. Respostas")[0] + "## 17. Respostas do solicitante\n\nnenhuma - sem perguntas\n",
        0, "0 error(s)"))
    cases.append(prd_case(
        "plano_com_prd_aprovado", "—", None, 0, "0 error(s)", plan=plan_citing_prd()))
    cases.append(prd_case(
        "plano_com_prd_nao_aprovado", "plano so parte de PRD aprovado",
        lambda t: t.replace("**Status:** Aprovado", "**Status:** Em revisão"),
        1, "plano sem PRD aprovado", plan=plan_citing_prd()))
    cases.append(prd_case(
        "plano_iniciado_com_prd_antigo_so_avisa", "projeto em andamento nao trava",
        lambda t: t.replace("**Status:** Aprovado", "**Status:** Em revisão"),
        0, "WARN plano sem PRD aprovado", plan=plan_citing_prd(started=True)))
    cases.append(hook_case(
        "hook_prd_reprovado", "o hook roda o gate do PRD",
        lambda w: write(w / "docs" / "prds" / "PRD-001-fixture.md",
                        PRD_APROVADO.replace('**Aprovação:** 2026-12-20 — usuário: "pode seguir, está certo"\n', "")),
        "docs/prds/PRD-001-fixture.md", 2, "validate_prd.py reprovou"))
    cases.append(hook_case(
        "hook_prd_aprovado", "—",
        lambda w: write(w / "docs" / "prds" / "PRD-001-fixture.md", PRD_APROVADO),
        "docs/prds/PRD-001-fixture.md", 0, ""))

    # -- check_commit -----------------------------------------------------
    subject = "Implementa o saque dentro do saldo\n\n"
    cases.append(
        commit_case("commit_com_prefixo_de_plano", "—",
                    subject + "Refs: PLAN-001/T-01, CA-01", 0, "0 error(s)", with_plan=True)
    )
    cases.append(
        commit_case("commit_prefixo_de_outro_plano", "prefixo diferente do plano conferido",
                    subject + "Refs: PLAN-002/T-01", 1, "o plano conferido e o PLAN-001",
                    with_plan=True)
    )
    cases.append(
        commit_case("commit_prefixo_malformado", "PLAN-NNN exige tres digitos",
                    subject + "Refs: PLAN-1/T-01", 1, "ID malformado")
    )
    cases.append(
        commit_case("commit_valido", "—", subject + "Refs: T-01, CA-01", 0, "0 error(s)")
    )
    cases.append(
        commit_case(
            "commit_por_arquivo",
            "—",
            subject + "# comentario do git\nRefs: T-02, UI-01.vazio",
            0,
            "0 error(s)",
            as_file=True,
        )
    )
    cases.append(
        commit_case(
            "commit_sem_trailer",
            "mensagem sem trailer Refs",
            subject + "Corpo sem referência.",
            1,
            "mensagem sem trailer 'Refs:'",
        )
    )
    cases.append(
        commit_case(
            "commit_id_malformado",
            "ID malformado no trailer",
            subject + "Refs: T-01, CA-1",
            1,
            "ID malformado ou nao referenciavel no trailer: 'CA-1'",
        )
    )
    cases.append(
        commit_case(
            "commit_id_de_review",
            "R-XX não é referenciável no trailer",
            subject + "Refs: T-01, R-01",
            1,
            "nao referenciavel no trailer: 'R-01'",
        )
    )
    cases.append(
        commit_case(
            "commit_sem_tarefa",
            "trailer sem nenhuma T-XX",
            subject + "Refs: CA-01",
            1,
            "sem nenhuma T-XX",
        )
    )
    cases.append(
        commit_case(
            "commit_tarefa_inexistente_no_plano",
            "T-XX citada que não existe no plano",
            subject + "Refs: T-09, CA-01",
            1,
            "T-09 citada no trailer nao existe no plano",
            with_plan=True,
        )
    )
    cases.append(
        commit_case(
            "commit_tarefa_existente_no_plano",
            "—",
            subject + "Refs: T-03",
            0,
            "0 error(s)",
            with_plan=True,
        )
    )
    cases.append(
        commit_case(
            "commit_strict_promove_repetido",
            "—",
            subject + "Refs: T-01, T-01",
            1,
            "1 error(s), 0 warning(s)",
            strict=True,
        )
    )
    cases.append(
        {
            "name": "commit_sem_mensagem",
            "rule": "—",
            "script": "check_commit.py",
            "setup": lambda w: None,
            "argv": lambda w: ["--message", "   "],
            "exit": 2,
            "expect": "nenhuma mensagem informada",
        }
    )

    cases.append(
        tests_case(
            "tests_intactos",
            "nenhuma",
            lambda f: None,
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        tests_case(
            "tests_assercao_removida",
            "asserção a menos",
            lambda f: write(f, "def test_a():\n    saldo()\n\n\ndef test_b():\n    assert saldo() == 1\n"),
            0,
            "tests/test_saldo.py: 1 asserção(ões) a menos",
        )
    )
    cases.append(
        tests_case(
            "tests_skip_novo",
            "skip para chegar ao verde",
            lambda f: write(f, "@pytest.mark.skip\n" + f.read_text(encoding="utf-8")),
            0,
            "marca(s) de skip/only nova(s)",
        )
    )
    cases.append(
        tests_case(
            "tests_arquivo_apagado_strict",
            "arquivo de teste apagado",
            lambda f: f.unlink(),
            1,
            "arquivo de teste apagado",
            argv=["--strict"],
        )
    )
    cases.append(
        tests_case(
            "tests_base_inexistente",
            "uso errado",
            lambda f: None,
            2,
            "git diff falhou",
            argv=["--base", "nao-existe"],
        )
    )
    proof_plan = plan_with_proof(build_plan())
    cases.append(tests_case(
        "tests_teste_novo_sem_assercao", "—",
        add_test("def test_c():\n    saldo()\n"), 0,
        "1 teste(s) novo(s) sem nenhuma asserção nova"))
    cases.append(tests_case(
        "tests_prova_presente", "—",
        add_test("def test_CA_01_saque_dentro_do_saldo():\n    assert saldo() == 50\n"), 0,
        "0 error(s), 0 warning(s)", plan=proof_plan))
    cases.append(tests_case(
        "tests_prova_ausente", "—",
        add_test("def test_c():\n    assert saldo() == 50\n"), 0,
        "prova de CA-01 'CA_01_saque_dentro_do_saldo' nao aparece", plan=proof_plan))
    cases.append(tests_case(
        "tests_prova_com_outro_nome", "—",
        add_test("def test_CA_01_saque_ok():\n    assert saldo() == 50\n"), 0,
        "com outro nome", plan=proof_plan))
    cases.append(tests_case(
        "tests_prova_ausente_strict", "prova da tarefa sem teste no diff",
        lambda f: None, 1, "nao aparece em teste novo", argv=["--strict"], plan=proof_plan))
    cases.append(tests_case(
        "tests_plan_sem_task", "uso errado",
        lambda f: None, 2, "--plan e --task andam juntos", argv=["--plan", "x.md"]))
    return cases


# --------------------------------------------------------------------------
# Execução
# --------------------------------------------------------------------------


def call_inside(case, workspace):
    """(exit code, saida) de `main(argv)` neste processo, com stdout e stderr juntos."""
    module = importlib.import_module(case["script"][:-len(".py")])
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        try:
            code = module.main(case["argv"](workspace))
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else int(exc.code is not None)
    return code or 0, output.getvalue()


def call_outside(case, workspace, root):
    """(exit code, saida) do script como subprocesso."""
    command = [sys.executable, str(SCRIPTS_DIR / case["script"])] + case["argv"](
        workspace
    )
    # Bytecode no diretorio temporario: os scripts compilam uma vez, sem deixar
    # __pycache__ no repositorio.
    env = dict(os.environ, PYTHONPYCACHEPREFIX=str(root / "_pycache"))
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    if "env" in case:
        env.update(case["env"](workspace))
    stdin = case["stdin"](workspace) if "stdin" in case else None
    completed = subprocess.run(
        command,
        env=env,
        input=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        universal_newlines=True,
        encoding="utf-8",
        errors="replace",
    )
    return completed.returncode, completed.stdout or ""


def run_case(case, root, verbose, outside):
    """Roda um caso no proprio diretorio. Devolve (passou, texto a imprimir)."""
    workspace = root / case["name"]
    workspace.mkdir(parents=True, exist_ok=True)
    case["setup"](workspace)
    if outside or "stdin" in case or "env" in case:
        code, output = call_outside(case, workspace, root)
    else:
        code, output = call_inside(case, workspace)

    problems = []
    if code != case["exit"]:
        problems.append("exit {} (esperado {})".format(code, case["exit"]))
    if case["expect"] not in output:
        problems.append("saida nao contem '{}'".format(case["expect"]))
    if "check" in case:
        problems += case["check"](workspace)
    if "check_json" in case and code == 0:
        try:
            problems += case["check_json"](json.loads(output))
        except ValueError as exc:
            problems.append("saida nao e JSON: {}".format(exc))

    if not problems:
        return True, "  ok   {}\n".format(case["name"]) if verbose else ""

    report = [
        "  FAIL {} — {}".format(case["name"], "; ".join(problems)),
        "       regra violada pelo fixture: {}".format(case["rule"]),
    ]
    report += ["       | {}".format(line) for line in output.strip().split("\n")]
    return False, "\n".join(report) + "\n"


CASES = []


def prepare_worker():
    """Cada processo monta a lista de casos uma vez: lambda nao viaja entre eles."""
    sys.path.insert(0, str(SCRIPTS_DIR))
    CASES.extend(build_cases())


def run_indexed(job):
    index, root, verbose, outside = job
    return run_case(CASES[index], Path(root), verbose, outside)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Selftest dos validadores do pipeline SDD."
    )
    parser.add_argument("--verbose", action="store_true", help="lista cada caso")
    parser.add_argument("--processos", type=int, default=None, help="padrao: ate 4")
    parser.add_argument("--isolado", action="store_true",
                        help="cada caso como subprocesso, sem reaproveitar processo")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass

    cases = build_cases()
    failures = 0

    with tempfile.TemporaryDirectory(prefix="leanwork-selftest-") as temporary:
        root = Path(temporary)
        # Cada caso tem o seu diretorio; map() mantem a ordem.
        workers = args.processos or min(4, max(1, (os.cpu_count() or 2) // 2))
        first = {}
        for index, case in enumerate(cases):
            first.setdefault(case["script"], index)
        jobs = [(index, str(root), args.verbose, args.isolado or first[case["script"]] == index)
                for index, case in enumerate(cases)]
        with ProcessPoolExecutor(max_workers=workers, initializer=prepare_worker) as pool:
            for passed, text in pool.map(run_indexed, jobs, chunksize=4):
                sys.stdout.write(text)
                if not passed:
                    failures += 1

    sys.stdout.write(
        "{}: {} error(s), 0 warning(s) in {} caso(s)\n".format(
            SCRIPT, failures, len(cases)
        )
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
