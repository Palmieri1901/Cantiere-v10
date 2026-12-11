# Feature: "Fermo e lavaggio motore" (tariffe fuoribordo/entrobordo, x2 con 2 motori)
import io
import os
import pytest
import requests
from pymongo import MongoClient

from tests.conftest import _login_session

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
FB, EB = 70.0, 110.0
TEST_YEAR, TEST_YEAR_DUP = 2091, 2092


@pytest.fixture(scope="module")
def s():
    return _login_session()


@pytest.fixture(scope="module")
def created_ids():
    return []


@pytest.fixture(scope="module", autouse=True)
def cleanup(created_ids):
    yield
    sess = _login_session()
    for cid in created_ids:
        r = sess.delete(f"{API}/clienti/{cid}")
        assert r.status_code in (200, 404)
    # rimuovi le voci del cestino relative ai clienti creati dal test
    mc = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
    db = mc[os.environ.get("DB_NAME", "test_database")]
    if created_ids:
        db["_cestino"].delete_many({"coll": "clienti", "doc.id": {"$in": created_ids}})
    # ripristina tariffe
    sess.put(f"{API}/tariffe", json={"costo_fermo_lavaggio_fuoribordo": FB, "costo_fermo_lavaggio_entrobordo": EB})


def _payload(**kw):
    p = {"nome": "TEST_Fermo", "cognome": "TEST_Lavaggio", "tipo_barca": "Gommone",
         "lunghezza": 6.0, "tipo_sosta": "dentro", "potenza_motore": 100,
         "tipo_motore": "fuoribordo", "anno": TEST_YEAR}
    p.update(kw)
    return p


def _calc(s, **kw):
    params = {"lunghezza": 6, "tipo_sosta": "dentro", "potenza_motore": 100}
    params.update({k: (str(v).lower() if isinstance(v, bool) else v) for k, v in kw.items()})
    r = s.get(f"{API}/calcola-costi", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def _pdf_text(content):
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(content)).pages)


# Tariffe
class TestTariffe:
    def test_tariffe_fields_and_persistence(self, s):
        r = s.put(f"{API}/tariffe", json={"costo_fermo_lavaggio_fuoribordo": 71.5, "costo_fermo_lavaggio_entrobordo": 111.5})
        assert r.status_code == 200
        g = s.get(f"{API}/tariffe").json()
        assert g["costo_fermo_lavaggio_fuoribordo"] == 71.5
        assert g["costo_fermo_lavaggio_entrobordo"] == 111.5
        r = s.put(f"{API}/tariffe", json={"costo_fermo_lavaggio_fuoribordo": FB, "costo_fermo_lavaggio_entrobordo": EB})
        assert r.status_code == 200
        g = s.get(f"{API}/tariffe").json()
        assert g["costo_fermo_lavaggio_fuoribordo"] == FB and g["costo_fermo_lavaggio_entrobordo"] == EB

    def test_listino_pdf_section(self, s):
        r = s.get(f"{API}/tariffe/listino.pdf")
        assert r.status_code == 200
        txt = _pdf_text(r.content).upper()
        assert "FERMO E LAVAGGIO MOTORE" in txt


# calcola-costi
class TestCalcola:
    def test_off_no_change(self, s):
        off = _calc(s)
        off2 = _calc(s, fermo_lavaggio_attivo=False)
        assert "fermo_lavaggio" not in off["ricambi_dettaglio"]
        assert off["costo_manutenzione_motore"] == off2["costo_manutenzione_motore"]

    def test_one_fuoribordo(self, s):
        off = _calc(s)
        on = _calc(s, fermo_lavaggio_attivo=True)
        assert on["ricambi_dettaglio"]["fermo_lavaggio"] == FB
        assert round(on["costo_manutenzione_motore"] - off["costo_manutenzione_motore"], 2) == FB
        assert round(on["costo_ricambi_totale"] - off["costo_ricambi_totale"], 2) == FB

    def test_one_entrobordo(self, s):
        off = _calc(s, tipo_motore="entrobordo")
        on = _calc(s, tipo_motore="entrobordo", fermo_lavaggio_attivo=True)
        assert on["ricambi_dettaglio"]["fermo_lavaggio"] == EB
        assert round(on["costo_manutenzione_motore"] - off["costo_manutenzione_motore"], 2) == EB

    def test_two_fuoribordo(self, s):
        kw = dict(secondo_motore=True, potenza_motore_2=100)
        off = _calc(s, **kw)
        on = _calc(s, fermo_lavaggio_attivo=True, **kw)
        assert on["ricambi_dettaglio"]["fermo_lavaggio"] == FB
        assert on["ricambi_2_dettaglio"]["fermo_lavaggio"] == FB
        assert round(on["costo_manutenzione_motore"] - off["costo_manutenzione_motore"], 2) == 2 * FB

    def test_fuori_plus_entro(self, s):
        kw = dict(secondo_motore=True, potenza_motore_2=200, tipo_motore_2="entrobordo")
        off = _calc(s, **kw)
        on = _calc(s, fermo_lavaggio_attivo=True, **kw)
        assert on["ricambi_dettaglio"]["fermo_lavaggio"] == FB
        assert on["ricambi_2_dettaglio"]["fermo_lavaggio"] == EB
        assert round(on["costo_manutenzione_motore"] - off["costo_manutenzione_motore"], 2) == FB + EB

    def test_primo_off_secondo_on(self, s):
        on = _calc(s, fermo_lavaggio_attivo=True, primo_motore_attivo=False, secondo_motore=True,
                   potenza_motore_2=100, tipo_motore_2="entrobordo")
        assert "fermo_lavaggio" not in on["ricambi_dettaglio"]
        assert on["ricambi_2_dettaglio"]["fermo_lavaggio"] == EB


# Clienti CRUD + PDF
class TestCliente:
    def test_create_update_persist_pdf(self, s, created_ids):
        base = s.post(f"{API}/clienti", json=_payload())
        assert base.status_code == 200, base.text
        created_ids.append(base.json()["id"])
        r = s.post(f"{API}/clienti", json=_payload(fermo_lavaggio_attivo=True, secondo_motore=True,
                                                     potenza_motore_2=150, tipo_motore_2="entrobordo"))
        assert r.status_code == 200, r.text
        c = r.json()
        created_ids.append(c["id"])
        assert c["fermo_lavaggio_attivo"] is True
        g = s.get(f"{API}/clienti/{c['id']}").json()
        assert g["fermo_lavaggio_attivo"] is True
        exp = _calc(s, fermo_lavaggio_attivo=True, secondo_motore=True, potenza_motore_2=150, tipo_motore_2="entrobordo")
        assert g["costo_manutenzione_motore"] == exp["costo_manutenzione_motore"]
        assert base.json()["fermo_lavaggio_attivo"] is False

        # PDF preventivo
        for ep in ("preventivo.pdf", "preventivo-contratto.pdf"):
            p = s.get(f"{API}/clienti/{c['id']}/{ep}")
            assert p.status_code == 200, ep
            txt = _pdf_text(p.content)
            assert txt.count("Fermo e lavaggio motore") >= 2, f"{ep}: {txt[:3000]}"
            assert "70,00" in txt and "110,00" in txt

        # PUT without field keeps existing value
        upd = {k: v for k, v in g.items() if k not in ("id", "created_at", "updated_at")}
        upd.pop("fermo_lavaggio_attivo", None)
        r = s.put(f"{API}/clienti/{c['id']}", json=upd)
        assert r.status_code == 200
        assert s.get(f"{API}/clienti/{c['id']}").json()["fermo_lavaggio_attivo"] is True

        # PUT turning off -> costs reduced by FB+EB
        upd["fermo_lavaggio_attivo"] = False
        r = s.put(f"{API}/clienti/{c['id']}", json=upd)
        assert r.status_code == 200
        g2 = s.get(f"{API}/clienti/{c['id']}").json()
        assert g2["fermo_lavaggio_attivo"] is False
        assert round(g["costo_manutenzione_motore"] - g2["costo_manutenzione_motore"], 2) == FB + EB
        p = s.get(f"{API}/clienti/{c['id']}/preventivo.pdf")
        assert "Fermo e lavaggio motore" not in _pdf_text(p.content)

        # turn back on for ricalcola test
        upd["fermo_lavaggio_attivo"] = True
        assert s.put(f"{API}/clienti/{c['id']}", json=upd).status_code == 200

    def test_ricalcola_and_duplica_test_year(self, s, created_ids):
        assert s.get(f"{API}/clienti", params={"anno": TEST_YEAR_DUP}).json() == [], "test dup year not empty"
        test_clients = s.get(f"{API}/clienti", params={"anno": TEST_YEAR}).json()
        assert {c["id"] for c in test_clients} <= set(created_ids), "test year contains foreign clients"
        r = s.post(f"{API}/tariffe/ricalcola", params={"anno": TEST_YEAR})
        assert r.status_code == 200, r.text
        on = [c for c in s.get(f"{API}/clienti", params={"anno": TEST_YEAR}).json() if c["fermo_lavaggio_attivo"]][0]
        exp = _calc(s, fermo_lavaggio_attivo=True, secondo_motore=True, potenza_motore_2=150, tipo_motore_2="entrobordo")
        assert on["costo_manutenzione_motore"] == exp["costo_manutenzione_motore"]

        r = s.post(f"{API}/anni/apri", json={"anno": TEST_YEAR_DUP, "duplica_da": TEST_YEAR})
        assert r.status_code == 200, r.text
        dup = s.get(f"{API}/clienti", params={"anno": TEST_YEAR_DUP}).json()
        created_ids.extend(d["id"] for d in dup)
        assert r.json()["duplicati"] == 2 and len(dup) == 2
        d_on = [d for d in dup if d["fermo_lavaggio_attivo"]]
        assert len(d_on) == 1
        assert d_on[0]["costo_manutenzione_motore"] == exp["costo_manutenzione_motore"]


# Preventivo libero (POST /preventivo/pdf)
class TestPreventivoLibero:
    def test_preventivo_pdf_with_fermo(self, s):
        r = s.post(f"{API}/preventivo/pdf", json=_payload(fermo_lavaggio_attivo=True, tipo_motore="entrobordo"))
        assert r.status_code == 200, r.text[:500]
        txt = _pdf_text(r.content)
        assert "Fermo e lavaggio motore" in txt
