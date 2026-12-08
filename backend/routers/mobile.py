"""API pubbliche per l'app dipendenti (PWA / Android). Autenticazione via header X-Api-Key."""
from datetime import datetime, timedelta, timezone
from typing import List
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from database import db
from iva_utils import iva_fornitori, prezzo_ivato
from routers.dipendenti import hash_key, inserisci_pending

router = APIRouter(prefix="/api/mobile")


async def get_dipendente(x_api_key: str = Header(default="")) -> dict:
    if not x_api_key:
        raise HTTPException(401, "Chiave mancante")
    dip = await db.dipendenti.find_one({"key_hash": hash_key(x_api_key)}, {"_id": 0, "key_hash": 0})
    if not dip or not dip.get("attivo", True):
        raise HTTPException(401, "Chiave non valida o disattivata")
    await db.dipendenti.update_one({"id": dip["id"]}, {"$set": {"ultimo_accesso": datetime.now(timezone.utc).isoformat()}})
    return dip


class LavoriBatch(BaseModel):
    lavori: List[dict]


@router.get("/me")
async def me(dip: dict = Depends(get_dipendente)):
    cant = await db.cantiere.find_one({"id": "default"}, {"_id": 0, "nome": 1}) or {}
    return {"id": dip["id"], "nome": dip["nome"], "cantiere": cant.get("nome", "Gestionale GEBnautica"), "funzioni": dip.get("funzioni")}


def richiede(funzione: str):
    """Dependency: il dipendente deve avere la funzione abilitata (None = tutte)."""
    async def _check(dip: dict = Depends(get_dipendente)):
        f = dip.get("funzioni")
        if f is not None and funzione not in f:
            raise HTTPException(403, "Funzione non abilitata per questo dipendente")
        return dip
    return _check


@router.get("/clienti")
async def clienti(dip: dict = Depends(get_dipendente)):
    docs = await db.clienti.find({}, {"_id": 0, "id": 1, "nome": 1, "cognome": 1, "tipo_barca": 1, "lunghezza": 1, "anno": 1, "posto_barca": 1, "memo": 1}).to_list(5000)
    # un solo record per persona: scheda dell'anno corrente se esiste, altrimenti la più vicina
    anno_corr = datetime.now().year
    best = {}
    for d in docs:
        k = (d.get("cognome", "").strip().lower(), d.get("nome", "").strip().lower())
        dist = abs(int(d.get("anno") or 0) - anno_corr) + (0 if int(d.get("anno") or 0) <= anno_corr else 0.5)
        if k not in best or dist < best[k][0]:
            best[k] = (dist, d)
    out = sorted((v[1] for v in best.values()), key=lambda d: (d.get("cognome", ""), d.get("nome", "")))
    esterni = await db.clienti_esterni.find({}, {"_id": 0, "id": 1, "nome": 1}).sort("nome", 1).to_list(2000)
    out += [{"id": e["id"], "cognome": e["nome"], "nome": "", "tipo_barca": "Cliente esterno", "anno": anno_corr, "esterno": True} for e in esterni]
    noti = {(d.get("cognome", "").strip().lower(), d.get("nome", "").strip().lower()) for d in out}
    ana = await db.anagrafica.find({}, {"_id": 0, "id": 1, "nome": 1, "cognome": 1, "ragione_sociale": 1}).sort("cognome", 1).to_list(5000)
    for a in ana:
        k = ((a.get("cognome") or "").strip().lower(), (a.get("nome") or "").strip().lower())
        if k in noti or (((a.get("cognome") or "") + " " + (a.get("nome") or "")).strip().lower(), "") in noti:
            continue
        out.append({"id": f"ana:{a['id']}", "cognome": a.get("cognome") or a.get("ragione_sociale") or "", "nome": a.get("nome") or "", "tipo_barca": "Anagrafica generale", "anno": anno_corr, "anagrafica": True})
    return out


@router.get("/articoli")
async def articoli(dip: dict = Depends(get_dipendente)):
    """Listino per i dipendenti: niente giacenze né prezzi netti, solo prezzo al pubblico IVA inclusa."""
    docs = await db.articoli.find({}, {"_id": 0, "id": 1, "codice": 1, "barcode": 1, "nome": 1, "categoria": 1, "fornitore_id": 1, "unita": 1, "unita_misura": 1, "prezzo_listino": 1, "prezzo_listino_ivato": 1}).sort("nome", 1).to_list(5000)
    forn = {f["id"]: f.get("nome", "") for f in await db.fornitori.find({}, {"_id": 0, "id": 1, "nome": 1}).to_list(1000)}
    iva_map = await iva_fornitori()
    out = []
    for d in docs:
        ivato = prezzo_ivato(d, iva_map)
        out.append({"id": d["id"], "codice": d.get("codice", ""), "barcode": d.get("barcode", ""), "nome": d.get("nome", ""), "categoria": d.get("categoria", ""),
                    "fornitore": forn.get(d.get("fornitore_id") or "", ""), "unita": d.get("unita") or d.get("unita_misura") or "", "prezzo_pubblico": ivato})
    return out


@router.get("/tariffe")
async def tariffe_mobile(dip: dict = Depends(get_dipendente)):
    t = await db.tariffe.find_one({}, {"_id": 0})
    return t or {}


@router.post("/lavori")
async def invia_lavori(payload: LavoriBatch, dip: dict = Depends(get_dipendente)):
    # I dipendenti non possono variare i prezzi: gli articoli di magazzino prendono il prezzo di listino al momento dell'approvazione
    for lav in payload.lavori:
        for a in lav.get("articoli") or []:
            a.pop("prezzo_unitario", None)
    nuovi = await inserisci_pending(payload.lavori, dip, "api")
    return {"ok": True, "ricevuti": len(payload.lavori), "nuovi": nuovi}


CAMPI_CODA = ("client_uid", "cliente_id", "cliente_nome", "nuovo_cliente", "data", "tipo", "descrizione", "ore", "materiali",
              "articoli_magazzino", "articoli_liberi", "inviato", "inviato_at", "via_qr", "modificato_at", "created_at")


@router.put("/coda")
async def salva_copia_coda(payload: LavoriBatch, dip: dict = Depends(get_dipendente)):
    """Copia sul server dell'elenco Invii del telefono, per ritrovarlo se l'app viene reinstallata."""
    lavori = [{k: x.get(k) for k in CAMPI_CODA if k in x} for x in payload.lavori if x.get("client_uid")][:1000]
    await db.mobile_coda.update_one({"dipendente_id": dip["id"]}, {"$set": {"dipendente_id": dip["id"], "dipendente_nome": dip.get("nome", ""), "lavori": lavori,
                                     "updated_at": datetime.now(timezone.utc).isoformat()}}, upsert=True)
    return {"ok": True, "salvati": len(lavori)}


@router.get("/coda")
async def recupera_coda(dip: dict = Depends(get_dipendente)):
    """Elenco Invii da ripristinare: la copia del telefono più i lavori che il cantiere ha già ricevuto da questo dipendente."""
    copia = await db.mobile_coda.find_one({"dipendente_id": dip["id"]}, {"_id": 0}) or {}
    lavori = list(copia.get("lavori") or [])
    ricevuti = await db.lavori_pending.find({"dipendente_id": dip["id"], "created_at": {"$gte": (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()}},
                                            {"_id": 0}).sort("created_at", -1).to_list(150)
    per_uid = {x["client_uid"]: x for x in lavori}
    for r in ricevuti:
        x = per_uid.get(r["client_uid"])
        if x:
            x.update({"inviato": True, "inviato_at": x.get("inviato_at") or r.get("created_at")})
            continue
        nuovo = {k: r.get(k) for k in CAMPI_CODA if k in r}
        nuovo.update({"inviato": True, "inviato_at": r.get("created_at")})
        lavori.append(nuovo)
    lavori.sort(key=lambda x: (x.get("data") or "", x.get("inviato_at") or x.get("created_at") or ""), reverse=True)
    lavori.sort(key=lambda x: bool(x.get("inviato")))
    return {"lavori": lavori, "copia_del": copia.get("updated_at")}


LISTINI_PUBBLICI = {
    "gommoni": ("gommoni", "listino_pdf", "Listino_gommoni_GEB.pdf"),
    "accessori": ("gommoni", "accessori_pdf", "Listino_accessori_gommoni.pdf"),
    "suzuki": ("suzuki", "listino_pdf", "Listino_motori_Suzuki.pdf"),
    "magazzino": ("magazzino", "listino_pdf", "Listino_magazzino.pdf"),
}


@router.get("/listini")
async def listini_mobile(dip: dict = Depends(get_dipendente)):
    return [{"tipo": "gommoni", "titolo": "Gommoni GEB", "desc": "Listino pubblico modelli"},
            {"tipo": "accessori", "titolo": "Accessori gommoni", "desc": "Listino accessori per serie"},
            {"tipo": "suzuki", "titolo": "Motori Suzuki", "desc": "Listino pubblico fuoribordo"},
            {"tipo": "magazzino", "titolo": "Ricambi magazzino", "desc": "Prezzi al pubblico IVA inclusa"}]


@router.get("/listini/{tipo}.pdf")
async def listino_mobile_pdf(tipo: str, dip: dict = Depends(get_dipendente)):
    import importlib
    if tipo not in LISTINI_PUBBLICI:
        raise HTTPException(404, "Listino non disponibile")
    modulo, fn, nome = LISTINI_PUBBLICI[tipo]
    resp = await getattr(importlib.import_module(f"routers.{modulo}"), fn)()
    resp.headers["Content-Disposition"] = f'inline; filename="{nome}"'
    return resp
