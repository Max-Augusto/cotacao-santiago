# Tarefas — painel e coleta

Registro pedido por Max em 16/12/2026. Atualizar este arquivo a cada etapa: marcar concluído, andamento e como foi resolvido.

## Em andamento

- [ ] **Valor do milheiro (R$ 20)**: explicar a premissa e definir o padrão. Hoje é um valor editável no painel (premissa, não cotação de mercado), usado só no "custo equivalente por pessoa". Referências da coleta de 16/12/2026 12:45: Smiles & Money implica ~R$ 17,98/milheiro (504 mil milhas a menos por +R$ 9.060); LATAM dinheiro vs milhas implica ~R$ 28,80/milheiro. Aguardando Max escolher o padrão.
- [ ] **LATAM milhas + dinheiro**: a etapa "Combine suas milhas + dinheiro" não ofereceu proporção alternativa (só o subtotal fixo de milhas + taxas). Investigar se há combinação real em outra etapa/fluxo e capturar quando existir; não duplicar a oferta de milhas como mista.
- [ ] **Botão de link mais intuitivo** na aba Preços (rótulo claro, área de toque maior).
- [ ] **Valor total na aba Preços**: manter por pessoa em destaque e mostrar também o total para os seis.
- [ ] **Links das ofertas**: testar todos os links publicados e corrigir os que não abrem a busca/oferta.
- [ ] **Coleta em paralelo**: hoje as oito fontes são consultadas uma de cada vez (~15 min). Paralelizar as buscas para reduzir o tempo total, mantendo as regras de viajantes, Smiles sem clube, LATAM logada e sem transacionar.

## Concluído

- [x] **Login LATAM** no navegador da nuvem (16/12/2026): sessão ativa para as coletas; milhas por pessoa/trecho, total p/ seis como estimativa.
- [x] **Coleta atualizada e publicada** em 16/12/2026 12:45 (execução 49836975352, sucesso): menor preço Skyscanner R$ 14.918 p/ seis; Google Voos subiu para R$ 20.831; LATAM em dinheiro falhou ("busca demorando mais que o normal"), preço antigo não reutilizado.
- [x] **Janelas do navegador organizadas**: uma janela com as oito fontes e outra separada (nuvem) com GitHub + página de cotação.

## Como foi resolvido

- Publicação sem token: disparo manual do workflow `cotacao.yml` (main, fonte=todas, muse_json) pela interface do GitHub, com verificação da execução e do painel.
