"""Capitaneria: comunicazione di prosecuzione attività (art. 68, 2° comma, Codice della Navigazione) — Allegato 3."""
import base64
import io
import logging
import os
import secrets
import uuid
from datetime import datetime, timezone
from html import escape
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from database import db

router = APIRouter(prefix="/capitaneria/art68", tags=["Capitaneria art. 68"])
cron_router = APIRouter(prefix="/api/cron")
logger = logging.getLogger("art68")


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
    # Modello v2: Segnalazione Certificata di Inizio Attività (ex art. 68 C.N.) — PDF compilabile ufficiale
    modello: str = "v1"
    autorita: str = ""
    codice_fiscale: str = ""
    email: str = ""
    pec: str = ""
    tipo_comunicazione: str = "rinnovo"
    ora_inizio: str = ""
    data_inizio: str = ""
    porto: str = ""
    procedimenti_antimafia: str = ""
    procedimenti_penali: str = ""
    sicurezza: str = ""
    rspp_nome: str = ""
    rspp_nato_a: str = ""
    rspp_prov: str = ""
    rspp_nato_il: str = ""
    medico_nome: str = ""
    medico_nato_a: str = ""
    medico_prov: str = ""
    medico_nato_il: str = ""
    rls_nome: str = ""
    rls_nato_a: str = ""
    rls_prov: str = ""
    rls_nato_il: str = ""


class Art68(Art68In):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    anno: int = 0
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def _anno(p: Art68In) -> int:
    for v in (p.valida_anno, p.data_inizio[:4], p.data[:4]):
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


async def stato_rinnovo() -> dict:
    """A dicembre: manca la comunicazione valida per l'anno dopo (va fatta entro il 31/12). Da gennaio a marzo: manca quella dell'anno in corso."""
    oggi = datetime.now(ZoneInfo("Europe/Rome"))
    if oggi.month == 12:
        anno, ritardo = oggi.year + 1, False
    elif oggi.month <= 3 and await db.capitaneria_art68.count_documents({"anno": {"$lt": oggi.year}}):
        anno, ritardo = oggi.year, True
    else:
        return {"mostra": False}
    if await db.capitaneria_art68.count_documents({"anno": anno}):
        return {"mostra": False, "anno": anno}
    giorni = (datetime(anno - 1, 12, 31).date() - oggi.date()).days
    return {"mostra": True, "anno": anno, "scadenza": f"31/12/{anno - 1}", "giorni": giorni, "ritardo": ritardo}


@router.get("/promemoria")
async def promemoria():
    return await stato_rinnovo()


async def _invia_promemoria(run_id: str):
    try:
        s = await stato_rinnovo()
        if not s.get("mostra"):
            return
        oggi = datetime.now(ZoneInfo("Europe/Rome")).strftime("%Y-%m-%d")
        st = await db.app_settings.find_one({"id": "art68_promemoria"}, {"_id": 0}) or {}
        if st.get("ultimo_invio") == oggi:
            return
        from auth import _email_amministratore
        from email_service import send_email
        to = await _email_amministratore()
        if not to:
            return
        brand = escape(os.environ.get("EMAIL_FROM_NAME", "Gestionale GEBnautica"))
        testo = (f"Era da fare entro il <b>{s['scadenza']}</b>: è in ritardo." if s["ritardo"]
                 else f"Va fatta entro il <b>{s['scadenza']}</b> (mancano {s['giorni']} giorni).")
        html = ("<div style=\"font-family:Arial,Helvetica,sans-serif;font-size:14px;color:#334155;line-height:1.6\">"
                f"<div style=\"font-size:20px;font-weight:600;color:#0f172a\">{brand}</div>"
                f"<h2 style=\"color:#0f172a\">Promemoria: prosecuzione attività art. 68 per il {s['anno']}</h2>"
                f"<p>Non risulta ancora la comunicazione alla Capitaneria di Porto di Portoferraio valida per il {s['anno']}. {testo}</p>"
                "<p>Apri il gestionale → Comunicazione Capitaneria → «Prosecuzione attività art. 68» → «Nuova comunicazione»: "
                "i dati dell'ultima comunicazione sono già compilati.</p></div>")
        await send_email(to=to, subject=f"{brand} — Promemoria comunicazione art. 68 ({s['anno']})", html=html, fallback_proxy=True)
        await db.app_settings.update_one({"id": "art68_promemoria"}, {"$set": {"id": "art68_promemoria", "ultimo_invio": oggi, "run_id": run_id}}, upsert=True)
    except Exception as e:  # noqa: BLE001
        logger.error(f"Promemoria art. 68 non inviato: {str(e)[:150]}")


_cron_runs: set = set()


@cron_router.post("/art68-promemoria")
async def cron_promemoria(request: Request, bg: BackgroundTasks):
    auth = request.headers.get("Authorization", "")
    tok = auth[7:] if auth.startswith("Bearer ") else ""
    if not tok or not secrets.compare_digest(tok, os.environ["WEBHOOK_CRON_SECRET"]):
        raise HTTPException(401, "Non autorizzato")
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        body = {}
    if not isinstance(body, dict):
        raise HTTPException(400, "Body non valido")
    run_id = request.headers.get("X-Webhook-Id") or body.get("run_id") or str(uuid.uuid4())
    if run_id in _cron_runs:
        return {"ok": True, "duplicate": True}
    _cron_runs.add(run_id)
    bg.add_task(_invia_promemoria, run_id)
    return {"ok": True, "accepted": True}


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


MODELLO_V2 = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "art68_modello.pdf")


def _gma(v: str) -> tuple:
    v = (v or "").strip()
    for fmt, s in (("%Y-%m-%d", v[:10]), ("%d/%m/%Y", v)):
        try:
            d = datetime.strptime(s, fmt)
            return d.strftime("%d"), d.strftime("%m"), d.strftime("%Y")
        except ValueError:
            continue
    return "", "", ""


def _campi_v2(c: dict) -> dict:
    """Valori dei campi del modulo ufficiale compilabile (nomi dei campi come nel PDF della Capitaneria)."""
    s = lambda k: str(c.get(k) or "").strip()  # noqa: E731
    v = {
        "luogo autorità marittima": s("autorita"), "cognome e nome": s("sottoscritto"), "comune di nascita": s("nato_a"),
        "provincia di nascita": s("nato_prov"), "comune di residenza": s("residente_a"), "provincia di residenza": s("residente_prov"),
        "indrizzo di residenza": s("via"), "numero civico di residenza": s("civico"), "codice fiscale": s("codice_fiscale"),
        "denominazione società / ditta": s("societa"), "partita iva o codice fiscale società / ditta": s("piva_cf"),
        "comune sede legale società / ditta": s("sede_legale"), "provincia sede legale società / ditta": s("sede_prov"),
        "indirizzo sede legale società / ditta": s("sede_via"), "numero civico sede legale società / ditta": s("sede_civico"),
        "numero telefono società / ditta": s("telefono"), "indrizzio email società / ditta": s("email"), "indirizzo PEC società / ditta": s("pec"),
        "specificare attività da svolgere": s("attivita"), "orario inizio attività": s("ora_inizio"), "porto in cui si svolge attività": s("porto"),
        "indicare il nominativo dei soggetti con procedimenti pendenti e la relativa situazione giuridica o cause ostative": s("procedimenti_antimafia"),
        "indicare il nominativo dei soggetti con procedimenti penali pendenti e le risultanze dei rispettivi casellari dei carichi pendenti e casellario giudiziale": s("procedimenti_penali"),
        "cognome e nome responsabile servizio prevenzione e protezione": s("rspp_nome"), "comune di nascita responsabile servizio prevenzione e protezione": s("rspp_nato_a"),
        "provincia di nascita responsabile servizio prevenzione e protezione": s("rspp_prov"),
        "cognome e nome medico competente": s("medico_nome"), "comune di nascita medico competente": s("medico_nato_a"),
        "provincia di nascita medico competente": s("medico_prov"),
        "cognome e nome rappresentante dei lavoratori per la sicurezza": s("rls_nome"), "comune di nascita  rappresentante dei lavoratori per la sicurezza": s("rls_nato_a"),
        "provincia di nascita  rappresentante dei lavoratori per la sicurezza": s("rls_prov"),
    }
    luogo_data = ", ".join(x for x in (s("luogo"), "/".join(_gma(s("data"))) if s("data") else "") if x)
    v["Luogo e data"] = luogo_data
    for pre, k in (("di nascita", "nato_il"), ("inizio attività", "data_inizio")):
        g, m, a = _gma(s(k))
        v.update({f"giorno {pre}": g, f"mese {pre}": m, f"anno {pre}": a})
    for suf, k, sp in (("responsabile servizio prevenzione e protezione", "rspp_nato_il", " "), ("medico competente", "medico_nato_il", ""),
                       ("rappresentante dei lavoratori per la sicurezza", "rls_nato_il", " ")):
        g, m, a = _gma(s(k))
        doppio = " " if suf.startswith("rappresentante") else ""
        v.update({f"giorno di nascita {doppio}{suf}": g, f"mese di nascita {doppio}{suf}": m, f"anno {sp}di nascita {doppio}{suf}": a})
    q = s("qualita").lower()
    if q in ("titolare", "legale rappresentante"):
        v["In qualità di"] = f"/{q}"
    if s("tipo_comunicazione") in ("inizio", "rinnovo"):
        v["comunicazione"] = f"/{s('tipo_comunicazione')}"
    if s("sicurezza") == "A":
        v["sub A - aver adempiuto agli obblighi di sicurezza"] = "/Sì"
    elif s("sicurezza") == "B":
        v["sub B - di non essere soggetto agli obblighi di sicurezza"] = "/Sì"
    return v


# Caselle in cui la scritta può crescere fino a riempire lo spazio (corpo massimo in pt)
ADATTA = {"partita iva o codice fiscale società / ditta": 11.5, "codice fiscale": 11.5}


def _pdf_v2(c: dict, timbro: Optional[bytes], appiattito: bool) -> bytes:
    """Compila il PDF ufficiale: resta modificabile (campi digitali) oppure appiattito per l'archivio annuale."""
    from pypdf import PdfReader, PdfWriter
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    w = PdfWriter(clone_from=MODELLO_V2)
    campi = {k: val for k, val in _campi_v2(c).items() if val}
    from pypdf.generic import NameObject, TextStringObject
    pulsanti = {k: v for k, v in campi.items() if str(v).startswith("/")}
    for p in w.pages:  # stato di caselle e pulsanti (impostato a mano: pypdf appiattisce i radio con lo stesso nome XObject)
        for a in p.get("/Annots") or []:
            a = a.get_object()
            par = a.get("/Parent")
            nome = a.get("/T") or (par.get_object().get("/T") if par else None)
            if nome in pulsanti and "/AP" in a:
                stati = list(a["/AP"].get("/N", {}).keys())
                a[NameObject("/AS")] = NameObject(pulsanti[nome] if pulsanti[nome] in stati else "/Off")
                (par.get_object() if par and not a.get("/T") else a)[NameObject("/V")] = NameObject(pulsanti[nome])
    testi = {k: v for k, v in campi.items() if k not in pulsanti}
    from reportlab.pdfbase.pdfmetrics import stringWidth
    for p in w.pages:  # scritta ridotta quanto basta per stare nella casella (campi su una riga)
        for a in p.get("/Annots") or []:
            a = a.get_object()
            nome, r = a.get("/T"), a.get("/Rect")
            if nome in testi and r is not None and float(r[3]) - float(r[1]) < 25:
                larghezza = float(r[2]) - float(r[0]) - 5
                testo_w = stringWidth(str(testi[nome]), "Helvetica", 1) or 1
                corpo = max(4.5, min(ADATTA.get(nome, 9.0), larghezza / testo_w))
                a[NameObject("/DA")] = TextStringObject(f"/Helv {corpo:.1f} Tf 0 g")
    for p in w.pages:
        w.update_page_form_field_values(p, testi, auto_regenerate=False, flatten=appiattito)
        if appiattito:
            for i, a in enumerate(p.get("/Annots") or []):
                a = a.get_object()
                par = a.get("/Parent")
                ft = a.get("/FT") or (par.get_object().get("/FT") if par else None)
                n = (a.get("/AP") or {}).get("/N")
                if ft == "/Btn" and n is not None:
                    n = n.get_object()
                    s = n.get(a.get("/AS", "/Off")) if "/Type" not in n else n
                    if s is not None:
                        r = a["/Rect"]
                        w._add_apstream_object(p, s.get_object(), f"Btn{i}", float(r[0]), float(r[1]))
    if appiattito:
        w.remove_annotations(subtypes="/Widget")
        w._root_object.pop("/AcroForm", None)
    else:
        w.set_need_appearances_writer(True)
    if timbro and c.get("con_timbro", True):
        ultima = w.pages[-1]
        pw, ph = float(ultima.mediabox.width), float(ultima.mediabox.height)
        ir = ImageReader(io.BytesIO(timbro))
        iw, ih = ir.getSize()
        lw = 190.0
        lh = min(lw * ih / iw if iw else 90.0, 95.0)
        lw = lh * iw / ih if iw and ih else lw
        buf = io.BytesIO()
        cv = canvas.Canvas(buf, pagesize=(pw, ph))
        cv.drawImage(ir, 408 - lw / 2, 262 - lh / 2 + 8, width=lw, height=lh, mask="auto")
        cv.save()
        buf.seek(0)
        ultima.merge_page(PdfReader(buf).pages[0])
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def _unisci(docs: list, timbro: Optional[bytes]) -> io.BytesIO:
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter()
    for c in docs:
        raw = _pdf_v2(c, timbro, True) if c.get("modello") == "v2" else _pdf([c], timbro, "art. 68").getvalue()
        w.append(PdfReader(io.BytesIO(raw)))
    out = io.BytesIO()
    w.write(out)
    out.seek(0)
    return out


@router.get("/anno/{anno}/pdf")
async def pdf_anno(anno: int):
    docs = await db.capitaneria_art68.find({"anno": anno}, {"_id": 0}).sort("data", 1).to_list(500)
    if not docs:
        raise HTTPException(404, f"Nessuna comunicazione nel {anno}")
    return _risposta(_unisci(docs, await _timbro()), f"Prosecuzione_art68_{anno}.pdf")


@router.get("/{cid}/pdf")
async def pdf_singola(cid: str):
    c = await db.capitaneria_art68.find_one({"id": cid}, {"_id": 0})
    if not c:
        raise HTTPException(404, "Comunicazione non trovata")
    if c.get("modello") == "v2":
        return _risposta(io.BytesIO(_pdf_v2(c, await _timbro(), False)), f"SCIA_art68_{c.get('anno')}.pdf")
    return _risposta(_pdf([c], await _timbro(), "Prosecuzione attività art. 68"), f"Prosecuzione_art68_{c.get('anno')}.pdf")
