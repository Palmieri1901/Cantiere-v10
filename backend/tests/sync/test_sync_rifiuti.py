"""Prova rifiuti lato server: file arrivato rovinato (422) e documento non applicabile (errori per singolo elemento)."""
import hashlib
import os
import subprocess
import time

import httpx
from bson import json_util
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
c = MongoClient(os.environ["MONGO_URL"])
c.drop_database("synctest_8003")
p = subprocess.Popen(["python3", "-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", "8003"], cwd="/app/backend",
                     env={**os.environ, "DB_NAME": "synctest_8003"}, stdout=open("/tmp/sync_8003.log", "a"), stderr=subprocess.STDOUT)
B = "http://127.0.0.1:8003/api"
for _ in range(60):
    try:
        t = httpx.post(f"{B}/auth/login", json={"password": "admin"}).json()["token"]
        break
    except Exception:
        time.sleep(0.5)
tk = httpx.post(f"{B}/sync/genera-token", headers={"Authorization": f"Bearer {t}"}).json()["token"]
h = {"X-Sync-Token": tk}
data = b"%PDF-1.4 prova"
info = {"filename": "x.pdf", "metadata": {}, "_sync_ts": time.time(), "length": len(data), "sha256": hashlib.sha256(b"altro").hexdigest()}
r = httpx.put(f"{B}/sync/file", params={"coll": "share_pdf.files", "doc_id": "6b2680e4fa93470efc02aa11"}, content=data, headers={**h, "X-Sync-File": json_util.dumps(info)})
print("PASS" if r.status_code == 422 else "FAIL", "file con impronta diversa rifiutato:", r.status_code, r.json().get("detail"))
print("PASS" if c["synctest_8003"]["share_pdf.files"].count_documents({}) == 0 else "FAIL", "nessun file rovinato salvato")
chg = [{"coll": "clienti", "doc_id": "c-buono", "op": "upsert", "ts": time.time(), "doc": {"id": "c-buono", "cognome": "TEST_Buono"}},
       {"coll": "share_pdf.files", "doc_id": "non-un-objectid", "op": "delete", "ts": time.time()},
       {"coll": "clienti", "doc_id": "c-buono2", "op": "upsert", "ts": time.time(), "doc": {"id": "c-buono2", "cognome": "TEST_Buono2"}}]
r = httpx.post(f"{B}/sync/apply", content=json_util.dumps({"changes": chg}), headers={**h, "Content-Type": "application/json"}).json()
print("PASS" if r["applicate"] == 2 and len(r["errori"]) == 1 else "FAIL", "documento non applicabile segnalato, gli altri salvati:", r)
p.kill()
time.sleep(1)
c.drop_database("synctest_8003")
