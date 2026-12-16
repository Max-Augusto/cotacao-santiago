# Cotação diária Confins–Santiago

[Painel público](https://max-augusto.github.io/cotacao-santiago/) · [Execuções do GitHub Actions](https://github.com/Max-Augusto/cotacao-santiago/actions/workflows/cotacao.yml) · [Protótipo no Figma](https://www.figma.com/proto/2OmFkz78pY0EUzlw6Ktm0f/Santiago-em-fam%C3%ADlia-%E2%80%94-Painel-de-passagens?node-id=3-33&starting-point-node-id=3-2)

Painel familiar para acompanhar passagens econômicas de **Confins (CNF) a Santiago (SCL)**. Ida em **16/07/2027**, volta em **26/07/2027**, seis passageiros. As buscas atuais usam cinco passageiros na faixa tarifária adulta (incluindo um adolescente de 14 anos) e uma criança de 4 anos. A comparação usa BRL, preço total para o grupo quando disponível e média por pessoa. O horário é **06h, America/Sao_Paulo**. A execução fica no GitHub e pode começar após o horário agendado. A coleta termina na data da ida.

## Estado verificado em 16/12/2026

A execução das 6h e o [teste manual após os ajustes](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49779642334) publicaram o painel. Só o Google Voos retornou uma cotação automática nesse teste: **R$ 17.233,00** para seis, **R$ 2.872,17** por pessoa.

| Fonte | Implementação e evidência | Próximo teste |
| --- | --- | --- |
| Google Voos | SerpApi em dinheiro. Compara o preço de dois trechos com o itinerário de ida e volta retornado pela busca. | Usar a cotação exibida como controle e conferir rota, datas, seis passageiros e BRL. |
| MaxMilhas | Playwright consulta ida e volta e trechos separados. Lê o valor ao lado de “Valor total”. O navegador interativo exibiu R$ 16.427,11 para seis; o runner não capturou o total. | Registrar a etapa em que o runner falha e testar a leitura do total de um resultado com seis passageiros. |
| Smiles | Playwright consulta ida e volta como duas buscas e lê as opções de milhas e Smiles & Money. O runner não obteve ambos os trechos. No navegador, a soma das tarifas comuns por pessoa foi 158.000 milhas ou 79.000 milhas + R$ 1.420,00, antes das taxas. | Conferir modalidade, faixa do passageiro e disponibilidade em cada trecho. Validar o resumo para seis com taxas antes de marcar o total como confirmado. |
| LATAM | Playwright seleciona a tarifa Basic em dinheiro. O navegador exibiu R$ 3.720,51 por pessoa com taxas; o runner não obteve o subtotal. A busca LATAM Pass exigiu login. A modalidade de passagem com milhas + dinheiro ficou sem confirmação. | Validar o subtotal por pessoa no runner e apurar um canal autorizado para a disponibilidade de passagens com milhas. |

### Outras consultas manuais

Na mesma data, KAYAK e Skyscanner mostraram R$ 14.876,00 para seis (média R$ 2.479,33). Vai de Promo mostrou R$ 19.893,53 no Pix (média R$ 3.315,59). A Expedia exibiu verificação humana. Esses sites foram consultados à parte e estão fora da execução diária atual. Os valores são observações históricas e podem variar até o pagamento.

## Arquivos e fluxo

| Arquivo | Função |
| --- | --- |
| `.github/workflows/cotacao.yml` | Agenda a coleta e oferece execução manual. Instala o navegador, executa o coletor, registra histórico e HTML e publica no GitHub Pages. |
| `atualizar_painel.py` | Executa os coletores, registra status por fonte, atualiza o histórico e renderiza o HTML. |
| `cotar.py` | Implementa as consultas ao Google Voos via SerpApi. |
| `painel-historico.jsonl` | Uma linha JSON por dia no fuso de São Paulo, com hora, status por fonte e ofertas. Uma nova execução atualiza a linha daquele dia. O arquivo conserva as datas anteriores. |
| `dashboard.html` | Template editável com comparação, médias por pessoa e gráficos do histórico. |
| `index.html` | Página publicada, gerada a partir do template e do histórico. |

Cada oferta registra fonte, modalidade (`cash`, `miles` ou `mixed`), dinheiro em centavos, milhas, link, descrição e indicador `confirmed`. Para um total de seis, o painel divide dinheiro e milhas por seis. Quando a fonte divulga apenas tarifa unitária, a projeção para seis fica identificada como estimativa. Tarifas sem taxas ficam sinalizadas e estimativas ficam fora do ranking de preços confirmados. Um valor antigo pode aparecer como último válido. Consulte também a data e o status da coleta atual.

## Como testar e publicar

1. Para renderizar com o histórico existente, execute `python3 atualizar_painel.py --render-only` na raiz do projeto e abra o `index.html` gerado. Confira as abas de preços, milhas e os gráficos. Teste também um cenário em que só o Google Voos devolve cotação.
2. Para executar a coleta local, use um ambiente Python com `python3 -m pip install playwright==1.58.0` e `python3 -m playwright install chromium`. Defina `SERPAPI_KEY` no ambiente local antes de executar `python3 atualizar_painel.py`. A execução consulta fontes reais, pode consumir franquia e altera os arquivos gerados localmente.
3. No GitHub, a chave fica em **Settings → Secrets and variables → Actions**, com o nome `SERPAPI_KEY`. Em **Settings → Pages**, a origem da publicação é **GitHub Actions**. O workflow executa sem depender de uma sessão local. Mantenha chaves, cookies, credenciais e saldos pessoais fora do repositório público e dos logs.
4. Em **Actions → Cotação diária de Santiago → Run workflow**, selecione a branch `main`. Abra o job **cotar** e leia a etapa **Consultar fontes e gerar dashboard**. Confira a linha mais recente de `painel-historico.jsonl` e compare a média exibida no painel com o valor da oferta. Aguarde o job **publicar**. Um workflow verde confirma a publicação. O status por fonte confirma a coleta.

## Retomar com o Muse AI ou outro assistente

Abra o repositório público e envie este pedido ao assistente:

> Continue o projeto Max-Augusto/cotacao-santiago. Leia este README, o workflow e a última linha do histórico. Reproduza o problema de uma fonte por vez no GitHub Actions, registrando a etapa que falha nos logs sem expor credenciais nem sessões. Preserve o agendamento das 6h, o histórico, os gráficos e a média por pessoa. Para cada fonte, informe quais modalidades foram verificadas, se o valor é para seis ou é uma estimativa, e se inclui taxas. Valide a execução e a publicação antes de declarar a coleta concluída. Atualize este README com o link da execução e as pendências.

Para mudanças de código, trabalhe em uma branch e revise o diff antes de publicar. Se o assistente tiver acesso apenas de leitura, ele pode analisar os arquivos públicos e preparar um patch ou instruções para revisão. O workflow atual usa Python, Playwright e SerpApi e funciona independentemente do assistente que mantém o repositório.
