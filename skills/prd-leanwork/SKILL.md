---
name: prd-leanwork
description: Levanta requisitos e gera PRD em PT-BR com regras RN-XX, cenários Gherkin CA-XX e diagramas Mermaid. Use quando pedirem para criar PRD, levantar requisito, documentar demanda, detalhar feature ou escrever especificação, ou quando uma demanda nova precisar virar documento para os devs. Não inclui estimativa, complexidade nem cronograma.
allowed-tools: Read, Glob, Grep, Edit(docs/prds/**), Bash(python:*)
---

# PRD Leanwork — Levantamento de Requisitos

Esta skill ajuda a transformar uma demanda (ideia, conversa com cliente, feature solicitada) em um Product Requirement Document detalhado o suficiente para que um desenvolvedor execute sem precisar adivinhar nada.

O público-alvo do PRD são os devs do time. O documento precisa ser preciso o bastante para eliminar ambiguidade, mas não tão burocrático que ninguém leia. Estimativa, esforço e complexidade ficam **fora** deste documento — são tratados em outro momento (planning, refinamento). O PRD responde "o quê" e "por quê", não "quanto custa".

## Regras pinadas

O que não se negocia nesta skill. O restante do texto é orientação; isto é regra.

1. Não inventar nem preencher com `[A DEFINIR]`: sem insumo, perguntar; com "gera assim mesmo", marcar `> ⚠️ **Premissa:**`.
2. Regras `RN-XX` e cenários `CA-XX` sempre presentes, mesmo em PRD curto — são o que o plano e o review consomem.
3. Gherkin em PT-BR (`Funcionalidade`, `Cenário`, `Dado`, `Quando`, `Então`), sem mistura com inglês.
4. Sem estimativa, complexidade ou cronograma.
5. Nada sem origem: cada `RN-XX` e `CA-XX` aponta para uma frase do pedido ou para uma resposta do usuário (seção 17). O que a skill acha útil e ninguém pediu vai para "Ideias adiadas" ou vira pergunta; nunca vira regra.
6. Só o usuário aprova. A linha `**Aprovação:**` leva as palavras dele e nunca é escrita por ele. O plano só parte de PRD aprovado (`validate_prd.py`, e o `validate_plan.py` recusa o resto).

## Fluxo geral

A skill opera em duas fases:

1. **Entrevista estruturada** — fazer perguntas até ter material suficiente para um PRD útil. Não inventar nada, não preencher com `[A DEFINIR]`. Se não houver insumo, perguntar.
2. **Geração do PRD** — produzir markdown completo seguindo o template abaixo, com Mermaid e Gherkin onde fizer sentido.
3. **Fechamento e aprovação** — conferir o PRD contra o pedido, apresentar e parar: aprovar é do usuário.

**Porte antes do template.** Bug contra regra já escrita e manutenção não passam por aqui: vão às trilhas curtas do `planner-leanwork`. Mudança em algo que um PRD já descreve, pequena ou média, **atualiza aquele PRD** (seção "Atualizar um PRD existente") em vez de criar outro; em projeto sem PRD, a pequena e reversível vai direto ao plano curto. Demanda média, de uma capacidade, sem integração externa nem dado persistido novo: seções obrigatórias e as condicionais que se aplicam, sem as opcionais. Demanda grande: o template inteiro, a varredura completa e a leitura a frio. Seção sem conteúdo real se omite, em vez de preencher.

## Fase 1 — Entrevista estruturada

**Pedido primeiro, perguntas depois.** Deixar o usuário despejar o que tem em mente e seguir a ênfase dele. **Desafiar a vagueza:** "bom" é o quê, "usuários" são quem, "simples" é como? Pedir o concreto ("me conta como seria usar") até a resposta virar valor, limite ou comportamento. Registrar cada resposta, nas palavras do usuário, no turno em que chega (seção 17).

**Busca antes de pergunta.** Fato se busca — no repositório, no `CLAUDE.md`, nos artefatos do pipeline e no que o usuário já colou. O que a busca não respondeu vira pergunta, **um bloco de dimensões por rodada, inteiro** — perguntas concretas, com o detalhe que a resposta precisa trazer, e ao fim da rodada o anúncio dos blocos que vêm depois. Pergunta que pede decisão traz opções concretas e a recomendação marcada.

Cada dimensão abaixo termina **respondida** (pela busca ou pelo usuário) ou marcada `n/a — motivo`. Dimensão sem um dos dois é lacuna, e lacuna impede a geração. Começar pelo "porquê" e descer para o "como".

### Dimensões a cobrir

**Contexto e problema**
- Problema e quem sente a dor hoje
- Cliente, produto ou módulo afetado
- Processo ou sistema atual que faz isso de outro jeito
- Impacto de não fazer

**Objetivo e escopo**
- Resultado esperado, em uma frase
- Usuários impactados (perfis, papéis, personas)
- Dentro do escopo
- Fora do escopo — tão importante quanto o que entra
- Demandas relacionadas que não fazem parte desta e podem confundir

**Comportamento e regras**
- Regras de negócio: validações, limites, condições, exceções
- Fluxos principais, alternativos e de erro
- Permissionamento: quem vê e faz o quê
- Restrições legais, regulatórias ou de compliance

**Integrações e dados**
- Sistemas externos ou módulos internos envolvidos
- Dados consumidos e dados produzidos ou persistidos
- Eventos disparados ou consumidos
- O que se sabe de cada sistema externo de que uma regra depende, e como se sabe: sandbox, teste, documentação ou suposição
- O que nunca pode acontecer — vira `RN-XX` de invariante

**Aceitação e riscos**
- Como saberemos que está pronto (alto nível — vira Gherkin depois)
- Riscos técnicos, de negócio, de prazo, de dependência
- Dependências de outros times, fornecedores ou decisões pendentes

### Varredura de comportamentos implícitos

Antes de parar, passar pelos comportamentos que costumam faltar. Cada um termina como `RN-XX`/`CA-XX`, pergunta ao usuário ou `n/a porque [motivo]`; nunca em branco, e nunca inventado para encher a lista.

| Dimensão | O que cobrir |
|---|---|
| Validação e limites | Formatos, tamanhos, faixas, o que se rejeita |
| Falha parcial | Timeout, gravação pela metade, o que desfaz |
| Repetição e duplicidade | Reenvio, clique duplo, chave de idempotência |
| Autorização e taxa de uso | Quem chama o quê, limite de chamadas |
| Concorrência e ordem | Dois usuários na mesma coisa, ordem de eventos |
| Ciclo de vida dos dados | Expiração, arquivamento, exclusão |
| Observabilidade | O que se registra para investigar depois |
| Falha de dependência externa | Fora do ar, lenta, resposta inesperada |
| Transição de estado | Passagens válidas e quem as autoriza |

Demanda grande: todas. Média: só as que o domínio mostra, e o resto numa linha `demais n/a para este escopo`. Pequena: pular. A varredura fica no escopo desta demanda; o que ela acha fora dele vai para as ideias adiadas.

### Quando parar

Dá para escrever cada seção do template sem inventar: nenhuma seção ficaria vazia ou genérica por falta de insumo. Dimensão que não se aplica (ex.: integrações) fica `n/a — motivo`, não pergunta.

## Fase 2 — Geração do PRD

Use o template completo em `references/prd-template.md`. Leia o arquivo antes de gerar o PRD; ele contém a estrutura exata com todas as seções obrigatórias (visão, problema, objetivo, escopo, regras de negócio com IDs `RN-XX`, critérios de aceite Gherkin com IDs `[CA-XX]`, riscos), as condicionais (personas e fluxo com UI, permissionamento, integrações) e as opcionais (hierarquia Epic→Feature→PBI, diagrama de estados, ideias adiadas). A seção de respostas do solicitante (17) é obrigatória.

Recursos auxiliares:

- `references/gherkin-examples.md` — exemplos calibrados de cenários Gherkin com IDs cruzados, cobrindo caminho feliz, validação, erro de regra, concorrência, integração externa, esquemas com tabela e cenários condicionais por permissão. Inclui anti-padrões a evitar.
- `${CLAUDE_PLUGIN_ROOT}/stacks/dotnet/pipeline-example.md` — exemplo end-to-end (calibrado em .NET) da mesma demanda nas cinco fases; consultar para ver como as `RN-XX` e os `CA-XX` deste PRD viram estado de tela, tarefa de execução e finding de review.

Manter a hierarquia de headings e a ordem das seções. Seções que não se aplicam podem ser omitidas, **menos** as marcadas como obrigatórias.

**Cada fato uma vez.** A regra mora na `RN-XX`, o comportamento no `CA-XX`; fluxo, desvio, diagrama de estados e tela citam o ID e não reescrevem. A arquitetura da solução mora na proposta arquitetural: o PRD cita o `ADR-XX`.

## Fechamento antes de apresentar

Nenhum PRD é apresentado sem estas cinco conferências, feitas de fato:

1. **O pedido, frase a frase.** Reler o pedido original uma frase por vez: cada uma cai em um `RN-XX`/`CA-XX`, num item de fora do escopo ou numa pergunta. Frase que não cai em lugar nenhum é o requisito que some, porque ninguém adiante relê o pedido.
2. **Origem de cada regra.** Cada `RN-XX` e `CA-XX` aponta para uma frase do pedido ou uma resposta da seção 17. Sem origem, sai do PRD ou vira pergunta.
3. **Uma só leitura.** Cada `CA-XX` tem um único comportamento, valores concretos (código de status, mensagem, limite, não "rápido" nem "adequado") e resultado que dá para medir. Se admite duas leituras, resolver com o usuário ou dividir.
4. **Premissas fechadas.** Toda premissa vira pergunta respondida, delegada pelo usuário ("você decide", registrada como `delegada`) ou fora do escopo. Pergunta que é decisão do usuário nunca vira premissa para poupar uma rodada.
5. **Respostas ligadas.** Cada resposta da seção 17 cita o critério que a carrega.

Grande: rodar também a **leitura a frio**. Um sub-agente read-only recebe só o PRD (sem a conversa) e responde: o que um dev teria que adivinhar para implementar cada `CA-XX`; o que tem duas leituras; o que contradiz outra regra; o que o PRD pede e o pedido não pediu. No máximo cinco achados concretos; sem achado, nenhum. Cada achado vira ajuste ou pergunta ao usuário, e **corrigir é apagar ou perguntar antes de acrescentar regra**. Sem sub-agente, pular e dizer que não rodou.

Depois, passar o gate (`validate_prd.py`: o hook roda a cada gravação; sem hook, `python "${CLAUDE_PLUGIN_ROOT}/scripts/validate_prd.py" docs/prds/PRD-XXX-nome.md`) e **apresentar parando**: abrir com as perguntas que bloqueiam, depois os padrões que a skill escolheu para o usuário corrigir. Quando o usuário aprovar, escrever `**Aprovação:** AAAA-MM-DD — usuário: "as palavras dele"` e mudar o Status para Aprovado. Aprovação que o usuário não deu nunca se escreve.

## Atualizar um PRD existente

O PRD é documentação viva. Para mudar um PRD aprovado:

1. Ler o PRD inteiro e, com `python "${CLAUDE_PLUGIN_ROOT}/scripts/trace.py" --impact PRD-XXX/RN-XX` para cada regra que vai mudar, o que depende dela (cenários, tarefas, telas, ADRs, código, testes).
2. **Mudar só o que mudou, mantendo os IDs.** Regra ou cenário novo recebe o próximo número. Trocado vira `~~RN-05~~ (revogada por RN-09)`, com o texto original mantido. Nunca renumerar nem apagar. **Mudança que troca regra de outro PRD** marca a antiga lá, `~~RN-82~~ (revogada por PRD-005/RN-03)`, com uma linha no histórico dos dois; os dois voltam ao usuário para aprovação.
3. A mudança segue o mesmo fluxo: pergunta, resposta registrada na seção 17, fechamento, gate.
4. Registrar na seção 18 (versão, data, o que mudou, IDs). O Status volta a `Em revisão` até o usuário aprovar de novo, com as palavras dele.
5. **Dizer o efeito a jusante** sem editar o que é de outro dono: tarefas do plano (`planner-leanwork`), telas (`prototype-leanwork`) e ADRs (`architect-leanwork`) que citam o ID alterado.

## Ao entregar o PRD

Se o PRD descreve interface de usuário (tem personas, fluxos de interação, cenários com ator em tela), **sugerir** — sem executar — a fase de especificação de interface:

> Este PRD tem interface. Antes do plano de execução, a skill `prototype-leanwork` pode indexar o protótipo (se você já tiver) ou gerar um, mapeando cada tela contra as regras e cenários daqui. Isso faz o plano dimensionar melhor as tarefas de UI e permite ao review verificar se todos os estados de tela foram implementados. Rode com `/leanwork-sdd:prototype-leanwork` se fizer sentido.

Se o PRD **não** tem interface (integração, job, processamento, API pura), não sugerir nada — seguir direto para o plano.

A sugestão é convite, não etapa obrigatória. Ignorá-la não bloqueia o pipeline.

---

## Convenções Leanwork

- **Idioma:** todo o PRD em português (Brasil), incluindo títulos das seções, regras de negócio e Gherkin. Termos técnicos consagrados (API, endpoint, queue, webhook) podem permanecer em inglês.
- **Mermaid:** usar sempre que houver fluxo, máquina de estados ou arquitetura. Diagramas devem caber em uma tela — se ficar grande demais, quebrar em sub-fluxos.
- **Gherkin em PT-BR:** `Funcionalidade`, `Cenário`, `Dado`, `Quando`, `Então`, `E`, `Mas`. Não misturar com inglês.
- **Hierarquia Epic → Feature → PBI:** opcional, para quem cadastra o backlog no Azure DevOps. Quando pedida, segue a seção 6 do template; quando não, a seção sai e o PRD não perde nada — o comportamento está nas `RN-XX` e nos `CA-XX`.
- **Numeração de regras e cenários:** `RN-01`, `RN-02` para regras de negócio; `CA-01`, `CA-02` para cenários Gherkin (critérios de aceite). Essa numeração é o ponto de costura com o plano de execução: o planner referencia esses IDs nas tarefas (`Implementa: RN-03`, `Valida: CA-01`), permitindo rastrear do código até a regra de negócio original.
- **Referência cruzada com arquitetura:** quando uma regra ou cenário existe por causa de uma decisão arquitetural já tomada, citar o ADR correspondente entre parênteses (ex.: "RN-05: estoque decrementado atomicamente (ADR-002)").

## O que não incluir

- Estimativas (story points, horas, t-shirt sizing P/M/G).
- Complexidade técnica subjetiva.
- Detalhes de implementação que travem o dev (escolha de biblioteca específica, nome de classe, padrão de código). O PRD é "o quê" e "por quê" — o "como" fica com quem implementa.
- Cronograma ou prazo. Isso é planejamento, não requisito.

## Padrões de comportamento

**Quando o usuário cola uma conversa/transcrição como entrada:** extrair o que dá da conversa, identificar lacunas e fazer apenas as perguntas necessárias para completar. A conversa é fonte da busca: o que está nela não vira pergunta.

**Quando o usuário pede um PRD curto / leve:** ainda assim manter as seções obrigatórias, mas reduzir os opcionais. Nunca pular regras de negócio, critérios de aceite nem as respostas do solicitante — esses são o coração do PRD.

**Quando o usuário pede para revisar/melhorar um PRD existente:** se o PRD já foi aprovado, é "Atualizar um PRD existente". Se não, apontar o que está faltando comparado ao template antes de reescrever. Pedir confirmação se for fazer mudanças estruturais grandes.

**Quando a demanda é grande demais para um único PRD:** sugerir quebra em múltiplos PRDs (um por Feature ou por Epic), e explicar a razão da quebra.
