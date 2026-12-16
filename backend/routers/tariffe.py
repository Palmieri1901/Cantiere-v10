"""Endpoints per Tariffe e listino prezzi."""
import io
from datetime import datetime, timezone, date
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image

from database import db, logger
from pdf_builders import listino_riferimento, listino_nota_finale
from listino_sync import aggiorna_conti_esterni
from models import Tariffe, TariffeUpdate
from helpers import get_tariffe_doc, serialize, calcola_costi, _euro

router = APIRouter()


@router.get("/tariffe", response_model=Tariffe)
async def get_tariffe():
    return await get_tariffe_doc()


@router.put("/tariffe", response_model=Tariffe)
async def update_tariffe(payload: TariffeUpdate):
    current = await get_tariffe_doc()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "servizi_extra" in updates:
        updates["servizi_extra"] = [
            {"nome": str(s.get("nome") or "").strip(), "unita": str(s.get("unita") or "forfait").strip(), "prezzo": float(s.get("prezzo") or 0),
             "settore": str(s.get("settore") or "").strip()}
            for s in updates["servizi_extra"] if str(s.get("nome") or "").strip()
        ]
    if "settori_extra" in updates:
        updates["settori_extra"] = list(dict.fromkeys(s.strip() for s in updates["settori_extra"] if str(s or "").strip()))
    new_data = current.model_dump()
    new_data.update(updates)
    new_data["updated_at"] = datetime.now(timezone.utc)
    t = Tariffe(**new_data)
    await db.tariffe.update_one({"id": "default"}, {"$set": serialize(t)}, upsert=True)
    try:
        sync = await aggiorna_conti_esterni(db, t.model_dump())
        logger.info(f"Listino aggiornato → conti esterni: {sync}")
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Aggiornamento conti esterni dal listino fallito: {e}")
    return t


@router.post("/tariffe/aggiorna-conti-esterni")
async def aggiorna_conti_esterni_ep():
    """Riallinea alle tariffe correnti le righe 'dal listino' di lavori e preventivi esterni non pagati."""
    t = await get_tariffe_doc()
    return await aggiorna_conti_esterni(db, t.model_dump())


@router.post("/tariffe/ricalcola")
async def ricalcola_costi_anno(anno: int):
    """Ricalcola i costi di tutti i clienti dell'anno indicato usando le tariffe correnti."""
    t = await get_tariffe_doc()
    clienti_docs = await db.clienti.find({"anno": anno}, {"_id": 0}).to_list(10000)
    aggiornati = 0
    for c in clienti_docs:
        try:
            auto_costi = calcola_costi(
                float(c.get("lunghezza") or 0),
                str(c.get("tipo_sosta") or "dentro"),
                t,
                float(c.get("potenza_motore") or 0),
                int(c.get("numero_candele") or 4),
                int(c.get("numero_termostati") or 1),
                bool(c.get("antivegetativa_attiva", True)),
                bool(c.get("girante_attivo", True)),
                float(c.get("litri_olio_motore") or 3.0),
                bool(c.get("lavaggio_inizio_attivo", True)),
                bool(c.get("lavaggio_fine_attivo", True)),
                bool(c.get("secondo_motore", False)),
                float(c.get("potenza_motore_2") or 0),
                float(c.get("litri_olio_motore_2") or 3.0),
                int(c.get("numero_candele_2") or 4),
                int(c.get("numero_termostati_2") or 1),
                bool(c.get("girante_2_attivo", True)),
                bool(c.get("scafo_sporco_attivo", False)),
                bool(c.get("copertura_attiva", False)),
                float(c.get("litri_olio_piede") or 1.0),
                float(c.get("litri_olio_piede_2") or 1.0),
                int(c.get("giorni_sosta_temporanea") or 0),
                str(c.get("destinazione_alaggio_varo") or "marina_di_campo"),
                bool(c.get("alaggio_varo_attivo", False)),
                int(c.get("numero_movimenti") or 1),
                bool(c.get("primo_motore_attivo", True)),
                str(c.get("tipo_motore") or "fuoribordo"),
                str(c.get("tipo_motore_2") or "fuoribordo"),
                bool(c.get("filtro_olio_attivo", True)),
                bool(c.get("anodi_interni_attivo", True)),
                bool(c.get("anodi_esterni_attivo", True)),
                bool(c.get("olio_piede_attivo", True)),
                bool(c.get("filtro_olio_2_attivo", True)),
                bool(c.get("anodi_interni_2_attivo", True)),
                bool(c.get("anodi_esterni_2_attivo", True)),
                bool(c.get("olio_piede_2_attivo", True)),
                bool(c.get("ingrassaggio_attivo", True)),
                bool(c.get("ingrassaggio_2_attivo", True)),
                c.get("larghezza_personalizzata") or None,
                fermo_lavaggio_attivo=bool(c.get("fermo_lavaggio_attivo", False)),
                smaltimento_attivo=c.get("smaltimento_attivo", True) is not False,
            )
            dettaglio_motore = {"m1": auto_costi.pop("ricambi_dettaglio", None), "m2": auto_costi.pop("ricambi_2_dettaglio", None)}

            override = bool(c.get("override_costi", False))
            manual_av = bool(c.get("alaggio_varo_attivo", False)) and str(c.get("destinazione_alaggio_varo")) == "altra"

            updates = {}
            for k, v in auto_costi.items():
                if override:
                    continue
                if manual_av and k in ("costo_alaggio", "costo_varo"):
                    continue
                updates[k] = v
            if not override:
                updates["motore_dettaglio_salvato"] = dettaglio_motore
            if updates:
                updates["updated_at"] = datetime.now(timezone.utc).isoformat()
                await db.clienti.update_one({"id": c["id"]}, {"$set": updates})
                aggiornati += 1
        except Exception as e:
            logger.warning(f"Ricalcolo cliente {c.get('id')} fallito: {e}")
    return {"ok": True, "anno": anno, "aggiornati": aggiornati, "totali": len(clienti_docs)}


@router.get("/tariffe/listino.pdf")
async def listino_prezzi_pdf():
    """Genera il listino prezzi ufficiale su carta intestata del cantiere."""
    t = await get_tariffe_doc()
    cantiere = await db.cantiere.find_one({"id": "default"}, {"_id": 0}) or {}

    buf = io.BytesIO()
    pdf = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm, topMargin=12*mm, bottomMargin=12*mm,
        title=f"Listino prezzi — {cantiere.get('nome') or 'Cantiere Nautico'}"
    )
    styles = getSampleStyleSheet()
    NAVY = colors.HexColor("#0F1B3D")
    TEAK = colors.HexColor("#B0562E")
    SAND = colors.HexColor("#F3EFE7")
    MUTED = colors.HexColor("#5B6478")

    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=18, textColor=NAVY, spaceAfter=1, leading=20)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=9, textColor=TEAK, spaceBefore=3, spaceAfter=1, leading=11)
    body = ParagraphStyle("body", parent=styles["Normal"], fontName="Helvetica", fontSize=8, textColor=NAVY, leading=10)
    tiny = ParagraphStyle("tiny", parent=styles["Normal"], fontName="Helvetica", fontSize=7, textColor=MUTED, leading=9)
    date_style = ParagraphStyle("date", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10, textColor=TEAK, leading=12)

    elems = []
    nome_cantiere = (cantiere.get("nome") or "CANTIERE NAUTICO").upper()
    contatti = " · ".join([x for x in [
        cantiere.get("indirizzo"),
        cantiere.get("telefono"),
        cantiere.get("email"),
        cantiere.get("piva") and f"P.IVA {cantiere['piva']}",
    ] if x])

    logo_b64 = cantiere.get("logo_base64")
    left_col = [Paragraph(f"<b>{nome_cantiere}</b>", h1), Paragraph(f"<font color='#5B6478' size=8>Listino prezzi · <b>{listino_riferimento()}</b></font>", body)]
    if cantiere.get("slogan"):
        left_col.append(Paragraph(f"<font color='#5B6478' size=8><i>{cantiere['slogan']}</i></font>", body))
    if contatti:
        left_col.append(Spacer(1, 1*mm))
        left_col.append(Paragraph(f"<font color='#5B6478' size=8>{contatti}</font>", body))

    if logo_b64:
        try:
            import base64 as _b64
            raw = _b64.b64decode(logo_b64.split(",")[-1] if "," in logo_b64 else logo_b64)
            img = Image(io.BytesIO(raw), width=42*mm, height=32*mm, kind="proportional")
            img.hAlign = "LEFT"
            header_tbl = Table([[img, left_col]], colWidths=[46*mm, 134*mm])
        except Exception:
            header_tbl = Table([[left_col, ""]], colWidths=[150*mm, 30*mm])
    else:
        header_tbl = Table([[left_col, ""]], colWidths=[150*mm, 30*mm])
    header_tbl.setStyle(TableStyle([
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("ALIGN", (0,0), (0,0), "LEFT"),
        ("LEFTPADDING", (0,0), (-1,-1), 0),
        ("TOPPADDING", (0,0), (-1,-1), 0),
        ("BOTTOMPADDING", (0,0), (-1,-1), 0),
    ]))
    elems.append(header_tbl)
    elems.append(Spacer(1, 2*mm))

    sep = Table([[""]], colWidths=[180*mm], rowHeights=[1.5])
    sep.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), TEAK)]))
    elems.append(sep)
    elems.append(Spacer(1, 2*mm))

    title_tbl = Table([[
        Paragraph("<b>LISTINO PREZZI</b> · <font color='#5B6478' size=8>Tariffario in vigore</font>", h1),
        Paragraph(f"Data emissione · <font size=12 color='#B0562E'>{date.today().strftime('%d/%m/%Y')}</font>", date_style),
    ]], colWidths=[110*mm, 70*mm])
    title_tbl.setStyle(TableStyle([
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("ALIGN", (1,0), (1,0), "RIGHT"),
        ("TOPPADDING", (0,0), (-1,-1), 0),
        ("BOTTOMPADDING", (0,0), (-1,-1), 0),
    ]))
    elems.append(title_tbl)
    elems.append(Spacer(1, 2*mm))

    groups = [
        ("SOSTA", [
            ("Sosta al coperto", "sosta_dentro_per_metro", "€ / mq / anno"),
            ("Sosta su piazzale (fuori)", "sosta_fuori_per_metro", "€ / mq / anno"),
            ("Sosta temporanea", "sosta_temporanea_giornaliera", "€ / mq / giorno"),
            ("Movimentazione (fuori sede)", "costo_movimentazione_per_metro", "€ / metro"),
            ("Taccaggio (fuori sede)", "costo_taccaggio_per_metro", "€ / metro"),
        ]),
        ("ALAGGIO & VARO · MARINA DI CAMPO", [
            ("Alaggio · fino a 5 m", "alaggio_fino_5m", "forfait"),
            ("Alaggio · oltre 5 m", "alaggio_oltre_5m_per_metro", "forfait"),
            ("Varo · fino a 5 m", "varo_fino_5m", "forfait"),
            ("Varo · oltre 5 m", "varo_oltre_5m_per_metro", "forfait"),
        ]),
        ("ALAGGIO & VARO · MARCIANA MARINA", [
            ("Alaggio · fino a 5 m", "alaggio_fino_5m_mm", "forfait"),
            ("Alaggio · oltre 5 m", "alaggio_oltre_5m_mm", "forfait"),
            ("Varo · fino a 5 m", "varo_fino_5m_mm", "forfait"),
            ("Varo · oltre 5 m", "varo_oltre_5m_mm", "forfait"),
        ]),
        ("COPERTURA & TRATTAMENTI SCAFO", [
            ("Copertura", "copertura_per_metro", "€ / mq"),
            ("Antivegetativa", "antivegetativa_per_metro", "€ / mq"),
            ("Maggiorazione scafo sporco", "maggiorazione_scafo_sporco_per_metro", "€ / metro"),
            ("Lavaggio inizio stagione", "costo_lavaggio_inizio_stagione", "€ / metro"),
            ("Lavaggio fine stagione", "costo_lavaggio_fine_stagione", "€ / metro"),
            ("Smaltimento rifiuti", "costo_smaltimento_rifiuti", "per barca"),
        ]),
        ("MANODOPERA GENERICA", [
            ("Manodopera oraria (riparazioni e interventi)", "costo_orario_manodopera", "€ / ora"),
        ]),
        ("MANODOPERA MOTORE FUORIBORDO", [
            ("Manodopera · 2-15 HP", "motore_labor_2_15hp", "forfait"),
            ("Manodopera · 16-40 HP", "motore_labor_fino_40hp", "forfait"),
            ("Manodopera · 41-150 HP", "motore_labor_40_150hp", "forfait"),
            ("Manodopera · oltre 150 HP", "motore_labor_oltre_150hp", "forfait"),
        ]),
        ("MANODOPERA MOTORE ENTROBORDO", [
            ("Manodopera entrobordo (qualsiasi HP)", "motore_labor_entrobordo", "forfait unico"),
        ]),
        ("FERMO E LAVAGGIO MOTORE (INVERNAGGIO)", [
            ("Fermo e lavaggio motore (invernaggio) fuoribordo", "costo_fermo_lavaggio_fuoribordo", "per motore"),
            ("Fermo e lavaggio motore (invernaggio) entrobordo", "costo_fermo_lavaggio_entrobordo", "per motore"),
        ]),
        ("RICAMBI & MATERIALI", [
            ("Girante", "costo_girante", "cad."),
            ("Olio motore", "costo_olio_motore", "€ / litro"),
            ("Filtro olio", "costo_filtro_olio", "cad."),
            ("Candela", "costo_candela", "cad."),
            ("Termostato", "costo_termostato", "cad."),
            ("Olio piede", "costo_olio_piede", "€ / litro"),
            ("Kit anodi interni", "costo_anodi_interni", "forfait"),
            ("Kit anodi esterni", "costo_anodi_esterni", "forfait"),
            ("Ingrassaggio completo", "costo_ingrassaggio", "forfait"),
        ]),
    ]

    tariffe_dict = t.model_dump()
    extra = [s for s in (tariffe_dict.get("servizi_extra") or []) if str(s.get("nome") or "").strip()]
    # voci aggiunte: nel settore del listino corrispondente, in un settore nuovo o in «Altri servizi»
    pdf_settore = {"sosta": "SOSTA", "alaggio & varo": "ALAGGIO & VARO", "copertura & antivegetativa": "COPERTURA & TRATTAMENTI SCAFO",
                   "lavaggi stagionali": "COPERTURA & TRATTAMENTI SCAFO", "manodopera generica": "MANODOPERA GENERICA",
                   "manodopera motore fuoribordo (per potenza hp)": "MANODOPERA MOTORE FUORIBORDO",
                   "manodopera motore entrobordo": "MANODOPERA MOTORE ENTROBORDO", "ricambi motore": "RICAMBI & MATERIALI"}
    per_titolo = {g[0]: g[1] for g in groups}
    for i, s in enumerate(extra):
        sett = str(s.get("settore") or "").strip()
        titolo = pdf_settore.get(sett.lower(), sett.upper()) if sett else "ALTRI SERVIZI"
        if titolo not in per_titolo:
            per_titolo[titolo] = []
            groups.append((titolo, per_titolo[titolo]))
        per_titolo[titolo].append((str(s["nome"]).strip(), f"__extra_{i}", str(s.get("unita") or "forfait")))
        tariffe_dict[f"__extra_{i}"] = float(s.get("prezzo") or 0)
    col_w = [52*mm, 20*mm, 17*mm]
    group_tables = []
    for titolo, voci in groups:
        rows = [["VOCE", "UNITÀ", "IMPORTO"]]
        for label, key, unit in voci:
            val = tariffe_dict.get(key, 0) or 0
            rows.append([Paragraph(label, body), unit, _euro(float(val))])
        tbl = Table(rows, colWidths=col_w)
        n = len(rows) - 1
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), NAVY),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE", (0,0), (-1,0), 6.5),
            ("ALIGN", (2,0), (2,-1), "RIGHT"),
            ("ALIGN", (1,0), (1,-1), "CENTER"),
            ("FONTNAME", (0,1), (-1,n), "Helvetica"),
            ("FONTSIZE", (0,1), (-1,n), 7.5),
            ("TEXTCOLOR", (0,1), (-1,n), NAVY),
            ("ROWBACKGROUNDS", (0,1), (-1,n), [colors.white, SAND]),
            ("LINEBELOW", (0,1), (-1,n), 0.3, colors.HexColor("#D9D9D9")),
            ("TOPPADDING", (0,0), (-1,-1), 0.8),
            ("BOTTOMPADDING", (0,0), (-1,-1), 0.8),
            ("LEFTPADDING", (0,0), (-1,-1), 4),
            ("RIGHTPADDING", (0,0), (-1,-1), 4),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ]))
        group_tables.append((len(rows) + 2, [Paragraph(titolo, h2), tbl]))

    # Distribuzione su due colonne bilanciate per altezza (così il listino resta in un foglio A4)
    left, right, hl, hr = [], [], 0, 0
    for weight, flow in group_tables:
        if hl <= hr:
            left += flow; hl += weight
        else:
            right += flow; hr += weight
    two_col = Table([[left, right]], colWidths=[90*mm, 90*mm])
    two_col.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "TOP"), ("LEFTPADDING", (0,0), (-1,-1), 0), ("RIGHTPADDING", (0,0), (0,0), 3*mm), ("RIGHTPADDING", (1,0), (1,0), 0), ("TOPPADDING", (0,0), (-1,-1), 0)]))
    elems.append(two_col)

    elems.append(Spacer(1, 2*mm))
    elems.append(Paragraph(
        f"Prezzi al netto di IVA salvo diversa indicazione · Listino di riferimento: {listino_riferimento()} · "
        f"Per preventivi personalizzati contattare {cantiere.get('telefono') or cantiere.get('email') or 'il cantiere'}.",
        tiny
    ))
    elems.extend(listino_nota_finale())

    pdf.build(elems)
    buf.seek(0)
    filename = f"listino_prezzi_{date.today().strftime('%Y%m%d')}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
