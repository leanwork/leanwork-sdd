---
description: Revisa implementação contra plano + PRD + arquitetura num sub-agente. Gera relatório REVIEW-PLAN-XXX-{T-XX} com findings R-XX e, sem Bloqueante, integra a branch da tarefa na base. Depois da correção, fecha por commit e prova, e só relê o que a correção mudou em produção.
argument-hint: [T-XX e/ou path do diff/PR, opcional]
allowed-tools: Read, Glob, Grep, Edit(docs/reviews/**), Bash(python:*), Bash(git status:*), Bash(git branch:*), Bash(git switch:*), Bash(git diff:*), Bash(git log:*), Bash(git symbolic-ref:*), Bash(git add:*), Bash(claude -p "/code-review:*), Agent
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

**Urgência já integrada** (`**Urgência:** sim` no plano e a branch já na base): `<base>...task/PLAN-XXX-T-XX` sai vazio. Achar o merge (`git log --merges --grep "Integra T-XX" --format=%h`, conferindo o plano no trailer) e usar `git diff <merge>^1...<merge>^2` como diff, também no `/code-review` e no `check_tests.py` (`--base <merge>^1 --head <merge>^2`). Correção de finding é commitada na mesma branch, depois de `git merge --ff-only <base>` nela, e integrada de novo pelo Passo 7.

Identificada a tarefa, **procurar reviews anteriores dela**: `docs/reviews/REVIEW-PLAN-XXX-{T-XX}-*.md` cujo cabeçalho "Plano de referência" seja o mesmo plano — a numeração `T-XX` recomeça a cada plano. Se o mais recente é `Bloqueado`, ou tem `Importante`, sem Fechamento completo, e a branch tem commits depois dele, **esta chamada é o Fechamento** (Passo 4b), não uma review nova: pular os Passos 2 a 4 e não despachar verificador. Round novo de verificador só quando o usuário pedir explicitamente ("revisa de novo do zero") — aí ver "Review de segundo round" nos casos especiais.

### Passo 2 — Carregar contexto do projeto

Procure nos locais convencionais:

- Plano: `docs/plans/PLAN-*.md` que contém a tarefa T-XX
- PRD: referenciado no cabeçalho do plano (campo `**PRD de referência:**`). Plano curto com `nenhum` não tem PRD, e isso não é lacuna: os `CA-XX` estão no bloco `**Cenários:**` da tarefa
- Arquitetura: `docs/architecture/proposta-arquitetural.md`
- CLAUDE.md: raiz do repositório

Se algum não existir, **registre como lacuna no relatório** e continue com review degradado. Não invente.

### Passo 3 — Descobrir a stack

Use a cascata em `references/stack-detection.md` da skill `reviewer-leanwork`:

1. Proposta arquitetural (seção 6.2 Containers + Restrições)
2. CLAUDE.md do projeto
3. Inspeção do repositório (`*.csproj`, `package.json`, etc.)
4. Pergunta ao usuário

Documente a stack descoberta e a fonte no preâmbulo do relatório.

### Passo 4 — Despachar o verificador num contexto limpo

A review roda num **sub-agente fresco**, não neste contexto. A razão é direta: se `/leanwork-execute` acabou de implementar a tarefa nesta mesma conversa, quem revisa tem o raciocínio da implementação inteiro em memória e tende a confirmar a própria intenção em vez de ler o que o código faz. Autor e verificador precisam ser contextos diferentes.

Despachar um sub-agente **read-only sobre a árvore do projeto**, instruído a aplicar a skill `reviewer-leanwork` e a devolver os findings — não a escrever arquivo nenhum.

A única escrita permitida ao verificador é o **scratch isolado do sensor de discriminação** (eixo 4), fora da árvore do projeto. O protocolo de `discrimination-sensor.md` existe justamente para que a mutação nunca alcance a worktree do usuário, e o passo de verificação de isolamento é o que sustenta a garantia.

**Caça a bug pelo review nativo.** Antes de despachar o verificador, com branch de tarefa, rodar o `/code-review` do Claude Code numa sessão própria (timeout de 10 minutos):

```bash
claude -p "/code-review medium <base>...task/PLAN-XXX-T-XX" --max-budget-usd 2 --allowedTools "Read,Grep,Glob,Bash(git diff:*),Bash(git log:*),Bash(git show:*)" < /dev/null
```

Roda em todas as trilhas; com `**Tipo:** Manutenção` no plano, usar `low` no lugar de `medium`. A saída vai inteira no payload, como candidatos a finding. Sem branch, sem o comando ou com falha (inclusive teto de custo), seguir sem ela e dizer no payload que não rodou: o verificador caça os bugs ele mesmo.

**Payload do verificador.** O sub-agente não herda esta conversa, então o payload precisa ser autossuficiente: nada nele pode dizer "a tarefa que acabamos de discutir". Enumerar, item a item:

1. A tarefa `T-XX` **copiada na íntegra** do plano — campos, critérios de aceite e testes a escrever, não o resumo dela
2. O **texto integral** de cada `RN-XX`, `CA-XX`, `ADR-XX` e `UI-XX` que a tarefa declara, copiado do artefato de origem. Referência por código não serve: o sub-agente não tem o PRD em contexto
3. O diff sob review — com branch de tarefa, a saída de `git diff <base>...task/PLAN-XXX-T-XX` e o nome da branch, para o verificador ler os arquivos inteiros nela
4. A stack detectada **e a fonte dela** (Passo 3)
5. Os padrões lidos do `CLAUDE.md` da raiz e do módulo afetado
6. Quando for round N+1, o relatório do round anterior
7. A saída do `check_commit.py` para cada commit da tarefa — os que citam a `T-XX` (`git log --grep "T-XX" --format=%h`), um por um:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/check_commit.py" --message "$(git log -1 --format=%B <hash>)" --plan docs/plans/PLAN-XXX-nome.md
   ```

   Sem commit ainda, enviar "sem commit — trailer não verificável" em vez da saída. É o insumo do eixo 2: o verificador interpreta, não reconfere à mão
8. A saída do `check_tests.py`, que aponta teste apagado, asserção removida, skip novo, teste novo sem asserção e linha de prova da tarefa sem teste no diff. Sem branch de tarefa, enviar "sem branch — não verificado":

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/check_tests.py" --base <base> --head task/PLAN-XXX-T-XX --plan docs/plans/PLAN-XXX-nome.md --task T-XX
   ```

9. A seção "Padrão de testes" do plano, copiada, e — em tarefa com `Telas:` — os caminhos das capturas de cada estado e das `.executando` salvas no passeio, mais a seção "Diferenças em relação à fonte" da SPEC-UI. O verificador abre as imagens; sem a `.executando`, dizer que o passeio não salvou
10. Quando a suíte completa já rodou sobre o commit sob review, o comando, o resultado e o hash. É fato verificável, não raciocínio: o verificador não roda a suíte inteira de novo, só os testes que cobrem o código da tarefa
11. A saída do `/code-review`, ou o motivo de não ter rodado
12. O `**Tipo:**` do plano e a seção "Motivo". Em Correção, também os diffs do commit citado em `Origem:`, quando identificado. O que cada tipo pede do verificador está na skill, seção "Review por tipo"
13. O hash da ponta da branch sob review (`git log -1 --format=%h task/PLAN-XXX-T-XX`), que vai para `**Commit revisado:**` no cabeçalho do relatório
14. A seção "Impacto" do plano, quando existe: o verificador confere se o que ela prometia manter continua igual
15. A instrução de **executar o sensor de discriminação** do eixo 4, com a profundidade derivada das `RN-XX` que a tarefa declara em `Implementa:`, e os **exemplos próprios** para duas dessas `RN-XX`, no mesmo scratch — é o verificador quem roda os dois, porque é ele quem tem o código sob review em contexto

O sensor exige capacidade de executar comandos (git e o runner de testes da stack). Se o sub-agente não tiver essa capacidade no ambiente, ele não improvisa: devolve a seção "Sensor de discriminação" registrando que não rodou e por quê, como manda `discrimination-sensor.md`. Ausência declarada é informação; seção omitida é silêncio que passa por aprovação.

**O que NÃO entra no payload, e por quê:**

- **O raciocínio da implementação** — como a solução foi pensada, que alternativas foram descartadas
- **As justificativas de quem executou** — "fiz assim porque o handler já fazia X"
- **Qualquer narrativa sobre por que uma escolha foi feita**

Esses três itens transformam a review em avaliação da explicação, não do código. Um verificador que recebe a justificativa julga se ela é convincente; um verificador que recebe só o spec e o código julga se o código cumpre o spec — que é a pergunta do review. Incluir o raciocínio reintroduz exatamente o viés que o sub-agente existe para eliminar, e de quebra reintroduz o vazamento de contexto: payload largo demais é o mesmo contexto com outro nome.

O sub-agente devolve os findings `R-XX` com severidade. **Quem escreve o relatório, salva o arquivo, edita o plano e integra a branch é o orquestrador** — Passos 5 a 7 seguem aqui, não lá. O orquestrador transcreve: severidade e recomendação são as que o verificador devolveu, e discordância vai para o chat, nunca para o relatório.

**Fallback — modo degradado.** Se não houver capacidade de sub-agente disponível no ambiente, rodar a review inline **e avisar no chat que autor e verificador são o mesmo contexto nesta execução**. O aviso não é opcional: é a única coisa que impede uma review degradada de passar por verificação independente.

A skill `reviewer-leanwork` continua sendo a fonte do método — os 5 eixos (aderência ao plano, rastreabilidade, aderência ao spec, cobertura de teste, qualidade do código), mais o 6º de conformidade de interface quando o projeto tem SPEC-UI — e o relatório segue o template dela.

### Passo 4b — Fechamento *(no lugar do round 2)*

Aqui, **finding a fechar** é todo `Bloqueante` e todo `Importante`, com ou sem a linha `**Corrigir antes de integrar:** sim`; os passos abaixo valem para os dois. O `Importante` pode ser adiado se o usuário decidir: a linha dele no Fechamento leva `—` no commit, `usuário: "as palavras dele"` na prova e `adiado` no resultado. Sem linha nenhuma, o gate do Passo 7 barra o merge.

Quando o último relatório da tarefa tem finding a fechar e a correção já foi commitada na branch, a review não roda de novo: o verificador já disse o que estava errado, e o que falta é provar que cada um foi corrigido:

1. **Cada finding a fechar tem o seu commit.** Listar os commits da branch posteriores ao relatório (`git log <commit do relatório>..task/PLAN-XXX-T-XX`). A mensagem do commit de correção cita o finding (`Corrige R-01 (REVIEW-PLAN-001-T-03-2026-06-15)`); sem isso, perguntar ao usuário qual commit corrige qual finding
2. **Cada finding a fechar tem a sua prova.** É o teste que falharia sem a correção: o que o finding pediu, ou o da linha de prova do `CA` afetado. Finding sem teste que o prove não fecha — a correção precisa trazer o teste
3. **Rodar só essas provas**, com o comando do Padrão de testes e um filtro que as selecione, e o `check_tests.py --plan --task`. Filtro que não seleciona nada não é verde: conferir na saída que cada teste rodou
4. **Review da correção, só quando ela mexeu em produção** (arquivo que não é teste nem documento). Um sub-agente fresco, read-only, lê **apenas** o diff dos commits de correção (`git diff <commit revisado>..task/PLAN-XXX-T-XX`), com o texto dos findings corrigidos e das `RN`/`CA` que eles citam. Responde duas perguntas: cada finding foi mesmo corrigido? A correção criou comportamento errado que alguém pode encontrar em uso? Sem sensor, sem `/code-review`, sem relatório novo e sem procurar teste fraco ou estilo; o que não for comportamento errado, com `arquivo:linha` e o exemplo que o mostra, não volta. Se achar problema, corrigir num commit que cita o mesmo `R-XX`, com teste, e mandar ler **só mais uma vez**; se ainda houver problema, parar e levar ao usuário. A dispensa é só dele, com as palavras registradas
5. **Escrever a seção "Fechamento" no mesmo relatório** — é a única edição permitida num relatório já salvo: o comando com o resultado e o commit, a saída do `check_tests.py`, a linha `**Review da correção:**` com ✅ ou ❌ e o commit da ponta que foi lida (ou `dispensada — usuário: "as palavras dele"`), quando o item 4 se aplicou, e uma linha por finding a fechar, com commit, prova e ✅ ou ❌. O gate (`validate_review.py`) confere que nenhum ficou sem linha

**Correção opcional.** `Sugestão` que o usuário pediu para corrigir entra no Fechamento do mesmo jeito: commit que cita o `R-XX`, prova e uma linha na tabela. A marca `Corrigir antes de integrar` é do verificador: não acrescentá-la depois. Se a tarefa já foi integrada, recriar a branch a partir da base (`git switch -c task/PLAN-XXX-T-XX <base>`), corrigir nela e integrar de novo pelo Passo 7. Vários findings pedidos juntos vão numa integração só. Em `**Testes rodados:**`, citar o commit da ponta da branch: é com ele que o gate compara o código.

Com tudo ✅ ou adiado, seguir para o Passo 6 no caminho "sem Bloqueante" (se estava `Bloqueado`, a tarefa volta a `Concluído` e o `**Bloqueio:**` sai) e para o Passo 7 (integrar). Com algum ❌, **não há terceiro round**: parar, mostrar ao usuário o que continua falhando e deixar a branch aberta. A decisão de rodar um verificador de novo é dele.

A review da correção não é um round 2: olha só o que a correção mudou, por comportamento errado, e termina em no máximo duas passadas. No piloto, cerca de 400 linhas de produção de 15 tarefas entraram como correção sem que ninguém além do autor as lesse. Correção que mexeu em muito mais do que o finding pedia é motivo para perguntar ao usuário se ele quer um round completo.

### Passo 5 — Salvar o relatório

Sugira salvar em `docs/reviews/REVIEW-PLAN-XXX-{T-XX}-{data-iso}.md`. Se o projeto usa outra convenção (ex.: comentário direto no PR sem versionar), perguntar ao usuário.

**Gate — validar o relatório antes de entregar.** O hook do plugin roda `validate_review.py` a cada gravação em `docs/reviews/` e devolve os `ERROR` (finding sem `arquivo:linha`, cobertura sem evidência, recomendação fora do vocabulário ou incoerente com `Bloqueante`): corrigir até passar; relatório reprovado não é entregue.
Sem o hook, rodar `python "${CLAUDE_PLUGIN_ROOT}/scripts/validate_review.py" docs/reviews/REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD.md` — exit diferente de zero é PARE; `WARN` não reprova. Se o `Bash` pedir confirmação apesar do `allowed-tools`, é regra mais larga nas settings do usuário (`permission-catalog.md`, "Sombra de prefixo entre baldes"): confirmar ou ajustar, nunca pular a validação.
Sem execução de código, conferir à mão e dizer no chat que o relatório não passou pelo gate automático (ver README, "Degradação silenciosa").

Após gerar o relatório, mostrar ao usuário:

- Recomendação final (`✅ Aprovado / ⚠️ Aprovado com ressalvas / ⛔ Bloqueado`)
- Contagem por severidade
- Link/caminho do arquivo gerado
- Os 1-3 findings mais críticos em destaque (para o usuário decidir se vale ler o relatório completo)

### Passo 6 — Devolver o resultado ao plano

O review só existe para o resto do pipeline se o plano souber dele. Se houver **pelo menos um finding `Bloqueante`**:

1. Mudar o campo `**Status:**` da `T-XX` no plano para `Bloqueado`
2. Preencher o campo `**Bloqueio:**` da tarefa com a referência ao relatório e aos findings que bloquearam — ex.: `R-01, R-03 (REVIEW-PLAN-001-T-04-2026-06-15)`

Confirmar com o usuário antes de editar o plano, e avisar se a tarefa estava marcada como `Concluído`: essa é a inconsistência entre estado declarado e estado validado que o `/leanwork-trace` reporta como grave.

Sem findings bloqueantes, **não** mexer no plano — `Aprovado com ressalvas` não muda o estado da tarefa. `Importante` adiado pelo usuário vira tarefa nova via `planner-leanwork` quando justificar.

Depois de um **Fechamento com tudo ✅** (Passo 4b), devolver o `**Status:**` da tarefa para `Concluído` e remover o campo `**Bloqueio:**`. O relatório continua `Bloqueado` — é o veredicto do verificador — e o Fechamento completo é o que o `/leanwork-pipeline` e o `/leanwork-trace` leem para não tratar a review como aberta.

O plano é a fonte de verdade do estado: um review bloqueante que não aparece nele é invisível para `/leanwork-pipeline`, e a tarefa segue sendo sugerida como pronta.

### Passo 7 — Integrar a branch da tarefa

**Antes do merge, conferir que o código que entra é o que foi lido**, com a branch da tarefa já com o relatório commitado:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/validate_review.py" docs/reviews/REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD.md --integrate task/PLAN-XXX-T-XX
```

**O merge vai em comando separado, depois de ler a saída do gate.** Gate e merge no mesmo comando já integrou código reprovado: um `| tail` ou um `;` esconde o exit. O hook do plugin (`hook_merge.py`) confere isso antes de cada `git merge` de `task/PLAN-XXX-T-XX` e barra o merge sem relatório commitado, com o gate reprovado ou com outro comando na frente (só `git switch` pode vir antes dele; o que vem depois do merge passa), e aceita um merge de tarefa por comando. Barrado, corrigir a causa; nunca contornar.

Exit diferente de zero é PARE: ou um finding ainda segura a integração, ou o código mudou depois do commit conferido. Mudança que corrige finding passa pelo Fechamento (Passo 4b), inclusive `Importante` que o usuário pediu para corrigir; mudança sem relação com finding pede review nova. `WARN` de commit revisado ausente (relatório antigo): dizer ao usuário que não deu para conferir e perguntar se integra.

Só com branch de tarefa (Passo 1). Primeiro, commitar na branch o relatório e, se o Passo 6 mexeu nele, o plano — `git add` desses arquivos, mensagem com o trailer `Refs: PLAN-XXX/T-XX`, conferida pelo `check_commit.py` como no `/leanwork-execute`.

- **Com `Bloqueante`:** a branch fica como está e o trabalho continua nela. Avisar que a correção é commitada na própria `task/PLAN-XXX-T-XX`, um commit por finding citando o `R-XX`, e que o próximo `/leanwork-review T-XX` faz o Fechamento (Passo 4b), sem review nova da tarefa. Não integrar
- **Sem `Bloqueante`, com `Importante` e sem Fechamento:** não integrar ainda. A tarefa segue `Concluído`; a correção é feita na branch, um commit por finding citando o `R-XX`, e em seguida vem o Passo 4b
- **Fechamento com algum ❌:** não integrar; a branch fica aberta e a decisão é do usuário
- **Nada a fechar** (`Aprovado`, ou `Aprovado com ressalvas` só com `Sugestão`, já perguntada ao usuário), **ou Fechamento com tudo ✅ ou adiado**: `git switch <base>` e `git merge --no-ff task/PLAN-XXX-T-XX`, com a mensagem `Integra T-XX: <título da tarefa>` e o trailer `Refs: PLAN-XXX/T-XX`. Merge sem conflito → `git branch -d task/PLAN-XXX-T-XX`; o `-d` minúsculo recusa apagar o que não foi integrado, e é essa recusa que se quer
- **Conflito:** `git merge --abort`, voltar para a branch da tarefa e listar os arquivos em conflito. Não resolver por conta própria — resolução de conflito é código novo que nenhuma review leu

`git merge` e `git commit` ficam fora do `allowed-tools` de propósito: a confirmação de permissão é o último ponto em que o usuário vê o veredicto antes de a tarefa entrar na base. Sem push: publicar é decisão do usuário.

Com a integração feita, a base tem a tarefa `Concluído` e o relatório que a aprovou, e `/leanwork-pipeline` passa a sugerir a próxima.

## Casos especiais

### Review de PR com múltiplas tarefas

Se o PR entrega mais de uma tarefa (ex.: T-04, T-05, T-06 num único commit), gerar **um relatório por tarefa** e mostrar resumo agregado. Não misturar tudo num relatório só.

### Review de segundo round (re-review)

Só quando o usuário pede um verificador de novo — depois de um Fechamento com ❌, ou porque a correção mexeu em mais do que o finding. Sem esse pedido, a chamada depois de um `Bloqueado` é o Fechamento (Passo 4b).

Se já existe `REVIEW-PLAN-XXX-{T-XX}-*.md` para a mesma tarefa:

1. Determinar o round: contar os relatórios existentes da tarefa, no mesmo plano. O novo é o round N+1 (sem sufixo = round 1, `-round2`, `-round3`, ...)
2. Ler o **relatório mais recente** e preencher a seção "Round anterior" do template, item a item: cada `R-XX` do round anterior marcado como resolvido, persistente ou não verificável
3. Salvar como `REVIEW-PLAN-XXX-{T-XX}-{data-iso}-round{N+1}.md`. Não editar o relatório anterior — o histórico de qualidade da tarefa é a sequência deles
4. Numerar os findings novos a partir de `R-01` **deste** relatório. A numeração de `R-XX` é local ao relatório: ao citar um finding fora dele, qualificar com o nome do arquivo (`R-01 (REVIEW-PLAN-001-T-04-2026-06-15)`)

### Projeto sem artefatos SDD

Se não há plano nem PRD, oferecer code review genérico mas **avisar que não há rastreabilidade** e sugerir rodar `/leanwork-pipeline` para projetos futuros.

### Stack não detectada

Se nenhuma das 3 primeiras tentativas de detecção funcionou e o usuário não responde a pergunta de stack, parar e pedir esclarecimento — não fazer review chutando convenções.

## Regra de ouro

Não substitua a leitura humana do PR — complemente. O review estruturado serve para **não esquecer de checar coisas óbvias** e para **manter rastreabilidade**. Decisões finais ficam com pessoas.
