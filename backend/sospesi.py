"""Annualità di rimessaggio non saldate negli anni precedenti, riportate nel conteggio dell'anno corrente."""
import re

from database import db


async def _anni_precedenti(doc: dict) -> dict:
    """anno -> scheda dello stesso cliente negli anni precedenti (collegamento di apertura anno, altrimenti stesso cognome e nome)."""
    anno = int(doc.get("anno") or 0)
    trovate, prec, visti = {}, doc.get("cliente_prec_id"), set()
    while prec and prec not in visti:
        visti.add(prec)
        p = await db.clienti.find_one({"id": prec}, {"_id": 0})
        if not p or int(p.get("anno") or 0) >= anno:
            break
        trovate[int(p["anno"])] = p
        prec = p.get("cliente_prec_id")
    cognome, nome = (doc.get("cognome") or "").strip(), (doc.get("nome") or "").strip()
    if cognome:
        q = {"cognome": {"$regex": f"^{re.escape(cognome)}$", "$options": "i"}, "nome": {"$regex": f"^{re.escape(nome)}$", "$options": "i"},
             "anno": {"$lt": anno}, "id": {"$ne": doc.get("id")}}
        per_anno: dict = {}
        async for c in db.clienti.find(q, {"_id": 0}):
            per_anno.setdefault(int(c.get("anno") or 0), []).append(c)
        for a, lista in per_anno.items():
            if a not in trovate and len(lista) == 1:  # con pi\u00f9 schede omonime nello stesso anno non si indovina
                trovate[a] = lista[0]
    return trovate


async def anni_in_sospeso(doc: dict) -> list:
    """Schede degli anni precedenti non saldate (dalla pi\u00f9 vecchia)."""
    if not doc.get("anno"):
        return []
    prec = await _anni_precedenti(doc)
    return [prec[a] for a in sorted(prec) if not prec[a].get("pagato")]


async def con_sospesi(doc: dict) -> dict:
    """Copia della scheda con le annualit\u00e0 in sospeso (usate dal conteggio a schermo, dal PDF e dalla proforma)."""
    from helpers import get_tariffe_doc
    from pdf_builders import conteggio_cliente
    sospesi = await anni_in_sospeso(doc)
    if not sospesi:
        return doc
    t = await get_tariffe_doc()
    out = []
    for s in sospesi:
        sezioni, totale = conteggio_cliente(s, t)
        if totale:
            out.append({"id": s["id"], "anno": int(s["anno"]), "sezioni": sezioni, "totale": totale})
    return {**doc, "_sospesi": out}


async def applica_saldo(doc: dict, pagato: bool, data_pagamento):
    """Saldare l'anno corrente salda anche le annualit\u00e0 in sospeso; togliere il saldo le riapre."""
    if pagato:
        for s in await anni_in_sospeso(doc):
            await db.clienti.update_one({"id": s["id"], "pagato": {"$ne": True}},
                                        {"$set": {"pagato": True, "data_pagamento": data_pagamento, "saldato_con": doc["id"]}})
    else:
        await db.clienti.update_many({"saldato_con": doc["id"]}, {"$set": {"pagato": False, "data_pagamento": None, "saldato_con": None}})
