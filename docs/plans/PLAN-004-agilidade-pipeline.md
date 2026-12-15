# Plano de Execução: Review que converge e execução contínua

**PRD de referência:** nenhum — plano derivado do uso real da 2.2.0 no `lean-app-observability` e da análise do fluxo 2.3.0 (ver seção 3)
**Cliente/Produto:** Leanwork — plugin `leanwork-sdd` (o próprio repositório)
**Stack:** Markdown (skills e comandos do Claude Code) + Python 3.8+ stdlib (scripts de validação)
**Autor:** Michel Banagouro
**Data:** 2026-12-03
**Status:** Em execução
**Aprovado:** 2026-12-03 — usuário: "aprovado"

---

## 1. Resumo executivo *(obrigatória)*

No primeiro projeto real (`lean-app-observability`, 2.2.0, 37 tarefas em dois planos), arquitetura, PRD, protótipo e plano fluíram rápido, e a entrevista com o modelo perguntando e refinando foi o ponto alto. O gargalo é a review: 90 relatórios para 37 tarefas (2,4 rounds por tarefa), 27 tarefas bloqueadas no round 1, 11 com três rounds ou mais, uma com oito. Na T-07 do PLAN-002, a implementação levou cerca de 15 minutos e a review, duas horas.

O problema não é o rigor, é a **convergência**. Dos 70 `Bloqueante`, quase todos são do eixo 4 (mutante sobrevivente ou fronteira sem teste), e cada round encontra um **alvo novo**: corrigidos os achados do round 1, o round 2 amostra outras mutações e acha outra fronteira (na T-07: 169.254/16, limite de 500, IPv6 `::`, link da sidebar, um por round). A review acha bug real (cookie de CA-07 que expira no navegador, consulta KQL sem campos, timeout infinito no Telegram); ela só não termina.

O plano ataca a convergência: fronteiras declaradas antes de implementar, round 1 exaustivo, severidade calibrada, round seguinte só sobre o delta e teto de rounds. Depois, execução contínua com contexto limpo por tarefa e review mais barata de montar e de ler. A entrevista e o planejamento não mudam.

## 2. Estratégia de entrega *(obrigatória)*

**Modelo de entrega:** incremental por fase, na branch `improvement/agilidade-pipeline`, aberta a partir de `improvement/comparativo-tlc-spec-driven-v4` porque a 2.3.0 ainda não está na `main`. Cada fase deixa o plugin consistente e com `selftest.py` verde. A Fase 1 é validada no `lean-app-observability` antes da Fase 2 começar. Release única ao final; o número sai em T-13.

**Critério geral de "pronto":**

- `python scripts/selftest.py` sai com 0, cobrindo cada gate ou script alterado
- `python scripts/validate_plan.py docs/plans/PLAN-004-agilidade-pipeline.md` sai com 0
- `claude plugin validate .` passa
- Nenhum plano, PRD ou relatório existente passa a falhar nos gates
- No piloto, rounds por tarefa e tempo de review medidos por `review_stats.py` (T-01) abaixo da linha de base, sem queda de bug real encontrado

**Fora de escopo:** entrevistas e planejamento (architect, PRD, protótipo, planner — exceto a declaração de fronteiras em T-03), por decisão do usuário a partir do uso real; plano em ondas, spec embutida e mapa de dependências por script, que a análise da 2.3.0 propôs e o uso real não pediu; prova executável por `CA-XX` (NOTA-001).

## 3. Premissas e decisões *(obrigatória se houver)*

> ✅ **Linha de base (T-01, 2026-12-03):** `python scripts/review_stats.py --root C:/Projetos/Azure/leanwork/lean-app-observability`, sobre a branch `task/PLAN-002-T-18` do piloto (2.2.0):
>
> | Grupo | Tarefas | Relatórios | Rounds/tarefa | Round 1 bloqueado | 3+ rounds | Máx. | Bloqueante | Importante | Sugestão |
> |---|---|---|---|---|---|---|---|---|---|
> | PLAN-001 (sem plano no nome) | 20 | 45 | 2,25 | 15 | 4 | 5 | 29 | 24 | 67 |
> | PLAN-002 | 18 | 46 | 2,56 | 13 | 7 | 8 | 61 | 18 | 64 |
> | Total | 38 | 91 | 2,39 | 28 | 11 | 8 | 90 | 42 | 131 |
>
> `Bloqueante` por eixo principal: eixo 4, 86; eixo 3, 2; eixo 1, 2. Tempo por integração (39 merges `Integra T-XX`), mediana: implementação 15 min, review 28 min. O total (3.336 e 1.641 min) inclui noites e fins de semana e não serve de comparação. Maiores reviews: PLAN-001 T-14, 224 min; PLAN-001 T-16, 173; PLAN-002 T-13, 134; PLAN-002 T-07, 118.
>
> A contagem manual que abria esta seção (90 relatórios, 37 tarefas, 27 bloqueadas, 70 `Bloqueante`) ficou abaixo do script por dois motivos, conferidos arquivo a arquivo: o piloto ganhou a review da T-18 do PLAN-002 entre as duas medições, e a contagem manual só lia a severidade pela seção `### Bloqueantes`, perdendo os relatórios compactos que a põem no título (`#### R-01 — Bloqueante — ...`), como os da T-07 e da T-08 do PLAN-002.

> ✅ **Ponto de validação da Fase 1 (2026-12-05):** `python scripts/review_stats.py --root C:/Projetos/Azure/leanwork/lean-app-observability` na `main` do piloto (merge `5c22c67`). A Fase 1 entrou na T-03 do PLAN-003: o campo do commit revisado aparece a partir do round 1 dela. A T-01 e a T-02 do PLAN-003 rodaram com a 2.2.0. O script agrupa por plano, então o recorte T-03 a T-09 foi feito à mão sobre a saída dele:
>
> | Grupo | Tarefas | Rounds/tarefa | Round 1 bloqueado | 3+ rounds | Máx. | Bloqueante (round 1 / depois) | Mediana review |
> |---|---|---|---|---|---|---|---|
> | Linha de base (2.2.0) | 38 | 2,39 | 28 (74%) | 11 (29%) | 8 | 90 | 28 min |
> | Fase 1 (PLAN-003 T-03 a T-09) | 7 | 2,29 | 6 (86%) | 3 (43%) | 3 | 35 / 4 | 48 min |
>
> Rounds por tarefa: T-03 3, T-04 2, T-05 2, T-06 2, T-07 3, T-08 1, T-09 3. Review por tarefa: 101, 42, 49, 39, 48, 15 e 146 min (relógio, com pausas).
> - **Convergência:** nenhuma tarefa passou do round 3, e os `Bloqueante` dos rounds 2 e 3 vieram de correções do round anterior: sessão expirada na T-03, avisos do dashboard vazio na T-07 e cor por faixa na T-09, que levou duas tentativas. Não houve alvo novo fora do delta.
> - **Bug real no round 1:** além das lacunas de teste, o round 1 achou defeitos de comportamento. T-03, editar o status esperado reescrevia a faixa passada. T-04, uma consulta por alvo dentro de laço (EF-01). T-05, o Web App sumia com leituras divergentes. T-06, o botão cobria o selo "Em manutenção". T-07, o Atualizar ficava preso sem resposta. T-08, indicador cortado a 360 px. T-09, cor errada com limiar baixo e consultas pesadas.
> - **Tempo:** a mediana de review subiu de 28 para 48 min. O round 1 bloqueia quase sempre, e 42 dos 44 `Bloqueante` do PLAN-003 são do eixo 4: a calibração da T-05 rebaixou pouco.
> - **Ressalvas:** amostra de 7 tarefas, todas de front e com interface; tempo de relógio; a T-03 tem 1.212 min de implementação porque atravessou a noite.
> - **Decisão (usuário, 2026-12-05: "sim"):** a Fase 2 começa. O critério da Fase 1 (menos rounds, sem queda de bug real no round 1) foi atendido; o critério geral de tempo de review abaixo da linha de base não foi, e fica para a medição da T-13.

> ✅ **Fato medido (2026-12-03):** a T-07 do PLAN-002 teve o commit da implementação às 19:07 e a integração às 21:05, depois de oito rounds; na T-10, um round do sensor rodou 9 mutações sobre uma suíte de 409 testes .NET e 165 de front.

> ✅ **Fato medido (2026-12-03):** o piloto nomeia os relatórios do PLAN-002 com o plano no nome (`REVIEW-PLAN-002-T-XX-...`) para desambiguar `T-XX`, que recomeça a cada plano. A convenção do plugin (`REVIEW_NAME` em `_common.py`) não aceita esse formato: `status.py` e `trace.py` ignoram os 46 relatórios do PLAN-002. O `review_stats.py` aceita os dois formatos; a correção dos outros scripts fica para decisão do usuário.

> ⚠️ **Premissa:** o piloto rodou a 2.2.0. A autoverificação de teste da 2.3.0 (Passo 6 do execute) pode já reduzir parte dos bloqueios; T-01 registra isso para que o ganho da 2.3.0 não seja creditado a este plano.

> ⚠️ **Premissa:** a cópia de `tlc-spec-driven` em `C:\Projetos\Github\agent-skills` (atualizada até 2026-12-01) é idêntica à de `compare/tlc-spec-driven/`, a mesma usada no PLAN-003. O que pesa aqui é uma decisão dela que o PLAN-003 não adotou: o commit `b9caf0c` tirou a mutação e passou o verificador a julgar, por leitura, se cada teste falharia com a afirmação falsa; o verificador roda uma vez por feature, e há no máximo dois rounds, depois dos quais o que falta vai ao usuário. Este plano adota a ideia do teto, com três rounds, e mantém o sensor (seção de decisões).

> ✅ **Fato verificado (T-02, 2026-12-03)** em [code.claude.com/docs/en/sub-agents](https://code.claude.com/docs/en/sub-agents), lida por um agente de busca web; o que vem marcado como resumo não foi conferido palavra por palavra:
> - **(b) O que volta ao orquestrador — confirmado, textual:** "the subagent does that work in its own context and returns only the summary" e "Each subagent runs in its own context window". A transcrição do sub-agente (leituras, comandos, saídas de teste) não entra no contexto principal e não é afetada pela compactação dele. É a premissa que sustenta o modo contínuo.
> - **(c) Pergunta ao usuário — não pode, textual:** `AskUserQuestion` é removido do sub-agente "even when listed in the `tools` field". Prompts de permissão chegam ao usuário: no primeiro plano, "Permission prompts are passed through to you"; em segundo plano, aparecem na sessão principal com o nome do sub-agente. Logo, decisão de produto volta como `Precisa de decisão` e o orquestrador pergunta, como T-09 já previa.
> - **(a) Aninhamento — permitido até três níveis (resumo):** o limite muda por `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`, e com `1` o aninhamento some. O desenho não depende dele: o orquestrador despacha implementador e verificador, os dois a partir do contexto principal.
> - **Consequência para T-09 e T-10:** o que o sub-agente devolve entra inteiro no contexto principal. Hoje o verificador devolve os findings completos e o orquestrador escreve o relatório. Para o principal ficar enxuto, o verificador passa a gravar o relatório em `docs/reviews/` e devolver só veredicto, contagem por severidade e caminho; o implementador devolve só o retorno curto. Sub-agente despachado pelo principal começa em segundo plano por padrão (resumo); o execute o despacha em primeiro plano, porque o passo seguinte depende do retorno.
> - **Decisão (usuário, 2026-12-05: "aprovo"), no ponto de validação antes da T-09:** a documentação não contraria as premissas, e o desenho acima vale: o verificador grava o relatório em `docs/reviews/` e devolve só veredicto, contagem por severidade e caminho; o implementador devolve o retorno curto; os dois rodam em primeiro plano.

Decisões já tomadas (não reabrir sem passar pelo ponto de validação humana correspondente):

- **Decisão:** a entrevista e o planejamento ficam como estão. O usuário relatou que a iteração com o modelo perguntando e refinando foi o que funcionou melhor.
- **Decisão (usuário, 2026-12-03: "Mutação: manter"):** o sensor de discriminação por mutação fica. Muda quando ele procura (uma passada exaustiva no round 1 e, nos rounds seguintes, só no código novo do delta e nos sobreviventes do round anterior) e o que conta como `Bloqueante`. *(Ajuste do usuário, 2026-12-03, na review da T-06: "Repetir os sobreviventes" — quando a correção só fortalece o teste, o ponto não entra no delta, e repetir a mutação nele é o que confere o finding.)*
- **Decisão (usuário, 2026-12-03: "Teto de rounds: 3"):** a review tem no máximo três rounds por tarefa. O que o round 3 ainda bloquear vai ao usuário, que decide entre corrigir com um round extra pedido por ele, aceitar como `Importante` com o motivo registrado ou abrir tarefa nova. O pipeline não dispara round 4 sozinho.
- **Decisão (usuário, 2026-12-03: "fazer clear em cada rodada, a nao ser que a implementação e review executem em contextos limpos fazendo com que a principal fique enxuta"):** o modo contínuo só existe se implementador e verificador rodarem em contextos limpos e o contexto principal guardar só o resumo de cada tarefa. Sem essa garantia (T-02), não há modo contínuo: cada tarefa é uma rodada, com `/clear` entre elas, como hoje. Com a garantia, não há orçamento de N tarefas nem `/clear` obrigatório. O modo é opt-in: `/leanwork-execute T-XX` continua executando uma tarefa só.
- **Decisão (usuário, 2026-12-03: "Importante que o fluxo pause quando precisar de decisão humana"):** em qualquer modo, decisão que é do usuário pausa o fluxo e vira pergunta. O orquestrador nunca a toma no lugar dele, nem para não interromper o modo contínuo.
- **Decisão:** toda checagem nova nos gates nasce como `WARN`.
- **Decisão (usuário, 2026-12-03: "Ajustar o gate"):** a T-05 dizia que o `validate_review.py` não mudava, mas ele dava `ERROR` em todo sobrevivente que não apontasse para `Bloqueante`, o que reprovaria a regra nova. O gate passa a aceitar `Importante` quando a coluna RN/CA da linha do sensor traz `—`; com `RN`/`CA`, ou no formato antigo sem a coluna, continua exigindo `Bloqueante`. É afrouxamento, não checagem nova, e vem com casos no `selftest.py` (ver `Testes a escrever:` da T-05).

## 4. Mapa de dependências *(obrigatória se houver mais de 5 tarefas)*

```mermaid
graph TD
    T01[T-01 review_stats.py e linha de base] --> T03[T-03 fronteiras no plano e na autoverificação]
    T01 --> T04[T-04 round 1 exaustivo]
    T04 --> T05[T-05 severidade calibrada]
    T05 --> T06[T-06 rounds seguintes por delta e teto de 3]
    T01 --> T07[T-07 review_payload.py]
    T06 --> T08[T-08 relatório enxuto]
    T07 --> T08
    T02[T-02 conferir sub-agentes na doc] --> T09[T-09 implementador em sub-agente]
    T07 --> T09
    T09 --> T10[T-10 modo contínuo]
    T10 --> T11[T-11 menos confirmações]
    T03 --> T12[T-12 poda do ciclo]
    T08 --> T12
    T11 --> T12
    T12 --> T13[T-13 medição no piloto e release]
    T01 --> T14[T-14 convenção REVIEW-PLAN-XXX-T-XX nos scripts]
    T13 --> T15[T-15 limpar os planos e integrar na main]
    T14 --> T15
```

A Fase 2 só começa depois do ponto de validação da Fase 1 no piloto. `T-02` é gate de `T-09`: a premissa (b) foi confirmada na documentação (seção 3).

## 5. Fases *(obrigatória)*

### Fase 0 — Linha de base

**Objetivo da fase:** medir a review do piloto com um script que serve de novo no fim do plano.

**Critério de conclusão da fase:** `review_stats.py` existe, testado, e a linha de base está registrada neste plano.

---

#### T-01 — `review_stats.py` e linha de base do piloto

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** nenhuma
- **Portas de mão única:** nenhuma

**Descrição:**
Script novo, `scripts/review_stats.py`, relatório (não gate): lê `docs/reviews/` e o `git log` de um projeto e imprime, por plano e no total, rounds por tarefa, recomendação do round 1, findings por severidade e por eixo, e, com git, o intervalo entre o commit da implementação e o merge de integração de cada tarefa. Rodar no `lean-app-observability` e registrar a saída na seção 3 no lugar dos fatos medidos à mão. Separar no registro o que é anterior e o que é posterior à 2.3.0 quando o piloto passar a usá-la.

**Critério de aceite (testável):**
- A saída reproduz os números da seção 3 (90 relatórios, 37 tarefas, 27 bloqueadas no round 1, 70 `Bloqueante`)
- O script aceita relatório com e sem prefixo de plano no nome (`REVIEW-T-XX-...` e `REVIEW-PLAN-XXX-T-XX-...`)
- Sem git, as colunas de tempo somem com aviso
- Segue o contrato de `_common.py` (0/1/2) e tem `--json`

**Testes a escrever:**
- *Integration:* fixtures de relatórios nos dois formatos de nome, com rounds e severidades conhecidas, no `selftest.py`

---

#### T-02 — Conferir na documentação o comportamento de sub-agentes

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** nenhuma
- **Portas de mão única:** nenhuma

**Descrição:**
Conferir na documentação oficial do Claude Code as três premissas da seção 3: aninhamento de sub-agentes, o que volta ao contexto do orquestrador e interação com o usuário a partir do sub-agente. Registrar cada uma como fato verificado, com fonte e data. Se o aninhamento não for permitido, o desenho fica: o orquestrador despacha o implementador e, em seguida, o verificador, os dois a partir do contexto principal.

**Critério de aceite (testável):**
- As três premissas viram fato verificado com URL, ou ficam marcadas como não respondidas pela documentação, com o teste empírico que as respondeu
- Se a premissa (b) for falsa, T-09 está `Bloqueado` com o motivo em `**Bloqueio:**`

**Testes a escrever:**
- *Não aplicável* — conferência de documentação.

---

### Fase 1 — Review que converge

**Objetivo da fase:** a review acha o que acha hoje, de uma vez, e termina em no máximo três rounds.

**Critério de conclusão da fase:** as tarefas seguintes do piloto rodam com a Fase 1 e o `review_stats.py` mostra menos rounds por tarefa, sem queda de bug real encontrado no round 1.

---

#### T-03 — Fronteiras declaradas no plano e conferidas pelo autor

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** T-01
- **Portas de mão única:** nenhuma

**Descrição:**
A maior parte dos `Bloqueante` do piloto é fronteira de regra sem teste: 500 caracteres, 4096, 50 por lote, 7, 14 e 90 dias, 30 segundos, `>` contra `>=`. O planner passa a listar, em `Testes a escrever:`, cada fronteira das `RN-XX` da tarefa, com os dois lados (`limite 500: 500 aceita, 501 recusa`). O Passo 6 do `/leanwork-execute` ganha uma conferência: para cada fronteira listada, o autor troca a constante ou o operador e vê o teste quebrar, no mesmo scratch isolado do sensor. É o sensor do eixo 4 em miniatura, rodado por quem implementou e restrito ao que o plano declarou.

**Critério de aceite (testável):**
- `planner-leanwork` e `plan-template.md` pedem as fronteiras de cada `RN-XX` em `Testes a escrever:`
- `/leanwork-execute`, Passo 6, descreve a conferência de fronteira no scratch isolado, apontando para `discrimination-sensor.md`
- `validate_plan.py` dá `WARN` em tarefa com `Implementa:` e sem nenhuma fronteira em `Testes a escrever:`, e dispensa com `fronteiras: n/a — motivo`

**Testes a escrever:**
- *Integration:* fixtures de tarefa com fronteira, sem fronteira e com `n/a` no `selftest.py`

**Riscos / pontos de atenção:**
- Regra sem constante (comportamento qualitativo) não tem fronteira: o `n/a` precisa ser fácil de escrever, ou o aviso vira ruído

---

#### T-04 — Round 1 exaustivo

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** T-01
- **Portas de mão única:** nenhuma

**Descrição:**
Hoje o sensor amostra mutações, e cada round amostra outras. No round 1, o verificador passa a enumerar **todos** os pontos de decisão do código novo que realizam `RN-XX` ou `CA-XX` da tarefa (condição, operador, constante, ramo de erro, guarda) e roda uma mutação por ponto, com o filtro de testes do módulo. Todos os sobreviventes entram no relatório. O payload diz ao verificador que não haverá nova busca no round seguinte. Para conter o custo, o protocolo agrupa os mutantes por arquivo e para de mutar um ponto já coberto por mutante morto do mesmo tipo.

**Critério de aceite (testável):**
- `discrimination-sensor.md` descreve a enumeração dos pontos de decisão e a regra de parada por ponto
- O relatório lista os pontos enumerados e o resultado de cada um, não só os sobreviventes
- O payload de `/leanwork-review` informa que o round 1 é a única busca ampla

**Testes a escrever:**
- *Não aplicável* — protocolo em markdown; a verificação é o piloto no ponto de validação da Fase 1.

**Riscos / pontos de atenção:**
- Round 1 mais caro. O ganho esperado vem de não haver rounds 3 a 8; o `review_stats.py` mostra se o tempo total caiu

---

#### T-05 — Severidade calibrada e `Importante` sem novo round

- **Status:** Concluído
- **Complexidade:** Baixa
- **Depende de:** T-04
- **Portas de mão única:** nenhuma

**Descrição:**
"Mutante sobrevivente é `Bloqueante`" passa a valer para o comportamento das `RN-XX` e `CA-XX` da tarefa e para o piso de segurança. Sobrevivente em rótulo, texto, `aria-*`, ordenação visual ou constante que nenhuma `RN-XX` fixa é `Importante`. `Importante` se corrige na mesma branch antes da integração, com a suíte verde, sem novo round de review; o commit cita os `R-XX`. Regra pinada 3 do reviewer e o checklist de severidade mudam juntos.

**Critério de aceite (testável):**
- A regra pinada 3 de `reviewer-leanwork` restringe o `Bloqueante` automático a `RN`/`CA` da tarefa e ao piso de segurança
- `review-checklist.md` traz a lista do que desce para `Importante`
- `/leanwork-review`, Passo 7, integra com `Importante` corrigido sem novo round

**Testes a escrever:**
- *Integration:* casos do `validate_review.py` no `selftest.py`, pela decisão "Ajustar o gate" (seção 3): `review_sensor_sem_regra_aceita_importante`, `review_sensor_sem_regra_aceita_bloqueante`, `review_sensor_com_regra_exige_bloqueante`, `review_sensor_celula_vazia_exige_bloqueante`, `review_sensor_hifen_exige_bloqueante`, `review_sensor_cabecalho_com_espacos`, `review_sensor_linha_curta_sem_traceback`, `review_sensor_sem_regra_recusa_sugestao` e `review_sensor_regra_com_travessao_exige_bloqueante`. A regra em markdown se verifica no piloto. `Bloqueante` continua levando a `Bloqueado`.

---

#### T-06 — Rounds seguintes por delta e teto de três rounds

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** T-05
- **Portas de mão única:** nenhuma

**Descrição:**
Os rounds 2 e 3 conferem os findings do round anterior e o diff desde o commit revisado nele, que passa a constar no cabeçalho do relatório. O sensor roda nos pontos de decisão novos do delta e repete a mutação nos sobreviventes do round anterior, para conferir os findings. Não há nova busca ampla. Se o round 3 ainda tiver `Bloqueante`, o comando **pausa** e não dispara round 4: mostra os findings e pergunta ao usuário se corrige e pede um round extra, aceita como `Importante` com o motivo registrado no relatório, ou abre tarefa nova.

**Critério de aceite (testável):**
- O template do relatório tem o campo do commit revisado
- `/leanwork-review` descreve os rounds 2 e 3 sobre o delta, e a pausa para decisão do usuário depois do round 3
- `validate_review.py` aceita relatório sem o campo (formato anterior) e dá `WARN` em round 2+ sem ele
- `validate_review.py` aceita `Aprovado com ressalvas` num round 3+ com `Bloqueante` rebaixado, desde que o relatório registre a decisão do usuário com a fala dele

**Testes a escrever:**
- *Integration:* fixtures de round 2 com e sem o campo, e de round 3 com rebaixamento registrado e não registrado, no `selftest.py`

---

#### T-07 — `review_payload.py` monta o payload do verificador

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** T-01
- **Portas de mão única:** nenhuma

**Descrição:**
Hoje o orquestrador copia à mão a tarefa, o texto de cada ID declarado, o diff e a saída do `check_commit.py` de cada commit. `scripts/review_payload.py T-XX --plan <plano>` gera o payload em markdown: a tarefa na íntegra, o texto de cada `RN`/`CA`/`ADR`/`UI` resolvido na origem, o `git diff --stat` e a branch, o resultado do `check_commit.py` por commit e, com `--round N`, o relatório anterior e o commit revisado nele. Com `--implementador`, monta o payload de T-09.

**Critério de aceite (testável):**
- O script segue o contrato de `_common.py` (0/1/2) e sai com 1 quando um ID declarado não existe na origem
- `/leanwork-review` usa a saída do script no lugar da montagem à mão
- O payload não traz nada da conversa de implementação

**Testes a escrever:**
- *Integration:* fixture com PRD, plano e repositório git temporário, conferindo cada bloco do payload no `selftest.py`

---

#### T-08 — Relatório proporcional aos findings

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** T-06, T-07
- **Portas de mão única:** nenhuma

**Descrição:**
O piloto tem relatórios de 200 a 300 linhas, inclusive em round 2 aprovado sem finding. O template passa a: cabeçalho, veredicto, findings, uma matriz de cobertura (`CA-XX → arquivo:linha + asserção`), sensor (pontos enumerados e resultado), exemplos próprios e, quando houver, UI, ADR e round anterior. Saem a tabela de cobertura do sumário, as seções separadas por RN e por CA, o preâmbulo de stack e de padrões aplicados e a conclusão. `references/stack-detection.md` sai. Os rounds 2 e 3 têm template próprio, curto: findings anteriores, delta, sensor do delta, veredicto.

**Critério de aceite (testável):**
- `review-template.md` tem uma única matriz de cobertura e um template de round seguinte
- `stack-detection.md` não existe e nenhum arquivo o cita
- `validate_review.py` aceita o formato novo e o da 2.3.0, e reprova cobertura sem asserção nos dois

**Testes a escrever:**
- *Integration:* fixtures de relatório novo, antigo e de round 2, com e sem asserção, no `selftest.py`

---

### Fase 2 — Execução contínua com contexto limpo por tarefa

**Objetivo da fase:** executar várias tarefas seguidas sem `/clear` manual e sem acumular a implementação de cada uma no contexto principal.

**Critério de conclusão da fase:** `/leanwork-execute T-01..T-03` executa três tarefas do piloto, cada uma com implementador e verificador em contextos separados, e o contexto principal termina só com uma linha por tarefa.

---

#### T-09 — Implementador em sub-agente, com contrato de retorno

- **Status:** Concluído
- **Complexidade:** Alta
- **Depende de:** T-02, T-07
- **Portas de mão única:** nenhuma

**Descrição:**
O `/leanwork-execute` despacha a implementação (Passos 5 a 7) a um sub-agente novo, com o payload de `review_payload.py --implementador` e o `CLAUDE.md`. O contexto principal fica com localizar a tarefa, gates, branch, review e integração. O implementador devolve um retorno curto e fixo: `status` (`Concluído` | `Bloqueado` | `Precisa de decisão`), hash do commit, testes rodados e resultado e, quando não concluiu, a pergunta ou o motivo. Ele não pergunta direto ao usuário: devolve `Precisa de decisão`, e o orquestrador pergunta. As correções de findings da review seguem o mesmo caminho, num implementador novo que recebe os `R-XX`.

**Critério de aceite (testável):**
- `commands/leanwork-execute.md` descreve o payload e o contrato de retorno com os três valores de `status`
- O orquestrador decide pelo retorno e pelo veredicto, sem ler o código implementado
- Sem capacidade de sub-agente, o comando implementa inline e diz no chat que o contexto não foi isolado

**Testes a escrever:**
- *Não aplicável* — instrução em markdown; a verificação é a execução no piloto.

**Riscos / pontos de atenção:**
- O usuário perde a visão passo a passo da implementação. O retorno precisa trazer o suficiente para confiar sem abrir o diff

---

#### T-10 — Modo contínuo: intervalo e pausas para decisão humana

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** T-09
- **Portas de mão única:** nenhuma

**Descrição:**
Só se T-02 e T-09 confirmarem que implementador e verificador rodam em contextos limpos e que o contexto principal guarda apenas o retorno curto de cada um. Sem isso, esta tarefa fica `Bloqueado` e o fluxo continua como hoje: uma tarefa por rodada, `/clear` entre elas.

`/leanwork-execute T-03..T-07` ou `/leanwork-execute --continuo` executa as tarefas elegíveis em ordem, uma de cada vez, cada uma com implementador e verificador novos. O orquestrador guarda uma linha por tarefa (`T-XX — veredicto — rounds — relatório`), sem orçamento de N tarefas e sem `/clear` obrigatório. **Pausa e pergunta** sempre que a decisão for do usuário: `Bloqueante` depois do round 3 (T-06), `Precisa de decisão` do implementador, ponto de validação humana do plano, porta de mão única não declarada, conflito de merge e suíte vermelha na base. Pausa não é fim: respondida a pergunta, o modo contínuo segue de onde parou. A retomada em sessão nova não precisa de memória: `status.py` reconstrói o estado do plano e do git.

Para o contexto principal guardar só a linha por tarefa, o verificador grava o relatório em `docs/reviews/` e devolve só veredicto, contagem por severidade e caminho, como decidido no ponto de validação antes da T-09 (seção 3). O Passo 4 do execute passa a excetuar a retomada de review bloqueada, que continua `Bloqueado`, como a tabela de status do Passo 5 (T-09) espera. *(Acrescentado por decisão do usuário, 2026-12-05: "ok, acrescente".)*

**Critério de aceite (testável):**
- O comando aceita intervalo e `--continuo`, e sem eles executa uma tarefa só, como hoje
- As seis condições de pausa estão listadas no comando, com a regra de que o orquestrador nunca toma decisão do usuário para não interromper o modo
- O resumo por tarefa tem formato fixo de uma linha
- Depois da resposta do usuário numa pausa, o modo segue para a próxima tarefa elegível sem nova invocação
- `/leanwork-review` descreve o verificador gravando o relatório em `docs/reviews/` e devolvendo só veredicto, contagem por severidade e caminho; o orquestrador valida o arquivo pelo gate e não recebe os findings no retorno
- O Passo 4 de `/leanwork-execute` só marca `Em andamento` em branch nova; na retomada de review bloqueada, o `**Status:**` continua `Bloqueado`

**Testes a escrever:**
- *Não aplicável* — instrução em markdown.

---

#### T-11 — Menos confirmações por tarefa

- **Status:** Concluído
- **Complexidade:** Baixa
- **Depende de:** T-10
- **Portas de mão única:** permissão — `allowed-tools` de `/leanwork-execute` e `/leanwork-review` passam a incluir `git commit`; `allowed-tools` de `reviewer-leanwork` passa a incluir `Write(docs/reviews/**)`

**Descrição:**
O piloto tem dois a quatro commits por round (review, correções, conclusão), cada um com prompt de permissão. O commit numa branch `task/*` é local e se desfaz trivialmente: entra no `allowed-tools`. O `git merge` continua fora: é o ponto em que o usuário vê o veredicto antes de a tarefa entrar na base. Sai também a confirmação do Passo 6 da review antes de marcar `Bloqueado` no plano.

Desde a T-10, o verificador cria o relatório em `docs/reviews/`, e o `allowed-tools` de `skills/reviewer-leanwork/SKILL.md` só tem `Edit(docs/reviews/**)`: entra `Write(docs/reviews/**)`, restrito à mesma pasta. *(Acrescentado por decisão do usuário, 2026-12-05: "Pode fazer conforme recomendação"; origem: notas da `REVIEW-PLAN-004-T-10-2026-12-05`.)*

**Critério de aceite (testável):**
- `git commit` está no `allowed-tools` dos dois comandos e `git merge` não está
- `Write(docs/reviews/**)` está no `allowed-tools` de `reviewer-leanwork`, sem `Write` mais largo
- O texto que justificava manter `git commit` fora foi removido dos dois comandos
- O Passo 6 da review não pede confirmação para marcar `Bloqueado`

**Testes a escrever:**
- *Não aplicável* — frontmatter e instrução em markdown.

---

### Fase 3 — Poda e release

**Objetivo da fase:** o ciclo execute + review mais curto de ler, e o ganho medido no piloto.

**Critério de conclusão da fase:** `review_stats.py` refeito no piloto e release publicada.

---

#### T-12 — Poda do ciclo execute + review

- **Status:** Concluído
- **Complexidade:** Baixa
- **Depende de:** T-03, T-08, T-11
- **Portas de mão única:** nenhuma

**Descrição:**
Poda conservadora, só com dois cortes nos arquivos do ciclo (`leanwork-execute.md`, `leanwork-review.md`, `reviewer-leanwork/SKILL.md` e as `references/` dele):

1. O bloco de gate repetido ("hook… sem hook… sem execução… sombra de prefixo") fica por extenso no README e vira, nos outros arquivos, uma linha que aponta para lá
2. Sai a sobreposição entre o `SKILL.md` do reviewer e o `review-checklist.md`: cada trecho repetido fica num dos dois, e o outro aponta para ele

O resto do texto não é reescrito, e nenhuma regra muda: regras pinadas, contratos de retorno, tabelas de status, PARE, exceções, teto de rounds e pausas do modo contínuo ficam como estão. O corpo do commit lista cada trecho removido com o `arquivo:linha` que o mantém. Na review, o verificador aplica o `SKILL.md` e as `references/` do reviewer da base, não os da branch, porque a branch muda o próprio reviewer. As skills de entrevista e planejamento não entram, por decisão. *(Escopo reduzido por decisão do usuário, 2026-12-05: "Quero algo mais conservador". A versão anterior previa reescrever as instruções no imperativo, mover justificativas para o `REFERENCES.md` e uma meta de linhas abaixo das 1.299 da 2.3.0; saiu porque o `selftest.py` não detecta regra apagada de markdown.)*

**Critério de aceite (testável):**
- O bloco de gate aparece por extenso em um arquivo só, e os demais apontam para ele
- Cada trecho tirado do `SKILL.md` ou do `review-checklist.md` existe no outro, citado no corpo do commit com `arquivo:linha`
- Fora desses dois cortes, o diff não altera texto dos arquivos do ciclo
- As linhas do ciclo antes e depois ficam registradas no corpo do commit, sem meta
- `selftest.py` passa sem alteração de fixture motivada pela poda

**Riscos / pontos de atenção:**
- Juntar o bloco de gate pode perder uma variação local (por exemplo, o que fazer com exit diferente de zero em cada comando). Variação que é própria de um passo fica nele, fora da linha que aponta para o README

**Testes a escrever:**
- *Não aplicável* — instrução em markdown.

---

#### T-13 — Medição no piloto, documentação e release

- **Status:** Pendente
- **Complexidade:** Baixa
- **Depende de:** T-12
- **Portas de mão única:** nenhuma

**Descrição:**
Rodar `review_stats.py` no piloto sobre as tarefas executadas com o fluxo novo e registrar antes e depois no `CHANGELOG.md`: rounds por tarefa, bloqueio no round 1, tarefas com três rounds ou mais, tempo entre implementação e integração e bugs reais achados no round 1. Atualizar `README.md`, `REFERENCES.md` (crédito à ideia do teto de rounds do TLC e o que se manteve diferente: três rounds e o sensor), `site/index.html` e `plugin.json`. O README e o site ainda descrevem o contrato anterior à T-10, em que o contexto principal transcreve o veredicto. *(`site/index.html` acrescentado por decisão do usuário, 2026-12-05: "Pode fazer conforme recomendação"; origem: notas da `REVIEW-PLAN-004-T-10-2026-12-05`.)* Decidir o número da versão: 3.0.0 se alguma mudança quebrar artefato existente, 2.4.0 se não.

**Critério de aceite (testável):**
- `CHANGELOG.md` tem a tabela antes e depois, com a saída do `review_stats.py`
- `REFERENCES.md` credita a adaptação e registra a divergência sobre o sensor
- `README.md` e `site/index.html` descrevem o verificador gravando o relatório e o modo contínuo da T-10
- `claude plugin validate .` e `selftest.py` passam

**Testes a escrever:**
- *Não aplicável* — documentação e release.

---

### Fase 4 — Correções do piloto e integração

**Objetivo da fase:** corrigir o que o uso real expôs fora do desenho original e integrar na `main` com os planos limpos.

**Critério de conclusão da fase:** `status.py` e `trace.py` leem os relatórios com o plano no nome, e a branch está integrada na `main` com os planos limpos como o usuário definir.

---

#### T-14 — Convenção `REVIEW-PLAN-XXX-T-XX` nos scripts

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** T-01
- **Portas de mão única:** nenhuma

**Descrição:**
O piloto nomeia os relatórios com o plano (`REVIEW-PLAN-002-T-07-2026-12-01.md`) porque `T-XX` recomeça a cada plano, e o `status.py` e o `trace.py` ignoram esses relatórios por não casarem com `REVIEW_NAME` (seção 3). A convenção oficial passa a ser `REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD[-roundN].md`, com o formato antigo ainda aceito. `parse_review_name` devolve também o plano; `status.py` e `trace.py` associam o relatório ao plano pelo nome quando ele vem, e no formato antigo mantêm o comportamento atual. `/leanwork-review`, o reviewer, `id-conventions.md`, `folder-conventions.md` e `validate_review.py` passam a usar o nome novo. Executada antes da Fase 1, porque T-06 e T-08 mexem nos mesmos relatórios.

**Critério de aceite (testável):**
- `status.py` sobre o piloto não lista relatório em `reviews_fora_da_convencao`
- Com dois planos e a mesma `T-01`, cada relatório com o plano no nome conta só para o seu plano no `status.py` e no `trace.py`
- Relatório no formato antigo continua lido como hoje
- Comandos, skill e convenções citam o nome novo como padrão

**Testes a escrever:**
- *Integration:* fixtures com dois planos e `T-01` repetida, relatórios nos dois formatos, no `status.py` e no `trace.py` do `selftest.py`

---

#### T-15 — Limpar os planos e integrar na `main`

- **Status:** Pendente
- **Complexidade:** Baixa
- **Depende de:** T-13, T-14
- **Portas de mão única:** contrato público — integração na `main`, de onde o plugin é instalado

**Descrição:**
Pedido do usuário (2026-12-03): "ao final quando integrarmos na main quero que limpe os planos". Antes do merge, confirmar com o usuário o escopo da limpeza — tirar os planos de execução do repositório, ou só os dados do piloto deles — e aplicar. Depois, integrar a branch na `main` pelo fluxo de PR do repositório, com a tag da versão.

Antes do merge, a linha "Branch de integração" do `CLAUDE.md` da raiz volta a declarar `main`. *(Acrescentado por decisão do usuário, 2026-12-05: "Ok para os 2".)*

**Critério de aceite (testável):**
- O escopo da limpeza está confirmado pelo usuário, com a fala dele, antes de qualquer remoção
- A `main` não tem o que o usuário pediu para limpar
- O `CLAUDE.md` da raiz na `main` declara `main` como branch de integração
- `selftest.py` e `claude plugin validate .` passam na `main`

**Testes a escrever:**
- *Não aplicável* — limpeza de documentação e integração.

## 8. Pontos de validação humana *(obrigatória)*

- [x] Após **Fase 1** — rodar as próximas tarefas do piloto com a Fase 1 instalada, comparar pelo `review_stats.py` e decidir se a Fase 2 começa *(2026-12-05: Fase 2 aprovada; medição na seção 3)*
- [x] Antes de **T-09** — revisar o resultado de T-02; se a documentação contrariar as premissas, decidir o desenho do modo contínuo *(2026-12-05: premissas confirmadas; desenho aprovado na seção 3)*
- [ ] Antes de **T-13** — conferir no piloto que os bugs reais do round 1 continuam aparecendo com a severidade calibrada
- [ ] Antes de **T-15** — confirmar o escopo da limpeza dos planos e autorizar a integração na `main`

## 9. Questões em aberto *(opcional)*

- [x] Manter o sensor por mutação ou seguir o TLC — *responsável: Michel* — decidido em 2026-12-03: manter
- [x] Teto de dois rounds, ou três — *responsável: Michel* — decidido em 2026-12-03: três
- [x] Quando fazer `/clear` no modo contínuo — *responsável: Michel* — decidido em 2026-12-03: a cada rodada, salvo se implementação e review rodarem em contextos limpos com o principal enxuto
- [x] `site/index.html:258` ainda descreve o contrato anterior ("só transcreve o veredicto que volta") e não está em nenhuma tarefa — *responsável: Michel* — decidido em 2026-12-05 ("Pode fazer conforme recomendação"): entra na T-13, junto com `README.md`, `REFERENCES.md` e `CHANGELOG.md`. Origem: notas da `REVIEW-PLAN-004-T-10-2026-12-05`
- [x] `skills/reviewer-leanwork/SKILL.md` declara `allowed-tools: Edit(docs/reviews/**)`, mas desde a T-10 o verificador cria o relatório, o que pede `Write` — *responsável: Michel* — decidido em 2026-12-05 ("Pode fazer conforme recomendação"): entra na T-11, acrescentada à porta de mão única de permissão dela. Origem: notas da `REVIEW-PLAN-004-T-10-2026-12-05`
- [x] As branches `task/PLAN-004-T-XX` nascem de `improvement/agilidade-pipeline`, mas, sem `CLAUDE.md` na raiz, a convenção (`id-conventions.md`, "Branch de tarefa") apontaria para a `main` — *responsável: Michel* — decidido em 2026-12-05 ("Pode fazer conforme recomendação"): criar o `CLAUDE.md` da raiz via `context-leanwork`, declarando a branch de integração e a convenção de saída dos scripts sugerida nas reviews da T-07
