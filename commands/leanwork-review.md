---
description: Revisa implementação contra plano + PRD + arquitetura num sub-agente. Gera relatório REVIEW-{PLAN-XXX}-{T-XX} com findings R-XX e, sem Bloqueante, integra a branch da tarefa na base.
argument-hint: [T-XX e/ou path do diff/PR, opcional]
allowed-tools: Read, Glob, Grep, Edit(docs/reviews/**), Bash(python:*), Bash(git status:*), Bash(git branch:*), Bash(git switch:*), Bash(git diff:*), Bash(git log:*), Bash(git symbolic-ref:*), Bash(git add:*), Bash(git commit:*), Agent
---

# Review de Implementação SDD

Você acaba de invocar o reviewer do pipeline SDD Leanwork. O objetivo é validar que a implementação entrega o que `T-XX` prometeu, cruzando código com plano, PRD e arquitetura.

O `/leanwork-execute` encadeia esta review sozinho ao concluir uma tarefa. Chamado diretamente, este comando serve ao round seguinte de uma review bloqueada, a PR de terceiro e a tarefa executada fora do pipeline.

Input do usuário: $ARGUMENTS

## O que fazer

### Passo 1 — Identificar a tarefa e o diff

Se o usuário forneceu `T-XX`, branch ou PR, use. Caso contrário, descobrir em ordem:

1. **Branch atual** (`git branch --show-current`) — procurar padrão `T-\d+`
2. **Último commit** (`git log -1 --pretty=%B`) — procurar padrão `T-\d+`
3. **Pergunta direta**: "Qual tarefa do plano essa implementação entrega? (ex.: T-04). E como acesso o código? (paste do diff, branch para comparar, ou caminho dos arquivos)"

**Com branch de tarefa** (`task/PLAN-XXX-T-XX`, aberta pelo `/leanwork-execute` — convenção em `templates/id-conventions.md`, seção "Branch de tarefa"), o diff sob review é `git diff <base>...task/PLAN-XXX-T-XX`, e nada além dele. Mudança fora da branch — na árvore, sem commit — não é da tarefa: se `git status` mostrar arquivo rastreado modificado, avisar e pedir que o usuário commite na branch ou descarte antes de revisar. Sem branch de tarefa (PR de terceiro, projeto que não adotou a convenção), o diff é o que o usuário indicar, e o Passo 7 não se aplica.

Identificada a tarefa, **procurar reviews anteriores dela**: `docs/reviews/REVIEW-{PLAN-XXX}-{T-XX}-*.md` e, em projeto que começou antes do plano no nome, `REVIEW-{T-XX}-*.md` do mesmo plano. Se existir algum, esta review é o round N+1 — ver "Review de segundo round" nos casos especiais e conduzir por lá. Essa verificação é parte do fluxo normal, não exceção: revisar de novo sem comparar com o round anterior perde exatamente a informação que justifica o re-review.

### Passo 2 — Carregar contexto do projeto

Procure nos locais convencionais:

- Plano: `docs/plans/PLAN-*.md` que contém a tarefa T-XX
- PRD: referenciado no cabeçalho do plano (campo `**PRD de referência:**`). Plano de trilha rápida não tem PRD, e isso não é lacuna: os `CA-XX` estão no bloco `**Cenários:**` da tarefa
- Arquitetura: `docs/architecture/proposta-arquitetural.md`
- CLAUDE.md: raiz do repositório

Se algum não existir, **registre como lacuna no relatório** e continue com review degradado. Não invente.

### Passo 3 — Descobrir a stack

Nesta ordem:

1. Proposta arquitetural (seção 6.2 Containers + Restrições)
2. CLAUDE.md do projeto
3. Inspeção do repositório (`*.csproj`, `package.json`, etc.)
4. Pergunta ao usuário

A stack e a fonte vão ao verificador em `--stack` (Passo 4). O relatório não tem preâmbulo de stack.

### Passo 4 — Despachar o verificador num contexto limpo

A review roda num **sub-agente fresco**, não neste contexto. A razão é direta: se `/leanwork-execute` acabou de implementar a tarefa nesta mesma conversa, quem revisa tem o raciocínio da implementação inteiro em memória e tende a confirmar a própria intenção em vez de ler o que o código faz. Autor e verificador precisam ser contextos diferentes.

Despachar um sub-agente **read-only sobre a árvore do projeto**, instruído a aplicar a skill `reviewer-leanwork`, a **gravar o relatório** no caminho que o orquestrador indicar em `docs/reviews/` e a devolver só o retorno curto abaixo. Em primeiro plano, porque o passo seguinte depende do retorno.

O verificador escreve em dois lugares, e só neles: o **arquivo do relatório** e o **scratch isolado do sensor de discriminação** (eixo 4), fora da árvore do projeto. O protocolo de `discrimination-sensor.md` existe justamente para que a mutação nunca alcance a worktree do usuário, e o passo de verificação de isolamento é o que sustenta a garantia. O verificador não commita, não edita o plano e não toca no código.

**Contrato de retorno do verificador.** Gravado o relatório, e com o `validate_review.py` dele saindo com 0, devolver só este bloco, sem os findings:

```text
veredicto: Aprovado | Aprovado com ressalvas | Bloqueado
findings: Bloqueante <n>, Importante <n>, Sugestão <n>
relatório: docs/reviews/REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD[-roundN].md
```

Os findings ficam no arquivo. É o que mantém o contexto do orquestrador enxuto, uma tarefa depois da outra (modo contínuo do `/leanwork-execute`).

**Payload do verificador.** O sub-agente não herda esta conversa, então o payload precisa ser autossuficiente: nada nele pode dizer "a tarefa que acabamos de discutir". Gerá-lo com o script, não à mão:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/review_payload.py" T-XX --plan docs/plans/PLAN-XXX-nome.md --base <base> --round <N> --stack "<stack> — fonte: <fonte>"
```

`--base` é a branch base da tarefa (`templates/id-conventions.md`, "Branch de tarefa"); sem ele, o script usa a branch padrão do remoto ou `main`/`master`. `--branch` só quando a branch não segue `task/PLAN-XXX-T-XX`. Exit 1 é PARE: um ID declarado não existe na origem — reportar o gap, como no gate de rastreabilidade. Exit 2 é uso (tarefa, branch ou relatório do round anterior não encontrados). O payload vai ao sub-agente como o script o gerou, sem resumo e sem acréscimo além do que a lista abaixo diz. Ele traz:

1. A tarefa `T-XX` **na íntegra**, como está no plano — campos, critérios de aceite e testes a escrever
2. O **texto integral** de cada `RN-XX`, `CA-XX`, `ADR-XX` e `UI-XX` que a tarefa declara, resolvido no artefato de origem. Referência por código não serve: o sub-agente não tem o PRD em contexto
3. A branch, a base, o `git diff --stat <base>...task/PLAN-XXX-T-XX` e o **commit revisado** (último commit da branch), para o verificador ler os arquivos inteiros nela e o relatório levar o hash no cabeçalho
4. A stack **e a fonte dela** (Passo 3), passada em `--stack`. Sem `--stack`, o script avisa e a seção fica de fora
5. Os `CLAUDE.md` a ler na íntegra: o da raiz e os dos diretórios que o diff toca
6. Quando for round N+1 (`--round N+1`), o relatório do round anterior na íntegra, o `**Commit revisado:**` dele e o `git diff --stat` do **delta** desde esse commit. O diff completo da tarefa continua disponível para leitura, mas o que se revisa é o delta e os findings anteriores. Relatório anterior sem o campo: o script avisa, e o delta é deduzido pelo `git log`, com aviso no chat
7. A saída do `check_commit.py` para cada commit da branch que cita a `T-XX`, com hash e assunto — o corpo da mensagem não entra. Sem commit, "trailer não verificável". É o insumo do eixo 2: o verificador interpreta, não reconfere à mão
8. A instrução de **executar o sensor de discriminação** do eixo 4, com o risco derivado das `RN-XX` de `Implementa:` — é o verificador quem roda o sensor, porque é ele quem tem o código sob review em contexto. No round 1, o payload diz com estas palavras que **o round 1 é a única busca ampla**: o verificador enumera todos os pontos de decisão das `RN-XX` e `CA-XX` da tarefa, muta cada um e reporta todos os sobreviventes de uma vez, porque não haverá nova busca no round seguinte. No round N+1, diz que a busca ampla já foi feita e que o sensor roda só nos pontos que sobreviveram no round anterior, para conferir os findings, e nos pontos de decisão novos do delta (`discrimination-sensor.md`, passo 3)

O orquestrador acrescenta ao payload, e só isso, o **caminho do relatório** a gravar (nome no Passo 5, round contado no Passo 1) e o contrato de retorno acima.

Sem execução de código, montar os mesmos oito itens à mão e avisar no chat que o payload não passou pelo script.

O sensor exige capacidade de executar comandos (git e o runner de testes da stack). Se o sub-agente não tiver essa capacidade no ambiente, ele não improvisa: devolve a seção "Sensor de discriminação" registrando que não rodou e por quê, como manda `discrimination-sensor.md`. Ausência declarada é informação; seção omitida é silêncio que passa por aprovação.

**O que NÃO entra no payload, e por quê:**

- **O raciocínio da implementação** — como a solução foi pensada, que alternativas foram descartadas
- **As justificativas de quem executou** — "fiz assim porque o handler já fazia X"
- **Qualquer narrativa sobre por que uma escolha foi feita**

Esses três itens transformam a review em avaliação da explicação, não do código. Um verificador que recebe a justificativa julga se ela é convincente; um verificador que recebe só o spec e o código julga se o código cumpre o spec — que é a pergunta do review. Incluir o raciocínio reintroduz exatamente o viés que o sub-agente existe para eliminar, e de quebra reintroduz o vazamento de contexto: payload largo demais é o mesmo contexto com outro nome.

O verificador grava o relatório e devolve o veredicto. **Quem valida o arquivo pelo gate, edita o plano e integra a branch é o orquestrador** — Passos 5 a 7 seguem aqui, não lá. O orquestrador não reescreve o relatório: severidade e recomendação são as que o verificador gravou, e discordância vai para o chat, nunca para o arquivo. A única escrita do orquestrador nele é a seção "Decisão do usuário" do teto de três rounds.

**Fallback — modo degradado.** Se não houver capacidade de sub-agente disponível no ambiente, rodar a review inline, gravar o relatório neste contexto **e avisar no chat que autor e verificador são o mesmo contexto nesta execução**. O aviso não é opcional: é a única coisa que impede uma review degradada de passar por verificação independente.

A skill `reviewer-leanwork` continua sendo a fonte do método — os 5 eixos (aderência ao plano, rastreabilidade, aderência ao spec, cobertura de teste, qualidade do código), mais o 6º de conformidade de interface quando o projeto tem SPEC-UI — e o relatório segue o template dela.

### Passo 5 — Conferir o relatório gravado

O caminho, decidido antes do despacho, é `docs/reviews/REVIEW-{PLAN-XXX}-{T-XX}-{data-iso}.md`, com `-round{N}` a partir do round 2. Em todo round, o cabeçalho leva o `**Commit revisado:**`: o último commit da branch que o verificador leu (`git log -1 --format=%h task/PLAN-XXX-T-XX`, no momento do despacho). É dele que o round seguinte parte o delta. Se o projeto usa outra convenção (ex.: comentário direto no PR sem versionar), perguntar ao usuário antes de despachar.

**Gate — validar o relatório antes de entregar.** O verificador roda `validate_review.py` sobre o arquivo antes de devolver, e o hook do plugin o roda a cada gravação em `docs/reviews/`, devolvendo os `ERROR` (finding sem `arquivo:linha`, cobertura sem evidência, recomendação fora do vocabulário ou incoerente com `Bloqueante`) a quem gravou. Com o retorno em mãos, o orquestrador confere: o arquivo existe no caminho devolvido e `python "${CLAUDE_PLUGIN_ROOT}/scripts/validate_review.py" <caminho>` sai com 0. Exit diferente de zero é PARE: relatório reprovado não é entregue, e o orquestrador não o corrige, porque corrigir é reescrever a review — mostrar os `ERROR` ao usuário. `WARN` não reprova. Se o `Bash` pedir confirmação apesar do `allowed-tools`, é regra mais larga nas settings do usuário (`permission-catalog.md`, "Sombra de prefixo entre baldes"): confirmar ou ajustar, nunca pular a validação.
Sem execução de código, conferir à mão e dizer no chat que o relatório não passou pelo gate automático (ver README, "Degradação silenciosa").

Validado o arquivo, mostrar ao usuário o que o retorno trouxe:

- Recomendação final (`✅ Aprovado / ⚠️ Aprovado com ressalvas / ⛔ Bloqueado`)
- Contagem por severidade
- Caminho do relatório, onde estão os findings

### Passo 6 — Devolver o resultado ao plano

O review só existe para o resto do pipeline se o plano souber dele. Se houver **pelo menos um finding `Bloqueante`**:

1. Mudar o campo `**Status:**` da `T-XX` no plano para `Bloqueado`
2. Preencher o campo `**Bloqueio:**` da tarefa com a referência ao relatório e aos findings que bloquearam — ex.: `R-01, R-03 (REVIEW-PLAN-001-T-04-2026-06-15)`. Os `R-XX` saem dos títulos dos findings `Bloqueante` no relatório (busca pelos títulos, sem ler o corpo), não do retorno do verificador

Sem pedir confirmação para editar o plano. Se a tarefa estava marcada como `Concluído`, avisar no chat: essa é a inconsistência entre estado declarado e estado validado que o `/leanwork-trace` reporta como grave.

**Exceção — `Bloqueante` aceito pelo usuário.** No round 3 ou depois, `Bloqueante` que o usuário aceitou como `Importante` ("Teto de três rounds", opção 2) e que está citado na seção "Decisão do usuário" do relatório não bloqueia: a tarefa fica `Concluído`, sem `**Bloqueio:**`. Se algum `Bloqueante` ficou de fora da decisão, a tarefa é `Bloqueado` como acima.

**Round seguinte sem `Bloqueante`.** Se a `T-XX` está `Bloqueado` por um round anterior e este round não tem `Bloqueante`, voltar o `**Status:**` a `Concluído` e remover o `**Bloqueio:**`. É o round que aprova quem tira o bloqueio, não quem corrigiu: durante a correção, a tarefa continua `Bloqueado`.

Fora isso, sem findings bloqueantes, **não** mexer no plano — `Aprovado com ressalvas` não muda o estado da tarefa. Os `Importante` se corrigem na própria branch, no Passo 7.

O plano é a fonte de verdade do estado: um review bloqueante que não aparece nele é invisível para `/leanwork-pipeline`, e a tarefa segue sendo sugerida como pronta.

### Passo 7 — Integrar a branch da tarefa

Só com branch de tarefa (Passo 1). Primeiro, commitar na branch o relatório e, se o Passo 6 mexeu nele, o plano — `git add` desses arquivos, mensagem com o trailer `Refs: T-XX`, conferida pelo `check_commit.py` como no `/leanwork-execute`.

- **Com `Bloqueante`, no round 1 ou 2:** a branch fica como está e o trabalho continua nela. Avisar que a correção é commitada na própria `task/PLAN-XXX-T-XX` e que o próximo `/leanwork-review T-XX` é o round seguinte. Não integrar. Durante a correção, a `T-XX` continua `Bloqueado` no plano; quem a volta a `Concluído` é o round seguinte, se vier sem `Bloqueante` (Passo 6). Pelo `/leanwork-execute`, a correção é de um implementador novo, que recebe os `R-XX` no payload (Passo 5 do execute, com `--round`)
- **Com `Bloqueante` no round 3 ou depois:** ver "Teto de três rounds" nos casos especiais. Não disparar o round seguinte. Se o usuário aceitou cada `Bloqueante` na seção "Decisão do usuário", conta como sem `Bloqueante` e integra como abaixo
- **Com `Importante` e sem `Bloqueante`:** corrigir cada `Importante` na própria `task/PLAN-XXX-T-XX` antes de integrar, **sem novo round de review**. Com sub-agente, a correção vai a um implementador novo, como no Passo 5 do `/leanwork-execute`, com `--round <N+1>` para levar este relatório. Rodar o typecheck/build e a suíte, que precisam ficar verdes, e commitar com o trailer `Refs: T-XX` e os `R-XX` corrigidos no corpo da mensagem (`Corrige R-01, R-02 (REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD)`). `Importante` que não dá para corrigir sem decisão do usuário — muda escopo, pede regra que o PRD não tem, vale mais como tarefa própria — **pausa**: o implementador o devolve como `Precisa de decisão`, e o orquestrador mostra o finding e pergunta se vira tarefa nova via `planner-leanwork` ou fica registrado no relatório. Depois, integrar como abaixo. `Sugestão` não se corrige por obrigação
- **Sem `Bloqueante`** (`Aprovado` ou `Aprovado com ressalvas`, com os `Importante` já tratados): `git switch <base>` e `git merge --no-ff task/PLAN-XXX-T-XX`, com a mensagem `Integra T-XX: <título da tarefa>` e o trailer `Refs: T-XX`. Merge sem conflito → `git branch -d task/PLAN-XXX-T-XX`; o `-d` minúsculo recusa apagar o que não foi integrado, e é essa recusa que se quer
- **Conflito:** `git merge --abort`, voltar para a branch da tarefa e listar os arquivos em conflito. Não resolver por conta própria — resolução de conflito é código novo que nenhuma review leu

`git merge` fica fora do `allowed-tools` de propósito: a confirmação de permissão é o último ponto em que o usuário vê o veredicto antes de a tarefa entrar na base. O commit na branch da tarefa não pede confirmação pelo `allowed-tools`: é local e se desfaz trivialmente. Uma regra `ask` para `git commit` nas settings do projeto prevalece (`permission-catalog.md`, "Sombra de prefixo entre baldes"; pergunta 1 da Fase 2.5 do `context-leanwork`), e a liberação vale só até a próxima mensagem do usuário: depois de uma pausa, o commit pode voltar a pedir confirmação. Sem push: publicar é decisão do usuário.

Com a integração feita, a base tem a tarefa `Concluído` e o relatório que a aprovou, e `/leanwork-pipeline` passa a sugerir a próxima.

## Casos especiais

### Review de PR com múltiplas tarefas

Se o PR entrega mais de uma tarefa (ex.: T-04, T-05, T-06 num único commit), gerar **um relatório por tarefa** e mostrar resumo agregado. Não misturar tudo num relatório só.

### Review de segundo round (re-review)

Se já existe `REVIEW-{PLAN-XXX}-{T-XX}-*.md` para a mesma tarefa:

1. Determinar o round: contar os relatórios existentes da tarefa. O novo é o round N+1 (sem sufixo = round 1, `-round2`, `-round3`, ...)
2. Usar o template dos rounds seguintes de `review-template.md` (round anterior, delta, findings, matriz do delta, sensor do delta). Ler o **relatório mais recente** e preencher a seção "Round anterior", item a item: cada `R-XX` do round anterior marcado como resolvido, persistente ou não verificável
3. Revisar o **delta**, não a tarefa de novo: o diff desde o `**Commit revisado:**` do relatório anterior. O round seguinte confere os findings do anterior e o código que a correção mudou; não há nova busca ampla, nem no sensor (só os sobreviventes do round anterior e os pontos de decisão novos do delta), nem nos eixos. Relatório anterior sem o campo (formato antigo): usar o commit do relatório anterior no `git log` e avisar no chat que o delta foi deduzido
4. Preencher o `**Commit revisado:**` do relatório novo com o último commit da branch que o verificador leu (`git log -1 --format=%h task/PLAN-XXX-T-XX`, no momento do despacho). O `validate_review.py` dá `WARN` em round 2+ sem ele
5. Salvar como `REVIEW-{PLAN-XXX}-{T-XX}-{data-iso}-round{N+1}.md`. Não editar o relatório anterior — o histórico de qualidade da tarefa é a sequência deles
6. Numerar os findings novos a partir de `R-01` **deste** relatório. A numeração de `R-XX` é local ao relatório: ao citar um finding fora dele, qualificar com o nome do arquivo (`R-01 (REVIEW-PLAN-001-T-04-2026-06-15)`)

### Teto de três rounds

A review tem no máximo três rounds por tarefa. Se o round 3 ainda tiver `Bloqueante`, o comando **pausa**: não dispara o round 4, não rebaixa nada e não integra. Mostrar os `Bloqueante` com a evidência, lidos do relatório nesse momento (é a única vez em que o orquestrador lê o corpo dos findings, porque a decisão do usuário depende deles; no Passo 6 ele lê só os títulos, e no Passo 7 o `Importante` que pede decisão chega pela `pergunta` do implementador), e perguntar ao usuário qual das três saídas ele quer:

1. **Corrigir e pedir um round extra.** A correção vai na própria branch, e o round 4 roda porque o usuário pediu, com as mesmas regras de delta. O pipeline nunca o dispara sozinho, nem no modo contínuo
2. **Aceitar como `Importante`.** O relatório do round 3 ganha a seção "Decisão do usuário" do template, citando cada `Bloqueante` aceito, o motivo e a fala do usuário entre aspas. A recomendação passa a `Aprovado com ressalvas`; o finding continua `Bloqueante` no corpo, com a severidade que o verificador deu. O `validate_review.py` aceita essa combinação só no round 3 ou depois e só com a decisão registrada. No plano, a `T-XX` fica `Concluído`, sem `**Bloqueio:**` (Passo 6, exceção). Depois, integrar pelo Passo 7
3. **Abrir tarefa nova.** A correção vira tarefa via `planner-leanwork`. A `T-XX` fica `Bloqueado`, com o `**Bloqueio:**` apontando para os `R-XX` e para a tarefa nova, e a branch não é integrada até o usuário decidir

A escolha é do usuário em qualquer modo de execução. O orquestrador não escolhe por ele, nem para não interromper o fluxo.

### Projeto sem artefatos SDD

Se não há plano nem PRD, oferecer code review genérico mas **avisar que não há rastreabilidade** e sugerir rodar `/leanwork-pipeline` para projetos futuros.

### Stack não detectada

Se nenhuma das 3 primeiras tentativas de detecção funcionou e o usuário não responde a pergunta de stack, parar e pedir esclarecimento — não fazer review chutando convenções.

## Regra de ouro

Não substitua a leitura humana do PR — complemente. O review estruturado serve para **não esquecer de checar coisas óbvias** e para **manter rastreabilidade**. Decisões finais ficam com pessoas.
