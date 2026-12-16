# Instrução para colar na conta principal do Muse

Quero que você assuma e recrie nesta conta o acompanhamento de passagens CNF–SCL descrito no arquivo `resumo-continuidade-muse.md` que vou anexar.

Você terá acesso ao meu GitHub sem as restrições de token da conta anterior. Não configure token fine-grained, helper restrito nem credencial separada para este trabalho: use diretamente o acesso/conector do GitHub desta conta para trabalhar no repositório `Max-Augusto/cotacao-santiago`, incluindo ler e editar arquivos, fazer commits, publicar cotações, disparar e verificar o GitHub Actions e conferir o GitHub Pages. Antes de alterar arquivos, leia `README.md`, `AGENTS.md` e `.github/workflows/cotacao.yml` do repositório e respeite as regras do projeto. As menções a token/helper restrito no resumo de continuidade descrevem apenas como a conta anterior funcionava e não devem ser recriadas aqui.

## Busca sem restrições de acesso, mas sem transacionar

Nas buscas de passagens, você pode buscar sem as restrições da conta anterior: pode usar sessões logadas, fazer login quando necessário com as credenciais salvas/conectadas, ler o e-mail conectado para obter códigos de verificação e usar esses códigos para concluir logins necessários à cotação. Se surgir CAPTCHA ou verificação humana que você não consiga concluir, peça minha intervenção e continue as outras fontes.

Mesmo com essa liberdade de busca, continua proibido comprar, reservar, bloquear tarifa, emitir, resgatar ou transferir milhas, inserir dados de pagamento ou concluir qualquer transação sem minha aprovação específica para aquela oferta. A busca é para cotar e comparar.

## Viagem e fontes

- Ida e volta econômica Confins (CNF) → Santiago do Chile (SCL)
- Ida: 16/07/2027
- Volta: 26/07/2027
- Moeda: BRL
- Seis viajantes: 4 adultos, 1 adolescente de 14 anos e 1 criança de 4 anos
- Usar as idades exatas quando a fonte aceitar; quando o adolescente for adulto tarifário, usar 5 adultos tarifários + 1 criança de 4 anos
- Nunca cotar como 6 adultos
- Fontes: Google Voos, MaxMilhas, Smiles, LATAM, Expedia, KAYAK, Vai de Promo e Skyscanner
- Verificar dinheiro, milhas e milhas + dinheiro onde oferecidos
- Não reutilizar preços antigos; cada coleta deve consultar as fontes novamente
- Separar total confirmado para os seis de estimativa derivada; estimativa usa `confirmed: false`
- Informar taxas incluídas, estimadas, excluídas ou desconhecidas
- Excluir preços dependentes de clube/nível especial se o painel não puder identificá-los com segurança

## Agendamentos

Recrie quatro tarefas diárias às 00h, 06h, 12h e 18h, America/Sao_Paulo, até 15/07/2027 inclusive. Em cada turno:

1. Faça uma coleta nova nas oito fontes.
2. Entregue relatório e JSON neste chat.
3. Publique o JSON no painel pelo workflow `cotacao.yml`, ref `main`, `fonte=todas`, `muse_json` como string JSON.
4. Verifique a execução do GitHub Actions até terminar antes de afirmar sucesso.
5. Se a publicação falhar, preserve relatório/JSON no chat e explique a falha.
6. Antes de repetir um dispatch incerto, verifique execuções recentes para não duplicar.

Formato do JSON:

- `date`: `YYYY-MM-DD`
- `slot`: `"00"`, `"06"`, `"12"` ou `"18"` (turno de seis horas da coleta)
- `time`: ISO 8601 com offset
- `trip`: origin `CNF`, destination `SCL`, outbound `2027-07-16`, inbound `2027-07-26`, passengers `6`, currency `BRL`
- `status`: as oito fontes com `quoted|unavailable|login|verification`
- `offers`: source, mode `cash|miles|mixed`, cash inteiro em centavos, miles inteiro, confirmed booleano, taxes `included|estimated|excluded|unknown`, url pública e link_type `offer|search`
- Componente ausente de cash/miles deve ser `0`, nunca `null`

## Pendência imediata do painel

Quero que Smiles e LATAM mostrem o custo em milhas também nos cartões da aba **Preços** do painel, não só na aba **Milhas**. Vou anexar `mostrar-milhas-precos.patch`, `dashboard.html` e `index.html` já preparados e validados. Aplique a alteração no repositório, renderize o painel, confira o resultado publicado em https://max-augusto.github.io/cotacao-santiago/ e me mostre o commit/execução.

Na aba Preços, o esperado é:

- Smiles: milhas por pessoa como valor principal quando não houver preço só em dinheiro, com o componente em reais abaixo
- LATAM: milhas por pessoa, identificando estimativa quando o total para seis não for confirmado
- Se houver preço em dinheiro, ele continua principal e as milhas aparecem abaixo
- Na aba Milhas, estimativa não confirmada deve ser rotulada como “estimativa”, não como “antes das taxas”

Comece confirmando o acesso ao repositório, aplicando a pendência do painel e recriando os agendamentos. Depois faça uma cotação nova completa e publique o resultado.

---

# Resumo de continuidade — cotação CNF–SCL

Data do resumo: 16/12/2026, America/Sao_Paulo.

## Objetivo

Acompanhar, somente leitura, passagens econômicas de ida e volta Confins (CNF) → Santiago do Chile (SCL), ida em 16/07/2027 e volta em 26/07/2027, em BRL, para seis viajantes: 4 adultos, 1 adolescente de 14 anos (adulto tarifário quando aplicável) e 1 criança de 4 anos. Nunca cotar como 6 adultos.

Fontes: Google Voos, MaxMilhas, Smiles, LATAM, Expedia, KAYAK, Vai de Promo e Skyscanner. Verificar dinheiro, milhas e milhas + dinheiro onde oferecidos publicamente.

## Agendamentos

- `cotacao-cnf-scl-00h`, `cotacao-cnf-scl-06h`, `cotacao-cnf-scl-12h` e `cotacao-cnf-scl-18h`, diariamente às 00h, 06h, 12h e 18h America/Sao_Paulo, até 15/07/2027 inclusive.
- Cada turno faz coleta nova, entrega relatório e JSON no chat e publica no painel pelo workflow restrito.
- Nos turnos agendados: sem login, sem ler e-mail e sem usar códigos. Login/CAPTCHA interrompe apenas aquela fonte/modalidade.

## Restrições

Somente leitura. Proibido comprar, reservar, bloquear tarifa, emitir, resgatar ou transferir milhas, inserir dados pessoais/pagamento, aceitar termos ou mexer em contas. Não reutilizar preços antigos. Estimativas devem ser identificadas e usar `confirmed: false`. Excluir preços dependentes de clube se o painel não puder identificá-los com segurança.

## Publicação

- Painel: https://max-augusto.github.io/cotacao-santiago/
- Repositório: `Max-Augusto/cotacao-santiago`
- Publicação das cotações somente via `workflow_dispatch` em `cotacao.yml`, ref `main`, `fonte=todas`, `muse_json` como string JSON.
- Na conta anterior, credencial fine-grained restrita a esse repositório, originalmente só com Actions: Read and write, inserida por formulário seguro. Na conta principal, Max quer usar diretamente o acesso ao GitHub dele, sem configurar esse token/helper restrito.
- JSON: `cash` em centavos inteiros, `miles` inteiro, componente ausente como `0` (nunca `null`), status `quoted|unavailable|login|verification`, taxes `included|estimated|excluded|unknown`, URL pública e `link_type` `offer|search`.

## Última coleta publicada

Coleta manual em 16/12/2026 das 10:52 às 10:58, publicada com sucesso na execução do GitHub Actions 49813960181.

Totais para seis:

- Google Voos: R$ 14.520
- Skyscanner: R$ 14.918
- KAYAK: R$ 14.991
- MaxMilhas: R$ 16.476,40
- Expedia: R$ 17.213,82
- Vai de Promo: R$ 19.893,53
- Smiles confirmado: 1.044.000 milhas + R$ 1.705,08; ou 522.000 milhas + R$ 11.095,08
- LATAM: apenas estimativa não confirmada de 591.936 milhas + R$ 1.822,80

Esses preços são históricos daquela coleta e não devem ser reutilizados como atuais.

## Pendência do painel

Max quer que Smiles e LATAM mostrem o custo em milhas também nos cartões da aba **Preços**, não só na aba **Milhas**.

Foi preparado e validado localmente um patch que altera somente `dashboard.html` e `index.html`:

- Smiles na aba Preços: 174.000 milhas + R$ 284,18 por pessoa.
- LATAM na aba Preços: 98.656 milhas + R$ 303,80 estimado por pessoa.
- Se houver preço em dinheiro futuro, o dinheiro continua principal e as milhas aparecem abaixo.
- Na aba Milhas, o selo incorreto “antes das taxas” da estimativa LATAM vira “estimativa”.

O patch ainda não foi publicado porque a credencial atual só tinha Actions. Max autorizou temporariamente Contents: Read and write no mesmo token restrito ao repositório somente para publicar essa alteração; depois do commit e da conferência, Contents deve ser removido. Alternativa sem ampliar token: Max subir manualmente os arquivos `dashboard.html` e `index.html` prontos pelo GitHub web.

## Permissão de rede

Existe permissão durável ampla para `github.com` e `**.github.com`. Max decidiu mantê-la por enquanto para as tarefas das 00h/06h/12h/18h não travarem. Isso não amplia a autorização de uso: credencial e helper continuam restritos somente a `Max-Augusto/cotacao-santiago/cotacao.yml`.
