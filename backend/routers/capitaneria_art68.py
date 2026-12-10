"""Capitaneria: comunicazione di prosecuzione attività (art. 68, 2° comma, Codice della Navigazione) — Allegato 3."""
import base64
import io
import uuid
from datetime import datetime, timezone
from html import escape
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from database import db

router = APIRouter(prefix="/capitaneria/art68", tags=["Capitaneria art. 68"])


class Art68In(BaseModel):
    sottoscritto: str = ""
    nato_a: str = ""
    nato_prov: str = ""
    nato_il: str = ""
    residente_a: str = ""
    residente_prov: str = ""
    via: str = ""
    civico: str = ""
    telefono: str = ""
    qualita: str = "Titolare"
    societa: str = ""
    piva_cf: str = ""
    sede_legale: str = ""
    sede_prov: str = ""
    sede_via: str = ""
    sede_civico: str = ""
    iscrizione_data: str = ""
    attivita: str = ""
    aree: str = ""
    protocollo_n: str = ""
    protocollo_data: str = ""
    autorizzata_il: str = ""
    per_anno: str = ""
    variazioni: bool = False
    variazioni_data: str = ""
    luogo: str = ""
    data: str = ""
    valida_anno: str = ""
    con_timbro: bool = True


class Art68(Art68In):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    anno: int = 0
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def _anno(p: Art68In) -> int:
    for v in (p.valida_anno, p.data[:4]):
        if str(v).strip().isdigit():
            return int(str(v).strip())
    return datetime.now().year


@router.get("")
async def elenco():
    return await db.capitaneria_art68.find({}, {"_id": 0}).sort([("anno", -1), ("data", -1)]).to_list(1000)


@router.get("/ultima")
async def ultima():
    """Ultima comunicazione salvata, per ricompilare la nuova con gli stessi dati."""
    return await db.capitaneria_art68.find_one({}, {"_id": 0}, sort=[("created_at", -1)]) or {}


@router.post("")
async def crea(p: Art68In):
    doc = Art68(**p.model_dump(), anno=_anno(p)).model_dump()
    await db.capitaneria_art68.insert_one(doc)
    doc.pop("_id", None)
    return doc


@router.put("/{cid}")
async def modifica(cid: str, p: Art68In):
    upd = {**p.model_dump(), "anno": _anno(p), "updated_at": datetime.now(timezone.utc).isoformat()}
    r = await db.capitaneria_art68.update_one({"id": cid}, {"$set": upd})
    if not r.matched_count:
        raise HTTPException(404, "Comunicazione non trovata")
    return await db.capitaneria_art68.find_one({"id": cid}, {"_id": 0})


@router.delete("/{cid}")
async def elimina(cid: str):
    r = await db.capitaneria_art68.delete_one({"id": cid})
    if not r.deleted_count:
        raise HTTPException(404, "Comunicazione non trovata")
    return {"ok": True}


def _d(v: str) -> str:
    try:
        return datetime.strptime(v[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except (ValueError, TypeError):
        return v or ""


def _story(c: dict, timbro: Optional[bytes]) -> list:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image, Paragraph, Spacer, Table, TableStyle

    base = ParagraphStyle("b", fontName="Times-Roman", fontSize=11.5, leading=17, alignment=TA_JUSTIFY)
    dx = ParagraphStyle("dx", parent=base, alignment=TA_RIGHT, leading=14)
    ce = ParagraphStyle("ce", parent=base, alignment=TA_CENTER, leading=14)
    pic = ParagraphStyle("p", parent=base, fontSize=8, leading=10, alignment=TA_CENTER)

    def v(k, minimo=14):
        t = escape(str(c.get(k) or "").strip())
        return f"<u><b>{t}</b></u>" if t else "_" * minimo

    def dt(k):
        return v(k) if not _d(c.get(k) or "") else f"<u><b>{_d(c[k])}</b></u>"

    box = lambda on: "<b>[ X ]</b>" if on else "[&nbsp;&nbsp;&nbsp;&nbsp;]"  # noqa: E731
    sede_prov = f" ({v('sede_prov', 4)})"
    s = [
        Paragraph("<font size=9><u>SCRIVERE CHIARO ED IN STAMPATELLO</u></font>", base),
        Paragraph("<font size=9>A<font size=7>LLEGATO</font> 3<br/><u><font size=7>IN CARTA SEMPLICE</font></u></font>", dx),
        Spacer(1, 4 * mm),
        Table([["", Paragraph("Alla&nbsp;&nbsp;&nbsp;C<font size=9>APITANERIA DI</font> P<font size=9>ORTO</font><br/>"
                               "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Sezione Tecnica<br/>"
                               "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;57037 – Portoferraio", ParagraphStyle("a", parent=base, leading=15))]],
              colWidths=[95 * mm, None]),
        Spacer(1, 7 * mm),
        Paragraph("<b>P<font size=10>ROSECUZIONE</font> A<font size=10>TTIVITA'</font></b>", ce),
        Paragraph("C<font size=9>OMUNICAZIONE AI</font> S<font size=9>ENSI DELL'</font>A<font size=9>RT</font>. 68, 2° C<font size=9>OMMA, DEL</font> "
                  "C<font size=9>ODICE DELLA</font> N<font size=9>AVIGAZIONE, NELL'</font>A<font size=9>MBITO</font> D<font size=9>EMANIALE</font> "
                  "M<font size=9>ARITTIMO DEL</font> C<font size=9>OMPARTIMENTO DI</font> P<font size=9>ORTOFERRAIO CON</font> "
                  "E<font size=9>SCLUSIONE DEI</font> P<font size=9>ORTI DI</font> P<font size=9>ORTOFERRAIO</font>, R<font size=9>IO</font> "
                  "M<font size=9>ARINA</font>, C<font size=9>AVO</font>, M<font size=9>ARINA DI</font> C<font size=9>AMPO</font>.", ce),
        Spacer(1, 7 * mm),
        Paragraph(f"Il sottoscritto/a {v('sottoscritto', 30)}, nato/a a {v('nato_a', 20)} ({v('nato_prov', 4)}) il {dt('nato_il')} "
                  f"e residente a {v('residente_a', 24)} ({v('residente_prov', 4)}) in via {v('via', 30)} n° {v('civico', 5)}, "
                  f"recapito telefonico {v('telefono', 14)}, in qualità di {v('qualita', 18)} della Società/Ditta {v('societa', 30)} "
                  f"con P.I./C.F.: {v('piva_cf', 18)}, avente Sede Legale a {v('sede_legale', 20)}{sede_prov} in via {v('sede_via', 30)} "
                  f"n° {v('sede_civico', 5)}, iscritto/a nei registri di cui all'art. 68, 2° comma, del Codice della Navigazione, in data {dt('iscrizione_data')}", base),
        Spacer(1, 6 * mm),
        Paragraph("<b><u>C O M U N I C A</u></b>", ce),
        Spacer(1, 5 * mm),
        Paragraph(f"La prosecuzione dell'attività di {v('attivita', 40)} da svolgere nell'ambito delle aree {v('aree', 40)} "
                  f"con dati descritti al Vostro protocollo n° {v('protocollo_n', 10)} in data {dt('protocollo_data')}, relativi all'esercizio "
                  f"già autorizzata il giorno {dt('autorizzata_il')} per l'anno {v('per_anno', 8)}, ai sensi dell'art. 68, 2° comma, del Codice della Navigazione.", base),
        Spacer(1, 4 * mm),
        Paragraph("A tal fine, consapevole che le dichiarazioni mendaci e la falsità negli atti sono puniti ai sensi del vigente Codice Penale "
                  "e delle Leggi Speciali vigenti in materia, dichiara:", base),
        Spacer(1, 2 * mm),
        Paragraph(f"{box(not c.get('variazioni'))} che non sono intervenute variazioni rispetto a quanto precedentemente comunicato a codesta "
                  "Autorità Marittima all'atto della prima iscrizione nel Registro di cui all'articolo 68 del Codice della Navigazione;", base),
        Spacer(1, 2 * mm),
        Paragraph(f"{box(c.get('variazioni'))} che sono intervenute variazioni rispetto a quanto precedentemente comunicato a codesta Autorità "
                  "Marittima all'atto della prima iscrizione nel Registro di cui all'articolo 68 del codice della navigazione, come da comunicazione "
                  f"in data {dt('variazioni_data') if c.get('variazioni') else '_' * 14}", base),
        Spacer(1, 5 * mm),
        Paragraph("Dichiaro altresì di impegnarmi a comunicare tempestivamente ogni variazione intervenuta successivamente alla presente dichiarazione.", base),
        Spacer(1, 8 * mm),
    ]
    firma = [Paragraph("Firma", ce)]
    if timbro and c.get("con_timbro", True):
        ir = ImageReader(io.BytesIO(timbro))
        w, h = ir.getSize()
        lw = 62 * mm
        firma.append(Image(io.BytesIO(timbro), width=lw, height=min(lw * h / w, 34 * mm) if w else 30 * mm, kind="proportional"))
    else:
        firma += [Spacer(1, 14 * mm), Paragraph("_" * 34, ce)]
    luogo = Table([[Paragraph(v("luogo", 20), ce), Paragraph(dt("data"), ce)], [Paragraph("<i>(luogo)</i>", pic), Paragraph("<i>(data)</i>", pic)]],
                  colWidths=[45 * mm, 40 * mm])
    sx = [luogo, Spacer(1, 16 * mm), Paragraph(f"Valida per tutto l'anno {v('valida_anno', 8)}", ParagraphStyle("l", parent=base, alignment=0))]
    t = Table([[sx, firma]], colWidths=[95 * mm, None])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TEXTCOLOR", (0, 0), (-1, -1), colors.black)]))
    s.append(t)
    return s


async def _timbro() -> Optional[bytes]:
    t = (await db.app_settings.find_one({"id": "scanner_timbro"}, {"_id": 0}) or {}).get("immagine") or ""
    try:
        return base64.b64decode(t.split(",", 1)[-1]) if t else None
    except ValueError:
        return None


def _pdf(docs: list, timbro: Optional[bytes], titolo: str) -> io.BytesIO:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepInFrame, PageBreak, SimpleDocTemplate

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=18 * mm, topMargin=14 * mm, bottomMargin=12 * mm, title=titolo)
    story = []
    for i, c in enumerate(docs):
        if i:
            story.append(PageBreak())
        story.append(KeepInFrame(doc.width, doc.height, _story(c, timbro), mode="shrink"))
    doc.build(story)
    buf.seek(0)
    return buf


def _risposta(buf: io.BytesIO, nome: str) -> StreamingResponse:
    return StreamingResponse(buf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{nome}"', "Cache-Control": "no-store"})


@router.get("/anno/{anno}/pdf")
async def pdf_anno(anno: int):
    docs = await db.capitaneria_art68.find({"anno": anno}, {"_id": 0}).sort("data", 1).to_list(500)
    if not docs:
        raise HTTPException(404, f"Nessuna comunicazione nel {anno}")
    return _risposta(_pdf(docs, await _timbro(), f"Prosecuzione attività art. 68 – {anno}"), f"Prosecuzione_art68_{anno}.pdf")


@router.get("/{cid}/pdf")
async def pdf_singola(cid: str):
    c = await db.capitaneria_art68.find_one({"id": cid}, {"_id": 0})
    if not c:
        raise HTTPException(404, "Comunicazione non trovata")
    return _risposta(_pdf([c], await _timbro(), "Prosecuzione attività art. 68"), f"Prosecuzione_art68_{c.get('anno')}.pdf")
