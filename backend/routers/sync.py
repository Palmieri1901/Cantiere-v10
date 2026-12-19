"""Sincronizzazione a specchio: un server centrale e tante postazioni locali.

Il server (senza indirizzo configurato) espone /api/sync/*; ogni postazione con indirizzo + token
esegue periodicamente pull (server → postazione) e push (postazione → server). Il server rigira a ogni
postazione anche le modifiche arrivate dalle altre. Regola: vince l'ultima modifica (`_sync_ts`).
Un solo token vale per tutte le postazioni.
"""
import asyncio
import hashlib
import os
import secrets
import socket
import uuid
from datetime import datetime, timezone

import httpx
from bson import ObjectId, json_util
from fastapi import APIRouter, Body, Header, HTTPException, Request
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorGridFSBucket
from pymongo.errors import DuplicateKeyError

from database import db, logger
from sync_log import DOC_ESCLUSI, ESCLUSE, campi_locali, chiave, doc_escluso, filtra, is_file_coll, now_ts, set_origin

router = APIRouter(prefix="/sync")  # stato/ora: protetti dal login del gestionale
peer_router = APIRouter(prefix="/api/sync")  # endpoint tra installazioni: protetti dal solo SYNC_TOKEN
PAGE = 500
_stato = {"in_corso": False, "ultimo_ok": None, "ultimo_errore": "", "ultimo_tentativo": None, "inviati": 0, "ricevuti": 0, "scarto_orologio": 0}


_cfg = {"token": "", "peer": "", "nodo": ""}  # impostati dall'app (Impostazioni); prevalgono su .env. nodo = codice di questa postazione


async def carica_config():
    d = await db["_sync_config"].find_one({"id": "cfg"}, {"_id": 0}) or {}
    _cfg["token"] = d.get("token") or ""
    _cfg["peer"] = d.get("peer") or ""
    _cfg["nodo"] = d.get("nodo") or str(uuid.uuid4())
    if not d.get("nodo"):
        await db["_sync_config"].update_one({"id": "cfg"}, {"$set": {"nodo": _cfg["nodo"]}}, upsert=True)


def _token() -> str:
    return _cfg["token"] or os.environ.get("SYNC_TOKEN", "")


def _peer() -> str:
    return (_cfg["peer"] or os.environ.get("SYNC_PEER_URL") or "").rstrip("/")


def _check(x_sync_token: str):
    if not _token() or x_sync_token != _token():
        raise HTTPException(401, "Token di sincronizzazione non valido")


async def _entries(since: float, nodo: str):
    """Modifiche registrate qui dopo `since`, tranne quelle arrivate proprio dalla postazione che chiede."""
    q = {"seq": {"$gt": since}}
    if nodo:
        q["$nor"] = [{"origin": "sync", "nodo": nodo}]
    else:  # postazione non aggiornata: comportamento precedente
        q["origin"] = {"$ne": "sync"}
    return await db["_sync_log"].find(q, {"_id": 0}).sort("seq", 1).limit(PAGE).to_list(PAGE)


async def _da_inviare() -> list:
    """Modifiche locali non ancora inviate (indipendente dall'orologio)."""
    return await db["_sync_log"].find({"origin": {"$ne": "sync"}, "inviato": {"$ne": True}}, {"_id": 0}).sort("ts", 1).limit(PAGE).to_list(PAGE)


def _bucket(coll: str) -> AsyncIOMotorGridFSBucket:
    return AsyncIOMotorGridFSBucket(db, bucket_name=coll[: -len(".files")])


async def _with_docs(entries: list) -> list:
    out = []
    for e in entries:
        item = {"coll": e["coll"], "doc_id": e["doc_id"], "op": e["op"], "ts": e["ts"], "seq": e.get("seq") or e["ts"]}
        if is_file_coll(e["coll"]):
            if e["op"] == "upsert" and await db[e["coll"]].count_documents({"_id": ObjectId(e["doc_id"])}) == 0:
                item["op"] = "delete"
        elif e["op"] == "upsert":
            d = await db[e["coll"]].find_one({chiave(e["coll"]): e["doc_id"]}, {"_id": 0})
            if d is None:
                item["op"] = "delete"
            else:
                item["doc"] = filtra(e["coll"], e["doc_id"], d)
        out.append(item)
    return out


@peer_router.get("/changes")
async def changes(since: float = 0, x_sync_token: str = Header(default=""), x_sync_nodo: str = Header(default=""), x_sync_nome: str = Header(default="")):
    """Modifiche registrate su questa installazione dopo `since` (anche quelle arrivate dalle altre postazioni)."""
    _check(x_sync_token)
    if x_sync_nodo:
        await db["_sync_nodi"].update_one({"id": x_sync_nodo}, {"$set": {"nome": x_sync_nome[:80], "ultimo_contatto": now_ts()}}, upsert=True)
    entries = await _entries(since, x_sync_nodo)
    return _bson({"changes": await _with_docs(entries), "has_more": len(entries) == PAGE, "server_ts": now_ts()})


@peer_router.get("/snapshot")
async def snapshot(coll: str, skip: int = 0, x_sync_token: str = Header(default="")):
    """Tutti i documenti (con id) di una collezione: usato al primo allineamento."""
    _check(x_sync_token)
    if coll in ESCLUSE or coll.endswith(".chunks"):
        raise HTTPException(400, "Collezione non sincronizzabile")
    if is_file_coll(coll):
        docs = [{"id": str(d["_id"]), "_sync_ts": d.get("_sync_ts") or 0} for d in await db[coll].find({}, {"_id": 1, "_sync_ts": 1}).skip(skip).limit(PAGE).to_list(PAGE)]
    else:
        k = chiave(coll)
        docs = [filtra(coll, d.get(k), d) for d in await db[coll].find({k: {"$exists": True}}, {"_id": 0}).skip(skip).limit(PAGE).to_list(PAGE) if not doc_escluso(coll, d.get(k))]
    return _bson({"docs": docs, "key": k if not is_file_coll(coll) else "id", "has_more": len(docs) == PAGE})


@peer_router.get("/collections")
async def collections(x_sync_token: str = Header(default="")):
    _check(x_sync_token)
    names = await db.list_collection_names()
    return [n for n in names if n not in ESCLUSE and not n.startswith("system.") and not n.endswith(".chunks")]


@peer_router.get("/file")
async def get_file(coll: str, doc_id: str, x_sync_token: str = Header(default="")):
    """Contenuto di un file GridFS (cataloghi, video, PDF) con i suoi metadati nell'header."""
    _check(x_sync_token)
    if not is_file_coll(coll):
        raise HTTPException(400, "Non è una collezione di file")
    meta = await db[coll].find_one({"_id": ObjectId(doc_id)})
    if not meta:
        raise HTTPException(404, "File non trovato")
    data = await (await _bucket(coll).open_download_stream(ObjectId(doc_id))).read()
    return Response(data, media_type="application/octet-stream", headers={"X-Sync-File": json_util.dumps(_info_file(meta, data, 0))})


def _info_file(meta: dict, data: bytes, scarto: float) -> dict:
    """Metadati che viaggiano con il file: stesso nome, metadati, data e impronta del contenuto."""
    return {"filename": meta.get("filename") or "file", "metadata": meta.get("metadata") or {}, "uploadDate": meta.get("uploadDate"),
            "_sync_ts": float(meta.get("_sync_ts") or 0) + scarto if meta.get("_sync_ts") else 0,
            "length": len(data), "sha256": hashlib.sha256(data).hexdigest()}


async def _segna(coll: str, did: str, op: str, ts: float, nodo: str):
    """Registra una modifica ricevuta: non torna alla postazione che l'ha inviata, ma va alle altre."""
    await db["_sync_log"].update_one({"coll": coll, "doc_id": did}, {"$set": {"op": op, "ts": ts, "seq": now_ts(), "origin": "sync", "nodo": nodo}}, upsert=True)


async def store_file(coll: str, doc_id: str, data: bytes, info: dict, nodo: str = "") -> bool:
    """Salva un file ricevuto con lo stesso ObjectId, nome e metadati; vince il più recente. Contenuto verificato."""
    if "length" in info and len(data) != int(info["length"]):
        raise ValueError(f"file {doc_id} incompleto ({len(data)} di {info['length']} byte)")
    if info.get("sha256") and hashlib.sha256(data).hexdigest() != info["sha256"]:
        raise ValueError(f"file {doc_id} arrivato rovinato (impronta diversa)")
    oid = ObjectId(doc_id)
    ts = float(info.get("_sync_ts") or 0)
    cur = await db[coll].find_one({"_id": oid}, {"_sync_ts": 1})
    if cur is not None:
        if info.get("solo_se_manca") or float(cur.get("_sync_ts") or 0) >= ts:
            return False
    tok = set_origin("sync")
    try:
        if cur is not None:
            await _bucket(coll).delete(oid)
        # pezzi rimasti da un trasferimento interrotto (senza scheda file): bloccherebbero il nuovo salvataggio
        await db[coll[: -len(".files")] + ".chunks"].delete_many({"files_id": oid})
        await _bucket(coll).upload_from_stream_with_id(oid, info.get("filename") or "file", data, metadata=info.get("metadata") or {})
        extra = {"uploadDate": info["uploadDate"]} if isinstance(info.get("uploadDate"), datetime) else {}
        await db[coll].update_one({"_id": oid}, {"$set": {"_sync_ts": ts, **extra}})
        await _segna(coll, doc_id, "upsert", ts, nodo)
    finally:
        _origin_reset(tok)
    return True


@peer_router.put("/file")
async def put_file(request: Request, coll: str, doc_id: str, x_sync_token: str = Header(default=""), x_sync_nodo: str = Header(default="")):
    _check(x_sync_token)
    if not is_file_coll(coll):
        raise HTTPException(400, "Non è una collezione di file")
    info = json_util.loads(request.headers.get("X-Sync-File") or "{}")
    return {"salvato": await store_file(coll, doc_id, await request.body(), info, x_sync_nodo)}


def _bson(data) -> Response:
    """Serializza con bson.json_util per preservare datetime/bytes nei documenti."""
    return Response(json_util.dumps(data), media_type="application/json")


async def apply_changes(changes: list, scarto: float = 0, nodo: str = "") -> int:
    """Applica modifiche ricevute con regola 'ultima modifica vince'. Ritorna quante applicate.
    `scarto`: di quanto l'orologio del peer è avanti rispetto al nostro (riporta le ore sul nostro orologio)."""
    tok = set_origin("sync")
    n = 0
    try:
        for c in changes:
            coll, did, ts = c["coll"], c["doc_id"], float(c.get("ts") or 0) - scarto
            if coll in ESCLUSE or not did or doc_escluso(coll, did):
                continue
            if is_file_coll(coll):  # i contenuti viaggiano via /file; qui solo le cancellazioni
                if c["op"] == "delete":
                    cur = await db[coll].find_one({"_id": ObjectId(did)}, {"_sync_ts": 1})
                    if cur is not None and float(cur.get("_sync_ts") or 0) <= ts:
                        await _bucket(coll).delete(ObjectId(did))
                        await _segna(coll, did, "delete", ts, nodo)
                        n += 1
                continue
            k = chiave(coll)
            cur = await db[coll].find_one({k: did}, {"_id": 0, "_sync_ts": 1})
            cur_ts = float((cur or {}).get("_sync_ts") or 0)
            if c.get("solo_se_manca") and cur is not None:  # documento senza data di modifica: si aggiunge solo se manca
                continue
            if c["op"] == "delete":
                if cur is not None and cur_ts <= ts:
                    await db[coll].delete_one({k: did})
                    await _segna(coll, did, "delete", ts, nodo)
                    n += 1
                continue
            locali = campi_locali(coll, did)
            if locali:  # credenziali: si aggiornano i campi, restano i segnaposto env_* di questa installazione
                if cur is None or cur_ts < ts:
                    await _applica_credenziali(coll, did, c.get("doc") or {}, locali, ts)
                    await _segna(coll, did, "upsert", ts, nodo)
                    n += 1
                continue
            if cur is not None and cur_ts >= ts:
                continue
            doc = {**(c.get("doc") or {}), "_sync_ts": ts}
            try:
                await db[coll].replace_one({k: did}, doc, upsert=True)
            except DuplicateKeyError as e:  # stesso valore univoco (es. email utente) con codice diverso: vince il documento in arrivo
                kv = (getattr(e, "details", None) or {}).get("keyValue") or {}
                if not kv:
                    raise
                await db[coll].delete_many({**kv, k: {"$ne": did}})
                await db[coll].replace_one({k: did}, doc, upsert=True)
            await _segna(coll, did, "upsert", ts, nodo)
            n += 1
    finally:
        _origin_reset(tok)
    return n


async def _applica_credenziali(coll: str, did: str, doc: dict, locali: set, ts: float):
    """Aggiorna utenti/PIN arrivati da un'altra installazione; *_customized=True così il seed da .env non li sovrascrive."""
    k = chiave(coll)
    s = {f: v for f, v in doc.items() if f not in locali and f not in (k, "_id")}
    s["_sync_ts"] = ts
    ins = {}
    if coll == "users":
        s["password_customized"] = True
        ins = {f: v for f, v in {"id": str(uuid.uuid4()), "nome": did.split("@")[0].title(), "created_at": datetime.now(timezone.utc).isoformat()}.items() if f not in s}
    else:
        s["pin_customized"] = True
    await db[coll].update_one({k: did}, {"$set": s, **({"$setOnInsert": ins} if ins else {})}, upsert=True)
    logger.info(f"sync: credenziali aggiornate dall'altra installazione ({coll}/{did})")


async def _pull_files(cl, peer: str, h: dict, changes: list, scarto: float = 0) -> int:
    """Scarica dal peer i file nuovi/modificati indicati nelle modifiche."""
    n = 0
    for c in changes:
        if not is_file_coll(c["coll"]) or c["op"] != "upsert":
            continue
        r = await cl.get(f"{peer}/api/sync/file", params={"coll": c["coll"], "doc_id": c["doc_id"]}, headers=h)
        if r.status_code == 404:
            continue
        r.raise_for_status()
        info = json_util.loads(r.headers.get("X-Sync-File") or "{}")
        info["_sync_ts"] = float(info.get("_sync_ts") or 0) - scarto
        if await store_file(c["coll"], c["doc_id"], r.content, info):
            n += 1
    return n


async def _invia_file(cl, peer: str, h: dict, coll: str, oid: ObjectId, scarto: float, solo_se_manca: bool = False) -> int:
    meta = await db[coll].find_one({"_id": oid})
    if not meta:
        return 0
    data = await (await _bucket(coll).open_download_stream(oid)).read()
    info = {**_info_file(meta, data, scarto), "solo_se_manca": solo_se_manca}
    r = (await cl.put(f"{peer}/api/sync/file", params={"coll": coll, "doc_id": str(oid)}, content=data,
                      headers={**h, "X-Sync-File": json_util.dumps(info), "Content-Type": "application/octet-stream"})).raise_for_status().json()
    return int(bool(r.get("salvato")))


async def _push_files(cl, peer: str, h: dict, payload: list, scarto: float = 0) -> int:
    n = 0
    for c in payload:
        if is_file_coll(c["coll"]) and c["op"] == "upsert":
            n += await _invia_file(cl, peer, h, c["coll"], ObjectId(c["doc_id"]), scarto)
    return n


def _origin_reset(tok):
    from sync_log import _origin
    _origin.reset(tok)


@peer_router.post("/apply")
async def apply_remote(request: Request, x_sync_token: str = Header(default=""), x_sync_nodo: str = Header(default="")):
    _check(x_sync_token)
    body = json_util.loads((await request.body()).decode() or "{}")
    return {"applicate": await apply_changes(body.get("changes") or [], nodo=x_sync_nodo)}


# ---------- client (gira solo dove SYNC_PEER_URL è configurato) ----------
async def _state() -> dict:
    return await db["_sync_state"].find_one({"id": "peer"}, {"_id": 0}) or {"id": "peer", "pull_ts": None, "push_ts": 0}


async def _save_state(s: dict):
    await db["_sync_state"].replace_one({"id": "peer"}, s, upsert=True)


async def _misura_scarto(cl, peer: str, h: dict) -> float:
    """Di quanti secondi l'orologio del peer è avanti rispetto al nostro (negativo se indietro)."""
    t0 = now_ts()
    r = json_util.loads((await cl.get(f"{peer}/api/sync/changes", params={"since": 1e12}, headers=h)).raise_for_status().text)
    t1 = now_ts()
    return float(r["server_ts"]) - (t0 + t1) / 2


async def _mappa_remota(cl, peer: str, h: dict, coll: str) -> dict:
    """Codice → ora di modifica di tutti i documenti/file di una collezione sul server."""
    out, skip = {}, 0
    while True:
        r = json_util.loads((await cl.get(f"{peer}/api/sync/snapshot", params={"coll": coll, "skip": skip}, headers=h)).raise_for_status().text)
        kk = r.get("key") or "id"
        out.update({d[kk]: float(d.get("_sync_ts") or 0) for d in r["docs"] if d.get(kk)})
        skip += len(r["docs"])
        if not r["has_more"]:
            return out


async def _invia_tutto(cl, peer: str, h: dict, scarto: float) -> int:
    """Invia al server tutti i dati e tutti i file di questa postazione (al collegamento): vince comunque il più recente.
    I documenti/file senza data di modifica (precedenti alla sincronizzazione) vengono aggiunti solo dove mancano."""
    n = 0
    for coll in await db.list_collection_names():
        if coll in ESCLUSE or coll.startswith("system.") or coll.endswith(".chunks"):
            continue
        if is_file_coll(coll):
            remoti = await _mappa_remota(cl, peer, h, coll)
            async for m in db[coll].find({}, {"_id": 1, "_sync_ts": 1}):
                lts, rts = float(m.get("_sync_ts") or 0), remoti.get(str(m["_id"]))
                if rts is None or (lts > 0 and rts < lts + scarto):
                    n += await _invia_file(cl, peer, h, coll, m["_id"], scarto, solo_se_manca=lts == 0)
            continue
        k, skip = chiave(coll), 0
        while True:
            docs = await db[coll].find({k: {"$exists": True}}, {"_id": 0}).skip(skip).limit(PAGE).to_list(PAGE)
            if not docs:
                break
            payload = [{"coll": coll, "doc_id": d[k], "op": "upsert", "ts": float(d.get("_sync_ts") or 0) + scarto, "doc": filtra(coll, d[k], d),
                        **({"solo_se_manca": True} if not d.get("_sync_ts") else {})}
                       for d in docs if d.get(k)]
            if payload:
                r = (await cl.post(f"{peer}/api/sync/apply", content=json_util.dumps({"changes": payload}), headers={**h, "Content-Type": "application/json"})).raise_for_status().json()
                n += int(r.get("applicate") or 0)
            skip += len(docs)
            if len(docs) < PAGE:
                break
    return n


async def _verifica_file(cl, peer: str, h: dict):
    """L'allineamento è completo solo se ogni file di questa postazione esiste anche sul server."""
    mancanti = 0
    for coll in await db.list_collection_names():
        if is_file_coll(coll):
            remoti = await _mappa_remota(cl, peer, h, coll)
            mancanti += sum([1 async for m in db[coll].find({}, {"_id": 1}) if str(m["_id"]) not in remoti])
    if mancanti:
        raise RuntimeError(f"allineamento file incompleto: {mancanti} file non ancora sul server, si riprova")


async def sync_once() -> dict:
    peer = _peer()
    if not peer or not _token() or _stato["in_corso"]:
        return _stato
    _stato["in_corso"] = True
    _stato["ultimo_tentativo"] = now_ts()
    h = {"X-Sync-Token": _token(), "X-Sync-Nodo": _cfg["nodo"], "X-Sync-Nome": socket.gethostname()[:80]}
    try:
        async with httpx.AsyncClient(timeout=60) as cl:
            s = await _state()
            scarto = await _misura_scarto(cl, peer, h)
            _stato["scarto_orologio"] = round(scarto)
            if not s.get("specchio_v4"):  # versione con file GridFS completi: si riallinea tutto una volta
                s["pull_ts"] = None
            # 1) primo allineamento completo: prima tutto dal server, poi tutto il resto di questa postazione al server
            if s.get("pull_ts") is None:
                start = now_ts() + scarto  # sull'orologio del server
                colls = (await cl.get(f"{peer}/api/sync/collections", headers=h)).raise_for_status().json()
                _stato["ricevuti"] = 0
                for coll in colls:
                    skip = 0
                    while True:
                        r = json_util.loads((await cl.get(f"{peer}/api/sync/snapshot", params={"coll": coll, "skip": skip}, headers=h)).raise_for_status().text)
                        kk = r.get("key") or "id"
                        chg = [{"coll": coll, "doc_id": d[kk], "op": "upsert", "ts": float(d.get("_sync_ts") or 0), "doc": d} for d in r["docs"] if d.get(kk)]
                        _stato["ricevuti"] += await _pull_files(cl, peer, h, chg, scarto) if is_file_coll(coll) else await apply_changes(chg, scarto)
                        skip += len(r["docs"])
                        if not r["has_more"]:
                            break
                await db["_sync_log"].update_many({"origin": {"$ne": "sync"}}, {"$set": {"inviato": True}})
                _stato["inviati"] = await _invia_tutto(cl, peer, h, scarto)
                await _verifica_file(cl, peer, h)
                s["pull_ts"], s["specchio_v3"], s["specchio_v4"] = start, True, True
                await _save_state(s)
            # 2) pull incrementale
            while True:
                r = json_util.loads((await cl.get(f"{peer}/api/sync/changes", params={"since": s["pull_ts"]}, headers=h)).raise_for_status().text)
                if r["changes"]:
                    _stato["ricevuti"] += await apply_changes(r["changes"], scarto) + await _pull_files(cl, peer, h, r["changes"], scarto)
                    s["pull_ts"] = max(c.get("seq") or c["ts"] for c in r["changes"])
                    await _save_state(s)
                if not r["has_more"]:
                    break
            # 3) push
            while True:
                entries = await _da_inviare()
                if not entries:
                    break
                payload = [{**c, "ts": c["ts"] + scarto} for c in await _with_docs(entries)]  # ore sull'orologio del peer
                r = (await cl.post(f"{peer}/api/sync/apply", content=json_util.dumps({"changes": payload}), headers={**h, "Content-Type": "application/json"})).raise_for_status().json()
                _stato["inviati"] += int(r.get("applicate") or 0) + await _push_files(cl, peer, h, payload, scarto)
                for e in entries:  # se nel frattempo è cambiato, resta da inviare
                    await db["_sync_log"].update_one({"coll": e["coll"], "doc_id": e["doc_id"], "ts": e["ts"]}, {"$set": {"inviato": True}})
                if len(entries) < PAGE:
                    break
        _stato["ultimo_ok"] = now_ts()
        _stato["ultimo_errore"] = ""
    except Exception as e:  # offline o peer non raggiungibile: si riprova al prossimo giro
        _stato["ultimo_errore"] = str(e)[:200]
        logger.warning("sync: %s", e)
    finally:
        _stato["in_corso"] = False
    return _stato


async def pulisci_log_esclusi():
    """Rimuove dal registro le voci di collezioni/documenti ora esclusi (installazioni aggiornate)."""
    filtro = [{"coll": {"$in": list(ESCLUSE)}}] + [{"coll": c, "doc_id": {"$in": list(ids)}} for c, ids in DOC_ESCLUSI.items()]
    await db["_sync_log"].delete_many({"$or": filtro})
    await db["_sync_log"].update_many({"seq": {"$exists": False}}, [{"$set": {"seq": "$ts"}}])
    async for v in db["_cestino"].find({"id": {"$exists": False}}, {"_id": 1}):  # il cestino ora viaggia: serve un codice
        await db["_cestino"].update_one({"_id": v["_id"]}, {"$set": {"id": str(uuid.uuid4())}})


async def sync_loop():
    await carica_config()
    await pulisci_log_esclusi()
    await asyncio.sleep(5)
    while True:
        await sync_once()
        await asyncio.sleep(int(os.environ.get("SYNC_INTERVAL", "30")))


@router.get("/stato")
async def stato():
    pend = await db["_sync_log"].count_documents({"origin": {"$ne": "sync"}, "inviato": {"$ne": True}}) if _peer() else 0
    postazioni = [] if _peer() else await db["_sync_nodi"].find({}, {"_id": 0}).sort("ultimo_contatto", -1).to_list(50)
    return {**_stato, "peer": _peer(), "configurato": bool(_peer() and _token()), "token_presente": bool(_token()), "in_attesa_di_invio": pend, "postazioni": postazioni}


async def _salva_config(token: str, peer: str):
    old_peer = _peer()
    await db["_sync_config"].replace_one({"id": "cfg"}, {"id": "cfg", "token": token, "peer": peer, "nodo": _cfg["nodo"]}, upsert=True)
    _cfg.update(token=token, peer=peer)
    if _peer() != old_peer:
        await db["_sync_state"].delete_many({})


@router.get("/config")
async def get_config():
    return {"token": _token(), "peer": _peer(), "da_app": bool(_cfg["token"] or _cfg["peer"])}


@router.post("/genera-token")
async def genera_token():
    await _salva_config("GEB-" + secrets.token_urlsafe(24), _cfg["peer"])
    return await get_config()


@router.put("/config")
async def put_config(token: str = Body(""), peer: str = Body("")):
    token, peer = token.strip(), peer.strip().rstrip("/")
    if token and len(token) < 16:
        raise HTTPException(400, "Token troppo corto (minimo 16 caratteri)")
    if peer and not peer.startswith(("http://", "https://")):
        raise HTTPException(400, "L'indirizzo deve iniziare con http:// o https://")
    if peer and not token:
        raise HTTPException(400, "Per collegarti a un'altra installazione inserisci anche il token")
    await _salva_config(token, peer)
    return await get_config()


@router.post("/prova")
async def prova():
    if not _peer():
        raise HTTPException(400, "Nessun indirizzo da collegare")
    try:
        async with httpx.AsyncClient(timeout=15) as cl:
            r = await cl.get(f"{_peer()}/api/sync/collections", headers={"X-Sync-Token": _token()})
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Indirizzo non raggiungibile: {str(e)[:120]}")
    if r.status_code == 401:
        raise HTTPException(400, "Collegamento riuscito ma il token non coincide con quello dell'altra installazione")
    if r.status_code != 200:
        raise HTTPException(502, f"Risposta inattesa dall'altra installazione ({r.status_code})")
    return {"ok": True}


@router.post("/ora")
async def ora():
    if not _peer():
        raise HTTPException(400, "Questa installazione non è collegata a un'altra (inserisci indirizzo e token)")
    return await sync_once()
