"""Test sincronizzazione GridFS PC <-> server su database di prova (synctest_*). Uso: seed | verifica | hash <db> <bucket> <id>"""
import hashlib
import os
import sys

import gridfs
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
c = MongoClient(os.environ["MONGO_URL"])
PC, SRV = c["synctest_8002"], c["synctest_8003"]
CH = 261120


def seed():
    for d in ("synctest_8002", "synctest_8003"):
        c.drop_database(d)
    # file "storici" del PC: caricati prima della sincronizzazione (niente _sync_ts, niente registro)
    fs = gridfs.GridFSBucket(PC, "gommoni_omologazioni")
    for i in range(19):
        n = 21 if i < 18 else 19  # 18*21 + 19 = 397 pezzi
        fs.upload_from_stream(f"omologazione_{i}.pdf", os.urandom(CH * (n - 1) + 1000 + i), metadata={"modello_id": f"m{i}", "tipo": "omologazione", "mime": "application/pdf"})
    fs2 = gridfs.GridFSBucket(PC, "share_pdf")
    for i in range(5):
        n = 5 if i == 0 else 1  # 5 + 4 = 9 pezzi
        fid = fs2.upload_from_stream(f"condiviso_{i}.pdf", os.urandom(CH * (n - 1) + 500 + i), metadata={"mime": "application/pdf"})
        PC.share_pdf.insert_one({"token": f"tok{i}aaaaaaaaaaaa", "file_id": str(fid), "filename": f"condiviso_{i}.pdf", "created_at": "2026-12-01", "expires_at": "2027-12-01"})
    print("seed PC:", conteggi(PC))


def conteggi(d):
    return {k: d[k].count_documents({}) for k in ("gommoni_omologazioni.files", "gommoni_omologazioni.chunks", "share_pdf.files", "share_pdf.chunks", "share_pdf")}


def impronte(d, b):
    fs = gridfs.GridFSBucket(d, b)
    out = {}
    for f in d[f"{b}.files"].find():
        data = fs.open_download_stream(f["_id"]).read()
        out[str(f["_id"])] = (f["filename"], f.get("metadata"), f["length"], hashlib.sha256(data).hexdigest(), f["uploadDate"].replace(microsecond=f["uploadDate"].microsecond // 1000 * 1000))
    return out


def verifica():
    print("PC     :", conteggi(PC))
    print("SERVER :", conteggi(SRV))
    for b in ("gommoni_omologazioni", "share_pdf"):
        a, s = impronte(PC, b), impronte(SRV, b)
        diff = [k for k in a if a.get(k) != s.get(k)] + [k for k in s if k not in a]
        print(f"{b}: {len(a)} file sul PC, {len(s)} sul server, differenze (id/nome/metadati/dimensione/sha256/data): {len(diff)}")
    t1 = sorted((x["token"], x["file_id"]) for x in PC.share_pdf.find())
    t2 = sorted((x["token"], x["file_id"]) for x in SRV.share_pdf.find())
    print("share_pdf documenti identici:", t1 == t2)
    orfani = sum(len(set(x["files_id"] for x in d[f"{b}.chunks"].find()) - set(f["_id"] for f in d[f"{b}.files"].find())) for d in (PC, SRV) for b in ("gommoni_omologazioni", "share_pdf"))
    print("pezzi orfani:", orfani)


if __name__ == "__main__":
    {"seed": seed, "verifica": verifica}[sys.argv[1]]()
