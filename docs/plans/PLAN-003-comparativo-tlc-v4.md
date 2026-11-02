# Plano de Execução: Adaptações da comparação com `tlc-spec-driven` v4.1.0

**PRD de referência:** nenhum — plano derivado da comparação com `tlc-spec-driven` v4.1.0 (ver seção 3)
**Cliente/Produto:** Leanwork — plugin `leanwork-sdd` (o próprio repositório)
**Stack:** Markdown (skills e comandos do Claude Code) + Python 3.8+ stdlib (scripts de validação)
**Autor:** Mick Banagouro
**Data:** 2026-11-02
**Status:** Em execução
**Aprovado:** 2026-11-02 — usuário: "crie a branch e execute um item por vez, só pare quando precisar que eu decida algo"

---

## 1. Resumo executivo *(obrigatória)*

A comparação com a v4.1.0 do `tlc-spec-driven` (a anterior foi com a 3.3.0) mostrou seis ideias de baixo custo e uma de alto valor que cabem no pipeline sem mudar o seu desenho. As seis baratas viram quatro fases curtas: registro de aprovação humana no PRD e no plano, reconciliação do `Status` com o git no `status.py`, autoverificação de teste antes da review e "exemplos próprios" no reviewer, e fechamento do PRD frase a frase. A sétima — **prova executável por `CA-XX`** — muda o contrato do plano e fica numa fase à parte, atrás de uma decisão de desenho, sem tarefas detalhadas até a decisão sair.

O corte segue o do PLAN-002: entra o que reforça a verificação ou tira estado do texto e põe no git e em script; fica de fora o que replica a coreografia do TLC (lotes de workers, camada de lições, auto-sizing).

## 2. Estratégia de entrega *(obrigatória)*

**Modelo de entrega:** incremental por fase, na branch `improvement/comparativo-tlc-spec-driven-v4`. Cada fase deixa o plugin consistente e com `selftest.py` verde. As Fases 1 a 4 e a 6 saem como **2.3.0**. A Fase 5, se aprovada, sai como release própria.

**Critério geral de "pronto":**

- `python scripts/selftest.py` sai com 0, cobrindo cada gate ou script alterado
- `python scripts/validate_plan.py docs/plans/PLAN-003-comparativo-tlc-v4.md` sai com 0
- `claude plugin validate .` passa
- Nenhum plano ou PRD existente passa a falhar: toda checagem nova entra como `WARN`

**Fora de escopo** (registrado para não virar scope creep): camada de lições (`lessons.py`), workers em lote e a linha `Dispatched`, auto-sizing, EARS no lugar de Gherkin, skill única. A conferência de telas contra captura fica como questão em aberto (seção 9), não como tarefa.

## 3. Premissas e decisões *(obrigatória se houver)*

> ⚠️ **Premissa:** a fonte é a skill `tlc-spec-driven` v4.1.0 (Felipe Rodrigues, Tech Leads Club, CC-BY-4.0), cópia local em `compare/tlc-spec-driven/`. Tudo o que se adota é **adaptação**: as práticas existiam antes do TLC (aprovação registrada, reconciliação de estado com o controle de versão, caso de teste exploratório). O conteúdo validado é o do pipeline Leanwork (`T-XX`, `CA-XX`, `RN-XX`), que o TLC não tem. T-08 credita no `REFERENCES.md`.

> ⚠️ **Premissa:** a leitura da v4.1.0 foi parcial — `SKILL.md`, `implement`, `validate`, `memory`, `verify-screens`, `coding-principles` e trechos de `tasks` e `specify`. O código dos scripts do TLC não foi lido, e nada neste plano depende dele: os scripts do Leanwork são escritos a partir do que já existe (`status.py`, `check_commit.py`, `validate_plan.py`).

> ⚠️ **Premissa:** não há PRD, ADR nem SPEC-UI na origem — os campos `Implementa:`, `Valida:`, `Decisões base:` e `Telas:` estão **ausentes**, como nos PLAN-001 e PLAN-002. A verificação de cada tarefa é inspeção objetiva dos critérios de aceite ou o `selftest.py`.

Decisões já tomadas (não reabrir sem passar pelo ponto de validação humana correspondente):

- **Decisão:** toda checagem nova nasce como `WARN`, nunca `ERROR`. Plano e PRD já existentes em projetos consumidores continuam passando.
- **Decisão:** a aprovação humana é **registrada pelo usuário ou com as palavras dele**, nunca escrita pelo agente por conta própria. O agente só preenche o campo com a fala citada.
- **Decisão:** a reconciliação com o git usa o trailer `Refs: T-XX` que já existe. Sem git, o `status.py` degrada em silêncio útil: avisa que não reconciliou, como já faz o resto do pipeline.
- **Decisão:** a prova executável por `CA-XX` (Fase 5) não entra na 2.3.0. Muda o formato da tarefa e precisa de decisão de desenho antes de qualquer código.

## 4. Mapa de dependências *(obrigatória se houver mais de 5 tarefas)*

```mermaid
graph TD
    T01[T-01 campo Aprovado nos templates] --> T02[T-02 validate_plan e execute leem Aprovado]
    T03[T-03 status.py reconcilia com git] --> T04[T-04 pipeline interpreta divergência]
    T05[T-05 autoverificação no execute]
    T06[T-06 exemplos próprios no reviewer]
    T07[T-07 frase a frase no PRD]
    T02 --> T08[T-08 desenho da prova por CA]
    T04 --> T08
    T05 --> T09[T-09 release 2.3.0]
    T06 --> T09
    T07 --> T09
    T02 --> T09
    T04 --> T09
```

`T-01` a `T-07` são independentes entre as fases, exceto onde a seta indica. `T-08` é o gate da Fase 5 e **não bloqueia** a release 2.3.0.

## 5. Fases *(obrigatória)*

### Fase 1 — Registro de aprovação humana

**Objetivo da fase:** o PRD e o plano passam a registrar quem aprovou e com que palavras, em vez de só declarar `Status`.

**Critério de conclusão da fase:** o campo existe nos templates, o gate avisa quando falta, e o `/leanwork-execute` confere antes de escrever código.

---

#### T-01 — Declarar o campo `**Aprovado:**` nos templates e nas regras

- **Status:** Concluído
- **Complexidade:** Baixa
- **Depende de:** nenhuma
- **Portas de mão única:** nenhuma

**Descrição:**
Acrescentar a linha `**Aprovado:** AAAA-MM-DD — usuário: "<fala>"` ao cabeçalho do PRD (`prd-template.md`) e do plano (`plan-template.md`, `plan-template-quick.md`). Regra pinada nas skills `prd-leanwork` e `planner-leanwork`: a linha só é escrita com a fala do usuário; aprovação que ele não deu não se registra. Documentar o campo em `templates/id-conventions.md`.

**Critério de aceite (testável):**
- Os três templates trazem o campo `**Aprovado:**` no cabeçalho, com o formato acima
- `prd-leanwork` e `planner-leanwork` têm, nas "Regras pinadas", a regra de nunca escrever aprovação que o usuário não deu
- `templates/id-conventions.md` descreve o campo e diz que ele é opcional em artefatos anteriores à 2.3.0

**Testes a escrever:**
- *Não aplicável* — mudança em markdown de instrução; a parte executável vem em T-02.

**Riscos / pontos de atenção:**
- Agente que preenche a linha por conta própria derrota o propósito. A regra pinada precisa ser explícita e a verificação do T-02 só detecta ausência, não falsidade

---

#### T-02 — `validate_plan.py` avisa a falta de aprovação e o `/leanwork-execute` confere

- **Status:** Concluído
- **Complexidade:** Baixa
- **Depende de:** T-01
- **Portas de mão única:** nenhuma

**Descrição:**
`validate_plan.py` emite `WARN` quando o `**Status:**` do plano é `Em execução` ou `Concluído` e não há linha `**Aprovado:**`. Plano `Rascunho` não é avisado. O Passo 3 do `/leanwork-execute` passa a ler a linha: ausente, pede ao usuário que aprove e **para**, sem escrever a linha ele mesmo. O `selftest.py` ganha os casos.

**Critério de aceite (testável):**
- Plano `Em execução` sem `**Aprovado:**` sai do `validate_plan.py` com exit 0 e um `WARN`
- Plano `Rascunho` sem a linha não gera `WARN`
- Plano com a linha bem formada não gera `WARN`
- `/leanwork-execute`, Passo 3, manda parar e perguntar quando a linha falta, e proíbe preenchê-la sem a fala do usuário

**Testes a escrever:**
- *Unit:* três casos do `validate_plan.py` no `selftest.py` — sem linha em `Em execução`, sem linha em `Rascunho`, com linha

**Riscos / pontos de atenção:**
- Planos antigos em `Em execução` passam a mostrar `WARN`. Aceito: é o sinal que se quer, e não reprova

---

### Fase 2 — Reconciliação do estado com o git

**Objetivo da fase:** o `Status` declarado no plano é conferido contra o histórico de commits, não só contra o que o agente escreveu.

**Critério de conclusão da fase:** `status.py` aponta as duas divergências e o `/leanwork-pipeline` as trata como inconsistência antes de sugerir a próxima ação.

---

#### T-03 — `status.py` cruza `Status` com os commits que citam a tarefa

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** nenhuma
- **Portas de mão única:** nenhuma

**Descrição:**
Para cada tarefa, o `status.py` busca no `git log` os commits com `Refs:` citando a `T-XX` (reaproveitando a leitura do trailer de `check_commit.py`). Dois campos novos no relatório: `concluidas_sem_commit` (tarefa `Concluído` sem nenhum commit com o trailer) e `commit_sem_conclusao` (tarefa `Pendente` com commit citando-a). A busca olha a base e as branches `task/*`, porque a tarefa em andamento vive na branch dela. Sem git ou fora de repositório, os dois campos saem vazios e o relatório diz `reconciliacao: indisponivel`.

**Critério de aceite (testável):**
- Plano com tarefa `Concluído` e nenhum commit `Refs: T-XX` lista a tarefa em `concluidas_sem_commit`
- Tarefa `Pendente` com commit `Refs: T-XX` numa branch `task/*` lista a tarefa em `commit_sem_conclusao`
- Tarefa coerente (status e commit batem) não aparece em nenhum dos dois
- Fora de um repositório git, o script sai com exit 0 e `reconciliacao: indisponivel`
- O número da tarefa não casa por prefixo: `T-1` não confunde com `T-10`

**Testes a escrever:**
- *Integration:* no `selftest.py`, repositório git temporário com planos e commits sintéticos cobrindo os quatro casos acima
- *Unit:* o casamento `T-1` contra `T-10`

**Riscos / pontos de atenção:**
- A numeração de `T-XX` recomeça a cada plano. Com mais de um plano no repositório, o trailer sozinho é ambíguo: limitar a busca aos commits cujo trailer cite a tarefa **e** cujo arquivo de plano, no mesmo commit, seja o plano em análise, ou registrar a ambiguidade como `WARN`. Decidir na implementação e anotar a escolha aqui
- `git log` em repositório grande: limitar ao intervalo `<base>..` quando houver base detectável

---

#### T-04 — `/leanwork-pipeline` e `/leanwork-trace` interpretam a divergência

- **Status:** Concluído
- **Complexidade:** Baixa
- **Depende de:** T-03
- **Portas de mão única:** nenhuma

**Descrição:**
Em `leanwork-pipeline.md`, as duas divergências entram na lista "o que o script marcou como inconsistência", antes da sugestão de próxima ação: `Concluído` sem commit é grave (estado declarado sem lastro), `Pendente` com commit é aviso (provável `Status` esquecido). Em `leanwork-trace.md`, citar o campo como evidência de lastro.

**Critério de aceite (testável):**
- `leanwork-pipeline.md` lista os dois campos novos e a gravidade de cada um
- A prioridade de sugestão (bloqueios, validar, avançar) não muda
- `leanwork-trace.md` referencia `concluidas_sem_commit` onde fala de tarefa concluída sem evidência

**Testes a escrever:**
- *Não aplicável* — instrução em markdown; o comportamento do script já é testado em T-03.

**Riscos / pontos de atenção:**
- Não repetir a explicação da reconciliação nos dois comandos: ela vive em `status.py` e uma linha no pipeline. Regra do PLAN-002 contra passagens duplicadas

---

### Fase 3 — Qualidade do teste antes e durante a review

**Objetivo da fase:** o teste raso é barrado antes de chegar ao verificador, e o verificador ganha um segundo instrumento além do sensor.

**Critério de conclusão da fase:** o execute traz a autoverificação e o reviewer traz o exemplo próprio, sem duplicar o litmus da asserção rasa que já existe.

---

#### T-05 — Autoverificação de teste no Passo 6 do `/leanwork-execute`

- **Status:** Concluído
- **Complexidade:** Baixa
- **Depende de:** nenhuma
- **Portas de mão única:** nenhuma

**Descrição:**
Antes de commitar, o executor confere cada teste novo contra uma lista curta: asserta algo; não é raso (reusar o litmus de `reviewer-leanwork`, eixo 4, por referência, sem copiar); traça a um `CA-XX` ou critério da tarefa; testa o comportamento e não espiona contagem de chamadas quando o critério pede estado; controle de interface exige o gesto, não só o rótulo. A lista cita as trapaças conhecidas do TLC como adaptação (spy em vez de estado, tautologia, teste de biblioteca). Não vira gate: é autoverificação, e o juízo continua do verificador.

**Critério de aceite (testável):**
- O Passo 6 tem a autoverificação com os cinco itens
- O litmus é citado por referência ao eixo 4, não reescrito
- O texto diz que a autoverificação não substitui a review nem rebaixa finding

**Testes a escrever:**
- *Não aplicável* — instrução em markdown.

**Riscos / pontos de atenção:**
- Aumento de tamanho do `leanwork-execute.md`, que o PLAN-002 enxugou. Manter em no máximo ~12 linhas e medir o delta no CHANGELOG

---

#### T-06 — "Exemplos próprios" no eixo 3 do reviewer

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** nenhuma
- **Portas de mão única:** nenhuma

**Descrição:**
No eixo 3 de `reviewer-leanwork`, o verificador escolhe duas `RN-XX` da tarefa e tenta, em scratch isolado (o mesmo do sensor), um valor que nem o PRD nem os testes citam: o outro lado de uma fronteira, o conjunto vazio, um volume grande. Regra que quebra com o exemplo dele é finding. O exemplo é descartável e nunca commitado. A seção entra no `review-template.md`, e o `validate_review.py` não deve reprovar relatório antigo sem ela.

**Critério de aceite (testável):**
- O eixo 3 descreve o procedimento e exige o isolamento do `discrimination-sensor.md`
- O `review-template.md` tem a seção para registrar os exemplos tentados e o resultado
- Relatório de review anterior à 2.3.0, sem a seção, continua passando no `validate_review.py`
- Sem capacidade de executar comandos, o verificador registra que não rodou e por quê, como no sensor

**Testes a escrever:**
- *Unit:* no `selftest.py`, relatório sem a seção nova passa; relatório com a seção e finding bem formado passa

**Riscos / pontos de atenção:**
- Custo de tempo da review. Limitar a dois exemplos por tarefa e só para tarefas com `RN-XX` em `Implementa:`
- Reutilizar a verificação de isolamento do sensor em vez de criar outra: duas rotas de escrita em scratch dobram a superfície de falha

---

### Fase 4 — Fechamento do PRD

**Objetivo da fase:** nenhuma frase do pedido original some entre a entrevista e o PRD.

**Critério de conclusão da fase:** o `prd-leanwork` confere o pedido frase a frase antes de entregar.

---

#### T-07 — Passo "frase a frase do pedido" no `prd-leanwork`

- **Status:** Concluído
- **Complexidade:** Baixa
- **Depende de:** nenhuma
- **Portas de mão única:** nenhuma

**Descrição:**
Antes de "Ao entregar o PRD", o agente relê o pedido original uma frase por vez e confere onde cada uma caiu: numa `RN-XX`, num `CA-XX`, em "fora de escopo" ou numa pergunta aberta. Frase sem destino é requisito perdido: vira pergunta ao usuário, não suposição. Verificar se o `prd-template.md` já tem seção de fora de escopo; se não tiver, usar "Questões em aberto".

**Critério de aceite (testável):**
- O `SKILL.md` do `prd-leanwork` tem o passo, antes da entrega, com os quatro destinos possíveis
- O passo diz que frase sem destino vira pergunta e nunca suposição
- O passo não duplica a lista de dimensões da Fase 1

**Testes a escrever:**
- *Não aplicável* — instrução em markdown.

**Riscos / pontos de atenção:**
- Pedido colado como PRD longo ou transcrição de reunião: "frase a frase" vira ruído. Limitar ao pedido original do usuário, não aos documentos anexos

---

### Fase 5 — Prova executável por `CA-XX` *(condicional, fora da 2.3.0)*

**Objetivo da fase:** trocar "o teste tem o nome `CA_XX_...`" por "o teste rodou e imprimiu a linha esperada". Só segue depois do ponto de validação humana da seção 8.

**Critério de conclusão da fase:** decisão registrada; as tarefas de implementação são detalhadas **depois** dela, em revisão deste plano ou em PLAN-004.

---

#### T-08 — Desenho da prova por `CA-XX` e decisão de seguir

- **Status:** Concluído
- **Complexidade:** Alta
- **Depende de:** T-02, T-04
- **Portas de mão única:** nenhuma *(é só desenho; a implementação, quando vier, toca o contrato público do plano)*

**Descrição:**
Escrever uma nota de desenho curta, em `docs/notas/NOTA-001-prova-por-ca.md` (não em `docs/plans/`, onde o hook valida tudo como plano) ou como ADR avulso via `architect-leanwork`, que responda: formato do campo `Prova:` na tarefa (comando do projeto e linha esperada, por `CA-XX`); como o script roda as provas (uma por vez, no `HEAD`, com a suíte de build antes); o que o `trace.py` passa a fazer com isso; como tratar runner que sai com 0 quando o filtro não seleciona nada — `dotnet test` é o caso do catálogo .NET da 2.2.0, e por isso a prova casa a **linha impressa**, não o exit code; o impacto em plano antigo (campo opcional, `WARN`); e se a prova substitui ou complementa o sensor de discriminação. Terminar com a recomendação: seguir, adiar ou descartar.

**Critério de aceite (testável):**
- A nota existe, responde cada pergunta acima e traz exemplo de campo `Prova:` para `dotnet test` e para mais uma stack
- A nota compara com o que existe hoje e diz o que a prova acrescenta. *Correção feita na execução: o `trace.py` não cruza `CA-XX` com teste, nem por nome; a nota registra isso e usa o que o reviewer e a convenção de nome de fato cobrem*
- A nota termina com recomendação explícita e o ponto de validação humana da seção 8 fica pendente de resposta

**Testes a escrever:**
- *Não aplicável* — artefato de desenho.

**Riscos / pontos de atenção:**
- Escopo: este é o item que pode virar um segundo plano inteiro. Se a nota apontar mais de ~6 tarefas, abrir o PLAN-004 em vez de inflar este
- A leitura do `check_proofs.py` do TLC não foi feita; antes de desenhar o runner, lê-lo para não reinventar o tratamento de Windows (as provas deles rodam no bash do Git for Windows)

---

### Fase 6 — Release 2.3.0

**Objetivo da fase:** publicar as Fases 1 a 4 com crédito e registro honestos.

**Critério de conclusão da fase:** versão, changelog, referências e README coerentes; gates verdes.

---

#### T-09 — Crédito, changelog, versão e varredura

- **Status:** Concluído
- **Complexidade:** Média
- **Depende de:** T-02, T-04, T-05, T-06, T-07
- **Portas de mão única:** nenhuma

**Descrição:**
`REFERENCES.md` ganha a entrada da `tlc-spec-driven` v4.1.0 (Felipe Rodrigues, Tech Leads Club, CC-BY-4.0) marcando cada item como **adaptação**, com a origem anterior da prática quando houver; registra o que **não** foi adotado (lições, workers em lote, auto-sizing, EARS) e a lacuna que permanece (conferência de telas; prova por `CA-XX` até a Fase 5). Atualiza a linha "Auto-sizing, camada de lições e reconciliação com git" da tabela de não adotados, porque a reconciliação passou a existir. `CHANGELOG.md` registra a 2.3.0 com a ressalva de não testado em projeto real. Versão `2.3.0` em `plugin.json`, `marketplace.json` e `site/index.html`. Varredura de `templates/` pela regra de manutenção do README.

**Critério de aceite (testável):**
- `REFERENCES.md` credita a v4.1.0 com autor, licença e marca de adaptação por item, sem depender de `compare/` continuar existindo
- A entrada antiga de "reconciliação com git" não adotada está atualizada, não duplicada
- `CHANGELOG.md` traz a 2.3.0 com "Quebra de contrato: nenhuma" e o delta de linhas do `leanwork-execute.md`
- A versão `2.3.0` aparece nos três arquivos que a carregam
- `selftest.py` e `claude plugin validate .` saem verdes

**Testes a escrever:**
- *Não aplicável* — a verificação é o `selftest.py` já alterado nas fases anteriores e o `claude plugin validate .`.

**Riscos / pontos de atenção:**
- A política de documentação do repositório exige creditar a fonte e marcar reprodução, adaptação e autoria. Nenhum texto do TLC é copiado: a lista de trapaças do T-05 é reescrita, não traduzida
- `compare/` é material temporário e será apagado pelo usuário ao fim da atividade; o crédito não pode apontar para ele

---

## 6. Testes transversais *(opcional)*

- [x] **Regressão dos planos antigos:** rodar `validate_plan.py` sobre PLAN-001 e PLAN-002 e confirmar exit 0
- [ ] **Instalação limpa:** `marketplace add` + `install` com `CLAUDE_CONFIG_DIR` isolado, como no PLAN-002

## 7. Rollback e contingência *(obrigatória se houver migration ou breaking change)*

Sem quebra de contrato: toda checagem nova é `WARN` e todo campo novo é opcional. Rollback é reinstalar a 2.2.0 pela tag; plano e PRD criados na 2.3.0 com `**Aprovado:**` continuam válidos na 2.2.0, que ignora a linha.

## 8. Pontos de validação humana *(obrigatória)*

- [x] Antes de **T-03** — escolher como desambiguar `T-XX` repetido entre planos — *decidido por Mick em 2026-11-02: vale o commit que também altera o arquivo do plano; concatenar o plano no trailer foi descartado por mudar toda a rastreabilidade*
- [ ] Após **T-08** — decidir se a Fase 5 segue como implementação, vira PLAN-004 ou é descartada, com base na nota de desenho — *responsável: Mick*
- [x] Antes de **T-09** — revisar o delta de linhas do `leanwork-execute.md` e aprovar a publicação da 2.3.0 — *aprovado por Mick em 2026-11-02, delta de +12 linhas*

## 9. Questões em aberto *(opcional)*

- [ ] O eixo 6 (interface) do `reviewer-leanwork` já faz algo equivalente ao inventário `same/differs` por tela do TLC? A busca por "screen/capture/picture" no `SKILL.md` voltou vazia, mas o eixo pode estar descrito em português ou em `references/`. Ler o eixo antes de decidir se a conferência de telas vira plano próprio — *responsável: Mick*
- [ ] Vale um limite de rounds de review (o TLC fecha em dois)? Hoje o round N+1 é aberto — *responsável: Mick*
