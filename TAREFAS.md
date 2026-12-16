# Tarefas — painel e coleta

Registro pedido por Max em 16/12/2026. Atualizar este arquivo a cada etapa: marcar concluído, andamento e como foi resolvido.

## Em andamento

- [ ] **Valor do milheiro (R$ 20)**: explicar a premissa e definir o padrão. Hoje é um valor editável no painel (premissa, não cotação de mercado), usado só no "custo equivalente por pessoa". Referências da coleta de 16/12/2026 12:45: Smiles & Money implica ~R$ 17,98/milheiro (504 mil milhas a menos por +R$ 9.060); LATAM dinheiro vs milhas implica ~R$ 28,80/milheiro. Aguardando Max escolher o padrão.
- [ ] **LATAM milhas + dinheiro**: a etapa "Combine suas milhas + dinheiro" não ofereceu proporção alternativa (só o subtotal fixo de milhas + taxas). Investigar se há combinação real em outra etapa/fluxo e capturar quando existir; não duplicar a oferta de milhas como mista.
- [ ] **Coleta em paralelo**: hoje as oito fontes são consultadas uma de cada vez (~15 min). Paralelizar as buscas para reduzir o tempo total, mantendo as regras de viajantes, Smiles sem clube, LATAM logada e sem transacionar.

## Concluído

- [x] **Botão de link mais intuitivo** (16/12/2026): o link "Ver fonte" virou botão com borda, altura mínima de 44px e rótulo com destino — "Abrir busca em <fonte> ↗" ou "Ver oferta em <fonte> ↗" quando o detalhe indica oferta — nas abas Preços e Milhas, com aria-label.
- [x] **Valor total na aba Preços** (16/12/2026): por pessoa continua em destaque; abaixo, o total para os seis em dinheiro e, quando há milhas (Smiles/LATAM), o total de milhas + reais para os seis (com "(estimativa)" quando não confirmado). Aba Milhas também mostra o total para os seis. No mobile (≤480px) o valor desce para a coluna do texto, sem estourar o layout.
- [x] **Links das ofertas testados e corrigidos** (16/12/2026): causa era o importador (`importar_muse.py::public_url`), cuja lista de parâmetros permitidos descartava a busca do Google (`tfs`), da Expedia (`leg1/leg2/passengers` etc.) e da LATAM (`origin/destination/outbound/inbound` etc.), publicando URLs genéricas. Correção: parâmetros públicos de busca por fonte liberados; parâmetros de sessão (ex. `journeyContinuationId`) continuam fora. URLs da coleta vigente (16/12/2026 12:45) corrigidas no histórico/painel com os endereços reais da busca. Resultado do teste: Skyscanner e MaxMilhas abrem a busca; Google/Expedia/LATAM genéricos não abriam (corrigidos); KAYAK, Vai de Promo e Smiles responderam 200 mas dependem de JavaScript para mostrar resultados. Nas próximas coletas, registrar sempre a URL completa da busca (com parâmetros), nunca a genérica.
- [x] **Login LATAM** no navegador da nuvem (16/12/2026): sessão ativa para as coletas; milhas por pessoa/trecho, total p/ seis como estimativa.
- [x] **Coleta atualizada e publicada** em 16/12/2026 12:45 (execução 49836975352, sucesso): menor preço Skyscanner R$ 14.918 p/ seis; Google Voos subiu para R$ 20.831; LATAM em dinheiro falhou ("busca demorando mais que o normal"), preço antigo não reutilizado.
- [x] **Janelas do navegador organizadas**: uma janela com as oito fontes e outra separada (nuvem) com GitHub + página de cotação.

## Como foi resolvido

- Publicação sem token: disparo manual do workflow `cotacao.yml` (main, fonte=todas, muse_json) pela interface do GitHub, com verificação da execução e do painel.
