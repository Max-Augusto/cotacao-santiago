"""Consultar tarifas públicas e renderizar o painel privado de Santiago."""
import argparse
import asyncio
from datetime import datetime
from decimal import Decimal
import json
import os
from pathlib import Path
import re
from zoneinfo import ZoneInfo

import cotar

HISTORY = Path("painel-historico.jsonl")
OUTBOUND, INBOUND = "2027-07-16", "2027-07-26"
MAX = "https://www.maxmilhas.com.br/busca-passagens-aereas/"
LATAM = (
    "https://www.latamairlines.com/br/pt/oferta-voos?origin=CNF&destination=SCL"
    "&outbound=2027-07-16T12%3A00%3A00.000Z&inbound=2027-07-26T12%3A00%3A00.000Z"
    "&adt=5&chd=1&inf=0&trip=RT&cabin=Economy&redemption=false"
)
SMILES = "https://www.smiles.com.br/mfe/emissao-passagem/"
SOURCES = ("Google Voos", "MaxMilhas", "Smiles", "LATAM")
NOW = ZoneInfo("America/Sao_Paulo")


def cents(value):
    match = re.search(r"(?:R\$|BRL)\s*([0-9.]+,[0-9]{2})", value, re.I)
    if not match:
        raise ValueError("Preço em BRL não identificado.")
    return int(Decimal(match[1].replace(".", "").replace(",", ".")) * 100)


def quote(source, mode, cash, url, detail, *, miles=0, confirmed=True):
    return dict(source=source, mode=mode, cash=cash, miles=miles, url=url,
                detail=detail, confirmed=confirmed)


async def google():
    if not os.environ.get("SERPAPI_KEY"):
        return [], "Chave SerpApi ainda não configurada."
    options, warnings = await asyncio.to_thread(cotar.fetch_quotes)
    if not options:
        return [], "Consulta ao Google Voos indisponível."
    best = min(options, key=lambda option: option["centavos"])
    return [quote("Google Voos", "cash", best["centavos"],
                  "https://www.google.com/travel/flights/br",
                  best["modalidade"] + " · preço exibido para seis")], "Cotado"


async def max_price(browser, url):
    page = await browser.new_page(locale="pt-BR")
    try:
        await page.goto(url, wait_until="domcontentloaded")
        await page.get_by_role("button", name=re.compile("6 passageiros")).first.wait_for(timeout=30000)
        label = page.get_by_text("Valor total", exact=True).first
        await label.wait_for(timeout=35000)
        return cents(await label.locator("xpath=../..").inner_text())
    finally:
        await page.close()


async def maxmilhas(browser):
    base = MAX
    urls = [
        base + f"RT/CNF/SCL/{OUTBOUND}/{INBOUND}/5/1/0/EC",
        base + f"OW/CNF/SCL/{OUTBOUND}/5/1/0/EC",
        base + f"OW/SCL/CNF/{INBOUND}/5/1/0/EC",
    ]
    rt, outward, back = await asyncio.gather(
        *(max_price(browser, url) for url in urls), return_exceptions=True,
    )
    fares = []
    if isinstance(rt, int):
        fares.append(quote("MaxMilhas", "cash", rt, urls[0], "ida e volta · total exibido"))
    if isinstance(outward, int) and isinstance(back, int):
        fares.append(quote("MaxMilhas", "cash", outward + back, urls[1],
                           "dois pedidos · totais exibidos",))
    if fares:
        return [min(fares, key=lambda fare: fare["cash"])], "Cotado"
    return [], "A MaxMilhas não mostrou o total para seis."


async def latam(browser):
    page = await browser.new_page(locale="pt-BR")
    try:
        await page.goto(LATAM, wait_until="domcontentloaded")
        result = page.get_by_role("button", name=re.compile(r"Hora de saída.*Preço de um adulto"))
        await result.first.wait_for(timeout=35000)
        async def cheapest():
            await result.first.wait_for(timeout=35000)
            eligible = await result.evaluate_all(r"""nodes => nodes.map((n,i) => {
              const t=n.getAttribute('aria-label') || n.textContent;
              const m=t.match(/a partir de ([\d,]+) Reais brasileiros/i);
              return m && !t.includes('troca de aeroporto') ? [i,Number(m[1].replace(',','.'))] : null;
            }).filter(Boolean)""")
            if not eligible:
                raise ValueError("Tarifa LATAM indisponível")
            await result.nth(min(eligible, key=lambda row: row[1])[0]).click()

        async def basic():
            await page.get_by_role("button", name=re.compile("Tarifa BASIC.*Escolher a tarifa BASIC", re.I)).first.click(timeout=15000)
            confirm = page.get_by_test_id("current-brand-button")
            option = page.get_by_role("button", name=re.compile("^Continuar e passar"))
            try:
                await confirm.click(timeout=4000)
            except Exception:
                if await option.is_visible():
                    await option.click(timeout=4000)
                    await confirm.click(timeout=5000)

        await cheapest()
        await basic()
        await page.get_by_role("heading", name=re.compile("Escolha um voo de volta")).wait_for(timeout=35000)
        await cheapest()
        await basic()
        subtotal = page.get_by_text("Subtotal", exact=True).last
        await subtotal.wait_for(timeout=25000)
        displayed = cents(await subtotal.locator("..").inner_text())
        return [quote("LATAM", "cash", displayed * 6, LATAM,
                      "Basic · preço exibido por pessoa; total estimado para seis",
                      confirmed=False)], "Preço por pessoa, sem total confirmado. Resgates não verificados."
    except Exception:
        return [], "O site LATAM não apresentou um resumo que pudesse ser verificado."
    finally:
        await page.close()


async def smiles_leg(browser, origin, destination, timestamp):
    url = (SMILES + f"?adults=5&children=1&infants=0&cabin=ALL&tripType=2&segments=1"
           f"&departureDate={timestamp}&originAirport={origin}&destinationAirport={destination}"
           "&searchType=congenere&isFlexibleDateChecked=false&novo-resultado-voos=true")
    url += "&isElegible=false&returnDate="
    page = await browser.new_page(locale="pt-BR")
    indicative = {}
    try:
        await page.goto(url, wait_until="domcontentloaded")
        await page.get_by_role("button", name="Selecionar tarifa", exact=True).first.click(timeout=65000)
        options = await page.get_by_role("checkbox", name=re.compile(r"^\d[\d.]* milhas")).all()
        for option in options:
            label = await option.evaluate("""element => element.getAttribute("aria-label") ||
                element.closest("label")?.innerText || element.parentElement.innerText""")
            amount = re.search(r"([0-9.]+)\s+milhas", label, re.I)
            if amount:
                mode = "mixed" if "R$" in label else "miles"
                indicative[mode] = (cents(label) if mode == "mixed" else 0,
                                    int(amount[1].replace(".", "")))
        combinations = page.get_by_role("button", name="Combinar", exact=True)
        if await combinations.count() < 2:
            return indicative, None, url
        await combinations.nth(1).click(timeout=10000)
        await page.get_by_role("button", name="Confirmar", exact=True).click(timeout=10000)
        await page.get_by_role("button", name="Confirmar seleção", exact=True).click(timeout=12000)
        await page.get_by_role("heading", name="Resumo do pedido", exact=True).wait_for(timeout=30000)
        taxes = page.get_by_text("Dinheiro", exact=True).last
        await taxes.click(timeout=8000)
        total = page.get_by_role("heading", name="Total", exact=True).last
        value = await total.locator("..").inner_text()
        miles = re.search(r"([0-9.]+)\s+milhas", value, re.I)
        if not miles:
            return indicative, None, url
        return indicative, (cents(value), int(miles[1].replace(".", ""))), url
    except Exception:
        return indicative, None, url
    finally:
        await page.close()


async def smiles(browser):
    ida, volta = await asyncio.gather(
        smiles_leg(browser, "CNF", "SCL", "1815706800000"),
        smiles_leg(browser, "SCL", "CNF", "1816570800000"),
    )
    public_ida, confirmed_ida, url = ida
    public_volta, confirmed_volta, _ = volta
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
    return [], "A Smiles não apresentou preços verificáveis para ambos os trechos."


async def outside_google():
    from playwright.async_api import async_playwright
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            return await asyncio.gather(maxmilhas(browser), smiles(browser), latam(browser),
                                        return_exceptions=True)
        finally:
            await browser.close()


def read_history():
    return [json.loads(l) for l in HISTORY.read_text().splitlines()] if HISTORY.exists() else []


def render(runs):
    template = Path("dashboard.html").read_text(encoding="utf-8")
    data = json.dumps({"runs": runs}, ensure_ascii=False).replace("<", "\\u003c")
    Path("index.html").write_text(template.replace('{"runs":[]}', data, 1), encoding="utf-8")


async def main(render_only=False):
    runs = read_history()
    now = datetime.now(NOW)
    today = now.date().isoformat()
    if not render_only and today < OUTBOUND:
        google_result, website_results = await asyncio.gather(google(), outside_google(), return_exceptions=True)
        if isinstance(website_results, Exception):
            website_results = [website_results] * 3
        status, offers = {}, []
        previous = next((r for r in runs if r["date"] == today), None)
        for source, result in zip(SOURCES, [google_result, *website_results], strict=True):
            fresh, message = result if not isinstance(result, Exception) else ([], "Falha de consulta.")
            if previous and not fresh:
                saved = [q for q in previous["offers"] if q["source"] == source]
                offers.extend(saved)
            offers.extend(fresh)
            status[source] = message
            print(f"{source}: {message}")
        runs = [r for r in runs if r["date"] != today]
        runs.append(dict(date=today, time=now.isoformat(timespec="minutes"), status=status, offers=offers))
        temp = HISTORY.with_suffix(".tmp")
        temp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in runs), encoding="utf-8")
        temp.replace(HISTORY)
    render(runs)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--render-only", action="store_true")
    asyncio.run(main(cli.parse_args().render_only))
