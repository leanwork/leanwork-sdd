# Template — Plano de Execução

Template completo a ser preenchido. Manter hierarquia de headings e ordem das seções. Seções não aplicáveis podem ser omitidas, exceto as marcadas como obrigatórias.

Para Manutenção, Correção e mudança Rápida, a variante curta está em `plan-template-quick.md` — critério de entrada em `SKILL.md`, seção "Trilhas curtas".

As cercas de quatro crases que delimitam o bloco abaixo são o envelope deste arquivo — não fazem parte do documento gerado. As cercas de três crases dentro dele fazem.

---

````markdown
# Plano de Execução: [Título da feature/demanda]

**PRD de referência:** [link ou caminho para o arquivo do PRD]
**Tipo:** [Completa / Evolução]
**Decisão arquitetural:** [nenhuma | ADR-XXX (nova) | ADR-XXX (substitui ADR-YYY)] *(o ADR já existe quando o plano nasce)*
**Cliente/Produto:** [Contoso / LeanOps / Projeto X / ...]
**Stack:** [linguagem, framework, banco de dados, frontend — ex.: Node.js/NestJS, PostgreSQL, React]
**Autor:** [nome]
**Data:** [AAAA-MM-DD]
**Status:** [Rascunho / Aprovado / Em execução / Concluído]
**Aprovação:** pendente *(só o usuário aprova; ao aprovar, escrever `AAAA-MM-DD — usuário: "as palavras dele"` e mudar o Status para Aprovado. O `/leanwork-execute` não parte de plano sem isso)*

---

## 1. Resumo executivo *(obrigatória)*

[1 parágrafo: o que vamos construir e qual a estratégia geral de quebra. Ex.: "Implementação incremental começando pela camada de domínio, expondo via API ao final, com feature flag para liberação controlada."]

## 2. Estratégia de entrega *(obrigatória)*

[Como esse plano será executado: tudo de uma vez? Em fases? Há feature flag? Há dark launch?]

**Modelo de entrega:** [única release / incremental por fase / atrás de feature flag]

**Critério geral de "pronto":** [o que precisa estar verdadeiro para considerar a feature inteira concluída. O genérico — testes passando, review aprovado, documentação atualizada — já está na Definition of Done do `CLAUDE.md` do projeto e não se repete aqui]

**Prontidão específica:** [só o que é próprio desta feature — migration destrutiva testada em ambiente espelhado, feature flag desligada por padrão, janela de deploy. Omitir se não houver]

## 3. Premissas e decisões *(obrigatória se houver)*

Listar premissas que afetam o plano. Cada premissa precisa ser explícita — se virar falsa, o plano muda.

> ⚠️ **Premissa:** [descrição da premissa]
> ⚠️ **Premissa:** [outra premissa]

Decisões técnicas relevantes já tomadas (referenciar ADR se houver):

- **Decisão:** [ex.: Usaremos um pipeline centralizado de handlers para comandos e queries] — *referência: ADR-007*

## Impacto *(obrigatória na trilha Evolução)*

- **Comprovado:** [o que o `trace.py --impact` devolveu e a mudança pode quebrar: regra, teste, tarefa — e o que se espera de cada um]
- **Suspeita:** [efeito que a leitura do código sugere e nenhum elo registra, com `arquivo:linha` | nenhuma]

## 4. Padrão de testes *(obrigatória)*

A régua que as tarefas seguem e que a review cobra. Vem, nesta ordem, do que o projeto documenta (`CLAUDE.md`, guia de contribuição, limiar de cobertura configurado), da amostra de 5 a 10 testes existentes (estilo, local, framework) e, sem nada disso, do padrão forte. O teste que já existe é piso, não teto. Comando sem fonte no repositório não entra: vira pergunta.

**Fonte:** [arquivos lidos — ex.: `CLAUDE.md`, amostra de `tests/` — ou "nenhuma; padrão forte"]

| Camada | Tipo | Profundidade esperada | Onde ficam | Comando |
|---|---|---|---|---|
| [ex.: Domínio / handler] | [unit] | [1:1 com os `CA`, todo ramo de regra, toda borda listada] | [`tests/Projeto.Tests/`] | [comando do repositório] |
| [ex.: Endpoint / integração] | [integration] | [caminho feliz, borda e erro de cada rota da tarefa] | [`tests/Projeto.IntegrationTests/`] | [comando] |
| [ex.: Entidade / configuração] | [nenhum] | [só o build] | — | [comando de build] |

Padrão forte, quando o projeto não documenta outro: regra de negócio coberta 1:1 pelos `CA` e por toda borda que o PRD lista; endpoint com caminho feliz, borda e erro; acesso a dados nos caminhos principais e no erro; entidade e configuração só pelo build.

## 5. Mapa de dependências *(obrigatória se houver mais de 5 tarefas)*

Diagrama mostrando a ordem natural de execução e o que bloqueia o quê. Cada seta é um `Depende de:` e cada `Depende de:` é uma seta — o `validate_plan.py` avisa quando os dois divergem.

```mermaid
graph TD
    T01[T-01 Fundação e migration] --> T02[T-02 CA-01 compra com sucesso]
    T02 --> T03[T-03 CA-03 compra concorrente]
    T02 --> T04[T-04 CA-02 limite por cliente]
    T03 & T04 --> T05[T-05 Liberação]
```

## 6. Fases *(obrigatória)*

Agrupar tarefas em fases lógicas. Uma fase é um conjunto de tarefas que entrega valor coerente e pode (em tese) ser interrompida sem deixar o sistema quebrado.

O padrão é a **fatia vertical**: cada tarefa fecha um ou mais `CA-XX` ponta a ponta, atravessando as camadas necessárias. Fases agrupam fatias por incremento de comportamento, não por camada. Exemplo de fases típicas:

- **Fase 1 — Fundação** *(horizontal, quando houver)*: estrutura que toda fatia usa e migrations iniciais
- **Fase 2 — Caminho feliz:** uma fatia por cenário principal (`CA-XX`), cada uma demonstrável ao final. Quando existir SPEC-UI, a fatia declara `Telas:` com os `UI-XX` e estados que implementa; componentes reutilizáveis da SPEC-UI viram tarefa própria, consumida pelas fatias
- **Fase 3 — Erros e bordas:** fatias pelos cenários de erro, limite e concorrência
- **Fase 4 — Liberação:** feature flag, observabilidade e o que a estratégia de entrega pedir

Fatia horizontal (uma camada por tarefa) só em três casos: fundação, migrations e refactor sequenciado como expandir → migrar → contrair. Ver `SKILL.md`, seção "Orientação da fatia", e Exemplo 6 de `task-examples.md`.

Adaptar conforme a natureza da feature. Manutenção, Correção e mudança Rápida têm plano de uma tarefa (`plan-template-quick.md`).

### Fase 1 — [nome da fase]

**Objetivo da fase:** [1 frase]

**Critério de conclusão da fase:** [o que precisa estar verdadeiro para fechar a fase]

---

#### T-01 — [Título curto e imperativo da tarefa]

- **Status:** Pendente
- **Bloqueio:** [motivo — só quando `Status: Bloqueado`; se vier de review, citar `R-XX (REVIEW-PLAN-XXX-T-XX-data)`. Omitir nos demais status]
- **Complexidade:** [Baixa / Média / Alta]
- **Depende de:** [nenhuma | T-XX, T-YY]
- **Implementa:** [RN-XX, RN-YY] *(regras de negócio do PRD que esta tarefa concretiza — vazio se for tarefa puramente estrutural)*
- **Valida:** [CA-XX, CA-YY] *(cenários Gherkin do PRD que ficarão verdes ao concluir — vazio se for tarefa preparatória)*
- **Decisões base:** [ADR-XX] *(decisões arquiteturais que esta tarefa materializa — opcional)*
- **Telas:** [UI-XX (estados)] *(telas e estados da SPEC-UI que esta tarefa implementa — apenas em tarefas de interface; omitir quando o projeto não tem SPEC-UI)*
- **Reaproveita:** [arquivo existente cujo padrão a tarefa segue, ex.: `src/Pedidos/CriarPedidoHandler.cs`] *(opcional — poupa exploração na execução; caminho que não existe gera aviso)*
- **Portas de mão única:** [nenhuma | o que é caro de reverter: migration, contrato público, schema, configuração de permissão — com o item concreto, ex.: `contrato público — rota POST /api/foo`] *(onde o código mora é decisão reversível, respondida pelas convenções do repositório e visível no diff — não listar arquivos)*

**Descrição:**
[O que essa tarefa faz, em 2-4 linhas. Explicar o "como" em alto nível — não código, mas direção. As regras de negócio implementadas já estão em **Implementa:**; aqui você pode aprofundar nuances de implementação.]

**Critério de aceite (testável):**
- [Critério 1 — verificável por teste ou inspeção objetiva]
- [Critério 2]

**Testes a escrever:**
- *Integration:* CA-01 — [o que se observa, com o valor concreto: "POST /api/foo com nome 'Ana' devolve 201 e grava 1 registro com nome 'Ana'"] — prova: `CA_01_nome_do_teste`
- *Unit:* [demais cenários da costura — ex.: "Validator rejeita nome vazio com a mensagem 'Nome obrigatório'"]
- *Não aplicável* só quando a camada não pede teste no Padrão de testes (ex.: criação de pasta, ajuste de namespace).

> Cada `CA-XX` de `Valida:` tem a sua linha de prova: o `CA`, a afirmação com o valor que o teste confere e o nome do teste, no padrão `CA_XX_descricao`. É a asserção que o implementador escreve e o reviewer cobra. Teste não se adia: "coberto na T-05" não vale — se a tarefa não consegue testar o que cria, a fronteira está errada (ver `SKILL.md`, "Teste não se adia").

**Riscos / pontos de atenção:**
- [ex.: "Tabela existente tem 2M de registros — migration precisa ser online"]
- [ex.: "Nome do campo conflita com palavra reservada em SQL Server — usar `[Order]` com escape"]

> **Vocabulário de status (fixo — os comandos dependem dele):** `Pendente` | `Em andamento` | `Concluído` | `Bloqueado`.
> Escrever exatamente essas palavras no campo `**Status:**` da tarefa, por extenso e sem emoji. `/leanwork-pipeline` e
> `/leanwork-trace` leem esse campo literalmente: qualquer outra grafia torna a tarefa invisível para eles.
> `Bloqueado` exige o campo `**Bloqueio:**` com o motivo. O plano não guarda histórico: quando e em que commit
> cada tarefa mudou é trilha do git.
> Referência canônica: `templates/id-conventions.md`.

---

#### T-02 — [...]

[mesma estrutura]

---

### Fase 2 — [nome da fase]

[mesma estrutura, começando da próxima tarefa T-NN]

## 7. Testes transversais *(opcional)*

Testes que não pertencem a uma tarefa específica mas precisam existir antes do fechamento da feature.

- [ ] **Smoke test end-to-end:** [descrição]
- [ ] **Teste de carga:** [se aplicável, com cenário e limite esperado]
- [ ] **Teste de regressão:** [áreas adjacentes que precisam ser revalidadas]

## 8. Rollback e contingência *(obrigatória se houver migration ou breaking change)*

[Plano de rollback caso a feature precise ser revertida em produção. Detalhar:
- Como reverter migrations (ou se são forward-only)
- Como desativar via feature flag
- Quais dados ficarão inconsistentes e como reconciliar]

## 9. Pontos de validação humana *(obrigatória)*

Tarefas onde o executor (especialmente se for agente de IA) DEVE parar e pedir confirmação antes de seguir:

- [ ] Após **T-XX** (migration criada) — revisar SQL gerado antes de aplicar em ambiente compartilhado
- [ ] Após **Fase N** (lógica de negócio pronta) — revisar regras implementadas com PO antes de expor via API
- [ ] Antes de **T-YY** (deploy em staging) — confirmar que feature flag está desligada por padrão

## 10. Questões em aberto *(opcional)*

Pontos que apareceram durante o planejamento e precisam ser resolvidos antes ou durante a execução.

- [ ] [pergunta] — *responsável: [nome]* — *bloqueia: T-XX*
- [ ] [pergunta] — *responsável: [nome]*

````
