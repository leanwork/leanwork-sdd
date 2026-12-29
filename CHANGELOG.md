# Changelog

Histórico de versões do plugin `leanwork-sdd`. Formato: versão, data quando registrada, e o que mudou com o motivo.

## 2.3.0 — 2026-12-29

Menos retrabalho por tarefa, a partir da 2.2.0. No piloto, os rounds extras vinham quase sempre de asserção faltando em teste, sem bug de produção.

- **Teste fraco deixa de bloquear.** Mutante sobrevivente, teste sem asserção e teste prometido que falta são `Importante`. `Bloqueante` exige comportamento errado ou ausente demonstrado. `validate_review.py` aceita sobrevivente apontando para `Importante`.
- **Suíte completa uma vez.** O implementador roda os testes da tarefa enquanto trabalha e a suíte inteira no fim; o verificador roda só os testes do código sob review.
- **Trava contra enfraquecer teste.** Script novo, `check_tests.py`: avisa sobre arquivo de teste apagado, teste ou asserção a menos e skip novo. O verificador julga; sem justificativa em `RN`/`CA`, é `Bloqueante`.
- **Pré-existente não bloqueia.** Vai para "Notas ao processo".

Também entram as demais decisões da análise do `tlc-spec-lean` 3.4.0:

- **`/code-review` nativo no `/leanwork-review`.** Roda por `claude -p`, com teto de US$ 2, e o verificador confirma cada achado. Num teste com um diff mínimo, levou 15 s e custou US$ 0,28; em tarefa real o custo é maior e não foi medido.
- **`REVIEW.md` gerado** pelo `context-leanwork`. O catálogo de `stacks/` não entra por `@include`, porque mora fora do repositório.
- **Tentar quebrar o plano.** O `planner-leanwork` despacha um sub-agente adversarial quando há porta de mão única.
- **Comportamento externo verificado** (sandbox, teste, documentação ou assumido) no PRD e na arquitetura, e o que nunca pode acontecer como `RN` de invariante.

Depois, a partir do `tlc-spec-driven` 5.1.0 e do objetivo de rastreio nos dois sentidos:

- **Rastreio corrigido para mais de um plano.** `T-XX`, `CA-XX` e `RN-XX` recomeçam em cada plano ou PRD, e o `trace.py` os fundia: com dois planos, a `T-04` de um herdava os commits e a review da outra. O trailer aceita `Refs: PLAN-002/T-04`; commit antigo sem prefixo é lido pelo plano que ele alterou, e o que sobra vira a lacuna `commit_ambiguo`. A review identifica o plano pelo cabeçalho. Com um plano só, nada muda.
- **Do código para o documento.** `trace.py --file arquivo[:linha]` (e `/leanwork-trace arquivo`) segue o `git log` ou o `git blame` até o trailer e devolve tarefa, `CA`, `RN`, `ADR` e PRD.
- **Arquitetura.** Com código existente, a proposta lê antes o que reaproveitar (seção 2.5) e registra riscos com `arquivo:linha`. Decisão cara de reverter chega ao usuário como 2 ou 3 abordagens antes do texto. ADR passa a nascer por critério (caro de reverter, não óbvio, alternativa real) e não por contagem. O que nunca pode acontecer ganha mecanismo (6.4). Nada entra sem origem; sugestão da skill vai para o apêndice. Um sub-agente faz a leitura a frio da proposta e procura também o que nenhum objetivo pede, corrigindo apagando antes de acrescentar.
- **Documentação viva.** Novo modo "Atualizar uma proposta existente": lê os ADRs ativos, conforma ou revoga por escrito, registra a versão na seção 13 e lista o efeito no PRD e no plano sem editá-los. A review passa a apontar, como `Importante`, proposta defasada em relação à tarefa.

- **PRD com origem e aprovação.** Antes de apresentar, o PRD passa por cinco conferências: o pedido relido frase a frase (cada uma cai num critério, no fora do escopo ou numa pergunta), origem de cada `RN`/`CA`, uma só leitura por cenário com valor concreto, premissas fechadas e respostas ligadas. As respostas do usuário ficam literais na nova seção 17, com os critérios que as carregam. Varredura de comportamentos implícitos (falha parcial, repetição, concorrência, ciclo de vida, falha externa, transição de estado), cada um como requisito ou `n/a porque`. Fora do escopo ganha motivo e as ideias adiadas ganham lugar próprio. Porte define a profundidade. A seção "Arquitetura técnica" saiu (a arquitetura mora na proposta) e as seguintes foram renumeradas.
- **Aprovação como trava.** Script novo, `validate_prd.py` (também no hook): `Status: Aprovado` exige `**Aprovação:** AAAA-MM-DD — usuário: "..."`, seções obrigatórias, resposta ligada a critério existente e nenhuma premissa aberta. O `validate_plan.py` recusa plano novo sobre PRD sem aprovação; com a execução já iniciada só avisa, para não travar projeto cujo PRD é anterior à regra. Rascunho só recebe avisos.
- **PRD vivo.** Modo "Atualizar um PRD existente": IDs persistem, regra trocada vira `~~RN-05~~ (revogada por RN-09)`, histórico na seção 18, o Status volta a `Em revisão` até nova aprovação, e o efeito em tarefas, telas e ADRs é listado sem editá-los. Em PRD grande, leitura a frio por sub-agente.

- **Protótipo vinculante.** A referência que acompanha o pedido vincula por padrão; só vira inspiração com as palavras do usuário na linha `Fonte`. Imagem, quadro do Figma e export de Lovable/v0 vão para `docs/prototype/capturas/`, uma por estado, e cada estado da SPEC-UI aponta para o seu arquivo. Mudar, tirar ou renomear o que a fonte desenha é decisão do usuário, registrada em "Diferenças em relação à fonte". Texto da fonte é copiado como está, e dados de exemplo não se transcrevem.
- **Todo controle deve um gesto.** Tabela de controles por tela (quem age, o que a tela mostra depois, `CA-XX`); controle sem cenário é lacuna na seção 7. Decisões de tela (ordem, larguras, rolagem, confirmação destrutiva) entram na entrevista e no catálogo de estados. Tela sem referência recebe resultados, não layout. A seção 7 deixou de repetir a matriz de cobertura, que é do `/leanwork-trace`. A tabela de controles é regra da skill, sem checagem por script.

- **Prova por `CA-XX` no plano.** Cada `CA-XX` de `Valida:` ganha em `Testes a escrever` uma linha com o que se observa, com o valor concreto, e o nome do teste: `CA-03 — cobrança recusada deixa o status "suspensa" — prova: \`CA_03_...\``. Mira o gargalo do piloto: o implementador sabe o que afirmar antes de escrever o teste, e o reviewer cobra contra a linha. Nome fora de `CA_XX_*` gera aviso.
- **Padrão de testes.** Seção nova e obrigatória no plano completo (seção 4; as seguintes foram renumeradas): por camada, tipo de teste, profundidade, local e comando. Fonte, nesta ordem: o que o projeto documenta, uma amostra de 5 a 10 testes (piso, não teto) e, sem nada disso, um padrão forte. É a régua do "teste fraco" na review.
- **Teste não se adia.** "Coberto na T-05" não justifica `Não aplicável`; tarefa que não consegue testar o que cria tem a fronteira errada e é refeita para frente ou para trás. O gate avisa. Os exemplos de tarefa estrutural, que diziam "testes virão na T-04", foram corrigidos.
- **Plano aprovado pelo usuário.** Status do plano ganha `Aprovado`. Tudo além de `Rascunho` exige `**Aprovação:** AAAA-MM-DD — usuário: "..."`, e o `/leanwork-execute` roda `validate_plan.py --execute`, que recusa plano sem ela, inclusive na trilha rápida. A skill apresenta o plano e para.
- **`Reaproveita:`** (opcional): o arquivo cujo padrão a tarefa segue. Caminho inexistente gera aviso.
- **Mapa coerente com `Depende de`.** Seta sem `Depende de` correspondente, e o inverso, gera aviso.

As regras novas que reprovam (prova, Padrão de testes, aprovação) seguem a calibragem da trava do PRD: `ERROR` em plano sem tarefa iniciada, `WARN` em plano já em execução, para não travar o piloto. Ficaram de fora do `tasks.md` do TLC a granularidade atômica (uma função ou um componente por tarefa), que contraria a fatia vertical por `CA-XX`, e o gate quick/full/build por tarefa, já trocado por "suíte completa uma vez". Lotes por sub-agente e a seção `Handoff` são da execução e ficam para o item seguinte. O reviewer ainda não cita a linha de prova explicitamente; isso entra na revisão dos revisores.

- **Autoverificação do teste antes do commit.** O `/leanwork-execute` relê cada teste novo antes de commitar: afirma alguma coisa, não passaria com implementação errada plausível (contagem de chamadas no lugar do estado, só o status HTTP, só o caminho feliz), confere cada campo de payload que o PRD nomeia, liga a um critério, cumpre a linha de prova. A parte mecânica vai para o `check_tests.py --plan --task`: avisa quando o teste da linha de prova não aparece no diff e quando um arquivo ganha testes sem asserção nova. A mesma saída vai no payload da review.
- **Declarar antes de codar.** Premissas, arquivos e como cada `CA` vai ser provado, em três linhas. Valor que o PRD não define vira lacuna perguntada, não asserção vaga.
- **Teste vem do PRD, e todo controle deve um gesto.** O valor afirmado sai do cenário e da linha de prova, nunca da leitura do código. Teste de controle executa o gesto e confere a tela depois.
- **Build verde antes de mexer.** Em branch nova, build e typecheck uma vez, sem a suíte; vermelho antes da mudança para e vai ao usuário.
- **Guarda de escopo e decisão no meio.** O que não está na tarefa não se faz (bug e melhoria vão ao usuário). Resposta do usuário durante a execução vai para `**Decidido na execução:**` na tarefa, no mesmo turno, com as palavras dele.
- **Passeio pela tela** em tarefa com `Telas:`: chegar a cada estado pelo caminho do usuário e salvar `ui-02-erro.executando.png` ao lado da captura. Sem navegador, os passos vão ao usuário e a tarefa segue.

Ficaram de fora do `implement.md` e do `sub-agents.md` do TLC: os lotes de ~7 tarefas por sub-agente, porque só economizam junto com a verificação por feature, e essa troca (review por tarefa ou por lote) é decisão do item dos revisores; o gate quick/full/build; o marcador `SPEC_DEVIATION` (divergir de decisão é ADR); o hook `commit-msg` (o `check_commit.py` já roda); o modelo por papel.

- **Fechamento no lugar do round 2.** O verificador roda uma vez por tarefa. Depois de um `Bloqueante`, a correção vem em commits que citam o `R-XX`, e o próximo `/leanwork-review` não despacha verificador: roda só os testes que provam cada correção e o `check_tests.py`, e escreve a seção "Fechamento" no mesmo relatório (commit, prova e ✅/❌ por `Bloqueante`). Com tudo ✅, a tarefa volta a `Concluído` e a branch integra; com ❌, vai ao usuário, sem terceiro round. Round novo de verificador só a pedido. O `validate_review.py` confere o Fechamento, e `status.py`/`trace.py` deixam de contar como aberta a review `Bloqueado` fechada. Risco aceito: o Fechamento não relê o resto da correção; correção bem maior que o finding é motivo para perguntar se vale um round completo.
- **Cada `CA` julgado contra a linha de prova.** A cobertura por `CA` copia a linha de prova do plano, diz a camada e responde "Falharia se a afirmação fosse falsa?". `CA` marcado como coberto sem essa resposta, ou com "não", é reprovado pelo gate. Asserção mais frouxa que a linha, regra provada em poucos casos e camada diferente do Padrão de testes são `Importante`.
- **Exemplos próprios.** Para duas `RN` da tarefa, o verificador executa no scratch um valor que ninguém citou (outro lado do limite, vazio, grande). Regra que quebra é `Bloqueante`, com o exemplo como prova. Seção nova no relatório; ausente gera aviso.
- **Tela contra a captura.** No eixo 6, quando a tarefa salvou a `.executando`, o verificador lista o que a captura desenha (controles, textos fixos, regiões) e marca igual ou difere. Controle faltando é `Bloqueante`; texto ou arranjo diferente, `Importante`. Captura vinculante que contradiz o PRD ou a SPEC-UI é finding mesmo com teste verde.

Ficaram de fora do `validate.md` e do `verify-screens.md` do TLC: verificação só por feature (lotes), que mexeria em branch, merge e trace e fica para depois de medir o Fechamento; o sub-agente de telas que tira as próprias fotos, porque sub-agente raramente tem navegador; o UAT interativo; as lições destiladas.

Medida no piloto em 2026-12-23, em 13 tarefas (T-02 a T-14 do PLAN-004): 1,0 round por tarefa, contra 2,65 e 3,0 na 2.2.0 (PLAN-002 e PLAN-003), e nenhuma bloqueada. O ganho vem da regra de severidade: pela regra antiga, cerca de 11 das 13 teriam bloqueado. O modelo mudou do Sonnet 5.5 para o 5.6 no meio da medição. O Fechamento, a linha de prova, o Padrão de testes e as mudanças de PRD e protótipo não foram exercitados. A medição levou a dois ajustes:

- **`Importante` de comportamento é corrigido antes de integrar.** No piloto, 10 das 13 tarefas tiveram correções depois da integração (cerca de 1.340 linhas), sem nova conferência. O finding com `**Corrigir antes de integrar:** sim` segura a branch até o Fechamento, ou até o usuário adiar por escrito. Teste fraco continua sem segurar.
- **Plano no nome da review:** `REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD.md`. Sem ele, duas `T-01` revisadas no mesmo dia disputavam o arquivo, e o piloto, que já usava esse nome, aparecia com tarefas revisadas como "sem review". O nome antigo continua lido.

**Sustentação e evolução.** O projeto entregue continua recebendo bug, ajuste e feature, e no piloto seis commits desse tipo ficaram fora do rastreio. Toda mudança passa a ter ao menos um plano curto, para que nada fique sem registro.

- **Triagem por regra, não por tamanho.** O `/leanwork-pipeline` pergunta se a regra do produto muda e se alguma decisão de arquitetura muda. São cinco trilhas, no campo `**Tipo:**` do plano: Manutenção, Correção, Rápida, Evolução e Completa. Porta de mão única exige no mínimo Evolução. O limite de ~3 arquivos saiu.
- **Correção registra o bug.** Sintoma, regra violada e a prova antes do código; causa, commit de origem e a falha do teste ao concluir. Bug sem regra escrita volta ao usuário. Manutenção declara o que prova que nada mudou.
- **Review pelo tipo.** Manutenção verifica se algo mudou para o usuário, com `/code-review low`; Correção, se o teste falha sem a correção e se a causa foi atacada. O verificador separado vale em todas.
- **ADR no meio do fluxo.** Todo plano com `Tipo` declara `**Decisão arquitetural:**`. Demanda que contraria ADR ativo, ou traz decisão cara de reverter, não óbvia e com alternativa real, para e passa pela `architect-leanwork`, na triagem, no plano, na execução ou na review.
- **Item revogado não se executa.** `validate_ids.py` reprova tarefa aberta que cita `RN`, `CA` ou `ADR` revogado; em plano já em execução avisa, menos para a tarefa que vai rodar (`--task`).
- **Vários planos por PRD, e regra entre PRDs.** O cabeçalho liga os dois, não o número. Regra de outro PRD é `PRD-003/RN-82`. Commit antigo sem o plano passa a ser resolvido também pelos `CA`/`RN` do trailer: no piloto, os ambíguos caíram de 165 para 121.
- **Impacto.** `trace.py --impact` lista regras, cenários, tarefas, telas, código e testes ligados a um arquivo ou ID, e o plano ganha a seção "Impacto", com o comprovado separado da suspeita. O que não está ligado por ID, `Refs:` ou nome de teste não aparece.
- **Teste antigo que falha tem três casos:** o código quebrou a regra, a regra mudou (o PRD muda antes, com aprovação) ou o teste estava errado.
- **Urgência.** Correção autorizada pelo usuário integra antes da review e fica em aberto no `status.py` até fechar.
- **Só integra o que foi revisado.** A review grava o `**Commit revisado:**`, e `validate_review.py --integrate` barra código alterado depois dele sem Fechamento. `check_commit.py --untracked` avisa sobre arquivo novo fora do commit.
- **Fim de vida.** `status.py` resume plano encerrado numa linha (`--todos` detalha) e lê `docs/reviews/archive/`. O `/leanwork-pipeline` sugere o `REVIEW.md` quando ele falta.
- **Mudança no JSON do `status.py`:** plano encerrado sai de `planos` e vai para `planos_encerrados`, e `artefatos.reviews` passa de lista de nomes para contagem.

Plano sem `Tipo` continua válido. O `selftest.py` cobre os scripts; a parte que depende do modelo (escolher a trilha, perceber que falta um ADR, separar suspeita de comprovado) só aparece em uso real, medido a seguir.

**Ajustes da segunda medição.** Em 2026-12-26, dez tarefas do piloto (PLAN-005 a 009) rodaram com as trilhas acima: 1,0 round por tarefa, nenhuma bloqueada, e os dois erros de comportamento achados na review foram corrigidos antes de integrar. As correções depois da integração caíram para cerca de 230 linhas (25 de produção). Continuam sem uso real a trilha Correção, a urgência, o Fechamento de um `Bloqueante` e o ADR novo. Quatro defeitos apareceram e foram corrigidos:

- **Merge com o gate reprovado.** De 19 merges, três não passariam no gate: um sem relatório, um com testes novos fora do Fechamento e um com uma linha de comentário no código. Nos dois primeiros, gate e merge iam no mesmo comando e o erro não interrompeu. O hook `hook_merge.py` confere o relatório commitado na branch antes de cada `git merge` de tarefa e exige o merge em comando separado. Ele só barra: a confirmação de permissão continua com o usuário.
- **Plano encerrado com pendência.** `status.py` lista em `pendencias_abertas` o `- [ ]` de validação humana, testes transversais e questões em aberto. No piloto, um plano com questão que bloqueava o push aparecia só como encerrado.
- **Nota ou ADR novo.** Se alguma frase da decisão deixa de ser verdade, é ADR novo que revoga o antigo. No piloto, a retirada de um canal virou nota no ADR existente.
- **Avisos falsos.** `check_tests.py` sem `--head` lê a árvore de trabalho, então serve antes do commit, e não cobra de novo a prova que a própria tarefa já integrou. O Fechamento aceita correção opcional, pedida pelo usuário, sem precisar remarcar o finding; e o gate aceita qualquer dos commits citados em `Testes rodados` que tenha o código da ponta (um quarto merge era reprovado só pela ordem dos commits na linha).

**Ajustes da terceira medição.** Em 2026-12-28, quinze tarefas do piloto (PLAN-010 e 011) rodaram com o hook de merge: 1,0 round por tarefa, três `Bloqueante` reais corrigidos antes do merge e os 27 merges aprovados ao repassar o gate. O Fechamento de `Bloqueante` e o ADR novo foram usados pela primeira vez; a trilha Correção e a urgência continuam sem uso real. Quatro mudanças:

- **Todo `Importante` é corrigido antes do merge.** Em 14 das 15 tarefas o usuário mandou corrigir os findings, em 12 delas depois da integração: um segundo merge por tarefa. Agora a execução corrige os `Importante` sem perguntar e pergunta uma vez sobre as `Sugestão`. `--integrate` reprova `Importante` sem linha no Fechamento, corrigido ou adiado com as palavras do usuário. Relatório já integrado não é cobrado.
- **Review da correção.** Cerca de 396 linhas de produção entraram como correção sem nova leitura. Quando a correção mexe em produção, um sub-agente lê só esse diff, por comportamento errado, em no máximo duas passadas. O gate exige a linha `**Review da correção:**` com o commit lido, ou a dispensa do usuário. O custo ainda não foi medido.
- **`git add` de pasta.** Um `git add` de pasta pode levar ao commit arquivos que ninguém pretendia versionar. O hook novo, `hook_add.py`, barra em branch de tarefa o `git add` que levaria arquivo não rastreado sem citá-lo pelo nome.
- **Hook de merge menos rígido.** Ele barrou seis merges, todos por comando inofensivo depois do merge. Agora só conta o que vem antes, e um comando aceita um merge de tarefa só.

**Título "Sugestões" reconhecido.** O `validate_review.py` procurava "sugestão", que não está contido em "sugestões", o título do próprio template. O finding herdava a severidade da seção anterior, e uma sugestão sem linha no Fechamento barrava o merge como `Importante`. Também escapavam mutante sobrevivente e exemplo quebrado que apontavam só para uma sugestão. Em 217 relatórios de quatro projetos, 269 findings mudaram de severidade e nenhum resultado do gate sem `--integrate` mudou. O selftest agora lê os títulos do `review-template.md`, para os dois não divergirem de novo.

**Finding sem severidade reconhecida barra o merge.** Com `--integrate`, finding fora de uma seção `Bloqueantes`, `Importantes` ou `Sugestões` é erro. Antes herdava a severidade da seção anterior, ou ficava sem nenhuma: em dez relatórios do piloto a severidade estava só no título do finding (`R-01 — Bloqueante — ...`), que o gate não lê. Sem `--integrate` nada muda, e relatório antigo não é cobrado.

A review continua no sub-agente verificador, como na 2.1.0. Ideias vindas de `tlc-spec-driven` e `tlc-spec-lean` (Tech Leads Club, CC-BY-4.0); ver `REFERENCES.md`. A trilha Correção e a urgência têm teste dos scripts, mas ainda não foram usadas em projeto real.

## 2.2.0 — 2026-10-24

Segurança e desempenho explícitos no pipeline, sem comando novo.

- **Catálogo .NET em `stacks/dotnet/boas-praticas/`.** São 63 itens em cinco arquivos: segurança organizada pelo OWASP Top 10:2025 (`SEC-`), HttpClient (`HTTP-`), EF Core (`EF-`), async (`ASY-`) e pipeline HTTP do ASP.NET Core (`WEB-`). Cada item tem regra, sinal no diff, severidade sugerida, falso positivo conhecido e fonte oficial. Antes, o reviewer cobrava só o piso (segredo e PII em log) e recusava, de propósito, qualquer critério de segurança ou desempenho que o projeto não tivesse declarado. Na prática, N+1 e endpoint sem autorização passavam sem finding.
- **O catálogo vale por adoção, não por padrão.** O `CLAUDE.md` ganha a seção opcional `Segurança e desempenho`, com a linha `Catálogo:` (caminho e exceções) e as regras próprias do projeto, em qualquer stack. Sem a linha, nada muda: "critério não declarado é preferência" continua de pé.
- **`context-leanwork` oferece o catálogo** quando detecta um projeto .NET (seção 2.3), com uma pergunta só, e grava a linha se o time aceitar. Na auditoria de drift, aponta exceção que cita código inexistente.
- **`/leanwork-execute` lê o catálogo adotado** no Passo 2, só os arquivos das áreas que a tarefa toca.
- **`reviewer-leanwork` cobra o catálogo no eixo 5.** Usa o "Não é finding" de cada item para descartar o falso positivo e cita o código no finding. Item marcado "(com medição)" só vira finding com evidência de gargalo.

Quebra de contrato: nenhuma. Projeto sem a linha `Catálogo:` tem o mesmo comportamento da 2.1.0.

Não testado em projeto real ainda. Algumas âncoras de link do Microsoft Learn citadas no catálogo foram escritas sem abrir a página; conferir antes de divulgar.

## 2.1.0 — 2026-10-20

Execução e review encadeados, cada tarefa na sua branch.

- **`/leanwork-execute` encadeia a review.** Antes, terminava sugerindo `/leanwork-review` e proibia rodá-lo. Agora implementa no contexto principal e, com a tarefa `Concluído`, entrega a review ao sub-agente verificador, que já existia. A regra "quem implementou não decide se passou" continua de pé por construção: quem decide é o sub-agente, e o contexto principal transcreve o veredicto sem rebaixar severidade.
- **Uma branch por tarefa: `task/PLAN-XXX-T-XX`.** O verificador lia o diff da árvore inteira; com execuções seguidas sem commit, a review de uma tarefa enxergava as anteriores. Agora o diff é `git diff <base>...task/PLAN-XXX-T-XX`. O plano entra no nome porque a numeração de `T-XX` recomeça a cada plano. Convenção em `templates/id-conventions.md`, seção "Branch de tarefa".
- **O execute commita na branch da tarefa.** Antes, só sugeria a mensagem. O commit é local, numa branch que só a tarefa usa, com o trailer conferido por `check_commit.py`. `git commit` fica fora do `allowed-tools`, então a confirmação de permissão continua mostrando a mensagem ao usuário.
- **Sem `Bloqueante`, a review integra a branch na base** com `merge --no-ff` e apaga a branch com `-d`. Com `Bloqueante`, a branch fica aberta, a correção é commitada nela e o próximo `/leanwork-review T-XX` é o round seguinte. Conflito aborta o merge e volta para o usuário. Nunca há push.
- **`/leanwork-pipeline` lista as branches de tarefa abertas** (`git branch --list "task/*" --no-merged`), porque o estado `Em andamento` ou `Bloqueado` de uma tarefa vive na branch dela até a integração.

Quebra de contrato: nenhuma nos artefatos. Muda o comportamento — o execute agora cria branch, commita e faz merge local. Projeto que não quer esse fluxo continua com `/leanwork-review` chamado direto sobre o diff que indicar; fora de um repositório git, o execute segue sem branch e avisa que o diff não está isolado.

Não testado em projeto real ainda: o fluxo foi escrito e revisado, mas não rodou de ponta a ponta. Validar no primeiro uso.

## 2.0.0 — 2026-10-19

Enxugamento do pipeline, executado pelo `docs/plans/PLAN-002-enxugamento-pipeline.md`. A premissa: os modelos atuais seguem instrução concisa e inferem contexto do repositório, mas continuam declarando conclusão sem prova e escrevendo teste raso. Por isso o corte é assimétrico — **sai a coreografia, fica a verificação**. Gates, sub-agente verificador, sensor de discriminação e "evidência ou zero" não mudaram.

### Quebras de contrato

| O que mudou | Antes (1.10.0) | Agora (2.0.0) | O que fazer com artefato antigo |
|---|---|---|---|
| Comandos de entrada | `/leanwork-start` e `/leanwork-next` | `/leanwork-pipeline`, sem alias | Nada — só trocar o comando |
| Comandos de skill | `/leanwork-prototype` e `/leanwork-context` | Removidos; as skills são chamadas por `/leanwork-sdd:prototype-leanwork` e `/leanwork-sdd:context-leanwork` | Nada |
| Estado da tarefa | `Status:` + tabela de Histórico de execução | Só `Status:`; a trilha vem do git pelo trailer `Refs: T-XX, CA-XX` | A tabela de Histórico é ignorada pelos scripts, sem erro |
| Escopo da tarefa | Campo `Camadas/arquivos afetados:` | Campo `Portas de mão única:` (migration, contrato público, schema, permissão) | O campo antigo continua aceito, com WARN; o review lê como escopo |
| Unidade de trabalho | Fatia horizontal por camada, teto de 4h | Fatia vertical por `CA-XX`, medida por caber num ciclo de execute + review | Plano antigo continua válido |
| Critério de aceite | Checkbox, mais checklist de prontidão obrigatório | Lista simples; prontidão genérica é a Definition of Done do `CLAUDE.md` | Plano antigo continua válido |

Rollback: reinstalar a 1.10.0 a partir do commit `c5c3f63`. Planos no formato antigo passam nos gates da 2.0.0, então a ida não exige migrar artefatos.

### Métricas antes e depois

Linha de base medida em 2026-10-16 (seção 3 do PLAN-002).

| Métrica | Como se mede | 1.10.0 | 2.0.0 | Variação |
|---|---|---|---|---|
| Ciclo execute + review | Linhas de `leanwork-execute.md` + `leanwork-review.md` + `reviewer-leanwork/SKILL.md` + `reviewer-leanwork/references/*` | 1.258 | 1.234 | −2% |
| Descriptions das skills | Soma dos caracteres do campo `description` das seis skills | 6.683 | 2.006 | −70% |
| README | Linhas do `README.md` | 425 | 197 | −54% |
| Passagens repetidas | Arquivos com cada passagem por extenso: "Degradação silenciosa" / "Sombra de prefixo" / tabela "Quem sugere" | 4 / 4 / 3 | 1 / 1 / 1 | uma cópia de cada |

**O ciclo quase não encolheu, e isso foi escolha.** Das 1.234 linhas, 758 são as `references/` do reviewer (checklist, template, detecção de stack, sensor), que o plano decidiu não tocar. O ganho de custo vem de haver **menos ciclos**: no teste A/B do planner, o mesmo PRD virou 21 tarefas em vez de 35.

### Testes A/B contra a 1.10.0 (2026-10-19)

Cada skill rodou nas duas versões, com a mesma entrada, por `claude -p --plugin-dir`, numa rodada. É evidência de um caso por skill, não estatística.

| Skill | Resultado | Ajuste feito |
|---|---|---|
| architect | Proposta equivalente (12 seções, 7 ADRs, mesmas decisões). Entrevista ficou rasa: 2 perguntas contra 7 na primeira rodada | Listas de trade-offs e isomorfismo e regra do jargão devolvidas; entrevista volta a um bloco inteiro por rodada nas quatro skills |
| planner | 21 tarefas contra 35, mesma cobertura (9/9 `CA`, 8/8 `RN`), mesmo detalhe por tarefa. Tela entra junto do cenário; a 1.10.0 deixava as tarefas de tela sem `CA` e decidiu sozinha uma questão arquitetural aberta que a 2.0.0 marcou como pendente | Nenhum |
| prd | Entrevista melhor (leu a arquitetura e pulou o já respondido). Regras e cenários equivalentes. Perdeu os diagramas dos fluxos secundários | Seção 7 do template recuperada: outros fluxos e mapa de desvios |
| prototype | Entrevista melhor (recomendou o modo pela busca). SPEC-UI equivalente: 4 telas, 28 estados contra 27, 20 lacunas contra 17 | Nenhum |
| reviewer, context | Não testados. A verificação do reviewer não mudou; o context mudou só de forma | — |

### Estado em fonte única, trilha rápida e fatia por `CA` (T-01 a T-13)

- A tabela de Histórico de execução sai de plano, template, skills e comandos. O campo `**Status:**` é a única fonte de estado; `validate_plan.py` ignora a tabela em plano antigo.
- `scripts/check_commit.py`: confere o trailer `Refs:` da mensagem de commit — pelo menos uma `T-XX`, IDs bem formados e, com `--plan`, tarefa existente. Funciona também como hook `commit-msg` do git.
- O checklist de prontidão deixa de ser seção obrigatória do plano e vira Definition of Done do `CLAUDE.md` do projeto.
- **Trilha rápida**: mudança com menos de ~3 arquivos e nenhuma porta de mão única vira plano de uma tarefa, com os cenários dentro dela (`plan-template-quick.md`). Uma segunda tarefa reprova no gate.
- **Fatia vertical por `CA-XX`** como padrão, revertendo o padrão horizontal da 1.8.0 (aprovado antes da T-07). Horizontal fica para fundação, migrations e expandir → migrar → contrair. O WARN de tarefa grande passa de 3 para 5 critérios de aceite.
- Campo `**Portas de mão única:**` substitui `Camadas/arquivos afetados:`; campo `**Bloqueio:**` obrigatório com `Status: Bloqueado`.
- `scripts/status.py` (estado do pipeline e próxima tarefa elegível) e `scripts/trace.py` (matriz e lacunas) substituem a leitura feita pelo modelo em `/leanwork-pipeline` e `/leanwork-trace`.
- `/leanwork-start` e `/leanwork-next` se fundem em `/leanwork-pipeline`; `/leanwork-prototype` e `/leanwork-context` saem.
- O suporte a hooks em plugin foi verificado na documentação oficial do Claude Code antes da Fase 5 (T-13).

### Gates disparados por hook (T-14)

- `hooks/hooks.json` registra um hook `PostToolUse` (`Write|Edit`) que roda `scripts/hook_gate.py`. Edição em `docs/plans/*.md` dispara `validate_plan.py`; em `docs/reviews/*.md`, `validate_review.py`. Reprovação sai com exit 2 e o stderr volta ao modelo, que corrige o artefato. `validate_ids.py` continua chamado por `/leanwork-execute`, porque não depende de edição.
- Planner, `/leanwork-execute` e `/leanwork-review` descrevem o gate em três linhas: hook, fallback por linha de comando, fallback manual declarado.
- **Teste manual (2026-10-19, Claude Code 2.1.292, Windows 11):** `claude -p --plugin-dir .` num projeto descartável com um plano válido.
  - Edição que troca `Status: Pendente` por `Status: Feito` → o modelo recebeu `hook_gate: validate_plan.py reprovou PLAN-001-fixture.md` com o `ERROR T-01 (linha 17): Status 'Feito' fora do vocabulario fixo`.
  - Edição seguinte para `Status: Em andamento` → nenhum retorno do hook.
- `selftest.py` ganha cinco casos do hook: plano válido, plano inválido, review inválido, arquivo fora do escopo e entrada ilegível.

### Justificativas escritas uma vez (T-15)

- "Degradação silenciosa é pior que gate nenhum" fica por extenso no README (seção dos gates). Planner, `/leanwork-execute` e `/leanwork-review` mantêm a regra em uma linha, com remissão.
- "Sombra de prefixo entre baldes" fica só no `permission-catalog.md`. Os três arquivos com gate guardam a regra operacional em uma linha: confirmar ou ajustar as settings, nunca pular a validação.
- A tabela "Quem sugere" fica no README, unificada para `context-leanwork` e `prototype-leanwork`. As duas skills apontam para ela e mantêm a regra de nunca rodar como efeito colateral.

### Descriptions curtas e regras pinadas (T-16)

- A `description` de cada skill fica só com gatilhos e exclusões. A soma das seis caiu de 6.437 para 2.006 caracteres; a linha de base de 2026-10-16 era 6.683.
- Cada SKILL ganha uma seção **Regras pinadas**, com 4 ou 5 itens: o que não se negocia na skill. O restante do texto perde caixa alta e negrito de alarme: `NUNCA`/`PARE`/`NÃO` em caixa alta caem de 18 ocorrências para 0 fora das regras pinadas.

### Entrevistas: busca antes de pergunta (T-17)

- Architect, PRD, planner e prototype declaram a mesma regra. Fato se busca no repositório, no `CLAUDE.md`, nos artefatos e na conversa. O que a busca não responde se pergunta um bloco de dimensões inteiro por rodada, e toda pergunta de decisão traz opções concretas e a recomendação marcada.
- **Revisão após teste A/B (2026-10-19).** A primeira versão desta regra limitava a duas decisões por vez. Com um briefing curto, a skill da 1.10.0 abriu com sete perguntas detalhadas e a cortada com duas. A cobertura levaria 3 a 4 vezes mais rodadas e o detalhe por rodada caía. A regra passou a um bloco inteiro por rodada.
- Os blocos de perguntas viraram **dimensões a cobrir**. Cada dimensão termina respondida ou marcada `n/a — motivo`; sem isso, é lacuna e impede a geração. Todas as dimensões anteriores foram mantidas.
- Na prototype, a pergunta de modo (ingestão, geração, híbrido) vem com a recomendação tirada do que a busca encontrou.

### Architect e PRD sem conteúdo de livro-texto (T-18)

- `skills/architect-leanwork/SKILL.md`: 248 → 147 linhas. Saíram a explicação de Cynefin (fica a consequência prática), a lista genérica de trade-offs, a lista de isomorfismos (está em `architectural-styles.md`), a explicação dos níveis do C4 e os princípios de escrita genéricos. Ficaram as posições Leanwork: restrição como restrição, sem modismo, sem estimativa, regra de escolha do nível C4 e o checklist final. Os catálogos em `references/` não mudaram.
- PRD: a hierarquia Epic → Feature → PBI passa a opcional, para quem cadastra no Azure DevOps, na SKILL e no template. A seção 7.2 do template (fluxos alternativos e de erro), que redescrevia os cenários `CA-XX`, virou um mapa de desvios: uma linha por desvio, citando a `RN` e o `CA`, com o desvio operacional sem cenário também listado. Um teste A/B mostrou que a primeira versão do corte, que reduzia a seção 7 a "Fluxo principal", fazia o PRD perder os diagramas dos outros fluxos (confirmação assíncrona, importação). A seção voltou a ser "Fluxos", com 7.2 "Outros fluxos" e 7.3 "Desvios e erros". A numeração das seções foi mantida porque `id-conventions.md` cita as seções 8 e 9.
- `REFERENCES.md`: a entrada de Cynefin passa de reprodução a adaptação.
- **Revisão após teste A/B (2026-10-19).** A mesma demanda foi rodada pela skill da 1.10.0 e pela cortada, com briefing completo. As propostas saíram equivalentes: mesma estrutura, 7 ADRs, mesmas decisões, sumário em linguagem de negócio, nenhuma estimativa. Ainda assim, três itens voltaram: a lista de trade-offs candidatos, a lista de isomorfismo domínio → estilo e a regra de explicar jargão no sumário. Elas funcionam como checklist, custam 18 linhas e o risco de cortá-las aparece em domínio menos óbvio que o testado. A SKILL fica com 165 linhas, acima da meta de 150 da T-18.

### README enxuto e CHANGELOG (T-19)

- A seção Versionamento do README migrou inteira para este arquivo: as 21 entradas, de 1.0.0 a 1.10.0, com o texto original.
- O README descreve o pipeline 2.0 (comandos atuais, trilha rápida, fatia por `CA`, scripts e hooks) e passa de 425 para 197 linhas. A árvore de diretórios e a lista de templates por skill saíram: cada SKILL lista os próprios recursos.

### Exemplo end-to-end no formato novo (T-20)

- O plano de `stacks/dotnet/pipeline-example.md` virou um plano completo e curto: fundação horizontal (`T-01`, migration) e três fatias por `CA-XX`. Usa `**Portas de mão única:**`, `**Bloqueio:**` com `R-01 (REVIEW-T-03-2026-06-15)` e o commit com trailer `Refs:`, sem tabela de Histórico. O review passou a ser da `T-03` e ganhou a seção do sensor de discriminação.
- A matriz do exemplo é a saída literal do `trace.py` sobre os cinco fragmentos. A selftest ganha quatro casos que extraem os fragmentos e rodam `validate_plan.py`, `validate_ids.py`, `validate_review.py` e `trace.py`. O último falha se a matriz publicada divergir da saída do script; a falha foi conferida alterando a matriz de propósito.
- Correção no `trace.py`: a regra `RN-XX` que quebra em várias linhas perdia o `(ADR-XX)` da linha de continuação. A `RN-05` do exemplo expôs isso.

### Site e manifesto (T-21)

- `plugin.json` e `marketplace.json` em 2.0.0. O `site/index.html` passa a listar os quatro comandos atuais e deixa de afirmar que o Bash não é pré-autorizado em lugar nenhum, o que já era falso desde a 1.10.0.
- `REFERENCES.md` credita o `tlc-spec-lean` v1.1.0 (Tech Leads Club, CC-BY-4.0): portas de mão única, trilha curta, "granularidade não é qualidade" e pergunta com recomendação, como adaptação; registra o que não foi adotado e o que é contribuição própria.

## 1.10.0

a camada de verificação do pipeline era prosa inteira: nenhuma regra falhava, tudo dependia de o agente lembrar. Um plano sem `Testes a escrever:` era apresentado, uma tarefa citando `RN-42` inexistente virava código contra um requisito imaginário, e um relatório de review aprovava com "coberto por `CA_04_compra_decrementa_estoque`" — nome de método como evidência. Três frentes fecham isso. **(1) Gates determinísticos:** nova pasta `scripts/` com `validate_plan.py`, `validate_ids.py` e `validate_review.py`, chamados pela skill ou comando que produz o artefato antes de apresentá-lo — exit diferente de zero é PARE. Os três arquivos que os invocam passam a declarar `Bash(python:*)`, revisão parcial da decisão da `1.6.4`: a alternativa era manter a pureza da regra e a regra não rodar. **(2) Autor ≠ verificador:** `/leanwork-review` despacha um sub-agente de contexto limpo, com payload autossuficiente de sete itens e três exclusões nomeadas — o raciocínio da implementação fica de fora de propósito, porque quem recebe a justificativa julga se ela convence, não se o código cumpre o spec. **(3) Sensor de discriminação:** o eixo 4 deixa de perguntar só se o teste existe e passa, e passa a perguntar se ele **pegaria o bug** — injeta um defeito no código novo e observa se a suíte quebra, com isolamento em scratch fora da árvore do usuário. Mutante sobrevivente é `Bloqueante`. Junto vem a regra "evidência ou zero": cobertura sem `arquivo:linha` **e** sem a asserção reproduzida conta como não coberta

## 1.9.0

os exemplos .NET saem do núcleo agnóstico e ganham endereço próprio em `stacks/dotnet/`. `templates/pipeline-example.md` (exemplo end-to-end das cinco fases) muda de lugar inteiro, e as cinco skills que produzem artefato repontam para lá. `task-examples.md` do planner e o diagrama C4 Nível 3 do architect (que usava MediatR/FluentValidation/EF Core numa Clean Architecture completa — a mesma combinação que a skill lista entre os modismos a não adotar por moda) passam a ter versão agnóstica no lugar original e versão calibrada em `stacks/dotnet/`. Placeholders `.NET` soltos em templates de preenchimento (`proposal-template.md`, `prd-template.md`, `plan-template.md`, `claude-md-root-template.md`) viram genéricos. `id-conventions.md` troca o bloco xUnit por pseudocódigo e aponta para a versão .NET. Novo `stacks/README.md` documenta a convenção para futuras stacks

## 1.8.0

a divergência de fatiamento horizontal registrada em `REFERENCES.md` ganha exceção seletiva: quando a entrevista do planner sinaliza entrega incremental real (Bloco 2) ou risco de integração concreto (Bloco 4), a fatia vertical passa a valer para a parte afetada do plano — não para o plano inteiro. `planner-leanwork/SKILL.md` ganha a seção "Orientação da fatia" com os dois gatilhos e duas ressalvas (fatia vertical gera mais tarefas, não menos; e carrega contexto de múltiplos projetos por execução na stack de referência em Clean Architecture). `task-examples.md` ganha o Exemplo 6 e uma exceção explícita ao sinal de "mexe em mais de 3 camadas → separar", e `plan-template.md` referencia a alternativa sem substituir o padrão. Horizontal continua default

## 1.7.0

três práticas de engenharia entram no pipeline sem skill nova. `planner-leanwork` ganha o padrão **expandir-migrar-contrair** para refactors de alto *blast radius* (renomear coluna, retipar símbolo compartilhado) que não cabem em uma tarefa monolítica de 4h, e uma pergunta de entrevista sobre a **costura de teste** (seam) preferencial antes de quebrar em tarefas. `/leanwork-execute` passa a escrever o teste antes do código de produção na costura, quando praticável, e a rodar typecheck/build antes da suíte — typecheck quebrado bloqueia `Concluído` do mesmo jeito que teste vermelho. Fatiamento vertical por tarefa (tracer bullet) foi avaliado e **não adotado**: o `plan-template.md` fatia por camada técnica de propósito, divergência já registrada em `REFERENCES.md` com justificativa própria — trocar isso exige decisão explícita, não é ganho a implementar de passagem

## 1.6.10

os oito templates de `references/` param de se fechar sozinhos. Cada um envolve o documento-modelo numa cerca de código, e o conteúdo tem blocos `mermaid`, `gherkin`, `bash` e `csharp` na mesma largura de três crases: pelo CommonMark, o primeiro bloco interno encerra o externo. A renderização quebrava no meio do template e o agente que o lê para gerar o artefato precisava adivinhar onde o modelo termina — bem no ponto em que nascem os `CA-XX` do PRD. O envelope passa a quatro crases, e cada template agora diz por escrito que essa cerca é andaime e não entra no documento gerado

## 1.6.9

`R-XX` deixa de ser exceção não declarada. A regra geral de IDs proibia reúso, e a regra de `R-XX` recomeça em `R-01` a cada relatório: a exceção agora está escrita no ponto da regra geral, junto com o motivo — relatórios de review são o único artefato que existe muitas vezes no mesmo projeto. Corrigido o efeito colateral disso na skill de review, que anunciava "as mesmas regras dos demais IDs" e dava exemplo de numeração continuando entre rounds. E o número passa a vir com o arquivo: `R-01 (REVIEW-T-04-2026-06-15)` em todo lugar fora do relatório de origem — plano, matriz do `/leanwork-trace`, sugestão do `/leanwork-next` e conversa

## 1.6.8

o único ponto do pipeline que podia produzir número financeiro por acidente de template deixa de produzi-lo. O sumário executivo da proposta arquitetural pedia "custo e prazo de cara, em ordem de grandeza" enquanto o apêndice do mesmo arquivo já mandava cronograma e estimativa para o planejamento de sprint — e o campo vencia, porque é o que o agente preenche. Agora o sumário só ecoa **restrição declarada pelo cliente**, que é entrada e vive na seção 4; estimativa gerada pela proposta some, e o checklist final passa a barrá-la explicitamente

## 1.6.7

o parâmetro que dimensiona o plano inteiro passa a ter um número só. O tamanho de tarefa aparecia com seis redações em quatro arquivos — 4h, 2h, meio dia, "nunca mais de 1 dia" — e dois planos do mesmo PRD saíam estruturalmente diferentes conforme qual regra o modelo lesse primeiro. Teto único de **30min-4h**, declarado em `templates/id-conventions.md` na regra de `T-XX`, com o planner e os exemplos de tarefa apontando para lá. Fica explícito que a faixa é calibragem mental de quem planeja, não estimativa: ela nunca vira campo do plano, que continua registrando só `Complexidade` qualitativa

## 1.6.6

o opt-in de `prototype-leanwork` e `context-leanwork` passa a dizer o que de fato promete. "Nunca se auto-invoca" usava o termo com sentido diferente do que ele tem no Claude Code, e travar a invocação pelo modelo — o caminho que o campo `disable-model-invocation` abriria — quebraria `/leanwork-prototype` e `/leanwork-context`, que delegam para essas skills. As duas continuam invocáveis; a promessa, agora escrita, é não rodar sem pedido direto ou aceite explícito do usuário

## 1.6.5

`templates/` sai da v1.0 e volta a descrever o pipeline que existe. O exemplo end-to-end ganha os dois artefatos que faltavam — SPEC-UI e relatório de review —, mais colunas `UI` e `R` na matriz e um `R-01` que devolve a tarefa para `Bloqueado`. Deixa de ser documentação solta: as cinco skills que produzem artefato passam a apontar para ele. `folder-conventions.md` para de mandar tirar a SPEC-UI de `docs/`, e o sufixo de estado se unifica em `.limiteExcedido`

## 1.6.4

o plugin passa a calibrar as próprias permissões, não só as dos outros: os 13 comandos e skills declaram `allowed-tools`, cada um pré-aprovando leitura mais a pasta do artefato que ele mesmo produz (`Edit(docs/prds/**)` no PRD, `Edit(docs/reviews/**)` no review, e assim por diante). `Bash` não é pré-autorizado em lugar nenhum, e quem escreve fora de `docs/` — `/leanwork-execute`, que gera código, e `/leanwork-context`, que grava `.claude/settings.json` — continua pedindo confirmação. *(Revisto parcialmente na `1.10.0`: três arquivos passaram a declarar `Bash(python:*)` para rodar os gates. O resto da decisão continua valendo.)*

## 1.6.3

receita de Docker recalibrada: `docker compose down` sai do `allow` porque `down -v` remove volumes nomeados e anônimos — banco local, seed, fixtures —, e `stop`/`start` cobrem o ciclo cotidiano sem tocar em nada persistente. `docker volume rm` e `docker volume prune` entram no `deny`, rota mais curta para a mesma perda. Fica escrito por que estreitar o `allow` vence tentar negar só a flag, e qual buraco permanece

## 1.6.2

a outra metade da mesma mecânica: qual regra decide. A precedência `deny` → `ask` → `allow` ignora especificidade, então regra estreita no `allow` sob regra larga no `ask` é código morto. `Bash(npx tsc:*)` removido da receita de Node, a nota que prescrevia esse padrão reescrita, e o catálogo ganha a seção "Sombra de prefixo entre baldes" com o procedimento de conferência

## 1.6.1

catálogo de permissões corrigido na semântica de casamento do `Bash`: o `:*` equivale a ` *` e o espaço faz parte da regra, o que torna toda regra de prefixo dependente da ordem dos argumentos. O `deny` de force push passa de uma regra para seis, cobrindo `-f` e a flag depois do remote; `--force-with-lease` segue no `ask`, agora por escrito

## 1.6.0

a execução ganha dono: novo comando `/leanwork-execute`, que carrega o contexto declarado pela tarefa e devolve o estado ao plano. Vocabulário de status unificado (`Pendente` / `Em andamento` / `Concluído` / `Bloqueado`) como contrato entre o plano e os comandos que o leem. Review passa a fechar o loop — finding Bloqueante volta como `Status: Bloqueado` na tarefa — e o re-review de round N+1 entra no fluxo principal. Instalação por marketplace local

## 1.5.0

adição do `REFERENCES.md`: as fontes de engenharia de software por trás de cada fase, com marcação de reprodução/adaptação/autoria, divergências deliberadas com a literatura e lacunas conhecidas. README realinhado ao pipeline de seis skills

## 1.4.0

adição da skill `prototype-leanwork` + comando `/leanwork-prototype`: protótipo vira especificação rastreável (SPEC-UI) com `UI-XX` e estados. Rastreabilidade estendida para `ADR ↔ RN ↔ CA ↔ UI ↔ T ↔ R`, novo eixo 6 no reviewer, campo `Telas:` no plano. Fase opcional — projeto sem interface pula inteira e o `/leanwork-trace` não reclama

## 1.3.0

geração de permissões: `.claude/settings.json` calibrado pela stack via `/leanwork-context permissoes`, com o catálogo `allow`/`ask`/`deny` por ecossistema e detecção de drift entre o `CLAUDE.md` e a realidade do repositório

## 1.2.0

adição da skill `context-leanwork` + comando `/leanwork-context` para gerar `CLAUDE.md` (raiz e módulos). Sempre opt-in: `architect-leanwork`, `reviewer-leanwork` e `/leanwork-next` apenas sugerem, nunca geram automaticamente

## 1.1.0

adição da skill `reviewer-leanwork` + comando `/leanwork-review` + extensão de `/leanwork-trace` e `/leanwork-next` para considerar reviews + rastreabilidade estendida com `R-XX`

## 1.0.0

três skills (architect, prd, planner) + três comandos + rastreabilidade ADR/RN/CA/T + templates segregados
