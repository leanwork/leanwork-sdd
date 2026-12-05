# Review: T-09 — Implementador em sub-agente, com contrato de retorno

> **Plano de referência:** `docs/plans/PLAN-004-agilidade-pipeline.md`
> **Data:** 2026-12-05
> **Round:** 2
> **Commit revisado:** d3fd203
> **Recomendação final:** ⚠️ Aprovado com ressalvas

## Veredicto

A correção resolve os cinco findings do round 1. A conferência do retorno agora usa uma tabela de status esperado, as instruções e o contrato ficaram abaixo do marcador do implementador, o `CLAUDE.md` de módulo é repassado, a correção de `Importante` volta à integração e a origem da stack foi apontada. O código novo da tabela deixou dois furos no ponto de decisão do critério 2. Nenhum deles é Bloqueante, porque um falha de forma segura e o outro cobre um caminho estreito. **Findings:** 0 Bloqueante, 2 Importante, 0 Sugestão.

## Round anterior

Comparação com `REVIEW-PLAN-004-T-09-2026-12-05.md` (commit revisado `691007d`). A numeração recomeçou neste relatório. Os `R-XX` da coluna abaixo são do round anterior.

| Item anterior | Status | Comentário |
|---------------|--------|------------|
| R-01 (round anterior): a conferência diverge por construção em `Precisa de decisão` e na correção de `Bloqueante` | ✅ Resolvido | `commands/leanwork-execute.md:79-87`. A igualdade literal virou a tabela "Retorno × Status esperado", com uma coluna para a correção de review bloqueada (`Concluído`/`Precisa de decisão` → `Bloqueado`). Com `commit: nenhum`, o hash esperado é o commit guardado antes do despacho (`:75`, `:79`), e o plano não commitado é exceção da árvore (`:80`). No `Precisa de decisão` com código, o implementador commita "com o plano junto" (`:117`). Os dois fluxos do round 1 deixam de dar PARE. Ficou um caso residual, que é a correção de `Importante`: ver R-01 deste round |
| R-02 (round anterior): as instruções do implementador ainda mandam perguntar ao usuário | ✅ Resolvido | O marcador agora é um título (`:99`, "#### Instruções do implementador"). A regra geral está em `:103` ("ele para e devolve `Precisa de decisão` … No fallback inline, pergunta direto"). O contrato foi para baixo do marcador (`:105-117`), e o despacho manda seguir "a partir de 'Instruções do implementador', que incluem o contrato de retorno" (`:62`). Os pontos específicos foram ajustados em `:119` e `:135` |
| R-03 (round anterior): o `CLAUDE.md` do módulo não chega ao implementador | ✅ Resolvido | `:70-72`: o orquestrador acrescenta "os caminhos dos `CLAUDE.md` de módulo lidos no Passo 2 e a linha `Catálogo:`", e a exceção à regra do acréscimo ficou explícita ("duas coisas, e só elas"). `:68` agora diz "o `CLAUDE.md` da raiz", igual ao que `review_payload.py:276-290`/`:447` entrega com `changed` vazio. Em `:101`, o implementador também lê o `CLAUDE.md` "dos diretórios que for tocar" |
| R-04 (round anterior): a correção de `Importante` cai no roteamento que encadeia review nova | ✅ Resolvido | `:91`: "Na correção de `Importante` pedida pelo Passo 7 de `/leanwork-review`, voltar para lá e integrar, sem novo round". `:147`: o corpo do commit de correção leva `Corrige R-01, R-02 (REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD)`, como `commands/leanwork-review.md:132` exige |
| R-05 (round anterior): o execute pede `--stack` sem passo que descubra a stack | ✅ Resolvido | `:68`: "A stack sai da cascata do Passo 3 de `/leanwork-review`. Sem stack identificada, o comando vai sem `--stack`, e o implementador a descobre no repositório" |

## Delta

`git diff --stat 691007d..task/PLAN-004-T-09`: 3 arquivos, +131 / -22 (`commands/leanwork-execute.md`, `docs/plans/PLAN-004-agilidade-pipeline.md` e o relatório do round 1). O delta reescreve a conferência do retorno no Passo 5 com o commit guardado, a exceção da árvore e a tabela de status. Ele também cria a seção "Instruções do implementador" com o contrato, acrescenta o `CLAUDE.md` de módulo ao payload e o vínculo `Corrige R-XX` no Passo 7. No plano, a T-09 passa a `Bloqueado` com `**Bloqueio:** R-01 (REVIEW-PLAN-004-T-09-2026-12-05)`, o que bate com `/leanwork-review` Passo 6 e com `:146`. Os três commits passam no `check_commit` (0 erro, 0 aviso).

## Findings

### 🟡 Importantes

#### R-01 — `Precisa de decisão` na correção de `Importante` diverge da tabela e dá PARE espúrio

- **Eixo:** 1. Aderência ao plano
- **Referência cruzada:** Critério de aceite 2 ("O orquestrador decide pelo retorno e pelo veredicto, sem ler o código implementado"). Descrição da T-09: as correções de findings "seguem o mesmo caminho"
- **Evidência:** `commands/leanwork-execute.md:83` e `:87`, contra `commands/leanwork-execute.md:117` e `commands/leanwork-review.md:122` e `:132`
- **Descrição:** A tabela junta "Tarefa nova ou correção de `Importante`" numa coluna só e espera `Em andamento` para `Precisa de decisão` (`:87`). Na correção de `Importante`, porém, a tarefa já está `Concluído`. O Passo 7 do execute a deixou assim, e `Aprovado com ressalvas` "não muda o estado da tarefa" (`leanwork-review.md:122`); quando a aprovação vem depois de um round bloqueado, o Passo 6 da review a volta a `Concluído`. O Passo 4 do execute, que marcaria `Em andamento`, não roda nesse caminho, porque o despacho vem do Passo 7 da review e cobre só os Passos 5 a 7. Com `Precisa de decisão`, "o `**Status:**` não muda" (`:117`), então o plano diz `Concluído` e a tabela espera `Em andamento`. Resultado: divergência, PARE. E `leanwork-review.md:132` prevê justamente esse caso ("`Importante` que não dá para corrigir sem decisão do usuário … **pausa**: mostrar o finding e perguntar"). O fluxo previsto, que era perguntar e despachar um implementador novo com a resposta (`:93`), vira uma divergência mostrada ao usuário.
- **Por que é Importante, não Bloqueante:** é o mesmo defeito do R-01 do round anterior, mas num só subcaminho (correção de `Importante` com pergunta) e com falha segura: para e mostra ao usuário, sem integrar nada errado.
- **Sugestão de correção:** separar a correção de `Importante` numa coluna própria (`Concluído` → `Concluído`, `Bloqueado` → `Bloqueado`, `Precisa de decisão` → `Concluído`). Outra saída é escrever a regra geral: com `Precisa de decisão`, o status esperado é o que o plano tinha no despacho.

#### R-02 — `commit: nenhum` é aceito com qualquer `status`, e um `Concluído` sem commit passa pela conferência

- **Eixo:** 1. Aderência ao plano
- **Referência cruzada:** Critério de aceite 2. Risco declarado na T-09 ("O retorno precisa trazer o suficiente para confiar sem abrir o diff")
- **Evidência:** `commands/leanwork-execute.md:79-80`, contra `commands/leanwork-execute.md:117`, `:147` e `:75`
- **Descrição:** O contrato só legitima `commit: nenhum` com `Precisa de decisão` antes do código. `Concluído` e `Bloqueado` "seguem o Passo 7: plano atualizado e commitado na branch" (`:117`). A conferência, porém, não amarra o `nenhum` ao `status`. "Com `nenhum`, o commit guardado antes do despacho" (`:79`) e a exceção "o plano com `commit: nenhum`" (`:80`) valem para qualquer retorno. Um caminho plausível: o usuário nega o prompt do `git commit` (`:75`), e o implementador devolve `status: Concluído`, `commit: nenhum`, com o plano editado para `Concluído` sem commit e o código só em arquivos novos, não rastreados. O HEAD bate com o commit guardado, o `git status --porcelain` só mostra o plano (dentro da exceção) e o plano diz `Concluído`, que é o esperado. Tudo confere, e o orquestrador segue para o Passo 8 com nada commitado na branch. A review fica com um diff vazio ou sem a implementação, e a conferência que existe para o orquestrador confiar sem abrir o diff aprova um retorno que contradiz o contrato.
- **Por que é Importante, não Bloqueante:** o furo pede uma combinação específica (commit negado ou esquecido, só arquivos novos), e o verificador do Passo 8 tende a pegar o diff vazio. Mesmo assim, é o ponto de decisão novo do delta que realiza o critério 2.
- **Sugestão de correção:** em `:79-80`, restringir o `nenhum` e a exceção do plano a `status: Precisa de decisão`. `Concluído` ou `Bloqueado` com `commit: nenhum` é PARE.

## Matriz de cobertura do delta

| ID | Evidência (arquivo:linha) | Asserção | Status |
|---|---|---|---|
| Critério 1 — payload e contrato com os três `status` | `commands/leanwork-execute.md:62-73` e `:105-117` | "devolver só este bloco … `status: Concluído \| Bloqueado \| Precisa de decisão`"; payload por `review_payload.py … --implementador --base <base> --stack …`, mais os dois acréscimos declarados | ✅ |
| Critério 2 — decide pelo retorno e pelo veredicto, sem ler o código | `commands/leanwork-execute.md:77-95` | "Ele confere o que o retorno afirma com comandos que não abrem a implementação", com a tabela de status esperado. Restam o subcaminho da correção de `Importante` com pergunta e o `nenhum` sem amarra ao `status` | ⚠️ R-01, R-02 |
| Critério 3 — sem sub-agente, inline com aviso | `commands/leanwork-execute.md:97`, `:103` | "implementar inline os Passos 5 a 7 e **avisar no chat que o contexto da implementação não foi isolado**"; "No fallback inline, pergunta direto" | ✅ |

*A tarefa não tem `RN` nem `CA`, e o delta não mexe em teste. A matriz traz uma linha por critério de aceite porque o delta reescreve o trecho que realiza o critério 2. A coluna "Asserção" reproduz o trecho de instrução que atende o critério.*

## Sensor do delta

**Busca:** round 2. Alvos seriam os sobreviventes do round anterior e os pontos de decisão novos do delta.
**Isolamento:** não aplicável. Nenhum scratch foi criado e nada foi escrito.
**Resultado:** sensor sem alvo executável. O round 1 não teve alvo nem sobreviventes ("sensor sem alvo declarado"). O delta (`commands/leanwork-execute.md`, `docs/plans/PLAN-004-agilidade-pipeline.md`, `docs/reviews/REVIEW-PLAN-004-T-09-2026-12-05.md`) é só markdown, sem código executável novo e sem suíte que o cubra. A tarefa declara "Testes a escrever: Não aplicável — instrução em markdown; a verificação é a execução no piloto". Não há o que mutar nem runner que mate um mutante (`discrimination-sensor.md`, passo 3). Os pontos de decisão novos do delta, que são a tabela de status, a regra do commit guardado e a exceção da árvore, foram avaliados por leitura (litmus), simulando cada combinação de retorno × tipo de despacho × `commit`. É daí que saíram o R-01 e o R-02.

## Notas ao processo

- O repositório continua sem `CLAUDE.md`. No eixo 5, só o piso de segurança foi avaliado, e não há segredo nem PII no delta.
- Fora do delta, só para registro (pré-existente, não é finding): `commands/leanwork-execute.md:54` manda marcar `Em andamento` "já na branch" sem excetuar a retomada de review bloqueada, que `:51` diz continuar `Bloqueado`. A coluna "Correção de review bloqueada" da tabela depende de `:51` prevalecer. Vale a T-10, que herda essa conferência no modo contínuo, deixar a exceção explícita em `:54`.
