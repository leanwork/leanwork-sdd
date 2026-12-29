# Exemplos de Tarefas — Calibragem de Granularidade

Referência para calibrar como tarefas devem ser escritas no plano de execução. Mostra a faixa correta de granularidade (nem grande demais, nem fragmentada demais), o uso correto dos campos de rastreabilidade (`Implementa`, `Valida`, `Decisões base`) e padrões para diferentes tipos de tarefa.

Os exemplos abaixo usam pseudocódigo e nomes de camada genéricos — nenhum framework ou biblioteca específica. Para ver os mesmos seis exemplos com código real (.NET, EF Core, MediatR, xUnit, Serilog, LaunchDarkly), ver `${CLAUDE_PLUGIN_ROOT}/stacks/dotnet/task-examples.md`.

---

## Princípio de granularidade

Boa tarefa é uma **fatia que fecha um ou mais `CA-XX` ponta a ponta** e cabe num ciclo de `/leanwork-execute` + `/leanwork-review` com a suíte verde ao final — regra de `T-XX` em `templates/id-conventions.md`. Não há teto em horas: os sinais de tamanho são de comportamento.

O plano registra `Complexidade` qualitativa, nunca horas.

| Sinal de "está grande demais" | Resposta |
|-------------------------------|----------|
| Mais de um caminho feliz na mesma tarefa | Uma fatia por caminho |
| `Valida:` junta `CA-XX` de features distintas | Separar por feature |
| Mais de 5 critérios de aceite | Provavelmente 2 fatias disfarçadas |
| Descrição precisa de "e também", "além disso" | Sintoma claro de tarefa dupla |
| Não cabe num ciclo com a suíte verde ao final | Cortar por comportamento: caminho feliz primeiro, erro e borda depois |

| Sinal de "está pequena demais" | Resposta |
|--------------------------------|----------|
| Trivial sem critério de aceite real | Fundir com a tarefa anterior |
| Sem nenhum `CA-XX` e fora das três exceções horizontais | Parte da fatia vizinha — embutir nela |
| "Criar pasta X" | Embutir na tarefa de criação do arquivo |
| "Renomear variável Y" | Não é tarefa de plano, é refactoring inline |

---

## Exemplo 1 — Tarefa estrutural (Fase 1, fundação)

Tarefas estruturais geralmente **não preenchem `Implementa:` nem `Valida:`** porque não materializam regras de negócio diretamente — preparam terreno.

```markdown
#### T-01 — Criar entidade FlashSale e mapeamento de persistência

- **Status:** Pendente
- **Complexidade:** Baixa
- **Depende de:** nenhuma
- **Implementa:** —
- **Valida:** —
- **Decisões base:** ADR-001 *(estrutura modular monolith)*
- **Portas de mão única:** schema — tabela `FlashSale` com índice composto e constraint; a migration sai deste mapeamento

**Descrição:**
Criar a entidade `FlashSale` com propriedades: `id`, `produtoId`, `preco`, `estoque`,
`iniciaEm`, `terminaEm`, `status` (enum). Aggregate root com lista de `FlashSaleItem`
(itens vendidos). Mapeamento de persistência com índice composto em
`(produtoId, iniciaEm)` e constraint `terminaEm > iniciaEm`. Sem lógica de
comportamento ainda — apenas estrutura.

**Critério de aceite (testável):**
- [ ] Entidade compila e está mapeada corretamente (verificável via geração/dry-run de migration)
- [ ] Mapeamento aplica constraint e índice

**Testes a escrever:**
- *Não aplicável* — entidade e mapeamento pedem só o build no Padrão de testes; constraint e índice se conferem no dry-run da migration (critério de aceite). Não escrever "testes virão na T-04": teste não se adia.

**Riscos / pontos de atenção:**
- Padrão de nomenclatura do projeto usa algum sufixo específico para entidades? Verificar antes em `CLAUDE.md`.
```

---

## Exemplo 2 — Tarefa de lógica de negócio (Fase 2)

Tarefas de lógica de negócio **sempre preenchem `Implementa:`** (regras do PRD) e geralmente **preenchem `Valida:`** (cenários que ficam verdes).

```markdown
#### T-04 — Implementar handler de compra com lock pessimista de estoque

- **Status:** Pendente
- **Complexidade:** Alta
- **Depende de:** T-01, T-02 (migration), T-03 (interface do repositório)
- **Implementa:** RN-03, RN-05
- **Valida:** CA-04, CA-06
- **Decisões base:** ADR-002 *(lock pessimista para evitar overselling)*
- **Portas de mão única:** nenhuma

**Descrição:**
Handler que: (1) abre transação com isolamento serializável, (2) chama
`buscarPorIdComLock`, que lê a linha da oferta com lock pessimista de escrita
(bloqueio exclusivo até o commit), (3) valida `estoque > 0` e
`!clienteJaComprou(clienteId)`, (4) decrementa `estoque`, (5) cria
`FlashSaleItem` registrando a compra, (6) commit. Lança exceção de negócio
em violação de regra (estoque esgotado, limite por cliente); deixa exceções
técnicas subirem para o tratamento de erro global.

**Critério de aceite (testável):**
- [ ] CA-04 verde: compra atômica decrementa estoque e cria registro de venda
- [ ] CA-06 verde: 100 compras concorrentes em estoque=10 → exatamente 10 sucessos
- [ ] Exceções técnicas (timeout de banco, etc.) não são convertidas em exceção de negócio

**Testes a escrever:**
- *Unit:* CA-04 — compra de 1 unidade com estoque 10 deixa estoque 9 e 1 registro de venda — prova: `CA_04_compra_com_sucesso_decrementa_estoque`
- *Stress (execução concorrente):* CA-06 — 100 compras concorrentes com estoque 10 dão exatamente 10 sucessos e estoque final 0 — prova: `CA_06_100_compras_concorrentes_respeitam_estoque_atomico`
- *Unit:* `handler_lanca_excecao_de_negocio_quando_estoque_zero`,
  `handler_lanca_excecao_de_negocio_quando_cliente_ja_comprou`
- *Integration:* `compra_em_oferta_ativa_persiste_em_banco_real`

**Riscos / pontos de atenção:**
- Lock pessimista em produção tem custo de bloqueio — monitorar contenção de locks
  na primeira janela de Black Friday (entrar em T-12, observabilidade)
- Cuidado com timeout de transação — definir explicitamente isolamento serializável
  e timeout de comando na configuração de acesso a dados
- **Ponto de validação humana sugerido:** revisar implementação com tech lead
  antes de avançar para T-05 (endpoint). Lock pessimista é decisão de impacto
  operacional.
```

---

## Exemplo 3 — Tarefa de exposição (Fase 3)

Tarefas de controller/endpoint **preenchem `Valida:`** porque sua conclusão é o que faz o cenário Gherkin acontecer end-to-end.

```markdown
#### T-09 — Expor endpoint POST /api/flash-sales/{id}/comprar

- **Status:** Pendente
- **Complexidade:** Média
- **Depende de:** T-04 (handler), T-08 (validador)
- **Implementa:** —
- **Valida:** CA-04, CA-05, CA-06, CA-07 *(todos os cenários do funcional principal)*
- **Decisões base:** ADR-003 *(REST + pipeline de handlers como padrão de entrada)*
- **Portas de mão única:** contrato público — rota `POST /api/flash-sales/{id}/comprar` e o DTO de request

**Descrição:**
Endpoint REST que recebe `ComprarOfertaRequest`, monta o comando `ComprarOferta`
com `clienteId` extraído do token de autenticação, despacha para o handler e mapeia
resultado para HTTP: sucesso → 200 com `ComprarOfertaResponse`,
exceção de negócio → 422 com mensagem de negócio, demais exceções → 500
via tratamento de erro global.

**Critério de aceite (testável):**
- [ ] Compra autenticada bem-sucedida retorna 200 (CA-04)
- [ ] Compra com estoque zero retorna 422 com mensagem específica (CA-06)
- [ ] Compra fora da janela retorna 422 com mensagem específica (CA-07)
- [ ] Compra sem autenticação retorna 401

**Testes a escrever:**
- *Integration (com cliente HTTP de teste):*
  - CA-04 — compra autenticada com estoque devolve 200 e o corpo traz o pedido — prova: `CA_04_POST_comprar_retorna_200_quando_valido`
  - CA-05 — segunda compra do mesmo cliente devolve 422 com "Limite de 1 unidade por cliente" — prova: `CA_05_POST_comprar_retorna_422_no_limite_por_cliente`
  - CA-06 — compra com estoque 0 devolve 422 com "Produto esgotado nesta oferta" — prova: `CA_06_POST_comprar_retorna_422_quando_estoque_zero`
  - CA-07 — compra fora da janela devolve 422 com "Oferta encerrada" — prova: `CA_07_POST_comprar_retorna_422_fora_da_janela`
  - `POST_comprar_retorna_401_sem_autenticacao`

**Riscos / pontos de atenção:**
- Verificar se rate limiting do endpoint precisa ser mais restrito que o padrão
  (oferta relâmpago pode atrair bots)
- Conferir se o claim de identidade do token é o ID do cliente ou se precisa de mapeamento
```

---

## Exemplo 4 — Tarefa de qualidade transversal (Fase 5)

Tarefas de observabilidade, métricas, logging tipicamente **não preenchem `Implementa:` nem `Valida:`** — não materializam regra de negócio nem fecham cenário, mas são obrigatórias para produção.

```markdown
#### T-12 — Adicionar instrumentação de métricas e logging estruturado

- **Status:** Pendente
- **Complexidade:** Média
- **Depende de:** T-09 (endpoint pronto)
- **Implementa:** —
- **Valida:** —
- **Decisões base:** ADR-008 *(observabilidade via ferramenta de APM)*
- **Portas de mão única:** nenhuma

**Descrição:**
Adicionar: (1) log estruturado no handler com propriedades `flashSaleId`,
`clienteId`, `outcome` (success/sold_out/limit_exceeded); (2) métricas custom
na ferramenta de APM: `flash_sale_purchase_attempts`,
`flash_sale_purchase_outcomes` com tag `outcome`; (3) métrica custom de
`stock_remaining_at_purchase` para análise post-mortem.

**Critério de aceite (testável):**
- [ ] Cada tentativa de compra gera log estruturado com correlation id
- [ ] Métricas custom aparecem na ferramenta de APM em ambiente local
- [ ] PII (CPF, email) NÃO aparece nos logs

**Testes a escrever:**
- *Unit (com logger fake):* `handler_emite_log_com_outcome_correto_em_sucesso`,
  `handler_nao_emite_pii_em_log`

**Riscos / pontos de atenção:**
- Cuidado com cardinalidade de tags em métricas custom — `clienteId` como tag
  explode cardinalidade. Manter como propriedade de log, não tag de métrica.
```

---

## Exemplo 5 — Tarefa que materializa decisão arquitetural

Quando uma tarefa **existe especificamente para implementar uma decisão arquitetural**, `Decisões base:` carrega o ADR e `Implementa:` pode ficar vazio se nenhuma regra de negócio do PRD a justifica diretamente.

```markdown
#### T-15 — Configurar feature flag para "Ofertas Relâmpago"

- **Status:** Pendente
- **Complexidade:** Média
- **Depende de:** T-09 (endpoint pronto)
- **Implementa:** —
- **Valida:** —
- **Decisões base:** ADR-006 *(roll-out controlado via feature flag)*
- **Portas de mão única:** nenhuma — a própria flag é o mecanismo de reversão

**Descrição:**
Adicionar gate `FeatureFlag.FlashSales` no endpoint POST e no componente de UI.
Configurar flag no serviço de feature flag com targeting: `false` por padrão,
`true` para clientes do canary group `flash-sales-canary`. Documentar no
`CLAUDE.md` do projeto como ativar/desativar.

**Critério de aceite (testável):**
- [ ] Com flag OFF: endpoint retorna 404 e UI esconde seção
- [ ] Com flag ON: comportamento normal
- [ ] Targeting funciona para canary group

**Testes a escrever:**
- *Integration:* `endpoint_retorna_404_quando_feature_flag_off`,
  `endpoint_funciona_quando_feature_flag_on`

**Riscos / pontos de atenção:**
- Ponto de validação humana antes de ativar em produção: confirmar que a flag
  está em OFF no environment de produção antes do deploy
```

---

## Exemplo 6 — Fatia vertical por `CA-XX` (padrão)

É o formato padrão de tarefa do plano — ver `SKILL.md`, seção "Orientação da fatia". Os Exemplos 1-5 mostram como preencher os campos por tipo de trabalho; numa fatia vertical, esse trabalho aparece junto, dentro da mesma tarefa. Como tarefa isolada por camada, só nas três exceções horizontais: fundação, migrations e expandir → migrar → contrair.

A fatia atravessa as camadas de propósito, mas o comportamento coberto fica estreito (só o caminho feliz de um `CA-XX`) para caber num ciclo de execução + review com a suíte verde — o corte é por cenário, não por camada.

```markdown
#### T-01 — Fatia: comprar oferta relâmpago, caminho feliz

- **Status:** Pendente
- **Complexidade:** Alta
- **Depende de:** nenhuma
- **Implementa:** RN-03
- **Valida:** CA-04
- **Decisões base:** ADR-002 *(lock pessimista — adiado para a próxima fatia)*, ADR-003 *(REST + pipeline de handlers)*
- **Portas de mão única:** schema (tabela `FlashSale`) e contrato público (rota de compra)

**Descrição:**
Fatia mínima que atravessa as quatro camadas só para o caminho feliz: entidade
+ mapeamento, handler que decrementa estoque sem lock pessimista ainda
(lock e concorrência são CA-06, ficam para a próxima fatia), e endpoint que
expõe o handler. Sem tratamento de erro além do óbvio (estoque zero). O
objetivo é ter algo demonstrável e verificável ponta a ponta o quanto antes —
não cobrir a funcionalidade inteira nesta tarefa.

**Critério de aceite (testável):**
- [ ] CA-04 verde: `POST /api/flash-sales/{id}/comprar` com estoque disponível
      retorna 200 e decrementa estoque em 1

**Testes a escrever:**
- *Integration (com cliente HTTP de teste):* CA-04 — `POST` com estoque 10 devolve 200 e o estoque persistido fica 9 — prova: `CA_04_compra_com_sucesso_decrementa_estoque`

**Riscos / pontos de atenção:**
- Concorrência (CA-06) e limite por cliente (RN-05) ficam para a fatia
  seguinte — não implementar lock pessimista aqui, é escopo de outra tarefa
- Cada fatia fecha um cenário verificável: o review tem comportamento para
  atacar desde a primeira tarefa, em vez de tarefas de camada sem `CA-XX`
  (compare com T-01/T-04/T-09 dos Exemplos 1 e 3, que cobrem a mesma feature)
```

---

## Quando uma tarefa NÃO preenche todos os campos

Cenários legítimos onde algum campo fica vazio:

| Situação | `Implementa` | `Valida` | `Decisões base` |
|----------|--------------|----------|-----------------|
| Estrutural (entity, migration) | vazio | vazio | pode citar ADR de estrutura |
| Lógica de negócio | obrigatório (RN) | provável (CA) | provável (ADR) |
| Exposição (controller, endpoint) | vazio (já implementado em handler) | provável (CA) | pode citar |
| UI (componente) | vazio | possível (CA de UX) | possível |
| Observabilidade | vazio | vazio | provável |
| Testes transversais | vazio | múltiplos CAs | vazio |
| Migração de dados | vazio | vazio | possível |

**Regra de bolso:** se a tarefa não preenche nenhum dos três campos, perguntar: ela é realmente necessária? Tarefas sem rastreabilidade nenhuma são candidatas a serem cortadas ou fundidas a outras.
