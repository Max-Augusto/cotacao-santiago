# Cotação diária Confins–Santiago

Rotina hospedada pelo GitHub Actions às 6h de São Paulo. Consulta cinco adultos tarifários e uma criança em BRL. Compara dois trechos separados com uma combinação de ida e volta. Mostra o preço exibido para o grupo, média por pessoa, aeroportos definidos na consulta, horários e evolução. A ida e volta usa a primeira opção de ida ordenada pelo preço indicado e a volta associada com menor preço retornado. O preço vem do Google Voos via SerpApi e pode divergir do preço no fechamento da reserva. A referência histórica MaxMilhas de R$ 14.463,58 é exibida à parte. A rotina deixa de consultar quando chega a data de ida.

## Ativação

1. Obtenha uma [chave SerpApi](https://serpapi.com/manage-api-key). A rotina usa até quatro consultas por dia. Confira a [franquia do plano](https://serpapi.com/pricing).
2. No repositório, abra **Settings → Secrets and variables → Actions → New repository secret**. Cadastre apenas o segredo **SERPAPI_KEY**.
3. Em **Actions → Cotação diária de Santiago → Run workflow**, execute o primeiro teste na branch padrão. Confira o resultado no [painel privado](PAINEL.md) e o registro em **historico.jsonl**.

O painel mostra falhas de cotação e os resultados disponíveis. O agendamento pode atrasar conforme a carga do GitHub. A análise usa regras de comparação e dispensa um modelo de IA.
