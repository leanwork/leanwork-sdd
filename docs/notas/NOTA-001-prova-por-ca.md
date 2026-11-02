# NOTA-001 — Prova executável por `CA-XX`

**Origem:** T-08 do PLAN-003, a partir do `check_proofs.py` e da referência `tasks.md` do `tlc-spec-driven` v4.1.0 (Felipe Rodrigues, Tech Leads Club, CC-BY-4.0). Adaptação; nenhum texto ou código copiado.
**Data:** 2026-11-02
**Status:** Proposta, aguardando decisão

---

## 1. O que existe hoje

Corrijo uma premissa do PLAN-003: o `trace.py` **não** cruza `CA-XX` com teste, nem por nome. Ele liga `CA-XX` a tarefa e a commit (pelo trailer `Refs:`). A ligação `CA-XX` → teste hoje tem três pontos, todos baseados em leitura:

| Ponto | O que garante | O que não garante |
|---|---|---|
| Convenção de nome `CA_XX_...` (`id-conventions.md`) | Navegação | Que o teste exista, rode ou verifique algo |
| Reviewer, "evidência ou zero" | `arquivo:linha` e a asserção reproduzida | Que o teste **rodou** e passou no commit revisado: o verificador confia na saída que ele mesmo obteve ou na do autor |
| Sensor de discriminação | Que o teste pega um defeito injetado | Roda só depois de a suíte estar verde, e é caro |

Falta um passo mecânico, fora do contexto de quem implementa e de quem revisa: **o teste que a tarefa nomeia rodou, e passou, neste commit?**

## 2. O que a prova acrescenta

O `check_proofs.py` do TLC roda o comando que o plano nomeia e procura na saída uma linha esperada, com a marca de aprovação do runner. O ganho está na segunda metade: um filtro que não seleciona nada, ou um teste renomeado, vira "nenhum teste rodou" em vez de verde.

Isso importa para o catálogo .NET. Conferido na documentação oficial (Microsoft Learn):

- **VSTest** (o caminho padrão de xUnit, NUnit e MSTest clássicos): quando a descoberta não acha teste, `dotnet test` imprime um *warning* e **sai com 0** por padrão. Só `RunConfiguration.TreatNoTestsAsError=true` num `.runsettings` muda isso. Fonte: [dotnet test with VSTest, Exit codes](https://learn.microsoft.com/dotnet/core/tools/dotnet-test-vstest#exit-codes).
- **Microsoft.Testing.Platform (MTP):** zero testes sai com código **8**. Fonte: [dotnet test with MTP](https://learn.microsoft.com/dotnet/core/tools/dotnet-test-mtp#whole-run-and-per-module-minimums).

Logo, nos projetos em VSTest, `dotnet test --filter "Name~CA_01"` com o teste renomeado passa em silêncio. A prova casa a **linha impressa**, nunca só o exit code.

Limite: a prova diz que o teste rodou. Não diz que a asserção é boa. Continuam valendo o "evidência ou zero" (asserção reproduzida) e o sensor.

## 3. Desenho proposto

### 3.1 Formato

Bloco opcional `**Provas:**` na tarefa, uma linha por `CA-XX` de `Valida:`:

```
**Provas:**
- CA-01: `dotnet test --no-build --filter "Name~CA_01" --logger "console;verbosity=detailed"` | Passed CA_01
- CA-03: `npx vitest run src/saque --reporter=verbose` | ✓ CA-03 recusa saque acima do saldo
```

Sintaxe: `- CA-XX: \`comando\` | palavras esperadas`. Passa quando as palavras aparecem, em ordem, numa mesma linha da saída (a semântica do TLC).

**Quem preenche:** o `/leanwork-execute`, no Passo 6, **depois** de ver o teste passar. O planner não pode preencher: no momento do plano o teste não existe, e a linha que ele imprime só se conhece de uma execução real. Por isso o campo não entra no `plan-template.md` como obrigatório e o `validate_plan.py` só confere o formato quando ele existe.

O verbose é necessário: o logger de console do VSTest, no padrão, imprime só o resumo. A forma `--logger "console;verbosity=detailed"` está na documentação; **o formato exato da linha `Passed ...` não foi conferido na documentação** e deve ser confirmado na primeira execução real.

### 3.2 Runner

Script novo, `scripts/check_proofs.py`, stdlib pura:

- Lê as `Provas:` de uma tarefa (ou de todas as `Concluído`), executa cada comando **uma vez, em série**, na raiz do projeto
- Exige árvore limpa: prova roda no `HEAD`, não na árvore de trabalho. Árvore suja é erro
- Imprime uma linha por `CA-XX`: `pass`, `fail` (exit ≠ 0) ou `no test ran` (exit 0, linha esperada ausente)
- Exit 0 só se todas passarem; 1 se alguma falhar; 2 para erro de uso
- No Windows, roda os comandos no `bash` do Git for Windows (como o TLC), porque os comandos dos planos já são escritos para shell POSIX; sem o `bash`, avisa e cai para `cmd.exe`

### 3.3 Consumo

- `/leanwork-execute`, Passo 6: grava a `Provas:` e roda o `check_proofs.py` antes de marcar `Concluído`
- `/leanwork-review`, payload do verificador: a saída do script entra como insumo (item 7 do Passo 4 já faz isso para o `check_commit.py`). Passa a ser a pré-condição "suíte verde" do sensor
- `trace.py`: coluna `Prova` com o que está **declarado** (`declarada` / `ausente`), nunca o resultado. O trace é estático e continua assim

### 3.4 Plano antigo

Campo opcional, sem `WARN` por ausência. Plano sem `Provas:` se comporta como na 2.3.0. Sem quebra de contrato: versão 2.4.0.

## 4. Relação com o sensor e com o reviewer

| Instrumento | Pergunta | Quando |
|---|---|---|
| Prova (`check_proofs.py`) | O teste nomeado rodou e passou neste commit? | Antes da review, mecânico |
| Evidência ou zero | A asserção verifica o que o `CA-XX` fixa? | Na review, por leitura |
| Sensor | O teste pega um defeito injetado? | Na review, por execução |
| Exemplos próprios | A regra aguenta um valor que ninguém citou? | Na review, por execução |

A prova não substitui nenhum dos outros: ela os alimenta com um fato verificado.

## 5. Custo

Tarefas estimadas: (1) formato em `id-conventions.md` e checagem no `validate_plan.py`; (2) `check_proofs.py` com selftest, incluindo o caso `no test ran`; (3) Passo 6 do execute; (4) payload da review e reviewer; (5) coluna no `trace.py`; (6) release 2.4.0. São 6 tarefas, no limite do que justifica um PLAN-004 em vez de inflar o PLAN-003.

Riscos:
- Manutenção: o comando de prova envelhece se o projeto trocar de runner. O `check_proofs.py` reprova, e é o comportamento desejado
- Execução de comando vindo de arquivo do repositório. O plano é artefato do próprio time, e o `execute` já roda testes por instrução do plano, mas o script deve imprimir o comando antes de rodá-lo e nunca interpolar valor externo nele
- Suíte lenta: cada comando roda uma vez; comandos iguais em `CA-XX` diferentes (mesma suíte) devem ser agrupados, como o `Run <nome>` do TLC

## 6. Recomendação

**Seguir, como PLAN-004 separado, com o campo preenchido pelo executor.**

O ganho real é estreito, mas é exatamente o ponto cego do VSTest: o teste renomeado ou o filtro errado passam verdes. Para o Leanwork, cuja stack de referência é .NET, isso é um caso comum, e hoje só a leitura atenta do verificador o pega. O custo é um script, um campo opcional e três edições de texto, sem quebra de contrato.

Se preferir não abrir outro plano agora, o ganho principal sai de uma regra de uma linha no Passo 6 do execute ("o filtro de `dotnet test` que seleciona zero testes sai com 0; confira que o teste aparece na saída"), sem script. Perde-se a verificação mecânica e a coluna no trace.

Descartar só faz sentido se o time passar a usar MTP em todos os projetos, onde o exit 8 já cobre o caso.
