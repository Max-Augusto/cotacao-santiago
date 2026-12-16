# Tarefas — painel e coleta

Registro pedido por Max em 16/12/2026. Atualizar este arquivo a cada etapa: marcar concluído, andamento e como foi resolvido.

## Em andamento

- [ ] **LATAM milhas + dinheiro** (investigação 16/12/2026): na etapa "Combine suas milhas + dinheiro para pagar" não há slider, proporções nem opção de pagar parte em dinheiro — só o subtotal fixo por pessoa (98.656 milhas + R$ 303,80 de taxas) e os botões "Alterar voo"/"Continuar para seleção de assentos". Ou seja, antes de assentos não existe combinação distinta; se existir, só depois, no fluxo de dados/pagamento (não avançamos até lá). Reverificação com preço fresco falhou em 16/12/2026 à tarde: busca de resgate instável ("A busca está demorando mais que o normal"; aviso de instabilidade do LATAM Pass). Regra mantida: só registrar oferta mista se a LATAM oferecer proporção distinta; nunca duplicar a oferta só milhas. Confirmar de novo quando o resgate estabilizar.

## Concluído

- [x] **Link no card de menor preço e link sempre da coleta mais recente** (16/12/2026): o destaque "Menor preço por pessoa" ganhou o mesmo botão "Abrir busca em <fonte> ↗" dos cartões. Nos cartões da aba Preços, o botão agora usa a oferta mais recente da fonte (entre dinheiro/milhas/misto exibidos), mesmo quando o valor mostrado é o "último válido" confirmado e a coleta nova é estimativa (ex. LATAM) — o link nunca reaproveita coleta anterior havendo coleta nova. Aba Milhas já usava a oferta mais recente por fonte/modalidade.

- [x] **Painel novo no ar** (16/12/2026 13:37): o Pages só publica pelo job "publicar" do workflow; disparo com os dados das 12:45 (execução 49848234474) renderizou e publicou a versão com botão com destino e total para os seis, verificada na página.

- [x] **Valor do milheiro (R$ 20)** (16/12/2026): Max decidiu manter R$ 20 como padrão. É uma premissa editável no painel (não cotação de mercado), usada só no "custo equivalente por pessoa"; referências da coleta de 16/12/2026 12:45: Smiles & Money implica ~R$ 17,98/milheiro e LATAM dinheiro vs milhas ~R$ 28,80/milheiro.
- [x] **Coleta em paralelo — configuração** (16/12/2026): agendamentos `cotacao-cnf-scl-06h` e `cotacao-cnf-scl-18h` atualizados para disparar as oito fontes simultaneamente em janelas separadas do navegador da nuvem, reutilizando a sessão LATAM logada e fechando as janelas temporárias ao final. Validação prática na coleta das 18h de 16/12/2026.
- [x] **Botão de link mais intuitivo** (16/12/2026): o link "Ver fonte" virou botão com borda, altura mínima de 44px e rótulo com destino — "Abrir busca em <fonte> ↗" ou "Ver oferta em <fonte> ↗" quando o detalhe indica oferta — nas abas Preços e Milhas, com aria-label.
- [x] **Valor total na aba Preços** (16/12/2026): por pessoa continua em destaque; abaixo, o total para os seis em dinheiro e, quando há milhas (Smiles/LATAM), o total de milhas + reais para os seis (com "(estimativa)" quando não confirmado). Aba Milhas também mostra o total para os seis. No mobile (≤480px) o valor desce para a coluna do texto, sem estourar o layout.
- [x] **Links das ofertas testados e corrigidos** (16/12/2026): causa era o importador (`importar_muse.py::public_url`), cuja lista de parâmetros permitidos descartava a busca do Google (`tfs`), da Expedia (`leg1/leg2/passengers` etc.) e da LATAM (`origin/destination/outbound/inbound` etc.), publicando URLs genéricas. Correção: parâmetros públicos de busca por fonte liberados; parâmetros de sessão (ex. `journeyContinuationId`) continuam fora. URLs da coleta vigente (16/12/2026 12:45) corrigidas no histórico/painel com os endereços reais da busca. Resultado do teste: Skyscanner e MaxMilhas abrem a busca; Google/Expedia/LATAM genéricos não abriam (corrigidos); KAYAK, Vai de Promo e Smiles responderam 200 mas dependem de JavaScript para mostrar resultados. Nas próximas coletas, registrar sempre a URL completa da busca (com parâmetros), nunca a genérica.
- [x] **Login LATAM** no navegador da nuvem (16/12/2026): sessão ativa para as coletas; milhas por pessoa/trecho, total p/ seis como estimativa.
- [x] **Coleta atualizada e publicada** em 16/12/2026 12:45 (execução 49836975352, sucesso): menor preço Skyscanner R$ 14.918 p/ seis; Google Voos subiu para R$ 20.831; LATAM em dinheiro falhou ("busca demorando mais que o normal"), preço antigo não reutilizado.
- [x] **Janelas do navegador organizadas**: uma janela com as oito fontes e outra separada (nuvem) com GitHub + página de cotação.

## Como foi resolvido

- Publicação sem token: disparo manual do workflow `cotacao.yml` (main, fonte=todas, muse_json) pela interface do GitHub, com verificação da execução e do painel.
