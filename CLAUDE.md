# leanwork-sdd

<!-- leanwork-context:start -->

## Resumo

Plugin do Claude Code com o pipeline Spec-Driven Development da Leanwork: skills de entrevista e planejamento (architect, PRD, protótipo, planner), comandos de execução e review (`/leanwork-execute`, `/leanwork-review`) e scripts de gate que conferem a rastreabilidade ADR ↔ RN ↔ CA ↔ UI ↔ T ↔ R. O repositório é o próprio plugin.

## Stack

- **Instruções:** Markdown — `commands/`, `skills/`, `templates/`, `stacks/`
- **Scripts:** Python 3.8+, só stdlib — `scripts/`
- **Manifesto:** `.claude-plugin/plugin.json`; hooks em `hooks/hooks.json`
- **Testes:** `scripts/selftest.py` (casos de integração dos scripts, com fixtures próprias)

## Comandos

```bash
# Testes (todos os scripts e gates)
python scripts/selftest.py

# Validar um plano / um relatório de review
python scripts/validate_plan.py docs/plans/PLAN-XXX-nome.md
python scripts/validate_review.py docs/reviews/REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD.md

# Validar os manifestos do plugin
claude plugin validate .
```

## Convenções

- Branch de integração: `improvement/agilidade-pipeline` enquanto o PLAN-004 está em execução; as branches `task/PLAN-004-T-XX` nascem dela e voltam para ela. Depois da T-15, volta a ser `main`
- Contrato dos scripts (`scripts/_common.py`): exit 0 aprova, 1 reprova por conteúdo, 2 por uso errado; `--strict` promove warning a erro
- Saída dos scripts: o payload ou relatório vai no stdout, os diagnósticos (`ERROR`/`WARN`) no stderr, e `--json` traz os diagnósticos no campo `diagnosticos`. O que vai ao stderr não chega a quem lê só o payload (o verificador da review): informação que o leitor precisa entra no texto do payload
- O `selftest.py` junta stdout e stderr na saída de cada caso: um caso que espera um `WARN` precisa conferir também o texto do payload, ou passa mesmo sem o aviso chegar ao leitor
- Toda checagem nova num gate nasce como `WARN` (decisão do PLAN-004)
- Script ou gate alterado ganha caso no `selftest.py`

## Documentação

- **Planos:** `docs/plans/` — tarefas de execução (T-XX); o plano não tem PRD nem proposta arquitetural própria
- **Reviews:** `docs/reviews/` — relatórios `REVIEW-PLAN-XXX-T-XX-AAAA-MM-DD[-roundN].md`
- **Notas:** `docs/notas/`
- **Convenções de ID, status e branch:** `templates/id-conventions.md`
- **Créditos e fontes:** `REFERENCES.md`

## Definition of Done

- Critérios de aceite da tarefa verificados
- `python scripts/selftest.py` sai com 0
- `python scripts/validate_plan.py` sai com 0 no plano da tarefa
- `claude plugin validate .` passa
- Nenhum plano, PRD ou relatório existente passa a falhar nos gates
- Review aprovado (`/leanwork-review T-XX`)

## Como trabalhar neste projeto

Este projeto usa o pipeline SDD Leanwork. Antes de implementar qualquer feature:

1. Verifique se existe um plano em `docs/plans/PLAN-XXX-*.md`
2. Identifique a próxima tarefa pendente sem bloqueio: `Status: Pendente` e todas as tarefas de `Depende de:` com `Status: Concluído`
3. Leia a tarefa inteira, incluindo os campos `Implementa:`, `Valida:` e `Decisões base:`
4. Abra os artefatos referenciados (`RN-XX` e `CA-XX` no PRD do cabeçalho do plano, `ADR-XX` em `docs/architecture/`), quando houver
5. Respeite os pontos de validação humana marcados no plano
6. Nomeie os testes conforme a convenção `CA_XX_*` para preservar rastreabilidade
7. Atualize o estado ao terminar: campo `Status:` da tarefa (`Pendente` → `Em andamento` → `Concluído`, ou `Bloqueado` com o motivo em `Bloqueio:`)
8. Execute **uma tarefa por vez**, cada uma na sua branch `task/PLAN-XXX-T-XX` aberta a partir da branch de integração, e só integre depois de review sem `Bloqueante`

> Com o plugin Leanwork SDD instalado, `/leanwork-execute` faz os passos 1 a 8. Sem o plugin, seguir os passos manualmente.

<!-- leanwork-context:end -->

<!-- Conteúdo abaixo desta linha é mantido manualmente e não é alterado pela skill context-leanwork. -->
