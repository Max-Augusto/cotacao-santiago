"""Validate public Muse fare data and merge it into the rendered dashboard.

Auditoria 17/12/2026 (backend):
- Histórico é append por execução: coleta do mesmo date+slot NÃO sobrescreve
  a anterior. Cada registro ganha ``execution_id`` e cada oferta
  ``quoted_at`` (= time do registro). Retry idêntico (mesmo time + mesmas
  ofertas) é ignorado para não duplicar.
- Ingestão valida nomes de exibição exatos das 8 fontes (slug é rejeitado
  com mensagem indicando o nome esperado), coerência status×oferta e
  cash>0 em mode=cash. Slot incoerente com a hora é corrigido a partir da
  hora (blocos de 6h: 00/06/12/18) e a correção fica registrada.
- Outlier: oferta cash confirmada que salte >25% vs. a última oferta
  confirmada da mesma fonte+modalidade entra em quarentena
  (confirmed=False + detail explicando), sem rejeitar a coleta inteira.
- combine() não redata oferta antiga com horário novo: cada oferta carrega
  seu quoted_at, o status exibido é o da coleta mais recente (parcial
  pré-fusão preservado) e estimativa (confirmed=False) nunca substitui nem
  vira menor preço (ver menor_preco_confirmado).
"""
from datetime import datetime, timedelta
import json
import os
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
# Slugs/apelidos comuns -> nome de exibição exato exigido na ingestão.
# (A execução #72 falhou porque a coleta veio com slugs.)
SLUGS = {
    "google": "Google Voos", "google-voos": "Google Voos",
    "google_voos": "Google Voos", "google voos": "Google Voos",
    "maxmilhas": "MaxMilhas", "max-milhas": "MaxMilhas",
    "smiles": "Smiles", "latam": "LATAM",
    "expedia": "Expedia", "kayak": "KAYAK",
    "vaidepromo": "Vai de Promo", "vai-de-promo": "Vai de Promo",
    "vai de promo": "Vai de Promo", "skyscanner": "Skyscanner",
}
STATUS = {"unavailable": "Sem preço verificável", "login": "Login necessário",
          "verification": "Verificação humana", "quoted": "Cotado"}
TAXES = {"included": "taxas incluídas", "estimated": "taxas estimadas incluídas",
         "excluded": "antes das taxas", "unknown": "taxas não informadas"}
OUTLIER_THRESHOLD = 0.25


def read():
    return [json.loads(line) for line in HISTORY.read_text().splitlines()] if HISTORY.exists() else []


def time_key(row):
    return row["date"], row.get("slot", "06")


def slot_for_hour(hour):
    """Turno (rótulo) a partir da hora: blocos de 6h -> 00/06/12/18."""
    return f"{hour // 6 * 6:02d}"


def check_source_name(name):
    """Exige o nome de exibição exato; slug gera erro dizendo o esperado."""
    if name in HOSTS:
        return name
    expected = SLUGS.get(str(name).strip().lower())
    valid = ", ".join(HOSTS)
    if expected:
        raise ValueError(
            f"fonte inválida: {name!r} é slug/apelido; use o nome de exibição "
            f"exato {expected!r}. Fontes válidas: {valid}.")
    raise ValueError(
        f"fonte inválida: {name!r}; use um dos nomes de exibição exatos: {valid}.")


def menor_preco_confirmado(offers):
    """Menor preço em dinheiro só entre ofertas cash CONFIRMADAS.

    Estimativa/quarentena (confirmed=False) nunca vira menor preço, mesmo
    sendo o menor valor da lista (caso LATAM R$ 9.657,42 em 17/12 18:17).
    Retorna a oferta ou None.
    """
    confirmed = [q for q in offers
                 if q.get("mode") == "cash" and q.get("confirmed") and q.get("cash")]
    return min(confirmed, key=lambda q: q["cash"]) if confirmed else None


def _offer_quoted_at(offer, run):
    return offer.get("quoted_at") or run.get("time", "")


def combine(base, muse):
    """Funde coletas do mesmo date+slot para exibição, sem redatar.

    - Cada oferta mantém quoted_at da sua coleta de origem (registros
      antigos sem quoted_at herdam o time do próprio registro, nunca o da
      coleta mais nova).
    - status/partial são os da coleta MAIS RECENTE do turno (parcial
      pré-fusão): fonte que não cotou na última coleta não aparece como
      cotada só porque uma coleta anterior do turno tinha oferta dela.
    - Por fonte+modalidade vale a oferta mais recente; se a mais recente é
      estimativa e existe confirmada anterior, as duas ficam (estimativa
      não apaga nem substitui a confirmada, e menor_preco_confirmado a
      ignora).
    - ``executions`` lista time/execution_id de cada coleta fundida, para o
      painel mostrar que houve mais de uma execução no turno.
    """
    groups = {}
    for row in [*base, *muse]:
        groups.setdefault(time_key(row), []).append(row)
    combined = []
    for key in sorted(groups):
        rows = sorted(groups[key], key=lambda r: r.get("time", ""))
        latest = rows[-1]
        # Mais recente por (fonte, modalidade, confirmed): assim estimativa
        # nova coexiste com confirmada antiga em vez de substituí-la.
        best = {}
        for row in rows:
            for offer in row.get("offers", []):
                stamped = {**offer, "quoted_at": _offer_quoted_at(offer, row)}
                identity = (offer["source"], offer["mode"], bool(offer.get("confirmed")))
                old = best.get(identity)
                if not old or stamped["quoted_at"] >= old["quoted_at"]:
                    best[identity] = stamped
        # Se há confirmada e estimativa da MESMA coleta mais recente, ambas
        # são daquela coleta; se a estimativa é antiga e já há confirmada
        # mais nova da mesma fonte+modalidade, a estimativa velha sai.
        offers = []
        for (source, mode, confirmed), offer in best.items():
            if not confirmed:
                newer_confirmed = best.get((source, mode, True))
                if newer_confirmed and newer_confirmed["quoted_at"] > offer["quoted_at"]:
                    continue
            offers.append(offer)
        offers.sort(key=lambda q: (q["source"], q["mode"], not q.get("confirmed")))
        status = dict(latest.get("status", {}))
        quoted_sources = {s for s, m in status.items() if "Cotado" in str(m)}
        merged = {**latest,
                  "time": latest.get("time", ""),
                  "status": status,
                  "partial": len(quoted_sources) < len(HOSTS),
                  "executions": [{"time": r.get("time", ""),
                                  "execution_id": r.get("execution_id")}
                                 for r in rows],
                  "offers": offers}
        combined.append(merged)
    return combined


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


def _last_confirmed_cash(history, source, mode):
    """Última oferta confirmada (cash>0) da fonte+modalidade no histórico."""
    best = None
    for row in history or []:
        for offer in row.get("offers", []):
            if (offer.get("source") == source and offer.get("mode") == mode
                    and offer.get("confirmed") and offer.get("cash")):
                quoted_at = _offer_quoted_at(offer, row)
                if best is None or quoted_at >= best[0]:
                    best = (quoted_at, offer["cash"])
    return best[1] if best else None


def _brl(cents):
    return "R$ " + f"{cents / 100:,.2f}".translate(str.maketrans(".,", ",."))


def normalize(data, now, history=None, execution_id=None):
    when = datetime.fromisoformat(data["time"])
    if when.tzinfo is None:
        raise ValueError("fuso obrigatório")
    when = when.astimezone(TZ)
    if (when.date().isoformat() != data["date"] or data["date"] >= "2027-07-16"
            or not now - timedelta(hours=12) <= when <= now + timedelta(minutes=5)):
        raise ValueError("data ou horário inválido")
    # Slot incoerente com a hora: corrigir a partir da hora em vez de
    # rejeitar (caso 17/12: coleta das 06:30 rotulada slot 00), registrando
    # a correção no próprio registro.
    slot = slot_for_hour(when.hour)
    slot_corrected_from = data.get("slot") if data.get("slot") != slot else None
    if data["trip"] != {"origin": "CNF", "destination": "SCL", "outbound": "2027-07-16",
                        "inbound": "2027-07-26", "passengers": 6, "currency": "BRL"}:
        raise ValueError("viagem inválida")
    # Nomes exatos das 8 fontes em status e nas ofertas (slug -> erro claro).
    for name in data["status"]:
        check_source_name(name)
    if data["status"].keys() != HOSTS.keys() or len(data["offers"]) > len(HOSTS) * 3:
        raise ValueError(
            "fontes inválidas: status precisa ter exatamente as 8 fontes "
            f"({', '.join(HOSTS)}).")
    for source, value in data["status"].items():
        if value not in STATUS:
            raise ValueError(
                f"status inválido para {source}: {value!r}; "
                f"use um de: {', '.join(STATUS)}.")
    quoted_at = when.isoformat(timespec="minutes")
    offers = {}
    for q in data["offers"]:
        source = check_source_name(q["source"])
        mode = q["mode"]
        key = source, mode
        cash, miles = q["cash"], q["miles"]
        if mode not in ("cash", "miles", "mixed") or key in offers:
            raise ValueError(f"oferta inválida ou duplicada: {source} / {mode}.")
        if type(q["confirmed"]) is not bool or type(cash) is not int or type(miles) is not int:
            raise ValueError(f"oferta inválida: {source} / {mode} (tipos).")
        if not 0 <= cash <= 100_000_000 or not 0 <= miles <= 100_000_000:
            raise ValueError(f"oferta inválida: {source} / {mode} (valores fora da faixa).")
        if mode == "cash" and cash == 0:
            raise ValueError(
                f"oferta inválida: {source} / cash com cash=0; "
                "preço em dinheiro precisa ser maior que zero.")
        if ((mode == "cash" and miles)
                or (mode in ("miles", "mixed") and not miles)
                or (mode == "mixed" and not cash)):
            raise ValueError(f"oferta inválida: {source} / {mode} (cash/miles incoerentes).")
        if data["status"][source] != "quoted":
            raise ValueError(
                f"status incoerente: {source} tem oferta mas status é "
                f"{data['status'][source]!r}, não 'quoted'.")
        kind = {"offer": "oferta", "search": "link da busca"}[q["link_type"]]
        detail = "Muse · " + TAXES[q["taxes"]] + " · " + kind
        confirmed = q["confirmed"]
        if not confirmed:
            detail += " · estimativa para seis"
        elif mode == "cash":
            # Quarentena de outlier: salto >25% vs. última confirmada da
            # mesma fonte+modalidade não rejeita a coleta; a oferta entra
            # como estimativa até ser reconferida numa próxima coleta.
            previous = _last_confirmed_cash(history, source, mode)
            if previous and abs(cash - previous) / previous > OUTLIER_THRESHOLD:
                variation = (cash - previous) / previous * 100
                confirmed = False
                detail += (f" · quarentena: variação de {variation:+.1f}% vs. última "
                           f"confirmada ({_brl(previous)}); aguardando reconferência")
        offers[key] = dict(source=source, mode=mode, cash=cash, miles=miles,
                           confirmed=confirmed, detail=detail,
                           url=public_url(q["url"], source), quoted_at=quoted_at)
    if {source for source, status in data["status"].items() if status == "quoted"} != {key[0] for key in offers}:
        raise ValueError(
            "status incoerente: fonte com status 'quoted' precisa ter oferta, "
            "e fonte com oferta precisa estar 'quoted'.")
    record = dict(date=data["date"], slot=slot, time=quoted_at,
                  execution_id=(execution_id or os.environ.get("GITHUB_RUN_ID")
                                or f"manual-{when:%Y%m%d%H%M}"),
                  status={source: "Muse · " + STATUS[value]
                          for source, value in data["status"].items()},
                  offers=list(offers.values()))
    if slot_corrected_from is not None:
        record["slot_corrected_from"] = slot_corrected_from
    return record


def _offers_fingerprint(row):
    return sorted((q.get("source"), q.get("mode"), q.get("cash"), q.get("miles"),
                   bool(q.get("confirmed")), q.get("url"))
                  for q in row.get("offers", []))


def is_exact_duplicate(record, rows):
    """Retry idêntico: mesmo time e mesmas ofertas já estão no histórico."""
    return any(row.get("time") == record["time"]
               and _offers_fingerprint(row) == _offers_fingerprint(record)
               for row in rows)


def append_record(record, rows):
    """Append por execução (nunca sobrescreve date+slot).

    Retorna (rows, appended). Duplicata exata não entra de novo.
    """
    if is_exact_duplicate(record, rows):
        return rows, False
    rows = [*rows, record]
    rows.sort(key=lambda r: (r.get("time", ""), str(r.get("execution_id", ""))))
    return rows, True


def main():
    try:
        text = sys.stdin.read(20001)
        if len(text) > 20000:
            raise ValueError("dados muito grandes")
        rows = read()
        record = normalize(json.loads(text), datetime.now(TZ), history=rows)
        rows, appended = append_record(record, rows)
        if appended:
            temp = HISTORY.with_suffix(".tmp")
            temp.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n"
                                    for row in rows), encoding="utf-8")
            temp.replace(HISTORY)
    except ValueError as error:
        # Mensagens de validação são nossas e seguras de mostrar (ex.: slug
        # com o nome esperado) — sem isso a falha vira genérica (#72).
        sys.exit(f"Cotação Muse rejeitada: {error}")
    except (KeyError, TypeError, AttributeError):
        sys.exit("Cotação Muse rejeitada: verifique esquema, fontes, links, data e turno.")
    if not appended:
        print(f"Cotação Muse duplicada idêntica ({record['time']}); histórico inalterado.")
        return
    extra = (f" Slot corrigido de {record['slot_corrected_from']} para {record['slot']}."
             if "slot_corrected_from" in record else "")
    print(f"Cotação Muse aceita: {record['date']} / {record['slot']}, "
          f"{len(record['offers'])} ofertas, execução {record['execution_id']}.{extra}")


if __name__ == "__main__":
    main()
