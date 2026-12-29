# Template — REVIEW.md

Instruções para o `/code-review` do Claude Code, que o `/leanwork-review` usa como caçador de bug. Vai na raiz do repositório, ao lado do `CLAUDE.md`. Preencher só com o que o projeto declarou; linha sem fonte sai.

- **Autossuficiente.** `@include` só alcança arquivo na raiz ou skill do próprio repositório, e nem toda branch o expande. O catálogo de `stacks/` mora no plugin e não é incluível: o verificador do `/leanwork-review` é quem o cobra.
- **Sem repetir o `CLAUDE.md`**, que o review já lê.
- Segundo a documentação do Claude Code, o arquivo é lido da branch padrão, nunca da branch sob review: mudança nele só vale depois de integrada.

````markdown
<!-- leanwork-context:start -->
# Instruções de review

Escreva os achados em português, cada um com `arquivo:linha` e um exemplo de entrada que produz o resultado errado.

## Severidade

- **Importante:** quebra comportamento em produção, perde ou corrompe dado, vaza segredo ou dado pessoal, {regra do projeto que o time trata como grave}
- **Nit:** o resto
- Problema que o diff não introduziu nem piorou é **pré-existente**, separado dos demais

## Não reportar

- Formatação e estilo que o linter ou o formatter já cobre
- {caminhos gerados, vendorizados ou fora do escopo de review}
- Falta de teste, quando o comportamento está correto
<!-- leanwork-context:end -->
````
