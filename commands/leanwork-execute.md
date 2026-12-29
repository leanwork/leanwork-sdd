---
description: Executa uma tarefa do plano SDD numa branch própria, carregando o contexto declarado (RN/CA/ADR/UI), e encadeia a review num sub-agente; sem Bloqueante, integra a branch na base.
argument-hint: [T-XX — opcional; se omitido, pega a próxima tarefa elegível]
allowed-tools: Read, Glob, Grep, Bash(python:*), Bash(git status:*), Bash(git branch:*), Bash(git switch:*), Bash(git diff:*), Bash(git log:*), Bash(git symbolic-ref:*), Bash(git add:*), Edit(docs/reviews/**), Bash(claude -p "/code-review:*), Agent
---

# Executar tarefa do plano SDD

Tarefa alvo: $ARGUMENTS

Este comando executa **uma** tarefa do plano, de ponta a ponta: abre a branch da tarefa, implementa neste contexto, entrega a review a um sub-agente de contexto limpo e, sem `Bloqueante`, integra a branch na base. Ele existe para que a implementação carregue o mesmo contexto que o planejamento produziu — em vez de o agente reconstruir a intenção a partir do título da tarefa.

## O que fazer

### Passo 1 — Localizar o plano e a tarefa

1. Procurar o plano em `docs/plans/PLAN-*.md`. Se houver mais de um, perguntar qual — não escolher pelo mais recente.
2. Se `$ARGUMENTS` traz uma `T-XX`, usar essa tarefa. Se ela não estiver `Pendente`, avisar o estado atual e confirmar antes de seguir.
3. Se `$ARGUMENTS` está vazio, encontrar a primeira tarefa com `Status: Pendente` cujas dependências em `Depende de:` estejam **todas** com `Status: Concluído`. Se nenhuma for elegível, reportar o que está bloqueando e parar.

O vocabulário de status é fixo (`Pendente` / `Em andamento` / `Concluído` / `Bloqueado`) e está em `templates/id-conventions.md`. Ler o campo `**Status:**` de dentro do bloco `#### T-XX` — o `Status:` do cabeçalho do plano é status de documento, não de tarefa.

**O plano tem de estar aprovado.** Rodar `python "${CLAUDE_PLUGIN_ROOT}/scripts/validate_plan.py" docs/plans/PLAN-XXX-nome.md --execute`. Exit diferente de zero é PARE: plano sem `**Aprovação:**` com as palavras do usuário não se executa — apresentar o plano e pedir a aprovação pela `planner-leanwork`, sem escrever a linha por ele. Plano já em execução, anterior a esta regra, recebe só `WARN`: seguir e mencionar no chat.

### Passo 2 — Carregar o contexto declarado pela tarefa

Abrir e ler na íntegra o que a tarefa referencia. **Não deduzir pelo título:**

- `Implementa:` → o PRD, cada `RN-XX` listado
- `Valida:` → o PRD, cada `Cenário [CA-XX]:` listado. Com `PRD de referência: nenhum` não há PRD: os cenários estão no bloco `**Cenários:**` da própria tarefa
- `Decisões base:` → a proposta arquitetural, cada `ADR-XX`
- `Telas:` → a SPEC-UI, a tela e **cada estado** listado (campo ausente em projeto sem interface — não é lacuna)

Antes de ler, rodar o gate de rastreabilidade — sem hook, porque não depende de edição: `python "${CLAUDE_PLUGIN_ROOT}/scripts/validate_ids.py" docs/plans/PLAN-XXX-nome.md --task T-XX`. Se o `Bash` pedir confirmação apesar do `allowed-tools`, é regra mais larga nas settings do usuário (`permission-catalog.md`, "Sombra de prefixo entre baldes"): confirmar ou ajustar, nunca pular a validação.
Exit diferente de zero é PARE: cada `ERROR` é um ID citado que não existe na origem, ou que foi revogado — reportar o gap e aguardar, sem inventar o ID. `WARN` não interrompe (origem ausente = verificação pulada, não aprovada).
Sem execução de código, conferir os IDs à mão e avisar no chat que a rastreabilidade não passou pelo gate automático (ver README, "Degradação silenciosa").

Ler também o `CLAUDE.md` da raiz e o do módulo afetado, se existirem — é onde estão as convenções que o review vai cobrar.

Se o `CLAUDE.md` tem a linha `Catálogo:` em `Segurança e desempenho`, o catálogo é critério da review. Ler `${CLAUDE_PLUGIN_ROOT}/<caminho do catálogo>/README.md` e os arquivos das áreas que a tarefa toca (endpoint, acesso a dados, chamada HTTP de saída, código assíncrono), pulando os códigos listados em `exceto`. Não ler o catálogo inteiro por padrão: tarefa que só mexe em consulta EF não precisa do arquivo de HttpClient.

### Passo 3 — Verificar pontos de validação humana

Conferir se a tarefa aparece na seção "Pontos de validação humana" do plano. Se aparecer, pedir confirmação explícita **antes de escrever qualquer código** e aguardar resposta.

### Passo 4 — Abrir a branch e marcar início

A tarefa vive em `task/PLAN-XXX-T-XX`, aberta a partir da branch base — nome, base e diff em `templates/id-conventions.md`, seção "Branch de tarefa".

1. **Árvore limpa.** `git status --porcelain` sem arquivo rastreado modificado ou em stage. Se houver, parar e perguntar ao usuário se commita ou guarda as mudanças — não fazer `stash` nem descartar por conta própria: mudança alheia levada para a branch da tarefa entra no diff que o verificador lê. Arquivo não rastreado não bloqueia, mas não entra nos commits da tarefa
2. **Branch já existe** (`git branch --list task/PLAN-XXX-T-XX`): é retomada — trabalho interrompido ou review bloqueada. `git switch` para ela e seguir de onde o `Status:` e o último relatório em `docs/reviews/` indicam, sem recriar
3. **Branch nova:** `git switch -c task/PLAN-XXX-T-XX <base>`. Com a base atrás do remoto, avisar — atualizar a base é decisão do usuário

**Build verde antes de mexer.** Em branch nova, rodar uma vez o build e o typecheck do projeto (do `CLAUDE.md`, seção Comandos, ou da seção "Padrão de testes" do plano), sem a suíte de testes. Vermelho antes de qualquer mudança não é da tarefa: parar e contar ao usuário, com a saída. Seguir em cima de base quebrada faz a review atribuir à tarefa o erro que já existia. Sem comando de build conhecido, dizer no chat que a base não foi conferida. Na retomada, pular: o vermelho pode ser trabalho da própria tarefa.

Já na branch, atualizar o campo `**Status:**` da tarefa para `Em andamento`. Isso torna a sessão recuperável: se o trabalho for interrompido, o próximo `/leanwork-pipeline` mostra onde parou em vez de sugerir a tarefa como se nada tivesse acontecido.

**Fallback — sem git.** Fora de um repositório git, seguir sem branch e avisar no chat que o diff da review não está isolado: o verificador vai ler a árvore inteira.

### Passo 5 — Implementar

**Antes da primeira linha, declarar no chat, em três linhas:**

- **Premissas:** o que está sendo assumido e o que ficou incerto
- **Arquivos:** os que a tarefa vai tocar, só esses
- **Verificação:** como cada `CA-XX` de `Valida:` vai ser provado — o teste da linha de prova e o valor que ele afirma

Quando o PRD não define o valor exato que o teste precisaria afirmar ("mostra uma mensagem de erro", sem a mensagem), não escrever asserção vaga: apontar a lacuna e perguntar. Lacuna desse tipo, sem resposta, é motivo de `Bloqueado`, não de chute.

Implementar o comportamento que a tarefa promete — os `CA-XX` de `Valida:` e os critérios de aceite. Onde o código mora segue as convenções do repositório e não precisa de justificativa. O que precisa é `**Portas de mão única:**`: tocar migration, contrato público, schema ou configuração de permissão que a tarefa não declara exige parar e confirmar com o usuário antes — porta de mão única não declarada é finding no review, e o reviewer vai encontrar.

Respeitar as decisões de `Decisões base:` mesmo quando houver abordagem que pareça melhor. Se a decisão parecer errada, é caso de ADR novo, não de divergir na implementação.

**Decisão de arquitetura no meio do caminho.** Se a implementação só anda contrariando um ADR ativo, ou exige uma decisão que custa caro reverter, não é óbvia e tem alternativa real, parar antes de escrever o código dela:

1. Contar ao usuário qual ADR ou decisão, com `arquivo:linha`, e perguntar se segue para o ADR agora
2. Marcar a tarefa `Bloqueado`, com `**Bloqueio:** decisão arquitetural — <qual>`, e commitar o estado na branch
3. Rodar a `architect-leanwork`, seção "ADR no meio do pipeline". O ADR aprovado é commitado na branch da tarefa, num commit só dele
4. **Retomar:** a tarefa e o cabeçalho do plano citam o ADR (`Decisões base:`, `**Decisão arquitetural:**`), e o Status volta a `Em andamento`. Se a regra do produto também muda, o PRD é atualizado e aprovado antes. Se a tarefa deixou de caber no que o usuário aprovou, volta à `planner-leanwork`, que pede nova aprovação

**Guarda de escopo.** O que aparecer durante a implementação e não estiver na tarefa não se faz: bug achado vai para o usuário no chat; melhoria também, com a sugestão de registrá-la em "Ideias adiadas" do PRD (seção 4.3) pela `prd-leanwork` — este comando não edita o PRD; refactor "aproveitando que estou aqui" não entra. A pergunta é uma só: isto está nos critérios desta tarefa?

**Decisão do usuário no meio da execução** é escrita no plano no turno em que chega, na lista de campos da tarefa, com as palavras dele:

```markdown
- **Decidido na execução:** 2026-12-20 — usuário: "pode mostrar só os 10 últimos" (sobre o tamanho da lista)
```

A conversa não sobrevive a uma compactação, e o verificador da review lê o plano, não o chat. Decisão que muda regra ou cenário não fica nessa linha: é mudança de PRD, e a tarefa para até o PRD ser atualizado.

**Pelo `Tipo:` do plano.** Plano curto muda a ordem do trabalho:

- **Correção:** primeiro o teste da linha de prova, **antes** de tocar no código. Rodá-lo e ver falhar pelo motivo do `Sintoma:`; teste que já passa não reproduz o bug, e a causa ainda não foi entendida. Escrever em `**Falhou antes:**` o comando e a falha. Achar a causa e o commit que a trouxe (`trace.py --file <arquivo>:<linha>`, `git log -S`, `git bisect`) e preencher `**Causa:**` e `**Origem:**` — commit, tarefa e review, ou "não identificada — motivo" quando não der para provar. Corrigir a causa, não o sintoma. Se a regra citada não descreve o comportamento esperado, parar: falta decidir a regra
- **Manutenção:** nenhuma asserção existente muda. Trecho sem teste ganha antes um teste que documenta o comportamento atual. Se um teste precisar mudar para a suíte passar, o comportamento mudou e a trilha é outra: parar com `Bloqueado`
- **Rápida:** segue como uma tarefa comum, com a regra já atualizada no PRD

Preencher `Causa:`, `Origem:` e `Falhou antes:` é, com o `Status:` e o `Decidido na execução:`, tudo o que este comando escreve no plano.

### Passo 6 — Escrever e rodar os testes

**O teste vem do PRD, não do código.** O valor afirmado sai do cenário, da linha de prova e da `RN-XX` — nunca de ler a implementação e conferir o que ela faz hoje. Borda que o PRD lista e que cai nesta tarefa ganha teste. **Todo controle deve um gesto:** teste de botão, link ou formulário executa o gesto que o critério nomeia (clicar, preencher e enviar) e confere o que a tela mostra depois. Um rótulo no markup prova que o controle aparece, não que funciona; uma requisição com o formulário já pronto pula a tela.

Escrever os testes de `Testes a escrever:` **antes** do código de produção da costura correspondente, quando praticável — ver o teste falhar primeiro é o que confirma que ele testa a coisa certa, não um teste que passaria mesmo vazio. Nomear cada um conforme `templates/id-conventions.md` — `CA_XX_descricao` para os que provam um cenário. É esse nome que fecha o elo `CA-XX → teste` para o `/leanwork-trace`.

**A linha de prova é o contrato do teste.** Para cada `CA-XX` de `Valida:`, o plano traz `CA-XX — <o que se observa, com o valor> — prova: \`nome\``. O teste com esse nome afirma exatamente esse valor. Asserção mais frouxa que a afirmação (só o status HTTP quando a linha fala do saldo persistido) é o retrabalho que a review encontra. Plano anterior à 2.3.0, sem a linha, cai no cenário Gherkin do PRD como antes. A profundidade das demais camadas segue a seção "Padrão de testes" do plano, quando existe.

Rodar o typecheck/build do projeto antes dos testes — erro de tipo não é falha de teste, é implementação incompleta, e roda mais rápido.

**A suíte completa roda uma vez.** Durante a implementação, rodar só os testes da tarefa e os do módulo tocado. A suíte inteira roda uma única vez, com o código já pronto, antes do commit; se algo falhar, corrigir, repetir o que falhou e rodar a suíte mais uma vez para fechar. **Não marcar nada como concluído com teste vermelho ou typecheck quebrado.**

**Teste existente não se enfraquece para passar.** Não apagar teste, não remover asserção e não marcar `skip` para chegar ao verde. Quando um teste que já existia falha, achar a regra dele (o `CA`/`RN` no nome, ou `trace.py --file <teste>`) e decidir entre três casos, dizendo no chat qual é:

1. **O código quebrou a regra.** Corrigir o código. É o padrão, e o caso assumido na dúvida
2. **A regra mudou de propósito.** Só vale quando a `RN`/`CA` já está trocada no PRD aprovado e a tarefa a cita: o teste muda junto, citando o ID novo. Se o PRD ainda diz o contrário, **parar**: mostrar ao usuário a regra atual, a que a mudança implica e quem mais depende dela (`trace.py --impact`), e só seguir com o PRD atualizado e aprovado
3. **O teste estava errado.** Afirmava o que nenhuma regra pede, ou dependia de hora, ordem ou dado alheio. Corrigir o teste e registrar o motivo na mensagem do commit

 O `check_tests.py` aponta essas remoções no payload da review.

**Autoverificação antes do commit.** Com a suíte verde, reler cada teste novo ou alterado e conferir quatro coisas — é o mesmo defeito que a review mais encontra, pego por quem escreveu:

1. **Afirma alguma coisa.** Teste sem asserção, ou com "não lançou exceção" como única asserção quando o critério pede um resultado, é falha
2. **Não é raso.** Passaria com uma implementação errada plausível? Conferir quantas vezes um método foi chamado quando o critério pede o estado final; conferir só o status HTTP quando a linha de prova fala do saldo persistido; cobrir só o caminho feliz quando a tarefa lista bordas. Em payload (evento, resposta, registro gravado), cada campo que o PRD nomeia é conferido
3. **Liga a um critério.** Cada teste corresponde a um `CA-XX`, a uma borda listada ou a um critério de aceite da tarefa. Teste especulativo e teste do comportamento do framework saem
4. **A linha de prova está cumprida.** O teste com o nome da linha existe e afirma o valor dela

A parte mecânica roda por script:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/check_tests.py" --base <base> --plan docs/plans/PLAN-XXX-nome.md --task T-XX
```

Sem `--head`, ele lê a árvore de trabalho, com o que ainda não foi commitado. Ele avisa quando o teste da linha de prova não aparece no diff e quando um arquivo de teste ganhou testes sem nenhuma asserção nova. Aviso se corrige antes do commit; o que sobrar tem de ter explicação, porque a mesma saída vai para o verificador. A parte de julgamento (raso, valor certo) só a leitura resolve.

**Passeio pela tela** *(só em tarefa com `Telas:`)*. Com o código pronto, abrir o app e chegar a cada estado listado em `Telas:` como o usuário chegaria: login, dados, caminho, cliques — não uma requisição com o payload pronto. Quando o estado tem captura em `docs/prototype/capturas/`, salvar a tela ao lado, com o mesmo nome e `.executando` antes da extensão (`ui-02-erro.executando.png`), numa janela do tamanho da captura. Algo quebrado que um teste cobre é teste vermelho que passou despercebido; algo quebrado que nenhum teste cobre é critério faltando: apontar ao usuário antes de concluir. Sem ferramenta de navegador, entregar ao usuário os passos para chegar a cada estado e seguir, dizendo no chat que o passeio não foi feito.

### Passo 7 — Fechar o estado

Se os critérios de aceite estão todos atendidos e os testes passam:

1. Conferir cada item de `Critério de aceite (testável)` contra a implementação e a Definition of Done do `CLAUDE.md`, quando houver
2. Atualizar o campo `**Status:**` para `Concluído`
3. Commitar na branch da tarefa o código, os testes, o plano e as capturas `.executando` do passeio, quando houver. `git add` arquivo por arquivo, só o que a tarefa tocou — nunca `git add -A`, `git add .` ou `git add <pasta>`, que levam para o diff qualquer não rastreado que estava na árvore. Vale também para os commits de correção. O hook do plugin (`hook_add.py`) barra o `git add` que levaria arquivo não rastreado sem citá-lo pelo nome e lista quais são: adicionar pelo caminho só os que a tarefa criou. A mensagem termina com o trailer `Refs:` — a `PLAN-XXX/T-XX` e os `CA-XX` de `Valida:` (convenção em `templates/id-conventions.md`, seção "Trailer de commit") — e passa pelo gate antes do commit:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/check_commit.py" --message "<mensagem>" --plan docs/plans/PLAN-XXX-nome.md --untracked
```

Com `--untracked`, ele avisa sobre arquivo não versionado. Se é da tarefa, entra com `git add`; se não é, fica como está e vai citado no chat. Não apagar nem ignorar arquivo que esta tarefa não criou.

O comando não pergunta antes de commitar, porque o commit é local e fica numa branch que só esta tarefa usa. Mas `git commit` fica de fora do `allowed-tools` de propósito: a confirmação de permissão do Claude Code é o ponto em que o usuário vê a mensagem. O plano não guarda data nem hash: a trilha de quando e onde a tarefa mudou é o `git log`.

Se **não** for possível concluir, usar `Status: Bloqueado`, registrar o motivo no campo `**Bloqueio:**` da tarefa, commitar o estado na branch e parar — sem review. Tarefa parcialmente feita marcada como `Concluído` é a inconsistência que o `/leanwork-trace` foi feito para achar — não criar uma de propósito.

### Passo 8 — Encadear a review

Com a tarefa `Concluído` e commitada, seguir direto para a review: Passos 1 a 7 de `${CLAUDE_PLUGIN_ROOT}/commands/leanwork-review.md`, com a `T-XX` e a branch já conhecidas. Lá estão o sub-agente verificador, o payload, o relatório, o veredicto e a integração na base — este comando não repete nada disso.

Quem implementou não decide se a implementação passou: o verificador é um contexto que não viu esta conversa. Duas regras seguram essa separação daqui:

- **O payload não leva o raciocínio da implementação.** Este contexto tem tudo em memória e vai querer explicar as escolhas; a lista do que não entra está no Passo 4 da review
- **O veredicto é o do verificador.** Transcrever os `R-XX` com a severidade que ele devolveu. Rebaixar um `Bloqueante` porque "o código está certo" é o autor revisando a si mesmo pela porta dos fundos — discordância vai para o chat, ao lado do relatório, e a decisão é do usuário

**Com `**Urgência:** sim` no plano**, a ordem se inverte, e só ela: o teste que falha antes, a suíte completa verde e o commit continuam. Em vez da review, integrar já — `git switch <base>` e `git merge --no-ff task/PLAN-XXX-T-XX`, com a mensagem e o trailer do Passo 7 da review —, **sem apagar a branch**, e dizer ao usuário que a base está pronta para ele publicar e que a review ficou pendente. Oferecer rodá-la em seguida, na mesma sessão. O plano aparece em `urgencias_abertas` até ela fechar.

Não encadear a review quando a tarefa terminou `Bloqueado` ou quando a execução parou esperando confirmação do usuário.

**Correção antes de integrar.** A branch entra na base uma vez só, já corrigida. Review sem `Bloqueante`, mas com `Importante`:

1. Corrigir **todo** `Importante` agora, sem perguntar, nesta mesma execução e na mesma branch, inclusive teste fraco e documentação: um commit por finding (`Corrige R-XX (REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD)`) com o teste que o prova. O que pede decisão do usuário ou sai do escopo da tarefa não se corrige por conta própria: perguntar, e registrar como adiado se ele preferir deixar
2. Com `Sugestão` no relatório, listá-las numa linha cada e perguntar **uma vez** se entram também, antes do Fechamento. Se o usuário já disse o que quer ("corrige tudo"), não perguntar. A que ele não quiser fica no relatório, e não segura nada
3. Fechamento (Passo 4b da review), que inclui a review da correção quando ela mexeu em produção, e então a integração

**Retomada depois de review `Bloqueado`.** O trabalho é corrigir cada `Bloqueante` e cada `Importante` do último relatório, nada além: um commit por finding, com `Corrige R-XX (REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD)` na mensagem e o teste que falharia sem a correção (o que o finding pediu, ou a prova do `CA` afetado). Com as correções commitadas, o Passo 8 chama a review, que faz o Fechamento — roda essas provas, fecha cada finding por commit e manda ler a correção que mexeu em produção. `Sugestão` segue a pergunta única de "Correção antes de integrar".

## O que NÃO fazer

- **Executar mais de uma tarefa por invocação.** Uma tarefa, uma branch, uma revisão. Se a próxima parecer trivial, ela ainda assim tem critério de aceite próprio e review próprio.
- **Implementar fora da branch da tarefa**, ou levar para ela mudança que a tarefa não fez. O diff da branch é o que o verificador lê.
- **Fazer push.** A integração é local; publicar é decisão do usuário.
- **Implementar regra de negócio que não está em nenhuma `RN-XX` da tarefa.** Se a implementação exigir uma decisão que o PRD não cobre, parar e apontar a lacuna — o PRD é que precisa mudar, não o código que precisa adivinhar.
- **Marcar `Concluído` com critério de aceite parcialmente atendido.** Usar `Bloqueado` com o motivo em `**Bloqueio:**`.
- **Reescrever o plano durante a execução.** Se a tarefa está mal dimensionada, apontar e sugerir revisar o plano via `planner-leanwork`. Executar uma tarefa diferente da planejada quebra a rastreabilidade silenciosamente.
- **Pular os testes porque "a mudança é pequena".** O critério de conclusão é o que está escrito na tarefa.

## Regra de ouro

O plano é a fonte de verdade do estado, e este comando é o único que o atualiza durante a execução. Um estado que o plano não declara não existe para o pipeline: `/leanwork-pipeline` e `/leanwork-trace` leem esse arquivo e nada mais. Deixar o plano desatualizado é mais custoso que não ter plano, porque os dois comandos passam a descrever um projeto que não existe.
