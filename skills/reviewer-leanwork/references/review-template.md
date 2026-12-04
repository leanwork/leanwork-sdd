# Template — Relatório de Review

Dois templates: o do **round 1** e o dos **rounds seguintes** (2 e 3), mais curto. O relatório é proporcional aos findings: seção sem conteúdo sai, e não há preâmbulo de stack nem conclusão. Salvar como `docs/reviews/REVIEW-{PLAN-XXX}-{T-XX}-{data-iso}.md`, e o round seguinte com o sufixo `-round{N}`.

As cercas de quatro crases que delimitam cada bloco abaixo são o envelope deste arquivo, não fazem parte do documento gerado. As cercas de três crases dentro dele fazem.

## Round 1

````markdown
# Review: T-XX — [Título da tarefa, idêntico ao do plano]

> **Plano de referência:** [path do plano, ex.: `docs/plans/PLAN-001-flash-sales.md`]
> **PRD de referência:** [path do PRD, ex.: `docs/prds/PRD-001-flash-sales.md`]
> **Reviewer:** Claude (skill `reviewer-leanwork`)
> **Data:** [AAAA-MM-DD]
> **Round:** 1
> **Commit revisado:** [hash curto do último commit da branch que esta review leu — é de onde o round seguinte parte o delta]
> **Recomendação final:** [✅ Aprovado / ⚠️ Aprovado com ressalvas / ⛔ Bloqueado]

## Veredicto

[Uma a três frases: o que bloqueia, ou por que aprova.] **Findings:** X Bloqueante, Y Importante, Z Sugestão.

## Findings

Numerados `R-XX` a partir de `R-01`. Severidade sem finding sai do relatório.

### 🔴 Bloqueantes

#### R-01 — [Título curto descrevendo o problema]

- **Eixo:** [1. Aderência ao plano / 2. Rastreabilidade / 3. Aderência ao spec / 4. Cobertura de teste / 5. Qualidade do código / 6. Conformidade de interface]
- **Referência cruzada:** [RN-XX, CA-XX, ADR-XX, UI-XX se aplicável]
- **Evidência:** `src/Projeto/Foo/FooHandler.cs:45-52`
- **Descrição:** [O que está errado, com fragmento de código se ajudar]
- **Por quê é Bloqueante:** [viola RN-XX / não passa teste / risco real em produção]
- **Sugestão de correção:** [Direção concreta e defensável]

### 🟡 Importantes

#### R-02 — [...]

[Mesma estrutura]

### 🟢 Sugestões

#### R-03 — [...]

[Mesma estrutura, geralmente mais curta]

## Matriz de cobertura

| ID | Evidência (arquivo:linha) | Asserção | Status |
|---|---|---|---|
| RN-05 | `src/Projeto/Foo/FooHandler.cs:60` | `Assert.Equal(9, estoque.Quantidade)` | ✅ |
| CA-04 | `tests/FooHandlerTests.cs:112` | `Assert.Equal(9, estoque.Quantidade)` | ✅ |
| CA-06 | não encontrado — `grep -ri "CA-06\|cupom.*expirado" tests/` sem resultado | — | ❌ R-01 |

*Uma linha por `RN-XX` de `Implementa:` e por `CA-XX` de `Valida:`; em tarefa sem nenhum dos dois, uma linha por item de `Critério de aceite (testável):`. Linha com ✅ cita `arquivo:linha` e reproduz a asserção do teste: nome de teste declara intenção, não comportamento verificado. Linha não coberta (❌, ou ⚠️ quando parcial) aponta o `R-XX`.*

## Sensor de discriminação

**Busca:** round 1 — todos os pontos de decisão das `RN`/`CA` da tarefa, única busca ampla
**Risco:** [padrão | alto (dinheiro / auth / integridade de dados) — ferramenta da stack: nome ou "não há"]
**Isolamento:** [git worktree | cópia em diretório temporário]
**Resultado:** [N pontos enumerados — M mortos, S sobreviventes, C cobertos por outro ponto]

| # | Ponto (arquivo:linha) | RN/CA | Mutação aplicada | Morto? |
|---|---|---|---|---|
| 1 | `src/servico.ext:42` — condição de saldo | RN-05 | `x > 0` invertida para `x >= 0` | ✅ Morto |
| 2 | `src/servico.ext:58` — mesma guarda de saldo, reusada | RN-05 | — | ➖ Coberto por #1 |
| 3 | `src/handler.ext:15` — notificação obrigatória | CA-06 | Chamada a `notificar()` removida | ❌ Sobreviveu → R-01 |

*Uma linha por ponto enumerado, não só os sobreviventes: a lista inteira é o que prova que a busca foi exaustiva. Cada sobrevivente aponta o `R-XX` que gerou — sobrevivente em ponto de `RN`/`CA` da tarefa ou do piso de segurança é `Bloqueante`; com `—` na coluna RN/CA (rótulo, texto, `aria-*`, ordenação visual, constante que nenhuma `RN-XX` fixa) é `Importante`. Ponto do piso de segurança leva `Piso` na coluna, nunca `—`. O finding acusa a asserção fraca, não a mutação.*

*Quando o sensor não rodou (sem suíte executável, suíte vermelha, repositório em rebase, ambiente sem execução de código), manter a seção e escrever a razão no lugar da tabela. Ausência declarada é informação; seção omitida é silêncio que passa por aprovação.*

## Exemplos próprios *(omitir em tarefa sem `RN-XX` em `Implementa:`)*

**Isolamento:** [o mesmo do sensor | não rodou — motivo]

| # | RN | Exemplo tentado (valor que o PRD e os testes não citam) | Resultado |
|---|---|---|---|
| 1 | RN-05 | Saque de exatamente o saldo (fronteira do `>=`) | ✅ Regra se manteve |
| 2 | RN-07 | Lista de itens vazia | ❌ Quebrou → R-02 |

*Até duas `RN-XX` por tarefa. O exemplo é descartável e nunca vai para o repositório.*

## Cobertura por UI *(omitir quando a tarefa não tem `Telas:`)*

| Tela.estado | Implementado | Evidência |
|---|---|---|
| `UI-02.default` | ✅ | `src/Web/Checkout.tsx:20-60` |
| `UI-02.esgotado` | ❌ | Ver R-02 |

## Decisões arquiteturais *(omitir quando a tarefa não tem `Decisões base:`)*

| ADR | Implementação (arquivo:linha) | Conformidade |
|---|---|---|
| ADR-02 — lock pessimista | `src/Infra/EstoqueRepository.cs:40` | ✅ usa `WITH (UPDLOCK, ROWLOCK)` |

## Notas ao processo *(omitir quando não houver)*

- [Plano precisa de atualização, PRD ambíguo, ADR ausente, padrão emergente que não está no `CLAUDE.md` (sugerir `/leanwork-sdd:context-leanwork raiz`) ou `CLAUDE.md` desatualizado (sugerir `/leanwork-sdd:context-leanwork auditar`). Uma linha por nota.]
````

## Rounds seguintes (2 e 3)

O round seguinte confere os findings do anterior e o delta desde o `**Commit revisado:**` dele. Não repete a matriz inteira nem a busca ampla.

````markdown
# Review: T-XX — [Título da tarefa, idêntico ao do plano]

> **Plano de referência:** [path do plano]
> **Data:** [AAAA-MM-DD]
> **Round:** [2 / 3]
> **Commit revisado:** [hash curto do último commit da branch que esta review leu]
> **Recomendação final:** [✅ Aprovado / ⚠️ Aprovado com ressalvas / ⛔ Bloqueado]

## Veredicto

[Uma a três frases.] **Findings:** X Bloqueante, Y Importante, Z Sugestão.

## Round anterior

Comparação com `[REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD.md]` (commit revisado `[hash]`). A numeração recomeçou neste relatório: os `R-XX` da coluna abaixo são do round anterior.

| Item anterior | Status | Comentário |
|---------------|--------|------------|
| R-01 (round anterior) — Faltava teste CA-06 | ✅ Resolvido | `tests/CupomTests.cs:30` |
| R-02 (round anterior) — PII em log | ⚠️ Persiste | Ver R-01 deste round |

## Delta

`git diff --stat [commit revisado anterior]..task/PLAN-XXX-T-XX`: [N arquivos, +A / -R]. [Uma frase sobre o que o delta muda.]

## Findings

[Findings novos ou persistentes, na mesma estrutura do round 1, numerados a partir de `R-01`. Sem finding: "Nenhum."]

## Matriz de cobertura do delta *(omitir quando o delta não muda teste nem código de `RN`/`CA`)*

| ID | Evidência (arquivo:linha) | Asserção | Status |
|---|---|---|---|
| CA-06 | `tests/CupomTests.cs:30` | `Assert.Equal(StatusCupom.Expirado, resultado.Status)` | ✅ |

## Sensor do delta

**Busca:** round [N] — sobreviventes do round anterior e pontos de decisão novos do delta
**Isolamento:** [git worktree | cópia em diretório temporário]
**Resultado:** [N pontos — M mortos, S sobreviventes]

| # | Ponto (arquivo:linha) | RN/CA | Mutação aplicada | Morto? |
|---|---|---|---|---|
| 3 | `src/handler.ext:15` — notificação obrigatória | CA-06 | Chamada a `notificar()` removida | ✅ Morto |

## Decisão do usuário *(só no round 3 ou depois, quando o usuário aceita um `Bloqueante`)*

R-01 aceito como `Importante` depois do round 3. Motivo: [o que o usuário disse para aceitar]. Fala do usuário: "[a fala dele, entre aspas, como foi dita]".

*O finding continua `Bloqueante` no corpo, com a severidade que o verificador deu; esta seção é o que explica a recomendação `Aprovado com ressalvas`. Antes do round 3, a seção não existe: `Bloqueante` se corrige e se revisa de novo.*
````
