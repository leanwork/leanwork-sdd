# Review: T-05 — Severidade calibrada e `Importante` sem novo round

> **Plano de referência:** `docs/plans/PLAN-004-agilidade-pipeline.md`
> **PRD de referência:** nenhum — plano derivado do uso real da 2.2.0 no `lean-app-observability`
> **Arquitetura de referência:** nenhuma
> **Reviewer:** Claude (skill `reviewer-leanwork`), sub-agente de contexto limpo
> **Data:** 2026-12-03
> **Round:** 2
> **Recomendação final:** ⚠️ Aprovado com ressalvas

---

## Sumário executivo

A correção fecha os seis findings do round 1. O selftest agora prova os quatro lados do ajuste do gate: linha `—` aceita `Bloqueante` e `Importante`, linha `—` recusa `Sugestão`, e célula vazia ou hífen continua exigindo `Bloqueante`. O parser ganhou casos para o cabeçalho com espaços e para a linha curta. Todos os sobreviventes do round 1 morreram, e os pontos novos da correção também. Fica um `Importante` de coerência do método: a cláusula nova para tarefa sem `RN`/`CA` não conta a decisão do plano, que é justamente o que fixa o comportamento do gate nesta tarefa.

**Findings por severidade:**

| Severidade | Quantidade |
|------------|------------|
| Bloqueante | 0 |
| Importante | 1 |
| Sugestão   | 2 |
| **Total**  | **3** |

**Stack:** Markdown e Python 3.8+ stdlib; fonte: campo `**Stack:**` do plano. Não há `CLAUDE.md`, só o piso de segurança, que não foi violado.

**Escopo:** diff `improvement/agilidade-pipeline...task/PLAN-004-T-05`: 9 arquivos, +308/−17, 3 commits (`0dea05f`, `9f1a5d3`, `5958978`); delta desde o round 1, `0dea05f..5958978`. `check_commit.py` deu 0 erros e 0 avisos nos três, todos com `Refs: T-05`. Nenhuma porta de mão única declarada nem aberta.

**Gates rodados nesta review:** `selftest.py` com 0 erros em 132 casos; `validate_plan.py` do PLAN-004 com 0; `validate_review.py` com 0 sobre os dois relatórios existentes em `docs/reviews/`; `claude plugin validate .` passou.

---

## Findings detalhados

### 🟡 Importantes

#### R-01 — A cláusula "tarefa sem RN/CA" não conta a decisão do plano, que é o que fixa o gate desta própria tarefa

- **Eixo:** 3. Aderência ao spec (coerência interna do método)
- **Referência cruzada:** R-04 (REVIEW-PLAN-004-T-05-2026-12-03); decisão "Ajustar o gate" (`docs/plans/PLAN-004-agilidade-pipeline.md:71`)
- **Evidência:** `skills/reviewer-leanwork/SKILL.md:17` ("Em tarefa sem `RN`/`CA`, o critério de aceite ou a `ADR-XX` que a coluna do sensor cita conta como `RN`/`CA`") e `skills/reviewer-leanwork/references/discrimination-sensor.md:69`
- **Descrição:** em plano sem PRD, o comportamento costuma ser fixado por uma decisão da seção 3, não por critério de aceite nem ADR. É o caso da T-05: os critérios falam do markdown, a tarefa não tem `Decisões base:`, e quem fixa o `validate_review.py` é a decisão "Ajustar o gate". Seguida à risca, a regra manda registrar com `—` os pontos do gate, e um sobrevivente neles seria só `Importante`; o round 1 fez o contrário e tirou dessa decisão o `Bloqueante` do seu R-01.
- **Sugestão de correção:** nas duas passagens, "o critério de aceite, a `ADR-XX` ou a decisão do plano (seção 3) que a coluna do sensor cita conta como `RN`/`CA`", e a decisão na lista de fontes da enumeração.

### 🟢 Sugestões

#### R-02 — Nenhum caso distingue a comparação exata `== NO_RULE` de pertinência por substring

- **Eixo:** 4. Cobertura de teste
- **Evidência:** `scripts/validate_review.py:412` (`cells[rule_index] == NO_RULE`); os casos de `scripts/selftest.py:1859` usam as células `—`, `RN-01`, vazia e `-`
- **Descrição:** com `NO_RULE in cells[rule_index]`, a suíte fica verde, e uma célula `RN-01 — guarda` rebaixaria o sobrevivente para `Importante`. Sonda extra num ponto já fechado pelo mutante morto #1; registrada pelo litmus, não pela regra 3.
- **Sugestão de correção:** caso `review_sensor_regra_com_travessao_exige_bloqueante`: célula `RN-01 — guarda` apontando para `Importante`, exit 1.

#### R-03 — A decisão "Ajustar o gate" ainda fala em "dois casos"

- **Eixo:** 1. Aderência ao plano
- **Evidência:** `docs/plans/PLAN-004-agilidade-pipeline.md:71`, contra os oito casos de `docs/plans/PLAN-004-agilidade-pipeline.md:219`
- **Descrição:** a contagem ficou presa à primeira versão.
- **Sugestão de correção:** "vem com casos no `selftest.py` (ver Testes a escrever da T-05)".

---

## Critérios de aceite

| Critério | Evidência | Status |
|---|---|---|
| A regra pinada 3 restringe o `Bloqueante` automático a `RN`/`CA` da tarefa e ao piso de segurança | `skills/reviewer-leanwork/SKILL.md:17`, coerente com `skills/reviewer-leanwork/SKILL.md:165`, `skills/reviewer-leanwork/references/discrimination-sensor.md:67` e `skills/reviewer-leanwork/references/review-template.md:170` | ✅ Atendido (lacuna em R-01) |
| `review-checklist.md` traz a lista do que desce para `Importante` | `skills/reviewer-leanwork/references/review-checklist.md:139`, subseção própria com quatro itens e a regra do `—`/`Piso` | ✅ Atendido |
| `/leanwork-review`, Passo 7, integra com `Importante` corrigido sem novo round | `commands/leanwork-review.md:125`; `commands/leanwork-review.md:116` remete ao Passo 7 | ✅ Atendido |

- **Testes prometidos:** os 8 casos de `docs/plans/PLAN-004-agilidade-pipeline.md:219` existem em `scripts/selftest.py` (linhas 1859 a 1922) e passam; cada um matou ao menos um mutante
- **"`Bloqueante` continua levando a `Bloqueado`":** coberto por `review_sensor_sem_regra_aceita_bloqueante`, cujo fixture troca também a recomendação para `⛔ Bloqueado` e exige exit 0

---

## Sensor de discriminação

**Busca:** round 2 — sobreviventes do round anterior (pontos 4, 7, 10, 11, 13 e 14) e pontos novos da correção em `scripts/validate_review.py`
**Risco:** padrão — ferramenta da stack: não há
**Isolamento:** git worktree destacado em `5958978`, cópia intacta `validate_review.py.orig` restaurada a cada mutação; `git status --porcelain` final idêntico ao baseline
**Resultado:** 8 pontos — 6 mortos, 0 sobreviventes, 1 coberto por outro ponto, 1 removido pela correção

| # | Ponto (arquivo:linha) | RN/CA | Mutação aplicada | Morto? |
|---|---|---|---|---|
| 1 | `scripts/validate_review.py:412` — valores aceitos como "sem regra" (ponto 4 do round 1) | — | `== NO_RULE` trocado pelo conjunto antigo | ✅ Morto |
| 2 | `scripts/validate_review.py:402` — normalização de espaço no cabeçalho (ponto 7 do round 1) | — | `.replace(" ", "")` removido | ✅ Morto |
| 3 | `scripts/validate_review.py:412` — guarda `rule_index < len(cells)` (ponto 10 do round 1) | — | guarda removida | ✅ Morto |
| 4 | `.lower()` da célula (ponto 11 do round 1) | — | não aplicável: a correção trocou a pertinência por comparação exata | ➖ Removido pela correção |
| 5 | `scripts/validate_review.py:413` — linha `—` aceita `Bloqueante` ou `Importante` (ponto 13 do round 1) | Decisão "Ajustar o gate" | `blockers \| importants` trocado por `importants` | ✅ Morto |
| 6 | `scripts/validate_review.py:414` — texto `kind` da mensagem (ponto 14 do round 1) | — | `"Bloqueante nem Importante"` trocado por `"Bloqueante"` | ✅ Morto |
| 7 | `scripts/validate_review.py:103` — constante `NO_RULE` (nova) | Decisão "Ajustar o gate" | `"—"` trocado por `"-"` | ✅ Morto |
| 8 | `scripts/validate_review.py:412` — comparação exata `== NO_RULE` (nova) | Decisão "Ajustar o gate" | — | ➖ Coberto por #1 |

*A sonda extra de substring no ponto 8 sobreviveu e está em R-02, como `Sugestão` pelo litmus. O markdown e os helpers de teste do `selftest.py` ficam fora do sensor.*

---

## Notas ao processo

- O `5958978` voltou a T-05 de `Bloqueado` para `Concluído` e retirou o campo `Bloqueio:` antes do round 2; nenhum comando documenta quem limpa o `Bloqueio:` nem quando
- Seguem as notas do round 1 fora desta tarefa: `README.md`/`CHANGELOG.md` (T-13); `allowed-tools` do `/leanwork-review` não cobrem a edição de código do Passo 7; `Importante` corrigido sem novo round não passa por verificação independente

---

## Round anterior

Comparação com `REVIEW-PLAN-004-T-05-2026-12-03.md`. A numeração recomeçou neste relatório: os `R-XX` da coluna abaixo são do round anterior.

| Item anterior | Status | Comentário |
|---------------|--------|------------|
| R-01 (round 1) — selftest não provava que linha `—` aceita `Bloqueante` | ✅ Resolvido | Caso `review_sensor_sem_regra_aceita_bloqueante`; o mutante `accepted = importants` morre (sensor #5) |
| R-02 (round 1) — `NO_RULE` largo demais, célula vazia fail-open | ✅ Resolvido | `NO_RULE = "—"` com `==`; casos de célula vazia e hífen; resta a sonda de substring, R-02 deste round |
| R-03 (round 1) — parser sem teste | ✅ Resolvido | Casos de cabeçalho com espaços, linha curta e `Sugestão`; mutantes #2, #3 e #6 morrem |
| R-04 (round 1) — enumeração sem linha `—`, célula do piso, tarefa sem RN/CA | ✅ Resolvido, com lacuna | Pontos de interface com `—`, piso com `Piso`; lacuna da decisão do plano em R-01 deste round |
| R-05 (round 1) — bloco partindo a lista do checklist | ✅ Resolvido | Subseção própria depois de "Sinais de problema" |
| R-06 (round 1) — Testes a escrever contradizia o diff | ✅ Resolvido | O plano lista os 8 casos; a contagem antiga sobrou na decisão, R-03 deste round |

---

## Conclusão

A calibragem da severidade está coerente na regra pinada, no checklist, no protocolo do sensor, no template e no Passo 7, e o ajuste do gate é afrouxamento provado por teste nos dois sentidos. R-01 se corrige na branch antes da integração, sem novo round.
