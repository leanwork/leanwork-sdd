# Review: T-06 — Rounds seguintes por delta e teto de três rounds

> **Plano de referência:** `docs/plans/PLAN-004-agilidade-pipeline.md`
> **PRD de referência:** nenhum — plano derivado do uso real da 2.2.0 no `lean-app-observability`
> **Arquitetura de referência:** nenhuma
> **Reviewer:** Claude (skill `reviewer-leanwork`), sub-agente de contexto limpo
> **Data:** 2026-12-03
> **Round:** 2
> **Commit revisado:** `2e85fc9`
> **Recomendação final:** ⚠️ Aprovado com ressalvas

---

## Sumário executivo

Os sete findings do round 1 estão resolvidos, e a repetição da mutação confirma: os oito sobreviventes do round 1 morrem agora. Dos pontos novos do delta, todos os de `validate_review.py` morrem, menos um equivalente. Ficam dois `Importante`: a regra "todos os trechos esperados" do runner do `selftest.py` não tem teste, e a frase nova do Passo 7 manda voltar a tarefa a `Concluído` antes do round seguinte, o estado que o `/leanwork-trace` aponta como o mais grave.

**Findings por severidade:**

| Severidade | Quantidade |
|------------|------------|
| Bloqueante | 0 |
| Importante | 2 |
| Sugestão   | 1 |
| **Total**  | **3** |

**Stack:** Markdown e Python 3.8+ stdlib; fonte: campo `**Stack:**` do plano. Não há `CLAUDE.md`, só o piso de segurança, sem achado.

**Escopo do delta:** `git diff 36bd02a..task/PLAN-004-T-06`: 6 arquivos, +278/−13, 2 commits (`5035a12` e `2e85fc9`, `Refs: T-06`); `check_commit.py` com 0 erros e 0 avisos nos três commits da tarefa.

**Gates rodados nesta review:** `selftest.py` com 0 erros em 148 casos; `validate_plan.py` do PLAN-004 com 0; `claude plugin validate .` passou; os quatro relatórios de `docs/reviews/` passam, e o `REVIEW-PLAN-004-T-05-2026-12-03-round2.md` mantém o `WARN` esperado.

---

## Findings detalhados

### 🟡 Importantes

#### R-01 — O runner aceita lista em `expect`, mas nada confere que ele exige todos os trechos

- **Eixo:** 4. Cobertura de teste
- **Referência cruzada:** — (infraestrutura de teste; sustenta as conferências de `1 error(s)` que fecharam o R-06 do round 1)
- **Evidência:** `scripts/selftest.py:2676`; fixtures que dependem dele em `scripts/selftest.py:2023`, `scripts/selftest.py:2033`, `scripts/selftest.py:2043` e `scripts/selftest.py:2053`
- **Descrição:** com "todos" trocado por "algum" (ponto S2 do sensor), a suíte fica verde; combinada com a mutação do ponto 9 do round 1, também. A conferência de "um erro só" depende de um comportamento do runner que nenhum teste prova.
- **Sugestão de correção:** um caso que exercite a comparação do runner com `expect=("presente", "ausente")` sobre uma saída conhecida e afirme que a lista de problemas não fica vazia.

#### R-02 — O Passo 7 manda voltar a `Concluído` antes do round seguinte, o estado que o `/leanwork-trace` chama de mais grave

- **Eixo:** 1. Aderência ao plano (coerência entre comandos)
- **Evidência:** `commands/leanwork-review.md:126` ("quem corrige volta a `T-XX` a `Concluído` e remove o `**Bloqueio:**` no mesmo commit, antes do round seguinte"), contra `commands/leanwork-review.md:114` e `commands/leanwork-trace.md:31` ("`Concluído` com review `Bloqueado` em aberto é a mais grave"); `python scripts/trace.py` nesta branch reporta a T-06
- **Descrição:** a frase fecha uma lacuna real (nenhuma regra devolve `Bloqueado` → `Concluído` quando o round seguinte passa), mas instrui justamente o estado que dois outros textos do pipeline tratam como a inconsistência mais grave.
- **Sugestão de correção:** (a) a tarefa fica `Bloqueado` durante a correção, e o Passo 6 do round N+1 sem `Bloqueante` a volta a `Concluído` e remove o `**Bloqueio:**`; ou (b) ajustar o Passo 6 e o `leanwork-trace.md` para tratar "corrigido, aguardando round seguinte" como estado esperado. Mudar o comportamento do `trace.py` é decisão do usuário.

### 🟢 Sugestões

#### R-03 — O título é conferido só na primeira seção que contém "decisão do usuário"

- **Eixo:** 5. Qualidade do código
- **Evidência:** `scripts/validate_review.py:298` e `section_of` em `scripts/validate_review.py:131`
- **Descrição:** com `## Pendências de decisão do usuário` antes de uma `## Decisão do usuário` legítima, a segunda é ignorada e o rebaixamento vira `ERROR` de coerência. Falha do lado seguro, caso improvável.
- **Sugestão de correção:** procurar a seção pelo título com `startswith`, em vez de recortar a primeira por substring e conferir depois.

---

## Critérios de aceite

| Critério | Evidência | Status |
|---|---|---|
| O template do relatório tem o campo do commit revisado | `skills/reviewer-leanwork/references/review-template.md:18` | ✅ Atendido |
| `/leanwork-review` descreve os rounds 2 e 3 sobre o delta e a pausa depois do round 3 | `commands/leanwork-review.md:66`, `commands/leanwork-review.md:146` e `commands/leanwork-review.md:153`; opção 2 com o plano fechado em `commands/leanwork-review.md:158` | ✅ Atendido |
| `validate_review.py` aceita relatório sem o campo e dá `WARN` em round 2+ sem ele | `scripts/validate_review.py:498`; casos `review_round2_sem_commit_revisado_avisa` e `review_round2_commit_so_na_cerca_avisa` (`scripts/selftest.py:2103`) | ✅ Atendido |
| `validate_review.py` aceita `Aprovado com ressalvas` no round 3+ com a decisão e a fala registradas | `scripts/validate_review.py:290`; caminho feliz e recusas em `scripts/selftest.py:2023` a `scripts/selftest.py:2123` | ✅ Atendido |

---

## Sensor de discriminação

**Busca:** round 2 — sobreviventes do round anterior e pontos de decisão novos do delta desde o commit revisado (`36bd02a`)
**Risco:** padrão — ferramenta da stack: não há
**Isolamento:** git worktree em `2e85fc9`, cópias intactas `validate_review.py.orig` e `selftest.py.orig` restauradas entre mutações; `git status --porcelain` final idêntico ao baseline
**Resultado:** 15 pontos — 13 mortos, 1 sobrevivente, 1 equivalente, 0 cobertos por outro ponto

| # | Ponto (arquivo:linha) | RN/CA | Mutação aplicada | Morto? |
|---|---|---|---|---|
| 3 (round anterior) | `scripts/validate_review.py:104` — `USER_SPEECH` | Critério 4 | só aspas retas | ✅ Morto |
| 9 (round anterior) | `scripts/validate_review.py:319` — retorno depois do erro de round | — | `return True` → `False` | ✅ Morto |
| 10 (round anterior) | `scripts/validate_review.py:320` — guarda `Aprovado com ressalvas` | Critério 4 | guarda removida | ✅ Morto |
| 11 (round anterior) | `scripts/validate_review.py:323` — cada Bloqueante citado | Critério 4 | todos → algum (`any`) | ✅ Morto |
| 13 (round anterior) | `scripts/validate_review.py:329` — retorno depois do erro de ID | — | `return True` → `False` | ✅ Morto |
| 15 (round anterior) | `scripts/validate_review.py:335` — retorno depois do erro sem fala | — | `return True` → `False` | ✅ Morto |
| 18 (round anterior) | `scripts/validate_review.py:345` — guarda `blockers and` | Decisão "nasce como WARN" | guarda removida | ✅ Morto |
| 22 (round anterior) | `scripts/validate_review.py:501` — filtro de cerca | Critério 3 | `if not mask[index]` removido | ✅ Morto |
| N1 | `scripts/validate_review.py:302` — título começa com "decisão do usuário" | Critério 4 | checagem do título removida | ✅ Morto |
| N2 | `scripts/validate_review.py:304` — saída antecipada para `Bloqueado` | Decisão "nasce como WARN" | ramo desligado | ✅ Morto |
| N3 | `scripts/validate_review.py:307` — aviso só antes do teto | Decisão "Teto de rounds: 3" | `<` → `<=` | ✅ Morto |
| N4 | `scripts/validate_review.py:308` — severidade do aviso | Decisão "nasce como WARN" | `warn` → `error` | ✅ Morto |
| N5 | `scripts/validate_review.py:312` — retorno da saída para `Bloqueado` | Critério 4 | `return False` → `True` | ➖ Equivalente: com `Bloqueado`, o retorno não tem efeito observável |
| S1 | `scripts/selftest.py:2676` — aceita tupla além de lista | — | `(list, tuple)` → `list` | ✅ Morto |
| S2 | `scripts/selftest.py:2676` — exige todos os trechos esperados | — | todos → algum (`any`) | ❌ Sobreviveu → R-01 |

---

## Notas ao processo

- O plano não tem PRD: os critérios de aceite e as decisões da seção 3 fizeram o papel de `RN`/`CA`
- O R-02 pode depender de decisão do usuário se a saída escolhida mexer no `trace.py`

---

## Round anterior

Comparação com `REVIEW-PLAN-004-T-06-2026-12-03.md`, commit revisado `36bd02a`. A numeração recomeçou neste relatório: os `R-XX` da coluna abaixo são do round anterior.

| Item anterior | Status | Comentário |
|---|---|---|
| R-01 (round anterior) — fixtures do rebaixamento | ✅ Resolvido | Casos de decisão parcial, aspas tipográficas e `Bloqueado` com decisão parcial matam os pontos 11, 3 e 10 |
| R-02 (round anterior) — guardas sem asserção | ✅ Resolvido | Casos de decisão sem `Bloqueante` e de commit só na cerca matam os pontos 18 e 22 |
| R-03 (round anterior) — `ERROR` em relatório `Bloqueado`; título por substring | ✅ Resolvido | `WARN` com `Bloqueado` antes do teto; título com `startswith`; resíduo no R-03 deste round |
| R-04 (round anterior) — opção "aceitar como Importante" circular | ✅ Resolvido | Passo 6, Passo 7 e opção 2 coerentes; a frase nova gerou o R-02 deste round |
| R-05 (round anterior) — divergência sobre repetir a mutação nos sobreviventes | ✅ Resolvido | Decisão do plano e descrição da T-06 atualizadas com a fala do usuário |
| R-06 (round anterior) — um erro só nas recusas | ✅ Resolvido, com ressalva | Fixtures esperam `1 error(s)`; depende da semântica do runner (R-01 deste round) |
| R-07 (round anterior) — placeholder "Busca" do template | ✅ Resolvido | Template fala em delta |

---

## Conclusão

Os dois `Bloqueante` do round 1 estão resolvidos e o delta não trouxe `Bloqueante` novo. R-01 e R-02 se corrigem na própria branch, sem novo round; R-03 é opcional.
