# Template — Plano curto (Manutenção, Correção, Rápida)

Variante curta de `plan-template.md`, com **uma tarefa**. O critério de entrada e a regra de saída estão em `SKILL.md`, seção "Trilhas curtas" — ler antes de usar este template.

Fases, mapa de dependências, Padrão de testes e rollback não existem aqui. `**Portas de mão única:**` é sempre `nenhuma` — havendo uma, a mudança pede no mínimo a trilha Evolução. Os campos marcados com um tipo só existem naquele tipo: apagar os demais, com o comentário em itálico.

As cercas de quatro crases que delimitam o bloco abaixo são o envelope deste arquivo — não fazem parte do documento gerado. As cercas de três crases dentro dele fazem.

---

````markdown
# Plano de Execução: [Título curto da mudança]

**Tipo:** [Manutenção / Correção / Rápida]
**PRD de referência:** [docs/prds/PRD-XXX-nome.md | nenhum — trilha rápida] *(Manutenção: nenhum. "nenhum" nas outras só em projeto sem PRD)*
**Urgência:** não *(Correção que publica antes da review: `sim — usuário: "as palavras dele"`)*
**Origem da demanda:** [quem pediu ou o número do item no Azure DevOps]
**Decisão arquitetural:** [nenhuma | ADR-XXX (nova) | ADR-XXX (substitui ADR-YYY)] *(o ADR já existe quando o plano nasce)*
**Cliente/Produto:** [produto ou projeto]
**Stack:** [linguagem e framework do trecho tocado]
**Autor:** [nome]
**Data:** [AAAA-MM-DD]
**Status:** Rascunho
**Aprovação:** pendente *(ao aprovar: `AAAA-MM-DD — usuário: "as palavras dele"` e Status Aprovado; o `/leanwork-execute` não parte sem isso)*

## Motivo

[1 a 3 linhas: o que muda e por quê, e por que a trilha é esta.]

## Impacto *(Correção e Rápida; omitir na Manutenção)*

- **Comprovado:** [o que o `trace.py --impact` devolveu e a mudança pode quebrar: regra, teste, tarefa — e o que se espera de cada um]
- **Suspeita:** [efeito que a leitura do código sugere e nenhum elo registra, com `arquivo:linha` | nenhuma]

#### T-01 — [Título curto e imperativo]

- **Status:** Pendente
- **Complexidade:** Baixa
- **Depende de:** nenhuma
- **Implementa:** RN-XX *(Correção: a regra violada. Rápida: a regra nova)*
- **Valida:** CA-XX *(Correção: o cenário que falha, quando existe)*
- **Sintoma:** [Correção — o que acontece, com o valor concreto, e o que deveria acontecer]
- **Causa:** pendente *(Correção — preenchida na execução)*
- **Origem:** pendente *(Correção — preenchida na execução: commit, `PLAN-XXX/T-XX` e review que deixou passar, ou "não identificada — motivo")*
- **Falhou antes:** pendente *(Correção — preenchida na execução: o comando do teste e a falha, antes de corrigir)*
- **Comportamento preservado:** [Manutenção — o comando e os testes que provam que nada mudou para o usuário]
- **Portas de mão única:** nenhuma

**Cenários:** *(só em projeto sem PRD)*

```gherkin
Cenário [CA-01]: [comportamento esperado]
  Dado [contexto]
  Quando [ação]
  Então [resultado observável]
```

**Descrição:**
[O que muda, em 1 a 3 linhas.]

**Critério de aceite (testável):**
- [Cenário CA-XX passa | Manutenção: a suíte passa sem teste alterado]

**Testes a escrever:**
- *Unit:* CA-XX — [o que se observa, com o valor concreto] — prova: `CA_XX_descricao`
- *Não aplicável* [Manutenção — a suíte existente é a prova; escrever antes um teste de caracterização quando o trecho não tem nenhum]
````
