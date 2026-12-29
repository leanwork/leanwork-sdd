---
name: planner-leanwork
description: Quebra um PRD — ou uma correção, manutenção ou mudança pequena, pelas trilhas curtas — em plano de execução com tarefas T-XX fatiadas por CA-XX, critérios de aceite, testes e rastreabilidade RN/CA/ADR/UI. Use quando pedirem plano de execução, quebrar PRD em tarefas, planejar implementação ou atualizar status de tarefa. Não inclui cronograma, alocação nem horas.
allowed-tools: Read, Glob, Grep, Edit(docs/plans/**), Bash(python:*)
---

# Planner Leanwork — Plano de Execução

Esta skill transforma um PRD aprovado em um plano de execução técnico, incremental e rastreável. O plano é o artefato consumido pelo dev (humano ou agente de IA) durante a execução: cada tarefa é pequena o suficiente para virar 1 commit, tem critério de aceite verificável, e sabe quais testes precisa escrever.

O público-alvo do plano são os executores: devs do time e agentes de IA (Claude Code, Codex, Cursor, Gemini CLI). O documento precisa ser preciso ao ponto de um agente conseguir pegar uma tarefa, executar e marcar como concluída sem ambiguidade. Cronograma, datas e alocação ficam **fora** — isso é gestão de projeto, não plano técnico. O plano responde "o que fazer, em que ordem, e como saberemos que ficou pronto".

## Regras pinadas

O que não se negocia nesta skill. O restante do texto é orientação; isto é regra.

1. Plano reprovado no gate não é apresentado, nem com ressalva.
2. `**Status:**` é o único estado da tarefa, com os quatro valores do vocabulário fixo.
3. Toda tarefa tem critério de aceite testável e `Testes a escrever:`.
4. O plano consome decisões, não cria: decisão arquitetural nova vira questão em aberto com `bloqueia: T-XX` e sugestão da `architect-leanwork`.
5. Sem cronograma, datas, alocação de pessoas ou horas.
6. Cada `CA-XX` de `Valida:` tem a sua prova em `Testes a escrever:`: o que se observa, com o valor concreto, e o nome do teste. Teste não se adia para outra tarefa.
7. Só o usuário aprova o plano. A linha `**Aprovação:**` leva as palavras dele e nunca é escrita por ele; o `/leanwork-execute` não parte de plano sem ela.

## Fluxo geral

A skill opera em duas fases:

1. **Entrevista estruturada** — verificar se o PRD está completo o suficiente para virar plano. Se faltar informação crítica para decidir ordem, dependências ou testes, perguntar. Não inventar.
2. **Geração do plano** — produzir markdown completo seguindo o template abaixo, com tarefas em checkbox, granularidade calibrada pelo contexto, e tudo o que um executor precisa para não travar.

## Fase 1 — Entrevista estruturada

O PRD já respondeu "o quê" e "por quê"; a entrevista do planner foca em "como quebrar isso de forma segura e executável". **Busca antes de pergunta.** Fato se busca — no repositório, no `CLAUDE.md`, nos artefatos do pipeline e no que o usuário já colou. O que a busca não respondeu vira pergunta, **um bloco de dimensões por rodada, inteiro** — perguntas concretas, com o detalhe que a resposta precisa trazer, e ao fim da rodada o anúncio dos blocos que vêm depois. Pergunta que pede decisão traz opções concretas e a recomendação marcada.

Cada dimensão abaixo termina **respondida** (pela busca ou pelo usuário) ou marcada `n/a — motivo`. Dimensão sem um dos dois é lacuna, e lacuna impede a geração. Com PRD no padrão `prd-leanwork`, `CLAUDE.md` e código existente, a maior parte das dimensões sai da busca.

### Dimensões a cobrir

**Contexto técnico**
- Stack e versões (consultar `CLAUDE.md`, README e arquivos de build antes de perguntar)
- Estrutura de solution/projetos: camadas, modular monolith, microsserviço, pasta única
- Código legado ou base existente onde a feature entra (greenfield muda a quebra)
- Convenções que afetam a quebra (ex.: toda feature começa pela migration, pelo handler ou pelo contrato)

**Estratégia de entrega**
- Release única ou incremental (feature flag, dark launch)
- Partes que vão para produção isoladamente
- Dependência externa que pode atrasar parte da entrega (API de terceiro, design, decisão de negócio)

**Testes e validação**
- Padrão de testes do projeto: framework, biblioteca de mock, padrão de integração
- Cobertura mínima exigida; áreas que dispensam teste
- Ambiente de homologação
- Quem valida o critério de aceite final (PO, QA, cliente, dev)
- Costura (seam) de teste: a mais alta possível e a já existente, em vez de uma nova — menos costuras no plano, mais teste sobrevivendo a refactor interno
- Comandos que rodam cada tipo de teste, o build e o lint — do `CLAUDE.md` (seção Comandos) e dos arquivos de build e CI, nunca supostos. Projeto sem nenhum teste: perguntar que tipos de teste vai ter e com que comando

Esse bloco vira a seção "Padrão de testes" do plano (ver Fase 2).

**Riscos e bloqueios**
- Código frágil que pode quebrar (legado sem teste, integração crítica)
- Decisão arquitetural ainda aberta que muda a quebra — resolver antes com a `architect-leanwork` (proposta completa ou ADR avulso em `docs/architecture/adrs/`)
- Dados em produção que pedem migração ou backfill

### Quando parar

Dá para definir ordem, critério de aceite por tarefa e estratégia de teste sem inventar: nenhuma tarefa dependeria de decisão não tomada. Dimensão que não se aplica (greenfield não tem código frágil) fica `n/a — motivo`.

Se o usuário disser "gera assim mesmo, depois ajusto", gerar com o que tem e marcar `> ⚠️ **Premissa:** [descrição]` na seção de Premissas, referenciada nas tarefas afetadas.

## Fase 2 — Geração do plano

Use o template completo em `references/plan-template.md`. Leia o arquivo antes de gerar o plano; ele contém a estrutura exata com todas as seções obrigatórias (resumo executivo, estratégia de entrega, fases com tarefas T-XX, pontos de validação humana) e opcionais (premissas, mapa de dependências em Mermaid, testes transversais, rollback, questões em aberto).

### Orientação da fatia: vertical por `CA-XX` (padrão) ou horizontal (exceção)

O padrão é a **fatia vertical**: cada `T-XX` fecha um ou mais `CA-XX` ponta a ponta, atravessando as camadas que aquele comportamento precisa, e termina com algo demonstrável — o cenário verde. Começar pelo caminho feliz e deixar erro e caso de borda para as fatias seguintes. Ver `references/task-examples.md`, Exemplo 6, para o formato.

Fatia **horizontal** (uma camada técnica por tarefa) fica para três casos, em que não existe comportamento a fechar ou fechá-lo de uma vez quebraria o sistema:

- **Fundação** — estrutura inicial que toda fatia vai usar (projeto, pipeline de handlers, autenticação base)
- **Migrations** — mudança de schema isolada, revisável e reversível por conta própria
- **Expandir → migrar → contrair** — refactor de alto impacto sequenciado em lotes (ver "Padrões de comportamento")

O motivo da inversão está em `REFERENCES.md`, seção "Fatiamento vertical por `CA-XX`": granularidade compra ordem, não correção, e cada tarefa custa um ciclo inteiro de execução e review. Uma tarefa de camada passa pelo review sem cenário para verificar — o sensor de discriminação não tem comportamento para atacar.

Duas ressalvas a comunicar ao usuário:

1. A primeira fatia é a mais cara: leva junto o mínimo de cada camada. Se ela não couber num ciclo, separar a fundação numa tarefa horizontal antes dela.
2. Em arquitetura com projetos separados por camada (Domain/Application/Infrastructure/Api), cada fatia carrega contexto de vários projetos numa execução de `/leanwork-execute`. O sinal de "mexe em muitas camadas" de `task-examples.md` não se aplica a ela — atravessar camadas é o objetivo.

Recursos auxiliares:

- `${CLAUDE_PLUGIN_ROOT}/stacks/dotnet/pipeline-example.md` — exemplo end-to-end (calibrado em .NET) da mesma demanda nas cinco fases; consultar para ver de onde vêm os valores dos campos `Implementa`, `Valida`, `Decisões base` e `Telas`.
- `references/task-examples.md` — exemplos calibrados de tarefas para diferentes contextos (estrutural, lógica de negócio, exposição, observabilidade, feature flag), com pseudocódigo agnóstico de stack. Mostra como preencher os campos de rastreabilidade (`Implementa`, `Valida`, `Decisões base`) corretamente em cada caso. Inclui guia de granularidade (sinais de "grande demais" e "pequena demais") e tabela de quando cada campo fica vazio.
- `${CLAUDE_PLUGIN_ROOT}/stacks/dotnet/task-examples.md` — os mesmos exemplos com código real em .NET (MediatR, EF Core, xUnit), para quem quiser ver a aplicação numa stack concreta

Manter hierarquia de headings e ordem das seções. Seções não aplicáveis podem ser omitidas, exceto as marcadas como obrigatórias.

### Padrão de testes

Antes de escrever as tarefas, montar a seção "Padrão de testes": por camada, o tipo de teste, a profundidade esperada, onde os testes ficam e o comando. A ordem das fontes é fixa:

1. **O que o projeto documenta** — `CLAUDE.md`, guia de contribuição, limiar de cobertura configurado no runner ou no CI. Quando existe, a profundidade segue isso
2. **Amostra de 5 a 10 testes existentes** — para estilo, local, framework e tipo. A amostra é **piso, não teto**: o plano nunca pede menos que o projeto já faz na mesma camada, e pode pedir mais
3. **Padrão forte**, quando não há nada documentado — regra de negócio coberta 1:1 pelos `CA` e por toda borda que o PRD lista; endpoint com caminho feliz, borda e erro; acesso a dados nos caminhos principais e no erro; entidade e configuração só pelo build

A linha `**Fonte:**` cita os arquivos lidos, ou diz "nenhuma; padrão forte". Esta é a régua do "teste fraco" na review: sem ela, cada round decide de novo o que bastava.

### Prova por `CA-XX`

Cada `CA-XX` de `Valida:` ganha, em `Testes a escrever:`, uma linha com três partes:

```
- *Integration:* CA-03 — cobrança recusada deixa o status "suspensa", nunca "cancelada" — prova: `CA_03_cobranca_recusada_suspende`
```

- **O que se observa, com o valor concreto.** É a asserção que o teste faz, não o nome do cenário repetido. "Funciona corretamente" não é afirmação; "devolve 422 com a mensagem 'Saldo insuficiente' e o saldo continua 100" é
- **O nome do teste**, no padrão `CA_XX_descricao` de `templates/id-conventions.md`. É o elo `CA-XX → teste` do `/leanwork-trace`
- **O tipo**, da tabela do Padrão de testes

O motivo é o gargalo medido no piloto: os rounds extras de review vinham quase todos de asserção faltando, não de bug. Com a afirmação escrita no plano, o implementador sabe o que afirmar antes de escrever o teste, e o reviewer cobra contra ela em vez de contra o próprio julgamento. O `validate_plan.py` exige a linha para cada `CA` de `Valida:`.

### Teste não se adia

Toda tarefa que cria ou muda uma camada com teste no Padrão de testes escreve esses testes ali mesmo. "Testado na T-05" não justifica `Não aplicável`: é código que fica sem verificação até outra tarefa, e o review desta não tem o que conferir. Quando a tarefa não consegue testar o que cria (o endpoint que só roda depois do registro no módulo), a fronteira está errada. Corrigir de um dos dois jeitos, o que deixar a tarefa mais coesa:

- **Para frente** — os testes vão para a primeira tarefa em que passam a rodar, e o código vai junto
- **Para trás** — a dependência entra nesta tarefa, que fica testável sozinha

O `validate_plan.py` avisa quando `Testes a escrever` aponta para outra tarefa.

### `Reaproveita:` *(opcional)*

Quando o código já tem um arquivo cujo padrão a tarefa segue (o handler vizinho, o teste de integração do mesmo módulo), citá-lo em `Reaproveita:`. Poupa exploração na execução. Vem da leitura do repositório, igual à seção 2.5 da proposta arquitetural, e caminho que não existe gera aviso.

### Tentar quebrar o plano *(só com porta de mão única)*

Se alguma tarefa declara `**Portas de mão única:**` diferente de nenhuma, depois do gate e antes de apresentar, despachar um sub-agente read-only com o plano, o PRD e a proposta arquitetural, **sem** a conversa da entrevista, e esta instrução:

> Aprovado e executado como está, onde este plano causa dano difícil de reverter? Procure dado perdido ou duplicado, falha no meio de uma migração, concorrência, repetição de chamada externa, contrato quebrado para quem já consome e suposição sobre sistema externo que ninguém verificou. Devolva no máximo cinco cenários concretos, cada um com a `T-XX` afetada. Sem cenário concreto, devolva nenhum.

Cada cenário vira ajuste no plano (critério de aceite ou teste) ou questão em aberto com `bloqueia: T-XX`; regra de negócio nova é lacuna do PRD, não do plano. Contar ao usuário o que foi achado e o que mudou, e passar o gate de novo. Sem sub-agente, pular e dizer que não rodou.

Sem porta de mão única, pular.

### Impacto *(Correção, Rápida e Evolução)*

Antes de escrever as tarefas, rodar `python "${CLAUDE_PLUGIN_ROOT}/scripts/trace.py" --impact <alvo>` para cada regra que muda e cada arquivo central da mudança. A seção "Impacto" do plano separa:

- **Comprovado** — as regras, os testes e as tarefas que o script devolveu e que a mudança pode quebrar, com o que se espera de cada um: continua igual, ou muda por causa de qual `RN`
- **Suspeita** — o que a leitura do código sugere e nenhum elo registra (dado compartilhado, integração, chamada indireta), com `arquivo:linha`

Regra de outro PRD afetada entra na tarefa como `PRD-003/RN-82`. Se ela precisa mudar, o PRD dela é atualizado e aprovado antes. Tarefa aberta em outro plano que cita a regra trocada é listada para o usuário: ela vai ser reprovada pelo gate até ser atualizada.

### Gate — validar o plano antes de apresentar

O hook do plugin roda `validate_plan.py` a cada gravação em `docs/plans/` e devolve os `ERROR`: corrigir até passar, nunca apresentar plano reprovado; `WARN` é sinal para decidir, não reprovação.
Sem o hook (plugin sem hooks, outra ferramenta), rodar `python "${CLAUDE_PLUGIN_ROOT}/scripts/validate_plan.py" docs/plans/PLAN-XXX-nome.md` — exit diferente de zero interrompe a entrega. Se o `Bash` pedir confirmação apesar do `allowed-tools`, é regra mais larga nas settings do usuário (`permission-catalog.md`, "Sombra de prefixo entre baldes"): confirmar ou ajustar, nunca pular a validação.
Sem execução de código, conferir à mão e dizer no chat que o plano não passou pelo gate automático (ver README, "Degradação silenciosa").

O mesmo gate confere que cada seta do mapa de dependências é um `Depende de:` e vice-versa. O mapa é desenhado para leitura e o campo é escrito para o executor; quando os dois divergem, um deles mente.

### Apresentar e parar

Com o gate verde, apresentar o plano **e parar**: depois da aprovação do PRD, este é o segundo ponto em que o usuário decide. A apresentação abre pelo que ele precisa conferir: o Padrão de testes (que vira régua da review), as portas de mão única e o que o sub-agente adversarial achou. Quando o usuário aprovar, escrever `**Aprovação:** AAAA-MM-DD — usuário: "as palavras dele"` e mudar o Status do plano para `Aprovado`. Aprovação que o usuário não deu nunca se escreve. Mudança pedida na apresentação volta ao gate antes de nova apresentação.

## Trilhas curtas

Manutenção, Correção e Rápida usam **um plano de uma tarefa** (`references/plan-template-quick.md`), para que `/leanwork-execute`, `/leanwork-review` e os gates funcionem sem fluxo paralelo. O cabeçalho diz qual é, em `**Tipo:**`. A triagem está no `/leanwork-pipeline`; chamada direto, esta skill a aplica antes de gerar.

| Tipo | Quando | O que a tarefa traz |
|---|---|---|
| **Manutenção** | Nada muda para o usuário | `Comportamento preservado:` com o comando e os testes que provam isso. Sem `RN`/`CA` |
| **Correção** | O código descumpre uma regra escrita | `Sintoma:`, a regra violada em `Implementa:`/`Valida:` e a linha `prova:` do teste que falha antes. `Causa:`, `Origem:` e `Falhou antes:` nascem `pendente` e o `/leanwork-execute` preenche |
| **Rápida** | Um comportamento pequeno muda | A `RN`/`CA` já atualizada no PRD |

**Critério de entrada, igual para as três:** um comportamento só (ou nenhum, na Manutenção) e nenhuma **porta de mão única** — migration, contrato público, schema, configuração de permissão. O critério é risco, não contagem de arquivos: atualizar um pacote em dez projetos continua sendo Manutenção, e uma linha numa permissão pede Evolução.

**De onde vem o cenário:** com PRD no projeto, o cabeçalho cita o PRD e os IDs são os dele — na Rápida, depois de a `prd-leanwork` atualizar a regra e o usuário aprovar. Sem PRD no projeto, `**PRD de referência:** nenhum — trilha rápida` e os `CA-XX` ficam no bloco `**Cenários:**` da tarefa. Bug que nenhuma regra cobre: perguntar qual é a regra antes de planejar, nunca deduzi-la do código.

**Prova quando só há `RN`:** Correção contra uma regra sem cenário usa `RN-XX — <o que se observa> — prova: \`RN_XX_descricao\``.

**Urgência** *(só na Correção)*: quando o usuário pede para publicar antes da review, acrescentar `**Urgência:** sim — usuário: "as palavras dele"` ao cabeçalho. O plano pode ser escrito em um minuto, mas existe antes do código, com sintoma, regra e prova; a mesma resposta do usuário vale como `**Aprovação:**`.

**O que não muda:** a aprovação do usuário, a prova e a review por um verificador separado. A trilha encurta o planejamento, não a verificação. A revisão adversarial, o Padrão de testes, o mapa e as fases não se aplicam.

**Regra de saída:** se na execução aparecer uma porta de mão única, um segundo comportamento ou uma regra que precisa mudar, a tarefa vira `Bloqueado` com o motivo em `**Bloqueio:**` e a demanda volta à triagem. Não acrescentar uma `T-02`: o gate reprova, e a reprovação é o sinal de que a mudança não cabe ali.

## Trilha Evolução

Mudança média em algo que já existe: o PRD é atualizado (IDs novos, regra trocada marcada como revogada), aprovado de novo, e nasce um **plano novo**, com o próximo número livre (`proximo_numero` do `status.py`), o template completo, `**Tipo:** Evolução` e só as tarefas da mudança. O plano antigo não recebe tarefa nova: ele é o registro do que foi entregue. Seção que não se aplica se omite, menos as obrigatórias.

## Convenções Leanwork

- **Idioma:** todo o plano em português (Brasil). Termos técnicos consagrados (handler, migration, endpoint, command, query) podem ficar em inglês.
- **Numeração de tarefas:** `T-01`, `T-02`, ..., `T-NN`. Sequencial e global ao plano inteiro — não reinicia por fase. Facilita referência cruzada.
- **Status do plano:** `Rascunho` | `Aprovado` | `Em execução` | `Concluído`, no cabeçalho. Tudo além de `Rascunho` exige a linha `**Aprovação:**`. É status de documento; o estado de cada tarefa vive na tarefa.
- **Status da tarefa:** o campo `**Status:**` de cada `T-XX` é a fonte de verdade do estado e aceita exatamente quatro valores, por extenso e sem emoji: `Pendente` | `Em andamento` | `Concluído` | `Bloqueado`. Toda tarefa nasce `Pendente`. `/leanwork-pipeline` e `/leanwork-trace` leem esse campo literalmente — outra grafia torna a tarefa invisível para eles. Ver `templates/id-conventions.md`.
- **Checkbox markdown:** usar `- [ ]` / `- [x]` em testes transversais, pontos de validação humana e questões em aberto. Critério de aceite é lista simples — o estado da tarefa vive em `**Status:**`, e checkbox marcado por critério é um segundo estado que diverge. Itens de prontidão genéricos não vão no plano: são a Definition of Done do `CLAUDE.md` do projeto. **Não** usar checkbox no campo `**Status:**` — o estado da tarefa tem uma representação só, e duas se contradizem na primeira vez que alguém atualizar apenas uma delas.
- **Tamanho da fatia:** uma fatia fecha um ou mais `CA-XX` ponta a ponta e cabe num ciclo de `/leanwork-execute` + `/leanwork-review` com a suíte verde ao final. Não há teto em horas — a medida é o ciclo, não o relógio. Sinais de "grande demais" são de comportamento: mais de um caminho feliz, `CA-XX` de features distintas, descrição que precisa de "e também". Sinal de "pequena demais": tarefa sem nenhum `CA-XX` que não seja uma das três exceções horizontais — provavelmente é parte da fatia vizinha. Ver `references/task-examples.md`.
- **Complexidade:** classificar como `Baixa`, `Média` ou `Alta` baseado em risco técnico e desconhecido, não em tamanho. Uma tarefa pequena pode ser Alta se mexe com legado frágil; uma tarefa média pode ser Baixa se é CRUD trivial. Não é estimativa de tempo.
- **Mermaid:** usar no mapa de dependências sempre que houver mais de 5 tarefas. Para planos pequenos, lista textual basta.
- **Referência à SPEC-UI (quando existir):** tarefas de interface preenchem o campo `Telas:` com os `UI-XX` e os estados que implementam (ex.: `UI-02 (default, limite, esgotado)`). Antes de decompor a fase de Interface, ler `docs/prototype/SPEC-UI-XXX-*.md`: o inventário de telas dimensiona as tarefas, e a seção de componentes reutilizáveis evita criar tarefas duplicadas para o mesmo componente. Se o projeto não tem SPEC-UI, omitir o campo e decompor a fase de Interface a partir dos fluxos do PRD.
- **Referência ao PRD e arquitetura (rastreabilidade SDD):** toda tarefa que implementa regra de negócio precisa preencher o campo **Implementa:** com os códigos das regras (RN-XX). Toda tarefa cuja conclusão valida cenário(s) Gherkin precisa preencher **Valida:** com os códigos dos cenários (CA-XX). Tarefas que materializam uma decisão arquitetural específica devem preencher **Decisões base:** com o(s) ADR-XX correspondente(s). Isso fecha a matriz `ADR → RN → CA → UI → T → teste` (o elo `UI` só entra quando há SPEC-UI), permitindo análise de impacto reversa (mudou RN-05, quais tarefas e testes são afetados?).

## O que não incluir

- **Cronograma, datas, prazos.** O plano é sobre ordem e dependências, não sobre quando. Datas pertencem ao Azure DevOps / gestão de projeto.
- **Alocação de pessoas.** "T-03: João" não vai no plano. Quem pega a tarefa é decisão de planning/daily.
- **Estimativa em horas.** Complexidade qualitativa é suficiente — horas mentem. O tamanho da fatia se mede por comportamento fechado e por caber num ciclo, não por tempo.
- **Código pronto.** O plano direciona, não implementa. Nomes de classes/arquivos sugeridos sim, código não.
- **Decisões arquiteturais novas.** O cabeçalho declara `**Decisão arquitetural:**`: `nenhuma`, ou o ADR que esta demanda criou ou trocou (`ADR-009 (substitui ADR-003)`), já escrito e citado em `Decisões base:`. Antes de escrever `nenhuma`, ler os ADRs ativos e conferir que nenhuma tarefa os contraria nem traz decisão cara de reverter, não óbvia e com alternativa real; o gate reprova plano com a decisão `pendente` ou com ADR revogado. Se durante o planejamento aparecer necessidade de decidir algo arquitetural relevante, pausar e sugerir a skill `architect-leanwork` — ela cobre os dois casos: revisitar a proposta inteira, ou registrar um ADR avulso em `docs/architecture/adrs/` quando a decisão for isolada. O plano consome decisões; não cria. Registrar a pendência na seção "Questões em aberto" do plano, com o `bloqueia: T-XX` correspondente, em vez de escolher por conta própria e seguir.
- **Redundância com o PRD.** Não repetir regras de negócio detalhadas — referenciar por código (RN-XX).

## Padrões de comportamento

**Antes de planejar, o PRD tem de estar aprovado.** Conferir `**Status:** Aprovado` e a linha `**Aprovação:**` com data e as palavras do usuário. Sem elas, parar e pedir que o usuário aprove o PRD (pela `prd-leanwork`): planejar sobre PRD que ninguém aprovou é construir sobre regra que pode mudar. O `validate_plan.py` recusa plano novo sobre PRD sem aprovação; PRD anterior a esta regra, com o plano já em execução, só avisa.

**Quando o usuário cola um PRD como entrada:** ler o PRD inteiro antes de perguntar. Identificar lacunas técnicas (stack, estrutura, padrão de testes) e fazer apenas perguntas que o PRD não responde. Não pedir informação que já está no PRD.

**Quando o usuário não tem PRD ainda:** se a mudança atende ao critério das trilhas curtas, usar a que couber. Fora dele, sugerir rodar a skill `prd-leanwork` primeiro. Planejar sem PRD leva a tarefas que descobrem requisitos durante a execução — caro e arriscado. Se o usuário insistir, deixar registrado em premissas que o plano foi gerado sem PRD formal.

**Quando o usuário pede plano para feature pequena (1-3 tarefas):** ainda assim manter o template, mas comprimir. Fases viram opcional, mapa de dependências pode ser textual, mas critérios de aceite e testes por tarefa permanecem obrigatórios.

**Quando o usuário pede para revisar/atualizar um plano existente:** ler o plano atual, identificar tarefas concluídas (campo `**Status:**`), e propor diff explícito antes de reescrever. Nunca reverter o status de tarefa já concluída sem confirmar. Mudança que acrescenta, tira ou redefine tarefa ainda não executada pede nova aprovação: a linha `**Aprovação:**` recebe a data e as palavras da nova resposta. Marcar status durante a execução não pede. Plano anterior à 2.3.0, sem Padrão de testes ou sem prova por `CA`, recebe só avisos do gate; completar quando o usuário pedir a revisão.

**Quando aparece tarefa parecendo grande durante a quebra:** quebrar antes de gerar, por comportamento — caminho feliz numa fatia, erro e borda nas seguintes. Sinais: mais de um caminho feliz, `CA-XX` de features distintas, mais de 5 critérios de aceite, descrição que precisa de "e também" / "além disso". A lista completa está em `references/task-examples.md`.

**Quando a feature toca código legado sem teste:** sugerir tarefa preliminar de caracterização (escrever testes que documentam o comportamento atual) antes das tarefas de modificação. Isso previne regressões silenciosas.

**Quando a quebra encontra um refactor de alto impacto** (renomear coluna usada por várias queries, retipar um símbolo compartilhado, mudar contrato consumido por múltiplos chamadores): não force uma tarefa monolítica — ela quebra tudo de uma vez e não cabe num ciclo com a suíte verde. Sequencie como **expandir → migrar → contrair**: uma tarefa expande (forma nova ao lado da antiga, nada quebra ainda), uma ou mais tarefas migram os chamadores em lotes (por módulo/pasta, cada lote sua própria tarefa com `Depende de:` a tarefa de expansão), e uma tarefa final contrai (remove a forma antiga, `Depende de:` todos os lotes de migração). Cada tarefa fica com CI verde standalone, ao custo de mais tarefas no plano do que uma mudança mecânica única exigiria.

**Quando o plano será consumido por agente de IA (Claude Code, Codex, etc.):** ser ainda mais explícito nos critérios de aceite e nos pontos de validação humana. Agentes não têm o instinto de "isso parece estranho, melhor confirmar" — precisam de gates explícitos no plano.

**Atualização durante a execução:** se o usuário pedir para "marcar T-XX como concluída" ou "atualizar status", aplicar a mudança no campo `**Status:**` preservando todo o resto do plano. Ao marcar `Bloqueado`, preencher `**Bloqueio:**` com o motivo. O plano não registra datas nem hashes — isso é trilha do git.
