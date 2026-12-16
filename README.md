# Cotação Confins–Santiago

[Painel público](https://max-augusto.github.io/cotacao-santiago/) · [Execuções do GitHub Actions](https://github.com/Max-Augusto/cotacao-santiago/actions/workflows/cotacao.yml) · [Instruções para continuar o projeto](AGENTS.md)

Painel familiar para acompanhar passagens econômicas de **Confins (CNF) a Santiago (SCL)**. Ida em **16/07/2027**, volta em **26/07/2027**, seis passageiros: cinco na faixa tarifária adulta (incluindo um adolescente de 14 anos) e uma criança de 4 anos. A comparação usa BRL, o total para o grupo quando a fonte confirma esse total e a média por pessoa (total ÷ 6).

As coletas são agendadas para **06h e 18h, America/Sao_Paulo**, até a data da ida. O GitHub Actions pode começar depois do horário agendado. Cada turno é um registro próprio no histórico: a coleta das 18h não apaga a das 06h, e uma repetição no mesmo turno atualiza só aquele turno.

## Estado verificado em 16/12/2026

A coleta completa de validação na `main` foi a [execução 49798005694](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49798005694). O registro das 09:36 (-03), turno `06`, substituiu o registro anterior do mesmo turno e só o Google Voos retornou cotação automática: **R$ 17.301,00 para seis** (média de **R$ 2.883,50**), em dinheiro por trechos separados, sem explicitar se inclui taxas. As outras sete fontes foram tentadas e registraram status de falha, sem preço inventado:

- MaxMilhas: sem total para seis nas variantes ida e volta, ida e volta separadas.
- Smiles: sem preços verificáveis nos dois trechos; etapa `selecionar-tarifa` na ida e na volta.
- LATAM: sem subtotal em dinheiro; etapa `aguardar-resultados-ida`. Milhas requer login.
- Expedia, KAYAK, Vai de Promo e Skyscanner: sem total para seis nem preço por pessoa verificável na página retornada ao runner.

Na branch `diagnostico-fontes`, cada fonte atual foi reproduzida uma por vez no GitHub Actions, sem alterar histórico nem publicar:

| Fonte | Diagnóstico no Actions | Resultado relatado |
| --- | --- | --- |
| MaxMilhas | [execução 49786298808](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49786298808) | Sem oferta; falha ao aguardar resultados (etapa exata em conferência nos logs). |
| Smiles | [execução 49788376207](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49788376207) | Sem oferta; falha ao aguardar resultados (etapa exata em conferência nos logs). |
| LATAM | [execução 49790503345](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49790503345) | Sem oferta; falha ao aguardar resultados (etapa exata em conferência nos logs). |
| Google Voos | [execução 49791478188](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49791478188) | Cotado em dinheiro. |

Nas quatro execuções de diagnóstico, registro de histórico, artefato e publicação foram pulados, como esperado. A etapa de cada fonte na coleta completa está no status da última linha do histórico e no resumo `[diagnostico]` da execução.

> Pendências: fazer MaxMilhas, Smiles, LATAM, Expedia, KAYAK, Vai de Promo e Skyscanner retornarem preço verificável a partir do runner (hoje só o Google Voos cota automaticamente); confirmar a primeira coleta agendada das 18h criando o registro do turno `18`; e decidir se haverá coleta local com login para milhas LATAM. As alterações de 06h/18h, novas fontes e documentação já estão na `main` pelo PR 1.

## Fontes, modalidades, escopo e taxas

| Fonte | Modalidade verificada | Escopo do valor | Taxas |
| --- | --- | --- | --- |
| Google Voos | Dinheiro via SerpApi; trechos separados e ida e volta em um pedido, fica o menor. | Total exibido para seis, confirmado. | Não explicitadas no registro. |
| MaxMilhas | Dinheiro; ida e volta e dois trechos separados, lendo “Valor total”. | Total exibido para seis quando capturado. Referência manual de 15/12/2026: R$ 14.530,02 no Pix. | Não explicitadas no registro; na referência manual, taxas e mala despachada à parte. |
| Smiles | Milhas e Smiles & Money, em dois trechos. | Só é total confirmado se o resumo dos dois trechos trouxer o total; soma por pessoa × 6 é estimativa. Soma manual por pessoa: 158.000 milhas ou 79.000 milhas + R$ 1.420,00. | Estimativa antes das taxas; confirmado somente com taxas em reais no resumo. |
| LATAM | Dinheiro na tarifa Basic. Milhas exigiu login; milhas + dinheiro sem confirmação. | Preço por pessoa × 6 é estimativa, fora do ranking confirmado. Navegador exibiu R$ 3.720,51 por pessoa. | Preço por pessoa com taxas. |
| Expedia | Dinheiro, ida e volta, busca pública sem login. | Total confirmado só com total explícito para seis; preço por pessoa vira estimativa. | Não explicitadas, salvo afirmação na página. Consulta manual anterior exibiu verificação humana. |
| KAYAK | Dinheiro, ida e volta, busca pública sem login. | Total do grupo quando explícito; média por pessoa não é total. Consulta manual: R$ 14.876,00 para seis. | Não explicitadas no registro. |
| Vai de Promo | Dinheiro no Pix, ida e volta, busca pública sem login. | “Preço total” com discriminação dos cinco adultos; consulta manual: R$ 19.893,53 para seis. | Inclui taxa de embarque e taxa de serviço discriminadas na página. |
| Skyscanner | Dinheiro, ida e volta, busca pública sem login. | Total do grupo quando explícito; consulta manual: R$ 14.876,00 para seis. | Inclui impostos/taxas somente quando a página afirma; senão, não explicitadas. |

Valores manuais são observações históricas de 16/12/2026 (MaxMilhas, de 15/12/2026) e podem variar até o pagamento. Agregadores (KAYAK, Skyscanner) e agência (Expedia) podem exibir verificação humana, principalmente a partir do runner do GitHub; nesse caso o status registra a etapa `verificacao-humana` e nenhuma tentativa de contornar a verificação é feita.

## Login: decisão e alternativa

Nenhuma fonte usa login do dono no GitHub Actions, e senha/cookies/sessão pessoal não devem ser colocados nos secrets: a sessão expira, pode pedir código de verificação, o site pode bloquear login de datacenter e um vazamento em log de repositório público seria grave. Só a LATAM com milhas/milhas + dinheiro pediria login; as demais buscas são públicas.

Se um dia o preço logado for necessário, as alternativas são, nesta ordem: (1) coletor local no computador do dono, com perfil de navegador logado que nunca sai da máquina, agendado às 06h/18h e enviando ao repositório só o preço já limpo; (2) busca assistida e pontual com aprovação do dono. O caminho principal continua sendo fazer a busca pública automática do GitHub funcionar.

## Arquivos e fluxo

| Arquivo | Função |
| --- | --- |
| `.github/workflows/cotacao.yml` | Agenda 06h/18h, execução manual por fonte, coleta, commit do histórico/HTML e publicação no GitHub Pages. |
| `atualizar_painel.py` | Coletores por fonte, diagnóstico por etapa, histórico por turno e renderização do painel. |
| `cotar.py` | Google Voos via SerpApi. |
| `painel-historico.jsonl` | Um registro por turno (`slot` `06` ou `18`), com data, hora, status por fonte e ofertas. Registros antigos sem `slot` contam como turno `06` e são preservados. |
| `dashboard.html` | Template editável: preços, milhas, média por pessoa e gráficos por instante da coleta. |
| `index.html` | Página publicada, gerada do template + histórico. Não edite à mão. |
| `AGENTS.md` | Regras para um humano ou outra IA continuar o projeto sem quebrar as decisões acima. |

Cada oferta registra fonte, modalidade (`cash`, `miles` ou `mixed`), dinheiro em centavos, milhas, link, descrição com escopo/taxas e `confirmed`. Estimativas (`confirmed: false`) ficam fora do ranking de confirmados. Se uma fonte falhar num turno, o painel mostra o último valor válido com a data/hora dele e o status da falha; oferta antiga não é carregada como se fosse atual.

## Como diagnosticar, testar e publicar

1. Renderização local: `python3 atualizar_painel.py --render-only` e confira preços, milhas e gráficos com o histórico existente.
2. Diagnóstico de uma fonte: em **Actions → Cotação diária de Santiago → Run workflow**, escolha a branch e uma `fonte` (`google`, `maxmilhas`, `smiles`, `latam`, `expedia`, `kayak`, `vaidepromo` ou `skyscanner`). Isso roda só o diagnóstico: não altera histórico, não commita e não publica. Leia o job `cotar`, etapa “Consultar fontes e gerar dashboard”, linhas `[diagnostico]`.
3. Coleta completa: `fonte=todas` ou o agendamento. Confira a nova linha de `painel-historico.jsonl`, a média por pessoa no painel, os gráficos e o job `publicar`. Workflow verde sozinho não prova coleta; o status por fonte prova.
4. A chave do Google Voos fica em **Settings → Secrets and variables → Actions**, nome `SERPAPI_KEY`. Em **Settings → Pages**, a origem é **GitHub Actions**. Chaves, cookies, credenciais e saldos ficam fora do repositório e dos logs; logs de diagnóstico registram só fonte, variante, etapa, resultado e tipo de erro.

## Retomar com outra IA

Abra o repositório e envie este pedido:

> Continue o projeto Max-Augusto/cotacao-santiago. Leia o README, o AGENTS.md, o workflow e a última linha do histórico. Reproduza o problema de uma fonte por vez no GitHub Actions, registrando a etapa que falha nos logs sem expor credenciais nem sessões. Preserve as coletas das 6h e 18h, o histórico por turno, os gráficos e a média por pessoa. Para cada fonte, informe quais modalidades foram verificadas, se o valor é para seis ou é uma estimativa, e se inclui taxas. Valide a execução e a publicação antes de declarar a coleta concluída. Atualize o README com o link da execução e as pendências.

Trabalhe em branch e revise o diff antes de publicar na `main`. O projeto usa Python, Playwright e SerpApi e funciona independentemente do assistente que o mantém.

## Início do histórico e avaliação do Muse

Por decisão do responsável pelo painel, o histórico ativo começa em **16/12/2026**, no fuso de São Paulo. Os registros de 12, 14 e 15/12 foram retirados do arquivo JSONL ativo e do painel. A publicação do corte usou a [execução 49800994119](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49800994119).

O [Muse da Meta](https://muse.ai/) dispõe de navegador em uma máquina na nuvem e a conta inspecionada exibia uma tarefa diária programada. É candidato a complementar a coleta, mas as fontes de passagem ainda precisam de teste no Muse. Comece com uma cotação comparável para seis no KAYAK, Skyscanner e MaxMilhas. Registre data e hora, link da oferta, valor total visível em BRL e indicação das taxas. Trate preço unitário sem total como estimativa. Registre exigência de login ou verificação humana como indisponibilidade na execução. O GitHub Actions segue como ponto de publicação até validar a repetibilidade e a integração.

Teste pontual no navegador do Muse em 16/12/2026 para os seis passageiros. O Muse reportou Skyscanner **R$ 14.918,00** (R$ 2.486,33 por pessoa, impostos e taxas obrigatórios estimados incluídos, link do itinerário, Decolar), KAYAK **R$ 15.978,00** (R$ 2.663,00 por pessoa, inclusão de taxas não confirmada, link de busca) e MaxMilhas **R$ 18.062,30** (R$ 3.010,38 por pessoa, R$ 2.482,22 em taxas e encargos já no total, link de busca). As tarifas são observações pontuais relatadas pelo Muse e podem mudar. O teste não agendou cotações ou integrou resultados ao painel.

Em 16/12/2026, o Muse confirmou duas tarefas de cotação diária, identificadas como `cotacao-cnf-scl-06h` e `cotacao-cnf-scl-18h`, no fuso America/Sao_Paulo, até 15/07/2027 inclusive. As tarefas tentam as oito fontes e entregam relatório e JSON limpo na conversa. Nos sites de viagem, são estritamente de consulta, sem compra, reserva, emissão, resgate, transferência ou alteração de conta. Quando houver login, o titular pode assumir o navegador do Muse; sem sessão autorizada ou diante de verificação humana, a fonte fica indisponível no relatório. E-mail, códigos e sessões não fazem parte da coleta.

A conta Muse informou que ainda não dispõe de conexão de escrita com o repositório. O GitHub Pages continua publicado pela rotina em GitHub Actions. A integração exige um canal de entrada para o JSON, validação do histórico por turno e autorização de escrita limitada ao repositório. Antes de ativá-la, validar uma execução recorrente e a exibição dos dados novos no painel.

### Publicação de dados do Muse

O workflow de cotação recebe o campo opcional `muse_json` no disparo manual da branch `main`. A execução [49805912007](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49805912007) importou quatro preços reais do Muse (Skyscanner, KAYAK, MaxMilhas e Vai de Promo) e publicou o painel. A credencial restrita do Muse foi cadastrada e o envio autenticado foi validado em 16/12/2026. A [execução 49807975147](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49807975147) chegou ao importador, mas foi rejeitada por formato. A [execução 49808167559](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49808167559), disparada pelo Muse com uma carga válida, importou e publicou as mesmas quatro ofertas com o horário original de 10h08. O teste usou aprovação pontual no Muse. Uma execução recorrente sem intervenção ainda precisa ser validada.

`importar_muse.py` valida viagem, data, turno, fonte, moeda, modalidade, posse de total confirmado ou estimativa, taxas e URL pública. Guarda apenas os dados validados em `muse-historico.jsonl`. A renderização combina os registros por turno sem substituir o histórico do coletor. Quando há duas ofertas para a mesma fonte e modalidade, prioriza a confirmada e depois a mais recente.

Para disparo externo, a credencial deve ser fine-grained limitada a `Max-Augusto/cotacao-santiago`, com permissão de repositório Actions: Read and write. A API recebe HTTP POST em `/repos/Max-Augusto/cotacao-santiago/actions/workflows/cotacao.yml/dispatches` com `ref: main` e `inputs` contendo `fonte: todas` e `muse_json` (o JSON codificado como string). A credencial só deve ser cadastrada num formulário seguro do serviço que dispara a execução. O token não pertence ao repositório, ao JSON, aos logs ou à conversa. O conector nativo foi desconectado porque não expôs seleção por repositório.

Em 16/12/2026, a [execução 49813960181](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49813960181) publicou a rodada das 10h58 do Muse com seis cotações em dinheiro, duas modalidades Smiles e uma estimativa LATAM em milhas. O menor total em dinheiro foi R$ 14.520,00 para seis no Google Voos. Os turnos do Muse continuam às 06h e 18h. A permissão permanente de rede existente para github.com e todos os subdomínios foi removida, pois não estava restrita ao repositório. O token continua limitado a este repositório. A interface não ofereceu regra de rede permanente limitada ao endpoint do workflow. Por isso, os envios do Muse podem exigir aprovação; o agendamento do GitHub Actions permanece disponível independentemente dela.

### Cotar agora pelo painel

O botão **Cotar agora** envia um disparo autenticado diretamente à API do GitHub para a coleta completa. O formulário aceita um token fine-grained restrito a `Max-Augusto/cotacao-santiago` com Actions: Read and write. O navegador envia o token somente para `api.github.com`, limpa o campo e não o guarda. O acesso ao painel e ao histórico continua público. Uma resposta de sucesso indica que a coleta foi iniciada; os preços atualizados aparecem após a publicação.

Para publicar só ajustes de interface, habilite **Republicar o painel usando o histórico existente** no workflow manual. Essa opção gera o HTML novamente sem consultar preços. A [execução 49865249174](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49865249174) usou essa opção.

A autorização de **Cotar agora** vale na aba aberta. Após o primeiro envio, novos cliques reutilizam o token em memória. **Sair da sessão**, recarregar ou fechar a aba encerra esse acesso. Cada pedido recebe um identificador para acompanhar a execução do GitHub e buscar a versão publicada do histórico sem recarregar a página. A [execução 49866764013](https://github.com/Max-Augusto/cotacao-santiago/actions/runs/49866764013) publicou essa interface usando o histórico existente.
