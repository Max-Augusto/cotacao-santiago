"""Testes de regressão da auditoria de 17/12/2026 (só stdlib).

Rodar na raiz do repo:  python3 test_regressao.py
Casos reais: 00h só-Google 06:30 com slot incoerente; 12:05+16:52 e
18:03+18:17 no mesmo turno; LATAM estimativa R$ 9.657,42; slug rejeitado
(execução #72); outlier em quarentena; cash=0; retry idêntico.
"""
import os
import sys
import types
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
import importar_muse as im

TZ = ZoneInfo("America/Sao_Paulo")
URLS = {name: f"https://www.{host}/busca" for name, host in im.HOSTS.items()}
URLS["Google Voos"] = "https://www.google.com/travel/flights"


def payload(time, slot, offers):
    """offers: lista de (fonte, mode, cash, miles, confirmed)."""
    status = {name: "unavailable" for name in im.HOSTS}
    for source, *_ in offers:
        status[source] = "quoted"
    return {
        "date": time[:10], "slot": slot, "time": time,
        "trip": {"origin": "CNF", "destination": "SCL", "outbound": "2027-07-16",
                 "inbound": "2027-07-26", "passengers": 6, "currency": "BRL"},
        "status": status,
        "offers": [dict(source=s, mode=m, cash=c, miles=mi, confirmed=conf,
                        taxes="included", link_type="search", url=URLS[s])
                   for s, m, c, mi, conf in offers],
    }


def norm(data, now, history=None, execution_id=None):
    return im.normalize(data, datetime.fromisoformat(now), history=history,
                        execution_id=execution_id)


def full_offers(google_cash=1_647_100):
    return [("Google Voos", "cash", google_cash, 0, True),
            ("MaxMilhas", "cash", 1_642_845, 0, True),
            ("Smiles", "miles", 167_220, 1_008_000, True),
            ("LATAM", "cash", 1_700_000, 0, True),
            ("Expedia", "cash", 1_805_100, 0, True),
            ("KAYAK", "cash", 1_501_200, 0, True),
            ("Vai de Promo", "cash", 1_983_460, 0, True),
            ("Skyscanner", "cash", 1_487_500, 0, True)]


def test_slot_incoerente_corrigido_e_parcial():
    # 17/12: coleta das 06:30 só com Google, rotulada slot "00".
    rec = norm(payload("2026-12-17T06:30-03:00", "00",
                       [("Google Voos", "cash", 1_714_900, 0, True)]),
               "2026-12-17T06:35-03:00", execution_id="teste-0630")
    assert rec["slot"] == "06", rec["slot"]
    assert rec["slot_corrected_from"] == "00"
    assert rec["execution_id"] == "teste-0630"
    assert rec["offers"][0]["quoted_at"] == "2026-12-17T06:30-03:00"
    # Não funde com o turno 00:01 nem redata as ofertas dele para 06:30.
    turno00 = norm(payload("2026-12-17T00:01-03:00", "00", full_offers()),
                   "2026-12-17T00:05-03:00")
    combined = im.combine([], [turno00, rec])
    assert [(r["slot"], r["time"]) for r in combined] == [
        ("00", "2026-12-17T00:01-03:00"), ("06", "2026-12-17T06:30-03:00")]
    assert all(q["quoted_at"] == "2026-12-17T00:01-03:00"
               for q in combined[0]["offers"])
    assert combined[1]["partial"] is True
    assert combined[1]["status"]["LATAM"] == "Muse · Sem preço verificável"


def test_mesmo_turno_append_preserva_ambas():
    # 17/12 turno 12: 12:05 apagada pela 16:52; turno 18: 18:03 (#67) e 18:17 (#68).
    rows = []
    for time, exec_id in [("2026-12-17T12:05-03:00", "exec-1205"),
                          ("2026-12-17T16:52-03:00", "exec-1652"),
                          ("2026-12-17T18:03-03:00", "67"),
                          ("2026-12-17T18:17-03:00", "68")]:
        slot = im.slot_for_hour(int(time[11:13]))
        rec = norm(payload(time, slot, full_offers()), time, history=rows,
                   execution_id=exec_id)
        rows, appended = im.append_record(rec, rows)
        assert appended, time
    assert [r["time"][11:16] for r in rows] == ["12:05", "16:52", "18:03", "18:17"]
    assert [r["execution_id"] for r in rows] == ["exec-1205", "exec-1652", "67", "68"]
    # Retry idêntico da 16:52 não duplica.
    retry = norm(payload("2026-12-17T16:52-03:00", "12", full_offers()),
                 "2026-12-17T16:52-03:00", execution_id="exec-1652")
    rows2, appended = im.append_record(retry, rows)
    assert not appended and len(rows2) == 4
    # A apresentação deve preservar as duas execuções do turno 12.
    turno12 = [r for r in im.combine([], rows) if r["slot"] == "12"]
    assert [r["execution_id"] for r in turno12] == ["exec-1205", "exec-1652"]


def test_latam_estimativa_nao_vira_menor_preco():
    # 17/12 18:17: LATAM cash R$ 9.657,42 confirmed=false.
    offers = [o if o[0] != "LATAM" else ("LATAM", "cash", 965_742, 0, False)
              for o in full_offers()]
    rec = norm(payload("2026-12-17T18:17-03:00", "18", offers),
               "2026-12-17T18:20-03:00")
    menor = im.menor_preco_confirmado(rec["offers"])
    assert menor["source"] == "Skyscanner" and menor["cash"] == 1_487_500, menor
    # Estimativa nova não apaga confirmada anterior da mesma fonte+modalidade.
    antes = norm(payload("2026-12-17T18:03-03:00", "18", full_offers()),
                 "2026-12-17T18:05-03:00")
    combined = im.combine([], [antes, rec])
    all_offers = [q for r in combined for q in r["offers"]]
    latam = [q for q in all_offers if q["source"] == "LATAM"]
    assert {(q["cash"], q["confirmed"]) for q in latam} == {
        (1_700_000, True), (965_742, False)}
    assert im.menor_preco_confirmado(all_offers)["source"] == "Skyscanner"


def test_slug_rejeitado_com_mensagem():
    # Execução #72: coleta com slugs em vez dos nomes de exibição.
    data = payload("2026-12-18T06:30-03:00", "06",
                   [("Google Voos", "cash", 1_700_000, 0, True)])
    data["status"] = {("google" if k == "Google Voos" else k): v
                      for k, v in data["status"].items()}
    try:
        norm(data, "2026-12-18T06:35-03:00")
    except ValueError as error:
        assert "'Google Voos'" in str(error) and "google" in str(error), error
    else:
        raise AssertionError("slug em status deveria ser rejeitado")
    data2 = payload("2026-12-18T06:30-03:00", "06",
                    [("Google Voos", "cash", 1_700_000, 0, True)])
    data2["offers"][0]["source"] = "vaidepromo"
    try:
        norm(data2, "2026-12-18T06:35-03:00")
    except ValueError as error:
        assert "'Vai de Promo'" in str(error), error
    else:
        raise AssertionError("slug em oferta deveria ser rejeitado")


def test_outlier_quarentena_sem_rejeitar_coleta():
    # Google 18:17 R$ 19.012 vs. última confirmada ~R$ 14.478 (+31%).
    history = [norm(payload("2026-12-17T12:05-03:00", "12",
                            full_offers(google_cash=1_447_800)),
                    "2026-12-17T12:10-03:00")]
    rec = norm(payload("2026-12-17T18:17-03:00", "18",
                       full_offers(google_cash=1_901_200)),
               "2026-12-17T18:20-03:00", history=history)
    google = [q for q in rec["offers"] if q["source"] == "Google Voos"][0]
    assert google["confirmed"] is False and "quarentena" in google["detail"], google
    others = [q for q in rec["offers"] if q["source"] == "Skyscanner"][0]
    assert others["confirmed"] is True  # coleta inteira não é rejeitada
    # Variação dentro de 25% continua confirmada.
    ok = norm(payload("2026-12-17T18:17-03:00", "18",
                      full_offers(google_cash=1_600_000)),
              "2026-12-17T18:20-03:00", history=history)
    assert [q for q in ok["offers"] if q["source"] == "Google Voos"][0]["confirmed"]


def test_cash_zero_e_status_incoerente():
    for data, trecho in [
        (payload("2026-12-18T06:30-03:00", "06",
                 [("KAYAK", "cash", 0, 0, True)]), "cash=0"),
    ]:
        try:
            norm(data, "2026-12-18T06:35-03:00")
        except ValueError as error:
            assert trecho in str(error), error
        else:
            raise AssertionError("cash=0 em mode cash deveria ser rejeitado")
    data = payload("2026-12-18T06:30-03:00", "06",
                   [("KAYAK", "cash", 1_500_000, 0, True)])
    data["status"]["Expedia"] = "quoted"  # quoted sem oferta
    try:
        norm(data, "2026-12-18T06:35-03:00")
    except ValueError as error:
        assert "incoerente" in str(error), error
    else:
        raise AssertionError("status quoted sem oferta deveria ser rejeitado")


def test_combine_parcial_pre_fusao_e_sem_redatar():
    # Turno 00: coleta completa 00:01 + parcial 00:07 só Google.
    completa = norm(payload("2026-12-18T00:01-03:00", "00", full_offers()),
                    "2026-12-18T00:05-03:00")
    parcial = norm(payload("2026-12-18T00:07-03:00", "00",
                           [("Google Voos", "cash", 1_703_400, 0, True)]),
                   "2026-12-18T00:10-03:00")
    combined = im.combine([completa], [parcial])
    assert len(combined) == 2
    run = combined[1]
    assert run["partial"] is True
    assert run["status"]["LATAM"] == "Muse · Sem preço verificável"
    by_source = {q["source"]: q for q in run["offers"]}
    assert by_source["Google Voos"]["quoted_at"] == "2026-12-18T00:07-03:00"
    # Oferta antiga mantém o horário dela, não o da coleta nova.
    assert "LATAM" not in by_source
    assert next(q for q in combined[0]["offers"] if q["source"] == "LATAM")["quoted_at"] == "2026-12-18T00:01-03:00"


def test_execution_id_do_ambiente():
    os.environ["GITHUB_RUN_ID"] = "72"
    try:
        rec = norm(payload("2026-12-18T06:30-03:00", "06",
                           [("KAYAK", "cash", 1_500_000, 0, True)]),
                   "2026-12-18T06:35-03:00")
    finally:
        del os.environ["GITHUB_RUN_ID"]
    assert rec["execution_id"] == "72"


def test_atualizar_painel_e_workflow():
    # atualizar_painel importa cotar (existe na raiz do repo); stub mínimo
    # só para importar o módulo fora do repo completo.
    if "cotar" not in sys.modules:
        try:
            import cotar  # noqa: F401
        except ImportError:
            stub = types.ModuleType("cotar")
            stub.fetch_quotes = lambda: ([], [])
            sys.modules["cotar"] = stub
    import atualizar_painel as ap
    offers = [dict(source="LATAM", mode="cash", cash=965_742, confirmed=False),
              dict(source="Skyscanner", mode="cash", cash=1_487_500, confirmed=True)]
    assert ap.menor_preco_confirmado(offers)["source"] == "Skyscanner"
    source = (Path(__file__).parent / "atualizar_painel.py").read_text()
    assert "is_exact_duplicate" in source and "quoted_at" in source
    assert 'r["date"] == today and r.get("slot"' not in source  # sem sobrescrever turno
    workflow = Path(__file__).parent / ".github" / "workflows" / "cotacao.yml"
    if workflow.exists():  # no repo o caminho é o mesmo
        text = workflow.read_text()
        assert "python3 publicar_historico.py" in text
        helper = (workflow.parents[2] / "publicar_historico.py").read_text()
        assert "for attempt in range(1, 5)" in helper
        assert "merge_pending(pending)" in helper


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in sorted(globals().items())
             if name.startswith("test_") and callable(fn)]
    failures = 0
    for name, fn in tests:
        try:
            fn()
        except Exception as error:  # noqa: BLE001 - relatório simples
            failures += 1
            print(f"FALHOU {name}: {type(error).__name__}: {error}")
        else:
            print(f"ok     {name}")
    print(f"\n{len(tests) - failures}/{len(tests)} testes passaram.")
    sys.exit(1 if failures else 0)
