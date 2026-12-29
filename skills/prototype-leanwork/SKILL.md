---
name: prototype-leanwork
description: Especifica a interface (SPEC-UI) a partir de protótipo existente — HTML, imagens, Figma, Lovable/v0 — ou gera um, mapeando telas UI-XX e estados contra RN-XX e CA-XX do PRD. Use quando pedirem para especificar telas, documentar ou criar protótipo, mapear telas contra o PRD ou gerar SPEC-UI. Projeto sem interface pula. Não faz design visual nem inventa tela.
allowed-tools: Read, Glob, Grep, Edit(docs/prototype/**)
---

# Prototype Leanwork — Especificação de Interface

Esta skill produz a **SPEC-UI**: o documento que transforma protótipo em especificação rastreável. É a ponte entre o PRD (que diz *o quê* e *por quê*) e o plano de execução (que diz *o que fazer*), respondendo *como isso aparece na tela*.

O valor não está em desenhar bonito — está em **amarrar cada tela às regras de negócio que ela materializa**, para que o plano dimensione corretamente e o review consiga verificar conformidade.

## Regras pinadas

O que não se negocia nesta skill. O restante do texto é orientação; isto é regra.

1. Não inventar tela nem estado: o que o protótipo não mostra vira lacuna declarada.
2. Não gerar a tela faltante para fechar a matriz — a decisão fica com o usuário.
3. Craft visual (tipografia, paleta, composição) é delegado; esta skill cuida de estrutura, estados e rastreabilidade.
4. Opcional: ausência de SPEC-UI não bloqueia o pipeline.
5. A referência que acompanha o pedido vincula. Só é inspiração se o usuário a chamou assim, e a linha `Fonte` registra as palavras dele.
6. Mudar, tirar ou renomear o que a fonte desenha é decisão do usuário, registrada em "Diferenças em relação à fonte". Divergência sem decisão não existe.
7. Todo controle deve um gesto: quem age, qual controle e o que a tela mostra depois, ligado a um `CA-XX`. Controle sem cenário é lacuna declarada, não detalhe de tela.

## Princípios

- **Ingestão primeiro, geração como fallback.** Se existe protótipo, ele é a fonte de verdade e **vincula**. Gerar só quando não houver.
- **Nunca inventar tela ou estado.** O que não foi observado no protótipo vira lacuna declarada, não suposição preenchida.
- **Rastreabilidade é o produto.** O mapeamento `UI-XX ↔ RN-XX ↔ CA-XX` é o que justifica a fase existir.
- **Design-agnóstica.** O craft visual é delegado a skills de frontend do ambiente. Esta skill cuida de estrutura, estados e rastreabilidade.
- **Opcional por natureza.** Projeto sem interface pula. PRD sem interface pula. Nunca bloquear o pipeline por ausência de SPEC-UI.
- **Origem sempre declarada.** Cada informação no documento marca se foi extraída do protótipo ou informada pelo usuário.

## Fase 0 — Verificar se a fase se aplica

Antes de qualquer coisa, confirmar que o PRD tem interface. Sinais de que **não** tem:

- Arquitetura sem container de frontend (só API, worker, job, CLI, biblioteca)
- PRD sem seção de Personas e sem fluxos de interação
- Cenários Gherkin descrevem apenas comportamento de sistema (jobs, integrações, eventos), sem ator humano em tela

Se não se aplica, informar ao usuário e encerrar:

> Este PRD não descreve interface de usuário — os cenários são de integração e processamento. A fase de protótipo não se aplica aqui. Pode seguir direto para o plano de execução com `planner-leanwork`.

**Não insistir.** Especificar UI onde não há UI é ruído.

Quando o PRD tem interface **parcial** (algumas features com tela, outras não), especificar apenas as que têm e registrar explicitamente as que ficaram de fora e por quê.

## Fase 1 — Determinar o modo

Antes de perguntar, buscar protótipo no repositório e nos anexos (HTML/React exportado, imagens, link de Figma, export de Lovable/v0). Tudo o que o usuário entrega junto com o pedido vincula; só vira inspiração se ele disser. A pergunta vem uma vez, com a recomendação tirada do que a busca achou:

> Como vamos trabalhar a interface? *(recomendo **A**: achei `prototype/` com 6 telas)*
>
> **A.** Já tenho protótipo — quero indexar e mapear contra o PRD *(modo ingestão)*
> **B.** Não tenho protótipo — quero gerar um *(modo geração)*
> **C.** Tenho protótipo parcial — indexar o que existe e gerar o que falta *(modo híbrido)*

O modo **C** é comum: cliente entregou 4 telas principais, mas os estados de erro e as telas administrativas não foram desenhadas.

## Fase 2 (modo ingestão) — Extrair do protótipo

Ver `references/ingestion-guide.md` para o procedimento detalhado por formato.

**Ordem de tentativa recomendada:** HTML exportado → imagens → Figma via MCP → Lovable/v0 exportado para repositório.

Resumo do que cada formato entrega:

| Formato | Extração automática | Precisa perguntar |
|---|---|---|
| HTML/React no repositório | Alta — rotas, componentes, campos, classes, estados no código | Estados não implementados; intenção de negócio |
| Imagens (PNG/JPG) | Média — layout, campos, hierarquia, cores aproximadas | Navegação entre telas; estados não capturados; tokens exatos |
| Figma via MCP | Alta — frames, camadas, tokens, componentes | Fluxo de navegação; comportamento dinâmico |
| Lovable/v0 exportado | Alta — igual ao caso HTML/React | Igual ao caso HTML/React |

**Guardar a fonte no repositório.** Protótipo em HTML ou React que já está no repositório é a própria fonte. Imagem, quadro do Figma ou export de Lovable/v0 vai para `docs/prototype/capturas/`, um arquivo por estado desenhado (`ui-02-erro.png`), e cada estado da SPEC-UI aponta para o seu arquivo. Link de Figma muda e imagem do chat some. Arquivo que já está em disco se copia; imagem que só existe no chat a skill não consegue salvar: pedir ao usuário que a coloque na pasta, e enquanto isso registrar a lacuna. Rótulos e frases que a fonte desenha são copiados como estão; os dados de exemplo dela não são transcritos.

**Regra crítica:** ao final da extração, listar explicitamente **o que não foi possível extrair** antes de perguntar. O usuário precisa saber onde a skill está cega.

Exemplo:

> Extraí 6 telas das imagens. Não consigo determinar por elas:
> - Qual tela leva a qual (navegação)
> - Estados de carregamento e erro (não aparecem nos prints)
> - Valores exatos de cor — identifiquei "azul escuro" mas não o hex
>
> Posso perguntar sobre esses pontos, ou você prefere anexar mais material?

## Fase 3 (modo geração) — Gerar o protótipo

Ver `references/generation-guide.md` para arquétipos, condução e delegação.

**Tela sem referência recebe resultados, não layout:** o que o usuário vê e faz, nunca onde as coisas ficam. A posição e a composição são do craft visual delegado, preso ao design system do repositório.

Fontes, em ordem de precedência:

1. **PRD** — personas, fluxos, regras, cenários e permissionamento definem quais telas existem e quais estados cada uma tem
2. **Arquitetura** — stack do frontend, SPA vs SSR, biblioteca de componentes obrigatória, restrições de acessibilidade e i18n
3. **Repositório** — design tokens, tema, componentes e telas já existentes. O protótipo **herda**, não reinventa
4. **Entrevista** — apenas as lacunas que as três fontes anteriores não cobrem

### Delegação do craft visual

Esta skill **não** decide tipografia, escala, paleta ou composição. Ela monta o briefing estruturado (arquétipo, telas, estados, tokens conhecidos, restrições) e delega para uma skill de frontend disponível no ambiente.

Se não houver skill de frontend disponível, gerar HTML simples e funcional, focado em **estrutura e estados** — e declarar no documento que a fidelidade é de wireframe, não visual final.

### Entrevista

**Busca antes de pergunta.** Fato se busca — no repositório, no `CLAUDE.md`, nos artefatos do pipeline e no que o usuário já colou. O que a busca não respondeu vira pergunta, **um bloco de dimensões por rodada, inteiro** — perguntas concretas, com o detalhe que a resposta precisa trazer, e ao fim da rodada o anúncio dos blocos que vêm depois. Pergunta que pede decisão traz opções concretas e a recomendação marcada.

Cada dimensão abaixo termina **respondida** (pela busca ou pelo usuário) ou marcada `n/a — motivo`. Dimensão sem um dos dois é lacuna, e lacuna impede a geração. Com PRD e arquitetura bem-feitos, normalmente sobram 2-3 dimensões para perguntar.

| Dimensão | O que cobrir | Fonte que dispensa a pergunta |
|---|---|---|
| Arquétipo | Admin/dashboard, site institucional, app de operação, e-commerce, portal, ferramenta interna | PRD deixa óbvio |
| Dispositivo | Desktop-first, mobile-first, mobile-only, responsivo pleno | Arquitetura declara |
| Fidelidade | Wireframe (estrutura e estados) ou alta fidelidade | Nenhuma — sempre é decisão do usuário |
| Identidade | Marca ou design system existente | Repositório tem tokens, ou arquitetura declara biblioteca |
| Densidade e tom | Denso tipo ERP ou espaçoso tipo consumer; formal ou descontraído | Arquétipo já implica fortemente |
| Restrições | Acessibilidade, tema escuro, i18n, biblioteca obrigatória | Arquitetura já lista |
| Decisões da tela | Ordem do conteúdo, larguras de janela, o que rola e o que fica à vista em lista longa ou tabela larga, o que confirma ação destrutiva, o que cada controle faz | Protótipo ou catálogo de estados já respondem |

**Identidade visual** não vira pergunta aberta ("que cores você quer") — gera resposta ruim e protótipo genérico:

- **Cliente tem marca** → pedir referência (site, manual, assets) e extrair
- **Repositório tem design system** → detectar e seguir, sem perguntar
- **Greenfield sem identidade** → propor 2-3 direções concretas e nomeadas, com a recomendada marcada

## Fase 4 — Mapear contra o PRD

O coração da skill. Para cada tela `UI-XX`, determinar:

- **Quais `RN-XX` se manifestam nela** — e como (validação de campo, estado desabilitado, mensagem, regra de exibição)
- **Quais `CA-XX` acontecem nela** — cada cenário Gherkin tem que acontecer em algum lugar
- **Quais estados a tela precisa ter** para cobrir esses cenários

### Cruzamento reverso — onde está o valor real

Percorrer o PRD e verificar cobertura na direção inversa:

| Lacuna | Significado | Ação |
|---|---|---|
| `CA-XX` sem tela | Cenário do PRD não tem onde acontecer | Apontar. Pode ser cenário de backend (ok) ou tela faltando (problema) |
| `RN-XX` de interface sem manifestação | Regra que deveria aparecer na tela não aparece | Apontar — provável tela incompleta |
| Tela sem `RN-XX` nem `CA-XX` | Tela que o PRD não pediu | Apontar — pode ser escopo extra ou lacuna do PRD |
| Estado ausente | Cenário de erro do PRD sem tela correspondente | Apontar — a causa mais comum de bug de UI |
| Controle sem `CA-XX` | O protótipo mostra o botão e nenhum cenário diz o que ele faz | Apontar — escrever o cenário no PRD ou tirar o controle |
| Diferença da fonte | A SPEC-UI muda, tira ou renomeia o que a fonte desenha | Perguntar ao usuário, com recomendação, e registrar a decisão |

Declarar a lacuna e deixar a decisão com o usuário: gerar a tela, ajustar o PRD, ou aceitar como fora de escopo.

## Fase 5 — Produzir o documento

Usar `references/spec-ui-template.md`. Salvar como `docs/prototype/SPEC-UI-XXX-nome-kebab.md`, usando **o mesmo número do PRD** correspondente.

O documento contém: inventário de telas com `UI-XX`, estados por tela (cada um ligado à sua captura), controles com o `CA-XX` de cada um, componentes reutilizáveis, tokens de design, lacunas de cobertura, diferenças em relação à fonte e a origem do artefato visual. A matriz completa de cobertura não se repete aqui: é do `/leanwork-trace`.

Ver `references/screen-states.md` para o catálogo de estados — a seção mais valiosa do documento, porque é onde a maioria dos bugs de interface nasce.

## Convenções de ID

`UI-XX` segue as regras gerais do pipeline (ver `${CLAUDE_PLUGIN_ROOT}/templates/id-conventions.md`):

- Numeração sequencial global ao documento SPEC-UI (`UI-01`, `UI-02`, ..., `UI-NN`)
- Largura mínima de 2 dígitos
- Sem reúso — tela removida mantém o ID marcado como removido
- **Estados usam sufixo com ponto**: `UI-02.erro`, `UI-02.vazio`, `UI-02.carregando`. Permite ao plano e ao review referenciarem estado específico

## Integração com o resto do pipeline

**Para o planner:** as tarefas de interface ganham o campo `Telas:` listando `UI-XX` e os estados envolvidos. O inventário de componentes reutilizáveis evita que o plano crie tarefas duplicadas para o mesmo componente.

**Para o reviewer:** a SPEC-UI vira critério de conformidade — a tela implementada tem todos os estados especificados? Os campos batem? Cada controle faz o que a tabela diz? A pasta `capturas/` é o insumo da verificação visual. A skill de review avalia **estrutura, estados e comportamento**, não estética.

**Para o trace:** `UI-XX` entra na cadeia `ADR → RN → CA → UI → T → R`.

## O que não incluir na SPEC-UI

- **Código de componente.** Isso é implementação, pertence às tarefas do plano.
- **Regras de negócio redigidas de novo.** Referenciar `RN-XX`; não reescrever.
- **Especificação de pixel.** Medidas exatas, espaçamentos e escalas vivem no protótipo e no design system, não em markdown.
- **Copy final de textos longos.** Mensagens curtas de erro e rótulos de botão são úteis; parágrafos inteiros não.
- **Telas especulativas.** "Talvez precisemos de uma tela de relatório" não entra. Se não está no PRD nem no protótipo, não existe.

## Quando sugerir esta skill

Nenhuma skill ou comando do pipeline a invoca sem aceite explícito do usuário — as demais apenas sugerem. Os momentos e quem sugere estão na tabela "Quem sugere" do `${CLAUDE_PLUGIN_ROOT}/README.md` (seção "Contexto para o agente", subseção "Sempre opt-in").

A sugestão é convite. Se o usuário pular, o pipeline segue sem fase de interface e o plano simplesmente não terá campo `Telas:`.

Pedido direto ("especificar as telas", "documentar o protótipo") carrega a skill normalmente, e é para isso que a `description` lista as frases-gatilho. O que a skill não faz é rodar como efeito colateral de outra tarefa.

## Recursos auxiliares

- `references/spec-ui-template.md` — template do documento SPEC-UI
- `references/ingestion-guide.md` — extração por formato (HTML, imagens, Figma MCP, Lovable/v0)
- `references/generation-guide.md` — arquétipos de interface, condução da entrevista e delegação do craft visual
- `references/screen-states.md` — catálogo de estados de tela e quando cada um é obrigatório
- `${CLAUDE_PLUGIN_ROOT}/stacks/dotnet/pipeline-example.md` — exemplo end-to-end (calibrado em .NET) da mesma demanda nas cinco fases; consultar para ver como um `CA-XX` do PRD vira estado `UI-XX.sufixo` e como o plano e o review consomem esse estado
