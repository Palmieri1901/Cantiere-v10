"""Test automatici sincronizzazione (solo DB di prova synctest_*). PC=8002 (sync manuale), SERVER=8003."""
import hashlib
import os
import signal
import subprocess
import sys
import time

import gridfs
import httpx
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
c = MongoClient(os.environ["MONGO_URL"])
PC, SRV = c["synctest_8002"], c["synctest_8003"]
CH = 261120
ESITI = []


def ok(nome, cond, extra=""):
    ESITI.append((nome, bool(cond)))
    print(("PASS " if cond else "FAIL ") + nome + (f"  [{extra}]" if extra else ""), flush=True)


def avvia(porta, intervallo):
    env = {**os.environ, "DB_NAME": f"synctest_{porta}", "SYNC_INTERVAL": str(intervallo)}
    subprocess.Popen(["python3", "-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", str(porta)], cwd="/app/backend", env=env,
                     stdout=open(f"/tmp/sync_{porta}.log", "a"), stderr=subprocess.STDOUT)
    for _ in range(60):
        try:
            if httpx.post(f"http://127.0.0.1:{porta}/api/auth/login", json={"password": "admin"}).status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(0.5)
    raise SystemExit(f"{porta} non parte")


def ferma(porta):
    for p in subprocess.run(["pgrep", "-f", f"port {porta}"], capture_output=True, text=True).stdout.split():
        os.kill(int(p), signal.SIGKILL)
    time.sleep(1)


def tok(porta):
    return {"Authorization": "Bearer " + httpx.post(f"http://127.0.0.1:{porta}/api/auth/login", json={"password": "admin"}).json()["token"]}


def ora():
    return httpx.post("http://127.0.0.1:8002/api/sync/ora", headers=tok(8002), timeout=300).json()


def stato():
    return httpx.get("http://127.0.0.1:8002/api/sync/stato", headers=tok(8002)).json()


def impronte(d, b):
    fs = gridfs.GridFSBucket(d, b)
    out = {}
    for f in d[f"{b}.files"].find():
        try:
            out[str(f["_id"])] = (f["filename"], f["length"], hashlib.sha256(fs.open_download_stream(f["_id"]).read()).hexdigest())
        except Exception:
            out[str(f["_id"])] = "ROVINATO"
    return out


def cliente(porta, cognome):
    r = httpx.post(f"http://127.0.0.1:{porta}/api/clienti", headers=tok(porta), json={"nome": "TEST", "cognome": cognome, "anno": 2026, "tipo_barca": "gommone", "tipo_sosta": "dentro", "lunghezza": 6})
    return r.json()["id"]


def memo(porta, cid, testo):
    httpx.patch(f"http://127.0.0.1:{porta}/api/clienti/{cid}/memo", headers=tok(porta), json={"memo": testo})


def memo_db(d, cid):
    return (d.clienti.find_one({"id": cid}) or {}).get("memo")


def pdf(porta, nome, kb):
    data = b"%PDF-1.4\n" + os.urandom(kb * 1024)
    r = httpx.post(f"http://127.0.0.1:{porta}/api/condividi/pdf", headers=tok(porta), files={"file": (nome, data, "application/pdf")}, data={"filename": nome})
    tk = r.json()["token"]
    d = PC if porta == 8002 else SRV
    return d.share_pdf.find_one({"token": tk})["file_id"], hashlib.sha256(data).hexdigest()


def main():
    ferma(8002), ferma(8003)
    for d in ("synctest_8002", "synctest_8003"):
        c.drop_database(d)
    # PC: 19 file validi (397 pezzi) + 3 PDF condivisi validi + 2 file condivisi SENZA pezzo #0 (come su geb-desktop)
    fs = gridfs.GridFSBucket(PC, "gommoni_omologazioni")
    for i in range(19):
        fs.upload_from_stream(f"omologazione_{i}.pdf", os.urandom(CH * ((21 if i < 18 else 19) - 1) + 1000 + i), metadata={"modello_id": f"m{i}"})
    fs2 = gridfs.GridFSBucket(PC, "share_pdf")
    rovinati = []
    for i in range(5):
        fid = fs2.upload_from_stream(f"condiviso_{i}.pdf", os.urandom(CH * (2 if i < 2 else 0) + 700), metadata={"mime": "application/pdf"})
        PC.share_pdf.insert_one({"token": f"tok{i}xxxxxxxxxxxxxx", "file_id": str(fid), "filename": f"condiviso_{i}.pdf"})
        if i < 2:
            PC["share_pdf.chunks"].delete_one({"files_id": fid, "n": 0})  # simula il danno (solo DB di prova)
            rovinati.append(str(fid))
    avvia(8003, 5), avvia(8002, 3600)
    tsrv = tok(8003)
    token = httpx.post("http://127.0.0.1:8003/api/sync/genera-token", headers=tsrv).json()["token"]
    httpx.put("http://127.0.0.1:8002/api/sync/config", headers=tok(8002), json={"token": token, "peer": "http://127.0.0.1:8003"})

    print("\n== 1) primo allineamento PC -> server con 2 file rovinati")
    s = ora()
    ok("ciclo completato senza interruzione", s["esito"] in ("ok", "avvisi") and not s["ultimo_errore"], f"esito={s['esito']} errore={s['ultimo_errore'][:80]}")
    ok("ultima sync riuscita aggiornata", s["ultimo_ok"])
    a, b = impronte(PC, "gommoni_omologazioni"), impronte(SRV, "gommoni_omologazioni")
    ok("19 file omologazione identici sul server (sha256)", len(a) == 19 and a == b, f"server {len(b)}")
    ok("397 pezzi sul server", SRV["gommoni_omologazioni.chunks"].count_documents({}) == 397)
    a, b = impronte(PC, "share_pdf"), impronte(SRV, "share_pdf")
    ok("3 PDF condivisi validi sul server, i 2 rovinati no", len(b) == 3 and all(a[k] == b[k] for k in b) and not set(rovinati) & set(b))
    ok("5 documenti share_pdf sul server", SRV.share_pdf.count_documents({}) == 5)
    ok("i 2 file rovinati restano intatti sul PC", all(PC["share_pdf.files"].count_documents({"_id": __import__("bson").ObjectId(r)}) == 1 for r in rovinati))
    st = stato()
    ok("stato: 2 elementi illeggibili elencati con motivo", st["problemi_totale"] == 2 and all(p["illeggibile"] and "mancano" in p["motivo"] for p in st["problemi"]), str([p["motivo"] for p in st["problemi"]]))
    ok("allineamento iniziale segnato completo", PC["_sync_state"].find_one({"id": "peer"}).get("specchio_v4"))

    print("\n== 2) giro successivo senza modifiche")
    s = ora()
    print("   ultime voci locali:", [(e["coll"], e["doc_id"][:20], e.get("inviato")) for e in PC["_sync_log"].find({"origin": {"$ne": "sync"}}).sort("seq", -1).limit(3)])
    ok("contatori a zero e esito avvisi", s["inviati"] == 0 and s["ricevuti"] == 0 and s["esito"] == "avvisi", f"{s['inviati']}/{s['ricevuti']} {s['esito']}")

    print("\n== 3) server -> PC: cliente, PDF valido e un file rovinato sul server")
    ferma(8002)
    cid = cliente(8003, "TEST_DalServer")
    fid_ok, h_ok = pdf(8003, "valido_server.pdf", 400)
    fid_bad, _ = pdf(8003, "rovinato_server.pdf", 300)
    SRV["share_pdf.chunks"].delete_one({"files_id": __import__("bson").ObjectId(fid_bad), "n": 0})
    avvia(8002, 3600)
    s = ora()
    ok("cliente dal server arrivato", PC.clienti.count_documents({"id": cid}) == 1)
    ok("PDF valido dal server identico sul PC", impronte(PC, "share_pdf").get(fid_ok, ("",))[-1] == h_ok)
    ok("file rovinato sul server segnalato, non blocca", any(p["doc_id"] == fid_bad and p["direzione"] == "ricezione" for p in stato()["problemi"]) and s["esito"] == "avvisi", s["esito"])

    print("\n== 4) PC -> server: nuovo PDF e modifica")
    fid_pc, h_pc = pdf(8002, "nuovo_pc.pdf", 600)
    memo(8002, cid, "dal PC")
    s = ora()
    ok("nuovo PDF del PC identico sul server", impronte(SRV, "share_pdf").get(fid_pc, ("",))[-1] == h_pc)
    ok("modifica del PC sul server", memo_db(SRV, cid) == "dal PC")
    print("   in coda:", [(e["coll"], e["doc_id"][:24], e["op"]) for e in PC["_sync_log"].find({"origin": {"$ne": "sync"}, "inviato": {"$ne": True}})], stato()["problemi"][:1])
    st = stato()
    print("   in coda dopo:", [(e["coll"], e["doc_id"][:24], e["op"], e.get("origin")) for e in PC["_sync_log"].find({"origin": {"$ne": "sync"}, "inviato": {"$ne": True}})])
    ok("contatori reali (inviati>=2, 0 in attesa)", s["inviati"] >= 2 and st["in_attesa_di_invio"] == 0, f"inviati={s['inviati']} attesa={st['in_attesa_di_invio']} esito={s['esito']} ok={s['ultimo_ok']}")

    print("\n== 5) conflitti: vince l'ultima modifica")
    memo(8002, cid, "PC prima"); time.sleep(1.2); memo(8003, cid, "SERVER dopo")
    ora()
    ok("modifica pi\u00f9 recente (server) vince su entrambi", memo_db(PC, cid) == memo_db(SRV, cid) == "SERVER dopo", f"{memo_db(PC, cid)} / {memo_db(SRV, cid)}")
    memo(8003, cid, "SERVER prima"); time.sleep(1.2); memo(8002, cid, "PC dopo")
    ora()
    ok("modifica pi\u00f9 recente (PC) vince su entrambi", memo_db(PC, cid) == memo_db(SRV, cid) == "PC dopo", f"{memo_db(PC, cid)} / {memo_db(SRV, cid)}")

    print("\n== 6) interruzione durante il trasferimento e ripresa")
    big = []
    for i in range(6):
        big.append(pdf(8002, f"grande_{i}.pdf", 6000))
    ok_prima = stato()["ultimo_ok"]
    base = SRV["share_pdf.files"].count_documents({})
    subprocess.Popen(["python3", "-c", f"""import time,subprocess,os
from pymongo import MongoClient
d=MongoClient({os.environ['MONGO_URL']!r})['synctest_8003']
while d['share_pdf.files'].count_documents({{}}) < {base}+2: time.sleep(0.002)
[os.kill(int(p),9) for p in subprocess.run(['pgrep','-f','port 8003'],capture_output=True,text=True).stdout.split()]
print('   server interrotto con', d['share_pdf.files'].count_documents({{}})-{base}, 'file grandi arrivati su 6', flush=True)"""])
    s = ora()
    ok("interruzione: esito errore, ultima sync riuscita invariata", s["esito"] == "errore" and s["ultimo_ok"] == ok_prima, f"{s['esito']} {s['ultimo_errore'][:60]}")
    ok("elementi rimasti in coda", stato()["in_attesa_di_invio"] > 0, str(stato()["in_attesa_di_invio"]))
    avvia(8003, 5)
    s = ora()
    srv = impronte(SRV, "share_pdf")
    ok("ripresa: tutti i file grandi arrivati identici", all(srv.get(f, ("",))[-1] == h for f, h in big), s["esito"])
    st = stato()
    ok("ripresa: 0 in attesa, ultima sync aggiornata", st["in_attesa_di_invio"] == 0 and s["ultimo_ok"] != ok_prima, f"attesa={st['in_attesa_di_invio']} ok={s['ultimo_ok']} prima={ok_prima} esito={s['esito']} err={s['ultimo_errore'][:80]}")
    orfani = sum(len(set(x["files_id"] for x in d[f"{b}.chunks"].find()) - set(f["_id"] for f in d[f"{b}.files"].find())) for d in (SRV,) for b in ("share_pdf", "gommoni_omologazioni"))
    ok("nessun pezzo orfano sul server", orfani == 0, str(orfani))

    print("\n== 7) eliminazioni")
    httpx.delete(f"http://127.0.0.1:8003/api/clienti/{cid}", headers=tok(8003))
    ora()
    ok("cliente eliminato sul server eliminato anche sul PC (nel cestino)", PC.clienti.count_documents({"id": cid}) == 0 and PC["_cestino"].count_documents({}) >= 1)

    print("\n== 8) ripristino del file rovinato sul PC (ricaricato) -> parte da solo")
    print(f"\nRISULTATO: {sum(e for _, e in ESITI)}/{len(ESITI)} superati")
    ferma(8002), ferma(8003)
    for d in ("synctest_8002", "synctest_8003"):
        c.drop_database(d)


if __name__ == "__main__":
    sys.exit(main())
