# Template — PRD (Product Requirement Document)

Template completo a ser preenchido. Manter hierarquia de headings e ordem das seções. Seções marcadas como obrigatórias não podem ser omitidas; opcionais podem.

As cercas de quatro crases que delimitam o bloco abaixo são o envelope deste arquivo — não fazem parte do documento gerado. As cercas de três crases dentro dele fazem.

---

````markdown
# PRD: [Título da demanda]

**Cliente/Produto:** [Contoso / LeanOps / Projeto X / ...]
**Tipo:** [Epic / Feature / PBI] *(só quando a seção 6 for usada)*
**Autor:** [nome]
**Data:** [AAAA-MM-DD]
**Status:** [Rascunho / Em revisão / Aprovado]
**Aprovação:** pendente *(só o usuário aprova; ao aprovar, escrever `AAAA-MM-DD — usuário: "as palavras dele"` e mudar o Status. O plano não parte de PRD sem isso)*

---

## 1. Visão geral *(obrigatória)*

[Até 2 linhas: o que é essa demanda, em linguagem que um dev novo entenderia em 30 segundos. O problema está na seção 2 e o resultado na 3; não repetir aqui.]

## 2. Problema e contexto *(obrigatória)*

**Problema:** [qual dor concreta isso resolve]

**Contexto atual:** [como funciona hoje, se já existe algo]

**Impacto de não fazer:** [o que acontece se ignorarmos essa demanda]

## 3. Objetivo *(obrigatória)*

[1 frase descrevendo o resultado esperado. Verbo no infinitivo: "Permitir que...", "Reduzir...", "Automatizar...".]

### Métricas de sucesso *(opcional)*

[Se houver: como mediremos se a demanda atingiu o objetivo. Ex.: "Redução de 30% no tempo de busca", "100% das bulas sincronizadas em até 24h".]

## 4. Escopo *(obrigatória)*

### 4.1. Dentro do escopo

- [item 1]
- [item 2]

### 4.2. Fora do escopo

Cada item com o motivo. O que o pedido não menciona e a skill acha útil não entra no PRD: vai para 4.3.

| Item | Motivo |
|---|---|
| [item 1] | [pedido expresso do usuário / decisão adiada / outro PRD] |

### 4.3. Ideias adiadas *(opcional)*

[O que surgiu na conversa e não faz parte desta demanda. Nada daqui tem RN nem CA.]

## 5. Personas e usuários impactados *(obrigatória se houver UI)*

| Persona | Papel | Como interage com a feature |
|---------|-------|----------------------------|
| [nome]  | [perfil] | [resumo] |

## 6. Hierarquia de entrega *(opcional — para quem cadastra no Azure DevOps)*

Sugestão de quebra em Epic → Feature → PBI. Sem Azure DevOps, omitir a seção: o comportamento já está nas seções 8 e 9.

- **Epic:** [nome do épico — abrange a demanda inteira e tipicamente entrega valor de negócio mensurável]
  - **Feature:** [feature 1 — entregável funcional coerente]
    - **PBI:** [PBI 1.1 — menor entregável com valor percebido, executável em até alguns dias]
    - **PBI:** [PBI 1.2]
  - **Feature:** [feature 2]
    - **PBI:** [PBI 2.1]

> Esta é uma sugestão de quebra. O Product Owner pode reorganizar conforme prioridade e capacidade do time.
>
> **PBI não é `T-XX`.** O PBI é unidade de backlog do Azure DevOps e costuma valer vários dias; a tarefa do plano de execução é uma fatia que fecha um ou mais `CA-XX` num ciclo de execução + review (`templates/id-conventions.md`). Um PBI vira várias `T-XX` quando o `planner-leanwork` decompõe.

## 7. Fluxos *(obrigatória se houver interação)*

### 7.1. Fluxo principal

```mermaid
flowchart TD
    A[Início] --> B{Decisão?}
    B -->|Sim| C[Ação A]
    B -->|Não| D[Ação B]
    C --> E[Fim]
    D --> E
```

[Descrição textual do fluxo, passo a passo. O fluxo mostra o caminho; o comportamento e a regra ficam nas `RN-XX` e nos `CA-XX`, citados aqui e não reescritos.]

### 7.2. Outros fluxos *(quando houver)*

Processos distintos do principal — ex.: confirmação assíncrona, importação noturna, aprovação. Um diagrama Mermaid por fluxo, com o mesmo formato do 7.1.

### 7.3. Desvios e erros

Um item por desvio, em uma linha, citando a regra e o cenário que o especificam: `- **[desvio]:** [o que acontece] (RN-XX, CA-XX)`. O comportamento detalhado está no Gherkin da seção 9 — aqui é o mapa. Desvio operacional sem cenário (integração fora do ar, arquivo que não chegou) entra também, e a falta de `CA-XX` fica visível.

## 8. Regras de negócio *(obrigatória)*

Numerar para facilitar referência cruzada nos critérios de aceite e no plano de execução. Quando uma regra existe por causa de uma decisão arquitetural, citar o ADR correspondente entre parênteses.

- **RN-01:** [descrição clara e verificável da regra]
- **RN-02:** [...] *(ADR-005)*
- **RN-03:** [...]

O que **nunca** pode acontecer (cobrar duas vezes, expor dado de outro cliente) também é `RN-XX`, redigida com "nunca" e com um `CA-XX` que tenta provocar a violação.

## 9. Critérios de aceite *(obrigatória)*

Em formato Gherkin, em português. Cada cenário recebe um ID `CA-XX` entre colchetes no nome, para ser referenciado por tarefas do plano de execução. Cada cenário deve ser independente e verificável.

```gherkin
Funcionalidade: [nome da funcionalidade]

  Cenário [CA-01]: [nome do cenário — o que está sendo validado]
    Dado que [contexto inicial] (RN-01)
    E [contexto adicional]
    Quando [ação do usuário ou evento]
    Então [resultado esperado] (RN-03)
    E [resultado adicional]

  Cenário [CA-02]: [outro cenário, ex.: caso de erro]
    Dado que [...]
    Quando [...]
    Então [...]
```

Cobrir pelo menos: caminho feliz, principais variações e os casos de erro mais prováveis. Ver `gherkin-examples.md` para exemplos calibrados.

## 10. Permissionamento *(obrigatória se houver controle de acesso)*

| Ação | Perfis autorizados | Observação |
|------|-------------------|------------|
| [ação] | [perfis]          | [se houver regra adicional] |

## 11. Integrações e dados *(obrigatória se aplicável)*

### 11.1. Sistemas envolvidos

- [Sistema X] — [tipo de integração: API REST, webhook, evento, fila, etc.]

### 11.2. Dados consumidos

[Quais dados a feature precisa ler, de onde vêm.]

### 11.3. Dados produzidos / persistidos

[O que será gerado, onde será armazenado.]

### 11.4. Comportamento externo *(obrigatória quando uma regra depende de sistema de terceiro)*

| Comportamento de que dependemos | Como foi verificado | Fonte |
|---|---|---|
| [ex.: o gateway devolve a mesma cobrança quando a chave de idempotência se repete] | [sandbox / teste / documentação / assumido] | [link, caminho do teste ou quem afirmou] |

Linha `assumido` entra também em Riscos.

### 11.5. Eventos *(opcional)*

[Eventos disparados/consumidos, com nome e payload conceitual.]

## 12. Diagrama de estados *(opcional)*

Incluir quando a entidade principal tiver ciclo de vida não-trivial (ex.: pedido, ticket, contrato).

```mermaid
stateDiagram-v2
    [*] --> Rascunho
    Rascunho --> EmRevisao: enviar
    EmRevisao --> Aprovado: aprovar
    EmRevisao --> Rascunho: rejeitar
    Aprovado --> [*]
```

## 13. Restrições e premissas *(opcional)*

A arquitetura da solução mora na proposta arquitetural; este PRD cita o `ADR-XX` quando uma regra depende de uma decisão e não desenha componentes.

- **Restrição:** [ex.: deve funcionar offline, deve responder em <500ms, etc.]
- **Premissa:** [só enquanto o PRD é rascunho, marcada `> ⚠️ **Premissa:** ...`. Antes de aprovar, cada uma vira pergunta respondida, delegada (na seção 17) ou item de fora do escopo; PRD aprovado não tem premissa aberta]

## 14. Riscos e dependências *(obrigatória)*

| Tipo | Descrição | Mitigação / Plano |
|------|-----------|-------------------|
| Risco | [descrição] | [como mitigamos] |
| Dependência | [item ou time] | [status / plano B] |

## 15. Questões em aberto *(opcional)*

Lista de pontos que precisam ser definidos antes ou durante a execução. Cada item tem um responsável. Em PRD aprovado, o que sobrar aqui é aviso do gate: decisão do usuário não se deixa em aberto.

- [ ] [pergunta] — *responsável: [nome]*
- [ ] [pergunta] — *responsável: [nome]*

## 16. Referências *(opcional)*

- [Link para conversa, e-mail, mockup, documento relacionado]

## 17. Respostas do solicitante *(obrigatória)*

O primeiro elo da rastreabilidade: o que o usuário disse, nas palavras dele, e o critério que carrega cada resposta. Registrar no turno em que a resposta chega. Cada trecho de uma resposta (uma regra, um valor, uma recusa) é carregado por um `RN-XX` ou `CA-XX`; trecho que nenhum carrega é lacuna, não resumo. Resposta "você decide" vira linha `delegada`, com o padrão escolhido. Sem perguntas: `nenhuma - sem perguntas`.

- P1 [pergunta em poucas palavras]: "[resposta literal]" → RN-XX, CA-XX
- P2 [pergunta]: "você decide" → delegada: [padrão escolhido e motivo]
- P3 [pergunta]: "[isso fica de fora]" → fora do escopo

## 18. Histórico de mudanças

Uma linha por mudança depois da primeira aprovação. O PRD é atualizado, não refeito: os IDs persistem e a `RN-XX` ou o `CA-XX` trocado vira `~~RN-05~~ (revogada por RN-09)`, com o texto original mantido.

| Versão | Data | O que mudou | IDs | Aprovação |
|---|---|---|---|---|
| 1.0 | [AAAA-MM-DD] | PRD inicial | RN-01 a RN-NN | [AAAA-MM-DD — usuário: "..."] |
- [Link para proposta arquitetural, se houver: `docs/architecture/proposta-arquitetural.md`]
````
