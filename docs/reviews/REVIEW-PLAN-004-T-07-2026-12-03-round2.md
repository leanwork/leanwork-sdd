# Review: T-07 — `review_payload.py` monta o payload do verificador

> **Plano de referência:** `docs/plans/PLAN-004-agilidade-pipeline.md`
> **PRD de referência:** nenhum — plano sem PRD
> **Arquitetura de referência:** nenhuma (não existe `docs/architecture/` no repositório)
> **Reviewer:** Claude (skill `reviewer-leanwork` v1.0)
> **Data:** 2026-12-03
> **Round:** 2
> **Commit revisado:** c978b45
> **Recomendação final:** ⛔ Bloqueado

---

## Sumário executivo

O commit `c978b45` corrige os sete findings do round 1. A fixture `build_payload_project` ganhou um PRD com regra citada antes da definição, sub-item, regra em tabela, dois cenários seguidos, um esquema com `Exemplos` e duas ADRs. Também ganhou um commit na base antes da branch, `T-010`, `T-99`, uma base que avança, `CLAUDE.md` dentro e fora do diff, `--stack`, relatórios dos rounds 1 e 2, um de outro plano e um no formato antigo. As asserções passaram a comparar igualdade e ausência, e não só contenção. Mutados de novo, os 23 sobreviventes do round 1 morreram todos. O código novo do delta resolve R-06 (o recorte cai para a linha da menção, com `WARN`) e R-07 (`WARN` e delta ausente quando o commit revisado não existe). Os dois têm teste em JSON. A suíte está verde, com 165 casos.

Bloqueia um ponto novo do delta. O `continue` que separa o ID sem texto (artefato de origem ausente) do resto da renderização pode ser removido sem que a suíte perceba, e sem ele o script quebra com `TypeError` e sai com 1 num caso que hoje sai com 0 e `WARN`. Nenhum caso exercita o caminho "artefato de origem ausente" com saída 0. Fica também como `Importante` que os dois textos novos do markdown (recorte fora do formato e delta não calculado) não têm conferência, porque os casos novos rodam só em `--json`.

**Findings por severidade:**

| Severidade | Quantidade |
|------------|------------|
| Bloqueante | 1 |
| Importante | 1 |
| Sugestão   | 1 |
| **Total**  | **3** |

**Cobertura da tarefa:**

| Item | Esperado | Entregue | Status |
|------|----------|----------|--------|
| Regras implementadas (RN) | nenhuma declarada | — | ➖ |
| Cenários validados (CA) | nenhum declarado | — | ➖ |
| Decisões base (ADR) | nenhuma declarada | — | ➖ |
| Critérios de aceite da tarefa | 3 | 1 provado (critério 3); 2 com o caminho do artefato de origem ausente sem teste | ⛔ ver R-01 |
| Telas e estados (UI) | — | — | ➖ |
| Testes prometidos | 1 (integration com fixture de PRD, plano e git, "conferindo cada bloco do payload") | fixture entregue e blocos conferidos; a renderização markdown dos dois diagnósticos novos não é conferida | ⚠️ ver R-02 |

---

## Contexto da implementação

### Stack detectada

- Markdown (skills e comandos do Claude Code) + Python 3.8+ stdlib
- **Fonte:** cabeçalho do plano (campo `**Stack:**`), repetido no payload

### Padrões específicos aplicados (lidos do projeto)

> ⚠️ Padrões específicos da stack não estão documentados em `CLAUDE.md` (o repositório não tem `CLAUDE.md` na raiz nem nos diretórios do diff). Foi aplicado o piso de segurança (PII em log, segredo hardcoded), sem achados. Como critérios do projeto, valeram as decisões da seção 3 do plano: o contrato de saída de `scripts/_common.py` (0 aprovado, 1 erro de conteúdo, 2 erro de uso) e "toda checagem nova nos gates nasce como `WARN`".

### Escopo do diff

- **Arquivos modificados (tarefa inteira):** 6 (`README.md`, `commands/leanwork-review.md`, `docs/plans/PLAN-004-agilidade-pipeline.md`, `docs/reviews/REVIEW-PLAN-004-T-07-2026-12-03.md`, `scripts/review_payload.py`, `scripts/selftest.py`), +1306 / -17
- **Delta deste round (`9ef0bad..c978b45`):** 4 arquivos, +658 / -192. O código está em `scripts/review_payload.py` (+52) e `scripts/selftest.py` (+535/-…). O plano mudou só o status e a linha de bloqueio
- **Commits:** 3 (`9ef0bad`, `3378530`, `c978b45`), todos com `check_commit: 0 error(s), 0 warning(s)`

---

## Findings detalhados

### 🔴 Bloqueantes

#### R-01 — ID com artefato de origem ausente: o `continue` que evita renderizar `None` não tem teste

- **Eixo:** 4. Cobertura de teste
- **Referência cruzada:** Critério de aceite 1 (contrato 0/1/2) e critério 2 (item 2 do payload, texto de cada ID resolvido na origem)
- **Evidência:** `scripts/review_payload.py:490-492` (`if item["texto"] is None: out += ["Texto não resolvido: ..."]; continue`). O único caso sem a origem completa é `scripts/selftest.py:2838-2844`, que espera exit 1 por ID inexistente e não chega a renderizar. `review_payload_sem_git_avisa` (`scripts/selftest.py:2868-2872`) usa `traceable` com PRD, arquitetura e SPEC-UI presentes
- **Descrição:** o delta trocou o `elif` por `if ... continue` para inserir a nota de recorte por menção. Sem o `continue`, a implementação errada mais provável dessa reestruturação, a suíte continua verde (sensor #44). A sonda no scratch rodou com `traceable_setup(build_traceable_plan(), prd=None)` e sem git:
  - código atual: exit **0**, `### RN-01 (regra) — origem não encontrada`, "Texto não resolvido: artefato de origem ausente, ID não verificado." e `WARN verificacao de RN pulada: artefato de origem nao encontrado`
  - mutante #44: exit **1** com `TypeError: expected string or bytes-like object, got 'NoneType'`, sem payload

  O caminho é real. `check_references` dá `WARN`, e não `ERROR`, quando o artefato de origem não existe (projeto sem PRD, trilha rápida sem proposta), e o contrato promete exit 0 com o payload. Um traceback que sai com 1 se lê como "ID declarado inexistente", que é o significado do exit 1 no contrato.
- **Por quê é Bloqueante:** o ponto realiza os critérios 1 e 2. Numa tarefa sem `RN`/`CA`, o critério conta como `RN`/`CA`, e mutante sobrevivente nele é `Bloqueante` (regra pinada 3; `discrimination-sensor.md`, passo 7).
- **Sugestão de correção:** um caso com a origem ausente (por exemplo `traceable_setup(build_traceable_plan(), prd=None)`), sem git e em markdown. Ele deve esperar exit 0, "Texto não resolvido: artefato de origem ausente", o `WARN` de verificação pulada e o heading `### CA-01 (cenário) — origem não encontrada`, que prova que o ID seguinte também é renderizado. Vale a variante em `--json`, conferindo `"texto": null` e `"recorte": null`.

### 🟡 Importantes

#### R-02 — Os textos novos do payload em markdown (recorte por menção e delta não calculado) não são conferidos

- **Eixo:** 4. Cobertura de teste
- **Referência cruzada:** — (texto que nenhum critério fixa; correção de R-06 e R-07 do round 1)
- **Evidência:** `scripts/review_payload.py:493-494` ("Fora do formato esperado: segue a linha que cita o ID.") e `scripts/review_payload.py:545-547` ("Delta não calculado: o commit `{}` não existe no git."). Os casos que exercitam esses caminhos rodam só em `--json`: `review_payload_adr_so_em_tabela` (`scripts/selftest.py:2948-2951`, com `check_payload_mention` em `:1002-1015`) e `review_payload_round2_commit_inexistente` (`scripts/selftest.py:2933-2938`, com `check_payload_stale_commit` em `:981-988`)
- **Descrição:** as duas linhas podem ser removidas e a suíte continua verde (sensor #43 e #46). O verificador lê o payload em markdown, e os `WARN` vão para o stderr, que o orquestrador vê mas o sub-agente não recebe. Sem a nota, o verificador recebe `| ADR-03 | fila de saída |` como se fosse o texto da decisão, ou um "Commit revisado nele: `deadbee`" sem delta e sem explicação.
- **Por quê é Importante:** o sobrevivente está em texto que nenhum critério fixa, e a linha do sensor leva `—`. Os dados que sustentam o texto (`recorte`, `delta_stat: null`, `WARN`) estão provados no JSON.
- **Sugestão de correção:** rodar os dois casos também em markdown (sem `--json`), esperando "Fora do formato esperado" e "Delta não calculado: o commit `deadbee`".

### 🟢 Sugestões

#### R-03 — `"0 warning(s)"` em `review_payload_blocos_markdown` é satisfeito pela saída do `check_commit`

- **Eixo:** 4. Cobertura de teste
- **Evidência:** `scripts/selftest.py:2896` (`"0 warning(s)"`), com a saída de `run_case` juntando stdout e stderr (`scripts/selftest.py:3092-3102`)
- **Descrição:** a expectativa parece provar que, com `--stack`, nenhum `WARN` é emitido. Só que o próprio payload traz "check_commit: 0 error(s), 0 warning(s) in …" no bloco de trailers, e isso basta para satisfazê-la. A sonda trocou `if not args.stack:` por `if True:` (`scripts/review_payload.py:451`), e a suíte ficou verde. O ponto é anterior ao delta e não entrou na enumeração do sensor; a asserção nova é que é rasa.
- **Sugestão de correção:** esperar a linha final do script, `"review_payload: 0 error(s), 0 warning(s)"`, ou pôr `"WARN stack nao informada"` em `reject`.

---

## Cobertura por critério de aceite da tarefa

A tarefa não declara `RN` nem `CA`. A matriz usa os três itens de `Critério de aceite (testável):`.

### Critério 1 — Segue o contrato de `_common.py` (0/1/2) e sai com 1 quando um ID declarado não existe na origem

- **Implementação:** `scripts/review_payload.py:360` (`check_references`), `:590-608` (supressão do payload e exit), `:574-580` e `:354-416` (erros de uso)
- **Teste e asserção (exit 1):** `scripts/selftest.py:2841-2844`: `1`, `["T-01 (linha", "RN-02 nao existe em PRD-001-fixture.md", "1 error(s)"]`, `reject=["# Payload do"]`. `scripts/selftest.py:2851-2853`: `1`, `['"nivel": "ERROR"', "ADR-07 nao existe"]`, `reject=['"tarefa"', '"ids"']`
- **Teste e asserção (exit 2):** `scripts/selftest.py:2860-2861` (`"--round precisa ser 1 ou mais"`, `reject=["# Payload do"]`); `:2864-2866` (`"raiz nao encontrada"`); `:2907` (`"base nao encontrada no git: nao-existe"`); `:2912-2913` (`"branch nao encontrada no git: task/nao-existe"`); `:2856-2857` (`"T-09 nao encontrada"`); `:2941` (`"nenhum relatorio do round 1"`)
- **Status:** ⚠️ parcialmente coberto. Os exits 1 e 2 estão provados (#3, #6, #8 e #11 agora mortos). O exit 0 com `WARN` quando o artefato de origem está ausente não tem teste, e o mutante que transforma esse caso em traceback com exit 1 sobrevive → R-01

### Critério 2 — `/leanwork-review` usa a saída do script no lugar da montagem à mão

- **Implementação:** `commands/leanwork-review.md:59-76` (fora do delta, atendido por leitura no round 1); blocos em `scripts/review_payload.py:350-456` e `:465-552`
- **Teste e asserção dos blocos:**
  - texto por ID: `scripts/selftest.py:918-927`, `if got != expected`, sobre `PAYLOAD_EXPECTED` (`:806`), com igualdade exata para `RN-01` (com sub-item), `RN-03` (tabela), `CA-01`, `CA-03` (com `Exemplos`) e `ADR-01`
  - tarefa na íntegra: `:934-935`, `not text.endswith("- *Unit:* módulo 1 rejeita entrada vazia") or "#### T-02" in text`; `:1006`, a mesma conferência para T-02
  - diff: `:941`, `"src/saque.py" not in stat or "base_nova.py" in stat or "anterior.py" in stat`
  - commits: `:944-948`, lista exata, `"T-99 citada no trailer nao existe no plano"` e `commit_revisado != report["commits"][-1]["hash"]` (`:950`)
  - contexto: `:953`, `report["contexto"] != ["CLAUDE.md", "src/CLAUDE.md"]`
  - round anterior: `:968-973`, arquivo exato, conteúdo e delta com o arquivo esperado e sem o antigo
  - markdown: `:2877-2899`, com stack, `Risco derivado de: RN-01, RN-03.`, `reject` de `"a busca ampla já foi feita"`, `"Fonte: comitê de risco"` e `"ADR-02"`; e `:2923-2925`
- **Status:** ⚠️ quase todo coberto (19 sobreviventes do round 1 agora mortos). Falta o caminho de ID sem texto (R-01) e a renderização markdown dos diagnósticos novos (R-02)

### Critério 3 — O payload não traz nada da conversa de implementação

- **Teste e asserção:** `scripts/selftest.py:931`, `if PAYLOAD_REASONING in json.dumps(report, ensure_ascii=False)`; `:2899`, `reject=[..., PAYLOAD_REASONING, ...]` no markdown; `:944-945`, lista exata de assuntos
- **Status:** ✅ coberto (intocado pelo delta, reforçado no markdown)

---

## Sensor de discriminação

**Busca:** round 2. Os 23 sobreviventes do round 1, mutados de novo para conferir os findings, e os pontos de decisão novos do delta `9ef0bad..c978b45` em `scripts/review_payload.py`. Não houve nova busca ampla. A coluna RN/CA cita o critério de aceite que conta como `RN`/`CA` (`discrimination-sensor.md`, passo 3).
**Risco:** padrão (nenhuma `RN` declarada em `Implementa:`; o plano não tem proposta arquitetural). Ferramenta da stack: não usada.
**Isolamento:** cópia em diretório temporário, fora da árvore do projeto (`C:\Users\Michel\AppData\Local\Temp\claude\s\092033123623\scratchpad\sensor-T-07-r2`). A cópia saiu de `git archive c978b45` com `scripts/`, `stacks/`, `templates/`, `skills/` e `commands/`. Não se usou `git worktree`. Baseline verde no scratch: `selftest: 0 error(s), 0 warning(s) in 165 caso(s)`, e 17 casos `review_payload_*` verdes. As mutações foram aplicadas uma de cada vez sobre `review_payload.py`, restaurado a partir de `review_payload.py.orig` e rodado contra o filtro do módulo (`selftest.run_case` nos 17 casos). `git status --porcelain` final idêntico ao baseline (`?? .claude/`, `?? compare/`); scratch descartado.
**Resultado:** 31 pontos enumerados: 27 mortos, 3 sobreviventes, 1 equivalente, 0 cobertos por outro ponto.

| # | Ponto (arquivo:linha) | RN/CA | Mutação aplicada | Morto? |
|---|---|---|---|---|
| 3 | `scripts/review_payload.py:594-595` — JSON sem payload quando há erro | Critério 1 | `result.update(report)` sempre | ✅ Morto (`ids_inexistentes_recusa_json`) |
| 6 | `scripts/review_payload.py:576-577` — guarda `--round < 1` | Critério 1 | guarda removida | ✅ Morto (`round_zero`) |
| 8 | `scripts/review_payload.py:579-580` — raiz inexistente | Critério 1 | guarda removida | ✅ Morto (`raiz_inexistente`) |
| 11 | `scripts/review_payload.py:411-416` — branch/base inexistente | Critério 1 | checagem `ref_exists` removida | ✅ Morto (`base_inexistente`, `branch_inexistente`) |
| 15 | `scripts/review_payload.py:255` — fronteira `T-01`/`T-010` | Critério 2 | lookahead `(?!\d)` removido | ✅ Morto (`json_sem_conversa`) |
| 16 | `scripts/review_payload.py:253-254` — faixa `base..branch` | Critério 2 | `git log branch` | ✅ Morto (`json_sem_conversa`) |
| 18 | `scripts/review_payload.py:264` — tarefas conhecidas do plano | Critério 2 | `known` → `None` | ✅ Morto (`blocos_markdown`, `json_sem_conversa`) |
| 19 | `scripts/review_payload.py:77-78` — fim do bloco da tarefa | Critério 2 | `end - 1` | ✅ Morto (`adr_so_em_tabela`) |
| 20 | `scripts/review_payload.py:94-96` — definição antes da menção | Critério 2 | só a primeira menção (`start = None`) | ✅ Morto (3 casos) |
| 21 | `scripts/review_payload.py:102-108` — continuações da regra | Critério 2 | para na primeira linha | ✅ Morto (3 casos) |
| 22 | `scripts/review_payload.py:100-101` — regra em linha de tabela | Critério 2 | ramo removido | ✅ Morto (3 casos) |
| 23 | `scripts/review_payload.py:124-127` — fim do cenário | Critério 2 | quebra por indentação removida | ✅ Morto (`json_sem_conversa`, `implementador`) |
| 24 | `scripts/review_payload.py:124-126` — `Exemplos` do esquema | Critério 2 | exceção removida | ✅ Morto (`json_sem_conversa`, `implementador`) |
| 25 | `scripts/review_payload.py:148` — fim da seção de ADR | Critério 2 | `<= level` → `< level` | ✅ Morto (3 casos) |
| 28 | `scripts/review_payload.py:417` — diff de três pontos | Critério 2 | `...` → `..` | ✅ Morto (`blocos_markdown`, `json_sem_conversa`) |
| 29 | `scripts/review_payload.py:420-421` — commit revisado da branch | Critério 2 | `log -1 base` | ✅ Morto (3 casos) |
| 30 | `scripts/review_payload.py:447` — `CLAUDE.md` a ler | Critério 2 | `contexto = []` | ✅ Morto (`blocos_markdown`, `json_sem_conversa`) |
| 33 | `scripts/review_payload.py:304` — relatório do round N-1 | Critério 2 | filtro de round removido | ✅ Morto (`round3_escolhe_round2_do_plano`) |
| 34 | `scripts/review_payload.py:306-309` — relatório do mesmo plano | Critério 2 | filtro de plano removido (`if True`) | ✅ Morto (`round3_escolhe_round2_do_plano`) |
| 35 | `scripts/review_payload.py:332` — instrução do sensor por round | Critério 2 | `== 1` → `>= 1` | ✅ Morto (`round2_markdown`) |
| 36 | `scripts/review_payload.py:449` — risco pelas `RN` de `Implementa:` | Critério 2 | `rn_ids = []` | ✅ Morto (`blocos_markdown`, `round2_markdown`) |
| 37 | `scripts/review_payload.py:521-522` — stack e fonte | Critério 2 | linha removida | ✅ Morto (`blocos_markdown`) |
| 38 | `scripts/review_payload.py:548` — relatório anterior no markdown | Critério 2 | bloco removido | ✅ Morto (`round2_markdown`) |
| 39 | `scripts/review_payload.py:185-186` — recorte por menção quando não há seção (novo) | Critério 2 | segundo extrator devolve `None` | ✅ Morto (`adr_so_em_tabela`) |
| 40 | `scripts/review_payload.py:192-193` — seção tem precedência sobre menção (novo) | Critério 2 | `break` externo removido | ✅ Morto (3 casos) |
| 41 | `scripts/review_payload.py:194-198` — `WARN` do recorte por menção (novo) | Critério 2 | condição `False` | ✅ Morto (`adr_so_em_tabela`) |
| 42 | `scripts/review_payload.py:194` — `kind != "RN"` (novo) | Critério 2 | conjunção removida | ➖ Equivalente: para `RN` o primeiro extrator já é `extract_rn`, então o `recorte` nunca é `"mencao"` |
| 43 | `scripts/review_payload.py:493-494` — nota "Fora do formato esperado" no markdown (novo) | — | linha removida | ❌ Sobreviveu → R-02 |
| 44 | `scripts/review_payload.py:492` — `continue` do ID sem texto (novo) | Critério 1 | `continue` removido | ❌ Sobreviveu → R-01 |
| 45 | `scripts/review_payload.py:426-436` — delta `None` não vira `""` (novo) | Critério 2 | `run_git(...) or ""` | ✅ Morto (`round2_commit_inexistente`) |
| 46 | `scripts/review_payload.py:545-547` — "Delta não calculado" no markdown (novo) | — | bloco removido | ❌ Sobreviveu → R-02 |

*Numeração dos pontos antigos mantida do round 1, com as linhas atualizadas para `c978b45`; os pontos novos seguem do #39. Fora da enumeração, uma sonda do litmus sobre a asserção nova `"0 warning(s)"` (`if not args.stack:` → `if True:`, `scripts/review_payload.py:451`) sobreviveu e gerou a Sugestão R-03. Os sobreviventes apontam para a asserção que falta, não para a mutação.*

---

## Exemplos próprios

Omitida: a tarefa não declara `RN-XX` em `Implementa:`. A sonda com o PRD ausente está registrada como evidência em R-01.

---

## Verificação da Decisão Arquitetural

A tarefa não declara `ADR-XX`. Decisões do plano (seção 3) conferidas no delta:

- **Contrato de `_common.py` (0/1/2):** os caminhos de uso novos saem com 2 e têm teste. O caminho de artefato de origem ausente sai com 0 no código atual, mas sem teste que o proteja (R-01). ✅ Na implementação
- **Toda checagem nova nos gates nasce como `WARN`:** os dois diagnósticos novos (recorte por menção e commit revisado inexistente) são `WARN` (`scripts/review_payload.py:195` e `:430`). ✅

---

## Notas ao processo (não-findings)

- **Plano:** a T-07 está como `Bloqueado` com `Bloqueio: R-01 … R-05 (REVIEW-PLAN-004-T-07-2026-12-03)`. Depois deste round, a linha precisa apontar os findings deste relatório.
- **Padrão emergente:** a convenção de saída dos scripts (diagnósticos no stderr, payload no stdout, `--json` com `diagnosticos`) segue documentada só no README. Os findings R-02 e R-03 nascem dela, porque o que vai ao stderr não chega ao verificador. O repositório não tem `CLAUDE.md`; considerar `/leanwork-sdd:context-leanwork raiz`.

---

## Round anterior

Comparação com `REVIEW-PLAN-004-T-07-2026-12-03.md` (commit revisado `9ef0bad`). A numeração recomeçou neste relatório: os `R-XX` da coluna abaixo são do round anterior e não têm relação com os de mesmo número deste round.

| Item anterior | Status | Comentário |
|---------------|--------|------------|
| R-01 (round anterior) — Caminhos de erro de uso sem teste (`--round 0`, raiz, branch/base, JSON com erro) | ✅ Resolvido | Casos `round_zero`, `raiz_inexistente`, `base_inexistente`, `branch_inexistente` e `reject=['"tarefa"', '"ids"']` (`scripts/selftest.py:2853-2913`); #3, #6, #8 e #11 mortos |
| R-02 (round anterior) — Extração com um ID de cada classe, sem fronteira verificada | ✅ Resolvido | `PAYLOAD_PRD`/`PAYLOAD_ARCHITECTURE` enriquecidos e igualdade exata em `payload_ids` (`scripts/selftest.py:918-927`); #20 a #25 mortos |
| R-03 (round anterior) — Seleção dos commits: `T-010`, `base..branch`, tarefas conhecidas | ✅ Resolvido | Commit na base, `T-010` e `T-99` na fixture; lista exata e diagnóstico conferidos (`scripts/selftest.py:944-948`); #15, #16 e #18 mortos |
| R-04 (round anterior) — Tarefa na íntegra, diff e commit revisado não discriminavam | ✅ Resolvido | `endswith` da última linha (`:935`, `:1006`), base que avança (`:941`), commit revisado contra o último da branch (`:950`); #19, #28 e #29 mortos |
| R-05 (round anterior) — Blocos de contexto, stack, round anterior e sensor sem conferência | ✅ Resolvido | `CLAUDE.md` dentro e fora do diff, `--stack`, rounds 2 e 3 com relatórios concorrentes, round 2 em markdown, `Risco derivado de: RN-01, RN-03.`; #30 e #33 a #38 mortos |
| R-06 (round anterior) — ID fora do formato saía como "artefato de origem ausente" | ✅ Resolvido | Recorte cai para a linha da menção com `WARN` (`scripts/review_payload.py:185-198`), provado por `check_payload_mention` (`scripts/selftest.py:1008-1014`). A nota no markdown ficou sem teste → R-02 |
| R-07 (round anterior) — "(delta vazio)" com commit revisado inexistente | ✅ Resolvido | `WARN` e `delta_stat` ausente (`scripts/review_payload.py:426-436`), provados por `check_payload_stale_commit` (`scripts/selftest.py:984-987`). O texto no markdown ficou sem teste → R-02 |

---

## Conclusão

A correção do round 1 é sólida: a fixture passou a representar um PRD real, as asserções comparam igualdade e ausência, e os 23 sobreviventes morreram. O código do delta resolve R-06 e R-07 do jeito proposto, com `WARN`. O que bloqueia é pequeno e localizado. A reestruturação do `render_markdown` deixou o caminho "artefato de origem ausente", que já existia, dependente de um `continue` que nenhum teste exercita, e sem ele o script quebra com exit 1 num cenário que o contrato manda sair com 0.

**Próximos passos sugeridos:**

- Endereçar R-01 na `task/PLAN-004-T-07` com um caso de origem ausente (markdown e JSON) e pedir o round 3, que mutará de novo o #44
- Corrigir R-02 na mesma branch, rodando os casos `adr_so_em_tabela` e `round2_commit_inexistente` também em markdown
- Considerar R-03 (trocar `"0 warning(s)"` pela linha final do script)
