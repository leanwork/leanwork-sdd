---
description: Gera a matriz de rastreabilidade ADR ↔ RN ↔ CA ↔ UI ↔ T ↔ R a partir dos artefatos do pipeline SDD, mostra os documentos que originaram um arquivo ou linha de código, ou o que uma mudança alcança.
argument-hint: [arquivo do PRD | arquivo.ext[:linha] | impacto <arquivo, RN-XX, CA-XX ou ADR-XX> — se omitido, analisa todos]
allowed-tools: Read, Glob, Grep, Bash(python:*), Bash(git log:*), Bash(git blame:*), Edit(docs/traceability/**)
---

# Matriz de rastreabilidade SDD

Conectar arquitetura (ADRs) → regras (RNs) → cenários (CAs) → telas (UIs, quando houver) → tarefas (Ts) → reviews (Rs) → commits, e apontar onde a cadeia quebra.

Artefato alvo: $ARGUMENTS

**Do código para o documento.** Quando o argumento é um arquivo de código (ou `arquivo:linha`), em vez de um PRD, rodar `python "${CLAUDE_PLUGIN_ROOT}/scripts/trace.py" --file <arquivo[:linha]>`: o script segue o `git log` (ou o `git blame`, com linha) até o trailer `Refs:` de cada commit e devolve tarefa, `CA`, `RN`, `ADR` e PRD. Interpretar a saída e parar aqui, sem montar a matriz. Commit sem trailer ou com tarefa ambígua é lacuna a reportar, não elo a adivinhar.

**O que uma mudança alcança.** Com `impacto <alvo>`, rodar `python "${CLAUDE_PLUGIN_ROOT}/scripts/trace.py" --impact <alvo>` e parar aqui. O alvo é um arquivo, `RN-XX`, `CA-XX`, `ADR-XX` ou `PRD-XXX/RN-XX`; a saída lista regras, cenários, tarefas, telas, código e testes ligados a ele. Interpretar em duas listas: **comprovado**, o que o script devolveu; **suspeita**, o que a leitura do código mostra e nenhum elo registra (dado compartilhado, integração externa, chamada indireta), com `arquivo:linha`. Nunca apresentar suspeita como comprovado, nem saída vazia como "sem impacto".

**O que quebrou, e por quê.** Para um teste que passou a falhar ou um comportamento que mudou: `--file <arquivo>:<linha>` no trecho suspeito e `git log -S` (ou `git bisect`, com um comando que reproduza) até o commit; o trailer dele dá tarefa, regra e review. Sem prova, dizer "não identificado".

## Passo 1 — Rodar o script

Na raiz do projeto, com `--prd docs/prds/PRD-XXX-nome.md` quando o usuário indicar um PRD (restringe ao PRD e aos planos dele):

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/trace.py" --mermaid
```

A saída traz a matriz (uma linha por `CA-XX`, com RN, ADR, UI, T, último review e — com git — os commits cujo trailer `Refs:` cita a tarefa) e as **lacunas mecânicas**: RN sem cenário, CA sem tarefa, tarefa sem `Implementa` nem `Valida`, ADR citado e inexistente, ADR nunca citado, commit cuja tarefa existe em mais de um plano, `Concluído` sem review, review `Bloqueado` sem round seguinte, status fora do vocabulário, `Bloqueado` sem motivo e, com SPEC-UI, tela e estado sem tarefa. Sem SPEC-UI, as colunas de UI somem e isso não é lacuna. Sem git, a coluna de commits some com aviso. Com mais de um PRD ou plano, `CA`, `RN` e `T` saem qualificados (`002:CA-01`, `002:T-04`), porque a numeração recomeça em cada um. `--json` dá a mesma coisa estruturada.

Não refazer a matriz à mão nem reler os artefatos para recontar: o script é a fonte. O trabalho deste comando é interpretar.

**Fallback — modo degradado.** Sem ferramenta de execução, montar a matriz lendo PRD, plano, SPEC-UI e reviews com as mesmas categorias, e **dizer no chat que a matriz não saiu do script**.

## Passo 2 — Interpretar as lacunas

Para cada lacuna, dizer o risco e uma ação, sem inventar o elo que falta:

- **`Concluído` com review `Bloqueado` em aberto** é a mais grave — estado declarado e estado validado divergem. Vem primeiro
- **Tarefa aberta cita item revogado** trava a execução: atualizar a tarefa pela `planner-leanwork` antes
- **Tarefa sem rastro** é legítima quando estrutural (fundação, migration); investigar antes de reportar como problema
- **ADR nunca citado** pode ser decisão sem impacto ou over-engineering — perguntar, não concluir

O script não julga o que pede leitura de conteúdo. Com SPEC-UI, verificar à parte:

- **CA de interface sem tela** — cenário com ator em tela que nenhuma `UI-XX` cobre
- **Tela sem respaldo no PRD** — `UI-XX` que não mapeia para `RN-XX` nem `CA-XX`: escopo extra ou lacuna do PRD
- **Lacunas abertas da SPEC-UI** — itens da seção 8 do documento sem decisão registrada

`R-XX` é sempre citado com o nome do relatório (`R-01 (REVIEW-PLAN-001-T-04-2026-06-15)`): a numeração recomeça a cada arquivo.

## Passo 3 — Salvar (opcional)

Perguntar se o usuário quer salvar a matriz como `docs/traceability/MATRIX-{nome_do_prd}.md`, para versionar junto dos outros artefatos.

## Regra de ouro

Análise estática dos artefatos: não inventar link que não está escrito. Elo ausente é lacuna, não adivinhação.
