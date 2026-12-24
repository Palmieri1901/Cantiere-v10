"""Segnalazioni obsolete: file/documenti cancellati, file danneggiati poi eliminati o riparati, svuotamento del cestino.
Solo DB di prova synctest_8002 (PC) e synctest_8003 (server). Uso: python3 tests/sync/test_pulizia_problemi.py"""
import hashlib
import os
import sys
import time

import gridfs
import httpx
from bson import ObjectId

sys.path.insert(0, os.path.dirname(__file__))
from test_sync_completo import CH, ESITI, PC, SRV, avvia, c, cliente, ferma, impronte, ok, ora, pdf, stato, tok  # noqa: E402

U = {8002: "http://127.0.0.1:8002/api", 8003: "http://127.0.0.1:8003/api"}


def log(d, coll, did, op):
    """Come SyncBucket/sync_log: registra la modifica fatta dall'app (solo DB di prova)."""
    n = time.time()
    d["_sync_log"].update_one({"coll": coll, "doc_id": did}, {"$set": {"op": op, "ts": n, "seq": n, "origin": "local", "nodo": ""}, "$unset": {"inviato": ""}}, upsert=True)


def cancella_file(d, fid):
    gridfs.GridFSBucket(d, "share_pdf").delete(ObjectId(fid))
    log(d, "share_pdf.files", fid, "delete")


def rovina(d, fid):
    d["share_pdf.chunks"].delete_one({"files_id": ObjectId(fid), "n": 0})


def ripara(d, fid, data):
    fs = gridfs.GridFSBucket(d, "share_pdf")
    fs.delete(ObjectId(fid))
    fs.upload_from_stream_with_id(ObjectId(fid), "riparato.pdf", data)
    d["share_pdf.files"].update_one({"_id": ObjectId(fid)}, {"$set": {"_sync_ts": time.time()}})
    log(d, "share_pdf.files", fid, "upsert")


def problemi(d, did=None):
    return list(d["_sync_problemi"].find({"doc_id": did} if did else {}, {"_id": 0}))


def main():
    ferma(8002), ferma(8003)
    for n in ("synctest_8002", "synctest_8003"):
        c.drop_database(n)
    avvia(8003, 3600), avvia(8002, 3600)
    token = httpx.post(f"{U[8003]}/sync/genera-token", headers=tok(8003)).json()["token"]
    httpx.put(f"{U[8002]}/sync/config", headers=tok(8002), json={"token": token, "peer": "http://127.0.0.1:8003"})
    validi = [pdf(8002, f"valido_{i}.pdf", 300) for i in range(3)]
    cid_ok = cliente(8002, "TEST_Resta")
    s = ora()
    ok("0) primo allineamento", s["esito"] == "ok", s.get("ultimo_errore"))

    print("\n== 1) file illeggibile sul PC, poi eliminato")
    f1, _ = pdf(8002, "rovinato_pc.pdf", 600)
    rovina(PC, f1)
    f_resta, _ = pdf(8002, "rovinato_resta.pdf", 600)
    rovina(PC, f_resta)
    s = ora()
    ok("1a) file illeggibile segnalato (avviso, non blocca)", s["esito"] == "avvisi" and any(p["illeggibile"] for p in problemi(PC, f1)), s["esito"])
    cancella_file(PC, f1)
    s = ora()
    ok("1b) eliminato: segnalazione chiusa", not problemi(PC, f1), str(problemi(PC, f1)))
    ok("1c) l'altro file davvero danneggiato resta segnalato", any(p["illeggibile"] for p in problemi(PC, f_resta)))
    ok("1d) esito avvisi solo per il file danneggiato rimasto", s["esito"] == "avvisi" and stato().get("riepilogo") == {"errori": 0, "danneggiati": 1, "in_attesa": 0}, str(stato().get("riepilogo")))

    print("\n== 2) file eliminato con segnalazione di invio aperta")
    f2, _ = pdf(8002, "invio.pdf", 300)
    ora()
    PC["_sync_problemi"].insert_one({"coll": "share_pdf.files", "doc_id": f2, "direzione": "invio", "motivo": "il server ha risposto 500", "illeggibile": False, "ultimo": time.time(), "tentativi": 1})
    cancella_file(PC, f2)
    s = ora()
    ok("2a) segnalazione di invio chiusa", not problemi(PC, f2))
    ok("2b) cancellazione arrivata al server", SRV["share_pdf.files"].count_documents({"_id": ObjectId(f2)}) == 0)
    f2b, _ = pdf(8002, "invio_senza_registro.pdf", 300)
    ora()
    PC["_sync_problemi"].insert_one({"coll": "share_pdf.files", "doc_id": f2b, "direzione": "invio", "motivo": "vecchia", "illeggibile": True, "ultimo": 1, "tentativi": 3})
    for d in (PC, SRV):  # cancellazione gi\u00e0 conclusa ovunque in passato: resta solo la segnalazione storica
        gridfs.GridFSBucket(d, "share_pdf").delete(ObjectId(f2b))
    ora()
    ok("2c) segnalazione storica di un file non pi\u00f9 presente chiusa", not problemi(PC, f2b))

    print("\n== 3) file danneggiato sul server (ricezione), poi eliminato sul server")
    f3, _ = pdf(8003, "rovinato_server.pdf", 600)
    rovina(SRV, f3)
    ora()
    ok("3a) segnalazione di ricezione (illeggibile all'origine)", any(p["direzione"] == "ricezione" and p["illeggibile"] for p in problemi(PC, f3)))
    cancella_file(SRV, f3)
    s = ora()
    ok("3b) eliminato sul server: segnalazione di ricezione chiusa", not problemi(PC, f3), str(problemi(PC, f3)))

    print("\n== 4) documento eliminato e cancellazione propagata")
    cid4 = cliente(8002, "TEST_DaEliminare")
    ora()
    r = httpx.delete(f"{U[8002]}/clienti/{cid4}", headers=tok(8002))
    batch4 = r.headers.get("X-Cestino")
    s = ora()
    ok("4a) eliminato anche sul server", r.status_code == 200 and SRV.clienti.count_documents({"id": cid4}) == 0)
    ok("4b) nessuna segnalazione residua", not problemi(PC, cid4) and s["esito"] in ("ok", "avvisi"))
    ok("4c) voce di cestino arrivata al server", batch4 and SRV["_cestino"].count_documents({"batch": batch4}) > 0)

    print("\n== 5) documento eliminato con richiesta di ricezione ancora aperta")
    cid5 = cliente(8003, "TEST_RicezioneAperta")
    ora()
    PC["_sync_problemi"].insert_one({"coll": "clienti", "doc_id": cid5, "direzione": "ricezione", "motivo": "WriteError simulato", "illeggibile": False, "ultimo": time.time(), "tentativi": 1})
    httpx.delete(f"{U[8003]}/clienti/{cid5}", headers=tok(8003))
    s = ora()
    ok("5a) eliminato sul server: richiesta chiusa, documento assente sul PC", not problemi(PC, cid5) and PC.clienti.count_documents({"id": cid5}) == 0)
    cid5b = cliente(8003, "TEST_EliminatoSulPC")
    ora()
    PC["_sync_problemi"].insert_one({"coll": "clienti", "doc_id": cid5b, "direzione": "ricezione", "motivo": "WriteError simulato", "illeggibile": False, "ultimo": time.time(), "tentativi": 1})
    httpx.delete(f"{U[8002]}/clienti/{cid5b}", headers=tok(8002))
    s = ora()
    ok("5b) eliminato sul PC con ricezione aperta: non rinasce", PC.clienti.count_documents({"id": cid5b}) == 0)
    ok("5c) cancellazione in attesa non persa: arrivata al server", SRV.clienti.count_documents({"id": cid5b}) == 0)
    ok("5d) richiesta chiusa", not problemi(PC, cid5b))
    cid5c = cliente(8002, "TEST_CancellazioneInAttesa")
    ora()
    httpx.delete(f"{U[8002]}/clienti/{cid5c}", headers=tok(8002))
    e = PC["_sync_log"].find_one({"coll": "clienti", "doc_id": cid5c})
    ok("5e) cancellazione non ancora inviata resta in coda", e["op"] == "delete" and not e.get("inviato"))
    ora()
    ok("5f) poi propagata e segnata inviata", SRV.clienti.count_documents({"id": cid5c}) == 0 and PC["_sync_log"].find_one({"coll": "clienti", "doc_id": cid5c}).get("inviato"))

    print("\n== 6) file danneggiato sul server, poi riparato")
    f6, _ = pdf(8003, "da_riparare.pdf", 400)
    rovina(SRV, f6)
    ora()
    ok("6a) segnalato come illeggibile in ricezione", any(p["illeggibile"] for p in problemi(PC, f6)))
    nuovo = b"%PDF-1.4\n" + os.urandom(CH + 500)
    ripara(SRV, f6, nuovo)
    s = ora()
    ok("6b) riparato: arrivato intatto sul PC", impronte(PC, "share_pdf").get(f6, ("", 0, ""))[2] == hashlib.sha256(nuovo).hexdigest())
    ok("6c) avviso precedente chiuso", not problemi(PC, f6))

    print("\n== 7) eliminazione definitiva dal cestino")
    cid7 = cliente(8002, "TEST_Cestino")
    batch7 = httpx.delete(f"{U[8002]}/clienti/{cid7}", headers=tok(8002)).headers.get("X-Cestino")
    ora()
    prima = PC["_cestino"].count_documents({})
    r = httpx.post(f"{U[8002]}/cestino/elimina", headers=tok(8002), json={"batch": [batch7]})
    ok("7a) eliminato dal cestino", r.status_code == 200 and PC["_cestino"].count_documents({"batch": batch7}) == 0 and r.json()["voci"] > 0, r.text)
    ok("7b) gli altri elementi del cestino restano", PC["_cestino"].count_documents({}) == prima - r.json()["voci"] and PC["_cestino"].count_documents({"batch": batch4}) > 0)
    ok("7c) ripristino non pi\u00f9 possibile", httpx.post(f"{U[8002]}/cestino/{batch7}/ripristina", headers=tok(8002)).status_code == 404)
    s = ora()
    ok("7d) svuotamento arrivato al server, nessun errore", SRV["_cestino"].count_documents({"batch": batch7}) == 0 and s["esito"] in ("ok", "avvisi") and stato().get("riepilogo")["errori"] == 0, str(stato().get("riepilogo")))
    ok("7e) nessun dato riportato in vita", PC.clienti.count_documents({"id": cid7}) == 0 and SRV.clienti.count_documents({"id": cid7}) == 0)
    ok("7f) selezione vuota rifiutata", httpx.post(f"{U[8002]}/cestino/elimina", headers=tok(8002), json={"batch": []}).status_code == 400)

    print("\n== 8) coerenza server \u2194 PC e nessuna perdita di dati")
    a, b = impronte(PC, "share_pdf"), impronte(SRV, "share_pdf")
    ok("8a) PDF validi identici (sha256) su PC e server", all(a.get(str(f)) == b.get(str(f)) and a.get(str(f)) != "ROVINATO" for f, _ in validi + [(f6, 0)]))
    ok("8b) file danneggiato non toccato dalla pulizia", a.get(f_resta) == "ROVINATO" and PC["share_pdf.files"].count_documents({"_id": ObjectId(f_resta)}) == 1)
    cl_pc = {d["id"] for d in PC.clienti.find({}, {"id": 1})}
    cl_srv = {d["id"] for d in SRV.clienti.find({}, {"id": 1})}
    ok("8c) stessi clienti su PC e server", cl_pc == cl_srv and cid_ok in cl_pc, f"{len(cl_pc)}/{len(cl_srv)}")
    ok("8d) documenti share_pdf allineati", {d["token"] for d in PC.share_pdf.find()} == {d["token"] for d in SRV.share_pdf.find()})
    s = ora()
    ok("8e) giro finale: avvisi solo per il file danneggiato rimasto", s["esito"] == "avvisi" and [p["doc_id"] for p in problemi(PC)] == [f_resta], str(problemi(PC)))

    print("\n== 9) file danneggiato sostituito da una nuova versione")
    f9, _ = pdf(8002, "stima_vecchia.pdf", 500)
    rovina(PC, f9)
    ora()
    f9n, h9n = pdf(8002, "stima_nuova.pdf", 500)
    cancella_file(PC, f9)
    s = ora()
    ok("9a) avviso del file sostituito chiuso", not problemi(PC, f9))
    ok("9b) nuova versione identica sul server", impronte(SRV, "share_pdf").get(f9n) == impronte(PC, "share_pdf").get(f9n) != "ROVINATO")
    ok("9c) vecchia versione assente ovunque", all(d["share_pdf.files"].count_documents({"_id": ObjectId(f9)}) == 0 for d in (PC, SRV)))

    print("\n== 10) file eliminato durante una sincronizzazione (sparito tra elenco e invio)")
    f10, _ = pdf(8002, "sparisce.pdf", 300)
    gridfs.GridFSBucket(PC, "share_pdf").delete(ObjectId(f10))  # registro ancora \"upsert\" in attesa: come a met\u00e0 giro
    PC["_sync_problemi"].insert_one({"coll": "share_pdf.files", "doc_id": f10, "direzione": "invio", "motivo": "timeout", "illeggibile": False, "ultimo": time.time(), "tentativi": 1})
    s = ora()
    ok("10a) nessun errore e nessuna segnalazione", not problemi(PC, f10) and s["esito"] == "avvisi", s.get("ultimo_errore"))
    ok("10b) non ricreato da nessuna parte", all(d["share_pdf.files"].count_documents({"_id": ObjectId(f10)}) == 0 for d in (PC, SRV)))

    print("\n== 11) segnalazioni obsolete in entrambe le direzioni (file che non esiste pi\u00f9 da nessuna parte)")
    fant = str(ObjectId())
    for direzione in ("invio", "ricezione"):
        PC["_sync_problemi"].insert_one({"coll": "share_pdf.files", "doc_id": fant, "direzione": direzione, "motivo": "manca 1 blocco GridFS su 1",
                                         "illeggibile": True, "ultimo": 1, "tentativi": 9})
    ora()
    ok("11a) entrambe chiuse", not problemi(PC, fant), str(problemi(PC, fant)))

    print("\n== 12) file danneggiato riparato sul posto")
    f12, _ = pdf(8002, "riparabile.pdf", 300)
    pezzo = PC["share_pdf.chunks"].find_one({"files_id": ObjectId(f12), "n": 0})
    rovina(PC, f12)
    ora()
    ok("12a) segnalato danneggiato", any(p["illeggibile"] for p in problemi(PC, f12)))
    PC["share_pdf.chunks"].insert_one(pezzo)
    ora()
    ok("12b) tornato integro: avviso chiuso e file arrivato al server", not problemi(PC, f12) and impronte(SRV, "share_pdf").get(f12) == impronte(PC, "share_pdf").get(f12))

    print("\n== 13) eliminazione esplicita di un file danneggiato (pulsante «Elimina file»)")
    r = httpx.post(f"{U[8002]}/sync/problemi/elimina-file", headers=tok(8002), json={"coll": "share_pdf.files", "doc_id": str(validi[0][0])})
    ok("13a) file non segnalato: rifiutato, non toccato", r.status_code == 400 and PC["share_pdf.files"].count_documents({"_id": ObjectId(validi[0][0])}) == 1)
    PC["_sync_problemi"].insert_one({"coll": "share_pdf.files", "doc_id": str(validi[0][0]), "direzione": "invio", "motivo": "vecchia", "illeggibile": True, "ultimo": 1, "tentativi": 1})
    r = httpx.post(f"{U[8002]}/sync/problemi/elimina-file", headers=tok(8002), json={"coll": "share_pdf.files", "doc_id": str(validi[0][0])})
    ok("13b) file integro con vecchio avviso: NON eliminato, avviso chiuso", r.status_code == 409 and PC["share_pdf.files"].count_documents({"_id": ObjectId(validi[0][0])}) == 1 and not problemi(PC, str(validi[0][0])))
    r = httpx.post(f"{U[8002]}/sync/problemi/elimina-file", headers=tok(8002), json={"coll": "share_pdf.files", "doc_id": f_resta})
    ok("13c) danneggiato sul PC: eliminato e avviso chiuso", r.status_code == 200 and PC["share_pdf.files"].count_documents({"_id": ObjectId(f_resta)}) == 0 and not problemi(PC, f_resta), r.text)
    f13, _ = pdf(8003, "rovinato_solo_server.pdf", 400)
    rovina(SRV, f13)
    ora()
    r = httpx.post(f"{U[8002]}/sync/problemi/elimina-file", headers=tok(8002), json={"coll": "share_pdf.files", "doc_id": f13})
    s = ora()
    ok("13d) danneggiato sul server: cancellazione propagata al server", r.status_code == 200 and SRV["share_pdf.files"].count_documents({"_id": ObjectId(f13)}) == 0
       and SRV["share_pdf.chunks"].count_documents({"files_id": ObjectId(f13)}) == 0)
    ok("13e) sincronizzazione completa: esito ok, nessuna segnalazione", s["esito"] == "ok" and not problemi(PC), f"{s['esito']} {problemi(PC)}")

    print("\n== 14) nessuna perdita di dati")
    a, b = impronte(PC, "share_pdf"), impronte(SRV, "share_pdf")
    ok("14a) tutti i PDF validi presenti e identici", all(a.get(str(f)) == b.get(str(f)) and a.get(str(f)) not in (None, "ROVINATO") for f in [x for x, _ in validi] + [f6, f9n, f12]))
    solo_pc, solo_srv = set(a) - set(b), set(b) - set(a)
    diversi = [k for k in set(a) & set(b) if a[k] != b[k]]
    ok("14b) stessi file e stessi documenti su PC e server", not (solo_pc or solo_srv or diversi) and {d["token"] for d in PC.share_pdf.find()} == {d["token"] for d in SRV.share_pdf.find()}
       and {d["id"] for d in PC.clienti.find()} == {d["id"] for d in SRV.clienti.find()}, f"solo PC {solo_pc} solo server {[(k, b[k]) for k in solo_srv]} diversi {[(k, a[k], b[k]) for k in diversi]}")

    ferma(8002), ferma(8003)
    for n in ("synctest_8002", "synctest_8003"):
        c.drop_database(n)
    print(f"\nRISULTATO: {sum(x for _, x in ESITI)}/{len(ESITI)} superati")
    sys.exit(0 if all(x for _, x in ESITI) else 1)


if __name__ == "__main__":
    main()
