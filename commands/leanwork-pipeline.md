---
description: Ponto de entrada do pipeline SDD Leanwork. Com uma demanda (feature, mudança, bug, manutenção), faz a triagem e escolhe a trilha; sem demanda, lê o estado e sugere uma próxima ação.
argument-hint: [descrição curta da demanda, opcional]
allowed-tools: Read, Glob, Grep, Bash(python:*), Bash(git branch:*), Edit(docs/architecture/**), Edit(docs/prds/**), Edit(docs/prototype/**), Edit(docs/plans/**)
---

# Pipeline SDD Leanwork

O pipeline tem cinco fases — arquitetura (`architect-leanwork`), PRD (`prd-leanwork`), protótipo *(opcional, só com interface — `prototype-leanwork`)*, plano (`planner-leanwork`) e, a cada tarefa entregue, review (`/leanwork-review`). Bug, manutenção e mudança pequena têm trilhas curtas: um plano de uma tarefa, com o seu review. Nada fica sem registro: todo trabalho tem plano, commit com `Refs:` e review.

Demanda informada: $ARGUMENTS

## Passo 1 — Ler o estado

Rodar na raiz do projeto:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/status.py" --json
```

A saída lista os artefatos presentes e, por plano, as tarefas por status, `Em andamento`, `Bloqueado` com o motivo, `Concluído` sem review, review `Bloqueado` sem round seguinte, status fora do vocabulário e a próxima tarefa elegível. Plano encerrado (tudo concluído, revisado e sem pendência) sai só em `planos_encerrados`; `--todos` traz o detalhe. É relatório, não gate: exit 0 com pendências é o normal. Interpretar a saída — não reler os artefatos para refazer a contagem.

O script lê a branch atual. Tarefa em andamento ou com review bloqueada vive na sua branch `task/PLAN-XXX-T-XX` (`templates/id-conventions.md`, seção "Branch de tarefa") e não aparece na base até ser integrada. Por isso, na base, listar também as branches de tarefa abertas: `git branch --list "task/*" --no-merged`. Cada uma é trabalho em curso, e entra na prioridade 2 ou 4 abaixo conforme o estado dela.

**Fallback — modo degradado.** Sem ferramenta de execução, ler `docs/plans/`, `docs/reviews/` e os demais artefatos à mão, aplicando as mesmas categorias, e **dizer no chat que o estado foi reconstruído sem o script**.

## Passo 2 — Entrada ou continuidade

**Com uma demanda em `$ARGUMENTS`, ou sem artefatos do pipeline:** fazer a triagem. Sem demanda escrita, perguntar qual é.

**Projeto novo, sem arquitetura nem código:** `architect-leanwork` → `prd-leanwork` → `planner-leanwork`. **PRD aprovado sem plano:** direto ao `planner-leanwork`. Nos demais casos, a trilha sai de ler o PRD, os ADRs e o código que a demanda toca, não do tamanho dela:

**A regra do produto muda?** Procurar a `RN-XX`/`CA-XX` que descreve o comportamento.

| Resposta | Trilha | O que gera |
|---|---|---|
| Não: nada muda para o usuário (pacote, teste, refactor, configuração) | **Manutenção** | Plano curto |
| Não: o código descumpre uma regra escrita | **Correção** | Plano curto com sintoma, causa, origem e o teste que falha antes |
| Sim, um comportamento pequeno | **Rápida** | A regra atualizada no PRD e um plano curto |
| Sim, em algo que já existe, com mais de um comportamento | **Evolução** | PRD atualizado e plano novo |
| Sim, capacidade nova | **Completa** | PRD novo, protótipo se tiver tela, e plano |

**Alguma decisão de arquitetura muda?** Ler os ADRs ativos (`artefatos.adrs`; os revogados não valem) e procurar dois sinais: a demanda **contraria um ADR ativo**, ou traz uma decisão que **custa caro reverter, não é óbvia e tem alternativa real** — integração nova, banco, fila ou cache, forma de autenticar, dependência que o sistema todo passa a usar, mudança de contrato. Com um deles, a trilha escolhida na tabela começa pela `architect-leanwork`: ela apresenta as opções, o usuário escolhe, o ADR nasce (revogando o antigo, se for o caso), e só então vêm PRD (se a regra muda), plano, execução e review. Sem proposta arquitetural no projeto, o ADR é avulso, em `docs/architecture/adrs/`. Dizer ao usuário qual ADR ou qual decisão disparou. Decisão que muda pede ADR novo, também quando o que muda é só uma parte ou a retirada de uma opção; não oferecer nota datada no ADR antigo no lugar dele, mesmo que o projeto já tenha feito assim (o critério está na `architect-leanwork`, "Nota ou ADR novo").

Três regras valem por cima das duas perguntas:

- **Risco sobe a trilha.** Porta de mão única (migration, contrato público, schema, permissão) exige no mínimo Evolução, mesmo com uma linha alterada
- **Bug sem regra escrita não é Correção.** Mostrar o que o código faz hoje e perguntar qual é a regra. A resposta entra no PRD (trilha Rápida); sem PRD no projeto, vira o cenário do próprio plano
- **Na dúvida entre duas trilhas, a maior**, dizendo o motivo

**Urgência é um modo da Correção, não uma trilha.** Produção parada ou dano em curso, e o usuário pede para publicar antes da review: o plano leva `**Urgência:** sim — usuário: "as palavras dele"`, a correção sai com o teste que falha antes e a suíte verde, integra, e a review vem depois. O plano fica em `urgencias_abertas` até ela fechar. Só o usuário declara urgência. Correção que pede porta de mão única não entra: o caminho rápido ali é reverter o commit que causou o problema.

Apresentar a trilha numa frase, com a regra e os arquivos que a sustentam, e **pedir a confirmação uma única vez**. Confirmada: Manutenção, Correção e Rápida vão à `planner-leanwork`, seção "Trilhas curtas"; na Rápida e na Evolução com PRD no projeto, a `prd-leanwork` atualiza o PRD antes ("Atualizar um PRD existente"); a Completa começa por ela.

Estrutura de pastas para projeto novo: `templates/folder-conventions.md`. Sugerir, não impor, se o projeto já tem outra.

**Com artefatos:** sugerir **uma** próxima ação, na ordem de prioridade abaixo. Não listar opções.

1. **Fechar urgência** — `urgencias_abertas`: a correção já está na base sem review. `/leanwork-review T-01` daquele plano, antes de qualquer trabalho novo
2. **Resolver bloqueios** — `correcoes_abertas` (`Importante` a corrigir antes de integrar, sem Fechamento); review `Bloqueado` sem round seguinte (citar `R-XX` com o nome do relatório: a numeração recomeça a cada arquivo); tarefa `Bloqueado`, a partir do motivo em `Bloqueio:`. A correção é feita na branch da tarefa e fecha com `/leanwork-review T-XX`
3. **Validar entregas** — tarefa `Concluído` sem review: sugerir `/leanwork-review T-XX`
4. **Avançar execução** — tarefa `Em andamento` primeiro (é trabalho interrompido, e `/leanwork-execute T-XX` retoma a branch dela); depois a próxima elegível: `/leanwork-execute T-XX`, que implementa, revisa e integra
5. **Avançar o pipeline** — PRD com interface sem SPEC-UI e sem plano: oferecer `prototype-leanwork` ou ir direto ao `planner-leanwork`, sem bloquear; PRD sem plano: se estiver aprovado (linha `**Aprovação:**` com as palavras do usuário), `planner-leanwork`; se não, apresentar o PRD para aprovação antes do plano; arquitetura sem PRD: `prd-leanwork`

**Pendência em plano encerrado** (`pendencias_abertas`): validação humana, teste transversal ou questão que ficou sem marcar. As tarefas acabaram, aquilo não. Citar em uma linha por plano, primeiro o que tem `bloqueia`, antes da sugestão e antes de qualquer push; não dizer que está tudo encerrado enquanto a lista não estiver vazia. Item que o usuário resolveu ou dispensou é marcado no plano, com as palavras dele.

Antes da sugestão, apontar o que o script marcou como inconsistência: tarefa `Concluído` com review `Bloqueado` em aberto (grave), `Bloqueado` sem motivo, status fora do vocabulário. Referência quebrada entre artefatos é do `validate_ids.py` e da matriz do `/leanwork-trace`.

**Sugestão paralela — contexto do agente**, em uma linha junto da principal, nunca no lugar dela, e sem repetir se o usuário ignorou: sem `CLAUDE.md` na raiz, `CLAUDE.md` com `<!-- TODO -->`, módulo novo sem `CLAUDE.md`, sem `REVIEW.md` na raiz (`artefatos.review_md`; o `/code-review` fica sem as regras do projeto, e o arquivo só vale depois de integrado à branch padrão), padrão emergente apontado em review, código sem `.claude/settings.json` → `/leanwork-sdd:context-leanwork` com o escopo (`raiz`, `modulo <nome>`, `permissoes`).

## Regras

- Demanda pequena também passa pela triagem: nenhuma mudança de código sai sem plano, nem a urgente
- Na continuidade, este comando **sugere**: nenhuma skill é invocada sem confirmação
- Na entrada, cada fase produz um artefato revisável antes da próxima: ao concluir uma fase, parar, mostrar o resultado e perguntar se segue
- Não cobrar SPEC-UI de PRD sem interface, nem pular review de tarefa concluída
- Não gerar nem editar `CLAUDE.md` por conta própria
