#!/usr/bin/env python3
"""Selftest dos validadores do pipeline SDD Leanwork.

Gera artefatos-fixture em diretorio temporario, roda cada validador como
subprocesso e confere o exit code e a mensagem esperada. Cobre, para cada
validador, um fixture valido e um fixture por modo de falha declarado, mais as
quatro rotas de resolucao de alvo do harness.

Todo fixture invalido carrega, na primeira linha, a regra que ele viola -
fixture sem explicacao vira fixture que ninguem sabe se ainda testa algo.

Uso:
    python scripts/selftest.py [--verbose]

Exit: 0 se todos os casos passaram, 1 se algum falhou.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = "selftest"
SCRIPTS_DIR = Path(__file__).resolve().parent


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------


def marker(rule):
    return "<!-- FIXTURE INVÁLIDO: viola {} -->\n\n".format(rule)


def build_plan(task_count=3, with_map=False):
    """Plano minimo e valido, com `task_count` tarefas sequenciais."""
    header = [
        "# Plano de Execução: Fixture de selftest",
        "",
        "**Cliente/Produto:** Fixture",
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
    ]

    if with_map:
        header += [
            "## 4. Mapa de dependências",
            "",
            "```mermaid",
            "graph TD",
            "    T01[T-01 base] --> T02[T-02 consumo]",
            "```",
            "",
        ]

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
        "**Cliente/Produto:** Fixture",
        "**Status:** Rascunho",
        "",
        "## Motivo",
        "",
        "Ajuste pequeno e reversível no saque.",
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
            "- *Unit:* CA_01_saque_dentro_do_saldo",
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


def build_review_plan_project(workspace):
    """Dois planos com `T-01` e `T-02` concluidas. `T-01` tem um relatorio por
    plano, com o plano no nome: aprovado no PLAN-001, bloqueado no PLAN-002.
    `T-02` tem um relatorio no formato antigo, que vale para os dois planos."""
    for number in ("001", "002"):
        plan = build_plan(task_count=2)
        for task in (1, 2):
            plan = plan.replace(
                "#### T-0{0} — Tarefa número {0}\n\n- **Status:** Pendente".format(task),
                "#### T-0{0} — Tarefa número {0}\n\n- **Status:** Concluído".format(task),
            )
        write(workspace / "docs" / "plans" / "PLAN-{}-fixture.md".format(number), plan)
    reviews = workspace / "docs" / "reviews"
    write(reviews / "REVIEW-PLAN-001-T-01-2026-09-20.md", REVIEW.replace("⚠️ Aprovado com ressalvas", "✅ Aprovado"))
    write(reviews / "REVIEW-PLAN-002-T-01-2026-09-21.md", REVIEW.replace("⚠️ Aprovado com ressalvas", "⛔ Bloqueado"))
    write(reviews / "REVIEW-T-02-2026-09-21.md", REVIEW)


def check_status_review_plan(report):
    one, two = report["planos"]
    problems = []
    if report["reviews_fora_da_convencao"]:
        problems.append("fora da convencao: {!r}".format(report["reviews_fora_da_convencao"]))
    if one["reviews_bloqueados_abertos"] or one["concluidas_sem_review"]:
        problems.append("PLAN-001: {!r} / {!r}".format(one["reviews_bloqueados_abertos"], one["concluidas_sem_review"]))
    expected = [{"id": "T-01", "review": "REVIEW-PLAN-002-T-01-2026-09-21.md", "status": "Concluído"}]
    if two["reviews_bloqueados_abertos"] != expected or two["concluidas_sem_review"]:
        problems.append("PLAN-002: {!r} / {!r}".format(two["reviews_bloqueados_abertos"], two["concluidas_sem_review"]))
    return problems


def check_trace_review_plan(report):
    gaps = report["lacunas"]
    expected = ["002:T-01 (REVIEW-PLAN-002-T-01-2026-09-21.md, tarefa marcada Concluído)"]
    problems = []
    if gaps.get("review_bloqueado_aberto") != expected:
        problems.append("review_bloqueado_aberto: {!r}".format(gaps.get("review_bloqueado_aberto")))
    if gaps.get("concluida_sem_review"):
        problems.append("concluida_sem_review: {!r}".format(gaps.get("concluida_sem_review")))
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


def build_reconcile_project(workspace):
    """Dois planos com `T-01` repetida e commits que citam tarefas.

    PLAN-001: T-01 concluida e so um commit `Refs: T-010` (nao casa por
    prefixo); T-02 concluida com commit que muda o plano; T-03 concluida com
    commit so de codigo (nao conta); T-04 pendente com commit em branch de
    tarefa. PLAN-002: T-01 pendente, sem commit proprio.
    """
    plan = build_plan(task_count=4)
    for number, status in ((1, "Concluído"), (2, "Concluído"), (3, "Concluído")):
        plan = plan.replace(
            "#### T-{0:02d} — Tarefa número {0}\n\n- **Status:** Pendente".format(number),
            "#### T-{0:02d} — Tarefa número {0}\n\n- **Status:** {1}".format(number, status),
        )
    plans = workspace / "docs" / "plans"
    plan_one = plans / "PLAN-001-fixture.md"
    write(plan_one, plan)
    write(plans / "PLAN-002-fixture.md", build_plan(task_count=1))

    git = ["git", "-C", str(workspace), "-c", "user.name=selftest",
           "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgsign=false"]

    def commit(message):
        subprocess.run(git + ["add", "."], check=True)
        subprocess.run(git + ["commit", "-q", "-m", message], check=True)

    subprocess.run(git + ["init", "-q"], check=True)
    commit("Base dos planos")
    with plan_one.open("a", encoding="utf-8") as handle:
        handle.write("\n<!-- 1 -->\n")
    commit("Commit de outra numeracao\n\nRefs: T-010")
    with plan_one.open("a", encoding="utf-8") as handle:
        handle.write("\n<!-- 2 -->\n")
    commit("Fecha a segunda tarefa\n\nRefs: T-02, CA-01")
    write(workspace / "src" / "codigo.py", "x = 1\n")
    commit("So codigo\n\nRefs: T-03")
    subprocess.run(git + ["switch", "-q", "-c", "task/PLAN-001-T-04"], check=True)
    with plan_one.open("a", encoding="utf-8") as handle:
        handle.write("\n<!-- 3 -->\n")
    commit("Trabalho em branch\n\nRefs: T-04")
    subprocess.run(git + ["switch", "-q", "-"], check=True)


def check_reconcile(report):
    one, two = report["planos"]
    problems = []
    if one["reconciliacao"] != "ok":
        problems.append("reconciliacao: {!r}".format(one["reconciliacao"]))
    if one["concluidas_sem_commit"] != ["T-01", "T-03"]:
        problems.append("concluidas_sem_commit: {!r}".format(one["concluidas_sem_commit"]))
    pending = one["commit_sem_conclusao"]
    if [(c["id"], c["em_branch"]) for c in pending] != [("T-04", True)]:
        problems.append("commit_sem_conclusao: {!r}".format(pending))
    if (two["reconciliacao"], two["concluidas_sem_commit"], two["commit_sem_conclusao"]) != ("ok", [], []):
        problems.append("PLAN-002: {!r}".format(two))
    return problems


def check_reconcile_unavailable(report):
    plan = report["planos"][0]
    if (plan["reconciliacao"], plan["concluidas_sem_commit"], plan["commit_sem_conclusao"]) != (
        "indisponivel", [], []
    ):
        return ["sem git: {!r}".format(plan)]
    return []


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
- **Status:** ✅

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


REVIEW_LEAN = """# Review: T-01 — Tarefa número 1

> **Plano de referência:** docs/plans/PLAN-001-fixture.md
> **PRD de referência:** docs/prds/PRD-001-fixture.md
> **Reviewer:** Claude (skill `reviewer-leanwork`)
> **Data:** 2026-09-22
> **Round:** 1
> **Commit revisado:** `0dea05f`
> **Recomendação final:** ⚠️ Aprovado com ressalvas

## Veredicto

A tarefa entrega o escopo; um nome de variável não diz o que guarda. **Findings:** 0 Bloqueante, 1 Importante, 0 Sugestão.

## Findings

### 🟡 Importantes

#### R-01 — Nome de variável não descreve o que guarda

- **Eixo:** 5. Qualidade do código
- **Evidência:** `src/modulo1.py:42`
- **Descrição:** a variável `x` guarda o saldo disponível.
- **Sugestão de correção:** renomear para `saldoDisponivel`.

## Matriz de cobertura

| ID | Evidência (arquivo:linha) | Asserção | Status |
|---|---|---|---|
| RN-01 | `src/modulo1.py:30` | `assert saldo - valor >= 0` | ✅ |
| CA-01 | `tests/test_modulo1.py:12` | `assert resposta.status == 200` | ✅ |
| ADR-01 | `src/modulo1.py:1` | — | ✅ |
| CA-02 | não encontrado — `grep -ri "CA-02" tests/` sem resultado | — | ❌ |
| CA-03 | — | — | ➖ fora do escopo desta tarefa |

## Sensor de discriminação

**Busca:** round 1 — todos os pontos de decisão das `RN`/`CA` da tarefa
**Isolamento:** git worktree
**Resultado:** 2 pontos enumerados — 2 mortos

| # | Ponto (arquivo:linha) | RN/CA | Mutação aplicada | Morto? |
|---|---|---|---|---|
| 1 | `src/modulo1.py:42` — condição de saldo | RN-01 | `saldo > 0` invertida para `saldo >= 0` | ✅ Morto |
| 2 | `src/modulo1.py:30` — retorno do saque | CA-01 | retorno trocado de 200 para 204 | ✅ Morto |
"""

REVIEW_LEAN_ROUND2 = """# Review: T-01 — Tarefa número 1

> **Plano de referência:** docs/plans/PLAN-001-fixture.md
> **Data:** 2026-09-23
> **Round:** 2
> **Commit revisado:** `1a2b3c4`
> **Recomendação final:** ✅ Aprovado

## Veredicto

O round 1 pedia renomear a variável; a correção resolve e o delta não traz finding novo. **Findings:** 0 Bloqueante, 0 Importante, 0 Sugestão.

## Round anterior

Comparação com `REVIEW-PLAN-001-T-01-2026-09-22.md` (commit revisado `0dea05f`).

| Item anterior | Status | Comentário |
|---------------|--------|------------|
| R-01 (round anterior) — Nome de variável | ✅ Resolvido | `src/modulo1.py:42` usa `saldoDisponivel` |

## Delta

`git diff --stat 0dea05f..task/PLAN-001-T-01`: 2 arquivos, +4 / -2.

## Findings

Nenhum.

## Matriz de cobertura do delta

| ID | Evidência (arquivo:linha) | Asserção | Status |
|---|---|---|---|
| CA-01 | `tests/test_modulo1.py:14` | `assert resposta.json()["saldo"] == 90` | ✅ |

## Sensor do delta

**Busca:** round 2 — sobreviventes do round anterior e pontos novos do delta
**Isolamento:** git worktree
**Resultado:** 1 ponto enumerado — 1 morto

| # | Ponto (arquivo:linha) | RN/CA | Mutação aplicada | Morto? |
|---|---|---|---|---|
| 1 | `src/modulo1.py:42` — condição renomeada | RN-01 | `>` invertido para `>=` | ✅ Morto |
"""


def lean_case(name, rule, mutate, exit_code, expect, base=None,
              filename="REVIEW-PLAN-001-T-01-2026-09-22.md"):
    content = base if base is not None else REVIEW_LEAN
    content = mutate(content) if mutate else content
    if exit_code == 1:
        content = marker(rule) + content
    return {
        "name": name,
        "rule": rule,
        "script": "validate_review.py",
        "setup": review_setup(content, filename),
        "argv": lambda w: [str(w / "docs" / "reviews" / filename)],
        "exit": exit_code,
        "expect": expect,
    }


REVIEW_STATS_TEMPLATE = """# Review: T-01 — Saque dentro do saldo

> **Recomendação final:** {verdict}

## Findings detalhados

### 🔴 Bloqueantes

{blocking}
### 🟡 Importantes

{important}
### 🟢 Sugestões

{suggestion}
## Cobertura por RN (Implementa)

### RN-01 — Saque não passa do saldo
"""

REVIEW_STATS_COMPACT = """# Review T-01 (PLAN-002), round {round}

## Recomendação final

{verdict}

## Findings

{findings}
"""


def stats_finding(number, title, axis, severity=None):
    head = "#### R-{:02d} — ".format(number)
    if severity:
        head += severity + " — "
    return head + title + "\n- **Eixo:** " + axis + "\n- **Evidência:** `src/saque.py:10`\n\n"


def build_review_stats_project(workspace):
    """Dois grupos com a mesma `T-01`.

    Sem plano no nome: round 1 `Bloqueado` (um Bloqueante do eixo 4, uma
    Importante), round 2 `Aprovado com ressalvas` (uma Sugestao). PLAN-002, no
    formato compacto, com a severidade no titulo: round 1 e 2 `Bloqueado`
    (eixo 4 e eixo 3/4), round 3 `Aprovado`. Mais um nome fora da convencao.
    """
    reviews = workspace / "docs" / "reviews"
    write(reviews / "REVIEW-T-01-2026-01-01.md", REVIEW_STATS_TEMPLATE.format(
        verdict="⛔ Bloqueado",
        blocking=stats_finding(1, "Mutante sobrevivente no limite do saldo", "4. Cobertura de teste"),
        important=stats_finding(2, "Importante: mensagem genérica", "5. Qualidade do código"),
        suggestion="",
    ))
    write(reviews / "REVIEW-T-01-2026-01-01-round2.md", REVIEW_STATS_TEMPLATE.format(
        verdict="⚠️ Aprovado com ressalvas",
        blocking="", important="",
        suggestion=stats_finding(1, "Nome de teste", "2. Rastreabilidade"),
    ))
    compact = (
        (1, "⛔ Bloqueado", stats_finding(1, "Limite de 500 sem teste", "4. Cobertura de teste", "Bloqueante")),
        (2, "Bloqueado (um `Bloqueante`).",
         stats_finding(1, "Regra fora do ADR", "3. Aderência ao spec / 4. Cobertura", "Bloqueante")
         + stats_finding(2, "Rótulo sem asserção", "6", "Sugestão")),
        (3, "✅ Aprovado", ""),
    )
    for number, verdict, findings in compact:
        suffix = "" if number == 1 else "-round{}".format(number)
        write(reviews / "REVIEW-PLAN-002-T-01-2026-01-02{}.md".format(suffix),
              REVIEW_STATS_COMPACT.format(round=number, verdict=verdict, findings=findings))
    write(reviews / "REVIEW-sem-tarefa.md", "# Review avulsa\n")


def check_review_stats(report):
    total = report["total"]
    expected = {
        "tarefas": 2,
        "relatorios": 5,
        "round1_bloqueado": 2,
        "max_rounds": 3,
        "tarefas_3_rounds_ou_mais": ["PLAN-002 T-01"],
        "findings": {"Bloqueante": 3, "Importante": 1, "Sugestão": 2},
        "bloqueantes_por_eixo": {"3": 1, "4": 2},
    }
    problems = []
    for key, value in expected.items():
        if total[key] != value:
            problems.append("total.{}: {!r} (esperado {!r})".format(key, total[key], value))
    if sorted(report["planos"]) != ["PLAN-002", "sem plano no nome"]:
        problems.append("planos: {!r}".format(sorted(report["planos"])))
    if report["ignorados"] != ["REVIEW-sem-tarefa.md"]:
        problems.append("ignorados: {!r}".format(report["ignorados"]))
    if report["git"] or report["tempos"]:
        problems.append("sem git, mas git={!r} tempos={!r}".format(report["git"], report["tempos"]))
    return problems


def build_review_stats_git_project(workspace):
    """Base as 10:00; branch da tarefa com commit as 10:15 (toca o plano) e as
    10:45; merge `Integra T-01` as 11:00. Implementacao 15 min, review 45."""
    git = ["git", "-C", str(workspace), "-c", "user.name=selftest",
           "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgsign=false"]

    def commit(message, when, extra=None):
        env = dict(os.environ, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
        subprocess.run(git + ["add", "."], check=True, env=env)
        subprocess.run(git + ["commit", "-q", "-m", message] + (extra or []), check=True, env=env)

    write(workspace / "README.md", "base\n")
    subprocess.run(git[:3] + ["init", "-q", "-b", "main"], check=True)
    commit("Base", "2026-01-01T10:00:00-03:00")
    subprocess.run(git + ["switch", "-q", "-c", "task/PLAN-001-T-01"], check=True)
    write(workspace / "docs" / "plans" / "PLAN-001-fixture.md", "# Plano\n")
    commit("T-01: implementa\n\nRefs: T-01", "2026-01-01T10:15:00-03:00")
    write(workspace / "docs" / "reviews" / "REVIEW-T-01-2026-01-01.md",
          REVIEW_STATS_TEMPLATE.format(verdict="✅ Aprovado", blocking="", important="", suggestion=""))
    commit("T-01: review round 1 aprovada\n\nRefs: T-01", "2026-01-01T10:45:00-03:00")
    subprocess.run(git + ["switch", "-q", "main"], check=True)
    env = dict(os.environ, GIT_AUTHOR_DATE="2026-01-01T11:00:00-03:00",
               GIT_COMMITTER_DATE="2026-01-01T11:00:00-03:00")
    subprocess.run(git + ["merge", "-q", "--no-ff", "task/PLAN-001-T-01",
                          "-m", "Integra T-01: implementa\n\nRefs: T-01"], check=True, env=env)


def check_review_stats_git(report):
    timings = report["tempos"]
    got = [(t["plano"], t["tarefa"], t["commits"], t["implementacao_min"], t["review_min"])
           for t in timings]
    if not report["git"] or got != [("PLAN-001", "T-01", 2, 15, 45)]:
        return ["tempos: {!r}".format(got)]
    return []


PAYLOAD_REASONING = "RACIOCINIO-DA-IMPLEMENTACAO"

PAYLOAD_PRD = """# PRD-001 — Fixture do payload

## 7. Contexto

A RN-01 aparece aqui antes de ser definida, e esta linha não é a regra.

## 8. Regras de negócio

- **RN-01:** o saldo nunca fica negativo
  - inclui a tarifa do saque
- **RN-02:** o limite diário é 500

| ID | Regra |
|---|---|
| RN-04 | saque exige conta ativa |
| RN-03 | saque noturno limitado a 100 |
Fonte: comitê de risco.

## 9. Critérios de aceite

```gherkin
Funcionalidade: Saque

  Cenário [CA-01]: saque dentro do saldo
    Dado que o cliente tem saldo (RN-01)
    Quando ele saca um valor menor
    Então o saque é aceito

  Cenário [CA-02]: saque acima do saldo
    Dado que o cliente tem saldo (RN-01)
    Então o saque é recusado

  Esquema do Cenário [CA-03]: limite noturno
    Dado o limite de <limite>
    Quando ele saca <valor>
    Então o resultado é <resultado>

  Exemplos:
    | limite | valor | resultado |
    | 100    | 101   | recusado  |

  Cenário [CA-04]: depois do esquema
    Então nada muda
```
"""

PAYLOAD_ARCHITECTURE = """# Proposta Arquitetural — Fixture do payload

## 5. Decisões arquiteturais

### ADR-01: Separar domínio de infraestrutura

Contexto, decisão e consequências.

### ADR-02: Cache em memória

Texto da ADR-02.

## 6. Resumo

| ADR | Resumo |
|---|---|
| ADR-03 | fila de saída |
"""

PAYLOAD_EXPECTED = {
    "RN-01": "- **RN-01:** o saldo nunca fica negativo\n  - inclui a tarifa do saque",
    "RN-03": "| RN-03 | saque noturno limitado a 100 |",
    "CA-01": "Cenário [CA-01]: saque dentro do saldo\n"
             "  Dado que o cliente tem saldo (RN-01)\n"
             "  Quando ele saca um valor menor\n"
             "  Então o saque é aceito",
    "CA-03": "Esquema do Cenário [CA-03]: limite noturno\n"
             "  Dado o limite de <limite>\n"
             "  Quando ele saca <valor>\n"
             "  Então o resultado é <resultado>\n"
             "\n"
             "Exemplos:\n"
             "  | limite | valor | resultado |\n"
             "  | 100    | 101   | recusado  |",
    "ADR-01": "### ADR-01: Separar domínio de infraestrutura\n\n"
              "Contexto, decisão e consequências.",
}


def build_payload_plan():
    """T-01 cita duas regras (uma em tabela), um cenario e um esquema, uma ADR e
    uma tela; T-02 cita uma ADR que so aparece numa tabela."""
    plan = build_plan(task_count=2)
    plan = plan.replace(
        "- **Depende de:** nenhuma\n",
        "- **Depende de:** nenhuma\n"
        "- **Implementa:** RN-01, RN-03\n"
        "- **Valida:** CA-01, CA-03\n"
        "- **Decisões base:** ADR-01\n"
        "- **Telas:** UI-01 (default, vazio)\n",
        1,
    )
    plan = plan.replace(
        "- **Depende de:** T-01\n", "- **Depende de:** T-01\n- **Decisões base:** ADR-03\n", 1
    )
    # T-02 termina colada no heading seguinte: a ultima linha dela e conteudo.
    return plan.replace(
        "módulo 2 rejeita entrada vazia\n\n## 8.", "módulo 2 rejeita entrada vazia\n## 8.", 1
    )


def build_payload_project(workspace, rounds=1, revised=None):
    """Projeto git com base `main` e a branch `task/PLAN-001-T-01`.

    Na base, antes da branch, um commit que cita T-01 (nao e da branch). Na
    branch, em ordem: trailer valido com o raciocinio do autor no corpo (nao
    pode chegar ao payload), T-01 sem trailer, `T-010` (outra numeracao),
    T-02 (outra tarefa) e T-01 com T-99, que nao existe no plano. `CLAUDE.md`
    na raiz, em `src/` (tocado pelo diff) e em `outro/` (nao tocado).

    Com `rounds` 2 ou 3, cada round anterior tem relatorio com o commit
    revisado e um commit de correcao depois dele. Ha tambem um relatorio de
    round 2 de outro plano e um do formato antigo, que nao podem ser escolhidos.
    `revised` substitui o commit revisado do ultimo relatorio. Depois de tudo,
    a `main` avanca com um arquivo que nao pode aparecer no diff.
    """
    traceable_setup(build_payload_plan(), prd=PAYLOAD_PRD,
                    architecture=PAYLOAD_ARCHITECTURE)(workspace)
    write(workspace / "CLAUDE.md", "# Raiz\n")
    write(workspace / "src" / "CLAUDE.md", "# Modulo src\n")
    write(workspace / "outro" / "CLAUDE.md", "# Modulo fora do diff\n")
    git = ["git", "-C", str(workspace), "-c", "user.name=selftest",
           "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgsign=false"]

    def commit(message):
        subprocess.run(git + ["add", "."], check=True)
        subprocess.run(git + ["commit", "-q", "-m", message], check=True)

    def head():
        return subprocess.run(git + ["rev-parse", "--short", "HEAD"], check=True,
                              stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()

    subprocess.run(git[:3] + ["init", "-q", "-b", "main"], check=True)
    commit("Base")
    write(workspace / "src" / "anterior.py", "a = 0\n")
    commit("Trabalho anterior na base\n\nRefs: T-01")
    subprocess.run(git + ["switch", "-q", "-c", "task/PLAN-001-T-01"], check=True)
    write(workspace / "src" / "saque.py", "def sacar(saldo, valor):\n    return saldo >= valor\n")
    commit("Implementa o saque\n\nEscolhi >= porque {}.\n\nRefs: T-01, CA-01".format(
        PAYLOAD_REASONING))
    write(workspace / "src" / "extrato.py", "x = 1\n")
    commit("Ajusta T-01 sem trailer")
    write(workspace / "src" / "numeracao.py", "n = 10\n")
    commit("Outra numeracao\n\nRefs: T-010")
    write(workspace / "src" / "outro.py", "y = 2\n")
    commit("Outra tarefa\n\nRefs: T-02")
    write(workspace / "src" / "limite.py", "limite = 100\n")
    commit("Cita tarefa inexistente\n\nRefs: T-01, T-99")

    reviews = workspace / "docs" / "reviews"
    for number in range(1, rounds):
        suffix = "" if number == 1 else "-round{}".format(number)
        commit_value = revised if (revised and number == rounds - 1) else head()
        write(reviews / "REVIEW-PLAN-001-T-01-2026-09-22{}.md".format(suffix),
              "# Review: T-01 — Tarefa número 1\n\n> **Round:** {0}\n"
              "> **Commit revisado:** `{1}`\n> **Recomendação final:** ⛔ Bloqueado\n\n"
              "#### R-01 — Achado do round {0}\n".format(number, commit_value))
        if number == 1:
            write(reviews / "REVIEW-PLAN-002-T-01-2026-09-23-round2.md",
                  "# Review de outro plano\n\n#### R-01 — Outro plano\n")
            write(reviews / "REVIEW-T-01-2026-09-21-round2.md",
                  "# Review no formato antigo\n\n#### R-01 — Formato antigo\n")
        write(workspace / "src" / "delta{}.py".format(number), "d = {}\n".format(number))
        commit("Corrige o round {}\n\nRefs: T-01".format(number))

    subprocess.run(git + ["switch", "-q", "main"], check=True)
    write(workspace / "src" / "base_nova.py", "b = 1\n")
    commit("Avanca a base\n\nRefs: T-03")
    subprocess.run(git + ["switch", "-q", "task/PLAN-001-T-01"], check=True)


def payload_ids(report, problems):
    ids = {item["id"]: item for item in report["ids"]}
    for identifier, expected in PAYLOAD_EXPECTED.items():
        got = (ids.get(identifier) or {}).get("texto")
        if got != expected:
            problems.append("{} recortado errado: {!r}".format(identifier, got))
    if "UI-01.vazio" not in ((ids.get("UI-01") or {}).get("texto") or ""):
        problems.append("UI-01 sem os estados")
    return ids


def check_payload(report):
    problems = []
    if PAYLOAD_REASONING in json.dumps(report, ensure_ascii=False):
        problems.append("o raciocinio do corpo do commit chegou ao payload")
    text = report["tarefa"]["texto"]
    if not text.startswith("#### T-01 — Tarefa número 1") or \
            not text.endswith("- *Unit:* módulo 1 rejeita entrada vazia") or "#### T-02" in text:
        problems.append("tarefa fora da integra: {!r}".format(text))
    payload_ids(report, problems)
    if (report["branch"], report["base"]) != ("task/PLAN-001-T-01", "main"):
        problems.append("branch/base: {!r}".format((report["branch"], report["base"])))
    stat = report["diff_stat"] or ""
    if "src/saque.py" not in stat or "base_nova.py" in stat or "anterior.py" in stat:
        problems.append("diff_stat fora de base...branch: {!r}".format(stat))
    commits = [(c["assunto"], c["exit"]) for c in report["commits"]]
    if commits != [("Implementa o saque", 0), ("Ajusta T-01 sem trailer", 1),
                   ("Cita tarefa inexistente", 1)]:
        problems.append("commits: {!r}".format(commits))
    elif "T-99 citada no trailer nao existe no plano" not in report["commits"][2]["saida"]:
        problems.append("check_commit sem as tarefas do plano: {!r}".format(
            report["commits"][2]["saida"]))
    if report["commits"] and report["commit_revisado"] != report["commits"][-1]["hash"]:
        problems.append("commit_revisado nao e o ultimo da branch: {!r}".format(
            report["commit_revisado"]))
    if report["contexto"] != ["CLAUDE.md", "src/CLAUDE.md"]:
        problems.append("contexto: {!r}".format(report["contexto"]))
    if report["round_anterior"] is not None:
        problems.append("round 1 com round_anterior: {!r}".format(report["round_anterior"]))
    return problems


def check_payload_round(number, delta_file, stale_file):
    def check(report):
        previous = report["round_anterior"] or {}
        problems = []
        if report["round"] != number:
            problems.append("round: {!r}".format(report["round"]))
        expected = "REVIEW-PLAN-001-T-01-2026-09-22{}.md".format(
            "" if number == 2 else "-round{}".format(number - 1))
        if not previous.get("arquivo", "").endswith("/" + expected):
            problems.append("arquivo: {!r} (esperado {})".format(previous.get("arquivo"), expected))
        if "R-01 — Achado do round {}".format(number - 1) not in previous.get("conteudo", ""):
            problems.append("conteudo do relatorio anterior: {!r}".format(previous.get("conteudo")))
        delta = previous.get("delta_stat") or ""
        if delta_file not in delta or stale_file in delta:
            problems.append("delta_stat: {!r}".format(delta))
        if report["commit_revisado"] != report["commits"][-1]["hash"]:
            problems.append("commit_revisado: {!r}".format(report["commit_revisado"]))
        return problems
    return check


def check_payload_stale_commit(report):
    previous = report["round_anterior"] or {}
    problems = []
    if previous.get("commit_revisado") != "deadbee" or previous.get("delta_stat") is not None:
        problems.append("round_anterior: {!r}".format(previous))
    if not any("deadbee nao encontrado no git" in d["mensagem"] for d in report["diagnosticos"]):
        problems.append("sem WARN do commit inexistente: {!r}".format(report["diagnosticos"]))
    return problems


def check_payload_missing_source(report):
    """Sem PRD, RN e CA saem sem texto e sem recorte; a ADR, que tem origem, sai inteira."""
    ids = {item["id"]: item for item in report["ids"]}
    problems = []
    for identifier in ("RN-01", "CA-01"):
        item = ids.get(identifier) or {}
        if (item.get("texto"), item.get("recorte"), item.get("origem")) != (None, None, None):
            problems.append("{} com texto sem origem: {!r}".format(identifier, item))
    if (ids.get("ADR-01") or {}).get("recorte") != "secao":
        problems.append("ADR-01: {!r}".format(ids.get("ADR-01")))
    return problems


def check_payload_implementer(report):
    problems = []
    if report["modo"] != "implementador":
        problems.append("modo: {!r}".format(report["modo"]))
    for key in ("diff_stat", "commits", "commit_revisado", "sensor"):
        if report.get(key):
            problems.append("{} no payload do implementador: {!r}".format(key, report[key]))
    payload_ids(report, problems)
    return problems


def check_payload_mention(report):
    ids = {item["id"]: item for item in report["ids"]}
    adr = ids.get("ADR-03") or {}
    problems = []
    if not report["tarefa"]["texto"].endswith("- *Unit:* módulo 2 rejeita entrada vazia"):
        problems.append("tarefa sem a ultima linha: {!r}".format(report["tarefa"]["texto"]))
    if (adr.get("texto"), adr.get("origem")) != (
        "| ADR-03 | fila de saída |", "docs/architecture/proposta-arquitetural.md"
    ):
        problems.append("ADR-03: {!r}".format(adr))
    if not any("ADR-03: texto nao recortado" in d["mensagem"] and d["nivel"] == "WARN"
               for d in report["diagnosticos"]):
        problems.append("sem WARN do recorte: {!r}".format(report["diagnosticos"]))
    return problems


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


def build_cases():
    cases = []

    # -- validate_plan: caso valido ---------------------------------------
    cases.append(
        plan_case("plan_valido", "—", None, 0, "0 error(s), 0 warning(s)")
    )

    # -- validate_plan: fronteiras das regras (WARN) ----------------------
    implements = swap("- **Depende de:** nenhuma\n",
                      "- **Depende de:** nenhuma\n- **Implementa:** RN-01\n")
    cases.append(
        plan_case(
            "plan_implementa_sem_fronteiras",
            "—",
            implements,
            0,
            "T-01 (linha 22): implementa RN sem fronteiras em 'Testes a escrever'",
        )
    )
    cases.append(
        plan_case(
            "plan_implementa_com_fronteiras",
            "—",
            lambda text: swap("- *Unit:* módulo 1 rejeita entrada vazia",
                              "- *Unit:* módulo 1 rejeita entrada vazia\n"
                              "- *Fronteiras:* nome até 200: 200 aceita, 201 recusa")(implements(text)),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        plan_case(
            "plan_implementa_fronteiras_na",
            "—",
            lambda text: swap("- *Unit:* módulo 1 rejeita entrada vazia",
                              "- *Unit:* módulo 1 rejeita entrada vazia\n"
                              "- *Fronteiras:* n/a — a regra não tem limite")(implements(text)),
            0,
            "0 error(s), 0 warning(s)",
        )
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
            "plan_warn_em_execucao_sem_aprovacao",
            "—",
            swap("**Status:** Rascunho", "**Status:** Em execução"),
            0,
            "sem a linha '**Aprovado:**'",
        )
    )
    cases.append(
        plan_case(
            "plan_aprovacao_ausente_em_rascunho_nao_avisa",
            "—",
            None,
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        plan_case(
            "plan_em_execucao_com_aprovacao_nao_avisa",
            "—",
            swap(
                "**Status:** Rascunho",
                '**Status:** Em execução\n**Aprovado:** 2026-11-02 — usuário: "pode seguir"',
            ),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        plan_case(
            "plan_warn_aprovacao_mal_formada",
            "—",
            swap(
                "**Status:** Rascunho",
                "**Status:** Concluído\n**Aprovado:** sim",
            ),
            0,
            "fora do formato",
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
            "review_sem_exemplos_proprios_continua_valido",
            "—",
            lambda text: text.replace("## Exemplos próprios", "## Outra seção"),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
    cases.append(
        review_case(
            "review_com_exemplos_proprios_valido",
            "—",
            lambda text: text.replace(
                "## Conclusão",
                "## Exemplos próprios\n\n**Isolamento:** git worktree\n\n"
                "| # | RN | Exemplo tentado | Resultado |\n|---|---|---|---|\n"
                "| 1 | RN-05 | Saque de exatamente o saldo | ✅ Regra se manteve |\n"
                "| 2 | RN-07 | Lista de itens vazia | ❌ Quebrou → R-01 |\n\n---\n\n## Conclusão",
                1,
            ),
            0,
            "0 error(s), 0 warning(s)",
        )
    )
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
            "R-01 (linha 24): sem campo '**Evidência:**'",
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
            "CA-01 (Cobertura por CA, linha 46): marcado como coberto sem campo "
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
    cases.append(
        review_case(
            "review_sensor_sobrevivente_sem_bloqueante",
            "mutante sobrevivente apontando para finding que não é Bloqueante",
            swap(
                "| 2 | `src/modulo1.py:30` | Retorno trocado de 200 para 204 | ✅ Morto |",
                "| 2 | `src/modulo1.py:30` | Retorno trocado de 200 para 204 | ❌ Sobreviveu → R-01 |",
            ),
            1,
            "aponta para R-01, que nao e Bloqueante",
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
    old_sensor_table = (
        "| # | Arquivo:linha | Mutação aplicada | Morto? |\n"
        "|---|---|---|---|\n"
        "| 1 | `src/modulo1.py:42` | Condição `saldo > 0` invertida para `saldo >= 0` | ✅ Morto |\n"
        "| 2 | `src/modulo1.py:30` | Retorno trocado de 200 para 204 | ✅ Morto |\n"
    )

    def sensor_rule_table(rule_cell, header="RN/CA", survivor_row=None):
        row = survivor_row or (
            "| 2 | `src/modulo1.py:30` — rótulo do botão | " + rule_cell
            + " | Texto do rótulo trocado | ❌ Sobreviveu → R-01 |\n"
        )
        return swap(
            old_sensor_table,
            "| # | Ponto (arquivo:linha) | " + header + " | Mutação aplicada | Morto? |\n"
            "|---|---|---|---|---|\n"
            "| 1 | `src/modulo1.py:42` — guarda de saldo | RN-01 | `saldo > 0` invertida para `saldo >= 0` | ✅ Morto |\n"
            + row,
        )

    def chain(*steps):
        def apply(text):
            for step in steps:
                text = step(text)
            return text
        return apply

    as_blocker = chain(
        swap("### 🟡 Importantes", "### 🔴 Bloqueantes"),
        swap("⚠️ Aprovado com ressalvas", "⛔ Bloqueado"),
    )
    as_suggestion = swap("### 🟡 Importantes", "### 🟢 Sugestões")

    cases.append(
        review_case(
            "review_sensor_sem_regra_aceita_importante",
            "—",
            sensor_rule_table("—"),
            0,
            "0 error(s)",
        )
    )
    cases.append(
        review_case(
            "review_sensor_com_regra_exige_bloqueante",
            "mutante sobrevivente em ponto de RN-XX apontando para finding Importante",
            sensor_rule_table("RN-01"),
            1,
            "aponta para R-01, que nao e Bloqueante",
        )
    )
    cases.append(
        review_case(
            "review_sensor_sem_regra_aceita_bloqueante",
            "—",
            chain(as_blocker, sensor_rule_table("—")),
            0,
            "0 error(s)",
        )
    )
    cases.append(
        review_case(
            "review_sensor_celula_vazia_exige_bloqueante",
            "mutante sobrevivente com a coluna RN/CA em branco apontando para finding Importante",
            sensor_rule_table(""),
            1,
            "aponta para R-01, que nao e Bloqueante",
        )
    )
    cases.append(
        review_case(
            "review_sensor_hifen_exige_bloqueante",
            "mutante sobrevivente com hífen, e não travessão, na coluna RN/CA apontando para finding Importante",
            sensor_rule_table("-"),
            1,
            "aponta para R-01, que nao e Bloqueante",
        )
    )
    cases.append(
        review_case(
            "review_sensor_cabecalho_com_espacos",
            "—",
            sensor_rule_table("—", header="RN / CA"),
            0,
            "0 error(s)",
        )
    )
    cases.append(
        review_case(
            "review_sensor_linha_curta_sem_traceback",
            "linha de sobrevivente mais curta que o cabeçalho, apontando para finding Importante",
            sensor_rule_table("—", survivor_row="| 2 | ❌ Sobreviveu → R-01 |\n"),
            1,
            "aponta para R-01, que nao e Bloqueante",
        )
    )
    cases.append(
        review_case(
            "review_sensor_sem_regra_recusa_sugestao",
            "mutante sobrevivente sem RN/CA apontando para finding Sugestão",
            chain(as_suggestion, sensor_rule_table("—")),
            1,
            "nao e Bloqueante nem Importante",
        )
    )
    cases.append(
        review_case(
            "review_sensor_regra_com_travessao_exige_bloqueante",
            "mutante sobrevivente com RN-XX e travessão na mesma célula apontando para finding Importante",
            sensor_rule_table("RN-01 — guarda"),
            1,
            "aponta para R-01, que nao e Bloqueante",
        )
    )
    previous_round = swap(
        "## Conclusão",
        "## Round anterior\n\n"
        "Comparação com `REVIEW-T-01-2026-09-21.md`.\n\n"
        "| Item anterior | Status | Comentário |\n"
        "|---|---|---|\n"
        "| R-01 (round 1) — Asserção fraca | ✅ Resolvido | Asserção fortalecida |\n\n"
        "---\n\n"
        "## Conclusão",
    )

    def round_header(number, commit=True):
        field = "\n> **Commit revisado:** `0dea05f`" if commit else ""
        return swap("> **Round:** 1", "> **Round:** " + str(number) + field)

    def user_decision(quote=True, ids="R-01", marks=('"', '"')):
        speech = (
            " Fala do usuário: " + marks[0] + "pode aceitar, o rótulo muda na próxima tarefa"
            + marks[1] + "."
        ) if quote else ""
        return swap(
            "## Conclusão",
            "## Decisão do usuário\n\n"
            + ids + " aceito como Importante depois do round 3." + speech + "\n\n"
            "---\n\n"
            "## Conclusão",
        )

    blocker_kept_approved = swap("### 🟡 Importantes", "### 🔴 Bloqueantes")
    second_blocker = swap(
        "---\n\n## Cobertura por RN",
        "#### R-02 — Fronteira do saque sem teste\n\n"
        "- **Eixo:** 4. Cobertura de teste\n"
        "- **Evidência:** `src/modulo1.py:30`\n"
        "- **Descrição:** o limite do saque não tem teste.\n"
        "- **Sugestão de correção:** testar os dois lados do limite.\n\n"
        "---\n\n## Cobertura por RN",
    )
    fenced_commit = swap(
        "## Conclusão",
        "## Notas\n\n```text\n> **Commit revisado:** `0dea05f`\n```\n\n---\n\n## Conclusão",
    )

    cases.append(
        review_case(
            "review_round2_com_commit_revisado",
            "—",
            chain(round_header(2), previous_round),
            0,
            "0 error(s), 0 warning(s)",
            filename="REVIEW-T-01-2026-09-22-round2.md",
        )
    )
    cases.append(
        review_case(
            "review_round2_sem_commit_revisado_avisa",
            "—",
            chain(round_header(2, commit=False), previous_round),
            0,
            "Commit revisado",
            filename="REVIEW-T-01-2026-09-22-round2.md",
        )
    )
    cases.append(
        review_case(
            "review_round3_rebaixamento_registrado",
            "—",
            chain(round_header(3), previous_round, blocker_kept_approved, user_decision()),
            0,
            "0 error(s), 0 warning(s)",
            filename="REVIEW-T-01-2026-09-22-round3.md",
        )
    )
    cases.append(
        review_case(
            "review_round3_rebaixamento_sem_registro",
            "Bloqueante com Aprovado com ressalvas no round 3 sem a decisão do usuário",
            chain(round_header(3), previous_round, blocker_kept_approved),
            1,
            "Bloqueante aberto exige 'Bloqueado'",
            filename="REVIEW-T-01-2026-09-22-round3.md",
        )
    )
    cases.append(
        review_case(
            "review_round3_rebaixamento_sem_fala",
            "decisão do usuário registrada sem a fala dele",
            chain(round_header(3), previous_round, blocker_kept_approved, user_decision(quote=False)),
            1,
            ("fala do usuario", "1 error(s)"),
            filename="REVIEW-T-01-2026-09-22-round3.md",
        )
    )
    cases.append(
        review_case(
            "review_round3_rebaixamento_sem_o_finding",
            "decisão do usuário que não cita o Bloqueante rebaixado",
            chain(round_header(3), previous_round, blocker_kept_approved, user_decision(ids="R-02")),
            1,
            ("nao cita R-01", "1 error(s)"),
            filename="REVIEW-T-01-2026-09-22-round3.md",
        )
    )
    cases.append(
        review_case(
            "review_round2_rebaixamento_recusado",
            "rebaixamento de Bloqueante antes do round 3",
            chain(round_header(2), previous_round, blocker_kept_approved, user_decision()),
            1,
            ("so a partir do round 3", "1 error(s)"),
            filename="REVIEW-T-01-2026-09-22-round2.md",
        )
    )
    cases.append(
        review_case(
            "review_round3_decisao_cita_so_um_bloqueante",
            "decisão do usuário que cita só um de dois Bloqueantes",
            chain(round_header(3), previous_round, blocker_kept_approved, second_blocker, user_decision()),
            1,
            ("nao cita R-02", "1 error(s)"),
            filename="REVIEW-T-01-2026-09-22-round3.md",
        )
    )
    cases.append(
        review_case(
            "review_round3_fala_com_aspas_tipograficas",
            "—",
            chain(round_header(3), previous_round, blocker_kept_approved, user_decision(marks=("\u201c", "\u201d"))),
            0,
            "0 error(s), 0 warning(s)",
            filename="REVIEW-T-01-2026-09-22-round3.md",
        )
    )
    cases.append(
        review_case(
            "review_round3_bloqueado_com_decisao_parcial",
            "—",
            chain(round_header(3), previous_round, blocker_kept_approved, second_blocker, swap("⚠️ Aprovado com ressalvas", "⛔ Bloqueado"), user_decision()),
            0,
            "0 error(s), 0 warning(s)",
            filename="REVIEW-T-01-2026-09-22-round3.md",
        )
    )
    cases.append(
        review_case(
            "review_round2_bloqueado_com_decisao_avisa",
            "—",
            chain(round_header(2), previous_round, blocker_kept_approved, swap("⚠️ Aprovado com ressalvas", "⛔ Bloqueado"), user_decision()),
            0,
            ("so a partir do round 3", "0 error(s)"),
            filename="REVIEW-T-01-2026-09-22-round2.md",
        )
    )
    cases.append(
        review_case(
            "review_round2_sem_bloqueante_com_decisao",
            "—",
            chain(round_header(2), previous_round, user_decision()),
            0,
            "0 error(s), 0 warning(s)",
            filename="REVIEW-T-01-2026-09-22-round2.md",
        )
    )
    cases.append(
        review_case(
            "review_round2_commit_so_na_cerca_avisa",
            "—",
            chain(round_header(2, commit=False), previous_round, fenced_commit),
            0,
            "Commit revisado",
            filename="REVIEW-T-01-2026-09-22-round2.md",
        )
    )
    cases.append(
        review_case(
            "review_round3_titulo_parecido_nao_conta",
            "seção com título que só contém 'decisão do usuário' não rebaixa Bloqueante",
            chain(round_header(3), previous_round, blocker_kept_approved, user_decision(), swap("## Decisão do usuário", "## Pendências de decisão do usuário")),
            1,
            "Bloqueante aberto exige 'Bloqueado'",
            filename="REVIEW-T-01-2026-09-22-round3.md",
        )
    )
    cases.append(
        review_case(
            "review_round3_aprovado_com_decisao_recusado",
            "Bloqueante aceito pelo usuário com recomendação Aprovado, e não Aprovado com ressalvas",
            chain(round_header(3), previous_round, blocker_kept_approved, user_decision(), swap("⚠️ Aprovado com ressalvas", "✅ Aprovado")),
            1,
            "Bloqueante aberto exige 'Bloqueado'",
            filename="REVIEW-T-01-2026-09-22-round3.md",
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
    cases.append(
        {
            "name": "status_review_com_plano_no_nome",
            "rule": "—",
            "script": "status.py",
            "setup": build_review_plan_project,
            "argv": lambda w: ["--root", str(w), "--json"],
            "env": no_git,
            "exit": 0,
            "expect": '"reviews_bloqueados_abertos"',
            "check_json": check_status_review_plan,
        }
    )
    cases.append(
        {
            "name": "trace_review_com_plano_no_nome",
            "rule": "—",
            "script": "trace.py",
            "setup": build_review_plan_project,
            "argv": lambda w: ["--root", str(w), "--json"],
            "env": no_git,
            "exit": 0,
            "expect": '"lacunas"',
            "check_json": check_trace_review_plan,
        }
    )
    cases.append(
        {
            "name": "status_sem_git_nao_reconcilia",
            "rule": "—",
            "script": "status.py",
            "setup": plan_setup(build_plan(task_count=2)),
            "argv": lambda w: ["--root", str(w), "--json"],
            "env": no_git,
            "exit": 0,
            "expect": '"reconciliacao": "indisponivel"',
            "check_json": check_reconcile_unavailable,
        }
    )
    if shutil.which("git"):
        cases.append(
            {
                "name": "status_reconcilia_status_com_commits",
                "rule": "—",
                "script": "status.py",
                "setup": build_reconcile_project,
                "argv": lambda w: ["--root", str(w), "--json"],
                "exit": 0,
                "expect": '"concluidas_sem_commit"',
                "check_json": check_reconcile,
            }
        )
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

    # -- validate_review: formato enxuto (matriz de cobertura unica) ------
    ca_row = "| CA-01 | `tests/test_modulo1.py:12` | `assert resposta.status == 200` | ✅ |"
    cases.append(lean_case("review_enxuto_valido", "—", None, 0, "0 error(s)"))
    cases.append(lean_case(
        "review_enxuto_sem_assercao",
        "linha da matriz marcada como coberta sem a asserção reproduzida",
        swap(ca_row, "| CA-01 | `tests/test_modulo1.py:12` |  | ✅ |"),
        1,
        ["CA-01 (Matriz de cobertura, linha", "sem a assercao reproduzida", "1 error(s)"],
    ))
    cases.append(lean_case(
        "review_enxuto_assercao_travessao",
        "linha da matriz marcada como coberta com travessão no lugar da asserção",
        swap(ca_row, "| CA-01 | `tests/test_modulo1.py:12` | — | ✅ |"),
        1,
        ["CA-01 (Matriz de cobertura, linha", "sem a assercao reproduzida", "1 error(s)"],
    ))
    cases.append(lean_case(
        "review_enxuto_sem_arquivo_linha",
        "linha da matriz marcada como coberta citando só o nome do teste",
        swap(ca_row, "| CA-01 | `CA_01_saque_ok` | `assert resposta.status == 200` | ✅ |"),
        1,
        ["CA-01 (Matriz de cobertura, linha", "sem citacao arquivo:linha", "1 error(s)"],
    ))
    cases.append(lean_case(
        "review_enxuto_rn_sem_assercao",
        "RN na matriz marcada como coberta sem asserção",
        swap("| `assert saldo - valor >= 0` |", "|  |"),
        1,
        ["RN-01 (Matriz de cobertura, linha", "1 error(s)"],
    ))
    cases.append(lean_case(
        "review_enxuto_sem_coluna_assercao",
        "matriz de cobertura sem a coluna Asserção",
        lambda text: text.replace(
            "| ID | Evidência (arquivo:linha) | Asserção | Status |\n|---|---|---|---|",
            "| ID | Evidência (arquivo:linha) | Status |\n|---|---|---|",
        ).replace(" | `assert saldo - valor >= 0` |", " |").replace(
            " | `assert resposta.status == 200` |", " |").replace(" | — |", " |"),
        1,
        ["Matriz de cobertura (linha", "sem a coluna 'Asserção'"],
    ))
    cases.append(lean_case(
        "review_enxuto_status_renomeado_sem_assercao",
        "matriz sem coluna Status: a marca vem da linha inteira",
        lambda text: text.replace(
            "| ID | Evidência (arquivo:linha) | Asserção | Status |",
            "| ID | Evidência (arquivo:linha) | Asserção | Coberto |",
        ).replace(ca_row, "| CA-01 | `tests/test_modulo1.py:12` |  | ✅ |"),
        1,
        ["CA-01 (Matriz de cobertura, linha", "sem a assercao reproduzida", "1 error(s)"],
    ))
    cases.append(lean_case(
        "review_enxuto_linha_curta",
        "linha mais curta que o cabeçalho fica sem asserção",
        swap(ca_row, "| CA-01 | `tests/test_modulo1.py:12` ✅ |"),
        1,
        ["CA-01 (Matriz de cobertura, linha", "sem a assercao reproduzida", "1 error(s)"],
    ))
    cases.append(lean_case(
        "review_enxuto_sem_coluna_evidencia",
        "matriz de cobertura sem a coluna Evidência",
        swap("| ID | Evidência (arquivo:linha) | Asserção | Status |",
             "| ID | Onde | Asserção | Status |"),
        1,
        ["Matriz de cobertura (linha", "sem a coluna 'Evidência'", "1 error(s)"],
    ))
    cases.append(lean_case(
        "review_enxuto_arquivo_linha_fora_da_coluna",
        "arquivo:linha só na coluna da asserção não conta como evidência",
        swap(ca_row, "| CA-01 | teste do saque | `tests/test_modulo1.py:12` "
                     "`assert resposta.status == 200` | ✅ |"),
        1,
        ["CA-01 (Matriz de cobertura, linha", "sem citacao arquivo:linha", "1 error(s)"],
    ))
    cases.append(lean_case(
        "review_enxuto_ui_sem_assercao_aceito", "—",
        swap(ca_row, ca_row + "\n| UI-01 | `src/tela.tsx:20` | — | ✅ |"),
        0, "0 error(s)",
    ))
    cases.append(lean_case(
        "review_enxuto_parcial_sem_assercao_aceito", "—",
        swap(ca_row, "| CA-01 | `tests/test_modulo1.py:12` | — | ✅ Dado e Quando, ⚠️ falta o Então |"),
        0, "0 error(s)",
    ))
    cases.append(lean_case(
        "review_enxuto_round2_valido", "—", None, 0, ["0 error(s), 1 warning(s)",
                                                      "relatorio sem nenhum finding"],
        base=REVIEW_LEAN_ROUND2, filename="REVIEW-PLAN-001-T-01-2026-09-23-round2.md",
    ))
    cases.append(lean_case(
        "review_enxuto_round2_sem_assercao",
        "linha da matriz do delta marcada como coberta sem a asserção",
        swap("| `assert resposta.json()[\"saldo\"] == 90` |", "|  |"),
        1,
        ["CA-01 (Matriz de cobertura, linha", "sem a assercao reproduzida", "1 error(s)"],
        base=REVIEW_LEAN_ROUND2, filename="REVIEW-PLAN-001-T-01-2026-09-23-round2.md",
    ))
    cases.append(lean_case(
        "review_enxuto_round2_sem_arquivo_linha",
        "linha da matriz do delta marcada como coberta sem arquivo:linha",
        swap("| `tests/test_modulo1.py:14` |", "| teste do saldo |"),
        1,
        ["CA-01 (Matriz de cobertura, linha", "sem citacao arquivo:linha", "1 error(s)"],
        base=REVIEW_LEAN_ROUND2, filename="REVIEW-PLAN-001-T-01-2026-09-23-round2.md",
    ))
    cases.append(lean_case(
        "review_enxuto_sensor_do_delta_conta", "sobrevivente no sensor do delta sem finding",
        swap("| `>` invertido para `>=` | ✅ Morto |", "| `>` invertido para `>=` | ❌ Sobreviveu |"),
        1, "mutante sobrevivente sem R-XX",
        base=REVIEW_LEAN_ROUND2, filename="REVIEW-PLAN-001-T-01-2026-09-23-round2.md",
    ))

    # -- review_stats: relatorio, nao gate --------------------------------
    cases.append(
        {
            "name": "review_stats_rounds_severidade_eixo",
            "rule": "—",
            "script": "review_stats.py",
            "setup": build_review_stats_project,
            "argv": lambda w: ["--root", str(w), "--json"],
            "env": no_git,
            "exit": 0,
            "expect": '"bloqueantes_por_eixo"',
            "check_json": check_review_stats,
        }
    )
    cases.append(
        {
            "name": "review_stats_markdown_sem_git",
            "rule": "—",
            "script": "review_stats.py",
            "setup": build_review_stats_project,
            "argv": lambda w: ["--root", str(w)],
            "env": no_git,
            "exit": 0,
            "expect": "Sem git: o tempo de implementação e de review não foi medido.",
        }
    )
    cases.append(
        {
            "name": "review_stats_raiz_inexistente",
            "rule": "—",
            "script": "review_stats.py",
            "setup": lambda w: None,
            "argv": lambda w: ["--root", str(w / "nao-existe")],
            "exit": 2,
            "expect": "raiz nao encontrada",
        }
    )
    if shutil.which("git"):
        cases.append(
            {
                "name": "review_stats_tempo_pelo_merge",
                "rule": "—",
                "script": "review_stats.py",
                "setup": build_review_stats_git_project,
                "argv": lambda w: ["--root", str(w), "--json"],
                "exit": 0,
                "expect": '"tempos"',
                "check_json": check_review_stats_git,
            }
        )

    # -- review_payload: payload do verificador e do implementador ---------
    payload_plan = lambda w: str(w / "docs" / "plans" / "PLAN-001-fixture.md")
    payload_argv = lambda *extra, task="T-01": (
        lambda w: [task, "--plan", payload_plan(w), "--root", str(w)] + list(extra)
    )

    def payload_case(name, setup, argv, exit_code, expect, rule="—", **extra):
        case = {"name": name, "rule": rule, "script": "review_payload.py",
                "setup": setup, "argv": argv, "exit": exit_code, "expect": expect}
        case.update(extra)
        return case

    traceable = traceable_setup(build_traceable_plan())
    cases.append(payload_case(
        "review_payload_ids_inexistentes_recusa",
        traceable_setup(
            build_traceable_plan().replace("**Implementa:** RN-01", "**Implementa:** RN-01, RN-02")
        ),
        payload_argv("--implementador"), 1,
        ["T-01 (linha", "RN-02 nao existe em PRD-001-fixture.md", "1 error(s)"],
        rule="ID declarado pela tarefa precisa existir na origem",
        env=no_git, reject=["# Payload do"],
    ))
    cases.append(payload_case(
        "review_payload_ids_inexistentes_recusa_json",
        traceable_setup(
            build_traceable_plan().replace("**Decisões base:** ADR-01", "**Decisões base:** ADR-07")
        ),
        payload_argv("--json"), 1, ['"nivel": "ERROR"', "ADR-07 nao existe"],
        rule="ID declarado pela tarefa precisa existir na origem, tambem com --json",
        env=no_git, reject=['"tarefa"', '"ids"'],
    ))
    cases.append(payload_case(
        "review_payload_tarefa_inexistente", traceable, payload_argv(task="T-09"), 2,
        "T-09 nao encontrada", env=no_git,
    ))
    cases.append(payload_case(
        "review_payload_round_zero", traceable, payload_argv("--round", "0"), 2,
        "--round precisa ser 1 ou mais", env=no_git, reject=["# Payload do"],
    ))
    cases.append(payload_case(
        "review_payload_raiz_inexistente", traceable,
        lambda w: ["T-01", "--plan", payload_plan(w), "--root", str(w / "nao-existe")], 2,
        "raiz nao encontrada", env=no_git, reject=["# Payload do"],
    ))
    no_prd = traceable_setup(build_traceable_plan(), prd=None)
    cases.append(payload_case(
        "review_payload_origem_ausente_markdown", no_prd, payload_argv(), 0,
        ["### RN-01 (regra) — origem não encontrada",
         "Texto não resolvido: artefato de origem ausente, ID não verificado.",
         "### CA-01 (cenário) — origem não encontrada",
         "### ADR-01 (decisão) — `docs/architecture/proposta-arquitetural.md`",
         "WARN verificacao de RN pulada",
         "review_payload: 0 error(s)"],
        env=no_git, reject=["Traceback"],
    ))
    cases.append(payload_case(
        "review_payload_origem_ausente_json", no_prd, payload_argv("--json"), 0, '"ids"',
        env=no_git, check_json=check_payload_missing_source,
    ))
    cases.append(payload_case(
        "review_payload_sem_git_avisa", traceable, payload_argv(), 0,
        ["WARN sem git", "#### T-01 — Tarefa número 1", "**RN-01:** o saldo nunca fica negativo"],
        env=no_git,
    ))
    if shutil.which("git"):
        cases.append(payload_case(
            "review_payload_blocos_markdown", build_payload_project,
            payload_argv("--stack", "Python — fonte: fixture"), 0,
            [
                "## Tarefa",
                "#### T-01 — Tarefa número 1",
                "- **RN-01:** o saldo nunca fica negativo\n  - inclui a tarifa do saque\n",
                "| RN-03 | saque noturno limitado a 100 |\n",
                "Cenário [CA-01]: saque dentro do saldo",
                "### ADR-01: Separar domínio de infraestrutura",
                "`UI-01.vazio`",
                "**Branch:** `task/PLAN-001-T-01`",
                "**Base:** `main`",
                "src/saque.py",
                "check_commit: 0 error(s)",
                "mensagem sem trailer 'Refs:'",
                "T-99 citada no trailer nao existe no plano",
                "- Ler na íntegra: `CLAUDE.md`",
                "- Ler na íntegra: `src/CLAUDE.md`",
                "- **Stack:** Python — fonte: fixture",
                "o round 1 é a única busca ampla",
                "Risco derivado de: RN-01, RN-03.",
                "review_payload: 0 error(s), 0 warning(s)",
            ],
            reject=["a busca ampla já foi feita", "base_nova.py", "outro/CLAUDE.md",
                    PAYLOAD_REASONING, "Fonte: comitê de risco", "ADR-02"],
        ))
        cases.append(payload_case(
            "review_payload_json_sem_conversa", build_payload_project, payload_argv("--json"),
            0, '"ids"', check_json=check_payload,
        ))
        cases.append(payload_case(
            "review_payload_base_inexistente", build_payload_project,
            payload_argv("--base", "nao-existe"), 2, "base nao encontrada no git: nao-existe",
            reject=["# Payload do"],
        ))
        cases.append(payload_case(
            "review_payload_branch_inexistente", build_payload_project,
            payload_argv("--branch", "task/nao-existe"), 2,
            "branch nao encontrada no git: task/nao-existe", reject=["# Payload do"],
        ))
        cases.append(payload_case(
            "review_payload_round2_delta", lambda w: build_payload_project(w, rounds=2),
            payload_argv("--round", "2", "--json"), 0, '"round_anterior"',
            check_json=check_payload_round(2, "src/delta1.py", "src/saque.py"),
        ))
        cases.append(payload_case(
            "review_payload_round2_markdown", lambda w: build_payload_project(w, rounds=2),
            payload_argv("--round", "2", "--stack", "Python"), 0,
            ["## Round anterior", "R-01 — Achado do round 1", "Delta (`git diff --stat",
             "src/delta1.py", "a busca ampla já foi feita", "Risco derivado de: RN-01, RN-03."],
            reject=["o round 1 é a única busca ampla"],
        ))
        cases.append(payload_case(
            "review_payload_round3_escolhe_round2_do_plano",
            lambda w: build_payload_project(w, rounds=3),
            payload_argv("--round", "3", "--json"), 0, '"round_anterior"',
            check_json=check_payload_round(3, "src/delta2.py", "src/delta1.py"),
        ))
        cases.append(payload_case(
            "review_payload_round2_commit_inexistente",
            lambda w: build_payload_project(w, rounds=2, revised="deadbee"),
            payload_argv("--round", "2", "--json"), 0, '"round_anterior"',
            check_json=check_payload_stale_commit,
        ))
        cases.append(payload_case(
            "review_payload_round2_commit_inexistente_markdown",
            lambda w: build_payload_project(w, rounds=2, revised="deadbee"),
            payload_argv("--round", "2", "--stack", "Python"), 0,
            ["- **Commit revisado nele:** `deadbee`",
             "Delta não calculado: o commit `deadbee` não existe no git.",
             "WARN commit revisado deadbee nao encontrado no git"],
            reject=["(delta vazio)"],
        ))
        cases.append(payload_case(
            "review_payload_adr_so_em_tabela_markdown", build_payload_project,
            payload_argv("--implementador", task="T-02"), 0,
            ["### ADR-03 (decisão) — `docs/architecture/proposta-arquitetural.md`\n\n"
             "Fora do formato esperado: segue a linha que cita o ID.\n\n"
             "| ADR-03 | fila de saída |"],
            reject=["Texto não resolvido"],
        ))
        cases.append(payload_case(
            "review_payload_round2_sem_relatorio", build_payload_project,
            payload_argv("--round", "2"), 2, "nenhum relatorio do round 1",
        ))
        cases.append(payload_case(
            "review_payload_implementador", build_payload_project,
            payload_argv("--implementador", "--json"), 0, '"implementador"',
            check_json=check_payload_implementer,
        ))
        cases.append(payload_case(
            "review_payload_adr_so_em_tabela", build_payload_project,
            payload_argv("--implementador", "--json", task="T-02"), 0, '"ADR-03"',
            check_json=check_payload_mention,
        ))

    # -- check_commit -----------------------------------------------------
    subject = "Implementa o saque dentro do saldo\n\n"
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

    return cases


# --------------------------------------------------------------------------
# Execução
# --------------------------------------------------------------------------


def missing_expected(expected, output):
    """Trechos esperados que faltam na saida: com lista, todos sao exigidos."""
    texts = expected if isinstance(expected, (list, tuple)) else [expected]
    return [
        "saida nao contem '{}'".format(text) for text in texts if text not in output
    ]


def runner_checks():
    """O proprio runner: casos que dependem dele so discriminam se ele discrimina.

    Uma lista em `expect` exige todos os trechos - e e assim que os casos de
    recusa conferem, junto da mensagem, que o gate deu um erro so.
    """
    problems = []
    if not missing_expected(("presente", "ausente"), "presente"):
        problems.append("lista em expect aceitou saida sem um dos trechos")
    if missing_expected(("presente", "outro"), "presente e outro"):
        problems.append("lista em expect recusou saida com todos os trechos")
    if not missing_expected("ausente", "presente"):
        problems.append("expect simples aceitou saida sem o trecho")
    return problems


def run_case(case, root, verbose):
    workspace = root / case["name"]
    workspace.mkdir(parents=True, exist_ok=True)
    case["setup"](workspace)

    command = [sys.executable, str(SCRIPTS_DIR / case["script"])] + case["argv"](
        workspace
    )
    env = None
    if "env" in case:
        env = dict(os.environ)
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
    output = completed.stdout or ""

    problems = []
    if completed.returncode != case["exit"]:
        problems.append(
            "exit {} (esperado {})".format(completed.returncode, case["exit"])
        )
    problems += missing_expected(case["expect"], output)
    problems += [
        "saida contem '{}'".format(text) for text in case.get("reject", ()) if text in output
    ]
    if "check_json" in case and completed.returncode == 0:
        try:
            problems += case["check_json"](json.loads(output))
        except ValueError as exc:
            problems.append("saida nao e JSON: {}".format(exc))

    if verbose and not problems:
        sys.stdout.write("  ok   {}\n".format(case["name"]))

    if problems:
        sys.stdout.write("  FAIL {} — {}\n".format(case["name"], "; ".join(problems)))
        sys.stdout.write("       regra violada pelo fixture: {}\n".format(case["rule"]))
        for line in output.strip().split("\n"):
            sys.stdout.write("       | {}\n".format(line))
        return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Selftest dos validadores do pipeline SDD."
    )
    parser.add_argument("--verbose", action="store_true", help="lista cada caso")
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

    for problem in runner_checks():
        sys.stdout.write("  FAIL runner — {}\n".format(problem))
        failures += 1

    with tempfile.TemporaryDirectory(prefix="leanwork-selftest-") as temporary:
        root = Path(temporary)
        for case in cases:
            if not run_case(case, root, args.verbose):
                failures += 1

    sys.stdout.write(
        "{}: {} error(s), 0 warning(s) in {} caso(s)\n".format(
            SCRIPT, failures, len(cases)
        )
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
