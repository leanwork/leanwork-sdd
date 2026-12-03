# Sensor de discriminação

Protocolo do eixo 4 para responder a pergunta que "o teste existe e passa" não responde: **este teste pegaria o bug?**

A técnica é injeção de falha. Introduz-se um defeito deliberado no comportamento sob teste e observa-se se a suíte quebra. Se quebrar, o teste **discrimina** aquele comportamento — o mutante morreu. Se passar com o defeito no lugar, o teste não discrimina, e o critério que ele supostamente cobre segue descoberto.

O protocolo é stack-agnóstico. Nenhuma ferramenta de mutation testing é obrigatória — quando a stack do projeto tem uma boa (Stryker, PIT, mutmut, `cargo-mutants`), usá-la é preferível nas tarefas de risco alto, mas a ausência dela nunca é motivo para pular o sensor.

---

## Antes de tudo: onde o sensor roda

**O sensor nunca muta a worktree do usuário.** Ele injeta um defeito em código real; se o isolamento falhar, o defeito fica no repositório de quem pediu a review. Todo o protocolo abaixo existe em torno dessa garantia, e os passos 1 e 6 são o que a sustenta.

### `git stash` é proibido

Não como preferência de estilo — porque **não funciona** para este uso:

- Numa árvore limpa, `git stash` **não cria entrada nenhuma**. O comando sai sem erro e sem ter guardado nada.
- O `git stash pop` seguinte, portanto, não tem o que restaurar — e, pior, não reverte uma mutação que foi aplicada **depois** do stash.
- Resultado: o defeito injetado permanece na worktree real, e o revisor acredita que restaurou.

A sequência "stash → mutar → testar → pop" parece simétrica e não é. Usar `git worktree`, ou a cópia de arquivos descrita no passo 2.

---

## Os sete passos

A ordem importa. O baseline vem antes de qualquer escrita, e a verificação de isolamento vem depois de qualquer descarte.

### 1. Capturar o baseline

```bash
git status --porcelain
```

Na worktree **real**, antes de tocar em qualquer coisa. Guardar a saída literal. É contra ela que o passo 6 compara.

Não exigir árvore limpa: revisar trabalho não commitado é caso normal. O que importa é que o estado no fim seja **idêntico** ao do começo, seja ele qual for.

### 2. Preparar o scratch isolado

```bash
git worktree add <scratch> HEAD
```

`<scratch>` fora da árvore do projeto (um temporário do sistema). O scratch nasce em `HEAD`; se a review é de trabalho não commitado, copiar para dentro dele os arquivos modificados antes de mutar.

**Sem git, ou com `git worktree` indisponível:** copiar **apenas os arquivos afetados pela tarefa** para um diretório temporário e apontar o runner de testes para lá. Copiar o repositório inteiro não é alternativa aceitável — é lento, e a cópia larga aumenta a chance de o runner escrever de volta em caminho errado.

**Repositório em merge ou rebase em andamento:** `git worktree add` falha ou produz estado confuso. Não tentar contornar. Reportar ao usuário que o sensor não rodou e por quê, e seguir a review sem ele — com a lacuna declarada no relatório. Um sensor que exige do usuário abortar um rebase em andamento para acontecer custa mais do que entrega.

### 3. Enumerar os pontos de decisão e injetar as falhas

**Somente dentro do scratch.** A mutação vai no código **novo da tarefa**, não em código pré-existente — o sensor mede os testes que esta review está avaliando.

**Enumerar antes de mutar.** No round 1, o verificador lista **todos** os pontos de decisão do código novo que realizam uma `RN-XX` de `Implementa:` ou um `CA-XX` de `Valida:`:

- condição e operador de comparação (`>` contra `>=`, `&&` contra `||`)
- constante que a regra fixa (limite, prazo, tamanho de lote, timeout)
- ramo de erro (o `catch`, o retorno de falha, o status de recusa)
- guarda (validação de entrada, checagem de permissão, retorno antecipado)
- efeito colateral que a regra exige (a escrita, o evento, a notificação)

Cada ponto recebe um número, o `arquivo:linha` e, na coluna RN/CA do registro, a `RN-XX` ou o `CA-XX` que realiza.

Entram também os **pontos de interface** do código novo: rótulo e texto, atributo de acessibilidade (`aria-*`, `alt`, `role`), ordenação visual e constante que nenhuma `RN-XX` fixa. Quando nenhuma `RN-XX` nem `CA-XX` da tarefa fixa o valor, a coluna RN/CA leva `—`, e sobrevivente nesse ponto é `Importante` (passo 7). Ponto do **piso de segurança** (PII em log, segredo no código) leva `Piso` na coluna, nunca `—`. O resto do código novo que não realiza nenhuma das duas fica fora da enumeração; o litmus da asserção rasa continua a cobri-lo por leitura. A lista é feita **antes** da primeira mutação, para que o resultado de uma mutação não decida quais pontos entram.

**Tarefa sem `RN-XX` nem `CA-XX`.** Tarefa só de ADR, ou de plano sem PRD, pode ter código e testes sem declarar regra nem cenário. Nesse caso a enumeração usa os itens de `Critério de aceite (testável):` da tarefa, as `ADR-XX` de `Decisões base:` e as decisões do plano (seção 3) que fixam o comportamento do código da tarefa, e a coluna RN/CA do registro cita o critério, a ADR ou a decisão, que contam como `RN`/`CA` para a severidade. Sem nenhuma dessas fontes, ou sem código executável novo, o sensor não roda, e a seção do relatório registra "sensor sem alvo declarado" e a razão.

**Um mutante por ponto, e a regra de parada.** Cada ponto recebe uma mutação: a implementação errada mais provável daquele ponto. Mutante morto fecha o ponto; não se tenta uma segunda mutação nele. Ponto já coberto por mutante morto do mesmo tipo (a mesma guarda num helper chamado de dois handlers, a mesma constante lida em dois lugares) não é mutado de novo: entra no registro como "coberto por #N". Mutante sobrevivente também fecha o ponto: o finding já está dado, e mais mutações no mesmo lugar só repetiriam a evidência.

**Agrupar por arquivo.** Para conter o custo, as mutações rodam arquivo a arquivo no mesmo scratch: aplicar a mutação de um ponto, rodar o filtro de testes do módulo (não a suíte inteira), restaurar o arquivo e seguir para o próximo ponto do mesmo arquivo. O scratch é descartado uma vez, no fim (passo 5).

**Restaurar a partir da cópia intacta, não de `HEAD`.** Antes da primeira mutação, guardar no scratch uma cópia de cada arquivo que vai ser mutado (`<arquivo>.orig`) e restaurar a partir dela entre uma mutação e outra. `git checkout -- <arquivo>` volta o arquivo para a versão de `HEAD`: quando a review é de trabalho não commitado, e o passo 2 copiou para o scratch os arquivos modificados, isso apaga o código da tarefa, e a partir da segunda mutação o sensor mede o código anterior a ela; com arquivo novo, o comando falha. Ele só serve quando o scratch reflete exatamente o commit sob review. No fallback sem git, a cópia intacta é o único jeito de restaurar.

**O round 1 é a única busca ampla.** Todos os sobreviventes do round 1 entram no relatório de uma vez, para que a correção trate todos juntos. Os rounds seguintes não refazem a enumeração e revisam o delta, o diff desde o `**Commit revisado:**` do relatório anterior. Mutam de novo os pontos que sobreviveram no round anterior, que é a conferência dos findings dele (a asserção foi fortalecida?), e enumeram só os pontos de decisão novos do delta. Ponto antigo que o delta não tocou não volta a ser procurado.

Catálogo de mutações, todas comportamentais:

| Mutação | Exemplo |
|---|---|
| Inverter condição booleana | `if (x)` → `if (!x)`; `>` → `>=` |
| Trocar valor de retorno | status code errado, campo errado, `0` no lugar do valor calculado |
| Off-by-one | limite de laço ou índice deslocado em 1 |
| Remover efeito colateral | tirar a escrita que a `RN-XX` exige |

Mutação de formatação, de nome de variável ou de comentário não serve: não muda comportamento, então não mede nada.

Escolher a mutação pela **implementação errada mais provável** daquele trecho, não pela mais fácil de aplicar.

### 4. Rodar os testes

Rodar, contra o scratch, os testes que cobrem o código mutado — o filtro de testes do módulo, uma vez por mutação. A suíte inteira serve, mas é desperdício quando o alvo é conhecido.

### 5. Confirmar que o mutante morreu, e descartar o scratch

Mutante **morto** = os testes falharam. É o resultado esperado.

Descartar o scratch antes de qualquer conclusão:

```bash
git worktree remove <scratch> --force
```

### 6. Verificar o isolamento

```bash
git status --porcelain
```

De novo, na worktree real, e comparar com o baseline do passo 1.

**Divergiu: PARE.** Restaurar a worktree ao estado do baseline, avisar o usuário, e tratar a execução do sensor como **inválida**. Resultado de run inválida **não se reporta** — nem como mutante morto, nem como sobrevivente. Uma run cujo isolamento falhou não diz nada sobre a qualidade dos testes; diz que o procedimento quebrou.

Este é o passo que torna a técnica segura, e é o primeiro a ser cortado numa reescrita apressada. Sem ele o sensor é uma forma de deixar defeito no código dos outros.

### 7. Interpretar o resultado

**Mutante sobrevivente** — os testes passaram com o defeito no lugar — significa que os testes não discriminam aquele comportamento. Quando o ponto realiza uma `RN-XX` ou um `CA-XX` da tarefa, ou o piso de segurança, é **finding `Bloqueante`**: teste que não pega o bug de uma regra é teste que não existe. Sobrevivente em rótulo, texto, `aria-*`, ordenação visual ou constante que nenhuma `RN-XX` fixa é **`Importante`**, e a linha do registro leva `—` na coluna RN/CA (lista em `review-checklist.md`, "O que desce para `Importante`").

O finding aponta a **asserção fraca**, não a mutação. A correção certa é fortalecer a asserção para verificar o comportamento real; a correção errada é acrescentar um teste que mate exatamente aquela mutação e mais nada.

---

## Profundidade proporcional ao risco

| Contexto | Profundidade |
|---|---|
| Round 1 — toda tarefa que tenha teste | Todos os pontos de decisão enumerados no passo 3, um mutante por ponto. Sem `RN`/`CA`, a enumeração parte dos critérios de aceite e das `Decisões base:`; sem nenhum dos três, "sensor sem alvo declarado" |
| Round 1 de tarefa que toca dinheiro, autenticação/autorização ou integridade de dados | A mesma enumeração, mais a ferramenta de mutation testing da stack quando existir, restrita aos arquivos da tarefa |
| Rounds seguintes | Os sobreviventes do round anterior, para conferir os findings, e os pontos de decisão novos do delta desde o commit revisado |

A classificação de risco sai de duas fontes objetivas: as `RN-XX` que a tarefa declara em `Implementa:`, e os atributos de qualidade priorizados na proposta arquitetural. **Não sai do palpite do revisor** — senão a profundidade acompanha o tempo disponível em vez do risco.

---

## Registro no relatório

Toda execução do sensor vai para a seção "Sensor de discriminação" do relatório, com o round, o mecanismo de isolamento usado e **uma linha por ponto enumerado** — morto, sobrevivente ou coberto por outro ponto, não só os sobreviventes. A lista inteira é o que mostra que a busca foi exaustiva: um relatório que só traz os sobreviventes não distingue "todos os outros pontos morreram" de "os outros pontos não foram tentados". Sensor que roda e não é registrado é invisível e não auditável — exatamente o tipo de regra que o pipeline existe para eliminar.

Quando o sensor **não** rodou (sem suíte executável, repositório em rebase, ambiente sem execução de código), a seção registra isso e a razão. Ausência declarada é informação; seção omitida é silêncio que passa por aprovação.
