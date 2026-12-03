# Review: T-07 — `review_payload.py` monta o payload do verificador

> **Plano de referência:** `docs/plans/PLAN-004-agilidade-pipeline.md`
> **PRD de referência:** nenhum — plano sem PRD
> **Arquitetura de referência:** nenhuma (não existe `docs/architecture/` no repositório)
> **Reviewer:** Claude (skill `reviewer-leanwork` v1.0)
> **Data:** 2026-12-03
> **Round:** 3
> **Commit revisado:** ae4e9fc
> **Recomendação final:** ✅ Aprovado

---

## Sumário executivo

O commit `ae4e9fc` corrige os três findings do round 2 e mexe só em `scripts/selftest.py`. `scripts/review_payload.py` não muda desde `c978b45`. Entraram quatro casos novos: origem ausente em markdown e em JSON, commit revisado inexistente em markdown e ADR só em tabela em markdown. A expectativa `"0 warning(s)"` de `review_payload_blocos_markdown` passou a ser a linha final do script. No scratch, os três sobreviventes do round 2 (#43, #44 e #46) e a sonda da Sugestão R-03 morreram, cada um num caso novo ou fortalecido. O delta não traz código de produção, então não há ponto de decisão novo para enumerar. A suíte está verde, com 169 casos, e os 21 casos `review_payload_*` passam. Não há finding neste round.

**Findings por severidade:**

| Severidade | Quantidade |
|------------|------------|
| Bloqueante | 0 |
| Importante | 0 |
| Sugestão   | 0 |
| **Total**  | **0** |

**Cobertura da tarefa:**

| Item | Esperado | Entregue | Status |
|------|----------|----------|--------|
| Regras implementadas (RN) | nenhuma declarada | — | ➖ |
| Cenários validados (CA) | nenhum declarado | — | ➖ |
| Decisões base (ADR) | nenhuma declarada | — | ➖ |
| Critérios de aceite da tarefa | 3 | 3 provados, os três com asserção reproduzida abaixo | ✅ |
| Telas e estados (UI) | — | — | ➖ |
| Testes prometidos | 1 (integration com fixture de PRD, plano e git, "conferindo cada bloco do payload") | fixture entregue; blocos conferidos em JSON e em markdown, inclusive os dois diagnósticos novos | ✅ |

---

## Contexto da implementação

### Stack detectada

- Markdown (skills e comandos do Claude Code) + Python 3.8+ stdlib
- **Fonte:** cabeçalho do plano (campo `**Stack:**`), repetido no payload

### Padrões específicos aplicados (lidos do projeto)

> ⚠️ Padrões específicos da stack não estão documentados em `CLAUDE.md` (o repositório não tem `CLAUDE.md` na raiz nem nos diretórios do diff). Foi aplicado o piso de segurança (PII em log, segredo hardcoded), sem achados. Como critérios do projeto, valeram as decisões da seção 3 do plano: o contrato de saída de `scripts/_common.py` (0 aprovado, 1 erro de conteúdo, 2 erro de uso) e "toda checagem nova nos gates nasce como `WARN`".

### Escopo do diff

- **Arquivos modificados (tarefa inteira, `improvement/agilidade-pipeline...task/PLAN-004-T-07`):** 7, +1573 / -17
- **Delta deste round (`c978b45..ae4e9fc`):** 3 arquivos, +269 / -2. `scripts/selftest.py` (+46/-1), o plano (linha de bloqueio) e o relatório do round 2. `scripts/review_payload.py` não mudou
- **Commits:** 5 (`9ef0bad`, `3378530`, `c978b45`, `bf30c64`, `ae4e9fc`), todos com `check_commit: 0 error(s), 0 warning(s)`

---

## Findings detalhados

Nenhum finding neste round. Os quatro casos novos e a asserção trocada foram lidos com o litmus da asserção rasa. Também passaram pelo sensor (seção abaixo):

- `review_payload_origem_ausente_markdown` (`scripts/selftest.py:2881-2891`) pede exit 0, o texto "Texto não resolvido", o heading de `CA-01` e o de `ADR-01` depois do ID sem origem, o `WARN` de verificação pulada e `reject=["Traceback"]`. A implementação errada mais provável, que quebra no ID sem texto ou para de renderizar nele, falha em três dessas expectativas.
- `check_payload_missing_source` (`scripts/selftest.py:991-1001`) compara `(texto, recorte, origem)` com `(None, None, None)` para `RN-01` e `CA-01` e exige `recorte == "secao"` em `ADR-01`. A comparação é de igualdade, não de contenção.
- `review_payload_adr_so_em_tabela_markdown` (`scripts/selftest.py:2976-2983`) exige o heading, a nota e a linha da tabela contíguos, separados por `\n\n`. Isso prova a ordem, não só a presença.

### 🔴 Bloqueantes

Nenhum.

### 🟡 Importantes

Nenhum.

### 🟢 Sugestões

Nenhuma.

---

## Cobertura por critério de aceite da tarefa

A tarefa não declara `RN` nem `CA`. A matriz usa os três itens de `Critério de aceite (testável):`.

### Critério 1 — Segue o contrato de `_common.py` (0/1/2) e sai com 1 quando um ID declarado não existe na origem

- **Implementação:** `scripts/review_payload.py:360` (`check_references`), `:490-492` (ID sem texto renderizado como "não resolvido", sem quebrar), `:574-580` e `:590-608` (erros de uso, supressão do payload e exit)
- **Teste e asserção (exit 1):** `scripts/selftest.py:2849-2866`: exit `1`, `["T-01 (linha", "RN-02 nao existe em PRD-001-fixture.md", "1 error(s)"]`, `reject=["# Payload do"]`, mais a variante JSON com `['"nivel": "ERROR"', "ADR-07 nao existe"]` e `reject=['"tarefa"', '"ids"']`
- **Teste e asserção (exit 0 com origem ausente, novo):** `scripts/selftest.py:2881-2891`: exit `0`, `["### RN-01 (regra) — origem não encontrada", "Texto não resolvido: artefato de origem ausente, ID não verificado.", "### CA-01 (cenário) — origem não encontrada", "### ADR-01 (decisão) — `docs/architecture/proposta-arquitetural.md`", "WARN verificacao de RN pulada", "review_payload: 0 error(s)"]`, `reject=["Traceback"]`. `scripts/selftest.py:2892-2895` com `check_payload_missing_source` (`:994-999`): `(item.get("texto"), item.get("recorte"), item.get("origem")) != (None, None, None)` para `RN-01` e `CA-01`
- **Teste e asserção (exit 2):** casos `round_zero` (`"--round precisa ser 1 ou mais"`), `raiz_inexistente` (`"raiz nao encontrada"`, `scripts/selftest.py:2877-2880`), `base_inexistente`, `branch_inexistente`, `T-09 nao encontrada` e `nenhum relatorio do round 1`. O delta não tocou nesses casos.
- **Status:** ✅ coberto. O mutante #44 morreu em `review_payload_origem_ausente_markdown`

### Critério 2 — `/leanwork-review` usa a saída do script no lugar da montagem à mão

- **Implementação:** `commands/leanwork-review.md:59-76` (fora do delta, atendido por leitura no round 1); blocos em `scripts/review_payload.py:350-456` e `:465-552`
- **Teste e asserção dos blocos:** os do round 2, que o delta não tocou (igualdade exata em `payload_ids`, `endswith` da tarefa, diff com base que avança, lista exata de commits, `contexto == ["CLAUDE.md", "src/CLAUDE.md"]`, round anterior com relatório e delta). Os testes novos do delta são estes:
  - recorte por menção em markdown: `scripts/selftest.py:2976-2983`, `"### ADR-03 (decisão) — `docs/architecture/proposta-arquitetural.md`\n\nFora do formato esperado: segue a linha que cita o ID.\n\n| ADR-03 | fila de saída |"`, `reject=["Texto não resolvido"]`
  - delta não calculado em markdown: `scripts/selftest.py:2967-2975`, `["- **Commit revisado nele:** `deadbee`", "Delta não calculado: o commit `deadbee` não existe no git.", "WARN commit revisado deadbee nao encontrado no git"]`, `reject=["(delta vazio)"]`
  - sem `WARN` de stack quando `--stack` vem: `scripts/selftest.py:2924`, `"review_payload: 0 error(s), 0 warning(s)"`
- **Status:** ✅ coberto. #43, #46 e a sonda de R-03 morreram

### Critério 3 — O payload não traz nada da conversa de implementação

- **Teste e asserção:** `PAYLOAD_REASONING in json.dumps(report, ensure_ascii=False)` em `check_payload` (`scripts/selftest.py:931`), e `reject=[..., PAYLOAD_REASONING, ...]` no markdown (`scripts/selftest.py:2926-2927`)
- **Status:** ✅ coberto (o delta não tocou)

---

## Sensor de discriminação

**Busca:** round 3. O sensor mutou de novo os três sobreviventes do round 2 (#43, #44 e #46) e a sonda da Sugestão R-03, para conferir os findings. O delta `c978b45..ae4e9fc` não muda código de produção (`scripts/review_payload.py` é idêntico nos dois commits), então não há ponto de decisão novo para enumerar. Não houve nova busca ampla. A coluna RN/CA cita o critério de aceite que conta como `RN`/`CA` (`discrimination-sensor.md`, passo 3).
**Risco:** padrão (nenhuma `RN` declarada em `Implementa:`; o plano não tem proposta arquitetural). Ferramenta da stack: não usada.
**Isolamento:** cópia em diretório temporário fora da árvore do projeto (`C:\Users\Michel\AppData\Local\Temp\claude\s\092033123623\scratchpad\sensor-T-07-r3`). A cópia saiu de `git archive ae4e9fc` com `scripts/`, `stacks/`, `templates/`, `skills/` e `commands/`. Não se usou `git worktree`. Baseline verde no scratch: `selftest: 0 error(s), 0 warning(s) in 169 caso(s)`, e os 21 casos `review_payload_*` verdes. As mutações foram aplicadas uma de cada vez sobre `review_payload.py`, restauradas a partir de `review_payload.py.orig` e rodadas contra o filtro do módulo (`selftest.run_case` nos 21 casos). Depois da última mutação, o `cmp` com o `.orig` confirmou a restauração. O scratch foi descartado. O `git status --porcelain` final ficou idêntico ao baseline (`?? .claude/`, `?? compare/`).
**Resultado:** 4 pontos enumerados: 4 mortos, 0 sobreviventes, 0 cobertos por outro ponto.

| # | Ponto (arquivo:linha) | RN/CA | Mutação aplicada | Morto? |
|---|---|---|---|---|
| 43 | `scripts/review_payload.py:494` — nota "Fora do formato esperado" no markdown | — | linha trocada por `pass` | ✅ Morto (`review_payload_adr_so_em_tabela_markdown`) |
| 44 | `scripts/review_payload.py:492` — `continue` do ID sem texto | Critério 1 | `continue` removido | ✅ Morto (`review_payload_origem_ausente_markdown`) |
| 46 | `scripts/review_payload.py:545-547` — "Delta não calculado" no markdown | — | bloco trocado por `pass` | ✅ Morto (`review_payload_round2_commit_inexistente_markdown`) |
| 47 | `scripts/review_payload.py:451` — `WARN` de stack só sem `--stack` (sonda de R-03 do round 2) | Critério 2 | `if not args.stack:` → `if True:` | ✅ Morto (`review_payload_blocos_markdown`) |

*A numeração #43, #44 e #46 vem dos rounds anteriores, com as linhas em `ae4e9fc`, iguais às de `c978b45`. A sonda de R-03 ficou fora da enumeração no round 2 e entra aqui como #47. Cada mutante foi morto por exatamente um caso, o que foi criado ou fortalecido para ele. Isso confirma que a correção fortaleceu a asserção que faltava e não alterou o resto da suíte.*

---

## Exemplos próprios

Omitida: a tarefa não declara `RN-XX` em `Implementa:`.

---

## Verificação da Decisão Arquitetural

A tarefa não declara `ADR-XX`. Decisões do plano (seção 3) conferidas no delta:

- **Contrato de `_common.py` (0/1/2):** com o artefato de origem ausente, o script sai com 0 e emite `WARN`. Agora isso tem teste, `scripts/selftest.py:2881-2895`. Os exits 1 e 2 seguem como no round 2. ✅
- **Toda checagem nova nos gates nasce como `WARN`:** o delta não cria checagem nova. Os diagnósticos do round 2 continuam `WARN`, e os casos em markdown os conferem (`WARN verificacao de RN pulada`, `WARN commit revisado deadbee nao encontrado no git`). ✅

---

## Notas ao processo (não-findings)

- **Plano:** a T-07 está como `Bloqueado`, com `Bloqueio: R-01 (REVIEW-PLAN-004-T-07-2026-12-03-round2)` (`docs/plans/PLAN-004-agilidade-pipeline.md:250`). Com este round aprovado, o status passa a `Concluído` e a linha de bloqueio sai, na integração.
- **Padrão emergente:** segue documentada só no README a convenção de saída dos scripts: diagnósticos no stderr, payload no stdout e `--json` com `diagnosticos`. Os casos novos em markdown mostram que o selftest junta stdout e stderr (`scripts/selftest.py:3138-3146`). Por isso a expectativa de um `WARN` passa mesmo que ele não chegue ao payload que o verificador lê. Os casos deste round contornam isso conferindo também o texto do payload. O repositório não tem `CLAUDE.md`; considerar `/leanwork-sdd:context-leanwork raiz`.

---

## Round anterior

Comparação com `REVIEW-PLAN-004-T-07-2026-12-03-round2.md` (commit revisado `c978b45`). A numeração recomeçou neste relatório: os `R-XX` da coluna abaixo são do round anterior.

| Item anterior | Status | Comentário |
|---------------|--------|------------|
| R-01 (round anterior) — ID com artefato de origem ausente: o `continue` que evita renderizar `None` não tinha teste | ✅ Resolvido | `review_payload_origem_ausente_markdown` e `_json` (`scripts/selftest.py:2881-2895`) com `check_payload_missing_source` (`:991-1001`). O caso segue a sugestão do round 2: exit 0, o heading de `CA-01` depois do ID sem origem e `"texto": null`/`"recorte": null`. #44 morto |
| R-02 (round anterior) — Os textos novos do payload em markdown (recorte por menção e delta não calculado) não eram conferidos | ✅ Resolvido | `review_payload_round2_commit_inexistente_markdown` (`scripts/selftest.py:2967-2975`) e `review_payload_adr_so_em_tabela_markdown` (`:2976-2983`). #43 e #46 mortos |
| R-03 (round anterior) — `"0 warning(s)"` era satisfeito pela saída do `check_commit` | ✅ Resolvido | Expectativa trocada por `"review_payload: 0 error(s), 0 warning(s)"` (`scripts/selftest.py:2924`). A sonda `if True:` em `scripts/review_payload.py:451` morreu |

---

## Conclusão

A correção do round 2 é precisa. Cada finding ganhou o caso que faltava, em markdown e, no caso de R-01, também em JSON. As asserções conferem o texto que o verificador de fato lê, e não só os dados no stderr. Cada sobrevivente do round 2 morre num único caso, o que foi escrito para ele. O código de produção não mudou neste round, e a suíte está verde com 169 casos. Os três critérios de aceite da tarefa estão provados com asserção reproduzida.

**Próximos passos sugeridos:**

- Integrar a `task/PLAN-004-T-07` na base `improvement/agilidade-pipeline`, marcando a T-07 como `Concluído` e removendo a linha de bloqueio do plano
- Considerar documentar a convenção de saída dos scripts num `CLAUDE.md` (`/leanwork-sdd:context-leanwork raiz`)
