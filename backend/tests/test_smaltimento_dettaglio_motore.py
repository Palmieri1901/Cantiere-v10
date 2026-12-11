# Feature: "Smaltimento rifiuti" (tariffa fissa per barca + switch cliente) and engine maintenance breakdown (PDF + FIC proforma rows)
import asyncio
import csv
import io
import os
import sys

import pytest
import requests
from pymongo import MongoClient

from tests.conftest import _login_session

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
SMALT = 25.0
TEST_YEAR, TEST_YEAR_DUP = 2093, 2094


@pytest.fixture(scope="module")
def s():
    return _login_session()


@pytest.fixture(scope="module")
def created_ids():
    return []


@pytest.fixture(scope="module", autouse=True)
def setup_cleanup(created_ids):
    sess = _login_session()
    orig = sess.get(f"{API}/tariffe").json().get("costo_smaltimento_rifiuti", 0)
    r = sess.put(f"{API}/tariffe", json={"costo_smaltimento_rifiuti": SMALT})
    assert r.status_code == 200
    yield
    sess = _login_session()
    mc = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
    db = mc[os.environ.get("DB_NAME", "test_database")]
    # clienti duplicated into TEST_YEAR_DUP
    for d in db.clienti.find({"anno": TEST_YEAR_DUP, "cognome": {"$regex": "^Test_|^TEST_"}}, {"id": 1}):
        created_ids.append(d["id"])
    for cid in created_ids:
        rr = sess.delete(f"{API}/clienti/{cid}")
        assert rr.status_code in (200, 404)
    if created_ids:
        db["_cestino"].delete_many({"coll": "clienti", "doc.id": {"$in": created_ids}})
    sess.put(f"{API}/tariffe", json={"costo_smaltimento_rifiuti": 0})


def _payload(**kw):
    p = {"nome": "TEST_Smalt", "cognome": "TEST_Rifiuti", "tipo_barca": "Gommone",
         "lunghezza": 6.0, "tipo_sosta": "dentro", "potenza_motore": 100,
         "tipo_motore": "fuoribordo", "anno": TEST_YEAR}
    p.update(kw)
    return p


def _pdf_text(content):
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(content)).pages)


def _create(s, created_ids, **kw):
    r = s.post(f"{API}/clienti", json=_payload(**kw))
    assert r.status_code == 200, r.text
    c = r.json()
    created_ids.append(c["id"])
    return c


# Tariffe
def test_tariffa_smaltimento_persist(s):
    g = s.get(f"{API}/tariffe").json()
    assert g["costo_smaltimento_rifiuti"] == SMALT


# calcola-costi
def test_calcola_smaltimento_on_off(s):
    p = {"lunghezza": 6, "tipo_sosta": "dentro", "potenza_motore": 100}
    on = s.get(f"{API}/calcola-costi", params=p).json()
    off = s.get(f"{API}/calcola-costi", params={**p, "smaltimento_attivo": "false"}).json()
    assert on["costo_smaltimento"] == SMALT
    assert off["costo_smaltimento"] == 0


# Cliente CRUD
def test_cliente_smaltimento_default_and_toggle(s, created_ids):
    c = _create(s, created_ids)
    assert c["smaltimento_attivo"] is True and c["costo_smaltimento"] == SMALT
    g = s.get(f"{API}/clienti/{c['id']}").json()
    assert g["costo_smaltimento"] == SMALT
    r = s.put(f"{API}/clienti/{c['id']}", json=_payload(smaltimento_attivo=False))
    assert r.status_code == 200
    g = s.get(f"{API}/clienti/{c['id']}").json()
    assert g["smaltimento_attivo"] is False and g["costo_smaltimento"] == 0
    # PUT without field keeps it off
    r = s.put(f"{API}/clienti/{c['id']}", json=_payload())
    g = s.get(f"{API}/clienti/{c['id']}").json()
    assert g["smaltimento_attivo"] is False and g["costo_smaltimento"] == 0


def test_cliente_override_manual(s, created_ids):
    c = _create(s, created_ids, override_costi=True, costo_smaltimento=40.0)
    g = s.get(f"{API}/clienti/{c['id']}").json()
    assert g["costo_smaltimento"] == 40.0


# Report / pagamenti / export
def test_report_and_export(s, created_ids):
    c = _create(s, created_ids)
    rep = s.get(f"{API}/report/incassi", params={"anno": TEST_YEAR}).json()
    cat = rep["categorie"]
    assert "smaltimento_rifiuti" in cat
    assert cat["smaltimento_rifiuti"] >= SMALT
    assert round(sum(cat.values()), 2) == rep["totale"]
    pag = s.get(f"{API}/report/pagamenti", params={"anno": TEST_YEAR}).json()
    rows = pag if isinstance(pag, list) else pag.get("clienti") or pag.get("righe") or []
    row = next(x for x in rows if x.get("id") == c["id"] or x.get("cliente_id") == c["id"])
    g = s.get(f"{API}/clienti/{c['id']}").json()
    keys = ["costo_sosta", "costo_movimentazione", "costo_taccaggio", "costo_copertura", "costo_alaggio", "costo_varo",
            "costo_antivegetativa", "costo_scafo_sporco", "costo_lavaggio_inizio", "costo_lavaggio_fine", "costo_smaltimento",
            "costo_manutenzione_motore"]
    exp = round(sum(float(g.get(k) or 0) for k in keys), 2)
    tot = row.get("totale") or row.get("totale_dovuto")
    assert round(float(tot), 2) == exp
    x = s.get(f"{API}/export/clienti.xlsx", params={"anno": TEST_YEAR})
    assert x.status_code == 200
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(x.content))
    hdrs = [str(cell.value) for ws in wb.worksheets for row_ in ws.iter_rows(max_row=3) for cell in row_ if cell.value]
    assert any("Smaltimento rifiuti" in h for h in hdrs), hdrs[:40]
    cs = s.get(f"{API}/export/clienti.csv", params={"anno": TEST_YEAR})
    assert cs.status_code == 200
    # CSV export uses raw field names for every column
    assert "costo_smaltimento" in cs.text.splitlines()[0]


# PDF preventivo
def test_pdf_preventivo_smaltimento_and_motor_detail(s, created_ids):
    c = _create(s, created_ids, secondo_motore=True, potenza_motore_2=150, numero_candele=4, numero_candele_2=6)
    r = s.get(f"{API}/clienti/{c['id']}/preventivo.pdf")
    assert r.status_code == 200
    txt = _pdf_text(r.content)
    assert "Smaltimento rifiuti" in txt
    assert "DETTAGLIO MANUTENZIONE MOTORE" in txt.upper()
    for v in ("Manodopera motore", "Girante", "Olio motore", "Filtro olio", "Candele"):
        assert v in txt, v
    assert "2° Motore" in txt


# Proforma rows (in-process, no FIC call)
def _run_righe(cids):
    sys.path.insert(0, "/app/backend")
    from routers import fatturazione
    from database import db as adb

    async def go():
        out = {}
        for cid in cids:
            doc = await adb.clienti.find_one({"id": cid}, {"_id": 0})
            out[cid] = (doc, await fatturazione._righe_cliente(doc))
        return out
    return asyncio.run(go())


def test_proforma_rows(s, created_ids):
    one = _create(s, created_ids, numero_candele=4, numero_termostati=1)
    two = _create(s, created_ids, secondo_motore=True, potenza_motore_2=150, numero_candele_2=6)
    ovr = _create(s, created_ids, secondo_motore=True, potenza_motore_2=150, override_costi=True, costo_manutenzione_motore=900.0)
    ovr1 = _create(s, created_ids, override_costi=True, costo_manutenzione_motore=300.0)
    p1off = _create(s, created_ids, primo_motore_attivo=False, secondo_motore=True, potenza_motore_2=150)
    res = _run_righe([one["id"], two["id"], ovr["id"], ovr1["id"], p1off["id"]])
    for cid, (doc, righe) in res.items():
        names = [r["name"] for r in righe]
        assert "Manutenzione motore" not in names, names
        mot = [r for r in righe if "Motore" in r["name"] and " · " in r["name"]]
        assert mot, names
        tot = round(sum(r["qty"] * r["net_price"] for r in mot), 2)
        assert abs(tot - float(doc["costo_manutenzione_motore"])) < 0.02, (cid, tot, doc["costo_manutenzione_motore"], names)
        assert any(n.startswith(f"Sosta annualità {TEST_YEAR - 1}/{TEST_YEAR}") for n in names), names
        assert "Smaltimento rifiuti" in names
    # first motor disabled must not list first-motor parts
    doc, righe = res[p1off["id"]]
    names = [r["name"] for r in righe]
    assert not any(n.startswith("1° Motore") and "Girante" in n for n in names), names


# Regression: ricalcola + duplica on isolated years, legacy client without field
def test_ricalcola_and_duplica(s, created_ids):
    c = _create(s, created_ids)
    mc = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
    db = mc[os.environ.get("DB_NAME", "test_database")]
    db.clienti.update_one({"id": c["id"]}, {"$unset": {"smaltimento_attivo": "", "costo_smaltimento": ""}})
    r = s.post(f"{API}/tariffe/ricalcola", params={"anno": TEST_YEAR})
    assert r.status_code == 200, r.text
    g = s.get(f"{API}/clienti/{c['id']}").json()
    assert g["costo_smaltimento"] == SMALT
    r = s.post(f"{API}/anni/apri", json={"anno": TEST_YEAR_DUP, "duplica_da": TEST_YEAR})
    assert r.status_code == 200, r.text
    assert r.json()["duplicati"] >= 1
    dup = list(db.clienti.find({"anno": TEST_YEAR_DUP}, {"_id": 0, "id": 1, "costo_smaltimento": 1, "smaltimento_attivo": 1}))
    for d in dup:
        created_ids.append(d["id"])
    assert any(d.get("costo_smaltimento") == SMALT for d in dup)
