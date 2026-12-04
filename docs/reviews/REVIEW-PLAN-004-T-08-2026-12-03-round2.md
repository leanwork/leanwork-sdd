# Review: T-08 — Relatório proporcional aos findings

> **Plano de referência:** `docs/plans/PLAN-004-agilidade-pipeline.md`
> **Data:** 2026-12-03
> **Round:** 2
> **Commit revisado:** `c1f0360`
> **Recomendação final:** ⚠️ Aprovado com ressalvas

## Veredicto

Os três findings do round 1 estão resolvidos. Os quatro sobreviventes de `check_matrix` agora morrem, e os pontos novos do delta também; o único que sobrevive é uma guarda defensiva equivalente. O que sobra é uma Sugestão: o exemplo end-to-end reescrito ainda diverge do template em dois detalhes. **Findings:** 0 Bloqueante, 0 Importante, 1 Sugestão.

## Round anterior

Comparação com `REVIEW-PLAN-004-T-08-2026-12-03.md` (commit revisado `f879ee7`). A numeração recomeçou neste relatório: os `R-XX` da coluna abaixo são do round anterior.

| Item anterior | Status | Comentário |
|---------------|--------|------------|
| R-01 (round anterior): fixtures da matriz não fixavam as variações de tabela | ✅ Resolvido | Cinco casos novos em `scripts/selftest.py:2937-2975`, cada um com exit e mensagem esperados (coluna `Coberto`, linha curta, sem coluna `Evidência`, `arquivo:linha` fora da coluna, `UI-01` com `—`). Os quatro pontos sobreviventes morreram (sensor #1, #3, #4 e #5). O comportamento sem coluna `Evidência` foi decidido e fixado: erro no cabeçalho (`scripts/validate_review.py:457-466`) |
| R-02 (round anterior): exemplo end-to-end ainda no formato removido | ✅ Resolvido | O bloco de review de `stacks/dotnet/pipeline-example.md:300-363` agora tem `**Commit revisado:**`, `## Veredicto`, `## Findings` e a matriz única, sem sumário executivo nem seções por CA. `templates/id-conventions.md:10-11` passam a dizer "Review (matriz de cobertura)". Dois desvios residuais em relação ao template → R-01 |
| R-03 (round anterior): continuação de linha perdida e `SEPARATOR_ROW` redundante | ✅ Resolvido | Helper `cell()` em `scripts/validate_review.py:493-496`, usado nas leituras de evidência e asserção (`:477`, `:485`). A leitura do status (`:471-472`) tem outro fallback, a linha inteira, e um comentário que explica. `SEPARATOR_ROW` saiu: a separadora cai no `continue` de `:473-474` porque não tem ✅ |

## Delta

`git diff --stat f879ee7..task/PLAN-004-T-08`: 5 arquivos, +172 / -30. O delta adiciona o relatório do round 1, cinco casos ao `selftest.py`, o helper `cell()` e o erro de coluna `Evidência` ausente ao `validate_review.py`, e reescreve o review do `pipeline-example.md` e duas células de `id-conventions.md`.

## Findings

### 🟢 Sugestões

#### R-01 — Exemplo end-to-end reescrito ainda diverge do template de round 1 em ordem de seções e marca de status

- **Eixo:** 1. Aderência ao plano
- **Referência cruzada:** R-02 (REVIEW-PLAN-004-T-08-2026-12-03); descrição da T-08
- **Evidência:** `stacks/dotnet/pipeline-example.md:330` (`## Sensor de discriminação` antes de `## Matriz de cobertura` em `:344`; no template a ordem é a inversa, `skills/reviewer-leanwork/references/review-template.md:51` e `:61`); `stacks/dotnet/pipeline-example.md:349` (`⛔ R-01` na coluna Status, onde o template usa `❌`/`⚠️`, `review-template.md:57`); `stacks/dotnet/pipeline-example.md:242` (`**Implementa:** RN-05`) sem seção `## Exemplos próprios` no review
- **Descrição:** o `SKILL.md:243` indica o exemplo como referência de "como um `R-XX` entra na matriz". O exemplo agora está no formato novo, mas inverte a ordem matriz/sensor, usa `⛔` como marca de não coberto e omite "Exemplos próprios" numa tarefa que declara `RN-05`. O template manda omitir essa seção só quando não há `RN-XX` em `Implementa:` (`review-template.md:78`). O gate aceita o exemplo (`validate_review.py` sobre o fragmento extraído: `0 error(s), 0 warning(s)`), e nada disso muda o veredicto do exemplo. Mesmo assim, quem copia o exemplo aprende uma estrutura um pouco diferente da do template.
- **Sugestão de correção:** pôr `## Matriz de cobertura` antes de `## Sensor de discriminação`, trocar `⛔ R-01` por `❌ R-01` na linha `CA-03` e acrescentar uma seção "Exemplos próprios" curta para `RN-05` (por exemplo, a última unidade com estoque 1), ou dizer no exemplo por que ela foi omitida.

## Matriz de cobertura do delta

| ID | Evidência (arquivo:linha) | Asserção | Status |
|---|---|---|---|
| Critério 3: `validate_review.py` aceita o formato novo e o da 2.3.0, e reprova cobertura sem asserção nos dois (variações de tabela) | `scripts/selftest.py:2938` (`review_enxuto_status_renomeado_sem_assercao`), `scripts/selftest.py:2948` (`review_enxuto_linha_curta`), `scripts/selftest.py:2955` (`review_enxuto_sem_coluna_evidencia`), `scripts/selftest.py:2963` (`review_enxuto_arquivo_linha_fora_da_coluna`), `scripts/selftest.py:2971` (`review_enxuto_ui_sem_assercao_aceito`) | `lean_case("review_enxuto_linha_curta", ..., 1, ["CA-01 (Matriz de cobertura, linha", "sem a assercao reproduzida", "1 error(s)"])`; `lean_case("review_enxuto_sem_coluna_evidencia", ..., 1, ["Matriz de cobertura (linha", "sem a coluna 'Evidência'", "1 error(s)"])`; `lean_case("review_enxuto_ui_sem_assercao_aceito", "—", ..., 0, "0 error(s)")` | ✅ |

## Sensor do delta

**Busca:** round 2: sobreviventes do round anterior (#6, #10, #12 e #13 do round 1) e pontos de decisão novos do delta em `scripts/validate_review.py`. A coluna cita o critério de aceite 3, que conta como `CA` para a severidade (tarefa sem `RN`/`CA`).
**Isolamento:** cópia em diretório temporário (`git archive HEAD scripts stacks templates skills commands` em `…\scratchpad\sensor-T-08-r2`, fora da árvore). Restaurei sempre a partir de `validate_review.py.orig`, rodei uma mutação de cada vez e descartei o scratch no fim. `git status --porcelain` saiu igual antes e depois (`?? .claude/`, `?? compare/`).
**Suíte antes:** `python scripts/selftest.py` → `0 error(s), 0 warning(s) in 185 caso(s)`; filtro do módulo (68 casos de `validate_review.py`) verde.
**Resultado:** 7 pontos: 6 mortos, 0 sobreviventes, 1 equivalente.

| # | Ponto (arquivo:linha) | RN/CA | Mutação aplicada | Morto? |
|---|---|---|---|---|
| 1 | `scripts/validate_review.py:472`: fallback do status sem coluna `Status` (era #6) | Critério 3 | `else line` → `else ""` | ✅ Morto (`review_enxuto_status_renomeado_sem_assercao`, `review_enxuto_linha_curta`) |
| 2 | `scripts/validate_review.py:457-459`: coluna `Evidência` entra na lista de ausentes (era #10, reescrito) | Critério 3 | `and key != "evidence"` na condição | ✅ Morto (`review_enxuto_sem_coluna_evidencia`) |
| 3 | `scripts/validate_review.py:477`: evidência lida só da coluna própria (era #10, reescrito) | Critério 3 | `has_file_line(cell(...))` → `has_file_line(line)` | ✅ Morto (`review_enxuto_arquivo_linha_fora_da_coluna`) |
| 4 | `scripts/validate_review.py:110`: `STRUCTURAL_ID` inclui `UI` (era #12) | Critério 3 | alternativa `UI` removida do regex | ✅ Morto (`review_enxuto_ui_sem_assercao_aceito`) |
| 5 | `scripts/validate_review.py:496`: linha curta fica sem asserção (era #13, agora em `cell()`) | Critério 3 | `else ""` → `else "x"` | ✅ Morto (`review_enxuto_linha_curta`) |
| 6 | `scripts/validate_review.py:460-461`: coluna ausente reprova | Critério 3 | `error` → `warn` | ✅ Morto (`review_enxuto_sem_coluna_assercao`, `review_enxuto_sem_coluna_evidencia`) |
| 7 | `scripts/validate_review.py:496`: guarda `index is not None` em `cell()` | Critério 3 | guarda removida | ➖ Equivalente: `cell()` só recebe os índices de evidência e asserção, e `:457-466` já garante que os dois existem |

A remoção de `SEPARATOR_ROW` (`:448`) não deixou ponto para mutar. A separadora segue até `:473` e sai pelo `continue` porque não tem ✅. A suíte verde depois da remoção confirma isso.

## Notas ao processo

- O erro de coluna `Evidência` ausente (`scripts/validate_review.py:457-466`) é `ERROR`, e a seção 3 do plano pede que checagem nova nasça como `WARN`. Não abri finding pelo mesmo motivo do round 1. Antes, a ausência da coluna já reprovava toda linha ✅ por falta de `arquivo:linha`, e agora reprova no cabeçalho. A saída só muda para uma matriz sem coluna `Evidência` e sem nenhuma linha ✅. Rodei o `validate_review.py` da base (`improvement/agilidade-pipeline`) e o da branch sobre os 9 relatórios de `docs/reviews/` e os 99 do piloto `lean-app-observability` (branch `main`), e a saída foi idêntica nos 108. A sugestão do round 1 continua de pé: registrar no plano que estender uma regra existente a um formato novo não conta como checagem nova.
- O docstring de `cell()` (`scripts/validate_review.py:494-495`) diz "vazia quando a coluna nao existe". Esse caso não acontece mais nas chamadas atuais (sensor #7). É defesa inofensiva e fica registrada só para não parecer cobertura que falta.
- Sem `CLAUDE.md` na raiz: o eixo 5 aplicou só o piso de segurança sobre o delta, sem nada encontrado.
