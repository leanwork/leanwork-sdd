# NOTA-002 — `tlc-spec-lean` 3.4.0 e o code review nativo do Claude Code

**Origem:** comparação da skill `tlc-spec-lean` 3.4.0 (Tech Leads Club, CC-BY-4.0), cópia local em `agent-skills/packages/skills-catalog/skills/(development)/tlc-spec-lean`, com a 1.1.0 que orientou o PLAN-002, e leitura da documentação oficial do code review do Claude Code (`code.claude.com/docs/en/code-review`, `code-review-local`, `code-review-customize`, `code-review-pull-requests`). Adaptação; nenhum texto ou código copiado.
**Data:** 2026-12-15
**Status:** Decidida — vira o PLAN-005, aberto depois da T-15 do PLAN-004

---

## 1. O que mudou no `tlc-spec-lean` (1.1.0 → 3.4.0)

De quatro fases (PLAN → CHECKS → BUILD → VERIFY) para três (PLAN → BUILD → REVIEW).

| Versão | Mudança |
|---|---|
| 2.0.0 | Conferência mecânica num script; o verificador só julga. Tela por inventário `same`/`differs`. Captura enviada com o pedido vale como especificação |
| 3.0.0 | Saem os testes de mutação; a prova roda pelos comandos do próprio projeto |
| 3.1.0 | Sai a camada de provas inteira (`checks.md`, `verify.md`, `validate_verification.py`): o modelo atual dispensa instrução passo a passo de build |
| 3.2.0 | Linha `**Fix pass:**` no plano, para fechar também review sem achado |
| 3.3.0 | "Break the plan" (sub-agente adversarial antes da aprovação, só com escrita em terceiro ou porta de mão única); seções `Must never`, `External behavior` e `Answers` (respostas do usuário literais) |
| 3.4.0 | `verified_sha` gravado pelo reviewer e `fix_pass_sha` pela passada de correção, para um hook de PR conferir que o código integrado é o revisado |

A review deles: uma por feature, uma passada de correção, sem segundo round. Só é finding o que uma prova confirmou (teste ou request descartável, fora do repositório), e a prova vira teste na correção. Teste fraco é nota, não finding.

## 2. Por que importa para o Leanwork

O gargalo medido no piloto é o eixo 4: 86 de 90 `Bloqueante` na linha de base e 42 de 44 na Fase 1 do PLAN-004, com a mediana de review subindo de 28 para 48 min. O sensor transforma teste fraco em `Bloqueante` (`skills/reviewer-leanwork/references/discrimination-sensor.md:120`). O round 1, porém, também acha bugs reais de comportamento (T-03 a T-06 do PLAN-003 do piloto), e é isso que se preserva.

## 3. O code review nativo

- `/code-review` local, em qualquer plano: recebe range (`main...task/...`), níveis low a max (`ultra` na nuvem), `--fix`, `--comment`, headless com `claude -p`. Foco declarado em correção: "bugs that would break production". Confere também o `CLAUDE.md`
- Severidades: Important, Nit, Pre-existing (Nit e Pre-existing ocultos por padrão em Opus 5.5)
- `REVIEW.md` na raiz, lido da branch base e nunca da branch sob review; aceita `@include`, inclusive de `.claude/skills/<x>/SKILL.md`. O local lê o do default branch do `origin` (v2.1.333+). Na review de PR gerenciada, includes só em branch protegida
- A documentação não cobre aderência a spec, nem mecanismo para chamar o `/code-review` de dentro de outra skill ou sub-agente

Divisão proposta: plano, rastreabilidade, PRD/ADR e SPEC-UI (eixos 1, 2, 3 e 6), relatório `R-XX`, gates, teto de rounds e merge continuam no Leanwork; caça a bug de correção e eixo 5 podem ir para o nativo.

## 4. Decisões (usuário, 2026-12-15: "pode seguir com todas as recomendações")

| # | Item | Decisão |
|---|---|---|
| 1 | Abrir o PLAN-005 com esta análise depois da T-15, para a T-13 medir o PLAN-004 isolado | Sim |
| 1.1 | `context-leanwork` gera `REVIEW.md` no projeto (severidade, o que ignorar, `arquivo:linha`, catálogos de `stacks/` via `@include`) | Entra |
| 1.2 | Mutante sobrevivente sem bug confirmado vira `Importante`; `Bloqueante` só para comportamento errado confirmado por prova, que vira teste na correção | Entra, com medição no piloto antes da release |
| 1.3 | Categoria "pré-existente": bug anterior à tarefa não bloqueia | Entra |
| 1.4 | `/code-review` nativo como fonte do eixo 5 dentro do `/leanwork-review` | Depende do spike (item 2) |
| 1.5 | "Break the plan" no `planner-leanwork`, só quando há porta de mão única | Entra |
| 1.6 | Comportamento externo verificado (sandbox, teste, doc, assumido) no PRD/architect; "Must never" como `RN` de invariante | Entra |
| 2 | Spike de `claude -p "/code-review <range>"`: custo, tempo, permissões, uso em sub-agente, formato da saída | Ao abrir o PLAN-005 |
| 3 | T-12 segue como planejada | Sim |

Fica de fora: review única sem segundo round (o teto de três com delta funcionou), tirar o plano em tarefas e os IDs, e a proibição de trailer de agente nos commits.

Outras ideias de menor valor, a avaliar no PLAN-005: `fix_pass_sha` ao lado do `**Commit revisado:**`, e `check_commit.py` listando arquivos não rastreados e o próximo passo devido.
