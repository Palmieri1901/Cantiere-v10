"""Costruttori PDF: preventivo singolo + storico multi-anno.

Contengono unicamente logica di rendering ReportLab. Nessun accesso a MongoDB.
"""
import io
import re
import base64 as _b64
from datetime import date, datetime
from reportlab.lib.pagesizes import A4

SOTTOTITOLI_VOCI = {"costo_lavaggio_inizio": "coperta e gavoni", "costo_lavaggio_fine": "coperta, gavoni, scafo, piede motore"}
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage
from xml.sax.saxutils import escape

from helpers import _euro, tariffa_fermo_lavaggio
from models import Tariffe


VOCI_RICAMBI = (("girante", "Girante"), ("olio_motore", "Olio motore"), ("filtro_olio", "Filtro olio"), ("candele", "Candele"),
                ("termostati", "Termostato"), ("olio_piede", "Olio piede"), ("anodi_interni", "Kit anodi interni"),
                ("anodi_esterni", "Kit anodi esterni"), ("ingrassaggio", "Ingrassaggio"), ("fermo_lavaggio", "Fermo e lavaggio motore (invernaggio)"))


def importi_ricambi_da_tariffe(doc: dict, t: Tariffe, sfx: str = "") -> dict:
    """Importi dei ricambi di un motore ricalcolati con le tariffe attuali (stessa logica di calcola_costi)."""
    g = lambda k: doc.get(f"{k}{sfx}")  # noqa: E731
    on = lambda k: doc.get(f"{k}{sfx}_attivo") is not False  # noqa: E731
    litri = float(g("litri_olio_motore") if g("litri_olio_motore") is not None else 3.0)
    litri_piede = float(g("litri_olio_piede") if g("litri_olio_piede") is not None else 1.0)
    nc, nt = int(g("numero_candele") or 0), int(g("numero_termostati") or 0)
    tipo = doc.get(f"tipo_motore{sfx}") or "fuoribordo"
    imp = {"girante": t.costo_girante if on("girante") else 0, "olio_motore": litri * t.costo_olio_motore,
           "filtro_olio": t.costo_filtro_olio if on("filtro_olio") else 0, "candele": nc * t.costo_candela,
           "termostati": nt * t.costo_termostato, "olio_piede": litri_piede * t.costo_olio_piede if on("olio_piede") else 0,
           "anodi_interni": t.costo_anodi_interni if on("anodi_interni") else 0, "anodi_esterni": t.costo_anodi_esterni if on("anodi_esterni") else 0,
           "ingrassaggio": t.costo_ingrassaggio if on("ingrassaggio") else 0,
           "fermo_lavaggio": tariffa_fermo_lavaggio(t, tipo) if doc.get("fermo_lavaggio_attivo") else 0}
    return {k: round(float(v), 2) for k, v in imp.items()}


def _righe_un_motore(doc: dict, t: Tariffe, sfx: str, tipo: str, manod: float, ric_tot: float):
    """Voci di un motore (voce, q.tà, prezzo unitario, importo) esattamente come addebitate.
    Usa il dettaglio salvato al momento del calcolo; se manca lo ricalcola dalle tariffe.
    Restituisce None se le voci non tornano col totale salvato (non si inventano righe)."""
    g = lambda k: doc.get(f"{k}{sfx}")  # noqa: E731
    litri = float(g("litri_olio_motore") if g("litri_olio_motore") is not None else 3.0)
    litri_piede = float(g("litri_olio_piede") if g("litri_olio_piede") is not None else 1.0)
    nc, nt = int(g("numero_candele") or 0), int(g("numero_termostati") or 0)
    qta = {"olio_motore": (litri, f"{litri:g} L"), "candele": (nc, str(nc)), "termostati": (nt, str(nt)), "olio_piede": (litri_piede, f"{litri_piede:g} L")}
    salvato = (doc.get("motore_dettaglio_salvato") or {}).get("m2" if sfx else "m1")
    if salvato:
        importi = {k: round(float(v or 0), 2) for k, v in salvato.items()}
    else:
        importi = importi_ricambi_da_tariffe(doc, t, sfx)
    righe = [{"voce": "Manodopera motore", "qta_txt": "", "qta": 1, "unit": manod, "importo": manod}] if manod else []
    for k, voce in VOCI_RICAMBI:
        imp = importi.get(k, 0)
        if abs(imp) < 0.01:
            continue
        q, q_txt = qta.get(k, (1, "1"))
        righe.append({"voce": voce, "qta_txt": q_txt, "qta": q or 1, "unit": round(imp / q, 4) if q else imp, "importo": imp})
    if ric_tot is not None and abs(round(sum(r["importo"] for r in righe) - manod - float(ric_tot), 2)) >= 0.01:
        return None
    return righe


def dettaglio_motori(doc: dict, t: Tariffe) -> list:
    """Dettaglio della manutenzione motore per PDF e proforma: uno o due motori con voci e importi.
    Lista vuota se il dettaglio non torna col totale salvato: allora si mostra solo il totale."""
    manod, ric = float(doc.get("costo_manodopera_motore") or 0), float(doc.get("costo_ricambi_totale") or 0)
    manod2, ric2 = float(doc.get("costo_manodopera_motore_2") or 0), float(doc.get("costo_ricambi_motore_2_totale") or 0)
    due = bool(doc.get("secondo_motore"))
    if not (manod > 0 or ric > 0 or manod2 > 0 or ric2 > 0):
        return []
    out = []
    if doc.get("primo_motore_attivo") is not False and (manod or ric):
        r1 = _righe_un_motore(doc, t, "", doc.get("tipo_motore") or "fuoribordo", manod, ric)
        if r1 is None:
            return []
        out.append({"titolo": "1° Motore" if due else "Motore", "potenza": float(doc.get("potenza_motore") or 0),
                    "righe": r1, "subtotale": round(sum(x["importo"] for x in r1), 2)})
    if due and (manod2 or ric2):
        r2 = _righe_un_motore(doc, t, "_2", doc.get("tipo_motore_2") or "fuoribordo", manod2, ric2)
        if r2 is None:
            return []
        out.append({"titolo": "2° Motore", "potenza": float(doc.get("potenza_motore_2") or 0),
                    "righe": r2, "subtotale": round(sum(x["importo"] for x in r2), 2)})
    tot_doc = round(float(doc.get("costo_manutenzione_motore") or 0), 2)
    if tot_doc and abs(tot_doc - sum(m["subtotale"] for m in out)) >= 0.01:
        return []
    return out


def _data_it(v: str) -> str:
    v = (v or "")[:10]
    return "/".join(reversed(v.split("-"))) if re.match(r"^\d{4}-\d{2}-\d{2}$", v) else v


def conteggio_cliente(doc: dict, t: Tariffe) -> tuple:
    """Lista unica dei costi: voci rimessaggio, manutenzione motore voce per voce, lavori eseguiti con le date."""
    sezioni = []
    rim = []
    dest = doc.get("destinazione_alaggio_varo") or "marina_di_campo"
    dest_nome = "Marciana Marina" if dest == "marciana_marina" else ((doc.get("destinazione_altra_nome") or "").strip() if dest == "altra" else "")
    mov = int(doc.get("numero_movimenti") or 1)
    suf = (f" ({dest_nome})" if dest_nome else "") + (f" × {mov} mov." if mov > 1 else "")
    anno = str(doc.get("anno") or "")
    voce_sosta = f"Sosta anno {int(anno) - 1}/{anno}" if anno.isdigit() else "Sosta"
    for voce, k in ((voce_sosta, "costo_sosta"), ("Movimentazione", "costo_movimentazione"), ("Taccaggio", "costo_taccaggio"),
                    ("Copertura", "costo_copertura"), (f"Alaggio{suf}", "costo_alaggio"), (f"Varo{suf}", "costo_varo"),
                    ("Antivegetativa", "costo_antivegetativa"), ("Magg. scafo sporco", "costo_scafo_sporco"),
                    ("Lavaggio inizio stagione", "costo_lavaggio_inizio"), ("Lavaggio fine stagione", "costo_lavaggio_fine"),
                    ("Smaltimento rifiuti", "costo_smaltimento")):
        v = round(float(doc.get(k) or 0), 2)
        if v:
            rim.append({"voce": voce, "sotto": SOTTOTITOLI_VOCI.get(k, ""), "qta_txt": "", "importo": v, "chiave": k, "anno_rif": anno})
    for it in doc.get("lavorazioni_extra") or []:
        v = round(float((it or {}).get("prezzo") or 0), 2)
        if v:
            rim.append({"voce": (it.get("descrizione") or "Voce extra").strip(), "qta_txt": "", "importo": v})
    if rim:
        sezioni.append({"titolo": "Rimessaggio", "righe": rim, "subtotale": round(sum(r["importo"] for r in rim), 2)})

    mot = []
    tot_mot = round(float(doc.get("costo_manutenzione_motore") or 0), 2)
    motori = dettaglio_motori(doc, t)
    for m in motori:
        if len(motori) > 1 or m["potenza"]:
            mot.append({"voce": f"{m['titolo']}{' — ' + str(int(m['potenza'])) + ' HP' if m['potenza'] else ''}", "gruppo": True, "importo": None})
        mot += [{"voce": r["voce"], "qta_txt": r["qta_txt"], "qta": r["qta"], "unit": r["unit"], "importo": r["importo"], "rientro": True} for r in m["righe"] if abs(r["importo"]) >= 0.01]
    diff = round(tot_mot - sum(m["subtotale"] for m in motori), 2)
    if abs(diff) >= 0.01:
        mot = [{"voce": "Manutenzione motore", "qta_txt": "", "importo": tot_mot}]
    if tot_mot:
        sezioni.append({"titolo": "Manutenzione motore", "righe": mot, "subtotale": tot_mot})

    lav = []
    storico = sorted([x for x in (doc.get("lavori_storico") or []) if float((x or {}).get("costo") or 0)], key=lambda x: x.get("data") or "")
    for x in storico:
        for titolo, qta, pu, imp, hdr in righe_lavoro(x):
            if hdr:
                lav.append({"voce": f"{_data_it(x.get('data'))} · {titolo}", "gruppo": True, "importo": None})
            elif imp:
                try:
                    q = float(str(qta).split()[0].replace(",", ".")) if qta and pu else 1
                except ValueError:
                    q = 1
                lav.append({"voce": titolo, "qta_txt": qta, "qta": q or 1, "unit": pu if pu and q else imp, "importo": round(imp, 2), "rientro": True, "lavoro": True})
    if storico:
        sezioni.append({"titolo": "Lavori eseguiti", "righe": lav, "subtotale": round(sum(float(x.get("costo") or 0) for x in storico), 2)})
    # annualità precedenti non saldate (preparate da sospesi.con_sospesi): entrano nel totale da pagare
    for s in doc.get("_sospesi") or []:
        righe = []
        for sub in s["sezioni"]:
            righe.append({"voce": f"{sub['titolo']} {s['anno']}", "gruppo": True, "importo": None})
            righe += [{**r, "rientro": True} for r in sub["righe"]]
        sezioni.append({"titolo": f"Annualità {s['anno']} in sospeso", "righe": righe, "subtotale": s["totale"], "sospeso_anno": s["anno"]})
    return sezioni, round(sum(s["subtotale"] for s in sezioni), 2)


def intestazione_cliente(c: dict, nome_default: str) -> str:
    """Nome o ragione sociale + dati fiscali (P.IVA, SDI, PEC, CF) per i PDF."""
    if (c.get("tipo_soggetto") or "privato") == "azienda" and (c.get("ragione_sociale") or "").strip():
        testo = f"<b>{c['ragione_sociale'].strip()}</b>"
        if nome_default.strip():
            testo += f"<br/><font size=8 color='#5B6478'>Rif. {nome_default.strip()}</font>"
    else:
        testo = f"<b>{nome_default.strip()}</b>"
    fisc = [f"P.IVA {c['partita_iva']}" if c.get("partita_iva") else "", f"SDI {c['codice_sdi']}" if c.get("codice_sdi") else "",
            f"PEC {c['pec']}" if c.get("pec") else "", f"CF {c['codice_fiscale']}" if c.get("codice_fiscale") and (c.get("tipo_soggetto") or "privato") == "azienda" else ""]
    fisc = [x for x in fisc if x]
    if fisc:
        testo += f"<br/><font size=8 color='#5B6478'>{' · '.join(fisc)}</font>"
    return testo


def righe_lavoro(l: dict) -> list:
    """Scompone un lavoro in voci separate: (descrizione, quantità, prezzo unitario, importo, is_header)."""
    arts = [((it.get("nome") or ""), float(it.get("quantita") or 0), float(it.get("prezzo_unitario") or 0), float(it.get("totale") or 0), it.get("unita") or "")
            for it in (l.get("articoli_magazzino") or [])]
    arts += [((it.get("descrizione") or ""), float(it.get("quantita") or 0), float(it.get("prezzo_unitario") or 0), float(it.get("totale") or 0), it.get("unita") or "")
             for it in (l.get("articoli_liberi") or [])]
    ore = float(l.get("ore") or 0)
    manodopera = round(float(l.get("costo") or 0) - sum(a[3] for a in arts), 2)
    descr = (l.get("descrizione") or "").strip()
    titolo = f"{l.get('tipo') or 'Lavoro'}" + (f" — {descr}" if descr else "")
    out = [(titolo, "", None, None, True)]
    if ore > 0:
        out.append((f"Manodopera", f"{ore:g} h", manodopera / ore if manodopera else 0.0, manodopera, False))
    elif manodopera:
        out.append(("Lavorazione", "", None, manodopera, False))
    for nome, qt, pu, tot, um in arts:
        out.append((nome, f"{qt:g}{(' ' + um) if um else ''}", pu, tot, False))
    return out


def _build_storico_pdf(docs: list, cantiere_doc: dict) -> bytes:
    """Genera PDF A4 con storico multi-anno di un cliente. `docs` ordinati dal più recente."""
    buf = io.BytesIO()
    primo = docs[0] if docs else {}
    pdf = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm, topMargin=12*mm, bottomMargin=12*mm,
        title=f"Storico {primo.get('cognome','')} {primo.get('nome','')}"
    )
    styles = getSampleStyleSheet()
    NAVY = colors.HexColor("#0F1B3D")
    TEAK = colors.HexColor("#B0562E")
    SAND = colors.HexColor("#F3EFE7")
    MUTED = colors.HexColor("#5B6478")

    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=10, textColor=TEAK, leading=12, letterSpace=1.5, spaceBefore=8, spaceAfter=3)
    h3 = ParagraphStyle("h3", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=14, textColor=colors.white, leading=16)
    label = ParagraphStyle("label", parent=styles["Normal"], fontName="Helvetica", fontSize=7, textColor=MUTED, leading=9)
    val = ParagraphStyle("val", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10, textColor=NAVY, leading=12)
    body = ParagraphStyle("body", parent=styles["Normal"], fontName="Helvetica", fontSize=9, textColor=NAVY, leading=11)

    elems = []

    nome_cantiere = (cantiere_doc.get("nome") or "GEBNAUTICA").upper()
    indirizzo_parts = [x for x in [cantiere_doc.get("indirizzo"), " ".join(filter(None, [cantiere_doc.get("cap"), cantiere_doc.get("citta"), (f"({cantiere_doc.get('provincia')})" if cantiere_doc.get("provincia") else "")])), cantiere_doc.get("telefono"), cantiere_doc.get("email"), cantiere_doc.get("piva") and f"P.IVA {cantiere_doc.get('piva')}"] if x]
    contatti_txt = " · ".join(indirizzo_parts) if indirizzo_parts else ""
    logo_b64 = cantiere_doc.get("logo_base64") or ""
    logo_cell = Paragraph(f"<b>{nome_cantiere}</b>", ParagraphStyle("brand", fontName="Helvetica-Bold", fontSize=18, textColor=NAVY))
    if logo_b64 and "," in logo_b64:
        try:
            raw = _b64.b64decode(logo_b64.split(",", 1)[1])
            logo_cell = RLImage(io.BytesIO(raw), width=30*mm, height=18*mm, kind="proportional")
        except Exception:
            pass

    header_tbl = Table([
        [logo_cell,
         Paragraph(f"<para align=right><font color='#5B6478' size=8>STORICO CLIENTE</font><br/><font size=14 color='#B0562E'><b>{primo.get('cognome','')} {primo.get('nome','')}</b></font><br/><font color='#5B6478' size=8>Emesso il {date.today().strftime('%d/%m/%Y')}</font></para>", body)]
    ], colWidths=[85*mm, 95*mm])
    header_tbl.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "MIDDLE")]))
    elems.append(header_tbl)
    if contatti_txt:
        elems.append(Spacer(1, 1*mm))
        elems.append(Paragraph(f"<font color='#5B6478' size=7>{contatti_txt}</font>", body))
    sep = Table([[""]], colWidths=[180*mm], rowHeights=[1.5])
    sep.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), TEAK)]))
    elems.append(Spacer(1, 2*mm))
    elems.append(sep)
    elems.append(Spacer(1, 3*mm))

    elems.append(Paragraph("ANAGRAFICA", h2))
    anagr_tbl = Table([
        [Paragraph("Cliente", label), Paragraph("Contatti", label)],
        [Paragraph(f"<b>{primo.get('cognome','')} {primo.get('nome','')}</b><br/><font size=8 color='#5B6478'>CF: {primo.get('codice_fiscale') or '—'}</font>", val),
         Paragraph(f"{primo.get('telefono') or '—'} · {primo.get('cellulare') or '—'}<br/><font size=8 color='#5B6478'>{primo.get('email') or '—'}</font>", body)],
        [Paragraph("Imbarcazione", label), Paragraph("Anni tracciati", label)],
        [Paragraph(f"<b>{primo.get('tipo_barca') or '—'}</b> · L. {primo.get('lunghezza') or '—'} m", body),
         Paragraph(f"<b>{len(docs)}</b> anno/i · da {min(d.get('anno') or 0 for d in docs)} a {max(d.get('anno') or 0 for d in docs)}", body)],
    ], colWidths=[90*mm, 90*mm])
    anagr_tbl.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "TOP"), ("BOTTOMPADDING", (0,0), (-1,-1), 2)]))
    elems.append(anagr_tbl)

    COST_KEYS = [
        ("Sosta", "costo_sosta"),
        ("Movimentazione", "costo_movimentazione"),
        ("Taccaggio", "costo_taccaggio"),
        ("Copertura", "costo_copertura"),
        ("Alaggio", "costo_alaggio"),
        ("Varo", "costo_varo"),
        ("Antivegetativa", "costo_antivegetativa"),
        ("Magg. scafo sporco", "costo_scafo_sporco"),
        ("Lavaggio inizio stagione (coperta e gavoni)", "costo_lavaggio_inizio"),
        ("Lavaggio fine stagione (coperta, gavoni, scafo, piede motore)", "costo_lavaggio_fine"),
        ("Smaltimento rifiuti", "costo_smaltimento"),
        ("Manutenzione motore", "costo_manutenzione_motore"),
    ]
    totale_generale = 0.0

    for d in docs:
        anno = d.get("anno") or "—"
        sosta_label = {"dentro": "Al coperto", "fuori": "Su piazzale", "fuori_sede": "Fuori sede", "temporanea": "Temporanea"}.get(d.get("tipo_sosta"), "—")
        pagato_lbl = "PAGATO" if d.get("pagato") else "NON PAGATO"
        pagato_color = "#0F7B4E" if d.get("pagato") else "#B00020"

        anno_tbl = Table([[
            Paragraph(f"<font color='white'><b>ANNO {anno}</b></font>", h3),
            Paragraph(f"<para align=right><font color='white' size=8>{sosta_label} · Posto #{str(d.get('posto_barca') or '—').zfill(3) if d.get('posto_barca') else '—'}</font></para>", body),
        ]], colWidths=[90*mm, 90*mm])
        anno_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,-1), NAVY),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("TOPPADDING", (0,0), (-1,-1), 4),
            ("BOTTOMPADDING", (0,0), (-1,-1), 4),
            ("LEFTPADDING", (0,0), (-1,-1), 8),
            ("RIGHTPADDING", (0,0), (-1,-1), 8),
        ]))
        elems.append(Spacer(1, 4*mm))
        elems.append(anno_tbl)

        rows = [["VOCE", "IMPORTO"]]
        subtot = 0.0
        for lbl, k in COST_KEYS:
            v = float(d.get(k) or 0)
            if v > 0:
                lbl_out = lbl
                if k in ("costo_alaggio", "costo_varo"):
                    dest = d.get("destinazione_alaggio_varo") or "marina_di_campo"
                    dest_nome = (d.get("destinazione_altra_nome") or "").strip()
                    mov = int(d.get("numero_movimenti") or 1)
                    if dest == "altra" and dest_nome:
                        lbl_out = f"{lbl} ({dest_nome})"
                    elif dest == "marciana_marina":
                        lbl_out = f"{lbl} (Marciana Marina)"
                    if mov > 1:
                        lbl_out = f"{lbl_out} × {mov} mov."
                rows.append([lbl_out, _euro(v)])
                subtot += v
        for it in (d.get("lavorazioni_extra") or []):
            prezzo = float((it or {}).get("prezzo") or 0)
            if prezzo <= 0:
                continue
            descr = ((it or {}).get("descrizione") or "").strip() or "Lavorazione extra"
            rows.append([descr if (it or {}).get("tipo") else f"Extra · {descr}", _euro(prezzo)])
            subtot += prezzo
        for it in (d.get("lavori_storico") or []):
            costo_l = float((it or {}).get("costo") or 0)
            if costo_l <= 0:
                continue
            for titolo, qta, pu, imp, hdr in righe_lavoro(it):
                if hdr:
                    rows.append([Paragraph(f"<b>Lavoro {(it or {}).get('data') or ''}</b> · {titolo}", body), ""])
                else:
                    rows.append([Paragraph(f"<font color='#5B6478'>&nbsp;&nbsp;· {titolo}{(' ' + qta) if qta else ''}{(' × ' + _euro(pu)) if pu else ''}</font>", body), _euro(imp)])
            subtot += costo_l

        if len(rows) == 1:
            rows.append([Paragraph("<i>Nessun costo registrato per quest'anno.</i>", body), ""])

        rows.append(["TOTALE ANNO", _euro(subtot)])
        cost_tbl = Table(rows, colWidths=[130*mm, 50*mm])
        cost_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), TEAK),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE", (0,0), (-1,0), 8),
            ("ALIGN", (1,0), (1,-1), "RIGHT"),
            ("FONTNAME", (0,1), (-1,-2), "Helvetica"),
            ("FONTSIZE", (0,1), (-1,-2), 9),
            ("TEXTCOLOR", (0,1), (-1,-2), NAVY),
            ("ROWBACKGROUNDS", (0,1), (-1,-2), [colors.white, SAND]),
            ("BACKGROUND", (0,-1), (-1,-1), NAVY),
            ("TEXTCOLOR", (0,-1), (-1,-1), colors.white),
            ("FONTNAME", (0,-1), (-1,-1), "Helvetica-Bold"),
            ("FONTSIZE", (0,-1), (-1,-1), 10),
            ("TOPPADDING", (0,0), (-1,-1), 3),
            ("BOTTOMPADDING", (0,0), (-1,-1), 3),
            ("LEFTPADDING", (0,0), (-1,-1), 8),
            ("RIGHTPADDING", (0,0), (-1,-1), 8),
            ("LINEBELOW", (0,1), (-1,-2), 0.3, colors.HexColor("#D9D9D9")),
        ]))
        elems.append(cost_tbl)

        info_line = Paragraph(
            f"<font size=8 color='{pagato_color}'><b>{pagato_lbl}</b></font> "
            f"<font size=8 color='#5B6478'>· {d.get('data_pagamento') or 'data non registrata'}</font>"
            + (f" <font size=8 color='#5B6478'>· Note: {d.get('note_lavori')}</font>" if d.get("note_lavori") else ""),
            body,
        )
        elems.append(Spacer(1, 1*mm))
        elems.append(info_line)
        totale_generale += subtot

    elems.append(Spacer(1, 6*mm))
    tot_tbl = Table([[
        Paragraph("<font color='white' size=12><b>TOTALE GENERALE STORICO</b></font>", body),
        Paragraph(f"<para align=right><font color='white' size=14><b>{_euro(totale_generale)}</b></font></para>", body),
    ]], colWidths=[120*mm, 60*mm])
    tot_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), TEAK),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING", (0,0), (-1,-1), 6),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
        ("LEFTPADDING", (0,0), (-1,-1), 10),
        ("RIGHTPADDING", (0,0), (-1,-1), 10),
    ]))
    elems.append(tot_tbl)

    elems.append(Spacer(1, 4*mm))
    elems.append(Paragraph(
        f"<font color='#5B6478' size=7>Report generato il {date.today().strftime('%d/%m/%Y')} · {nome_cantiere}</font>",
        body,
    ))

    pdf.build(elems)
    buf.seek(0)
    return buf.read()


def _build_preventivo_pdf(doc: dict, lavori_docs: list, cantiere_doc: dict, t_current: Tariffe, completo: bool = True) -> bytes:
    """Genera il PDF preventivo come bytes. Estratto per riuso in singolo + bulk export."""
    buf = io.BytesIO()
    pdf = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=12*mm, rightMargin=12*mm, topMargin=10*mm, bottomMargin=8*mm,
        title=f"Preventivo {doc.get('cognome','')} {doc.get('nome','')}"
    )
    styles = getSampleStyleSheet()
    NAVY = colors.HexColor("#0F1B3D")
    TEAK = colors.HexColor("#B0562E")
    SAND = colors.HexColor("#F3EFE7")
    MUTED = colors.HexColor("#5B6478")

    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=9, textColor=TEAK, spaceBefore=6, spaceAfter=2, leading=11, letterSpace=1.5)
    label = ParagraphStyle("label", parent=styles["Normal"], fontName="Helvetica", fontSize=7, textColor=MUTED, leading=9)
    val = ParagraphStyle("val", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10, textColor=NAVY, leading=12)
    body = ParagraphStyle("body", parent=styles["Normal"], fontName="Helvetica", fontSize=9, textColor=NAVY, leading=11)
    tiny = ParagraphStyle("tiny", parent=styles["Normal"], fontName="Helvetica", fontSize=7, textColor=MUTED, leading=9)

    elems = []

    nome_cantiere = (cantiere_doc.get("nome") or "GEBNAUTICA").upper()
    indirizzo_parts = [x for x in [cantiere_doc.get("indirizzo"), " ".join(filter(None, [cantiere_doc.get("cap"), cantiere_doc.get("citta"), (f"({cantiere_doc.get('provincia')})" if cantiere_doc.get("provincia") else "")])), cantiere_doc.get("telefono"), cantiere_doc.get("email"), cantiere_doc.get("piva") and f"P.IVA {cantiere_doc.get('piva')}"] if x]
    contatti_txt = " · ".join(indirizzo_parts) if indirizzo_parts else ""

    logo_b64 = cantiere_doc.get("logo_base64") or ""
    logo_cell = Paragraph(f"<b>{nome_cantiere}</b>", ParagraphStyle("brand", fontName="Helvetica-Bold", fontSize=18, textColor=NAVY))
    if logo_b64 and "," in logo_b64:
        try:
            raw = _b64.b64decode(logo_b64.split(",", 1)[1])
            logo_cell = RLImage(io.BytesIO(raw), width=30*mm, height=18*mm, kind="proportional")
        except Exception:
            pass

    header_tbl = Table([
        [logo_cell,
         Paragraph(f"<para align=right><font color='#5B6478' size=8>PREVENTIVO</font><br/><font size=14 color='#B0562E'><b>#{doc.get('posto_barca') or '—'}</b></font><br/><font color='#5B6478' size=8>{date.today().strftime('%d/%m/%Y')}</font></para>", body)]
    ], colWidths=[100*mm, 74*mm])
    header_tbl.setStyle(TableStyle([
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("BOTTOMPADDING", (0,0), (-1,-1), 4),
    ]))
    elems.append(header_tbl)
    if contatti_txt:
        elems.append(Spacer(1, 1*mm))
        elems.append(Paragraph(f"<font color='#5B6478' size=7>{contatti_txt}</font>", body))
    elems.append(Spacer(1, 2*mm))
    sep = Table([[""]], colWidths=[186*mm], rowHeights=[1.5])
    sep.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), TEAK)]))
    elems.append(sep)
    elems.append(Spacer(1, 2*mm))

    elems.append(Paragraph("CLIENTE E IMBARCAZIONE", h2))
    potenza = doc.get('potenza_motore') or 0
    litri_pdf = doc.get('litri_olio_motore') or 0
    sosta_label = ('Al coperto' if doc.get('tipo_sosta')=='dentro'
                   else 'Fuori sede' if doc.get('tipo_sosta')=='fuori_sede'
                   else f"Temporanea · {int(doc.get('giorni_sosta_temporanea') or 0)} giorni" if doc.get('tipo_sosta')=='temporanea'
                   else 'Su piazzale (fuori)')
    larg_pers = doc.get('larghezza_personalizzata')
    _lung_val = doc.get('lunghezza')
    if _lung_val:
        if larg_pers and float(larg_pers) > 0:
            _larg = float(larg_pers)
        elif float(_lung_val) <= 6.5:
            _larg = 2.5
        elif float(_lung_val) <= 9.0:
            _larg = 3.0
        else:
            _larg = 4.0
        _mq_str = f"{float(_lung_val) * _larg:g} mq"
        _lung_display = f"L. {_lung_val} m × {_larg:g} m ({_mq_str})"
    else:
        _lung_display = f"L. {_lung_val or '—'} m"
    info_tbl = Table([
        [Paragraph("Cliente", label), Paragraph("Contatti", label)],
        [Paragraph(intestazione_cliente(doc, f"{doc.get('cognome','')} {doc.get('nome','')}"), val),
         Paragraph(f"{doc.get('telefono') or '—'} · {doc.get('email') or '—'}", body)],
        [Paragraph("Imbarcazione", label), Paragraph("Sosta", label)],
        [Paragraph(f"<b>{doc.get('tipo_barca','')}</b> · <font color='#5B6478' size=8>{_lung_display} · Motore: {int(potenza) if potenza else '—'} HP · Olio: {litri_pdf:g} L</font>", body),
         Paragraph(f"<b>{sosta_label}</b> · <font color='#5B6478' size=8>Posto: #{str(doc.get('posto_barca') or '—').zfill(3) if doc.get('posto_barca') else '—'}</font>", body)],
    ], colWidths=[93*mm, 93*mm])
    info_tbl.setStyle(TableStyle([
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("BOTTOMPADDING", (0,0), (-1,-1), 1),
        ("TOPPADDING", (0,0), (-1,-1), 0),
    ]))
    elems.append(info_tbl)

    elems.append(Paragraph("DETTAGLIO COSTI ANNUALI", h2))
    sezioni, totale = conteggio_cliente(doc, t_current)
    dati = [["VOCE", "Q.TÀ", "IMPORTO"]]
    stile = [
        ("BACKGROUND", (0,0), (-1,0), NAVY), ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,0), 7),
        ("ALIGN", (1,0), (2,-1), "RIGHT"), ("FONTNAME", (0,1), (-1,-1), "Helvetica"), ("FONTSIZE", (0,1), (-1,-1), 8.5),
        ("TEXTCOLOR", (0,1), (-1,-1), NAVY), ("LINEBELOW", (0,1), (-1,-1), 0.3, colors.HexColor("#D9D9D9")),
        ("TOPPADDING", (0,0), (-1,-1), 2), ("BOTTOMPADDING", (0,0), (-1,-1), 2),
        ("LEFTPADDING", (0,0), (-1,-1), 6), ("RIGHTPADDING", (0,0), (-1,-1), 6),
    ]
    for s in sezioni:
        i = len(dati)
        dati.append([s["titolo"].upper(), "", ""])
        stile += [("SPAN", (0,i), (-1,i)), ("BACKGROUND", (0,i), (-1,i), colors.HexColor("#B45309") if s.get("sospeso_anno") else TEAK), ("TEXTCOLOR", (0,i), (-1,i), colors.white),
                  ("FONTNAME", (0,i), (-1,i), "Helvetica-Bold"), ("FONTSIZE", (0,i), (-1,i), 8)]
        for r in s["righe"]:
            i = len(dati)
            if r.get("gruppo"):
                dati.append([Paragraph(f"<b>{escape(r['voce'])}</b>", body), "", _euro(r["importo"]) if r.get("importo") is not None else ""])
                stile += [("BACKGROUND", (0,i), (-1,i), SAND), ("FONTNAME", (2,i), (2,i), "Helvetica-Bold")]
            else:
                sotto = f"<br/><font size=7 color='#5B6478'>{escape(r['sotto'])}</font>" if r.get("sotto") else ""
                rientro = "&nbsp;&nbsp;&nbsp;" if r.get("rientro") else ""
                dati.append([Paragraph(f"{rientro}{escape(r['voce'])}{sotto}", body), r.get("qta_txt") or "", _euro(r["importo"])])
        i = len(dati)
        dati.append([f"Totale {s['titolo'].lower()}", "", _euro(s["subtotale"])])
        stile += [("FONTNAME", (0,i), (-1,i), "Helvetica-Bold"), ("LINEABOVE", (0,i), (-1,i), 0.6, NAVY)]
    if not sezioni:
        dati.append(["Nessun costo configurato", "", "—"])
    dati.append(["TOTALE (IVA inclusa)", "", _euro(totale)])
    stile += [("BACKGROUND", (0,-1), (-1,-1), NAVY), ("TEXTCOLOR", (0,-1), (-1,-1), colors.white),
              ("FONTNAME", (0,-1), (-1,-1), "Helvetica-Bold"), ("FONTSIZE", (0,-1), (-1,-1), 11)]
    costi_tbl = Table(dati, colWidths=[121*mm, 20*mm, 45*mm], repeatRows=1)
    costi_tbl.setStyle(TableStyle(stile))
    elems.append(costi_tbl)

    # Il dettaglio costi della scheda finisce col totale: scadenze, note e condizioni solo nel preventivo rimessaggio
    if not completo:
        pdf.build(elems)
        buf.seek(0)
        return buf.getvalue()

    if doc.get("scadenza_antivegetativa") or doc.get("scadenza_manutenzione"):
        elems.append(Paragraph("PROSSIME SCADENZE", h2))
        rows = []
        if doc.get("scadenza_antivegetativa"):
            rows.append(["Antivegetativa", doc["scadenza_antivegetativa"]])
        if doc.get("scadenza_manutenzione"):
            rows.append(["Manutenzione motore", doc["scadenza_manutenzione"]])
        sc_tbl = Table(rows, colWidths=[136*mm, 50*mm])
        sc_tbl.setStyle(TableStyle([
            ("FONTNAME", (0,0), (-1,-1), "Helvetica"),
            ("FONTSIZE", (0,0), (-1,-1), 8),
            ("TEXTCOLOR", (0,0), (-1,-1), NAVY),
            ("ALIGN", (1,0), (1,-1), "RIGHT"),
            ("LINEBELOW", (0,0), (-1,-1), 0.3, colors.HexColor("#D9D9D9")),
            ("TOPPADDING", (0,0), (-1,-1), 2),
            ("BOTTOMPADDING", (0,0), (-1,-1), 2),
        ]))
        elems.append(sc_tbl)

    if doc.get("note_lavori"):
        elems.append(Paragraph("NOTE", h2))
        elems.append(Paragraph(doc["note_lavori"].replace("\n", "<br/>"), body))

    # Blocchi editabili (condizioni preventivo)
    def _block(titolo_key, testo_key):
        titolo = (cantiere_doc.get(titolo_key) or "").strip()
        testo = (cantiere_doc.get(testo_key) or "").strip()
        if not titolo and not testo:
            return
        if titolo:
            elems.append(Paragraph(titolo.upper(), h2))
        if testo:
            for para in testo.split("\n"):
                if para.strip():
                    elems.append(Paragraph(para.replace("<", "&lt;").replace(">", "&gt;"), body))
                else:
                    elems.append(Spacer(1, 1*mm))

    _block("preventivo_interno_titolo", "preventivo_interno_testo")
    _block("preventivo_piazzale_titolo", "preventivo_piazzale_testo")
    _block("preventivo_esclusi_titolo", "preventivo_esclusi_testo")
    _block("preventivo_condizioni_titolo", "preventivo_condizioni_testo")

    elems.append(Spacer(1, 3*mm))
    footer_name = cantiere_doc.get("nome") or "Gestionale GEBnautica"
    elems.append(Paragraph(
        f"Documento generato automaticamente da {footer_name} — Gestione Cantiere Nautico. "
        f"Validità 30 giorni dalla data di emissione ({date.today().strftime('%d/%m/%Y')}).",
        tiny
    ))

    pdf.build(elems)
    buf.seek(0)
    return buf.getvalue()


def banca_markup(banca: dict | None, cantiere_doc: dict | None = None, color: str = "#5B6478") -> str:
    """Righe (markup Paragraph) con i riferimenti bancari; stringa vuota se IBAN assente."""
    if not banca or not banca.get("iban"):
        return ""
    ib = banca["iban"].replace(" ", "").upper()
    righe = [("IBAN intestato a", banca.get("intestatario") or (cantiere_doc or {}).get("nome", "")), ("Banca", banca.get("banca", "")),
             ("IBAN", " ".join(ib[i:i + 4] for i in range(0, len(ib), 4))), ("BIC / SWIFT", banca.get("bic", ""))]
    out = f"<font size=7 color='{color}'><b>RIFERIMENTI BANCARI PER BONIFICO</b></font>"
    for k, v in righe:
        if v:
            vv = f"<font name='Courier-Bold'>{escape(str(v))}</font>" if k in ("IBAN", "BIC / SWIFT") else escape(str(v))
            out += f"<br/><font size=7.5 color='{color}'>{k}:</font> <font size=7.5>{vv}</font>"
    return out


def build_conto_esterno_pdf(est: dict, lavori: list, cantiere_doc: dict, anno=None, banca: dict | None = None) -> bytes:
    """Conto lavori per cliente esterno (solo nominativo): elenco interventi, articoli e totale."""
    buf = io.BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=12*mm, rightMargin=12*mm, topMargin=10*mm, bottomMargin=8*mm,
                            title=f"Stima dei costi {est.get('nome', '')}")
    styles = getSampleStyleSheet()
    NAVY = colors.HexColor("#0F1B3D")
    TEAK = colors.HexColor("#B0562E")
    SAND = colors.HexColor("#F3EFE7")
    MUTED = colors.HexColor("#5B6478")
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=9, textColor=TEAK, spaceBefore=6, spaceAfter=2, leading=11)
    body = ParagraphStyle("body", parent=styles["Normal"], fontName="Helvetica", fontSize=9, textColor=NAVY, leading=11)
    small = ParagraphStyle("small", parent=body, fontSize=7.5, textColor=MUTED, leading=9)
    val = ParagraphStyle("val", parent=body, fontName="Helvetica-Bold", fontSize=11)

    nome_cantiere = (cantiere_doc.get("nome") or "GEBNAUTICA").upper()
    parts = [x for x in [cantiere_doc.get("indirizzo"), " ".join(filter(None, [cantiere_doc.get("cap"), cantiere_doc.get("citta")])), cantiere_doc.get("telefono"), cantiere_doc.get("email"), cantiere_doc.get("piva") and f"P.IVA {cantiere_doc.get('piva')}"] if x]
    logo_cell = Paragraph(f"<b>{nome_cantiere}</b>", ParagraphStyle("brand", fontName="Helvetica-Bold", fontSize=18, textColor=NAVY))
    logo_b64 = cantiere_doc.get("logo_base64") or ""
    if logo_b64 and "," in logo_b64:
        try:
            logo_cell = RLImage(io.BytesIO(_b64.b64decode(logo_b64.split(",", 1)[1])), width=30*mm, height=18*mm, kind="proportional")
        except Exception:
            pass
    testa_dx = f"<font color='#B0562E' size=14><b>STIMA DEI COSTI</b></font><br/><font color='#B0562E' size=9>{date.today().strftime('%d/%m/%Y')}</font>"
    bm = banca_markup(banca, cantiere_doc)
    if bm:
        testa_dx += "<br/>" + bm
    elems = [Table([[logo_cell, Paragraph(f"<para align=right>{testa_dx}</para>", body)]], colWidths=[100*mm, 86*mm])]
    elems[0].setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    if parts:
        elems.append(Paragraph(" · ".join(parts), small))
    sep = Table([[""]], colWidths=[186*mm], rowHeights=[1.5])
    sep.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TEAK)]))
    elems += [Spacer(1, 2*mm), sep, Spacer(1, 3*mm), Paragraph("CLIENTE", h2), Paragraph(intestazione_cliente(est, est.get('nome', '')), val)]
    if est.get("barca"):
        elems.append(Paragraph(escape(est["barca"]), body))
    contatti = " · ".join(x for x in [est.get("telefono"), est.get("note")] if x)
    if contatti:
        elems.append(Paragraph(contatti, small))

    elems.append(Paragraph("DETTAGLIO LAVORI", h2))
    rows = [["DATA", "DESCRIZIONE", "Q.TÀ", "PREZZO", "IMPORTO"]]
    totale = 0.0
    for l in lavori:
        testo_extra = ""
        if l.get("dipendente"):
            testo_extra += f"<br/><font size=7 color='#5B6478'>eseguito da {l['dipendente']}</font>"
        if l.get("materiali"):
            testo_extra += f"<br/><font size=7 color='#5B6478'>Materiali: {l['materiali']}</font>"
        totale += float(l.get("costo") or 0)
        for titolo, qta, pu, imp, hdr in righe_lavoro(l):
            if hdr:
                rows.append([l.get("data", ""), Paragraph(f"<b>{titolo}</b>{testo_extra}", body), "", "", ""])
            else:
                rows.append(["", Paragraph(f"<font color='#5B6478'>· {titolo}</font>", body), qta, _euro(pu) if pu else "", _euro(imp)])
    if len(rows) == 1:
        rows.append(["—", Paragraph("Nessun lavoro registrato", body), "", "", _euro(0)])
    rows.append(["", Paragraph("<b>TOTALE</b>", body), "", Paragraph("<para align=right><font size=7>IVA inclusa</font></para>", body), _euro(totale)])
    tbl = Table(rows, colWidths=[20*mm, 90*mm, 20*mm, 26*mm, 30*mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, SAND]),
        ("BACKGROUND", (0, -1), (-1, -1), SAND), ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 1, TEAK), ("GRID", (0, 0), (-1, -2), 0.25, colors.HexColor("#D9D4C7")),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elems += [tbl]
    pdf.build(elems)
    return buf.getvalue()


def build_documento_servizio_pdf(cantiere_doc: dict, sottotitolo: str, blocchi: list, note: str = "", testo: str = "",
                                 firma_nome: str = "", consenso: bool = False) -> bytes:
    """Documento di servizio su carta intestata. Il modulo consenso viene compattato finché non sta in un unico foglio A4."""
    scale_steps = [1.0, 0.92, 0.85, 0.78, 0.72, 0.66] if consenso else [1.0]
    out = b""
    for sc in scale_steps:
        out, pages = _build_documento_servizio(cantiere_doc, sottotitolo, blocchi, note, testo, firma_nome, consenso, sc)
        if pages <= 1:
            break
    return out


def _build_documento_servizio(cantiere_doc, sottotitolo, blocchi, note, testo, firma_nome, consenso, sc):
    from xml.sax.saxutils import escape
    buf = io.BytesIO()
    m = 16*mm if sc == 1.0 else 11*mm
    pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=m, rightMargin=m, topMargin=9*mm if sc < 1 else 12*mm, bottomMargin=9*mm if sc < 1 else 14*mm, title=sottotitolo)
    styles = getSampleStyleSheet()
    NAVY = colors.HexColor("#0F1B3D"); TEAK = colors.HexColor("#B0562E"); SAND = colors.HexColor("#F3EFE7"); MUTED = colors.HexColor("#5B6478")
    body = ParagraphStyle("body", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5*sc, textColor=NAVY, leading=13*sc)
    small = ParagraphStyle("small", parent=body, fontSize=7.5*sc, textColor=MUTED, leading=9*sc)
    h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=9*sc, textColor=TEAK, spaceBefore=8*sc, spaceAfter=3*sc)
    key = ParagraphStyle("key", parent=body, fontSize=8, textColor=MUTED)
    valb = ParagraphStyle("valb", parent=body, fontName="Helvetica-Bold", fontSize=10.5)
    mono = ParagraphStyle("mono", parent=valb, fontName="Courier-Bold", fontSize=12, leading=15)

    nome_cantiere = (cantiere_doc.get("nome") or "GEBNAUTICA").upper()
    parts = [x for x in [cantiere_doc.get("indirizzo"), " ".join(filter(None, [cantiere_doc.get("cap"), cantiere_doc.get("citta")])), cantiere_doc.get("telefono"), cantiere_doc.get("email"), cantiere_doc.get("piva") and f"P.IVA {cantiere_doc.get('piva')}"] if x]
    logo_cell = Paragraph(f"<b>{escape(nome_cantiere)}</b>", ParagraphStyle("brand", fontName="Helvetica-Bold", fontSize=17, textColor=NAVY))
    logo_b64 = cantiere_doc.get("logo_base64") or ""
    if logo_b64 and "," in logo_b64:
        try:
            logo_cell = RLImage(io.BytesIO(_b64.b64decode(logo_b64.split(",", 1)[1])), width=30*mm, height=18*mm, kind="proportional")
        except Exception:
            pass
    head = Table([[logo_cell, Paragraph(f"<para align=right><font size=13 color='#B0562E'><b>{escape(sottotitolo)}</b></font><br/><font color='#5B6478' size=8>{date.today().strftime('%d/%m/%Y')}</font></para>", body)]], colWidths=[100*mm, 78*mm])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    sep = Table([[""]], colWidths=[178*mm], rowHeights=[1.5]); sep.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TEAK)]))
    elems = [head] + ([Paragraph(escape(" · ".join(parts)), small)] if parts else []) + [Spacer(1, 2*mm), sep, Spacer(1, 4*mm)]

    for titolo, righe in blocchi:
        elems.append(Paragraph(escape(titolo), h2))
        rows = [[Paragraph(escape(k), key), Paragraph(escape(str(v or "—")), mono if k in ("IBAN", "CIN", "ABI", "CAB", "Numero conto", "BIC / SWIFT") else valb)] for k, v in righe]
        t = Table(rows, colWidths=[40*mm, 138*mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SAND), ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D9D4C7")),
                               ("LINEBELOW", (0, 0), (-1, -2), 0.25, colors.white), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
        elems += [t, Spacer(1, 3*mm)]

    if testo:
        for par in testo.split("\n"):
            par = par.strip()
            if not par:
                elems.append(Spacer(1, 2*mm*sc)); continue
            is_title = par.isupper() or re.match(r"^\d+\.\s+[A-ZÀ-Ü]", par)
            elems.append(Paragraph(escape(par), h2 if is_title else body))

    if consenso:
        elems += [Spacer(1, 6*mm*sc), Paragraph("CONSENSO", h2),
                  Paragraph("Il/La sottoscritto/a, letta l'informativa che precede:", body), Spacer(1, 2*mm),
                  Paragraph("☐ ACCONSENTE &nbsp;&nbsp; ☐ NON ACCONSENTE &nbsp;&nbsp; al trattamento dei dati per finalità di comunicazione commerciale e promozionale (punto 1.d).", body),
                  Spacer(1, 2*mm),
                  Paragraph("Dichiara inoltre di aver preso visione dell'informativa per le finalità contrattuali, amministrative e di servizio (punti 1.a, 1.b, 1.c).", body),
                  Spacer(1, 10*mm*sc)]
        firma = Table([[Paragraph(f"Nome e cognome<br/><b>{escape(firma_nome) if firma_nome else '&nbsp;'}</b>", key), Paragraph("Data<br/>&nbsp;", key), Paragraph("Firma<br/>&nbsp;", key)]],
                      colWidths=[70*mm, 40*mm, 68*mm], rowHeights=[16*mm*sc])
        firma.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.8, NAVY), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        elems.append(firma)

    if note:
        elems += [Spacer(1, 6*mm), Paragraph(escape(note), small)]
    pdf.build(elems)
    return buf.getvalue(), pdf.page


def build_preventivo_esterno_pdf(p: dict, est: dict, cantiere_doc: dict, banca: dict | None = None) -> bytes:
    """Preventivo per cliente esterno: righe manodopera/articoli/voci, sconto, IVA, totale."""
    from xml.sax.saxutils import escape
    from datetime import datetime as _dt, timedelta as _td
    buf = io.BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=14*mm, rightMargin=14*mm, topMargin=10*mm, bottomMargin=10*mm, title=f"Preventivo {p['numero']}/{p['anno']}")
    styles = getSampleStyleSheet()
    NAVY = colors.HexColor("#0F1B3D"); TEAK = colors.HexColor("#B0562E"); SAND = colors.HexColor("#F3EFE7"); MUTED = colors.HexColor("#5B6478")
    body = ParagraphStyle("body", parent=styles["Normal"], fontName="Helvetica", fontSize=9, textColor=NAVY, leading=11.5)
    small = ParagraphStyle("small", parent=body, fontSize=7.5, textColor=MUTED, leading=9)
    h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=9, textColor=TEAK, spaceBefore=6, spaceAfter=2)
    nome_cantiere = (cantiere_doc.get("nome") or "GEBNAUTICA").upper()
    parts = [x for x in [cantiere_doc.get("indirizzo"), " ".join(filter(None, [cantiere_doc.get("cap"), cantiere_doc.get("citta")])), cantiere_doc.get("telefono"), cantiere_doc.get("email"), cantiere_doc.get("piva") and f"P.IVA {cantiere_doc.get('piva')}"] if x]
    logo_cell = Paragraph(f"<b>{escape(nome_cantiere)}</b>", ParagraphStyle("brand", fontName="Helvetica-Bold", fontSize=17, textColor=NAVY))
    logo_b64 = cantiere_doc.get("logo_base64") or ""
    if logo_b64 and "," in logo_b64:
        try:
            logo_cell = RLImage(io.BytesIO(_b64.b64decode(logo_b64.split(",", 1)[1])), width=30*mm, height=18*mm, kind="proportional")
        except Exception:
            pass
    try:
        scad = (_dt.strptime(p.get("data", ""), "%Y-%m-%d") + _td(days=int(p.get("validita_giorni") or 30))).strftime("%d/%m/%Y")
    except Exception:
        scad = ""
    bm = banca_markup(banca, cantiere_doc)
    head = Table([[logo_cell, Paragraph(f"<para align=right><font color='#5B6478' size=8>PREVENTIVO</font><br/><font size=14 color='#B0562E'><b>N. {p['numero']}/{p['anno']}</b></font><br/><font color='#5B6478' size=8>del {escape(str(p.get('data', '')))}{(' · valido fino al ' + scad) if scad else ''}</font>{('<br/>' + bm) if bm else ''}</para>", body)]], colWidths=[100*mm, 82*mm])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    sep = Table([[""]], colWidths=[182*mm], rowHeights=[1.5]); sep.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TEAK)]))
    elems = [head] + ([Paragraph(escape(" · ".join(parts)), small)] if parts else []) + [Spacer(1, 2*mm), sep, Spacer(1, 3*mm),
             Paragraph("SPETT.LE", h2), Paragraph(intestazione_cliente(est, escape(est.get('nome', ''))), ParagraphStyle("v", parent=body, fontSize=11))]
    contatti = " · ".join(x for x in [est.get("telefono"), est.get("note")] if x)
    if contatti:
        elems.append(Paragraph(escape(contatti), small))
    if p.get("oggetto"):
        elems += [Paragraph("OGGETTO", h2), Paragraph(escape(p["oggetto"]), body)]
    elems.append(Paragraph("DETTAGLIO", h2))
    TIPO = {"manodopera": "Manodopera", "articolo": "Ricambio", "voce": "Voce"}
    rows = [["TIPO", "DESCRIZIONE", "Q.TÀ", "PREZZO (netto)", "IMPORTO"]]
    for r in p.get("righe", []):
        q = float(r.get("quantita") or 0); pu = float(r.get("prezzo_unitario") or 0)
        descr = escape(r.get("descrizione", "")) + (f" <font size=7 color='#5B6478'>[{escape(r['codice'])}]</font>" if r.get("codice") else "")
        um = " h" if r.get("tipo") == "manodopera" else (f" {r['unita']}" if r.get("unita") else "")
        rows.append([TIPO.get(r.get("tipo"), "Voce"), Paragraph(descr, body), f"{q:g}{um}", _euro(pu), _euro(q * pu)])
    tbl = Table(rows, colWidths=[22*mm, 84*mm, 22*mm, 26*mm, 28*mm], repeatRows=1)
    tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                             ("FONTSIZE", (0, 0), (-1, -1), 8), ("ALIGN", (2, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SAND]), ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D9D4C7")),
                             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    elems += [tbl, Spacer(1, 3*mm)]
    tot_rows = [["Imponibile", _euro(p.get("imponibile", 0))]]
    if float(p.get("sconto_pct") or 0) > 0:
        tot_rows += [[f"Sconto {p['sconto_pct']:g}%", "- " + _euro(p.get("sconto", 0))], ["Netto", _euro(p.get("netto", 0))]]
    tot_rows += [[f"IVA {float(p.get('iva_pct') or 0):g}%", _euro(p.get("iva", 0))], ["TOTALE", _euro(p.get("totale", 0))]]
    tt = Table(tot_rows, colWidths=[40*mm, 34*mm], hAlign="RIGHT")
    tt.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                            ("BACKGROUND", (0, -1), (-1, -1), SAND), ("LINEABOVE", (0, -1), (-1, -1), 1, TEAK), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    elems.append(tt)
    if p.get("note"):
        elems += [Paragraph("NOTE", h2), Paragraph(escape(p["note"]), body)]
    elems += [Spacer(1, 8*mm), Paragraph("Per accettazione (data e firma): ____________________________________", body),
              Spacer(1, 3*mm), Paragraph("Prezzi unitari IVA esclusa; IVA calcolata sul totale. Preventivo valido per il periodo indicato. I ricambi sono soggetti a disponibilità di magazzino.", small)]
    pdf.build(elems)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Riferimento temporale e avvertenza comune a tutti i listini
# ---------------------------------------------------------------------------
_MESI_IT = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno", "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"]


def listino_riferimento() -> str:
    """'Giugno 2026': mese e anno di riferimento del listino."""
    now = datetime.now()
    return f"{_MESI_IT[now.month - 1]} {now.year}"


def listino_nota_finale(align_center: bool = True):
    """Nota in piccolo e grassetto da mettere in fondo a ogni listino."""
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, Spacer
    st = ParagraphStyle("listino_nota", fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=colors.HexColor("#334155"),
                        alignment=TA_CENTER if align_center else TA_LEFT)
    return [Spacer(1, 8), Paragraph(f"Listino di riferimento: {listino_riferimento()} · I prezzi sono soggetti a variazioni senza preavviso.", st)]
