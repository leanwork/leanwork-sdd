# Convenções de IDs — Pipeline SDD Leanwork

Este documento é a referência única para os IDs usados pelo pipeline. Todas as seis skills (`architect-leanwork`, `prd-leanwork`, `prototype-leanwork`, `planner-leanwork`, `reviewer-leanwork`, `context-leanwork`) e os comandos que leem artefatos (`/leanwork-pipeline`, `/leanwork-trace`, `/leanwork-execute`, `/leanwork-review`) e os scripts de `scripts/` dependem deste padrão.

## Os seis tipos de ID

| ID | Significado | Onde nasce | Onde é referenciado |
|----|-------------|------------|---------------------|
| `ADR-XX` | Architecture Decision Record | Proposta arquitetural (seção 5) | PRD (regras, citações inline), Plano (campo `Decisões base`), Review (verificação de conformidade) |
| `RN-XX` | Regra de Negócio | PRD (seção 8) | PRD (passos Gherkin entre parênteses), Plano (campo `Implementa`), Review (cobertura por RN) |
| `CA-XX` | Critério de Aceite (cenário Gherkin) | PRD (seção 9, no nome do cenário) — em plano curto sem PRD, o bloco `Cenários` da própria tarefa | Plano (campo `Valida`), código de teste (nome do teste), Review (cobertura por CA) |
| `UI-XX` | Tela de interface | SPEC-UI (seção 3) | Plano (campo `Telas`), Review (cobertura por UI). Estados usam sufixo: `UI-02.erro` |
| `T-XX` | Tarefa de execução | Plano (cada tarefa numerada) | Outras tarefas (campo `Depende de`), mensagens de commit, Review (cada relatório referencia 1 tarefa) |
| `R-XX` | Finding de review (Review-XX) | Relatório de review | Round subsequente de review (referência a findings anteriores), histórico de qualidade |

## Regras de numeração

### Comuns aos seis

- **Numeração sequencial global** ao documento. `T-01`, `T-02`, ..., `T-NN` — **não** reiniciar a numeração por fase ou seção.
- **Largura mínima de 2 dígitos** com zero à esquerda (`RN-01`, `RN-02`, ..., `RN-10`, `RN-11`). Facilita ordenação alfabética e busca em editor.
- **Sem reúso**: uma vez que um ID foi atribuído, ele nunca é reciclado, mesmo que o item original seja revogado. Use marcação de revogação (ver abaixo). **Exceção: `R-XX`** — ver a regra específica adiante.
- **IDs persistem entre versões do documento**. Renumeração quebra o ciclo de rastreabilidade — se você precisar reorganizar, adicione novos IDs no final em vez de renumerar os existentes.

O namespace de um ID é o documento onde ele nasce. Para cinco dos seis tipos isso equivale ao projeto, porque existe um documento de cada — uma proposta arquitetural, um PRD, uma SPEC-UI, um plano. Relatórios de review são muitos: um por tarefa, mais um por round. Por isso `R-XX` é o único ID que se repete dentro do mesmo projeto e o único que precisa ser qualificado ao ser citado.

### Específicas

**ADR-XX**: máximo recomendado de 7-12 ADRs por proposta arquitetural. Se passar disso, provavelmente há decisões triviais entrando na lista — só decisões com trade-off real merecem ADR.

**RN-XX**: cada regra deve ser **verificável**. Se uma regra precisa de mais de um cenário Gherkin para ser provada, considere quebrar em duas regras.

**CA-XX**: aparece dentro do bloco Gherkin como `Cenário [CA-01]: nome do cenário`. Os colchetes são parte da sintaxe — não omitir. Numeração é global ao PRD, não por funcionalidade. **Em plano curto sem PRD** (`PRD de referência: nenhum`), o `CA-XX` nasce no plano, dentro do bloco `**Cenários:**` da tarefa, com a mesma sintaxe, e a numeração é local àquele plano.

**T-XX**: o padrão é a **fatia vertical** — a tarefa fecha um ou mais `CA-XX` ponta a ponta e cabe num ciclo de `/leanwork-execute` + `/leanwork-review` com a suíte verde ao final. Fatia horizontal, por camada, só para fundação, migrations e expandir → migrar → contrair. O tamanho se mede por comportamento — mais de um caminho feliz ou `CA-XX` de features distintas é sinal de tarefa grande demais —, não por tempo: o plano registra `Complexidade` qualitativa (`Baixa` / `Média` / `Alta`), nunca horas. Calibragem completa em `planner-leanwork/SKILL.md` e `planner-leanwork/references/task-examples.md`.

**UI-XX**: numeração sequencial global ao documento SPEC-UI. **Estados usam sufixo com ponto** (`UI-02.erro`, `UI-02.vazio`, `UI-02.carregando`), permitindo que o plano declare `Telas: UI-02 (default, erro)` e que o review verifique estado a estado. Tela removida mantém o ID marcado como removido — não reciclar.

**R-XX**: numeração sequencial por relatório (cada `REVIEW-PLAN-XXX-T-XX-*.md` começa do R-01). **Não** numeração global ao projeto. Round subsequente de review da mesma tarefa começa novo relatório com nova numeração; comparar com round anterior pela referência cruzada explícita na seção "Round anterior" do relatório, não pelos IDs.

**Fora do relatório de origem, citar sempre qualificado**: `R-01 (REVIEW-PLAN-001-T-04-2026-06-15)`. Vale para o plano, para a matriz de rastreabilidade e para a conversa — "resolvi o R-01" não identifica nada. Qualificar pela tarefa não basta: `R-01 de T-04` continua ambíguo assim que a T-04 tem dois rounds. Quando vários findings do mesmo relatório aparecem juntos, uma qualificação para o grupo resolve: `R-01, R-03 (REVIEW-PLAN-001-T-04-2026-06-15)`.

## Vocabulário de tipo do plano

O cabeçalho do plano traz `**Tipo:**` com um destes valores. Os três primeiros são planos curtos, de uma tarefa. `scripts/validate_plan.py` confere os campos de cada um; plano anterior, sem o campo, continua válido.

| Valor | Significado |
|-------|-------------|
| `Manutenção` | Nada muda para o usuário. Não cita `RN`/`CA`; traz `Comportamento preservado:` |
| `Correção` | O código descumpre uma regra escrita. Traz `Sintoma:`, `Causa:`, `Origem:` e `Falhou antes:` |
| `Rápida` | Um comportamento pequeno muda, com a regra atualizada no PRD |
| `Evolução` | Mudança média no que já existe: PRD atualizado e plano novo |
| `Completa` | Capacidade nova: PRD novo e plano |

## Vocabulário de status da tarefa

O campo `**Status:**` de cada `T-XX` no plano aceita **exatamente quatro valores**, escritos por extenso e sem emoji:

| Valor | Significado |
|-------|-------------|
| `Pendente` | Ainda não iniciada. Estado inicial de toda tarefa recém-planejada. |
| `Em andamento` | Iniciada e não concluída. |
| `Concluído` | Critérios de aceite atendidos e testes passando. |
| `Bloqueado` | Impedida por dependência, decisão em aberto ou finding Bloqueante de review. Exige o campo `**Bloqueio:**` com o motivo — e, se vier de review, `R-XX (REVIEW-...)`. |

Transições válidas: `Pendente → Em andamento → Concluído`. De qualquer estado é possível ir para `Bloqueado`, e de `Bloqueado` se volta ao estado anterior quando o impedimento cai.

**Este vocabulário é contrato, não estilo.** `/leanwork-pipeline` e `/leanwork-trace` leem o campo literalmente para descobrir o estado de execução — escrever `Done`, `✅`, `Feito` ou `OK` torna a tarefa invisível para os dois comandos e para `status.py` e `trace.py`. Desde a v1.10.0 o contrato tem gate: `scripts/validate_plan.py` reprova o plano com status fora dos quatro valores, antes de o planner apresentá-lo. O plano é a fonte de verdade do estado; um estado que o plano não declara não existe para o pipeline.

### Três eixos de status — não confundir

A palavra "Status" aparece em três lugares do pipeline, com vocabulários próprios. Quem lê os artefatos por busca textual precisa distinguir os três, porque `Concluído` e `Bloqueado` se repetem entre eles:

| Eixo | Onde fica | Valores |
|------|-----------|---------|
| **Documento** | Cabeçalho do plano, do PRD, da SPEC-UI | Plano: `Rascunho` / `Aprovado` / `Em execução` / `Concluído` (além de `Rascunho`, com a linha `**Aprovação:**`). PRD e SPEC-UI: `Rascunho` / `Em revisão` / `Aprovado` |
| **Tarefa** | Campo `**Status:**` dentro do bloco `#### T-XX` | `Pendente` / `Em andamento` / `Concluído` / `Bloqueado` |
| **Review** | Recomendação final do relatório | `Aprovado` / `Aprovado com ressalvas` / `Bloqueado` |

O status de tarefa só é válido **dentro do bloco de uma `T-XX`**. Uma ocorrência de `Status:` antes da primeira tarefa é status de documento e não deve ser lida como estado de execução.

Os emojis (✅ ⚠️ ⛔) permanecem legítimos como decoração de leitura em tabelas de cobertura e na recomendação final do review. No campo `**Status:**` da tarefa, não. Ao citar em prosa, qualificar de qual eixo se fala: `Status: Bloqueado` para a tarefa, `Recomendação: Bloqueado` para o review.

## Marcação de itens revogados

Quando uma decisão ou regra precisa ser revogada (não excluída), use a marcação:

```markdown
### ADR-003: ~~Usar Redis como cache distribuído~~ (revogada por ADR-009)

[manter o conteúdo original como histórico]
```

No PRD, a marca fica na linha que define o item: `- ~~RN-05~~ (revogada por RN-09): texto original`; no cenário, `Cenário [CA-03]: ~~nome~~ (revogada por CA-12)`. O texto entre parênteses é lido por script: `validate_ids.py` reprova tarefa ainda não concluída que cita item revogado, e só avisa quando o plano já está em execução e a tarefa não é a que vai rodar (`--task`).

Isso preserva o ID, mantém a rastreabilidade reversa e documenta a evolução do pensamento.

## Referências cruzadas

### Sintaxe padrão

Sempre que um documento citar um ID de outro documento, use **parênteses inline**:

- No PRD: `RN-05: estoque decrementado atomicamente (ADR-002)` — indica que a regra existe por causa da decisão arquitetural ADR-002
- No Gherkin: `Dado que existe oferta ativa (RN-03)` — indica que o passo valida a regra RN-03
- Na SPEC-UI: `UI-02.limiteExcedido` — estado derivado de `CA-05`, que valida `RN-03`
- No plano (tarefa T-07):
  - `Implementa: RN-03, RN-05` — esta tarefa concretiza essas regras
  - `Valida: CA-01, CA-03` — após essa tarefa, esses cenários ficam verdes
  - `Decisões base: ADR-002` — esta tarefa materializa essa decisão arquitetural
  - `Implementa: RN-03, PRD-003/RN-82` — regra de outro PRD leva o PRD de origem. Vale também em `Valida:`, na marca de revogação e no trailer `Refs:`
  - `Telas: UI-02 (default, limiteExcedido)` — telas e estados que a tarefa implementa

### Trailer de commit

O elo código → requisito vem do `git log`, não do plano. Todo commit de tarefa termina com o trailer `Refs:`, listando a `T-XX` e os IDs que ele fecha:

```
Implementa o saque dentro do saldo

Refs: PLAN-002/T-04, CA-01, CA-03
```

- Pelo menos uma `T-XX` é obrigatória; `RN-XX`, `CA-XX`, `ADR-XX` e `UI-XX` (com sufixo de estado) são opcionais
- **A `T-XX` leva o plano: `PLAN-002/T-04`.** A numeração recomeça a cada plano, e `T-04` sozinho serve a mais de uma tarefa. Num projeto com um plano só, `T-04` basta; com mais de um, o prefixo é obrigatório no `/leanwork-execute` e na review. Commit antigo sem prefixo continua lido: o `trace.py` infere o plano pelo arquivo `docs/plans/PLAN-*` que o commit alterou ou pelo único plano que tem aquela tarefa, e aponta o que sobrar como commit ambíguo
- `R-XX` não entra no trailer: a numeração é local ao relatório e não identifica nada sem o nome do arquivo
- Várias linhas `Refs:` são somadas; IDs separados por vírgula

`scripts/check_commit.py --message "<msg>"` verifica o trailer e, com `--plan`, que a `T-XX` existe no plano. Também funciona como hook `commit-msg` do git, sem depender de agente.

### Branch de tarefa

Cada `T-XX` é implementada numa branch própria, aberta a partir da branch base e integrada de volta só depois da review sem `Bloqueante`. A branch é o que delimita o diff que o verificador lê: sem ela, a review de uma tarefa enxerga tudo o que estiver pendente na árvore.

```
task/PLAN-002-T-04
```

- **O plano entra no nome** porque a numeração de `T-XX` recomeça a cada plano: `T-04` sozinho colide entre o PLAN-001 e o PLAN-002
- **IDs em maiúsculas**, como nos artefatos: a review identifica a tarefa procurando `T-\d+` no nome da branch
- **Branch base:** a que o `CLAUDE.md` da raiz declarar como branch de integração; sem declaração, a branch padrão do remoto (`git symbolic-ref --short refs/remotes/origin/HEAD`); sem remoto, `main` ou `master`, a que existir
- **Diff da tarefa:** `git diff <base>...task/PLAN-XXX-T-XX` — três pontos, a partir do ancestral comum, para que o que entrou na base depois não apareça como mudança da tarefa
- **Relatório de review:** o cabeçalho "Plano de referência" diz de qual plano é o `T-XX`; é por ele que o `trace.py` e o `status.py` separam as reviews de planos diferentes. O round seguinte conta só os relatórios do mesmo plano e, havendo colisão de nome na mesma data, usa o sufixo `-roundN`
- **Integração:** `git merge --no-ff`, para que cada tarefa fique como um merge identificável no `git log` da base. Push é do usuário

### Direção das setas

A rastreabilidade flui do macro ao micro:

```
ADR-XX (decisão arquitetural)
   ↓ justifica a existência de
RN-XX (regra de negócio)
   ↓ é provada por
CA-XX (cenário Gherkin)
   ↓ se manifesta em (quando há interface)
UI-XX (tela e estados)
   ↓ é implementada por
T-XX (tarefa de código)
   ↓ é validada por
R-XX (findings do review)
   ↓ é verificada por
Teste_CA-XX_* (no código)
```

Quando o `/leanwork-trace` percorre os artefatos, ele sobe e desce essa cadeia para identificar gaps.

## Convenções de nomenclatura de testes

Para fechar o último elo da cadeia, recomenda-se que testes automatizados carreguem o ID do CA que validam no próprio nome. Desde a 2.3.0 o nome nasce no plano, na linha de prova de cada `CA-XX` de `Valida:` (`CA-01 — <o que se observa> — prova: \`CA_01_descricao\``), e o `validate_plan.py` avisa quando ele foge do padrão (`CA_01` ou `CA-01` no nome). O padrão é o mesmo em qualquer stack — nome de teste no formato `CA_XX_descricao_do_cenario` (ou `RN_XX_descricao`, na Correção contra regra sem cenário), na convenção de nomenclatura de teste que o framework local usa:

```
// pseudocódigo — pattern válido em qualquer framework de teste
teste "CA_01_Cliente_compra_produto_em_flash_sale_com_sucesso":
    // arrange / act / assert

teste "CA_02_Compra_falha_quando_estoque_insuficiente":
    // ...
```

```typescript
// Jest / Vitest
describe('CA-01 — Cliente compra produto em flash sale com sucesso', () => {
    it('deve persistir pedido e decrementar estoque atomicamente', () => {
        // ...
    });
});
```

Para a versão com xUnit/C# real, ver `${CLAUDE_PLUGIN_ROOT}/stacks/dotnet/task-examples.md`, seção "Convenção de nomenclatura de testes".

`CA-01` existe em cada PRD, então o nome do teste sozinho não diz de qual. O caminho confiável do código para o documento é o commit: `trace.py --file CAMINHO[:LINHA]` segue o histórico até o trailer `Refs:` e dali para tarefa, cenário, regra, decisão e PRD.

Isso permite ao `/leanwork-trace` rodar um grep simples (`grep -r "CA-01" tests/`) e localizar rapidamente onde o cenário é tratado.

**O que o grep prova, e o que não prova.** Ele prova que o ID é **mencionado** em algum teste. Não prova que o teste verifica o cenário: o nome declara intenção, a asserção declara o que foi verificado, e as duas divergem com frequência — um `CA_04_Compra_decrementa_estoque` cujo corpo só confere `status == 200` passa no grep e não cobre nada. Por isso o eixo 4 do `reviewer-leanwork` exige `arquivo:linha` **e** a asserção reproduzida antes de marcar um `CA-XX` como coberto, e o gate `validate_review.py` reprova o relatório que marca sem os dois. A convenção de nome serve à navegação; a evidência de cobertura é a asserção.
