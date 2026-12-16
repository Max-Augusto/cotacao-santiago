# Instruções para continuar este projeto (humano ou outra IA)

Leia primeiro o `README.md`, o workflow `.github/workflows/cotacao.yml` e a
última linha de `painel-historico.jsonl`. Este arquivo resume as regras que não
devem ser quebradas ao continuar o trabalho.

## Objetivo e parâmetros fixos

- Painel familiar de passagens econômicas Confins (CNF) → Santiago (SCL).
- Ida em 16/07/2027 e volta em 26/07/2027.
- Seis passageiros: cinco na faixa tarifária adulta (incluindo um adolescente
  de 14 anos) e uma criança de 4 anos. Não troque por seis adultos sem avisar:
  isso muda preço, disponibilidade e comparabilidade do histórico.
- Moeda BRL. O painel compara o total para os seis quando a fonte confirma esse
  total e mostra a média por pessoa (total ÷ 6).
- Coletas do GitHub Actions agendadas às 00h, 06h, 12h e 18h, `America/Sao_Paulo`, até a data da ida.
  O GitHub Actions pode começar depois do horário agendado.
- Fontes: Google Voos, MaxMilhas, Smiles, LATAM, Expedia, KAYAK, Vai de Promo
  e Skyscanner.

## Regras de preço (não negociáveis)

Para cada fonte e modalidade, registre e documente:

1. modalidade: `cash` (dinheiro), `miles` (milhas) ou `mixed`
   (milhas + dinheiro);
2. se o valor é **total confirmado para os seis** ou **estimativa**
   (por exemplo, preço por pessoa × 6);
3. se **inclui taxas**, se está **antes das taxas** ou se a fonte
   **não explicitou** as taxas no registro;
4. data/hora e turno (`00`, `06`, `12` ou `18`) da coleta e o status da fonte.

Estimativas usam `confirmed: false` e ficam fora do ranking de preços
confirmados. Nunca apresente preço por pessoa, preço de um trecho ou soma de
trechos como total confirmado dos seis sem evidência na página/resumo da fonte.
Se uma fonte falhar, o painel mostra o último valor válido com a data/hora dele;
não carregue oferta antiga para o registro atual como se fosse nova.

## Segurança e privacidade

- Nunca commite senhas, cookies, tokens, sessões, saldos, dados de passageiros
  ou a chave `SERPAPI_KEY`. No GitHub, a chave fica somente em
  Settings → Secrets and variables → Actions, com o nome `SERPAPI_KEY`.
- Logs de diagnóstico registram apenas fonte, variante, etapa, resultado e
  tipo de erro. Não registre mensagem bruta de exceção do navegador, HTML da
  página, URL de sessão, screenshot de área logada nem conteúdo pessoal.
- Não coloque login/sessão pessoal do dono nos secrets do Actions. Busca com
  login, se um dia for necessária, deve rodar localmente no computador do dono
  e enviar ao repositório somente o preço já limpo, ou ser feita de forma
  assistida e pontual com aprovação dele.
- Se um site mostrar verificação humana/CAPTCHA, registre a etapa
  (`verificacao-humana`) e pare naquela fonte. Não tente contornar a
  verificação nem usar proxies/stealth para isso.

## Como diagnosticar uma fonte

1. Trabalhe em uma branch e revise o diff antes de publicar na `main`.
2. Em Actions → Cotação diária de Santiago → Run workflow, escolha a branch e
   uma única `fonte`. `todas` é a coleta completa com publicação; uma fonte
   isolada é só diagnóstico: não altera histórico, não commita e não publica.
3. Leia o job `cotar`, etapa “Consultar fontes e gerar dashboard”, e procure
   as linhas `[diagnostico]`. Elas dizem a etapa em que a fonte parou.
4. Só inclua uma fonte nova na coleta completa depois de um diagnóstico no
   Actions mostrar modalidade, escopo (seis ou estimativa) e taxas corretos.
5. Depois valide uma execução completa (`todas`): confira a nova linha do
   histórico, a média por pessoa no painel, os gráficos e o job `publicar`.
   Workflow verde sozinho não prova coleta; o status por fonte prova.

## Arquivos

| Arquivo | Função |
| --- | --- |
| `.github/workflows/cotacao.yml` | Agenda 00h/06h/12h/18h, execução manual por fonte, coleta, commit do histórico/HTML e publicação no GitHub Pages. |
| `atualizar_painel.py` | Coletores por fonte, diagnóstico por etapa, histórico por turno e renderização do painel. |
| `cotar.py` | Google Voos via SerpApi (trechos separados e ida e volta). |
| `painel-historico.jsonl` | Um registro por turno de coleta, com status por fonte e ofertas. Preserve os registros antigos. |
| `dashboard.html` | Template editável do painel (preços, milhas, gráficos e média por pessoa). |
| `index.html` | Página publicada, gerada do template + histórico. Não edite à mão. |
| `README.md` | Estado verificado, evidências por fonte, links de execução e pendências. Atualize a cada validação. |
| `AGENTS.md` | Este arquivo: regras para continuar o projeto. |

## Ao terminar uma mudança

- Rode a renderização local (`python3 atualizar_painel.py --render-only`) e
  confira que histórico e gráficos continuam íntegros.
- Valide no GitHub Actions antes de declarar a coleta concluída.
- Atualize o `README.md` com o link da execução validada, o resultado por
  fonte/modalidade/escopo/taxas e as pendências restantes.
- Se algo não foi verificado, escreva isso explicitamente no README em vez de
  presumir sucesso.

O botão **Cotar agora** abre o workflow no GitHub. A coleta manual usa **Run workflow** na conta autorizada. O painel público não recebe credenciais. Preserve a compatibilidade com os turnos que o Muse já envia.
