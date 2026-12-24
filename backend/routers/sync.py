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
_stato = {"in_corso": False, "ultimo_ok": None, "ultimo_ciclo": None, "esito": "", "ultimo_errore": "", "ultimo_tentativo": None, "inviati": 0, "ricevuti": 0, "scarto_orologio": 0}
_ciclo: dict = {"problemi": [], "incompleto": ""}  # elementi non sincronizzati nel giro in corso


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


async def _da_inviare(saltati: int = 0) -> list:
    """Modifiche locali non ancora inviate (indipendente dall'orologio); `saltati` = rimaste in coda in questo giro."""
    return await db["_sync_log"].find({"origin": {"$ne": "sync"}, "inviato": {"$ne": True}}, {"_id": 0}).sort("ts", 1).skip(saltati).limit(PAGE).to_list(PAGE)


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
    try:
        letto = await _leggi_file(coll, ObjectId(doc_id))
    except Illeggibile as e:  # 422 = file rovinato qui: la postazione lo segnala e prosegue con gli altri
        raise HTTPException(422, f"file illeggibile sull'installazione di origine: {e}")
    if not letto:
        raise HTTPException(404, "File non trovato")
    meta, data = letto
    return Response(data, media_type="application/octet-stream", headers={"X-Sync-File": json_util.dumps(_info_file(meta, data, 0))})


@peer_router.get("/doc")
async def get_doc(coll: str, doc_id: str, x_sync_token: str = Header(default="")):
    """Un singolo documento con la sua ora di modifica (per riprovare un documento non ricevuto)."""
    _check(x_sync_token)
    if coll in ESCLUSE or is_file_coll(coll):
        raise HTTPException(400, "Collezione non valida")
    d = await db[coll].find_one({chiave(coll): doc_id}, {"_id": 0})
    item = {"coll": coll, "doc_id": doc_id, "op": "delete" if d is None else "upsert", "ts": float((d or {}).get("_sync_ts") or 0)}
    if d is not None:
        item["doc"] = filtra(coll, doc_id, d)
    return _bson(item)


class Illeggibile(Exception):
    """File danneggiato dove si trova (es. pezzi mancanti): non si può trasferire finché non viene ricaricato."""


async def _leggi_file(coll: str, oid: ObjectId):
    """(metadati, contenuto) di un file GridFS, None se non esiste; Illeggibile se danneggiato. Non modifica nulla."""
    meta = await db[coll].find_one({"_id": oid})
    if not meta:
        return None
    lunghezza, pezzo = int(meta.get("length") or 0), int(meta.get("chunkSize") or 261120)
    attesi = -(-lunghezza // pezzo) if lunghezza else 0
    presenti = await db[coll[: -len(".files")] + ".chunks"].count_documents({"files_id": oid})
    if presenti < attesi:
        raise Illeggibile(f"mancano {attesi - presenti} pezzi su {attesi}")
    try:
        data = await (await _bucket(coll).open_download_stream(oid)).read()
    except Exception as e:  # CorruptGridFile, NoFile...
        raise Illeggibile(f"{type(e).__name__}: {e}")
    if len(data) != lunghezza:
        raise Illeggibile(f"contenuto di {len(data)} byte invece di {lunghezza}")
    return meta, data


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
    elif await _eliminato_dopo(coll, doc_id, ts):  # cancellato qui più di recente: non va fatto rinascere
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
    await _risolti(coll, doc_id)  # ora il file è integro qui: vecchi avvisi (anche "illeggibile") superati
    return True


@peer_router.put("/file")
async def put_file(request: Request, coll: str, doc_id: str, x_sync_token: str = Header(default=""), x_sync_nodo: str = Header(default="")):
    _check(x_sync_token)
    if not is_file_coll(coll):
        raise HTTPException(400, "Non è una collezione di file")
    info = json_util.loads(request.headers.get("X-Sync-File") or "{}")
    try:
        return {"salvato": await store_file(coll, doc_id, await request.body(), info, x_sync_nodo)}
    except ValueError as e:  # arrivato incompleto o con impronta diversa: chi invia riprova
        raise HTTPException(422, str(e))


def _bson(data) -> Response:
    """Serializza con bson.json_util per preservare datetime/bytes nei documenti."""
    return Response(json_util.dumps(data), media_type="application/json")


async def apply_changes(changes: list, scarto: float = 0, nodo: str = "", errori: list | None = None) -> int:
    """Applica modifiche ricevute con regola 'ultima modifica vince'. Ritorna quante applicate.
    `scarto`: di quanto l'orologio del peer è avanti rispetto al nostro. Un documento che non si salva
    finisce in `errori` e non ferma gli altri."""
    tok = set_origin("sync")
    n = 0
    try:
        for c in changes:
            try:
                n += await _applica_una(c, scarto, nodo)
            except Exception as e:  # noqa: BLE001
                logger.warning("sync: %s/%s non applicato: %s", c.get("coll"), c.get("doc_id"), e)
                if errori is not None:
                    errori.append({"coll": c.get("coll"), "doc_id": c.get("doc_id"), "motivo": f"{type(e).__name__}: {str(e)[:200]}"})
    finally:
        _origin_reset(tok)
    return n


async def _applica_una(c: dict, scarto: float, nodo: str) -> int:
    coll, did, ts = c["coll"], c["doc_id"], float(c.get("ts") or 0) - scarto
    if coll in ESCLUSE or not did or doc_escluso(coll, did):
        return 0
    if is_file_coll(coll):  # i contenuti viaggiano via /file; qui solo le cancellazioni
        if c["op"] == "delete":
            cur = await db[coll].find_one({"_id": ObjectId(did)}, {"_sync_ts": 1})
            if cur is None:
                await _risolti(coll, did)  # già assente: le segnalazioni su questo file non servono più
            elif float(cur.get("_sync_ts") or 0) <= ts:
                await _bucket(coll).delete(ObjectId(did))
                await _segna(coll, did, "delete", ts, nodo)
                await _risolti(coll, did)
                return 1
        return 0
    k = chiave(coll)
    cur = await db[coll].find_one({k: did}, {"_id": 0, "_sync_ts": 1})
    cur_ts = float((cur or {}).get("_sync_ts") or 0)
    if c.get("solo_se_manca") and cur is not None:  # documento senza data di modifica: si aggiunge solo se manca
        return 0
    if c["op"] == "delete":
        if cur is None:
            await _risolti(coll, did)
        elif cur_ts <= ts:
            await db[coll].delete_one({k: did})
            await _segna(coll, did, "delete", ts, nodo)
            await _risolti(coll, did)
            return 1
        return 0
    if cur is None and await _eliminato_dopo(coll, did, ts):  # eliminato qui dopo questa versione: vince la cancellazione
        return 0
    locali = campi_locali(coll, did)
    if locali:  # credenziali: si aggiornano i campi, restano i segnaposto env_* di questa installazione
        if cur is None or cur_ts < ts:
            await _applica_credenziali(coll, did, c.get("doc") or {}, locali, ts)
            await _segna(coll, did, "upsert", ts, nodo)
            return 1
        return 0
    if cur is not None and cur_ts >= ts:
        return 0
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
    return 1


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


TEMPORANEI = {408, 425, 429, 500, 502, 503, 504}


async def _rete(fn, *a, **kw):
    """Chiamata al server con 3 tentativi sugli errori temporanei (rete assente, timeout, server occupato)."""
    for i in range(3):
        try:
            r = await fn(*a, **kw)
        except httpx.TransportError:
            if i == 2:
                raise
        else:
            if r.status_code not in TEMPORANEI or i == 2:
                return r
        await asyncio.sleep(1 + 2 * i)


def _temporaneo(r) -> bool:
    return r.status_code in TEMPORANEI and r.status_code != 500


async def _problema(coll: str, did: str, direzione: str, motivo: str, illeggibile: bool):
    """Registra un elemento non sincronizzato (resta visibile in Impostazioni finché non va a buon fine)."""
    _ciclo["problemi"].append({"coll": coll, "doc_id": did, "illeggibile": illeggibile})
    n = now_ts()
    await db["_sync_problemi"].update_one({"coll": coll, "doc_id": did, "direzione": direzione},
                                          {"$set": {"motivo": motivo[:300], "illeggibile": illeggibile, "ultimo": n}, "$setOnInsert": {"primo": n}, "$inc": {"tentativi": 1}}, upsert=True)
    logger.warning("sync: %s %s/%s non sincronizzato: %s", direzione, coll, did, motivo)


async def _risolto(coll: str, did: str, direzione: str):
    await db["_sync_problemi"].delete_one({"coll": coll, "doc_id": did, "direzione": direzione})


async def _risolti(coll: str, did: str):
    """Elemento cancellato (o tornato integro): chiude le segnalazioni di invio e di ricezione di QUEL solo elemento."""
    await db["_sync_problemi"].delete_many({"coll": coll, "doc_id": did})


async def _eliminato_dopo(coll: str, did: str, ts: float) -> bool:
    """True se qui l'elemento risulta cancellato in un momento uguale o successivo a `ts` (ultima modifica vince)."""
    e = await db["_sync_log"].find_one({"coll": coll, "doc_id": did, "op": "delete"}, {"ts": 1})
    return bool(e) and float(e.get("ts") or 0) >= ts


async def _pulisci_problemi() -> int:
    """Chiude le segnalazioni di INVIO di elementi che qui non esistono più (cancellati: la cancellazione viaggia dal
    registro). Le ricezioni si verificano sul server in _riprova_ricezioni; gli errori reali restano."""
    chiusi = 0
    async for p in db["_sync_problemi"].find({"direzione": "invio"}, {"coll": 1, "doc_id": 1}):
        coll, did = p["coll"], p["doc_id"]
        if coll in ESCLUSE or doc_escluso(coll, did):
            esiste = False
        elif is_file_coll(coll):
            esiste = ObjectId.is_valid(did) and await db[coll].count_documents({"_id": ObjectId(did)}) > 0
            if esiste:  # esiste ancora: l'avviso resta solo se è DAVVERO danneggiato
                try:
                    await _leggi_file(coll, ObjectId(did))
                    # tornato integro (riparato qui): si chiude e si rimette in coda l'invio
                    await db["_sync_log"].update_one({"coll": coll, "doc_id": did}, {"$set": {"op": "upsert", "origin": "local", "seq": now_ts()},
                                                                                    "$unset": {"inviato": ""}, "$setOnInsert": {"ts": now_ts(), "nodo": ""}}, upsert=True)
                    esiste = False
                except Illeggibile:
                    pass
        else:
            esiste = await db[coll].count_documents({chiave(coll): did}) > 0
        if not esiste:
            await db["_sync_problemi"].delete_one({"_id": p["_id"]})
            chiusi += 1
    if chiusi:
        logger.info("sync: chiuse %d segnalazioni di elementi non più presenti", chiusi)
    return chiusi


async def _scarica_file(cl, peer: str, h: dict, coll: str, did: str, scarto: float) -> int:
    """Scarica un file dal server; un file rovinato o rifiutato viene segnalato senza fermare gli altri."""
    for tentativo in range(2):
        r = await _rete(cl.get, f"{peer}/api/sync/file", params={"coll": coll, "doc_id": did}, headers=h)
        if _temporaneo(r):
            r.raise_for_status()  # rete/server non disponibili: si ferma il giro e si riprova dopo
        if r.status_code == 404:
            await _risolto(coll, did, "ricezione")
            return 0
        if r.status_code != 200:
            await _problema(coll, did, "ricezione", f"il server ha risposto {r.status_code}: {r.text[:200]}", r.status_code == 422)
            return 0
        info = json_util.loads(r.headers.get("X-Sync-File") or "{}")
        info["_sync_ts"] = float(info.get("_sync_ts") or 0) - scarto
        try:
            salvato = await store_file(coll, did, r.content, info)
        except ValueError as e:  # arrivato incompleto: si riscarica una volta
            if tentativo == 0:
                continue
            await _problema(coll, did, "ricezione", str(e), False)
            return 0
        await _risolto(coll, did, "ricezione")
        return int(salvato)
    return 0


async def _pull_files(cl, peer: str, h: dict, changes: list, scarto: float = 0) -> int:
    """Scarica dal peer i file nuovi/modificati indicati nelle modifiche."""
    n = 0
    for c in changes:
        if is_file_coll(c["coll"]) and c["op"] == "upsert":
            n += await _scarica_file(cl, peer, h, c["coll"], c["doc_id"], scarto)
    return n


async def _invia_file(cl, peer: str, h: dict, coll: str, oid: ObjectId, scarto: float, solo_se_manca: bool = False) -> tuple:
    """Invia un file al server. Ritorna (salvati, esito) con esito ok | illeggibile | errore."""
    try:
        letto = await _leggi_file(coll, oid)
    except Illeggibile as e:
        await _problema(coll, str(oid), "invio", f"file illeggibile su questa postazione: {e}", True)
        return 0, "illeggibile"
    if not letto:  # cancellato nel frattempo: niente da inviare (la cancellazione viaggia dal registro)
        await _risolto(coll, str(oid), "invio")
        return 0, "ok"
    meta, data = letto
    info = {**_info_file(meta, data, scarto), "solo_se_manca": solo_se_manca}
    for tentativo in range(2):
        r = await _rete(cl.put, f"{peer}/api/sync/file", params={"coll": coll, "doc_id": str(oid)}, content=data,
                        headers={**h, "X-Sync-File": json_util.dumps(info), "Content-Type": "application/octet-stream"})
        if _temporaneo(r):
            r.raise_for_status()
        if r.status_code == 200:
            await _risolto(coll, str(oid), "invio")
            return int(bool(r.json().get("salvato"))), "ok"
        if r.status_code == 422 and tentativo == 0:  # arrivato rovinato: si rimanda una volta
            continue
        await _problema(coll, str(oid), "invio", f"il server ha risposto {r.status_code}: {r.text[:200]}", False)
        return 0, "errore"
    return 0, "errore"


async def _invia_modifiche(cl, peer: str, h: dict, payload: list) -> tuple:
    """Invia un blocco di modifiche; ritorna (applicate, codici rifiutati dal server)."""
    r = await _rete(cl.post, f"{peer}/api/sync/apply", content=json_util.dumps({"changes": payload}), headers={**h, "Content-Type": "application/json"})
    r.raise_for_status()
    body = r.json()
    rifiutati = set()
    for e in body.get("errori") or []:
        rifiutati.add((e["coll"], e["doc_id"]))
        await _problema(e["coll"], e["doc_id"], "invio", f"rifiutato dal server: {e.get('motivo')}", False)
    for c in payload:
        if (c["coll"], c["doc_id"]) in rifiutati:
            continue
        if c["op"] == "delete":  # cancellazione arrivata al server: chiuse invio e ricezione (anche dei file)
            await _risolti(c["coll"], c["doc_id"])
        elif not is_file_coll(c["coll"]):
            await _risolto(c["coll"], c["doc_id"], "invio")
    return int(body.get("applicate") or 0), rifiutati


def _origin_reset(tok):
    from sync_log import _origin
    _origin.reset(tok)


@peer_router.post("/apply")
async def apply_remote(request: Request, x_sync_token: str = Header(default=""), x_sync_nodo: str = Header(default="")):
    _check(x_sync_token)
    body = json_util.loads((await request.body()).decode() or "{}")
    errori: list = []
    n = await apply_changes(body.get("changes") or [], nodo=x_sync_nodo, errori=errori)
    return {"applicate": n, "errori": errori}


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
        r = await _rete(cl.get, f"{peer}/api/sync/snapshot", params={"coll": coll, "skip": skip}, headers=h)
        r = json_util.loads(r.raise_for_status().text)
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
                    n += (await _invia_file(cl, peer, h, coll, m["_id"], scarto, solo_se_manca=lts == 0))[0]
            continue
        k, skip = chiave(coll), 0
        while True:
            docs = await db[coll].find({k: {"$exists": True}}, {"_id": 0}).skip(skip).limit(PAGE).to_list(PAGE)
            if not docs:
                break
            payload = [{"coll": coll, "doc_id": d[k], "op": "upsert", "ts": float(d.get("_sync_ts") or 0) + scarto, "doc": filtra(coll, d[k], d),
                        **({"solo_se_manca": True} if not d.get("_sync_ts") else {})}
                       for d in docs if d.get(k) and not doc_escluso(coll, d.get(k))]
            if payload:
                n += (await _invia_modifiche(cl, peer, h, payload))[0]
            skip += len(docs)
            if len(docs) < PAGE:
                break
    return n


async def _verifica_file(cl, peer: str, h: dict) -> int:
    """Quanti file di questa postazione mancano ancora sul server (esclusi quelli illeggibili qui, che non si possono inviare)."""
    illeggibili = {(p["coll"], p["doc_id"]) async for p in db["_sync_problemi"].find({"direzione": "invio", "illeggibile": True})}
    mancanti = 0
    for coll in await db.list_collection_names():
        if is_file_coll(coll):
            remoti = await _mappa_remota(cl, peer, h, coll)
            mancanti += sum([1 async for m in db[coll].find({}, {"_id": 1}) if str(m["_id"]) not in remoti and (coll, str(m["_id"])) not in illeggibili])
    return mancanti


async def _riprova_ricezioni(cl, peer: str, h: dict, scarto: float) -> int:
    """Riprova gli elementi che in un giro precedente non è stato possibile ricevere."""
    n = 0
    for p in await db["_sync_problemi"].find({"direzione": "ricezione"}, {"_id": 0}).to_list(500):
        if p["coll"] in ESCLUSE or doc_escluso(p["coll"], p["doc_id"]):
            await _risolti(p["coll"], p["doc_id"])
            continue
        if is_file_coll(p["coll"]):
            n += await _scarica_file(cl, peer, h, p["coll"], p["doc_id"], scarto)
            continue
        r = await _rete(cl.get, f"{peer}/api/sync/doc", params={"coll": p["coll"], "doc_id": p["doc_id"]}, headers=h)
        if _temporaneo(r):
            r.raise_for_status()
        if r.status_code != 200:
            await _problema(p["coll"], p["doc_id"], "ricezione", f"il server ha risposto {r.status_code}", False)
            continue
        n += await _ricevi([json_util.loads(r.text)], scarto)
    return n


async def _ricevi(changes: list, scarto: float) -> int:
    """Applica modifiche ricevute; i documenti non salvati restano tra gli elementi da riprovare."""
    errori: list = []
    n = await apply_changes(changes, scarto, errori=errori)
    falliti = {(e["coll"], e["doc_id"]) for e in errori}
    for e in errori:
        await _problema(e["coll"], e["doc_id"], "ricezione", e["motivo"], False)
    for c in changes:
        if not is_file_coll(c["coll"]) and (c["coll"], c["doc_id"]) not in falliti:
            await _risolto(c["coll"], c["doc_id"], "ricezione")
    return n


_giro = asyncio.Lock()


async def sync_once(attendi: bool = False) -> dict:
    """Un giro di sincronizzazione. attendi=True («Sincronizza ora»): se un giro automatico è in corso lo aspetta e poi ne
    fa uno nuovo, così l'esito mostrato comprende anche le modifiche appena fatte."""
    if _giro.locked() and not attendi:
        return _stato
    async with _giro:
        return await _sync_once()


async def _sync_once() -> dict:
    peer = _peer()
    if not peer or not _token():
        return _stato
    _stato["in_corso"] = True
    _stato["ultimo_tentativo"] = now_ts()
    _ciclo.update(problemi=[], incompleto="")
    h = {"X-Sync-Token": _token(), "X-Sync-Nodo": _cfg["nodo"], "X-Sync-Nome": socket.gethostname()[:80]}
    inviati = ricevuti = 0
    try:
        await _pulisci_problemi()
        async with httpx.AsyncClient(timeout=120) as cl:
            s = await _state()
            scarto = await _misura_scarto(cl, peer, h)
            _stato["scarto_orologio"] = round(scarto)
            # 1) primo allineamento (riprende da dove si era fermato): prima tutto dal server, poi tutto da qui al server
            if not s.get("specchio_v4"):
                if not s.get("snap"):
                    s["snap"], s["pull_ts"] = {"start": now_ts() + scarto, "fatte": []}, None
                    await _save_state(s)
                snap = s["snap"]
                if snap.get("fatte") is not None:
                    r = await _rete(cl.get, f"{peer}/api/sync/collections", headers=h)
                    for coll in r.raise_for_status().json():
                        if coll in snap["fatte"]:
                            continue
                        skip = 0
                        while True:
                            r = json_util.loads((await _rete(cl.get, f"{peer}/api/sync/snapshot", params={"coll": coll, "skip": skip}, headers=h)).raise_for_status().text)
                            kk = r.get("key") or "id"
                            chg = [{"coll": coll, "doc_id": d[kk], "op": "upsert", "ts": float(d.get("_sync_ts") or 0), "doc": d} for d in r["docs"] if d.get(kk)]
                            ricevuti += await _pull_files(cl, peer, h, chg, scarto) if is_file_coll(coll) else await _ricevi(chg, scarto)
                            skip += len(r["docs"])
                            if not r["has_more"]:
                                break
                        snap["fatte"].append(coll)
                        await _save_state(s)
                    # ricezione completata: da qui in poi arrivano le modifiche successive all'inizio
                    await db["_sync_log"].update_many({"origin": {"$ne": "sync"}}, {"$set": {"inviato": True}})
                    s["pull_ts"], snap["fatte"] = snap["start"], None
                    await _save_state(s)
                prima = len(_ciclo["problemi"])
                inviati += await _invia_tutto(cl, peer, h, scarto)
                mancanti = await _verifica_file(cl, peer, h)
                bloccanti = [p for p in _ciclo["problemi"][prima:] if not p["illeggibile"]]
                if mancanti or bloccanti:
                    _ciclo["incompleto"] = f"allineamento iniziale non ancora completo ({mancanti} file mancanti sul server, {len(bloccanti)} elementi rifiutati): si riprova al prossimo giro"
                else:
                    s.pop("snap", None)
                    s["specchio_v3"] = s["specchio_v4"] = True
                    await _save_state(s)
            # 2) elementi non ricevuti nei giri precedenti, poi pull incrementale
            ricevuti += await _riprova_ricezioni(cl, peer, h, scarto)
            while True:
                r = json_util.loads((await _rete(cl.get, f"{peer}/api/sync/changes", params={"since": s["pull_ts"]}, headers=h)).raise_for_status().text)
                if r["changes"]:
                    ricevuti += await _ricevi(r["changes"], scarto) + await _pull_files(cl, peer, h, r["changes"], scarto)
                    s["pull_ts"] = max(c.get("seq") or c["ts"] for c in r["changes"])
                    await _save_state(s)
                if not r["has_more"]:
                    break
            # 3) push: ogni elemento viene segnato inviato solo se arrivato (o illeggibile qui); gli altri restano in coda
            saltati = 0
            while True:
                entries = await _da_inviare(saltati)
                if not entries:
                    break
                payload = [{**c, "ts": c["ts"] + scarto} for c in await _with_docs(entries)]  # ore sull'orologio del peer
                n, rifiutati = await _invia_modifiche(cl, peer, h, payload)
                inviati += n
                for e, c in zip(entries, payload):
                    esito = "ok"
                    if is_file_coll(c["coll"]) and c["op"] == "upsert":
                        k, esito = await _invia_file(cl, peer, h, c["coll"], ObjectId(c["doc_id"]), scarto)
                        inviati += k
                    if (c["coll"], c["doc_id"]) in rifiutati or esito == "errore":
                        saltati += 1
                        continue
                    # se nel frattempo è cambiato, resta da inviare
                    await db["_sync_log"].update_one({"coll": e["coll"], "doc_id": e["doc_id"], "ts": e["ts"]}, {"$set": {"inviato": True}})
                if len(entries) < PAGE:
                    break
        _stato["ultimo_ciclo"] = now_ts()
        _stato["ultimo_errore"] = ""
        await _pulisci_problemi()
        # contano solo i problemi ancora aperti a fine giro e toccati in questo giro (non quelli già risolti o chiusi)
        bloccanti = await db["_sync_problemi"].count_documents({"illeggibile": {"$ne": True}, "ultimo": {"$gte": _stato["ultimo_tentativo"]}})
        pend = await db["_sync_log"].count_documents({"origin": {"$ne": "sync"}, "inviato": {"$ne": True}})
        da_ricevere = await db["_sync_problemi"].count_documents({"direzione": "ricezione", "illeggibile": {"$ne": True}})
        if bloccanti or pend or da_ricevere or _ciclo["incompleto"]:
            _stato["esito"] = "incompleto"
            _stato["ultimo_errore"] = _ciclo["incompleto"] or f"{bloccanti or pend or da_ricevere} elementi non sincronizzati: si riprova al prossimo giro"
        else:  # tutto ciò che si può trasferire è allineato (i file rovinati all'origine restano segnalati)
            _stato["ultimo_ok"] = _stato["ultimo_ciclo"]
            _stato["esito"] = "avvisi" if await db["_sync_problemi"].count_documents({}) else "ok"
    except Exception as e:  # offline o server non raggiungibile: si riprova al prossimo giro, nulla viene perso
        _stato["esito"] = "errore"
        _stato["ultimo_errore"] = f"{type(e).__name__}: {str(e)[:200]}"
        logger.warning("sync: giro interrotto: %s", e)
    finally:
        _stato.update(in_corso=False, inviati=inviati, ricevuti=ricevuti)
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


@router.post("/problemi/elimina-file")
async def elimina_file_danneggiato(coll: str = Body(...), doc_id: str = Body(...)):
    """Solo su richiesta esplicita: elimina OVUNQUE (qui e, tramite sincronizzazione, sulle altre postazioni) un file
    GridFS segnalato come danneggiato. Un file integro non viene mai eliminato da qui."""
    if not is_file_coll(coll) or not ObjectId.is_valid(doc_id) or not await db["_sync_problemi"].find_one(
            {"coll": coll, "doc_id": doc_id, "illeggibile": True}):
        raise HTTPException(400, "Si possono eliminare solo i file segnalati come danneggiati")
    oid = ObjectId(doc_id)
    try:
        if await _leggi_file(coll, oid) is not None:
            await _risolti(coll, doc_id)
            raise HTTPException(409, "Il file qui è integro: non è stato eliminato (segnalazione chiusa)")
    except Illeggibile:
        pass
    if await db[coll].count_documents({"_id": oid}):
        await _bucket(coll).delete(oid)
    # cancellazione registrata come modifica locale: arriva al server e alle postazioni (vince se più recente, regola _sync_ts)
    n = now_ts()
    await db["_sync_log"].update_one({"coll": coll, "doc_id": doc_id}, {"$set": {"op": "delete", "ts": n, "seq": n, "origin": "local", "nodo": ""},
                                                                        "$unset": {"inviato": ""}}, upsert=True)
    await _risolti(coll, doc_id)
    logger.info("sync: file danneggiato %s/%s eliminato su richiesta", coll, doc_id)
    return {"ok": True}


@router.get("/stato")
async def stato():
    pend = await db["_sync_log"].count_documents({"origin": {"$ne": "sync"}, "inviato": {"$ne": True}}) if _peer() else 0
    postazioni = [] if _peer() else await db["_sync_nodi"].find({}, {"_id": 0}).sort("ultimo_contatto", -1).to_list(50)
    problemi = await db["_sync_problemi"].find({}, {"_id": 0}).sort("ultimo", -1).to_list(50)
    danneggiati = await db["_sync_problemi"].count_documents({"illeggibile": True})
    totale = await db["_sync_problemi"].count_documents({})
    return {**_stato, "peer": _peer(), "configurato": bool(_peer() and _token()), "token_presente": bool(_token()), "in_attesa_di_invio": pend,
            "postazioni": postazioni, "problemi": problemi, "problemi_totale": totale,
            # errori = da riprovare; danneggiati = file rovinati all'origine (non trasferibili); in_attesa = modifiche non ancora inviate
            "riepilogo": {"errori": totale - danneggiati, "danneggiati": danneggiati, "in_attesa": pend}}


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
    return await sync_once(attendi=True)
