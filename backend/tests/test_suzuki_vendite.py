# Suzuki vendite motori: CRUD, validazioni, riepilogo per anno/mese, PDF report, cestino
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api/suzuki/vendite"
SUF = uuid.uuid4().hex[:6].upper()


@pytest.fixture(scope="module")
def s():
    ss = requests.Session()
    r = ss.post(f"{BASE_URL}/api/auth/login", json={"password": "admin"}, timeout=15)
    if r.status_code != 200:
        pytest.skip("login failed")
    return ss


@pytest.fixture(scope="module")
def created(s):
    ids = []
    yield ids
    for i in ids:
        r = s.delete(f"{API}/{i}")
        b = r.headers.get("X-Cestino")
        if b:
            # delete cestino batch via pymongo-less: leave id list for manual cleanup
            pass


def body(**kw):
    b = {"data": "2026-03-15", "modello": "TEST_Suzuki DF2.5", "matricola": f"test_m{SUF}a", "prezzo_pubblico": 990,
         "prezzo_vendita": 620, "costo": 624.84, "contributo": 150, "note": "TEST_"}
    b.update(kw)
    return b


class TestVendite:
    def test_unauth(self):
        assert requests.get(f"{API}?anno=2026").status_code == 401

    def test_create_and_calc(self, s, created):
        r = s.post(API, json=body())
        assert r.status_code == 200, r.text
        d = r.json()
        created.append(d["id"])
        assert d["matricola"] == f"TEST_M{SUF}A"
        assert d["anno"] == 2026
        assert d["imponibile"] == round(620 / 1.22, 2)
        assert d["ricavo"] == round(round(620 / 1.22, 2) - 624.84 + 150, 2)
        assert "_id" not in d

    def test_duplicate_matricola(self, s):
        r = s.post(API, json=body(matricola=f" test_m{SUF}a "))
        assert r.status_code == 409
        assert "già registrata" in r.json()["detail"]

    def test_validation(self, s):
        assert s.post(API, json=body(matricola=f"TEST_Z{SUF}", prezzo_vendita=0)).status_code == 400
        assert s.post(API, json=body(matricola=f"TEST_Z{SUF}", data="xx")).status_code == 400
        assert s.post(API, json=body(matricola="  ")).status_code == 400
        assert s.post(API, json=body(matricola=f"TEST_Z{SUF}", modello=" ")).status_code == 400
        assert s.post(API, json=body(matricola=f"TEST_Z{SUF}", prezzo_vendita=-5)).status_code == 400

    def test_second_and_other_year(self, s, created):
        r = s.post(API, json=body(matricola=f"TEST_B{SUF}", data="2026-05-02", prezzo_vendita=5000, costo=3000, contributo=0))
        assert r.status_code == 200
        created.append(r.json()["id"])
        r = s.post(API, json=body(matricola=f"TEST_C{SUF}", data="2024-07-10", prezzo_vendita=1220, costo=500, contributo=0))
        assert r.status_code == 200
        created.append(r.json()["id"])
        assert r.json()["anno"] == 2024

    def test_list_riepilogo(self, s, created):
        d = s.get(API, params={"anno": 2026}).json()
        mine = [v for v in d["vendite"] if v["id"] in created]
        assert len(mine) == 2
        assert d["vendite"][0]["data"] >= d["vendite"][-1]["data"]
        rp = d["riepilogo"]
        assert rp["n"] == len(d["vendite"])
        assert rp["fatturato"] == round(sum(v["prezzo_vendita"] for v in d["vendite"]), 2)
        assert rp["ricavo"] == round(sum(v["ricavo"] for v in d["vendite"]), 2)
        assert rp["margine_perc"] == round(rp["ricavo"] / rp["imponibile"] * 100, 1)
        mesi = {m["mese"]: m for m in rp["mesi"]}
        assert 3 in mesi and 5 in mesi
        d24 = s.get(API, params={"anno": 2024}).json()
        assert any(v["id"] == created[2] for v in d24["vendite"])

    def test_anni(self, s):
        a = {x["anno"]: x["n"] for x in s.get(f"{API}/anni").json()}
        assert 2026 in a and 2024 in a

    def test_update(self, s, created):
        vid = created[1]
        r = s.put(f"{API}/{vid}", json=body(matricola=f"test_b{SUF}", data="2025-01-20", prezzo_vendita=6100, costo=3000, contributo=0))
        assert r.status_code == 200, r.text
        assert r.json()["anno"] == 2025 and r.json()["ricavo"] == 2000.0
        d = s.get(API, params={"anno": 2025}).json()
        assert any(v["id"] == vid for v in d["vendite"])
        # duplicate on update
        r = s.put(f"{API}/{vid}", json=body(matricola=f"TEST_M{SUF}A", prezzo_vendita=100))
        assert r.status_code == 409
        assert s.put(f"{API}/nonexist", json=body(matricola="TEST_NX")).status_code == 404

    def test_pdf(self, s):
        for anno in (2026, 2030):
            r = s.get(f"{API}/report.pdf", params={"anno": anno})
            assert r.status_code == 200
            assert r.headers["content-type"].startswith("application/pdf")
            assert r.content[:4] == b"%PDF"

    def test_delete_and_cestino(self, s, created):
        vid = created.pop(2)
        r = s.delete(f"{API}/{vid}")
        assert r.status_code == 200
        assert r.headers.get("X-Cestino")
        print("CESTINO_BATCH", r.headers.get("X-Cestino"))
        assert not any(v["id"] == vid for v in s.get(API, params={"anno": 2024}).json()["vendite"])
        assert s.delete(f"{API}/{vid}").status_code == 404
