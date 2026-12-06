---
description: Executa uma tarefa do plano SDD numa branch própria, carregando o contexto declarado (RN/CA/ADR/UI), e encadeia a review num sub-agente; sem Bloqueante, integra a branch na base.
argument-hint: [T-XX | T-XX..T-YY | --continuo — opcional; se omitido, pega a próxima tarefa elegível]
allowed-tools: Read, Glob, Grep, Bash(python:*), Bash(git status:*), Bash(git branch:*), Bash(git switch:*), Bash(git diff:*), Bash(git log:*), Bash(git symbolic-ref:*), Bash(git add:*), Bash(git commit:*), Edit(docs/reviews/**), Agent
---

# Executar tarefa do plano SDD

Tarefa alvo: $ARGUMENTS

Este comando executa **uma** tarefa do plano, de ponta a ponta: abre a branch da tarefa, entrega a implementação a um sub-agente implementador, entrega a review a um sub-agente de contexto limpo e, sem `Bloqueante`, integra a branch na base. Ele existe para que a implementação carregue o mesmo contexto que o planejamento produziu — em vez de o agente reconstruir a intenção a partir do título da tarefa.

Com um intervalo (`T-03..T-07`) ou `--continuo`, executa várias tarefas em sequência, uma de cada vez, cada uma com o ciclo inteiro abaixo: ver "Modo contínuo", depois do Passo 8. Sem eles, executa uma tarefa só.

## O que fazer

### Passo 1 — Localizar o plano e a tarefa

1. Procurar o plano em `docs/plans/PLAN-*.md`. Se houver mais de um, perguntar qual — não escolher pelo mais recente.
2. Se `$ARGUMENTS` traz uma `T-XX`, usar essa tarefa. Se ela não estiver `Pendente`, avisar o estado atual e confirmar antes de seguir.
3. Se `$ARGUMENTS` está vazio, encontrar a primeira tarefa com `Status: Pendente` cujas dependências em `Depende de:` estejam **todas** com `Status: Concluído`. Se nenhuma for elegível, reportar o que está bloqueando e parar.
4. Se `$ARGUMENTS` traz um intervalo (`T-03..T-07`) ou `--continuo`, é o modo contínuo: a tarefa é escolhida pela regra do item 3, restrita ao intervalo (com `--continuo`, ao plano inteiro), e a seleção se refaz a cada tarefa ("Modo contínuo").

O vocabulário de status é fixo (`Pendente` / `Em andamento` / `Concluído` / `Bloqueado`) e está em `templates/id-conventions.md`. Ler o campo `**Status:**` de dentro do bloco `#### T-XX` — o `Status:` do cabeçalho do plano é status de documento, não de tarefa.

### Passo 2 — Carregar o contexto declarado pela tarefa

Abrir e ler na íntegra o que a tarefa referencia. **Não deduzir pelo título:**

- `Implementa:` → o PRD, cada `RN-XX` listado
- `Valida:` → o PRD, cada `Cenário [CA-XX]:` listado. No plano de trilha rápida (`PRD de referência: nenhum — trilha rápida`) não há PRD: os cenários estão no bloco `**Cenários:**` da própria tarefa
- `Decisões base:` → a proposta arquitetural, cada `ADR-XX`
- `Telas:` → a SPEC-UI, a tela e **cada estado** listado (campo ausente em projeto sem interface — não é lacuna)

Antes de ler, rodar o gate de rastreabilidade — sem hook, porque não depende de edição: `python "${CLAUDE_PLUGIN_ROOT}/scripts/validate_ids.py" docs/plans/PLAN-XXX-nome.md`. Se o `Bash` pedir confirmação apesar do `allowed-tools`, é regra mais larga nas settings do usuário (`permission-catalog.md`, "Sombra de prefixo entre baldes"): confirmar ou ajustar, nunca pular a validação.
Exit diferente de zero é PARE: cada `ERROR` é um ID citado que não existe na origem — reportar o gap e aguardar, sem inventar o ID. `WARN` não interrompe (origem ausente = verificação pulada, não aprovada).
Sem execução de código, conferir os IDs à mão e avisar no chat que a rastreabilidade não passou pelo gate automático (ver README, "Degradação silenciosa").

Ler também o `CLAUDE.md` da raiz e o do módulo afetado, se existirem — é onde estão as convenções que o review vai cobrar.

Se o `CLAUDE.md` tem a linha `Catálogo:` em `Segurança e desempenho`, o catálogo é critério da review. Ler `${CLAUDE_PLUGIN_ROOT}/<caminho do catálogo>/README.md` e os arquivos das áreas que a tarefa toca (endpoint, acesso a dados, chamada HTTP de saída, código assíncrono), pulando os códigos listados em `exceto`. Não ler o catálogo inteiro por padrão: tarefa que só mexe em consulta EF não precisa do arquivo de HttpClient.

### Passo 3 — Verificar pontos de validação humana

Conferir se a tarefa aparece na seção "Pontos de validação humana" do plano. Se aparecer, pedir confirmação explícita **antes de escrever qualquer código** e aguardar resposta.

Conferir também a linha `**Aprovado:**` no cabeçalho do plano (e do PRD, quando houver). Ausente, perguntar ao usuário se aprova o plano e **parar** até a resposta; com a resposta, escrever a linha com a data e a fala dele, nas palavras que ele usou. Nunca preencher a linha sem essa fala. Plano anterior à 2.3.0 pode não ter o campo: a pergunta é de uma vez só, e o `validate_plan.py` segue apenas avisando.

### Passo 4 — Abrir a branch e marcar início

A tarefa vive em `task/PLAN-XXX-T-XX`, aberta a partir da branch base — nome, base e diff em `templates/id-conventions.md`, seção "Branch de tarefa".

1. **Árvore limpa.** `git status --porcelain` sem arquivo rastreado modificado ou em stage. Se houver, parar e perguntar ao usuário se commita ou guarda as mudanças — não fazer `stash` nem descartar por conta própria: mudança alheia levada para a branch da tarefa entra no diff que o verificador lê. Arquivo não rastreado não bloqueia, mas não entra nos commits da tarefa
2. **Branch já existe** (`git branch --list task/PLAN-XXX-T-XX`): é retomada — trabalho interrompido ou review bloqueada. `git switch` para ela e seguir de onde o `Status:` e o último relatório em `docs/reviews/` indicam, sem recriar. Na retomada de review bloqueada, a tarefa continua `Bloqueado` enquanto a correção é feita: o Passo 7 não a muda para `Concluído`, e quem tira o bloqueio é o round seguinte sem `Bloqueante` (`/leanwork-review`, Passo 6)
3. **Branch nova:** `git switch -c task/PLAN-XXX-T-XX <base>`. Com a base atrás do remoto, avisar — atualizar a base é decisão do usuário

Só na branch nova, já nela, atualizar o campo `**Status:**` da tarefa para `Em andamento`. Isso torna a sessão recuperável: se o trabalho for interrompido, o próximo `/leanwork-pipeline` mostra onde parou em vez de sugerir a tarefa como se nada tivesse acontecido. Na retomada, o `**Status:**` não muda: o trabalho interrompido já está `Em andamento`, e a review bloqueada continua `Bloqueado`, como o item 2 e a tabela do Passo 5 esperam.

**Fallback — sem git.** Fora de um repositório git, seguir sem branch e avisar no chat que o diff da review não está isolado: o verificador vai ler a árvore inteira.

### Passo 5 — Despachar o implementador e implementar

Os Passos 5 a 7 rodam num **sub-agente novo**, o implementador, e não neste contexto. Este contexto, o orquestrador, fica com localizar a tarefa, os gates, a branch, a review e a integração. A implementação de cada tarefa (leituras, edições, saídas de teste) fica no contexto do implementador, e daqui só se vê o retorno curto dele.

**Payload do implementador.** Gerá-lo com o script e entregá-lo como saiu, junto com a instrução de seguir os Passos 5 a 7 deste arquivo (`${CLAUDE_PLUGIN_ROOT}/commands/leanwork-execute.md`) a partir de "Instruções do implementador", que incluem o contrato de retorno:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/review_payload.py" T-XX --plan docs/plans/PLAN-XXX-nome.md --implementador --base <base> --stack "<stack> — fonte: <fonte>"
```

A stack sai da cascata do Passo 3 de `/leanwork-review`. Sem stack identificada, o comando vai sem `--stack`, e o implementador a descobre no repositório. O payload traz a tarefa na íntegra, o texto de cada `RN`/`CA`/`ADR`/`UI` declarado, a branch e o `CLAUDE.md` da raiz. Exit 1 é PARE, como no gate de rastreabilidade. Na **correção de findings** da review, o implementador também é novo, e o payload leva `--round <N+1>`, onde N é o round cujo relatório traz os `R-XX` a corrigir. Esse relatório entra na íntegra em "Findings a corrigir".

O orquestrador acrescenta ao payload duas coisas, e só elas:

- os caminhos dos `CLAUDE.md` de módulo lidos no Passo 2 e a linha `Catálogo:`, quando houver. Antes da implementação não há diff, e o script só acha o da raiz
- a decisão do usuário que respondeu um `Precisa de decisão`, com a pergunta e a fala dele nas palavras que ele usou

Antes de despachar, guardar o commit atual da branch (`git log -1 --format=%h`). Despachar em **primeiro plano**, porque o passo seguinte depende do retorno. Os prompts de permissão do implementador chegam ao usuário normalmente.

**O orquestrador decide pelo retorno, sem ler o código.** Ele confere o que o retorno afirma com comandos que não abrem a implementação:

- **Commit:** com hash, `git log -1 --format=%h` igual a ele. `nenhum` só vale com `Precisa de decisão`, e aí o HEAD é o commit guardado antes do despacho. `Concluído` ou `Bloqueado` com `commit: nenhum` contradiz o Passo 7 e é divergência
- **Árvore:** `git status --porcelain` sem arquivo rastreado modificado. A exceção é o plano com `Precisa de decisão` e `commit: nenhum`, porque a marcação `Em andamento` do Passo 4 ainda não tem commit
- **Plano:** o `**Status:**` da tarefa é o esperado para o retorno:

| Retorno | Tarefa nova | Correção de review bloqueada | Correção de `Importante` |
|---|---|---|---|
| `Concluído` | `Concluído` | `Bloqueado` (quem o tira é o round seguinte) | `Concluído` |
| `Bloqueado` | `Bloqueado` | `Bloqueado` | `Bloqueado` |
| `Precisa de decisão` | `Em andamento` | `Bloqueado` | `Concluído` |

Com `Precisa de decisão`, o esperado é sempre o `**Status:**` que o plano tinha no despacho.

Divergência é PARE: mostrar ao usuário e não encadear a review. Com tudo conferido, mostrar ao usuário o retorno e o `git diff --stat <base>...task/PLAN-XXX-T-XX`, que é o que ele tem para confiar sem abrir o diff, e seguir:

- `Concluído`: Passo 8. Na correção de `Importante` pedida pelo Passo 7 de `/leanwork-review`, voltar para lá e integrar, sem novo round
- `Bloqueado`: parar, sem review, com o `motivo` no chat
- `Precisa de decisão`: perguntar ao usuário e, com a resposta, despachar um implementador novo com ela no payload. O orquestrador não responde no lugar do usuário

Se o código precisa de leitura para decidir, a decisão é do verificador (Passo 8) ou do usuário, não do orquestrador.

**Fallback — sem sub-agente.** Sem capacidade de sub-agente no ambiente, implementar inline os Passos 5 a 7 e **avisar no chat que o contexto da implementação não foi isolado**: ela fica toda neste contexto, e o verificador continua sendo o que separa autor de revisão.

#### Instruções do implementador

Daqui até o fim do Passo 7, as instruções são do implementador. Ler na íntegra os `CLAUDE.md` do payload e o dos diretórios que for tocar, e o catálogo como no Passo 2, quando o `CLAUDE.md` o adota.

**O implementador não pergunta ao usuário:** sub-agente não tem como. Onde estas instruções mandam perguntar ou confirmar com o usuário (regra que o PRD não cobre, porta de mão única não declarada, teste errado de verdade), ele para e devolve `Precisa de decisão` com a pergunta. No fallback inline, pergunta direto.

**Contrato de retorno.** Ao parar, por qualquer motivo, devolver só este bloco, sem narrativa da implementação:

```text
status: Concluído | Bloqueado | Precisa de decisão
commit: <hash curto do último commit na branch> | nenhum
testes: <comandos rodados> — <resultado, ex.: typecheck ok, 412 de 412>
critérios: <cada critério de aceite — atendido | não atendido>
fronteiras: <cada fronteira conferida — quebrou o teste | reforçado> | n/a
pergunta: <a decisão pedida, com as opções> (só com Precisa de decisão)
motivo: <o que impede concluir> (só com Bloqueado)
```

`Concluído` e `Bloqueado` seguem o Passo 7: plano atualizado e commitado na branch. Com `Precisa de decisão`, o `**Status:**` não muda, e o que já foi feito vai num commit na branch, com o plano junto, ou não há commit, se a pergunta veio antes do código.

Implementar o comportamento que a tarefa promete — os `CA-XX` de `Valida:` e os critérios de aceite. Onde o código mora segue as convenções do repositório e não precisa de justificativa. O que precisa é `**Portas de mão única:**`: tocar migration, contrato público, schema ou configuração de permissão que a tarefa não declara exige parar e confirmar com o usuário antes (pelo implementador, devolvendo `Precisa de decisão`) — porta de mão única não declarada é finding no review, e o reviewer vai encontrar.

Respeitar as decisões de `Decisões base:` mesmo quando houver abordagem que pareça melhor. Se a decisão parecer errada, é caso de ADR novo via `architect-leanwork`, não de divergir na implementação.

### Passo 6 — Escrever e rodar os testes

Escrever os testes de `Testes a escrever:` **antes** do código de produção da costura correspondente, quando praticável — ver o teste falhar primeiro é o que confirma que ele testa a coisa certa, não um teste que passaria mesmo vazio. Nomear cada um conforme `templates/id-conventions.md` — `CA_XX_descricao` para os que provam um cenário. É esse nome que fecha o elo `CA-XX → teste` para o `/leanwork-trace`.

Rodar o typecheck/build do projeto antes de rodar a suíte — erro de tipo não é falha de teste, é implementação incompleta, e roda mais rápido. Rodar os testes. **Não marcar nada como concluído com teste vermelho ou typecheck quebrado.**

**Autoverificação antes de commitar.** Verde não diz que o teste serve. Releia cada teste novo e confira:

- Asserta o resultado que o `CA-XX` ou o critério fixa, não só que o código rodou. Se passaria sob uma implementação plausivelmente errada, é a asserção rasa que o eixo 4 de `reviewer-leanwork` reprova; reescrever
- Traça a um `CA-XX` ou a um critério da tarefa. Teste sem âncora, ou que exercita a biblioteca em vez do comportamento, sai
- Confere o estado resultante, não a contagem de chamadas de um spy, quando o critério fala de estado
- Controle de interface: o teste faz o gesto (clica, preenche, envia) e confere o que a tela mostra depois; rótulo presente no markup não prova que funciona
- Nunca enfraquecer, pular ou apagar teste para fechar o verde. Teste errado de verdade vira pergunta ao usuário (pelo implementador, `Precisa de decisão`)

**Conferência das fronteiras.** Para cada limite da linha `*Fronteiras:*` da tarefa, trocar a constante ou o operador no código novo e ver o teste daquele limite quebrar. Sempre no scratch isolado, nunca na árvore do usuário: passos 1, 2, 3, 4, 5 e 6 de `${CLAUDE_PLUGIN_ROOT}/skills/reviewer-leanwork/references/discrimination-sensor.md`, uma troca por fronteira. Teste que não quebra é reforçado antes do commit. É o sensor da review em miniatura, restrito ao que o plano declarou: o verificador continua rodando o dele.

É conferência de quem implementou e não substitui a review: o veredicto continua do verificador.

### Passo 7 — Fechar o estado

Se os critérios de aceite estão todos atendidos e os testes passam:

1. Conferir cada item de `Critério de aceite (testável)` contra a implementação e a Definition of Done do `CLAUDE.md`, quando houver
2. Atualizar o campo `**Status:**` para `Concluído`. Na correção de review bloqueada, a tarefa continua `Bloqueado`: quem tira o bloqueio é o round seguinte sem `Bloqueante` (`/leanwork-review`, Passo 6)
3. Commitar na branch da tarefa o código, os testes e o plano. `git add` arquivo por arquivo, só o que a tarefa tocou — nunca `git add -A` ou `git add .`, que levam para o diff qualquer não rastreado que estava na árvore. A mensagem termina com o trailer `Refs:` — a `T-XX` e os `CA-XX` de `Valida:` (convenção em `templates/id-conventions.md`, seção "Trailer de commit") — e passa pelo gate antes do commit. Na correção de findings, o corpo lista os `R-XX` corrigidos com o relatório: `Corrige R-01, R-02 (REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD)`:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/check_commit.py" --message "<mensagem>" --plan docs/plans/PLAN-XXX-nome.md
```

O commit não pede confirmação pelo `allowed-tools`: é local, numa branch que só esta tarefa usa, e se desfaz trivialmente. Duas exceções: uma regra `ask` para `git commit` nas settings do projeto prevalece sobre o `allowed-tools` (`permission-catalog.md`, "Sombra de prefixo entre baldes"; é a pergunta 1 da Fase 2.5 do `context-leanwork`), e a liberação vale só até a próxima mensagem do usuário, então depois de uma pausa do modo contínuo, do ponto de validação humana ou de um `Precisa de decisão` o commit pode voltar a pedir confirmação. O plano não guarda data nem hash: a trilha de quando e onde a tarefa mudou é o `git log`.

Se **não** for possível concluir, usar `Status: Bloqueado`, registrar o motivo no campo `**Bloqueio:**` da tarefa, commitar o estado na branch e parar — sem review. Tarefa parcialmente feita marcada como `Concluído` é a inconsistência que o `/leanwork-trace` foi feito para achar — não criar uma de propósito.

### Passo 8 — Encadear a review

Com a tarefa `Concluído` e commitada, seguir direto para a review: Passos 1 a 7 de `${CLAUDE_PLUGIN_ROOT}/commands/leanwork-review.md`, com a `T-XX` e a branch já conhecidas. Lá estão o sub-agente verificador, o payload, o relatório, o veredicto e a integração na base — este comando não repete nada disso.

Quem implementou não decide se a implementação passou: o verificador é um contexto que não viu esta conversa. Duas regras seguram essa separação daqui:

- **O payload não leva o raciocínio da implementação.** Com o implementador em sub-agente, este contexto não o tem; no fallback inline, tem tudo em memória e vai querer explicar as escolhas. A lista do que não entra está no Passo 4 da review
- **O veredicto é o do verificador.** Ele grava o relatório, e o orquestrador não muda os `R-XX` nem a severidade que estão lá. Rebaixar um `Bloqueante` porque "o código está certo" é o autor revisando a si mesmo pela porta dos fundos — discordância vai para o chat, ao lado do relatório, e a decisão é do usuário

Não encadear a review quando a tarefa terminou `Bloqueado` por não ter sido possível concluí-la (Passo 7) ou quando a execução parou esperando confirmação do usuário. A correção de uma review bloqueada é feita por um implementador novo (Passo 5, com `--round`) e encadeia o round seguinte normalmente, com a tarefa ainda `Bloqueado`.

## Modo contínuo

Com intervalo (`/leanwork-execute T-03..T-07`) ou `--continuo`, o comando repete os Passos 1 a 8 para cada tarefa elegível, em ordem, uma de cada vez. Cada tarefa tem a própria branch, um implementador novo e um verificador novo, como numa invocação avulsa. Não há orçamento de N tarefas nem `/clear` obrigatório entre elas.

**Pré-condição: contextos isolados.** O modo só existe porque implementador e verificador rodam em sub-agentes e devolvem retorno curto: o implementador, o bloco do Passo 5; o verificador, veredicto, contagem por severidade e caminho do relatório (`/leanwork-review`, Passo 4). Sem capacidade de sub-agente, não há modo contínuo: executar só a primeira tarefa elegível, no fallback inline, e avisar no chat que a próxima pede `/clear` e nova invocação.

**Seleção.** Antes de cada tarefa, reler o plano e escolher pela regra do Passo 1, item 3, restrita ao intervalo: a primeira `Pendente` com todas as dependências `Concluído`. A seleção vem do plano, não da memória da conversa. Tarefa `Bloqueado` não é retomada pelo modo: a correção de uma review bloqueada acontece dentro da própria tarefa, round após round até o teto, e a tarefa que termina `Bloqueado` fica para o usuário.

O plano relido é o da base, e o estado de uma tarefa não integrada só existe na branch dela: na base, ela continua `Pendente`. Por isso, tarefa cuja `task/PLAN-XXX-T-XX` existe e não foi integrada (`git branch --no-merged <base>`) **não é elegível**, seja qual for o `**Status:**` na base. É o caso da que terminou `Bloqueado`, da que parou em conflito de merge e da que a saída 3 do teto deixou para uma tarefa nova. O estado real dela está em `git show task/PLAN-XXX-T-XX:<plano>`, e é ele que vai para o fim do modo, ao lado do que a bloqueia. O modo termina quando nenhuma tarefa do intervalo é elegível.

**Resumo por tarefa.** Ao fim de cada tarefa, registrar uma linha, neste formato fixo:

```text
T-XX — <Aprovado | Aprovado com ressalvas | Bloqueado> — <N> rounds — <docs/reviews/REVIEW-PLAN-XXX-T-XX-...md | sem relatório>
```

O caminho é o do relatório do último round. Tarefa que o implementador devolveu `Bloqueado` sai com `0 rounds — sem relatório`. A linha é o que o modo carrega de uma tarefa para a próxima: o retorno do implementador e o do verificador servem à decisão daquela tarefa e não são retomados depois. No fim, mostrar as linhas e, para cada tarefa do intervalo que não rodou, o que a bloqueia.

**Pausas.** O modo pausa e pergunta ao usuário sempre que a decisão é dele. São seis condições:

1. `Bloqueante` depois do round 3: as três saídas de "Teto de três rounds" em `/leanwork-review`
2. `Precisa de decisão` devolvido pelo implementador (Passo 5)
3. Tarefa listada em "Pontos de validação humana" do plano (Passo 3)
4. Porta de mão única que a tarefa não declara (Passo 5)
5. Conflito no merge de integração (`/leanwork-review`, Passo 7)
6. Suíte vermelha na base. Antes da primeira tarefa e depois de cada integração, rodar na base o comando de testes do projeto e guardar só o resultado (exit e linha de resumo): vermelho pausa, porque a próxima branch nasceria de uma base quebrada. O comando é o que o `CLAUDE.md` declarar ou, sem declaração, o que o implementador informou em `testes:`. Sem nenhum dos dois (projeto sem suíte), não há pausa, e o fim do modo avisa que a base não foi conferida

O orquestrador nunca toma no lugar do usuário uma decisão dessas, nem para não interromper o modo. Os PARE já previstos (gate com exit diferente de zero, árvore suja, divergência no retorno do implementador, relatório reprovado no gate) também pausam. Prompt de permissão (`git merge`) não é pausa do modo: chega ao usuário como numa invocação avulsa.

**Pausa não é fim.** Respondida a pergunta, aplicar a resposta (despachar o implementador com a decisão, rodar o round extra pedido, registrar a aceitação no relatório, deixar a tarefa `Bloqueado` com a tarefa nova apontada) e seguir para a próxima tarefa elegível, sem nova invocação. Depois de um conflito de merge, a tarefa fica fora da seleção até o usuário resolvê-lo e integrá-la: o conflito não se resolve no modo.

**Retomada em sessão nova.** O modo não guarda estado fora do plano e do git. Interrompida a sessão, `python "${CLAUDE_PLUGIN_ROOT}/scripts/status.py"` mostra a tarefa `Em andamento`, as `Bloqueado` e a próxima elegível; a mesma invocação, com o mesmo intervalo, continua de onde parou, e a tarefa `Em andamento` é retomada pela branch dela (Passo 4, item 2). Rodado na base, o `status.py` mostra a tarefa não integrada como `Pendente` com commit em branch de tarefa e pode contá-la como próxima elegível: pela regra de "Seleção", ela não é.

## O que NÃO fazer

- **Executar mais de uma tarefa por invocação sem intervalo ou `--continuo`.** Uma tarefa, uma branch, uma revisão. No modo contínuo também: as tarefas rodam uma de cada vez, cada uma com branch e review próprios. Se a próxima parecer trivial, ela ainda assim tem critério de aceite próprio e review próprio.
- **Implementar fora da branch da tarefa**, ou levar para ela mudança que a tarefa não fez. O diff da branch é o que o verificador lê.
- **Fazer push.** A integração é local; publicar é decisão do usuário.
- **Implementar regra de negócio que não está em nenhuma `RN-XX` da tarefa.** Se a implementação exigir uma decisão que o PRD não cobre, parar e apontar a lacuna — o PRD é que precisa mudar, não o código que precisa adivinhar.
- **Marcar `Concluído` com critério de aceite parcialmente atendido.** Usar `Bloqueado` com o motivo em `**Bloqueio:**`.
- **Reescrever o plano durante a execução.** Se a tarefa está mal dimensionada, apontar e sugerir revisar o plano via `planner-leanwork`. Executar uma tarefa diferente da planejada quebra a rastreabilidade silenciosamente.
- **Pular os testes porque "a mudança é pequena".** O critério de conclusão é o que está escrito na tarefa.

## Regra de ouro

O plano é a fonte de verdade do estado, e este comando é o único que o atualiza durante a execução. Um estado que o plano não declara não existe para o pipeline: `/leanwork-pipeline` e `/leanwork-trace` leem esse arquivo e nada mais. Deixar o plano desatualizado é mais custoso que não ter plano, porque os dois comandos passam a descrever um projeto que não existe.
