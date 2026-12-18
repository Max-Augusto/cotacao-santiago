"""Consultar tarifas públicas e renderizar o painel privado de Santiago."""
import argparse
import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import re
from zoneinfo import ZoneInfo

import cotar
import importar_muse

HISTORY = Path("painel-historico.jsonl")
OUTBOUND, INBOUND = "2027-07-16", "2027-07-26"
MAX = "https://www.maxmilhas.com.br/busca-passagens-aereas/"
LATAM = (
    "https://www.latamairlines.com/br/pt/oferta-voos?origin=CNF&destination=SCL"
    "&outbound=2027-07-16T12%3A00%3A00.000Z&inbound=2027-07-26T12%3A00%3A00.000Z"
    "&adt=5&chd=1&inf=0&trip=RT&cabin=Economy&redemption=false"
)
SMILES = "https://www.smiles.com.br/mfe/emissao-passagem/"
SOURCES = ("Google Voos", "MaxMilhas", "Smiles", "LATAM",
           "Expedia", "KAYAK", "Vai de Promo", "Skyscanner")
SOURCE_KEYS = {
    "google": "Google Voos",
    "maxmilhas": "MaxMilhas",
    "smiles": "Smiles",
    "latam": "LATAM",
    "expedia": "Expedia",
    "kayak": "KAYAK",
    "vaidepromo": "Vai de Promo",
    "skyscanner": "Skyscanner",
}
# Buscas públicas, sem login: cinco adultos + uma criança de 4 anos.
EXPEDIA = (
    "https://www.expedia.com.br/Flights-Search?trip=roundtrip"
    "&leg1=from%3ACNF%2Cto%3ASCL%2Cdeparture%3A16%2F07%2F2027TANYT"
    "%2CfromType%3AA%2CtoType%3AA"
    "&leg2=from%3ASCL%2Cto%3ACNF%2Cdeparture%3A26%2F07%2F2027TANYT"
    "%2CfromType%3AA%2CtoType%3AA"
    "&passengers=children%3A1%2Cadults%3A5%2Cchildages%3A%5B4%5D"
    "&options=cabinclass%3Aeconomy&mode=search"
)
KAYAK = ("https://www.kayak.com.br/voos/CNF-SCL/2027-07-16/2027-07-26"
         "/5adults/children-4?sort=price_a")
VAIDEPROMO = ("https://www.vaidepromo.com.br/passagens-aereas/pesquisa/"
              "CNFSCL270716-SCLCNF270726/5/1/0/Y/")
SKYSCANNER = ("https://www.skyscanner.com.br/transport/flights/cnf/scl/"
              "270716/270726/?adultsv2=5&childrenv2=4&cabinclass=economy"
              "&rtn=1&preferdirects=false")
HUMAN_CHECK = re.compile(
    r"captcha|verifica[cç][aã]o humana|verify (?:that )?you are (?:a )?(?:real user|human)|"
    r"n[aã]o sou um rob[oô]|tr[aá]fego incomum|unusual traffic|acesso negado|"
    r"access denied|press and hold|pressione e segure|perimeterx",
    re.I,
)
NOW = ZoneInfo("America/Sao_Paulo")
DIAGNOSTIC = False


def log_stage(source, variant, stage, result="inicio", error=None):
    """Registrar só fonte/variante/etapa/tipo de erro, sem mensagens da página.

    Mensagens de exceção do navegador podem conter URL, seletores ou conteúdo
    da sessão; por isso o log nunca inclui str(error), HTML ou credenciais.
    """
    line = (f"[diagnostico] fonte={source} variante={variant} "
            f"etapa={stage} resultado={result}")
    if error is not None:
        line += f" erro={type(error).__name__}"
    print(line, flush=True)


def cents(value):
    match = re.search(r"(?:R\$|BRL)\s*([0-9.]+(?:,[0-9]{2})?)", value, re.I)
    if not match:
        raise ValueError("Preço em BRL não identificado.")
    return int(Decimal(match[1].replace(".", "").replace(",", ".")) * 100)


def quote(source, mode, cash, url, detail, *, miles=0, confirmed=True):
    return dict(source=source, mode=mode, cash=cash, miles=miles, url=url,
                detail=detail, confirmed=confirmed)



async def new_page(browser):
    context = await browser.new_context(
        locale="pt-BR", timezone_id="America/Sao_Paulo",
        viewport={"width": 1365, "height": 900})
    return await context.new_page()


async def page_blocked(page):
    """Detectar verificação humana sem registrar conteúdo da página."""
    try:
        text = await page.locator("body").inner_text(timeout=3000)
    except Exception:
        return False
    return bool(HUMAN_CHECK.search(text[:20000]))


async def dismiss_cookies(page):
    for name in ("Aceitar", "Aceitar tudo", "Entendi", "Concordo"):
        try:
            button = page.get_by_role("button", name=name, exact=False).first
            if await button.is_visible(timeout=500):
                await button.click(timeout=2000)
                return
        except Exception:
            continue


async def google():
    if not os.environ.get("SERPAPI_KEY"):
        log_stage("Google Voos", "dinheiro", "verificar-chave", "sem-chave")
        return [], "Chave SerpApi ainda não configurada."
    options, warnings = await asyncio.to_thread(cotar.fetch_quotes)
    for warning in warnings:
        # Os avisos de cotar.py são textos genéricos, sem chave nem resposta bruta.
        log_stage("Google Voos", "dinheiro", "consulta", "aviso")
        print(f"[diagnostico] fonte=Google Voos aviso={warning}", flush=True)
    if not options:
        return [], "Consulta ao Google Voos indisponível."
    best = min(options, key=lambda option: option["centavos"])
    return [quote("Google Voos", "cash", best["centavos"],
                  "https://www.google.com/travel/flights/br",
                  best["modalidade"] + " · preço exibido para seis"
                  " · taxas não explicitadas no registro")], "Cotado"


async def max_price(browser, url, variant):
    page = await new_page(browser)
    stage = "abrir-pagina"
    try:
        log_stage("MaxMilhas", variant, stage)
        await page.goto(url, wait_until="domcontentloaded")
        await dismiss_cookies(page)
        if await page_blocked(page):
            stage = "verificacao-humana"
            log_stage("MaxMilhas", variant, stage, "sem-oferta")
            raise RuntimeError("verificacao-humana")
        stage = "aguardar-seis-passageiros"
        log_stage("MaxMilhas", variant, stage)
        await page.get_by_role("button", name=re.compile("6 passageiros")).first.wait_for(timeout=30000)
        stage = "aguardar-valor-total"
        log_stage("MaxMilhas", variant, stage)
        label = page.get_by_text("Valor total", exact=True).first
        await label.wait_for(timeout=35000)
        stage = "ler-valor-total"
        log_stage("MaxMilhas", variant, stage)
        value = cents(await label.locator("xpath=../..").inner_text())
        log_stage("MaxMilhas", variant, stage, "ok")
        return value
    except Exception as error:
        log_stage("MaxMilhas", variant, stage, "falha", error)
        raise
    finally:
        await page.close()


async def maxmilhas(browser):
    base = MAX
    variants = [
        ("ida-e-volta", base + f"RT/CNF/SCL/{OUTBOUND}/{INBOUND}/5/1/0/EC"),
        ("ida", base + f"OW/CNF/SCL/{OUTBOUND}/5/1/0/EC"),
        ("volta", base + f"OW/SCL/CNF/{INBOUND}/5/1/0/EC"),
    ]
    urls = [url for _, url in variants]
    if DIAGNOSTIC:
        results = []
        for variant, url in variants:
            try:
                results.append(await max_price(browser, url, variant))
            except Exception as error:  # etapa já registrada em max_price
                results.append(error)
        rt, outward, back = results
    else:
        rt, outward, back = await asyncio.gather(
            *(max_price(browser, url, variant) for variant, url in variants),
            return_exceptions=True,
        )
    fares = []
    if isinstance(rt, int):
        fares.append(quote("MaxMilhas", "cash", rt, urls[0],
                           "ida e volta · total exibido para seis"
                           " · taxas não explicitadas no registro"))
    if isinstance(outward, int) and isinstance(back, int):
        fares.append(quote("MaxMilhas", "cash", outward + back, urls[1],
                           "dois pedidos · totais exibidos para seis"
                           " · taxas não explicitadas no registro"))
    if fares:
        return [min(fares, key=lambda fare: fare["cash"])], "Cotado"
    failed = [variant for (variant, _), result in zip(variants, (rt, outward, back))
              if not isinstance(result, int)]
    return [], ("A MaxMilhas não mostrou o total para seis "
                f"(variantes sem total: {', '.join(failed)}; etapa no log).")


async def latam(browser):
    page = await new_page(browser)
    stage = "abrir-pagina"
    try:
        log_stage("LATAM", "dinheiro-basic", stage)
        await page.goto(LATAM, wait_until="domcontentloaded")
        await dismiss_cookies(page)
        if await page_blocked(page):
            stage = "verificacao-humana"
            log_stage("LATAM", "dinheiro-basic", stage, "sem-oferta")
            return [], "A LATAM exibiu verificação humana; preço não coletado."
        result = page.get_by_role("button", name=re.compile(r"Hora de saída.*Preço de um adulto"))
        stage = "aguardar-resultados-ida"
        log_stage("LATAM", "dinheiro-basic", stage)
        await result.first.wait_for(timeout=35000)
        async def cheapest(leg):
            nonlocal stage
            stage = f"escolher-voo-{leg}"
            log_stage("LATAM", "dinheiro-basic", stage)
            await result.first.wait_for(timeout=35000)
            eligible = await result.evaluate_all(r"""nodes => nodes.map((n,i) => {
              const t=n.getAttribute('aria-label') || n.textContent;
              const m=t.match(/a partir de ([\d,]+) Reais brasileiros/i);
              return m && !t.includes('troca de aeroporto') ? [i,Number(m[1].replace(',','.'))] : null;
            }).filter(Boolean)""")
            if not eligible:
                raise ValueError("Tarifa LATAM indisponível")
            await result.nth(min(eligible, key=lambda row: row[1])[0]).click()

        async def basic(leg):
            nonlocal stage
            stage = f"tarifa-basic-{leg}"
            log_stage("LATAM", "dinheiro-basic", stage)
            name = re.compile(r"Escolher a tarifa BASIC e (?:passa para o voo seguinte|continuar)", re.I)
            await page.get_by_role("button", name=name).first.click(timeout=15000)
            stage = f"confirmar-basic-{leg}"
            log_stage("LATAM", "dinheiro-basic", stage)
            keep = page.get_by_role("dialog").get_by_role("button", name=name)
            await keep.click(timeout=12000)

        await cheapest("ida")
        await basic("ida")
        stage = "aguardar-resultados-volta"
        log_stage("LATAM", "dinheiro-basic", stage)
        await page.get_by_role("heading", name=re.compile("Escolha um voo de volta")).wait_for(timeout=35000)
        await cheapest("volta")
        await basic("volta")
        stage = "aguardar-subtotal"
        log_stage("LATAM", "dinheiro-basic", stage)
        subtotal = page.get_by_text("Subtotal", exact=True).last
        await subtotal.wait_for(timeout=25000)
        stage = "ler-preco-por-pessoa"
        log_stage("LATAM", "dinheiro-basic", stage)
        per_person = subtotal.locator("xpath=../..").get_by_text(re.compile(r"^Por pessoa"))
        await per_person.wait_for(timeout=5000)
        displayed = cents(await subtotal.locator("..").inner_text())
        log_stage("LATAM", "dinheiro-basic", stage, "ok")
        return [quote("LATAM", "cash", displayed * 6, LATAM,
                      "Basic · preço por pessoa com taxas; total estimado para seis",
                      confirmed=False)], "Preço por pessoa, sem total confirmado. Resgates não verificados."
    except Exception as error:
        log_stage("LATAM", "dinheiro-basic", stage, "falha", error)
        return [], (f"A LATAM não retornou um subtotal em dinheiro (etapa: {stage}). "
                    "A busca com milhas requer login.")
    finally:
        await page.close()


async def smiles_leg(browser, origin, destination, timestamp, leg):
    url = (SMILES + f"?adults=5&children=1&infants=0&cabin=ALL&tripType=2&segments=1"
           f"&departureDate={timestamp}&originAirport={origin}&destinationAirport={destination}"
           "&searchType=congenere&isFlexibleDateChecked=false&novo-resultado-voos=true")
    url += "&isElegible=false&returnDate="
    page = await new_page(browser)
    indicative = {}
    stage = "abrir-pagina"
    try:
        log_stage("Smiles", leg, stage)
        await page.goto(url, wait_until="domcontentloaded")
        await dismiss_cookies(page)
        if await page_blocked(page):
            stage = "verificacao-humana"
            log_stage("Smiles", leg, stage, "sem-oferta")
            return indicative, None, url, stage
        stage = "selecionar-tarifa"
        log_stage("Smiles", leg, stage)
        await page.get_by_role("button", name="Selecionar tarifa", exact=True).first.click(timeout=65000)
        stage = "ler-opcoes-milhas-e-mixed"
        log_stage("Smiles", leg, stage)
        options = await page.get_by_role("checkbox", name=re.compile(r"^\d[\d.]* milhas")).all()
        for option in options:
            label = await option.evaluate("""element => element.getAttribute("aria-label") ||
                element.closest("label")?.innerText || element.parentElement.innerText""")
            amount = re.search(r"([0-9.]+)\s+milhas", label, re.I)
            if amount:
                mode = "mixed" if "R$" in label else "miles"
                indicative[mode] = (cents(label) if mode == "mixed" else 0,
                                    int(amount[1].replace(".", "")))
        log_stage("Smiles", leg, stage,
                  "ok" if indicative else "sem-opcoes")
        stage = "combinar"
        log_stage("Smiles", leg, stage)
        combinations = page.get_by_role("button", name="Combinar", exact=True)
        if await combinations.count() < 2:
            log_stage("Smiles", leg, stage, "sem-resumo")
            return indicative, None, url, stage
        await combinations.nth(1).click(timeout=10000)
        stage = "confirmar"
        log_stage("Smiles", leg, stage)
        await page.get_by_role("button", name="Confirmar", exact=True).click(timeout=10000)
        stage = "confirmar-selecao"
        log_stage("Smiles", leg, stage)
        await page.get_by_role("button", name="Confirmar seleção", exact=True).click(timeout=12000)
        stage = "aguardar-resumo-pedido"
        log_stage("Smiles", leg, stage)
        await page.get_by_role("heading", name="Resumo do pedido", exact=True).wait_for(timeout=30000)
        stage = "ler-total-com-taxas"
        log_stage("Smiles", leg, stage)
        taxes = page.get_by_text("Dinheiro", exact=True).last
        await taxes.click(timeout=8000)
        total = page.get_by_role("heading", name="Total", exact=True).last
        value = await total.locator("..").inner_text()
        miles = re.search(r"([0-9.]+)\s+milhas", value, re.I)
        if not miles:
            log_stage("Smiles", leg, stage, "sem-milhas-no-total")
            return indicative, None, url, stage
        log_stage("Smiles", leg, stage, "ok")
        return indicative, (cents(value), int(miles[1].replace(".", ""))), url, None
    except Exception as error:
        log_stage("Smiles", leg, stage, "falha", error)
        return indicative, None, url, stage
    finally:
        await page.close()


async def smiles(browser):
    if DIAGNOSTIC:
        ida = await smiles_leg(browser, "CNF", "SCL", "1815706800000", "ida")
        volta = await smiles_leg(browser, "SCL", "CNF", "1816570800000", "volta")
    else:
        ida, volta = await asyncio.gather(
            smiles_leg(browser, "CNF", "SCL", "1815706800000", "ida"),
            smiles_leg(browser, "SCL", "CNF", "1816570800000", "volta"),
        )
    public_ida, confirmed_ida, url, failed_ida = ida
    public_volta, confirmed_volta, _, failed_volta = volta
    fares = []
    for mode in ("miles", "mixed"):
        if mode == "mixed" and confirmed_ida and confirmed_volta:
            fares.append(quote("Smiles", mode, confirmed_ida[0] + confirmed_volta[0], url,
                               "dois trechos · tarifa comum com taxas em reais",
                               miles=confirmed_ida[1] + confirmed_volta[1]))
        elif mode in public_ida and mode in public_volta:
            cash, miles = (sum(pair) * 6 for pair in zip(public_ida[mode], public_volta[mode]))
            fares.append(quote("Smiles", mode, cash, url,
                               "Tarifa por passageiro, antes das taxas. Total do grupo a confirmar.",
                               miles=miles, confirmed=False))
    if fares:
        return fares, "Tarifas encontradas; consulte a indicação de taxas em cada opção."
    stages = ", ".join(
        f"{leg}: {stage}" for leg, stage in
        (("ida", failed_ida), ("volta", failed_volta)) if stage)
    suffix = f" (etapas: {stages})" if stages else ""
    return [], f"A Smiles não apresentou preços verificáveis para ambos os trechos{suffix}."



def _money_values(pattern, text):
    values = []
    for match in re.finditer(pattern, text, re.I):
        try:
            values.append(cents(match.group(0)))
        except ValueError:
            continue
    return values


def extract_aggregator_offer(source, text, url):
    """Extrair só preço com escopo explícito; nunca adivinhar total.

    Retorna (oferta_ou_None, etapa). Total confirmado exige texto de total
    para o grupo; preço por pessoa vira estimativa (confirmed=False).
    """
    if HUMAN_CHECK.search(text):
        return None, "verificacao-humana"
    total_patterns = {
        "Expedia": [
            r"R\$\s*[0-9.]+,[0-9]{2}\s*(?:total|para\s+(?:os\s+)?6\s+(?:viajantes|passageiros))",
            r"(?:total|para\s+(?:os\s+)?6\s+(?:viajantes|passageiros))[^R]{0,40}R\$\s*[0-9.]+,[0-9]{2}",
        ],
        "KAYAK": [
            r"R\$\s*[0-9.]+(?:,[0-9]{2})?\s*total",
            r"total[^R]{0,30}R\$\s*[0-9.]+(?:,[0-9]{2})?",
        ],
        "Vai de Promo": [
            r"Pre[cç]o total\s*R\$\s*[0-9.]+,[0-9]{2}",
        ],
        "Skyscanner": [
            r"(?:custo total|pre[cç]o total|total cost)\s*:?\s*R\$\s*[0-9.]+(?:,[0-9]{2})?",
            r"R\$\s*[0-9.]+(?:,[0-9]{2})?\s*(?:custo total|pre[cç]o total|total)",
        ],
    }
    totals = []
    for pattern in total_patterns[source]:
        totals.extend(_money_values(pattern, text))
    if source == "Vai de Promo":
        # Só confirma se a discriminação mostra os cinco adultos da busca.
        if totals and re.search(r"Adultos\s*\(5x\)", text, re.I):
            return quote(source, "cash", min(totals), url,
                         "ida e volta no Pix · preço total exibido para seis"
                         " · inclui taxa de embarque e taxa de serviço"
                         " discriminadas na página"), "ler-preco-total"
        totals = []
    elif totals:
        taxes = ("inclui impostos e taxas" if re.search(
            r"inclui(?:m)?\s+(?:impostos|taxas)|pre[cç]os incluem taxas|"
            r"prices include taxes", text, re.I)
            else "taxas não explicitadas no registro")
        return quote(source, "cash", min(totals), url,
                     f"ida e volta · total exibido para seis · {taxes}"), "ler-preco-total"
    per_person = _money_values(
        r"R\$\s*[0-9.]+(?:,[0-9]{2})?\s*(?:por pessoa|por adulto|/pessoa)", text)
    if per_person:
        return quote(source, "cash", min(per_person) * 6, url,
                     "ida e volta · preço por pessoa; total estimado para seis"
                     " · taxas não explicitadas no registro",
                     confirmed=False), "ler-preco-por-pessoa"
    return None, "sem-preco-explicito"


async def aggregator(browser, source, url):
    """Coletor público de agregador/agência, com etapa registrada."""
    page = await new_page(browser)
    stage = "abrir-pagina"
    try:
        log_stage(source, "dinheiro-ida-e-volta", stage)
        await page.goto(url, wait_until="domcontentloaded", timeout=45000)
        stage = "aguardar-resultados"
        log_stage(source, "dinheiro-ida-e-volta", stage)
        # Espera preço ou verificação humana, sem registrar conteúdo da página.
        try:
            await page.wait_for_function(
                """() => /R\\$\\s*[0-9.]+/.test(document.body?.innerText || '')
                    || /captcha|verifica|rob[oô]|access denied|acesso negado/i
                        .test(document.body?.innerText || '')""",
                timeout=45000,
            )
        except Exception:
            pass  # a leitura abaixo classifica a etapa pelo texto presente
        stage = "ler-preco"
        log_stage(source, "dinheiro-ida-e-volta", stage)
        text = await page.locator("body").inner_text(timeout=10000)
        offer, found_stage = extract_aggregator_offer(source, text, url)
        if offer:
            log_stage(source, "dinheiro-ida-e-volta", found_stage, "ok")
            message = ("Cotado" if offer["confirmed"] else
                       "Preço por pessoa, sem total confirmado para seis.")
            return [offer], message
        log_stage(source, "dinheiro-ida-e-volta", found_stage, "sem-oferta")
        if found_stage == "verificacao-humana":
            return [], f"A {source} exibiu verificação humana; preço não coletado."
        return [], f"A {source} não mostrou total para seis nem preço por pessoa verificável."
    except Exception as error:
        log_stage(source, "dinheiro-ida-e-volta", stage, "falha", error)
        return [], f"A {source} não retornou preço verificável (etapa: {stage})."
    finally:
        await page.close()


async def expedia(browser):
    return await aggregator(browser, "Expedia", EXPEDIA)


async def kayak(browser):
    return await aggregator(browser, "KAYAK", KAYAK)


async def vaidepromo(browser):
    return await aggregator(browser, "Vai de Promo", VAIDEPROMO)


async def skyscanner(browser):
    return await aggregator(browser, "Skyscanner", SKYSCANNER)


async def outside_google():
    from playwright.async_api import async_playwright
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            collectors = (maxmilhas, smiles, latam, expedia, kayak,
                          vaidepromo, skyscanner)
            # No máximo três páginas por vez: sete sites simultâneos no mesmo
            # runner aumentam timeout e bloqueio sem acelerar o total.
            semaphore = asyncio.Semaphore(3)

            async def limited(collector):
                async with semaphore:
                    return await collector(browser)

            return await asyncio.gather(
                *(limited(collector) for collector in collectors),
                return_exceptions=True)
        finally:
            await browser.close()


async def run_source(key):
    if key == "google":
        return await google()
    from playwright.async_api import async_playwright
    collectors = {"maxmilhas": maxmilhas, "smiles": smiles, "latam": latam,
                  "expedia": expedia, "kayak": kayak,
                  "vaidepromo": vaidepromo, "skyscanner": skyscanner}
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            return await collectors[key](browser)
        finally:
            await browser.close()


async def diagnostic(source):
    """Reproduzir uma fonte por vez sem tocar histórico, HTML ou publicação."""
    keys = list(SOURCE_KEYS) if source == "todas" else [source]
    for key in keys:
        name = SOURCE_KEYS[key]
        log_stage(name, "diagnostico", "inicio-fonte")
        try:
            offers, message = await run_source(key)
        except Exception as error:
            log_stage(name, "diagnostico", "executar-fonte", "falha", error)
            offers, message = [], "Falha de consulta (etapa no log)."
        print(f"[diagnostico] fonte={name} status={message} ofertas={len(offers)}",
              flush=True)
        for offer in offers:
            # Só modalidade/valores/confirmação/detalhe genérico; nunca URL de sessão.
            print("[diagnostico] oferta "
                  f"fonte={offer['source']} modalidade={offer['mode']} "
                  f"dinheiro_centavos={offer['cash']} milhas={offer['miles']} "
                  f"confirmado={offer['confirmed']} detalhe={offer['detail']}",
                  flush=True)
    print("[diagnostico] historico_e_publicacao=nao_alterados", flush=True)


def menor_preco_confirmado(offers):
    """Menor preço cash só entre confirmadas; estimativa nunca vira menor preço."""
    return importar_muse.menor_preco_confirmado(offers)


def read_history():
    return [json.loads(l) for l in HISTORY.read_text().splitlines()] if HISTORY.exists() else []


def render(runs):
    runs = importar_muse.combine(runs, importar_muse.read())
    template = Path("dashboard.html").read_text(encoding="utf-8")
    data = json.dumps({"runs": runs, "fetchedAt": datetime.now(timezone.utc).isoformat()}, ensure_ascii=False).replace("<", "\\u003c")
    Path("index.html").write_text(template.replace('{"runs":[]}', data, 1), encoding="utf-8")


async def main(render_only=False, source="todas", diagnostic_mode=False):
    global DIAGNOSTIC
    DIAGNOSTIC = diagnostic_mode
    if diagnostic_mode:
        await diagnostic(source)
        return
    runs = read_history()
    now = datetime.now(NOW)
    today = now.date().isoformat()
    if not render_only and today < OUTBOUND:
        google_result, website_results = await asyncio.gather(google(), outside_google(), return_exceptions=True)
        if isinstance(website_results, Exception):
            website_results = [website_results] * (len(SOURCES) - 1)
        status, offers = {}, []
        for source, result in zip(SOURCES, [google_result, *website_results], strict=True):
            fresh, message = result if not isinstance(result, Exception) else ([], "Falha de consulta.")
            # Sem carregar oferta antiga: o painel já mostra o último válido
            # com a data dele, e o status deste turno fica fiel à coleta.
            offers.extend(fresh)
            status[source] = message
            print(f"{source}: {message}")
        scheduled = os.environ.get("COTACAO_AGENDADA", "").split()
        hour = int(scheduled[1]) if len(scheduled) == 5 and scheduled[1] in {"0", "6", "12", "18"} else now.hour // 6 * 6
        slot = f"{hour:02d}"
        if now.hour < hour:
            today = (now.date() - timedelta(days=1)).isoformat()
        # Append por execução: coleta do mesmo date+slot não apaga a anterior
        # (auditoria 17/12). Cada oferta ganha quoted_at e o registro,
        # execution_id. Retry idêntico (mesmo time + mesmas ofertas) não duplica.
        quoted_at = now.isoformat(timespec="minutes")
        offers = [{**offer, "quoted_at": offer.get("quoted_at") or quoted_at}
                  for offer in offers]
        record = dict(date=today, slot=slot, time=quoted_at,
                      execution_id=(os.environ.get("GITHUB_RUN_ID")
                                    or f"manual-{now:%Y%m%d%H%M}"),
                      status=status, offers=offers)
        if not importar_muse.is_exact_duplicate(record, runs):
            runs.append(record)
        runs.sort(key=lambda r: (r.get("time", ""), str(r.get("execution_id", ""))))
        temp = HISTORY.with_suffix(".tmp")
        temp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in runs), encoding="utf-8")
        temp.replace(HISTORY)
    render(runs)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--render-only", action="store_true")
    cli.add_argument("--source", choices=["todas", *SOURCE_KEYS], default="todas",
                    help="fonte do diagnóstico (padrão: todas, uma por vez)")
    cli.add_argument("--diagnostic", action="store_true",
                    help="só registrar etapas; não alterar histórico nem publicar")
    args = cli.parse_args()
    asyncio.run(main(args.render_only, args.source, args.diagnostic))
