"""Validate public Muse fare data and merge it into the rendered dashboard."""
from datetime import datetime, timedelta
import json
import re
from pathlib import Path
import sys
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

HISTORY = Path("muse-historico.jsonl")
TZ = ZoneInfo("America/Sao_Paulo")
HOSTS = {
    "Google Voos": "google.com", "MaxMilhas": "maxmilhas.com.br",
    "Smiles": "smiles.com.br", "LATAM": "latamairlines.com",
    "Expedia": "expedia.com.br", "KAYAK": "kayak.com.br",
    "Vai de Promo": "vaidepromo.com.br", "Skyscanner": "skyscanner.com.br",
}
STATUS = {"unavailable": "Sem preço verificável", "login": "Login necessário",
          "verification": "Verificação humana", "quoted": "Cotado"}
TAXES = {"included": "taxas incluídas", "estimated": "taxas estimadas incluídas",
         "excluded": "antes das taxas", "unknown": "taxas não informadas"}


def read():
    return [json.loads(line) for line in HISTORY.read_text().splitlines()] if HISTORY.exists() else []


def time_key(row):
    return row["date"], row.get("slot", "06")


def combine(base, muse):
    turns = {time_key(row): row for row in base}
    for row in muse:
        key = time_key(row)
        other = turns.get(key, {})
        offers = {(q["source"], q["mode"]): q for q in other.get("offers", [])}
        for offer in row["offers"]:
            identity = offer["source"], offer["mode"]
            old = offers.get(identity)
            if not old or (offer["confirmed"], row["time"]) >= (old["confirmed"], other.get("time", "")):
                offers[identity] = offer
        status = {**other.get("status", {})}
        for source, message in row["status"].items():
            if not any(q["source"] == source for q in other.get("offers", [])):
                status[source] = message
        turns[key] = {**row, "time": max(row["time"], other.get("time", "")),
                      "status": status, "offers": list(offers.values())}
    return [turns[key] for key in sorted(turns)]


def public_url(value, source):
    url = urlsplit(value)
    domain = HOSTS[source]
    if (url.scheme != "https" or url.netloc not in (domain, "www." + domain)
            or len(url.path) > 900 or len(value) > 1800):
        raise ValueError("link inválido")
    # Parâmetros públicos de busca por fonte. Sem isto, Google (tfs), Expedia
    # (leg1/leg2/passengers) e LATAM (origin/destination/datas) perdiam a busca
    # e o painel publicava URLs genéricas que não abriam a oferta/busca.
    # Parâmetros de sessão (ex. journeyContinuationId) continuam fora.
    allowed = {"adultsv2", "childrenv2", "cabinclass", "rtn", "p", "originAirport",
               "destinationAirport", "departureDate", "returnDate", "adults", "children",
               "infants", "cabin", "tripType", "searchType", "novo-resultado-voos", "sort",
               "tfs", "hl", "curr",
               "d1", "d2", "leg1", "leg2", "mode", "options", "passengers", "trip",
               "sortOrder", "sortType",
               "origin", "destination", "outbound", "inbound", "adt", "chd", "inf",
               "redemption"}
    allowed.update({"Skyscanner": {"sortby"}, "Google Voos": {"gl"}}.get(source, set()))
    params = [(key, value) for key, value in parse_qsl(url.query)
              if key in allowed
              and re.fullmatch(r"[\w .,:;|()\[\]/+\-]{1,600}", value, re.UNICODE)]
    return urlunsplit((url.scheme, url.netloc, url.path, urlencode(params), ""))


def normalize(data, now):
    when = datetime.fromisoformat(data["time"])
    if when.tzinfo is None:
        raise ValueError("fuso obrigatório")
    when = when.astimezone(TZ)
    if (when.date().isoformat() != data["date"] or data["date"] >= "2027-07-16"
            or not now - timedelta(hours=12) <= when <= now + timedelta(minutes=5)
            or data["slot"] != f"{when.hour // 6 * 6:02d}"):
        raise ValueError("data ou turno inválido")
    if data["trip"] != {"origin": "CNF", "destination": "SCL", "outbound": "2027-07-16",
                        "inbound": "2027-07-26", "passengers": 6, "currency": "BRL"}:
        raise ValueError("viagem inválida")
    if data["status"].keys() != HOSTS.keys() or len(data["offers"]) > len(HOSTS) * 3:
        raise ValueError("fontes inválidas")
    offers = {}
    for q in data["offers"]:
        source, mode = q["source"], q["mode"]
        key = source, mode
        cash, miles = q["cash"], q["miles"]
        if (source not in HOSTS or mode not in ("cash", "miles", "mixed") or key in offers
                or type(q["confirmed"]) is not bool
                or type(cash) is not int or type(miles) is not int
                or not 0 <= cash <= 100_000_000 or not 0 <= miles <= 100_000_000
                or (mode == "cash" and (not cash or miles))
                or (mode in ("miles", "mixed") and not miles)
                or (mode == "mixed" and not cash) or data["status"][source] != "quoted"):
            raise ValueError("oferta inválida")
        kind = {"offer": "oferta", "search": "link da busca"}[q["link_type"]]
        detail = "Muse · " + TAXES[q["taxes"]] + " · " + kind
        if not q["confirmed"]:
            detail += " · estimativa para seis"
        offers[key] = dict(source=source, mode=mode, cash=cash, miles=miles,
                           confirmed=q["confirmed"], detail=detail, url=public_url(q["url"], source))
    if {source for source, status in data["status"].items() if status == "quoted"} != {key[0] for key in offers}:
        raise ValueError("status inconsistente")
    return dict(date=data["date"], slot=data["slot"], time=when.isoformat(timespec="minutes"),
                status={source: "Muse · " + STATUS[value] for source, value in data["status"].items()},
                offers=list(offers.values()))


def main():
    try:
        text = sys.stdin.read(20001)
        if len(text) > 20000:
            raise ValueError("dados muito grandes")
        record = normalize(json.loads(text), datetime.now(TZ))
        rows = {time_key(row): row for row in read()}
        prior = rows.get(time_key(record))
        if prior and prior["time"] > record["time"]:
            raise ValueError("registro mais antigo")
        rows[time_key(record)] = record
        temp = HISTORY.with_suffix(".tmp")
        temp.write_text("".join(json.dumps(rows[key], ensure_ascii=False) + "\n"
                                for key in sorted(rows)), encoding="utf-8")
        temp.replace(HISTORY)
    except (ValueError, KeyError, TypeError, AttributeError):
        sys.exit("Cotação Muse rejeitada: verifique esquema, fontes, links, data e turno.")
    print(f"Cotação Muse aceita: {record['date']} / {record['slot']}, {len(record['offers'])} ofertas.")


if __name__ == "__main__":
    main()
