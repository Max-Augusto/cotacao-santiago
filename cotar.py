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
SOURCE = "Google Voos / SerpApi"
OUTBOUND = "2027-07-16"
RETURN = "2027-07-26"


def request_json(url):
    request = Request(url)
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
        print("[diagnostico] fonte=Google Voos variante=trechos-separados "
              "etapa=consultar-ida-e-volta resultado=inicio", flush=True)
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
        print("[diagnostico] fonte=Google Voos variante=trechos-separados "
              "etapa=consultar-ida-e-volta resultado=ok", flush=True)
    except (RuntimeError, KeyError) as error:
        print("[diagnostico] fonte=Google Voos variante=trechos-separados "
              f"etapa=consultar-ida-e-volta resultado=falha erro={type(error).__name__}",
              flush=True)
        warnings.append("Não consegui cotar os dois trechos separados.")

    try:
        print("[diagnostico] fonte=Google Voos variante=ida-e-volta "
              "etapa=consultar-ida resultado=inicio", flush=True)
        choices = search("CNF", "SCL", OUTBOUND, round_trip=True)
        ida = next(item for item in choices if item.get("departure_token"))
        returns = search("CNF", "SCL", OUTBOUND, round_trip=True,
                         departure_token=ida["departure_token"])
        if not returns:
            raise RuntimeError("Sem volta combinável.")
        volta = returns[0]
        print("[diagnostico] fonte=Google Voos variante=ida-e-volta "
              "etapa=consultar-volta resultado=ok", flush=True)
        quotes.append({
            "modalidade": "ida e volta em um pedido",
            "centavos": volta["price"] * 100,
            "ida": leg(ida),
            "volta": leg(volta),
        })
    except (RuntimeError, KeyError, StopIteration) as error:
        print("[diagnostico] fonte=Google Voos variante=ida-e-volta "
              f"etapa=consultar-ida-ou-volta resultado=falha erro={type(error).__name__}",
              flush=True)
        warnings.append("Não consegui cotar ida e volta no mesmo pedido.")
    return quotes, warnings


def brl(cents):
    return "R$ " + f"{cents / 100:,.2f}".translate(str.maketrans(".,", ",."))


def difference(current, previous):
    delta = current - previous
    if not delta:
        return "estável"
    return ("subiu " if delta > 0 else "caiu ") + brl(abs(delta))


def main():
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()
    if today >= OUTBOUND:
        print("Data de ida alcançada. Nenhuma cotação foi executada.")
        return 0
    if not os.environ.get("SERPAPI_KEY"):
        print("Configure o segredo SERPAPI_KEY no GitHub Actions.")
        return 1

    history = [json.loads(line) for line in HISTORY.read_text().splitlines()] if HISTORY.exists() else []
    if any(row["data"] == today and row["cotacoes"] and not row["observacoes"] for row in history):
        print("Já existe uma cotação completa registrada hoje.")
        return 0
    quotes, warnings = fetch_quotes()
    previous = next((row for row in history if row["data"] == today), None)
    if previous and previous["cotacoes"] and not quotes:
        print("A repetição falhou. A cotação parcial de hoje foi preservada.")
        return 0
    history = [row for row in history if row["data"] != today]
    history.append({"data": today, "fonte": SOURCE, "cotacoes": quotes, "observacoes": warnings})
    temporary = HISTORY.with_suffix(".tmp")
    temporary.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in history) + "\n",
                         encoding="utf-8")
    temporary.replace(HISTORY)
    print(f"{len(quotes)} modalidade(s) cotada(s) para o painel.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
