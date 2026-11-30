"""Registro vendite motori Suzuki per anno, con report ricavi a schermo e PDF."""
import io
import uuid
from datetime import datetime, timezone
from html import escape
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from database import db
from routers.suzuki import _NO_CACHE, _logo_flowable

router = APIRouter(prefix="/suzuki/vendite", tags=["Suzuki vendite"])
MESI = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno", "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"]


class VenditaIn(BaseModel):
    data: str
    modello_id: Optional[str] = ""
    modello: str
    codice: Optional[str] = ""
    matricola: str
    prezzo_pubblico: float = 0       # listino al pubblico, IVA inclusa
    prezzo_vendita: float            # prezzo di vendita, IVA inclusa
    costo: float = 0                 # prezzo d'acquisto concessionario, IVA esclusa
    contributo: float = 0            # contributo casa madre, IVA esclusa
    note: Optional[str] = ""


class Vendita(VenditaIn):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    anno: int = 0
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


async def _iva() -> float:
    c = await db.cantiere.find_one({"id": "default"}, {"_id": 0, "iva_percentuale": 1}) or {}
    return float(c.get("iva_percentuale") or 22)


def _calcola(v: dict, iva: float) -> dict:
    imponibile = round(float(v.get("prezzo_vendita") or 0) / (1 + iva / 100), 2)
    ricavo = round(imponibile - float(v.get("costo") or 0) + float(v.get("contributo") or 0), 2)
    return {**v, "imponibile": imponibile, "ricavo": ricavo}


async def _valida(p: VenditaIn, vid: Optional[str] = None) -> dict:
    try:
        anno = datetime.strptime(p.data[:10], "%Y-%m-%d").year
    except ValueError:
        raise HTTPException(400, "Data non valida")
    if not p.modello.strip() or not p.matricola.strip():
        raise HTTPException(400, "Modello e matricola sono obbligatori")
    if p.prezzo_vendita <= 0:
        raise HTTPException(400, "Inserisci il prezzo di vendita")
    mat = p.matricola.strip().upper()
    doppia = await db.suzuki_vendite.find_one({"matricola": mat, "id": {"$ne": vid}}, {"_id": 0, "data": 1})
    if doppia:
        raise HTTPException(409, f"Matricola {mat} già registrata (vendita del {doppia['data']})")
    return {**p.model_dump(), "matricola": mat, "modello": p.modello.strip(), "data": p.data[:10], "anno": anno}


async def _elenco(anno: int) -> list:
    iva = await _iva()
    docs = await db.suzuki_vendite.find({"anno": anno}, {"_id": 0}).sort("data", -1).to_list(5000)
    return [_calcola(d, iva) for d in docs]


def _riepilogo(vendite: list) -> dict:
    tot = lambda rows, k: round(sum(float(r.get(k) or 0) for r in rows), 2)  # noqa: E731
    mesi = []
    for i, nome in enumerate(MESI, 1):
        rows = [v for v in vendite if int(v["data"][5:7]) == i]
        if rows:
            mesi.append({"mese": i, "nome": nome, "n": len(rows), "fatturato": tot(rows, "prezzo_vendita"), "imponibile": tot(rows, "imponibile"),
                         "costo": tot(rows, "costo"), "contributo": tot(rows, "contributo"), "ricavo": tot(rows, "ricavo")})
    imp = tot(vendite, "imponibile")
    ric = tot(vendite, "ricavo")
    return {"n": len(vendite), "fatturato": tot(vendite, "prezzo_vendita"), "imponibile": imp, "costo": tot(vendite, "costo"),
            "contributo": tot(vendite, "contributo"), "ricavo": ric, "margine_perc": round(ric / imp * 100, 1) if imp else 0, "mesi": mesi}


async def crea_indici():
    await db.suzuki_vendite.create_index("matricola")
    await db.suzuki_vendite.create_index("anno")


@router.get("/anni")
async def anni():
    rows = await db.suzuki_vendite.aggregate([{"$group": {"_id": "$anno", "n": {"$sum": 1}}}, {"$sort": {"_id": -1}}]).to_list(100)
    return [{"anno": r["_id"], "n": r["n"]} for r in rows if r["_id"]]


@router.get("")
async def elenco(anno: int):
    vendite = await _elenco(anno)
    return {"anno": anno, "vendite": vendite, "riepilogo": _riepilogo(vendite)}


@router.post("")
async def crea(p: VenditaIn):
    v = Vendita(**(await _valida(p)))
    await db.suzuki_vendite.insert_one(v.model_dump())
    return _calcola(v.model_dump(), await _iva())


@router.put("/{vid}")
async def modifica(vid: str, p: VenditaIn):
    if not await db.suzuki_vendite.find_one({"id": vid}, {"_id": 0, "id": 1}):
        raise HTTPException(404, "Vendita non trovata")
    upd = {**(await _valida(p, vid)), "updated_at": datetime.now(timezone.utc).isoformat()}
    await db.suzuki_vendite.update_one({"id": vid}, {"$set": upd})
    return _calcola(await db.suzuki_vendite.find_one({"id": vid}, {"_id": 0}), await _iva())


@router.delete("/{vid}")
async def elimina(vid: str):
    res = await db.suzuki_vendite.delete_one({"id": vid})
    if not res.deleted_count:
        raise HTTPException(404, "Vendita non trovata")
    return {"ok": True}


def _eur(v) -> str:
    s = f"{float(v or 0):,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " €"


@router.get("/report.pdf")
async def report_pdf(anno: int):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    vendite = await _elenco(anno)
    r = _riepilogo(vendite)
    c = await db.cantiere.find_one({"id": "default"}, {"_id": 0}) or {}
    st_s = ParagraphStyle("s", fontName="Helvetica", fontSize=8.5, leading=11, textColor=colors.HexColor("#475569"))
    st_t = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=15, leading=19, spaceAfter=2)
    st_h = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=11, leading=14, spaceBefore=6, spaceAfter=4)
    intest = [Paragraph(f"<b>{escape(c.get('nome') or '')}</b>", ParagraphStyle("c", fontName="Helvetica", fontSize=11, leading=14))]
    if c.get("piva"):
        intest.append(Paragraph(f"P.IVA {escape(c['piva'])}", st_s))
    head = Table([[_logo_flowable(45, 16) or "", intest]], colWidths=[50 * mm, None])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))

    def tabella(rows, widths, tot_row=False, num_from=1):
        t = Table(rows, colWidths=widths, repeatRows=1)
        stile = [("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                 ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                 ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")), ("ALIGN", (num_from, 0), (-1, -1), "RIGHT"),
                 ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")])]
        if tot_row:
            stile += [("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#e2e8f0"))]
        t.setStyle(TableStyle(stile))
        return t

    sintesi = tabella([["Motori venduti", "Fatturato (IVA incl.)", "Imponibile", "Costo acquisto", "Contributi", "Ricavo", "Margine"],
                       [str(r["n"]), _eur(r["fatturato"]), _eur(r["imponibile"]), _eur(r["costo"]), _eur(r["contributo"]), _eur(r["ricavo"]), f"{r['margine_perc']}%"]],
                      [39 * mm] * 7, num_from=0)
    mesi = [["Mese", "Motori", "Fatturato", "Imponibile", "Costo", "Contributi", "Ricavo"]] + \
        [[m["nome"], str(m["n"]), _eur(m["fatturato"]), _eur(m["imponibile"]), _eur(m["costo"]), _eur(m["contributo"]), _eur(m["ricavo"])] for m in r["mesi"]] + \
        [["Totale", str(r["n"]), _eur(r["fatturato"]), _eur(r["imponibile"]), _eur(r["costo"]), _eur(r["contributo"]), _eur(r["ricavo"])]]
    st_c = ParagraphStyle("c8", fontName="Helvetica", fontSize=8.5, leading=10)
    det = [["Data", "Modello", "Matricola", "Listino", "Vendita", "Imponibile", "Costo", "Ricavo"]] + \
        [[datetime.strptime(v["data"], "%Y-%m-%d").strftime("%d/%m/%Y"), Paragraph(escape(v["modello"]), st_c), v["matricola"], _eur(v.get("prezzo_pubblico")),
          _eur(v["prezzo_vendita"]), _eur(v["imponibile"]), _eur(v.get("costo")), _eur(v["ricavo"])] for v in sorted(vendite, key=lambda x: x["data"])]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title=f"Report vendite Suzuki {anno}")
    corpo = [head, Spacer(1, 5 * mm), Paragraph(f"Report vendite motori Suzuki · {anno}", st_t),
             Paragraph(f"Aggiornato al {datetime.now().strftime('%d/%m/%Y %H:%M')} · Ricavo = imponibile - costo d'acquisto + contributi casa madre", st_s),
             Spacer(1, 4 * mm), sintesi]
    if vendite:
        corpo += [Paragraph("Per mese", st_h), tabella(mesi, [39 * mm] * 7, tot_row=True),
                  Paragraph("Dettaglio vendite", st_h), tabella(det, [24 * mm, 70 * mm, 39 * mm, 28 * mm, 28 * mm, 28 * mm, 28 * mm, 28 * mm], num_from=3)]
    else:
        corpo.append(Paragraph("Nessuna vendita registrata in questo anno.", st_s))
    doc.build(corpo)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf",
                             headers={"Content-Disposition": f'inline; filename="Report_vendite_Suzuki_{anno}.pdf"', **_NO_CACHE})
