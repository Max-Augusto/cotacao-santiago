# Cotação diária Confins–Santiago

Rotina hospedada pelo GitHub Actions às 6h de São Paulo. Consulta cinco adultos tarifários e uma criança em BRL. Compara dois trechos separados com uma combinação de ida e volta. Mostra o preço exibido para o grupo, média por pessoa, aeroportos definidos na consulta, horários e evolução. A ida e volta usa a primeira opção de ida ordenada pelo preço indicado e a volta associada com menor preço retornado. O preço vem do Google Voos via SerpApi e pode divergir do preço no fechamento da reserva. A referência histórica MaxMilhas de R$ 14.463,58 é exibida à parte. A rotina deixa de consultar quando chega a data de ida.

## Instalação

1. Coloque `cotar.py` e a pasta oculta `.github` na raiz da branch padrão de um repositório privado. Permita gravação do histórico nessa branch pelo GitHub Actions.
2. Obtenha uma [chave SerpApi](https://serpapi.com/manage-api-key). A rotina usa até quatro consultas por dia. Confira a [franquia do plano](https://serpapi.com/pricing).
3. Crie um bot com [@BotFather](https://t.me/BotFather), abra a conversa privada com ele e envie `/start`. Consulte `getUpdates` com o token e copie o campo `message.chat.id` da sua mensagem, sem publicar a resposta ou o token. Veja a [API oficial do Telegram](https://core.telegram.org/bots/api#getupdates).
4. No repositório, abra **Settings → Secrets and variables → Actions → New repository secret**. Cadastre `SERPAPI_KEY`, `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID`. Mantenha os valores nos segredos do repositório.
5. Em **Actions → Cotação diária de Santiago → Run workflow**, execute o primeiro teste na branch padrão. Confira a mensagem no Telegram e o registro em `historico.jsonl`.

O relatório mostra falhas de cotação e segue com os resultados disponíveis. Se o Telegram falhar, o histórico não é marcado como entregue. A agenda pode atrasar por carga do GitHub. A análise usa regras de comparação e dispensa modelo de IA.


Abra o [painel privado de preços](PAINEL.md) para ver o histórico e a comparação da última consulta.
