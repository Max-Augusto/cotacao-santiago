"""Cotação diária em BRL. A API recebe 5 adultos e 1 criança."""
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

HISTORY = Path("historico.jsonl")
REFERENCE = 1_446_358  # MaxMilhas, Pix, duas compras, 14/12/2026, em centavos.
SOURCE = "Google Voos / SerpApi"
OUTBOUND = "2027-07-16"
RETURN = "2027-07-26"


def request_json(url, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    request = Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=60) as response:
            return json.load(response)
    except (URLError, TimeoutError, ValueError):
        raise RuntimeError("Falha na consulta ao serviço externo.") from None


def search(origin, destination, date, round_trip=False, departure_token=None):
    params = {
        "engine": "google_flights",
        "api_key": os.environ["SERPAPI_KEY"],
        "departure_id": origin,
        "arrival_id": destination,
        "outbound_date": date,
        "type": "1" if round_trip else "2",
        "adults": 5,
        "children": 1,
        "travel_class": 1,
        "currency": "BRL",
        "hl": "pt",
        "gl": "br",
        "sort_by": 2,
        "no_cache": "true",
    }
    if round_trip:
        params["return_date"] = RETURN
    if departure_token:
        params["departure_token"] = departure_token
    data = request_json("https://serpapi.com/search.json?" + urlencode(params))
    if data.get("error") and data.get("search_metadata", {}).get("status") != "Success":
        raise RuntimeError("A fonte retornou um erro ou não encontrou tarifas.")
    flights = data.get("best_flights", []) + data.get("other_flights", [])
    return sorted(
        (item for item in flights if isinstance(item.get("price"), int)
         and item["price"] > 0 and item.get("flights")),
        key=lambda item: item["price"],
    )


def leg(item):
    flights = item["flights"]
    return {
        "saida": flights[0]["departure_airport"]["time"],
        "chegada": flights[-1]["arrival_airport"]["time"],
        "voos": " / ".join(flight["flight_number"] for flight in flights),
        "paradas": len(flights) - 1,
    }


def fetch_quotes():
    quotes, warnings = [], []
    try:
        outgoing = search("CNF", "SCL", OUTBOUND)
        incoming = search("SCL", "CNF", RETURN)
        if not outgoing or not incoming:
            raise RuntimeError("Sem ida ou volta cotada.")
        ida, volta = outgoing[0], incoming[0]
        quotes.append({
            "modalidade": "trechos separados",
            "centavos": (ida["price"] + volta["price"]) * 100,
            "ida": leg(ida),
            "volta": leg(volta),
        })
    except (RuntimeError, KeyError):
        warnings.append("Não consegui cotar os dois trechos separados.")

    try:
        choices = search("CNF", "SCL", OUTBOUND, round_trip=True)
        ida = next(item for item in choices if item.get("departure_token"))
        returns = search("CNF", "SCL", OUTBOUND, round_trip=True,
                         departure_token=ida["departure_token"])
        if not returns:
            raise RuntimeError("Sem volta combinável.")
        volta = returns[0]
        quotes.append({
            "modalidade": "ida e volta em um pedido",
            "centavos": volta["price"] * 100,
            "ida": leg(ida),
            "volta": leg(volta),
        })
    except (RuntimeError, KeyError, StopIteration):
        warnings.append("Não consegui cotar ida e volta no mesmo pedido.")
    return quotes, warnings


def brl(cents):
    return "R$ " + f"{cents / 100:,.2f}".translate(str.maketrans(".,", ",."))


def difference(current, previous):
    delta = current - previous
    if not delta:
        return "estável"
    return ("subiu " if delta > 0 else "caiu ") + brl(abs(delta))


def report(today, quotes, warnings, previous):
    lines = [f"CNF ⇄ SCL | {today:%d/%m/%Y}", "16–26/07/2027 · 6 viajantes · " + SOURCE]
    for quote in sorted(quotes, key=lambda item: item["centavos"]):
        price = quote["centavos"]
        mode = quote["modalidade"]
        history = [q["centavos"] for day in previous for q in day["cotacoes"]
                   if day["fonte"] == SOURCE and q["modalidade"] == mode]
        lines.append(f"\n{mode.capitalize()} · {brl(price)} · média {brl(round(price / 6))}/pessoa")
        for direction in ("ida", "volta"):
            flight = quote[direction]
            lines.append(f"{direction.capitalize()} {flight['saida'][-5:]}–{flight['chegada'][-5:]} "
                         f"· {flight['voos']} · paradas: {flight['paradas']}")
        if history:
            lines.append(f"Desde a última cotação: {difference(price, history[-1])}.")
            low = min(history)
            if price < low:
                lines.append(f"Novo menor valor desta série: {brl(low - price)} abaixo do recorde.")
            else:
                lines.append(f"Menor valor desta série: {brl(low)}.")
        else:
            lines.append("Primeira cotação válida desta modalidade.")
    separate = next((q for q in quotes if q["modalidade"] == "trechos separados"), None)
    if separate:
        lines.append("\nReferência histórica MaxMilhas (Pix): " + brl(REFERENCE)
                     + ". A cotação de hoje " + difference(separate["centavos"], REFERENCE)
                     + " em relação a essa referência de outra fonte.")
    lines.extend(warnings)
    if not quotes:
        lines.append("Nenhuma tarifa nova verificada.")
    if warnings and previous:
        lines.append("Último dia com cotação válida: " + previous[-1]["data"] + ".")
    lines.append("\nPreço exibido pela fonte, sujeito à confirmação na compra. Bagagem não verificada.")
    return "\n".join(lines)


def main():
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    if today.isoformat() >= OUTBOUND:
        print("Data de ida alcançada. Nenhuma cotação foi executada.")
        return 0
    keys = ("SERPAPI_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
    if not all(os.environ.get(key) for key in keys):
        print("Configure os três segredos indicados no README.")
        return 1
    old = [json.loads(line) for line in HISTORY.read_text().splitlines()] if HISTORY.exists() else []
    if any(row["data"] == today.isoformat() for row in old):
        print("Já existe uma cotação registrada hoje.")
        return 0
    quotes, warnings = fetch_quotes()
    message = report(today, quotes, warnings, [row for row in old if row["cotacoes"]])
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    try:
        result = request_json("https://api.telegram.org/bot" + token + "/sendMessage", {
            "chat_id": os.environ["TELEGRAM_CHAT_ID"],
            "text": message,
        })
        if not result.get("ok"):
            raise RuntimeError("Mensagem recusada.")
    except RuntimeError:
        print("Falha no envio ao Telegram. Verifique os segredos e se iniciou a conversa com o bot.")
        return 1
    with HISTORY.open("a", encoding="utf-8") as file:
        file.write(json.dumps({"data": today.isoformat(), "fonte": SOURCE,
                              "cotacoes": quotes, "observacoes": warnings}, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
