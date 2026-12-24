# PRD — Portomare: Gestione Cantiere Nautico

## Changelog
- **2026-06** — **Magazzino: carico rapido**: accanto alla freccia rossa ↓ (scarico) aggiunta freccia verde ↑ (`btn-carico-{id}`, movimento `tipo:"carico"`, motivo "Carico rapido"); colonna rinominata "Carica / Scarica"; `doMovimento(art, tipo)` unifica la logica.
- **2026-06** — **Lista di scelta accessori di serie**: `GET/PUT /api/gommoni/dotazioni-serie` (`gommoni_settings{id:"dotazioni_serie"}.voci`, ordinata, dedup). Nel dialog gommone: select "Scegli dalla lista…" + campo nuova voce (che si aggiunge anche alla lista) + "Gestisci lista di scelta" per eliminare voci solo dalla lista (non dai modelli). Precaricate 13 voci tipiche.
- **2026-06** — **Accessori di serie = lista propria per modello**: `GommoneModello.accessori_serie: List[str]` (testo libero, aggiungi/rimuovi a chip, suggerimenti da altri modelli via datalist), del tutto separata dagli accessori optional; rimosso `accessori_serie_ids` (dati migrati). Preventivo copia i nomi; PDF scheda e preventivo li stampano.
- **2026-06** — **Accessori di serie per modello**: `GommoneModello.accessori_serie_ids` (checklist nel dialog modello, filtrata per serie con prezzo per taglia); snapshot `GommonePreventivo.accessori_serie` (nomi) compilato alla scelta del gommone, mostrato nel form (riquadro verde), escluso dal menu optional, stampato nel PDF preventivo e nella scheda caratteristiche.
- **2026-06** — **Preventivo gommone – voci motore**: aggiunti campi `cavetteria` e `batteria` (oltre a `montaggio`) su `GommonePreventivo(Create)`; form con 3 voci separate "Montaggio e collaudo", "Cavetterie e comandi", "Batteria"; riepilogo UI, PDF (sezione MOTORIZZAZIONE con "Totale motorizzazione") e totale lista includono le nuove voci.
- **2026-06** — **Scheda tecnica singolo gommone**: `GET /api/gommoni/caratteristiche.pdf?modello_id=` genera il PDF del solo modello (titolo "GOMMONE GEB — <modello> · Scheda tecnica"); icona PDF per riga nel catalogo (`btn-scheda-gommone-{id}`).
- **2026-06** — **PDF accessori per serie**: `GET /api/gommoni/accessori.pdf?serie=Job|Sirio|Tsunami&iva=escl|incl` (layout come i listini GEB originali, nota IVA e piè di pagina). Tab Accessori: selettore IVA + pulsanti PDF Job/Sirio/Tsunami. Tabella accessori estratta in `_accessori_tables()` condivisa col listino pubblico.
- **2026-06** — **Fix tasto Elimina**: `window.confirm` è bloccato nella preview in iframe (ritorna false). Creato `components/ConfirmDialog.jsx` (`confirmDialog()` promise + `ConfirmHost` montato in App.js) e sostituite tutte le 15 chiamate `window.confirm` (gommoni, DDT, Suzuki, magazzino, lavori) con `await confirmDialog(...)`.
- **2026-06** — **Accessori GEB per taglia + PDF presentazione**: `GommoneAccessorio` ora ha `serie`, `specifiche`, `prezzi_per_modello` (taglia→prezzo IVA ESCLUSA), `di_serie`; seed `scripts/seed_accessori_geb.py` (45 accessori Sirio/Tsunami). Tab Accessori raggruppato per serie con colonne taglia e IVA incl. tra parentesi; preventivo filtra per serie/taglia del gommone e inserisce prezzo IVA inclusa (o "di serie" a 0); listino PDF accessori per serie/taglia. Documenti per modello generici: `POST/GET(.pdf)/DELETE /api/gommoni/modelli/{id}/doc/{omologazione|presentazione}` (`DocumentoButton.jsx`). Prezzi pubblici importati dall'utente uniti nei modelli seed (610→620).
- **2026-06** — **Catalogo Gommoni GEB reale**: importati i 14 modelli da "CARATTERISTICHE GOMMONI G.E.B." (`backend/scripts/seed_gommoni_geb.py`, upsert per modello). Nuovi campi `lunghezza_interna_cm`, `categoria_ce`, `potenza_min_hp`, `specchio` su modelli/preventivi, form, PDF caratteristiche (griglia 3×4) e PDF preventivo, prompt AI.
- **2026-06** — **Promemoria backup**: `GET /api/backup` registra `ultimo_backup` in `app_settings{id:"backup_info"}`; `GET /api/backup/ultimo` ritorna data, giorni trascorsi e `scaduto` (≥7 giorni o mai). Home mostra banner ambra con pulsante "Salva backup ora" quando scaduto, altrimenti riga verde "Ultimo backup: …".
- **2026-06** — **Backup in cartella scelta con rotazione 3 copie**: `lib/backupFolder.js` usa `showDirectoryPicker` (Chrome/Edge) per chiedere la cartella, scrive `backup_geb_completo_<ts>.json` e cancella le copie più vecchie oltre 3; fallback a `showSaveFilePicker` o download classico su browser non supportati (Firefox/Safari).
- **2026-06** — **Backup generale v3**: `GET /api/backup` esporta TUTTE le collezioni (escluse `users`/`password_reset_tokens`) + file GridFS (PDF omologazione) in un JSON con `collections`, `files`, `settori`, `counts`; `POST /api/restore` generico (sovrascrive solo le collezioni presenti, ripristina GridFS) e retro-compatibile con i vecchi backup v2 a chiavi top-level. Dialog ripristino Home mostra riepilogo per settore.
- **2026-06** — **Nuovo modulo DDT & Foglio di destinazione** (`/ddt`, `backend/routers/ddt.py`, `pages/ddt/*`): DDT editabile (numero auto N/anno, data, cessionario, destinazione idem/diversa, righe merce, causale/porto/colli/peso/vettore/aspetto, note), catalogati per anno con filtro e ricerca; PDF DDT fedele al modello ODS; Foglio di destinazione PDF (mittente GEB + destinatario grande + note aggiuntive `note_destinazione`); rubrica indirizzi (`ddt_indirizzi`) richiamabile dal DDT e salvabile al volo. Collezioni: `ddt`, `ddt_indirizzi`. Testing agent iteration_16: 12/12 backend + frontend OK.
- **2026-06** — **Inventario PDF magazzino**: la data non è più automatica; il pulsante apre un dialog "Data inventario" (default oggi, modificabile) e il PDF riporta "Inventario al gg/mm/aaaa" (`GET /api/magazzino/inventario.pdf?data=YYYY-MM-DD`, 400 se non valida).
- **2026-06** — **Gommoni: omologazione PDF + AI caratteristiche**: per ogni modello pulsante "Carica omologazione" (PDF in GridFS `gommoni_omologazioni`, endpoint `POST/GET(.pdf)/DELETE /api/gommoni/modelli/{id}/omologazione`), badge verde "Omologazione" per aprirlo, sostituire o rimuovere. Nel dialog modello pulsante "Rileva caratteristiche con AI" (`POST /api/gommoni/import-ai-scheda`) che compila i campi da scheda tecnica PDF/foto. Prompt import AI esteso (carena/CE, tessuto grammatura, dotazioni complete, note) e tabella anteprima import con tutte le colonne.
- **2026-06** — **Nuovo modulo Gommoni GEB** (`/gommoni`, `backend/routers/gommoni.py`, `pages/gommoni/*`): catalogo gommoni editabile (modello, dimensioni, Ø tubolare, compartimenti, persone, HP max, peso, carena, tessuto, dotazioni, prezzo pubblico); accessori optional CRUD; sconti globali per tipologia (privati/lavoro/concessionari) in `gommoni_settings.sconti`; PDF listino pubblico, listino cantiere per categoria (`?categoria=`), caratteristiche; import AI (Gemini) listini/schede; preventivi gommone (G2026-NNN) con accessori, motore Suzuki opzionale, montaggio, anteprima e PDF. Collezioni: `gommoni_modelli`, `gommoni_accessori`, `gommoni_settings`, `gommoni_preventivi`. Testato con testing agent (iteration_15, 29/29 backend + frontend OK).
- **2026-06** — **Specifiche motore nel preventivo Suzuki**: il seed (`suzuki_seed.derive_specs`) deriva trim / avviamento / comandi dalla sigla Suzuki (E=elettrico, R=a distanza, T/Z/P/G o ≥40HP=Power Trim & Tilt, H/barra=da barra). Catalogo ripopolato (62 modelli). Aggiunto campo "Comandi" nel form preventivo e nella scheda tecnica del PDF (griglia 3×4).
- **2026-06** — **Motori in offerta casa madre**: pulsante "Motori in offerta" in tab Modelli → `pages/suzuki/OfferteDialog.jsx` (checkbox + prezzo imposto IVA incl.). Nuovo endpoint `PUT /api/suzuki/offerte` `{offerte:{id:prezzo}}` (azzera i non selezionati). Modelli con `prezzo_offerta>0`: Sc.1/Sc.2 bloccati a 0% e badge OFFERTA nell'editor listino concessionario e nel PDF (guadagno calcolato sul prezzo imposto); listino pubblico PDF mostra vecchio prezzo barrato + prezzo imposto + "OFFERTA". Preventivi già usano `prezzo_offerta` come base.
- **2026-02-19** — **Refactor Suzuki.jsx** (1059 → 33 righe, –97%) spezzato in `pages/suzuki/` con 10 file: `common.jsx` (helpers), `LogoPdfButton.jsx`, `ModelloDialog.jsx`, `ImportAIDialog.jsx`, `ModelliTab.jsx`, `CondizioniPreventivoButton.jsx`, `PreventivoDialog.jsx`, `PreventiviTab.jsx`, `LegendaDialog.jsx`, `LegendaTab.jsx`. Tutti i data-testid preservati.
- **2026-02-19** — **Refactor ClienteForm.jsx** (1220 → 652 righe, –47%) spezzato in `pages/cliente-form/` con 4 sotto-componenti.
- **2026-02-19** — **Aliquota IVA globale** configurabile in Impostazione dati cantiere (`Cantiere.iva_percentuale`, default 22%). Usata dinamicamente da Suzuki `_calc_totale` (form live + PDF) per costo acquisto IVA incl. e allarme sotto-costo.
- **2026-02-19** — **Allarme sotto-costo Suzuki**: nuovo campo `prezzo_acquisto_concessionario` (IVA escl.) nel preventivo. Backend/frontend mostrano margine (verde/rosso) e riquadro rosso "⚠ ATTENZIONE: PREZZO SOTTO COSTO" se il netto motore è inferiore all'acquisto IVA incl.
- **2026-02-19** — **Layout PDF Suzuki riorganizzato**: sezioni "COSTO MOTORE" → barra "NETTO MOTORE SCONTATO" evidenziata → "INSTALLAZIONE E ACCESSORI" → "TOTALE PREVENTIVO".
- **2026-02-19** — **Anteprima PDF unificata** in tutta l'app (Suzuki, Tubolari, Contratti, Clienti, ClienteForm) con nuovo componente `components/PdfPreviewOverlay.jsx` basato su react-pdf. Include paginazione + zoom, no download automatico.
- **2026-02-19** — Lunghezza minima password uniformata a **5 caratteri** ovunque.
- **2026-02-16** — Preventivo Suzuki: base prezzo cambiata da "listino IVA escl." a **"pubblico IVA incl."**.
- **2026-02-16** — Refactoring **Magazzino.jsx** (2411 righe) spezzato in cartella `pages/magazzino/` con 12 file.



## Problem Statement (Original, IT)
"Una app di gestione clienti per un cantiere nautico
Nome, cognome, tipo di barca e lunghezza,
Tipo di sosta dentro/fuori,
Se fuori calcolo dei costi della copertura, alaggio e varo, note dei lavori eseguiti, costo antivegetativa, costo manutenzione motore.
Sono circa 200 posti barca"

## User Choices
- Autenticazione: **Password unica condivisa** (utente singolo, nessuna email richiesta in UI). Backend usa `ADMIN_EMAIL` internamente.
- Recupero password: **PIN di recupero master** (default `347260`, cambiabile da Impostazioni). Reset diretto senza email.
- Costi: **Tariffe base configurabili + override manuale per cliente**
- Extra: **Export Excel/CSV** + integrazioni future
- Lingua: **Italiano**
- Design: nessuna preferenza → tema Premium Maritime (Deep Ocean navy + Teak orange, Fraunces + Chivo)

## Personas
- **Titolare cantiere / segreteria**: gestisce l'anagrafica dei 200 posti barca, monitora entrate stimate e scadenze
- **Meccanico / responsabile lavori**: aggiorna note lavori eseguiti e scadenze manutenzione

## Architecture (2026-02)
Backend spezzato in moduli (`server.py` ora 112 righe, prima 2761):
- `database.py` — Mongo client, logger, TOTAL_POSTI
- `models.py` — Pydantic (Cliente, Tariffe, Lavoro, Cantiere, ecc.)
- `helpers.py` — serialize, calcola_costi, _euro
- `auth.py` — JWT + endpoints + seed_admin
- `pdf_builders.py` — PDF preventivo + storico multi-anno
- `routers/*.py` — un file per dominio: tariffe, clienti, lavori, stats, export, cantiere, backup, preventivo, report, anni


## Iter30 (2026-02-XX) — Autenticazione con recupero password
- ✅ Backend `auth.py`: JWT session estesa a **30 giorni**, endpoint `POST /forgot-password`, `POST /reset-password`, `POST /change-password`. Token di reset 32-byte urlsafe, TTL 1h, single-use, TTL index MongoDB.
- ✅ Backend `email_service.py`: integrazione Resend gestita Emergent (EMERGENT_EMAIL_KEY). Template HTML italiano per password reset.
- ✅ Backend `server.py`: `api_router` ora ha `dependencies=[Depends(get_current_user)]` — tutte le rotte `/api/*` (tranne `/api/auth/*`) richiedono cookie di sessione valido. 401 senza auth.
- ✅ Admin seed cambiato a `sanpalmie@gmail.com` / `Portomare2026!`. Email di recupero **fissa** `info@gebnautica.it` (env `OWNER_EMAIL`).
- ✅ Frontend `App.js`: nuovo `AuthProvider`, rotte pubbliche `/login`, `/forgot-password`, `/reset-password`, tutto il resto dentro `ProtectedRoute`.
- ✅ Frontend nuove pagine `ForgotPassword.jsx` e `ResetPassword.jsx`, link "Password dimenticata?" in `Login.jsx`.
- ✅ Frontend `Layout.jsx`: mostra utente loggato in sidebar + bottone **Esci**.
- ✅ Frontend `Impostazioni.jsx`: sezione "Sicurezza account" con cambio password (verifica password attuale).

## Iter41 (2026-02-14) — Applica ricarico fornitore a tutti gli articoli
- ✅ Backend `POST /api/magazzino/fornitori/{fid}/applica-ricarico`: ricalcola `prezzo_listino = prezzo_acquisto × (1 + ricarico%)` per TUTTI gli articoli del fornitore, saltando quelli senza prezzo di acquisto. Ritorna `{articoli_aggiornati, articoli_saltati, totale, ricarico_percent}`.
- ✅ Frontend `Magazzino.jsx` tab Fornitori: nuovo bottone icona **%** in ogni riga (disabled se ricarico non impostato) che apre AlertDialog di conferma prima del ricalcolo.
- ✅ Frontend `FornitoreForm`: quando si modifica il ricarico % predefinito e si salva, viene aperto automaticamente l'AlertDialog "Vuoi applicare il nuovo ricarico X% a tutti gli articoli?".
- ✅ Test manuale curl: Gibellato (6 articoli, ricarico 55%): tutti aggiornati con prezzo listino esatto (pa × 1.55, arrotondato 2 dec). Errori 404/400 gestiti.

- ✅ E2E test manuale: login → hit `/api/clienti` con cookie 200, senza cookie 401. Forgot → email 202 Accepted a info@gebnautica.it → token DB → reset → login con nuova password → change-password → login con originale ✅.

## Iter31 (2026-02-XX) — Magazzino accessori nautici + AI vision + Password toggle
- ✅ **Password toggle** su Login/Reset/Cambio password: nuovo componente `PasswordInput.jsx` con icona occhio, `type=text/password` togglabile.
- ✅ **Backend router** `routers/magazzino.py` (~450 righe) con endpoint per Fornitori, Articoli, Movimenti, scan AI e export:
  - CRUD Fornitori (`/magazzino/fornitori`): elimina distacca articoli collegati.
  - CRUD Articoli (`/magazzino/articoli`): filtri per q/fornitore/categoria/sotto_scorta, endpoint categorie distinct, count sotto scorta.
  - Movimenti (`/magazzino/movimenti`): tipi `carico`/`scarico`/`rettifica`, aggiornamento automatico giacenza, storico.
  - **AI scan** (`/magazzino/scan-articolo`, `/magazzino/scan-ddt`) via **Gemini 3 Flash** (emergentintegrations + `EMERGENT_LLM_KEY`): estrae codice/nome/descrizione/prezzo da foto singolo articolo, oppure lista articoli da foto DDT italiano.
  - **Bulk import** (`/magazzino/importa-articoli`): dopo scan DDT crea articoli nuovi o incrementa giacenza degli esistenti (match per codice), registra movimenti "Carico da DDT".
  - **Export PDF** listino (`/magazzino/listino.pdf`) filtrabile per fornitore/categoria, formato tabellare Reportlab.
  - **Export Excel** inventario (`/magazzino/inventario.xlsx`): colonne complete + calcolo valore giacenza + totale.
- ✅ **Modelli**: `Fornitore`, `Articolo`, `MovimentoMagazzino` + Create variants + `ScanArticoloRequest/ScanDDTRequest`.
- ✅ **Frontend page** `Magazzino.jsx` con 3 tab (Articoli / Fornitori / Movimenti):
  - Tab Articoli: KPI (totali, sotto scorta, categorie, valore), search + filtri fornitore/categoria/sotto-scorta, riga rossa se sotto scorta, immagine miniatura, edit/delete, 3 modalità inserimento (manuale / Scan foto AI / Scan DDT AI), export PDF listino filtrato + Excel inventario.
  - Tab Fornitori: CRUD completo.
  - Tab Movimenti: carico/scarico/rettifica con dialog dedicato, tabella storico con badge tipo.
- ✅ **Nav**: nuova voce "Magazzino" (icona Package) nel sidebar tra Posti Barca e Report.
- ✅ **Indici MongoDB**: `articoli.codice`, `articoli.nome`, `movimenti_magazzino.articolo_id`, `movimenti_magazzino.created_at`.
- ✅ E2E test manuale: CRUD fornitore/articolo (200), PUT articolo (200), movimenti carico→15 rettifica→8, listino PDF 200 2.3KB, inventario XLSX 200 5.5KB, AI vision Gemini scan-articolo su immagine dummy HTTP 200 con JSON valido.



## Iter32 (2026-02-XX) — Magazzino ↔ Clienti + Ordine Fornitore PDF + upload DDT
- ✅ **Backend `models.py`**: `Lavoro` esteso con `articoli_magazzino: List[dict]`; `MovimentoMagazzino` esteso con `cliente_id`, `cliente_nome`, `lavoro_id`; `ScanDDTRequest` accetta anche `file_base64` + `mime_type` (per PDF).
- ✅ **Backend `routers/lavori.py`**: nuovo helper `_scarica_articoli_magazzino` che, alla creazione di un lavoro, valida stock, decrementa la giacenza di ogni articolo indicato e genera un movimento **scarico** collegato a cliente+lavoro. Il costo del lavoro è auto-incrementato del valore degli articoli (Σ qt × prezzo_unitario). In PUT gli articoli sono ignorati per evitare doppi scarichi.
- ✅ **Backend `routers/magazzino.py`**: nuovo endpoint `GET /magazzino/ordine-fornitore.pdf?fornitore_id=` che genera un PDF ordine per il fornitore (o globale) con TUTTI gli articoli sotto scorta, intestazione cantiere, tabella evidenziata, colonna "Q.tà da ordinare" suggerita. Endpoint `POST /magazzino/scan-ddt` ora accetta anche PDF (converte prima pagina a PNG via PyMuPDF a 200 DPI).
- ✅ **Frontend `LavoriSection.jsx`**: nel dialog "Nuovo lavoro" nuova sezione "Articoli dal magazzino" con select per aggiungere articolo, quantità/prezzo editabili, alert giacenza insufficiente, totale live "manodopera + articoli". Le righe lavoro mostrano ora i badge degli articoli usati.
- ✅ **Frontend `Magazzino.jsx`**: nuovo bottone globale **"Ordine PDF"** (icona ShoppingCart) accanto a Listino/Inventario. Nella tab Fornitori ogni riga ha una icona ShoppingCart che scarica l'ordine PDF filtrato per quel fornitore. Nel tab Movimenti la colonna motivo mostra ora `Cliente: Cognome Nome` in blu se il movimento è collegato a un cliente/lavoro. Il dialog Scan DDT ora accetta **JPG/PNG/PDF** (max 8MB) con card dedicata per PDF.
- ✅ E2E test: POST lavoro con 2 articoli (FLT × 2 + AN × 1) → costo 211€, giacenze 10→8 e 2→1 ✅, movimenti con `cliente_nome="Rossi Mario"` e `lavoro_id` ✅. Ordine PDF `fornitore_id=X` HTTP 200 ✅. Scan DDT PDF → prima pagina convertita e AI legge fornitore/righe.

## Preventivo + Contratto in un unico PDF (2026-02)
- Nuovo endpoint `GET /api/clienti/{id}/preventivo-contratto.pdf` che genera preventivo, poi contratto (usando `cantiere.contratto_template`) e li unisce con `pymupdf.insert_pdf`

## Iter33 (2026-02-XX) — Ripristino giacenza automatico su DELETE lavoro
- ✅ **Backend `routers/lavori.py`**: `DELETE /lavori/{id}` ora legge `articoli_magazzino` del lavoro, ripristina la giacenza di ogni articolo (idempotente rispetto ad articoli eliminati dal magazzino) e genera per ciascuno un movimento **carico** con motivo `"Storno lavoro eliminato · Cliente X"`, mantenendo il collegamento `cliente_id`/`lavoro_id`. Risposta: `{ok, giacenze_ripristinate, articoli_saltati}`.
- ✅ **Frontend `LavoriSection.jsx`**: la conferma di eliminazione ora avvisa esplicitamente ("Verranno ripristinate le giacenze di N articoli"). Toast di successo mostra il numero di giacenze ripristinate.
- ✅ E2E: creato lavoro con 3pz su articolo giacenza 20 → 17. DELETE → 20 ✓. Movimenti: scarico -3 + carico +3 di storno ✓. Edge case articolo eliminato dal magazzino → `articoli_saltati:1`, nessun errore ✓.

- Refactor: builder contratto estratto in `build_contratto_pdf_bytes(cliente, cantiere, testo, titolo)` in `routers/contratti.py`, riusato dal nuovo endpoint

## Iter34 (2026-02-XX) — Hotfix pagina bloccata
- 🐛 **Fix `TypeError: nav.map is not a function`** in `Layout.jsx`: la costante `nav` (array del menu) veniva sovrascritta dalla local `const nav = useNavigate()` introdotta con la feature Logout. Ora `useNavigate()` è assegnato a `navigate` per evitare shadow.
- ✅ **`lib/api.js`**: aggiunto timeout 30s e interceptor axios su risposta 401 che reindirizza automaticamente a `/login?redirect=<path>` — evita spinner infiniti quando la sessione scade a metà navigazione.
- ✅ **`Clienti.jsx`**: `.then` sostituito con `try/catch` + `.finally` per rimuovere lo spinner e mostrare un toast in caso di errore di rete.
- ✅ **`server.py` CORS**: `allow_origins` esplicito su `FRONTEND_URL` (anziché `*`) per essere compatibile con `allow_credentials=True` nei browser moderni.


## Iter35 (2026-02-XX) — Articoli magazzino in Lavorazioni extra del preventivo cliente
- ✅ **`ClienteForm.jsx`**: nella sezione "Lavorazioni extra" affianco al bottone "Aggiungi voce" ora c'è un select "+ Da magazzino" (icona Package) che elenca tutti gli articoli. Selezionando un articolo viene aggiunta automaticamente una lavorazione_extra con descrizione `[CODICE] Nome` e prezzo = `prezzo_listino`. Gli articoli sono caricati all'apertura del form.
- ℹ️ **Nota di design**: in fase di preventivo/inserimento cliente lo stock NON viene decrementato (nessun lavoro effettivo eseguito). Il decremento continua ad avvenire solo quando si crea un `Lavoro` reale dalla sezione "Storico lavori" del cliente.

- Nuovo bottone icona (FileSignature) sulla riga cliente in `Clienti.jsx` accanto al PDF preventivo
- Verificato: 3 pagine totali con "PREVENTIVO", "CONTRATTO" e "CLAUSOLE VESSATORIE" presenti nel PDF unificato

## Iter36 (2026-02-XX) — Quantità articolo su preventivo cliente
- ✅ **`ClienteForm.jsx`**: bottone "Da magazzino" ora apre un **Dialog** (invece di select singolo) con:
  - selettore articolo (mostra codice + prezzo unitario + U.M.)
  - input **quantità** (default 1, step 0.01, auto-focus)
  - anteprima live: `[COD] Nome × Q  ·  Q × prezzo = TOTALE`
  - indicatore giacenza corrente accanto al campo quantità
- ✅ La lavorazione_extra viene aggiunta come `descrizione = "[COD] Nome × Q pz"` con `prezzo = Q × prezzo_listino` calcolato lato client. Il totale del preventivo si aggiorna automaticamente.



## Iter37 (2026-02-XX) — Ricerca live articolo magazzino nel dialog preventivo
- ✅ **`ClienteForm.jsx`** — Dialog "Da magazzino" rifatto con combobox custom:
  - Input di ricerca con auto-focus che filtra in tempo reale su **codice + nome + descrizione + categoria** (case-insensitive)
  - Lista scrollabile (max 56 righe visibili) con icona, codice, nome, descrizione, prezzo/UM, giacenza, categoria
  - Selezionato l'articolo, viene mostrata una card di conferma con bottone "X" per cambiare selezione
  - Fallback: lista vuota → messaggio "Nessun risultato per '...'", magazzino vuoto → messaggio dedicato
  - Se articoli > 30 senza query, mostra hint "Digita per cercare tra N articoli…"
- ✅ Build frontend pulita (nessun warning nuovo).

## MQ nel PDF + Larghezza personalizzata (2026-02)

## Iter38 (2026-02-XX) — Magazzino orientato al Listino prezzi (non tracking giacenza)
- ✅ **`Magazzino.jsx` — nuova impostazione**: la sezione è pensata come **listino aggiornabile a ogni acquisto**, non come tracking di giacenza in tempo reale.
- ✅ **KPI ripensati**: `Articoli in listino` · `Categorie` · `Fornitori attivi` · **`Ricarico medio %`** (calcolato automaticamente su `(prezzo_vendita - prezzo_acquisto) / prezzo_acquisto`). Rimosse le card "Sotto scorta" e "Valore giacenza".
- ✅ **Tabella articoli** ricentrata su listino: colonne **Codice · Articolo · Categoria · Fornitore · Prezzo acquisto · Prezzo vendita · Ricarico % · Azioni**. Rimosse le colonne Q.tà e Scorta min. dalla vista principale. Ricarico visualizzato in verde primary se ≥ 20%, rosso se negativo.
- ✅ **Filtro "Solo sotto scorta"** rimosso dai filtri principali (contraddiceva l'orientamento listino).
- ✅ **Form articolo** riordinato: Codice + Fornitore in prima riga, Nome/Descrizione centrali, Categoria + UM, poi **Prezzo acquisto + Prezzo vendita** con card di anteprima ricarico calcolato + margine assoluto (€). Foto e Note come prima. Rinominato "Prezzo listino" → **"Prezzo vendita"** (più chiaro).
- ✅ **Sezione "Inventario (opzionale)"** collassabile in fondo al form, mostra Quantità + Scorta minima solo quando serve fare inventario. Badge con q.tà corrente quando la sezione è chiusa se giacenza > 0.
- ✅ Build frontend pulita.
- ℹ️ Il tab "Movimenti" resta disponibile per chi vuole tenere lo storico dei carichi/scarichi manuali. Il collegamento con i Lavori del cliente (scarico automatico + ripristino su DELETE) continua a funzionare per chi lo usa.

- Nuovo campo Cliente `larghezza_personalizzata` (opzionale): se impostato sovrascrive la larghezza automatica a scaglioni
- Helper `larghezza_barca(lunghezza, larghezza_personalizzata)` gestisce l'override
- Nel PDF preventivo la sezione Imbarcazione mostra ora "L. 8 m × 3 m (24 mq)" così il cliente vede la superficie applicata
- Nel form cliente, sotto la lunghezza, l'hint mostra in tempo reale la larghezza (con indicazione "personalizzata" se override attivo) e i mq

## Iter39 (2026-02-XX) — Bottone "Gestione magazzino" in Home
- ✅ **`Home.jsx`**: aggiunto nell'hero, subito dopo "Gestione clienti", un bottone **"Gestione magazzino"** (icona Package, `data-testid="cta-magazzino"`) che porta a `/magazzino`. Stesso stile outline dell'altro CTA per coerenza visiva.

## Iter40 (2026-02-XX) — Ricarico % editabile nel form articolo
- ✅ **`Magazzino.jsx` — ArticoloForm**: nuovo campo **Ricarico % (modificabile)** subito dopo i due prezzi. Comportamento bidirezionale:
  - Se il prezzo di acquisto è impostato e l'utente scrive un ricarico → il **prezzo di vendita** si ricalcola automaticamente (`acquisto × (1 + ricarico/100)`).
  - Se il prezzo di vendita viene modificato manualmente → il ricarico si aggiorna a sua volta nel campo (perché il valore mostrato è derivato).
  - Se non c'è ancora il prezzo di acquisto, il valore inserito viene memorizzato come "ricarico atteso" con un toast informativo che invita a inserire prima il costo.
- ✅ La card riassuntiva "Ricarico calcolato · margine €" resta visibile quando entrambi i prezzi sono presenti.


- Nuovo input "Larghezza personalizzata (m)" accanto alla lunghezza (lasciare vuoto per auto)
- Sosta (dentro/fuori/temporanea), Copertura e Antivegetativa ora calcolati sulla **superficie occupata** in mq = lunghezza × larghezza a scaglioni
- Larghezza automatica: **≤ 6,50 m → 2,5 m · ≤ 9 m → 3 m · > 9 m → 4 m** (helper `larghezza_barca` in `helpers.py`)
- Tariffe rinominate a €/mq (chiavi campo invariate per compatibilità DB, solo etichette e listino PDF aggiornati)

## Iter41 (2026-02-XX) — Aggiorna prezzi da DDT + Ricarichi default per categoria
- ✅ **Modello `RicaricoCategoria`**: nuova collezione `ricarichi_categoria` `{id, categoria, ricarico_percent, created_at}`.
- ✅ **Backend `magazzino.py`** nuovi endpoint:
  - `GET /magazzino/ricarichi-categoria` · `POST /magazzino/ricarichi-categoria` (upsert su categoria unica) · `DELETE /magazzino/ricarichi-categoria/{id}`
- ✅ **`POST /magazzino/importa-articoli`** ora accetta `aggiorna_prezzi` e `mantieni_ricarico`:
  - **Articolo esistente**: se aggiorna_prezzi=True aggiorna `prezzo_acquisto` col nuovo prezzo DDT; se mantieni_ricarico=True, ricalcola `prezzo_listino` conservando la percentuale di ricarico corrente (`(old_pv - old_pa) / old_pa`). Se il ricarico corrente non è calcolabile prova con il default della categoria.
  - **Articolo nuovo**: se esiste un ricarico default per la sua categoria, calcola `prezzo_listino = prezzo_acquisto × (1 + ricarico/100)`. Altrimenti `prezzo_listino = prezzo_acquisto`.
  - Risposta arricchita con `prezzi_aggiornati` (contatore).
- ✅ **`Magazzino.jsx`**: nuovo bottone **"Ricarichi categoria"** (icona Percent) nella toolbar Articoli. Dialog dedicato con lista + inline edit + delete + aggiunta rapida (dropdown categorie esistenti oppure input libero).
- ✅ **Dialog Scan DDT**: nuovo box "Gestione prezzi articoli esistenti" con 2 checkbox (`Aggiorna prezzo di acquisto` + `Mantieni il ricarico corrente`) attive di default, che passano i flag alla chiamata di import. Toast finale include `N prezzi aggiornati`.

## Iter42 (2026-02-XX) — Conferma eliminazione anche sui Ricarichi
- ✅ **`Magazzino.jsx` — RicarichiCategoriaDialog**: la rimozione di un ricarico predefinito adesso passa da un AlertDialog con conferma (prima era diretta). Testo del prompt personalizzato: "Vuoi rimuovere il ricarico predefinito per **[categoria]** (+X%)? I nuovi articoli di questa categoria non useranno più un ricarico automatico."
- ✅ Le altre eliminazioni del Magazzino avevano già la conferma: Articoli (con avviso movimenti collegati) e Fornitori (con avviso che gli articoli restano senza fornitore).


## Iter43 (2026-02-XX) — DDT: riconoscimento sconto e IVA 22%, editabile
- ✅ **Backend `scan-ddt`** — Prompt Gemini riscritto per spiegare esplicitamente le colonne DDT:
  - `prezzo_listino_ivato` = prezzo unitario IVA compresa (22%)
  - `sconto_percent` = percentuale sconto
  - `importo_netto` = prezzo unitario NETTO scontato IVA esclusa (= vero prezzo di acquisto)
  - `iva_percent` intestazione DDT (default 22)
- ✅ **Backend fallback matematico**: se l'AI legge solo 2 dei 3 valori (listino/sconto/netto), il backend calcola il mancante (`netto = listino/1.22 × (1-sconto/100)`, `sconto = (1 - netto / (listino/1.22)) × 100`).
- ✅ Retrocompatibilità: `prezzo_unitario` (usato dall'endpoint `importa-articoli`) è alias del `importo_netto` così l'articolo viene salvato con il prezzo di acquisto corretto.
- ✅ **Frontend ScanDDTDialog** — Tabella preview con 3 nuove colonne editabili:
  - **Listino IVA €** · **Sconto %** · **Netto acquisto €** (evidenziato in primary come valore chiave)
  - Ricalcolo bidirezionale live: modifichi Listino/Sconto → si aggiorna il Netto; modifichi il Netto → si aggiorna lo Sconto.
  - Nota in fondo tabella: "IVA assunta al 22%. Modifica anche solo lo sconto se non è stato riconosciuto".
- ✅ Build frontend pulita.

- ✅ E2E test: setup 2 ricarichi (Ferramenta +40%, Vernici +25%), articolo esistente `FTST-01` pa=10 pv=15 (ricarico 50%). Import DDT con `mantieni_ricarico=true` e prezzo nuovo 12 → risultato pa=12 pv=18 ricarico=50% ✓. Nuovo articolo `NUOVO-01` categoria Ferramenta pa=0.50 → pv=0.70 (+40% da default) ✓.

- Restano al metro lineare: lavaggi stagionali, maggiorazione scafo sporco, movimentazione/taccaggio fuori sede

## Iter44 (2026-02-XX) — Ricarico % predefinito per Fornitore (prevale su quello di categoria)
- ✅ **Modello `Fornitore`**: nuovo campo opzionale `ricarico_default_percent: Optional[float] = None`. Esteso anche `FornitoreCreate`.
- ✅ **Backend `magazzino.py`**: nuovo helper `_default_markup_for_articolo(fornitore_id, categoria)` che risolve la priorità: **1) ricarico fornitore → 2) ricarico categoria → 3) nessuno**.
- ✅ **`importa-articoli`** ora usa il nuovo helper sia per articoli nuovi che per quelli aggiornati senza ricarico corrente calcolabile.
- ✅ **Frontend `FornitoriTab`**: nuova colonna **Ricarico %** in tabella fornitori (badge primary se impostato, "—" altrimenti).
- ✅ **Frontend `FornitoreForm`**: nuovo campo **"Ricarico % predefinito"** con hint "Applicato ai nuovi articoli di questo fornitore importati da DDT. Ha priorità sul ricarico di categoria." Lasciando il campo vuoto si torna al fallback categoria.
- ✅ E2E test verificato: fornitore con ricarico 45% + categoria Vernici 25%. Import nuovo articolo Vernici → prezzo vendita = 100 × (1+45/100) = 145 ✓ (ricarico fornitore ha battuto quello di categoria come atteso).

- Verificato: L=5m (mq 12,5) sosta 2250€; L=8m (mq 24) sosta 4320€; L=10m (mq 40) sosta 7200€ + copertura 1800€ (tariffe default)


## Iter45 (2026-02-XX) — Report Spese Accessorie separato dal magazzino
- ✅ **Nuovo modello `SpesaAccessoria`** `{id, tipo, descrizione, importo, data, fornitore_id, fornitore_nome, documento_ref, note, created_at}` con 7 tipi predefiniti: bancarie, trasporto, spedizione, imballo, assicurazione, carburante, altro.
- ✅ **Backend endpoints**: `GET /magazzino/spese` (filtri tipo/fornitore/anno) · `POST` · `PUT` · `DELETE` · `GET /magazzino/spese-report` (aggregato per tipo via pipeline MongoDB con totali e count).
- ✅ **Backend `scan-ddt`**: prompt Gemini esteso per distinguere **articoli fisici** vs **spese accessorie** (banking, trasporto, imballo…). Response include ora `spese_accessorie`. Import DDT salva le spese nella collezione dedicata (non nel magazzino).
- ✅ **`importa-articoli`** accetta `spese_accessorie[]`, `documento_ref`, `data_documento`. Risposta include `spese_salvate`.
- ✅ **Frontend `Magazzino.jsx`**: nuovo tab **"Spese"** con KPI totale + 3 badge per tipo top, riepilogo per tipo con barre percentuali, tabella filtrabile per tipo, add manuale + delete con AlertDialog di conferma.
- ✅ **ScanDDTDialog**: dopo la preview articoli, se sono state rilevate spese appare la sezione **"Spese accessorie rilevate"** (evidenziata primary) con select tipo + descrizione + importo editabili e checkbox selezione. Toast conclusivo mostra "N spese salvate".
- ✅ E2E: 3 spese create (bancarie 8.50, trasporto 25+32=57, imballo 15) → report aggregato: totale 80.50€, trasporto 57€ (2 voci), imballo 15€, bancarie 8.50€ ✓.

## Toggle ricambi motore ON/OFF (2026-02)
- Nuovi campi Cliente + ClienteCreate: `filtro_olio_attivo`, `anodi_interni_attivo`, `anodi_esterni_attivo`, `olio_piede_attivo`, `ingrassaggio_attivo` (default True) + varianti `_2_attivo` per il 2° motore
- `calcola_ricambi` accetta i flag e azzera le voci disattivate
- UI: 5 toggle per motore (Filtro olio · Kit anodi interni · Kit anodi esterni · Olio piede · Ingrassaggio) sotto al Girante
- Verificato: 118€ delta per filtro+anodi + 24€ per olio piede (2l × 12€/l) + 30€ per ingrassaggio, coerente con le tariffe

## Preventivo condizioni editabili + Pagina Contratti (2026-02)
- Nuovi campi in Cantiere/CantiereUpdate: `preventivo_interno_titolo/testo`, `preventivo_piazzale_titolo/testo`, `preventivo_esclusi_titolo/testo`, `preventivo_condizioni_titolo/testo`, `contratto_template` (tutti editabili in Impostazioni)
- I 4 blocchi vengono stampati automaticamente in coda al PDF preventivo (default con testo da riferimento, ricambi INCLUSI)
- Nuova pagina `/contratti` (voce sidebar dedicata): selezione cliente + titolo + textarea (pre-caricata dal template) → genera PDF con intestazione, dati cliente, clausole e spazio firma
- Nuovo router backend `routers/contratti.py` con `POST /api/contratti/pdf` (nessun salvataggio in DB, solo download PDF)
- **Contratto v2 (2026-02)**: nuovo template legale completo (11 sezioni: parti/dati, oggetto giuridico, oggetti a bordo, assicurazione, limitazione responsabilità, sicurezza, pagamento/ritenzione, contestazioni, manleva, foro, clausole vessatorie art. 1341 c.c.). Supporto `**grassetto**` e sostituzione placeholder `{{cognome}}` `{{nome}}` `{{codice_fiscale}}` `{{indirizzo}}` `{{telefono}}` `{{email}}` `{{tipo_barca}}` `{{lunghezza}}` `{{potenza_motore}}` `{{posto_barca}}` `{{data_oggi}}`

## Motorizzazione Entrobordo/Fuoribordo (2026-02)
- Nuovo campo `tipo_motore` (fuoribordo/entrobordo, default fuoribordo) su 1° e 2° motore in Cliente + ClienteCreate
- **Fuoribordo**: manodopera a 4 scaglioni HP (`motore_labor_2_15hp`, `motore_labor_fino_40hp`, `motore_labor_40_150hp`, `motore_labor_oltre_150hp`)
- **Entrobordo**: tariffa unica `motore_labor_entrobordo` (default 250 €) valida per qualsiasi HP
- Selettore Fuoribordo/Entrobordo nel form cliente e preventivo veloce (per entrambi i motori)

## Core Requirements (static)
- Anagrafica clienti (cognome, nome, tel, email) — visualizzazione sempre nell'ordine Cognome → Nome
- Dati barca (tipo, lunghezza in metri, tipo sosta dentro/fuori, posto barca 1-200)
- Calcolo automatico costi: sosta, copertura, alaggio, varo, antivegetativa, manutenzione motore
- Override manuale per ogni singolo cliente
- Note lavori eseguiti + scadenze antivegetativa e manutenzione motore
- Vista mappa 200 posti barca
- Configurazione tariffe base globali
- Export CSV/Excel

## Implemented (2026-02-18)
- ✅ Backend FastAPI con MongoDB (motor)
  - CRUD `/api/clienti`
  - `/api/tariffe` GET/PUT (con scaglioni motore HP e lunghezza)
  - `/api/calcola-costi` preview costi
  - `/api/stats` KPI dashboard + scadenze prossime 30gg
  - `/api/posti-barca` griglia 200 posti con stato
  - `/api/export/clienti.csv` e `/api/export/clienti.xlsx`
  - Validazioni: posto duplicato, range 1-200, tipo_sosta valido
- ✅ Frontend React con react-router:
  - **Dashboard** — 4 KPI cards, occupancy progress, pie chart, bar chart, scadenze
  - **Clienti** — tabella con ricerca, filtri sosta, export CSV/Excel, PDF preventivo per riga, edit/delete
  - **ClienteForm** — sheet form con auto-calcolo costi live via API, toggle override, storico lavori strutturato, download PDF
  - **Tariffe** — configurazione con scaglioni (alaggio/varo per lunghezza, manodopera motore per HP, ricambi unitari) + simulazione live
  - **Posti Barca** — griglia 200 tile con popover dettagli cliente

## Iteration 2 (2026-02-18)
- ✅ **PDF Preventivo/Fattura** — endpoint `/api/clienti/{id}/preventivo.pdf` con reportlab (tema navy/teak Portomare), include anagrafica, dettaglio costi, scadenze, storico lavori
- ✅ **Storico lavori strutturato** — nuovo model `Lavoro`, CRUD `/api/lavori`, componente `LavoriSection` con dialog crea/modifica/elimina, stati pianificato/in_corso/completato
- ✅ Bottone PDF in ogni riga della lista Clienti + nel form cliente
- ✅ Testing: 17/17 backend, 11/11 frontend passati al 100%

## Iteration 4 (2026-02-19)
- ✅ **Costo olio motore al litro**: `costo_olio_motore` diventa €/L (default 12), moltiplicato per `litri_olio_motore` del cliente
- ✅ **Litri olio motore** aggiunto nella scheda cliente (nuovo campo, default 3L)
- ✅ **Cavalli motore** (HP) evidenziato meglio in griglia 4-col: Cavalli / Litri / N° candele / N° termostati
- ✅ PDF preventivo mostra "Olio: X L" nell'intestazione e la quantità nella riga olio motore

## Iteration 5 (2026-02-19)
- ✅ **Home landing page** (`/`) con logo, nome cantiere, slogan, indirizzo completo, contatti, orari, sito web, P.IVA. Card stats "Attività in corso". CTA Dashboard / Clienti / Impostazioni.
- ✅ **Impostazioni Cantiere** (`/impostazioni`): editor completo con caricamento logo (base64, PNG/JPG/SVG max 2MB, preview live)
- ✅ **Endpoint `/api/cantiere` GET/PUT** con modello Cantiere (12 campi)
- ✅ **PDF preventivo dinamico**: header mostra logo (se caricato) + nome cantiere + riga contatti completa (indirizzo, telefono, email, P.IVA)
- ✅ **Sidebar Layout dinamica**: brand-link → Home, logo/nome caricati da /api/cantiere
- ✅ **Sosta fuori sede** (nuovo tipo_sosta): sostituisce costo sosta con `costo_movimentazione` (€/m) + `costo_taccaggio` (€/m). Nessuna copertura/alaggio/varo.
- ✅ **Lavaggi stagionali**: switch e costi separati per inizio + fine stagione
- ✅ **Maggiorazione scafo sporco**: applicata automaticamente quando antivegetativa disattivata (€/metro)
- ✅ Testing iter5: 47/47 backend, 100% frontend

## Iteration 8 (2026-02-19)
- ✅ **Multi-anno**: ogni cliente e lavoro ora ha campo `anno` (default anno solare corrente)
- ✅ **Endpoint `/api/anni`**: lista anni con conteggio clienti · POST `/api/anni/apri` per creare nuovo anno (con opzione `duplica_da` che copia clienti e ricalcola costi con tariffe correnti) · DELETE `/api/anni/{anno}` per cancellare completamente un anno
- ✅ Tutti i GET filtrabili per anno: `/clienti`, `/stats`, `/posti-barca`, `/report/incassi` accettano `?anno=X`
- ✅ **Vincolo posto barca** ora unico **per anno** (posto #42 nel 2026 e posto #42 nel 2027 sono validi)
- ✅ **YearContext + YearSelector**: dropdown in sidebar con lista anni + conteggio clienti + azioni "Apri nuovo anno" (con conferma e opzione duplica) e "Elimina anno" (con warning). Selezione salvata in localStorage
- ✅ Tutte le pagine (Clienti, Dashboard, Report, PostiBarca) ricaricano dati al cambio anno
- ✅ Testing iter8: 21/21 backend + frontend flows verificati

## Iteration 7 (2026-02-19)
- ✅ **Autenticazione rimossa** su richiesta utente
- Backend `/api/*` routes ora pubbliche (rimosso `Depends(get_current_user)` da api_router). Router `/api/auth/*` e seed admin ancora presenti nel codice ma non utilizzati.
- Frontend: rimossi `ProtectedRoute`, `AuthProvider`, redirect a `/login`, bottoni logout in Home e sidebar. Ripristinato Layout originale.
- App accessibile direttamente senza credenziali.
- ✅ **Endpoint `/api/backup` GET** — esporta clienti, lavori, tariffe, cantiere in JSON scaricabile
- ✅ **Endpoint `/api/restore` POST** — ripristina completamente da JSON, con validazione pydantic e overwrite totale
- ✅ **Export PDF bulk**: nuovo endpoint `/api/export/preventivi.zip` che genera un archivio con un PDF per ogni cliente (filename `{posto}_{cognome}_{nome}.pdf` sanitizzato)
- ✅ **Autenticazione JWT email/password**:
  - Modello `users` in Mongo con bcrypt hash, seed admin automatico da `.env` (ADMIN_EMAIL/ADMIN_PASSWORD)
  - Auth router: `/api/auth/login`, `/api/auth/register`, `/api/auth/logout`, `/api/auth/me`
  - Cookie httpOnly `access_token` + supporto Bearer token
  - Tutti gli endpoint `/api/*` protetti tramite dependency router-level
  - Frontend: `AuthProvider` + `ProtectedRoute` + pagina `/login` + logout in sidebar e in Home
  - Admin default: `admin@portomare.it` / `portomare2026` (aggiorna in Impostazioni consigliato)
- ✅ Testing iter6: 73/73 backend, 7/7 frontend flows

## Iter9 (2026-02-20) — 4 richieste utente
- ✅ **PDF Report pagamenti stampabile** — nuovo endpoint `GET /api/report/pagamenti.pdf?anno=YYYY&stato=tutti|pagati|non_pagati`. Tabella con Posto, Cliente, Barca, Totale, Stato (verde/rosso), data pagamento. Header con logo/nome cantiere, riepilogo (totali pagati/non pagati), totale finale filtrato. Ordina per cognome.
- ✅ **Filtro Report per stato pagamento** — dropdown in `/report` (data-testid `select-filtro-stato`) con opzioni Tutti/Pagati/Non pagati. Filtra la tabella client-side e passa `stato` al link PDF. Contatore clienti filtrati accanto al dropdown.
- ✅ **Ricambi motore separati 1°/2° motore**:
  - Nuovo campo `girante_2_attivo` in `Cliente`/`ClienteCreate` (Optional[bool]=None per evitare bug reset).
  - Nuovi campi `costo_manodopera_motore_2` e `costo_ricambi_motore_2_totale` esposti dal calcolo.
  - `calcola_costi` restituisce `ricambi_dettaglio` e `ricambi_2_dettaglio` distinti.
  - PDF preventivo con **due tabelle motore separate** ("1° Motore — X HP" e "2° Motore — X HP"), ognuna con proprio subtotale header.
  - Form cliente mostra **due breakdown separati** in UI + toggle "Girante 2° motore" (data-testid `switch-girante-2`).
- ✅ **Backup accessibile in Home** — nuova card in `/` con bottoni "Salva backup" (data-testid `btn-home-backup-download`) e "Recupera backup" (data-testid `btn-home-restore-open`) + dialog di conferma ripristino. Bottoni Impostazioni conservati.

## Iter9 Testing
- ✅ Backend: 8/8 pytest cases in `/app/backend/tests/test_iter9_pdf_and_secondo_motore.py` (report PDF, calcola-costi motore 2, POST/GET cliente, PUT regression pagato+girante_2_attivo preserved, preventivo PDF con motore 2)
- ✅ Frontend self-test: Home backup buttons, Report filter+PDF href params, ClienteForm secondo motore + girante-2 toggle + entrambi i breakdown (subtotali 657€ + 657€ visibili)

## Iter10 (2026-02-20) — Ordine alfabetico + Lavorazioni extra
- ✅ **Ordinamento alfabetico case-insensitive per cognome** in tutti gli endpoint che restituiscono liste clienti: `GET /api/clienti`, `report_pagamenti`, `report_pagamenti.pdf`. Ordine: cognome asc, poi nome asc, ignorando maiuscole/spazi iniziali.
- ✅ **Lavorazioni extra per cliente** (max 20):
  - Nuovo campo `lavorazioni_extra: List[dict]` su `Cliente` (default []) e `Optional[List[dict]] = None` su `ClienteCreate` (per preservare in PUT parziale).
  - Helper backend `_sanitize_lavorazioni_extra`: cap a 20 (→ 400 se superato), normalizza a `{descrizione: str, prezzo: float}`, filtra righe con desc vuota E prezzo 0.
  - Helper `_totale_extra(doc)` riutilizzato in `/api/stats`, `/api/report/incassi` (nuova categoria "lavorazioni_extra"), `/api/report/pagamenti`, `/api/report/pagamenti.pdf`, PDF preventivo.
  - PDF preventivo: nuova sezione **"LAVORAZIONI EXTRA"** con tabella descrizione + prezzo + riga totale, inclusa nel totale principale ("Lavorazioni extra" come voce aggregata).
  - Frontend `ClienteForm.jsx`: sezione dedicata con `+ Aggiungi voce` (max 20), input descrizione + prezzo, pulsante X per rimozione, subtotale extra, contatore "X / 20 voci". Toast se limite raggiunto. Sommato nel "Totale annuale stimato".
  - Frontend `Clienti.jsx`: funzione totale include lavorazioni_extra.
  - Frontend `Report.jsx`: aggiunta categoria "Lavorazioni extra" con colore dedicato (#5A7A9A).

## Iter10 Testing
- ✅ Backend: 10/10 pytest cases in `/app/backend/tests/test_iter10_alpha_and_extra.py`
- ✅ Frontend self-test: ordine alfabetico visibile (Bianchi→Catra→Figo→Rossi→Sandra→Verdi), sezione Lavorazioni extra funzionante (subtotale 730€, totale annuale 2427€), rimozione voce OK

## Iter11 (2026-02-20) — Manodopera motore a 4 fasce
- ✅ Tariffe: aggiunta nuova fascia **2-15 HP** (default 90 €) accanto alle esistenti 16-40 / 41-150 / oltre 150 HP.
  - Backend: nuovo campo `motore_labor_2_15hp` in `Tariffe`/`TariffeUpdate`, logica `calcola_motore_labor` estesa a 4 scaglioni.
  - Frontend: pagina Tariffe con nuova riga "Da 2 a 15 HP", label aggiornati "Da 16 a 40 HP" / "Da 41 a 150 HP" / "Oltre 150 HP". Simulazione preview aggiornata. Hint fasce in ClienteForm aggiornato.
  - Verificato: HP=10 → €90 · HP=30 → €180 · HP=100 → €320 · HP=300 → €550. PUT del solo `motore_labor_2_15hp` non resetta le altre tariffe.

## Iter12 (2026-02-20) — Assegnazione posto barca automatica
- ✅ Nuovo endpoint `GET /api/posti-barca/next?anno=X&escludi_cliente_id=Y` che ritorna il primo posto libero (1-200) per l'anno indicato, escludendo opzionalmente il posto occupato dallo stesso cliente (utile in modifica).
- ✅ Frontend `ClienteForm.jsx`: pulsante ⚡ (Zap icon) accanto al campo "Posto barca" con `data-testid="btn-posto-auto"`. Click → chiama endpoint, riempie il campo e mostra toast con posto assegnato + posti liberi rimasti.

## Iter13 (2026-02-20) — Antivegetativa e Scafo sporco spunte indipendenti
- ✅ Prima: `antivegetativa_attiva=false` implicava automaticamente maggiorazione scafo sporco. Ora sono 2 spunte separate e indipendenti (4 combinazioni possibili).
- ✅ Backend: nuovo campo `scafo_sporco_attivo: bool = False` su `Cliente`, `Optional[bool] = None` su `ClienteCreate`. Signatura `calcola_costi` aggiornata (17° parametro). Endpoint preview `/api/calcola-costi`, POST/PUT `/api/clienti`, duplicazione anno tutti aggiornati.
- ✅ **Migrazione automatica** all'avvio: clienti esistenti con `costo_scafo_sporco > 0` ricevono `scafo_sporco_attivo=True`, tutti gli altri `False`. Idempotente (basata su `$exists`).
- ✅ Frontend `ClienteForm.jsx`: nuovo toggle "Scafo sporco" (data-testid `switch-scafo-sporco`) accanto ad "Antivegetativa". Rimosso il warning giallo obsoleto. Aggiunto info-testo quando entrambi sono OFF. Preview costi include il nuovo parametro.
- ✅ Test 4 combinazioni backend:
  - OFF/OFF → antivegetativa=0, scafo=0
  - ON/OFF → antivegetativa=200, scafo=0
  - ON/ON → antivegetativa=200, scafo=120
  - OFF/ON → antivegetativa=0, scafo=120
- ✅ Migrazione verificata: Bianchi (scafo 90€) e Semp (scafo 75€) preservati con scafo=True; altri 8 clienti con antivegetativa attiva → scafo=False.

## Iter14 (2026-02-20) — Copertura come spunta indipendente
- ✅ Prima: `costo_copertura` era applicato automaticamente per `tipo_sosta="fuori"`. Ora è **una spunta indipendente** (`copertura_attiva`) applicabile su qualsiasi tipo di sosta.
- ✅ Backend: nuovo campo `copertura_attiva: bool = False` (`Optional[bool]=None` in Update). Signature `calcola_costi` 18° parametro. Preview/POST/PUT/duplicazione anno aggiornati.
- ✅ **Migrazione iter14 all'avvio**: clienti con `costo_copertura > 0` ricevono `copertura_attiva=True` (rtr e Verdi preservati con costo 270€ e 360€), altri `False`. Idempotente.
- ✅ Frontend `ClienteForm.jsx`: nuovo toggle "Copertura" (data-testid `switch-copertura`) accanto ad Antivegetativa e Scafo sporco.
- ✅ **Bug fix** collaterale iter13: aggiunti `f.scafo_sporco_attivo` e `f.copertura_attiva` al vettore delle deps di `useEffect` per il ricalcolo preview (mancavano — il toggle non triggerava la refetch).
- ✅ Test 4 casi backend + frontend: dentro+COP-ON=2407€ / dentro+COP-OFF=2207€ (diff 200€), aggiungendo scafo=+120€ → 2527€. API network capture conferma le call.

## Iter16 (2026-02-20) — Copertura bloccata su sosta al coperto
- ✅ Frontend `ClienteForm.jsx`: quando `tipo_sosta === "dentro"` la spunta **Copertura** è disabilitata (opacità 50%, descrizione dinamica "Non applicabile con sosta al coperto") e forzata a `false` tramite `useEffect`.
- ✅ Component `ToggleRow` esteso con prop `disabled`.
- ✅ Test frontend: default (dentro) → disabled=True. Passa a "A terra (fuori)" → abilitato, click ON → totale 3.512€. Ritorno "Al coperto" → disabled=True, totale torna a 2.392€ (copertura esclusa).

## Iter15 (2026-02-20) — Olio piede a litri (come olio motore)
- ✅ Prima `costo_olio_piede` era un costo fisso (25 €). Ora la tariffa è **per litro** e il costo è moltiplicato per la quantità.
- ✅ Backend: nuovi campi `litri_olio_piede: float = 1.0` (default 1L per compat) e `litri_olio_piede_2: float = 1.0` su `Cliente`, `Optional[float]=None` su `ClienteCreate`. Signature `calcola_ricambi` e `calcola_costi` aggiornate. Preview/POST/PUT/duplicazione anno passano i nuovi parametri.
- ✅ PDF preventivo: righe "Olio piede" ora mostrano "X L" e importo = X × tariffa.
- ✅ Frontend: nuovo campo "Litri olio piede" nel form (1° motore) e "Lt olio piede 2°" nel blocco 2° motore. Griglia motore passata da 4 a 5 colonne su desktop. Breakdown dettaglio mostra "(XL)".
- ✅ Tariffe: label aggiornata "Olio piede — Costo per litro".
- ✅ Test: 1L → olio_piede=25€, 3L → 75€ (+50€ nel totale), 0.5L → 12.5€. Toggle re-calcolo funzionante grazie a `litri_olio_piede` nelle deps `useEffect`.
## Iter40 (2026-02-20) — BUGFIX: servizi opzionali sempre visibili
- 🐛 **BUG risolto**: quando si disattivava lo switch "Motore presente" il condizionale nascondeva **tutti** i servizi opzionali (antivegetativa, scafo sporco, copertura, lavaggi, alaggio/varo), impedendo di configurare un cliente senza motore che voleva questi servizi.
- ✅ Restrutturato JSX: la griglia di ToggleRow è ora **fuori** dal condizionale `primo_motore_attivo` e sempre visibile. Solo i 5 input motore (HP/olio/olio piede/candele/termostati) + il toggle "Sostituzione girante" restano condizionati.
- ✅ Rimossi tag di chiusura orfani (`</>` e `)}` lasciati dal refactoring).
- ✅ **Testing_agent iter14: 100% PASS frontend**. Backend testato: motore OFF + antivegetativa + lavaggi + alaggio/varo × 2 → totale 1650€ (senza costi motore).

## Iter39 (2026-02-20) — Spunta 1° motore (motore presente si/no)
- ✅ Backend: nuovo campo `primo_motore_attivo: bool = True` su `Cliente` (Optional in `ClienteCreate`). Default True per non alterare i clienti esistenti.
- ✅ `calcola_costi`: quando `primo_motore_attivo=False` manodopera + ricambi del 1° motore vengono azzerati (il costo_manutenzione_motore resta somma di eventuale 2° motore).
- ✅ Endpoint `/api/calcola-costi` accetta il nuovo parametro. Test: HP=50 attivo → manodopera ~150+ricambi. HP=50 disattivo → tutto zero.
- ✅ POST/PUT clienti, preventivo_pdf_inline, duplicazione anno, ricalcola-anno passano il parametro.
- ✅ Frontend `ClienteForm.jsx`: nel blocco "1° Motore" nuovo Switch **"Motore presente"** (`switch-primo-motore`, default ON). Se OFF, i campi HP/olio/candele/termostati/girante vengono sostituiti da un box "Motore disattivato" e nessun costo motore viene calcolato.

## Iter38 (2026-02-20) — Eliminato riquadro Simulazione dalla pagina Tariffe
- ✅ Rimosso interamente il pannello sticky "Simulazione" (input lunghezza/HP/sosta/olio/candele/termostati + preview + totale).
- ✅ Rimossa la funzione helper `PreviewRow` e tutte le state variabili `simL/simHP/simSosta/simGiorni/simOlio/simCandele/simTermostati`.
- ✅ Rimossi gli import non più usati (`Select` da shadcn).
- ✅ Layout ora single-column full-width per i gruppi di tariffe (grid-cols-1 anziché lg:grid-cols-3).

## Iter37 (2026-02-20) — Simulazione completa personalizzabile
- ✅ Aggiunto **Select "Tipo di sosta"** (`select-simulazione-sosta`): Al coperto / Su piazzale / Fuori sede / Temporanea. Il costo sosta si ricalcola con la formula corretta per ciascun tipo.
- ✅ Se scelto "Temporanea" appare input **N° giorni** (`input-simulazione-giorni`).
- ✅ Nuovi input configurabili in grid a 3 colonne: **Olio (L)**, **Candele**, **Termostati** — tutti impattano il calcolo ricambi motore in tempo reale.
- ✅ Sottotitolo dinamico mostra la configurazione attuale ("Sosta su piazzale · 4L olio, 4 candele, 1 termostato").

## Iter36 (2026-02-20) — Simulazione tariffe: potenza motore personalizzata
- ✅ Aggiunto input "Potenza motore (HP)" (`input-simulazione-hp`, default 120) accanto al campo lunghezza (grid 2 colonne).
- ✅ Ricalcolo automatico della manodopera in base allo scaglione (2–15, 16–40, 41–150, oltre 150 HP).
- ✅ Sotto il titolo compare lo **scaglione manodopera** in uso ("Scaglione manodopera: 41–150 HP") così l'utente vede subito quale bracket si sta applicando.
- ✅ Titolo dinamico "Barca Nm · X HP".

## Iter35 (2026-02-20) — Home: rimosso "Attività in corso" e rinominato bottone
- ✅ Bottone hero `cta-dashboard` label da "Vai al gestionale" a **"Panoramica"**.
- ✅ Rimosso completamente il riquadro laterale "Attività in corso" (`home-stats`) con clienti gestiti / posti barca / entrate stimate.
- ✅ Card "Sede & contatti" ora a larghezza piena (grid-cols-1) invece di occupare 2/3 della riga.

## Iter34 (2026-02-20) — Simulazione tariffe con lunghezza personalizzata
- ✅ Nel riquadro "Simulazione" della pagina Tariffe, aggiunto input numerico "Lunghezza barca (metri)" (`input-simulazione-lunghezza`, default 8m).
- ✅ Al variare della lunghezza si aggiornano in tempo reale tutte le voci (sosta, copertura, alaggio/varo con etichetta ≤5m/>5m, antivegetativa) e il totale annuale (`simulazione-totale`).
- ✅ Titolo dinamico "Barca Nm · 120 HP" che riflette il valore inserito.

## Iter33 (2026-02-20) — Storico cliente multi-anno PDF
- ✅ **Backend**: nuovi endpoint `GET /api/clienti-nominativi` (lista distinct cognome+nome con anni per ognuno) e `GET /api/clienti-storico.pdf?cognome=X&nome=Y` (PDF A4 dello storico).
- ✅ **Layout PDF A4**: header cantiere con logo, intestazione "STORICO CLIENTE + nome", sezione anagrafica (contatti, imbarcazione, anni tracciati), poi per ogni anno (in ordine decrescente): barra navy "ANNO YYYY", tabella costi dettagliati (con voci Alaggio/Varo che includono destinazione e × N mov., lavorazioni extra riga per riga), riga "TOTALE ANNO", stato pagamento colorato.
- ✅ In fondo box teak "TOTALE GENERALE STORICO" con la somma di tutti gli anni.
- ✅ **Frontend Clienti.jsx**: nuovo bottone "Storico cliente" (`btn-storico-cliente`) in header. Al click apre `dialog-storico-cliente` con menu a tendina di tutti i nominativi (cognome nome · anni presenti) e bottone "Genera PDF storico" che scarica il file.
- ✅ Rinominato route da `/clienti/storico.pdf` a `/clienti-storico.pdf` per evitare route-shadowing con la route parametrica `/clienti/{cliente_id}`.
- ✅ Test API: `GET /api/clienti-nominativi` → 12 nominativi. PDF Figo Giorgio (2 anni: 2026+2027) → HTTP 200, 19KB, header PDF valido.

## Iter32 (2026-02-20) — Excel commercialista: selezione anno
- ✅ Home → Azioni rapide → "Excel per commercialista" ora apre un dialog `dialog-export-excel` invece di scaricare direttamente l'anno corrente.
- ✅ Menu a tendina (`select-anno-excel`) con 6 opzioni: anno prossimo + anno corrente (marcato "· anno in corso") + 5 anni precedenti.
- ✅ Bottone "Scarica anno YYYY" (`btn-excel-scarica`) fa il download del file `.xlsx` con i clienti dell'anno selezionato + toast di conferma.
- ✅ Nessuna modifica backend: usa l'endpoint esistente `/api/export/clienti.xlsx?anno=X`.

## Iter31 (2026-02-20) — BUGFIX: modifica tariffa sosta temporanea non salvava
- 🐛 **BUG risolto**: il campo `sosta_temporanea_giornaliera` **mancava nel modello `TariffeUpdate`** → il PUT `/api/tariffe` ignorava silenziosamente la modifica e ripristinava il valore precedente.
- ✅ Aggiunto `sosta_temporanea_giornaliera: Optional[float] = None` in `TariffeUpdate`.
- ✅ Test: PUT 33.5 → GET 33.5 (prima: PUT 33.5 → GET 25.0). Ripristinato valore a 25 per non alterare i clienti esistenti.

## Iter30 (2026-02-20) — BUGFIX: salvataggio cliente sosta temporanea
- 🐛 **BUG risolto**: `create_cliente` e `update_cliente` validavano `tipo_sosta not in ("dentro","fuori","fuori_sede")` **senza includere "temporanea"** → HTTP 400 al salvataggio.
- ✅ Aggiunto "temporanea" nella whitelist di validazione in entrambi gli endpoint POST/PUT `/api/clienti`.
- ✅ Testing_agent iter12: **100% PASS backend+frontend** — creazione end-to-end via UI (Gommone 6m, 5 giorni temporanea) salva correttamente, badge "Piazzale (temp.)", modifica dei giorni funzionante.

## Iter29 (2026-02-20) — Sosta temporanea = sempre su piazzale
- ✅ Migrazione automatica all'avvio: clienti esistenti con `tipo_sosta="temporanea"` ricevono `alaggio_varo_attivo=True` (visto che sono sempre su piazzale).
- ✅ Frontend `ClienteForm.jsx`: quando l'utente seleziona `tipo_sosta="temporanea"`, `alaggio_varo_attivo` viene attivato automaticamente. Testo informativo sotto il campo giorni: "Sosta temporanea = sempre su piazzale (fuori). Tariffa: € / giorno / metro."
- ✅ Lista clienti `Clienti.jsx`: il badge per temporanea ora mostra "Piazzale (temp.)" per riflettere la natura outdoor.

## Iter28 (2026-02-20) — Filtro Pagati/Non pagati e riepilogo incassi
- ✅ **3 card KPI cliccabili** sopra la lista: "Tutti", "Da incassare" (rosso, con totale € e conteggio non pagati), "Incassato" (verde, con totale € e conteggio pagati). Click → filtra la lista.
- ✅ **Dropdown filtro "Pagamento"** (data-testid `filter-pagamento`) affianco al filtro tipo sosta: Tutti / Solo non pagati / Solo pagati.
- ✅ **Nuova colonna "Pagamento"** nella tabella con badge verde "Pagato" o outline rosso "Non pagato".
- ✅ **Toggle rapido pagato/non pagato** (data-testid `btn-toggle-pagato-{id}`) tra le azioni riga: icona check verde se non pagato → segna come pagato (data odierna); icona X rossa se pagato → segna come non pagato.
- ✅ Test PUT diretto backend conferma il flag `pagato` e `data_pagamento` vengono aggiornati.

## Iter27 (2026-02-20) — Sosta temporanea: tariffa × giorni × metri
- ✅ `calcola_costi`: per `tipo_sosta="temporanea"` il costo è ora `lunghezza × giorni × sosta_temporanea_giornaliera` (prima solo `giorni × tariffa`).
- ✅ Aggiornati label pagina Tariffe e PDF Listino: "€ / giorno / metro".
- ✅ Test: L=7 × 10 gg × 25€ = 1.750€. L=5 × 5 gg × 25€ = 625€ (con tariffa base 25).

## Iter26 (2026-02-20) — Home: nuova collocazione e aspetto dei tasti
- ✅ Hero snellito: 3 sole azioni principali ("Vai al gestionale" primario con shadow, "Gestione clienti" outline con icona Anchor, "Info cantiere" ghost).
- ✅ Nuova sezione **"Azioni rapide"** con 3 card icona+titolo+sottotitolo per: Preventivo veloce (card primary evidenziata), Listino prezzi PDF, Excel commercialista. Ogni card con hover lift, ombra e freccia animata.
- ✅ Nuovo componente `QuickActionCard` con supporto onClick e href (download/newTab).

## Iter25 (2026-02-20) — Dettaglio cliente in-app (senza scaricare PDF)
- ✅ Nuovo componente `/app/frontend/src/pages/ClienteDettaglio.jsx`: dialog che mostra il conteggio completo di ogni cliente direttamente in pagina.
- ✅ Sezioni: Sosta & trattamenti · Alaggio & Varo (con destinazione e × N mov.) · Manutenzione motore (dettaglio 1°+2°) · Lavorazioni extra riga per riga · **TOTALE ANNUALE** grande.
- ✅ Info sintesi in alto: barca, sosta, posto, stato pagamento.
- ✅ Nuova icona "occhio" nella lista clienti (`btn-dettaglio-{id}`) apre il dialog. Pulsante "Scarica preventivo PDF" all'interno del dialog per continuità.
- ✅ Nasconde automaticamente le voci a 0 € per una lettura pulita.
- 🐛 **BUGFIX**: il componente `<ClienteDettaglio>` era importato ma non veniva renderizzato nel JSX di `Clienti.jsx` → l'icona occhio non apriva nulla. Aggiunto rendering del componente. Testing_agent iter11: 100% PASS su tutti gli scenari (apertura dialog, contenuto, chiusura Chiudi/ESC/click-esterno, PDF link, totale coerente con lista).

## Iter24 (2026-02-20) — Moltiplicatore movimenti alaggio+varo
- ✅ Backend: nuovo campo `numero_movimenti: int = 1` su `Cliente` (Optional in `ClienteCreate`). `calcola_costi` accetta il parametro e moltiplica `costo_alaggio` e `costo_varo` per il numero di movimenti richiesti (solo con destinazione="marina_di_campo"; per "altra" resta manuale).
- ✅ Endpoint `/api/calcola-costi` accetta `numero_movimenti`. Test: L=8, 3 movimenti → 300€/300€ (100€ forfait × 3).
- ✅ POST/PUT clienti, preventivo_pdf_inline, duplicazione anno e ricalcola-anno passano il nuovo parametro.
- ✅ PDF preventivo: voci "Alaggio × N mov." e "Varo × N mov." (mostrate solo se N>1).
- ✅ Excel export: nuova colonna "N° movimenti".
- ✅ Frontend `ClienteForm.jsx`: nel blocco "Destinazione alaggio / varo" (visibile solo se toggle ON) c'è un input "Numero movimenti (alaggio + varo)" con placeholder e testo esplicativo.

## Iter23 (2026-02-20) — Alaggio/Varo oltre 5 m come forfait
- ✅ Backend `calcola_alaggio` e `calcola_varo`: la tariffa `alaggio_oltre_5m_per_metro` (e la corrispondente per il varo) è ora trattata come **forfait fisso** per barche > 5 m (prima veniva moltiplicata per la lunghezza). Nome del campo mantenuto per compatibilità DB.
- ✅ PDF Listino e pagina Tariffe: descrizione aggiornata a "Forfait per barche > 5 m".
- ✅ Simulazione anteprima Tariffe usa il valore fisso.
- ✅ Test: L=8 → tariffa forfait "oltre 5m" fissa (non 8× moltiplicato). L=4 → tariffa forfait "fino a 5m".

## Iter22 (2026-02-20) — Ricalcolo automatico all'aggiornamento tariffe
- ✅ Backend: nuovo endpoint `POST /api/tariffe/ricalcola?anno=X` che ricalcola i costi di tutti i clienti dell'anno indicato usando le tariffe correnti. Rispetta `override_costi` (non tocca chi ha costi manuali globali) e destinazione="altra" per alaggio/varo (preserva valori manuali di destinazioni diverse).
- ✅ Frontend `Tariffe.jsx`: salvando le tariffe viene automaticamente chiamato l'endpoint con l'anno in corso (`useYear` context). Toast informa "Tariffe aggiornate · N/M clienti YYYY ricalcolati".

## Iter21 (2026-02-20) — Alaggio/Varo modificabili con destinazione "Altra"
- ✅ Frontend `ClienteForm.jsx`: quando `alaggio_varo_attivo=true` e destinazione="altra" i campi Alaggio/Varo mostrano la **tariffa Marina di Campo come punto di partenza** (pre-fill automatico se valore=0). L'utente può poi modificarli liberamente in base alla nuova destinazione.
- ✅ Preserva i valori manuali: cambi di lunghezza/motore non azzerano più i costi alaggio/varo digitati manualmente.
- ✅ Testo di aiuto aggiornato: "Modifica i costi qui sotto se il movimento verso questa destinazione ha un prezzo diverso dalla tariffa di Marina di Campo."

## Iter20 (2026-02-20) — Spunta indipendente "Alaggio e varo"
- ✅ Nuovo campo `alaggio_varo_attivo: bool = False` su `Cliente` (Optional in `ClienteCreate`).
- ✅ `calcola_costi`: quando `alaggio_varo_attivo=True` i costi alaggio/varo vengono **sempre calcolati** indipendentemente dal tipo di sosta (dentro/fuori/fuori_sede/temporanea). Se destinazione="altra" → costi manuali.
- ✅ Endpoint `/api/calcola-costi` accetta `alaggio_varo_attivo`. Verificato: dentro+7m+attivo=marina → 700€/700€. dentro+attivo=false → 0€. attivo+altra → 0€ (manuale).
- ✅ create/update cliente, preventivo_pdf_inline e duplicazione anno passano il nuovo parametro.
- ✅ **Migrazione iter20** all'avvio: clienti con `tipo_sosta="fuori"` esistenti ricevono `alaggio_varo_attivo=True` (preserva comportamento pre-esistente). Idempotente.
- ✅ Frontend `ClienteForm.jsx`: nuovo toggle "Alaggio e varo" (`switch-alaggio-varo`). Blocco destinazione + costi alaggio/varo ora visibile per **qualsiasi tipo di sosta** quando il toggle è attivo. Deps `useEffect` aggiornate.
- ✅ Test CRUD: POST cliente sosta="dentro"+alaggio_attivo=true → costo_alaggio/varo 600€ calcolati. PDF preventivo contiene "Alaggio" e "Varo" ✅.

## Iter19 (2026-02-20) — Export Excel completo per commercialista
- ✅ Backend `/api/export/clienti.xlsx?anno=X`: rigenerato da zero. 33 colonne human-readable in italiano (Anno, Posto, Cognome, Nome, CF, Indirizzo, Contatti, Barca, Lunghezza, Tipo sosta, Destinazione alaggio, tutti i costi separati con "€", Lavorazioni extra €, TOTALE €, Pagato, Scadenze, Note).
- ✅ Formattazione openpyxl: header navy + testo bianco, riga TOTALI arancio con formule `=SUM()` sulle colonne valuta, formato `#,##0.00 "€"`, larghezze personalizzate, freeze panes A2. Filtro per anno con sheet name "Clienti YYYY".
- ✅ Frontend `Clienti.jsx`: bottone Excel passa `?anno=` corrente.
- ✅ Frontend `Home.jsx`: nuovo CTA "Excel clienti (commercialista)" accanto a Listino prezzi.
- ✅ Test: HTTP 200, file .xlsx 7.4KB, riga TOTALI in fondo con formule SUM.

## Iter18 (2026-02-20) — Lavaggi stagionali al metro lineare
- ✅ Backend: `costo_lavaggio_inizio_stagione` e `costo_lavaggio_fine_stagione` ora sono **tariffe al metro** e vengono moltiplicate per la lunghezza barca in `calcola_costi`.
- ✅ PDF Listino: gruppo "Copertura & trattamenti scafo" mostra "€ / metro" per i lavaggi (prima "forfait").
- ✅ Frontend Tariffe: descrizione dei lavaggi aggiornata a "€ / metro".
- ✅ Test API: L=8 con tariffa 80 → 640€ · L=5 → 400€.

## Iter17 (2026-02-20) — Destinazione alaggio/varo (Marina di Campo vs Altra)
- ✅ Nuovi campi `destinazione_alaggio_varo: str = "marina_di_campo"` e `destinazione_altra_nome: str = ""` su `Cliente` (Optional in `ClienteCreate`).
- ✅ `calcola_costi` estesa: se `destinazione_alaggio_varo == "altra"` e `tipo_sosta == "fuori"` → costo_alaggio/varo restituiti a 0 (l'utente li compila manualmente).
- ✅ Endpoint `/api/calcola-costi` accetta il nuovo parametro. Verificato: Marina + 6m → 600€/600€. Altra + 6m → 0€/0€.
- ✅ `create_cliente`/`update_cliente`/`preventivo_pdf_inline`: quando destinazione="altra", i costi alaggio/varo dell'utente sono sempre preservati (bypass di `override_costi`).
- ✅ PDF preventivo: le voci "Alaggio" e "Varo" mostrano il nome destinazione tra parentesi se destinazione="altra" (es. "Alaggio (Portoferraio)").
- ✅ Frontend `ClienteForm.jsx`: nuovo blocco "Destinazione alaggio / varo" (visibile solo per sosta="fuori") con Select 2 opzioni (Marina di Campo / Altra destinazione) + input testo "Nome destinazione" quando "Altra". I campi Alaggio/Varo diventano editabili senza bisogno di override quando destinazione="altra".
- ✅ Test CRUD backend: POST altra+Portoferraio→350€ preservato · PUT switch a marina_di_campo → auto-ricalcolo 750€ per 7.5m ✅

### P1 — enhancements (aggiornato)
- [ ] Calendario scadenze completo con view mensile (shadcn Calendar)
- [ ] PDF export bello (fattura preventivo per cliente)
- [ ] Sistema promemoria email/SMS per scadenze (integrazione Resend/Twilio)
- [ ] Upload foto barca / documenti (object storage)
- [ ] Storico lavori strutturato (invece di note libere): data, tipo, costo, materiali

### P2 — future
- [ ] Multi-utente con ruoli (segreteria vs meccanico)
- [ ] Report annuale con grafici entrate mensili
- [ ] Autenticazione biometrica via WebAuthn
- [ ] Assegnazione automatica posto barca in base a lunghezza
- [ ] Integrazione WhatsApp Business per comunicazioni clienti


## 2026-06 – Foto da fotocamera (Magazzino)
- Aggiunto pulsante "Scatta foto" (input file con `capture="environment"`) accanto a "Da file" in: form articolo, Scan articolo AI, Scan DDT AI. Su cellulare apre la fotocamera posteriore; su PC apre il selettore file.


## 2026-06 – Lavori dal cantiere (app dipendenti)
- Bluetooth verso browser non possibile → scelto: API via internet + QR offline.
- Backend: `routers/dipendenti.py` (CRUD dipendenti con chiave PM-XXXX-XXXX-XXXX hashata sha256; coda `lavori_pending` con approva/rifiuta/import-qr), `routers/mobile.py` (prefisso /api/mobile, header X-Api-Key: me, clienti, articoli, POST lavori con dedupe client_uid). Lavoro ha nuovi campi `ore`, `dipendente`. Backup include `dipendenti`, `lavori_pending`.
- Frontend: pagina /dipendenti "Lavori dal cantiere" (tab Da approvare + Dipendenti e chiavi con QR chiave); PWA pubblica /app-dipendente (login chiave/QR, coda offline in localStorage, Invia, Mostra QR paginato 6 lavori/pagina, manifest.json + sw.js). LavoriSection mostra ore/dipendente.
- Nota: AuthProvider/YearProvider e interceptor 401 saltano il path /app-dipendente (rotta pubblica).
- Test: iteration_17.json (19/19 backend, frontend OK dopo fix ApprovaDialog null + redirect PWA).


## 2026-06 – Programma "nativo" senza dipendenze Emergent
- `backend/ai_client.py`: vision AI con provider da .env → GEMINI_API_KEY (REST Google diretto, modello GEMINI_MODEL default gemini-2.5-flash) oppure fallback EMERGENT_LLM_KEY. Usato da magazzino/suzuki/gommoni.
- `email_service.py`: SMTP standard (SMTP_HOST/PORT/USER/PASSWORD/FROM, es. Aruba) con fallback proxy Emergent.
- index.html ripulito (no emergent-main.js/posthog); rimosso pacchetto @emergentbase/visual-edits (craco lo gestisce come opzionale).
- `deploy/`: Dockerfile.backend, Dockerfile.frontend (build React → Caddy con HTTPS automatico), Caddyfile, docker-compose.yml (mongo, backend, frontend, backup giornaliero), .env.example, INSTALLAZIONE.md (dominio genbnautica.it su Aruba).
- `docs/API_MOBILE.md`: documentazione API app dipendenti.
- `mobile_android/`: progetto Flutter (login chiave/QR, nuovo lavoro, coda, invio, QR paginato). NON compilato/testato in questo ambiente (richiede Android SDK).
- Verifiche: build produzione frontend OK, ai_client OK, backend OK.

## 2026-06 – Costo orario manodopera
- Nuovo campo `costo_orario_manodopera` (Tariffe, default 45 €/h) in pagina Tariffe (gruppo "Manodopera generica") e nel PDF Listino prezzi rimessaggio (sezione MANODOPERA GENERICA).

## 2026-06 – App dipendenti separata dal gestionale
- Host dedicato `lavori.<dominio>` (APP_DOMAIN in deploy/.env): App.js rende SOLO AppDipendente su quel host (`lib/appHost.js`); Caddy espone solo /api/mobile/* (resto 403) e sul dominio principale /app-dipendente reindirizza all host app. QR chiave e link usano REACT_APP_APP_DIPENDENTI_HOST se impostato. In preview resta /app-dipendente.

## 2026-06 – Costo automatico ore
- Approvazione lavoro: costo manodopera = ore × costo_orario_manodopera (Tariffe), precompilato e ricalcolato nel dialogo (modificabile); fallback lato server se costo assente/0.

## 2026-06 – Archivio report dipendenti
- Tab "Archivio report" in /dipendenti: tutti i report ricevuti (nome dipendente, data lavoro, data ricezione, stato), filtri per dipendente/stato, eliminazione singola e multipla (POST /lavori-pending/elimina {ids}). I lavori approvati restano nella scheda cliente.

## 2026-06 – Fix: lavoro approvato non visibile in scheda cliente
- Causa: clienti per-anno; app sceglieva scheda anno più recente. Fix: GET /clienti/{id}/lavori unisce i lavori di tutte le schede annuali della stessa persona (cognome+nome); /api/mobile/clienti sceglie la scheda dell anno corrente.

## 2026-06 – Lavori storico nei totali/preventivi
- Denormalizzazione: `sync_lavori_cliente` (routers/lavori.py) scrive su ogni scheda annuale della persona `costo_lavori` e `lavori_storico` (lavori con data nell anno della scheda). Chiamata su create/update/delete lavoro; migrazione al primo avvio.
- Inclusi in: dettaglio cliente (sezione "Lavori eseguiti"), totale lista clienti, PDF preventivo, PDF storico multi-anno, report/stats (via _totale_extra), export Excel (colonna "Lavori eseguiti €").

## 2026-06 – Lavorazioni esterne
- Collezione `clienti_esterni` (solo nominativo, telefono, note) + `routers/esterni.py`; pagina /esterni con scheda lavori (riusa LavoriSection; POST /lavori accetta id esterno).
- App dipendenti: se il cliente non è in archivio, pulsante "+ Nuovo cliente" (cliente_id null, cliente_nome, nuovo_cliente). In approvazione: scelta "Nuovo cliente esterno" (body esterno_nome → crea esterno e lavoro) oppure "Cliente già in archivio". I clienti esterni compaiono anche nella lista clienti dell app.

## 2026-06 – Conto PDF lavorazioni esterne
- GET /api/esterni/{id}/conto.pdf?anno= (inline) → `build_conto_esterno_pdf` in pdf_builders.py. Pagina /esterni: selettore anno/tutti, pulsante "Conto PDF" per riga e nel dialog scheda; anteprima con PdfPreviewOverlay prima del download.

## 2026-06 – Rifinitura finale (Home professionale)
- Home: griglia 8 riquadri-modulo (`components/ModuleTile.jsx`) con numeri da GET /api/home/riepilogo (stats.py); hero più compatto.
- Sidebar raggruppata (Officina · Vendita · Documenti) con badge "da approvare" aggiornato via evento window `pending-changed` + focus.
- PWA: riquadro "Installa sul telefono" (beforeinstallprompt) in LoginKey.
- Fix da iteration_18: ApprovaDialog carica tariffa prima di inizializzare il form (nessuna race); plurale "1 lavoro".
- Test: iteration_18.json (frontend regression), fix verificati via screenshot.

## 2026-06 – Fix elimina cliente esterno
- DELETE /esterni/{id} ora elimina anche i lavori collegati (via delete_lavoro, ripristina giacenze) invece di bloccare con 400; conferma esplicita nel frontend.

## 2026-06 – Documenti di servizio (Banca & Privacy)
- `routers/servizio.py` + collezione singleton `documenti_servizio`: dati bancari (IBAN → CIN/ABI/CAB/conto calcolati), testo privacy modificabile (default GDPR con segnaposto {cantiere} {indirizzo} {telefono} {email}), POST /servizio/privacy/estrai (AI vision trascrive PDF/foto), GET /servizio/coordinate.pdf[?cliente_id&importo&causale], GET /servizio/privacy.pdf[?cliente_id]. Builder `build_documento_servizio_pdf`.
- Pagina /servizio "Banca & Privacy" (tab Dati bancari / Consenso privacy) con anteprima PDF; voce menu in Documenti.

## 2026-06 – Fix anteprima PDF Banca & Privacy
- Causa: openBlob passa un updater-function a setUrl; in DocumentiServizio veniva salvata la funzione invece dell URL blob. Fix: useState dedicato previewUrl. Nota per il futuro: passare a openBlob sempre un setter di useState diretto.

## 2026-06 – Privacy 1 pagina + verifica backup
- build_documento_servizio_pdf: per il consenso riduce progressivamente scala font/margini finché pdf.page <= 1 (sempre un solo A4).
- Verificato backup GET /api/backup (26 collezioni + GridFS) e POST /api/restore round-trip (marker eliminato, conteggi corretti).

## 2026-06 – Preventivi clienti esterni
- Collezione `preventivi_esterni` (numerazione annuale). Endpoint in routers/esterni.py: GET/POST /esterni/{id}/preventivi, PUT/DELETE /esterni/preventivi/{pid}, GET .../pdf (build_preventivo_esterno_pdf), POST .../converti → crea Lavoro via create_lavoro (scarico magazzino, ore manodopera, costo netto voci non-articolo).
- UI: pulsante "Preventivo" per riga in /esterni; nel dialog scheda tab Lavori eseguiti / Preventivi; editor righe (manodopera a tariffa oraria, ricerca ricambi magazzino con prezzo listino e giacenza, voci libere), sconto/IVA, PDF anteprima, "Crea lavoro".

## 2026-06 – Ricambi non in magazzino nei preventivi esterni
- Riga tipo articolo con articolo_id null: pulsante "Ricambio non in magazzino" + opzione nella ricerca "Aggiungi ... come ricambio non in magazzino". In conversione a lavoro contano nel costo (non scaricano magazzino).

## 2026-06 – Euro spaziato + IVA scorporata
- helpers._euro usa "€" + 2 nbsp (tutti i PDF). Preventivo esterno: ricambi da magazzino inseriti a prezzo netto (listino / (1+IVA)) nel frontend; intestazione colonna "PREZZO (netto)" e nota IVA nel PDF.

## 2026-06 – Azioni rapide spostate in Rimessaggio
- Rimosse da Home (QuickActionCard, dialog Excel). In Clienti.jsx header: Preventivo veloce (ClienteForm mode=preventivo), Listino prezzi PDF, CSV, "Excel commercialista {anno}" (usa anno di lavoro selezionato).

## 2026-06 – ArticoloPicker (ricerca articolo ovunque)
- `components/ArticoloPicker.jsx`: ricerca per codice/nome con elenco risultati (giacenza, prezzo). Sostituisce le tendine in LavoriSection (scheda cliente/esterni), Magazzino → Movimenti (carico/scarico/rettifica) e app dipendenti (NuovoLavoro). Preventivo esterno aveva già la ricerca.

## 2026-06 – Costo manodopera predefinito nel lavoro
- LavoriSection: costo = ore × costo_orario_manodopera (Tariffe) finché l utente non modifica il costo a mano (flag costoManuale); hint "60 €/h da Tariffe". In modifica lavoro il costo non viene ricalcolato automaticamente.

## 2026-06 – Campi numerici vuoti invece di 0
- components/ui/input.jsx: per type=number il valore 0/"0" viene mostrato vuoto (globale); al focus su "0" seleziona il testo. Il salvataggio usa Number(x)||0 quindi nessun impatto.

## 2026-06 – Finestra Nuovo lavoro più grande
- lavoro-dialog max-w-4xl w-[95vw] max-h-[92vh]; descrizione → Textarea 3 righe; materiali 3 righe. esterno-dialog max-w-5xl.

## 2026-06 – Giacenze negative in rosso
- Backend già permetteva negativi. UI: ArticoliTab giacenza <0 in rosso con sfondo (giacenza-{id}), rimosso confirm su scarico oltre giacenza (toast warning "NEGATIVA"); ArticoloPicker e MovimentiTab (Giacenza dopo) in rosso se <0.

## 2026-06 – Fix nome cliente su privacy
- PrivacyTab: campo ricerca con suggerimenti (clienti dedup per persona + esterni) e testo libero; PDF accetta ?nome= (oltre a cliente_id).

## 2026-06 – Fix errore in apertura
- Import duplicato di Input in PrivacyTab.jsx (aggiunto sia da me sia dal testing agent) → "Compiled with problems". Rimossa la riga doppia.

## 2026-06 – Contributo casa madre motori in offerta
- Campo `contributo_offerta` (€ IVA escl.) per modello Suzuki; PUT /suzuki/offerte accetta {offerte, contributi}; azzerato quando il motore esce dall offerta. Netto concessionario = listino netto − contributo (editor listino concessionario + PDF concessionario). Colonna "Contributo casa madre €" nel dialog Motori in offerta.

## 2026-06 – Listino concessionario: colonna IVA inclusa
- Colonna "Listino IVA escl." → "Listino conc. IVA incl." = prezzo_listino × (1+IVA) in ListinoConcessionarioEditor e PDF concessionario (suzuki.py); disclaimer PDF aggiornato. Netto conc. resta IVA escl.

## 2026-06 – Sicurezza password
- Policy password (≥8, maiuscola, numero, simbolo :.-?!) su change-password, reset-password, pin-reset, master-reset. Nuovo endpoint /api/auth/master-reset con super password (sha256 in .env MASTER_PASSWORD_SHA256). RecuperoPin: scelta PIN / Super password + hint policy. ADMIN_EMAIL → sanpalmie@gmail.com.

## 2026-06 – Fix interruttori preventivo rimessaggio
- Il PDF "Dettaglio manutenzione motore" elencava sempre tutti i kit (anodi, filtro, olio piede, ingrassaggio) anche se in OFF. Ora mostra solo le voci attive (flag None = attivo). UI: righe a 0 nascoste nel riepilogo motore. Testato iteration_20 (15/15 backend + frontend OK).

## 2026-06 – Comunicazione Capitaneria (nuova sezione Home)
- Route /capitaneria: modulo Allegato 1 (Ordinanza 61/2023, riferimento modificabile) comunicazione preventiva alaggio/varo, archivio copie in 2 schede (Marina di Campo / Marciana Marina), PDF fedele al modulo, duplica/modifica/elimina, invio email PDF allegato all ufficio (email per porto in Impostazioni, via email_service con attachments). Backend routers/capitaneria.py + pdf_capitaneria.py, collection comunicazioni_capitaneria, settings in app_settings id=capitaneria. Testato iteration_21 (12/12 backend + frontend OK).

## 2026-06 – Modulo Capitaneria fedele all originale + logo
- pdf_capitaneria.py ora renderizza il template ODS ufficiale (backend/templates/comunicazione_capitaneria.ods) cella per cella (bordi, sfondi gialli/grigi, caselle x, overflow testo) con i valori dinamici sovrascritti per posizione; intestazione con logo e dati azienda sopra il modulo. Dipendenza odfpy.

## 2026-06 – Capitaneria: mittente email, ora, misure
- Mittente email configurabile (Impostazioni → "Nome mittente email", default "GEB Nautica") passato a send_email(from_name). Fix perdita focus nel form (componente Sec spostato fuori dal render). Ora con input type=time; lunghezza/pescaggio/larghezza numerici con suffisso mt, stampati nel PDF come "7,50 mt".

## 2026-06 – Capitaneria: stato invio leggibile da cellulare
- ArchivioPorto: su schermi piccoli elenco a schede con badge "Inviata gg/mm/aaaa" (verde) o "Da inviare" (ambra) + pulsante "Invia email"; tabella desktop con stesso badge; contatore "N da inviare" nell intestazione.

## 2026-06 – Capitaneria invio email: robustezza
- Lato server tutti gli invii risultavano riusciti (202 dal servizio email). Frontend: toast "Invio in corso", timeout 90s, messaggio di errore con dettaglio reale, blocco doppio invio, refresh elenco sempre.

## 2026-06 – Capitaneria: anteprima salva in archivio
- "Anteprima PDF" salva prima la comunicazione (stato Da inviare) e mostra il PDF del documento archiviato; il form non si chiude quando si chiude l anteprima. Pulsanti: "Salva, invia dopo" e "Salva e invia email". Scheda mobile con pulsante Anteprima. PdfPreviewOverlay: zoom iniziale ridotto su schermi stretti.

## 2026-06 – Overlay "Script error." su cellulare
- Errore generico cross-origin (script del proxy/CDN, non del codice app) faceva comparire l overlay rosso di sviluppo dopo l invio email (che riusciva). index.js: handler globale che ignora "Script error." senza filename.

## 2026-06 – Capitaneria: PDF nella mail
- Il proxy email Emergent NON supporta allegati. Ora: se SMTP_HOST configurato → PDF allegato via SMTP; altrimenti la mail contiene pulsante/link pubblico sicuro GET /api/capitaneria/pubblico/{token}.pdf (token 64 hex salvato in pdf_token, router non autenticato). Impostazioni mostrano stato SMTP (smtp_configurato). Fix: PUT impostazioni parziale non azzera più le email degli altri porti.

## 2026-06 – Impostazioni casella SMTP da interfaccia
- GET/PUT /capitaneria/smtp (app_settings id=smtp: attivo, host, port, user, password, from_email; password mai restituita), POST /capitaneria/smtp/test (invia prova al mittente stesso). email_service.get_smtp_config(): DB se attivo, altrimenti .env. Errori SMTP → 400 con dettaglio (502 veniva sostituito dalla pagina Cloudflare). Frontend SmtpSettings.jsx dentro Impostazioni Capitaneria.

## 2026-06 – SMTP Aruba: diagnosi
- Credenziali info@gebnautica.it su smtp.aruba.it:465 → 535 authentication rejected; smtps.aruba.it rifiuta IP del server cloud (554). Messaggi errore SMTP differenziati (auth/timeout/rifiuto). Overlay dev "Uncaught runtime errors" disattivato in craco (client.overlay=false). Host SMTP normalizzato in minuscolo.

## 2026-06 – Lavori: articoli non in magazzino con prezzo
- Lavoro.articoli_liberi [{descrizione, quantita, prezzo_unitario, totale}] (models.py, lavori.py _norm_liberi). Costo lavoro = manodopera + magazzino + liberi; PUT ora riceve costo=manodopera e somma gli articoli lato server. UI LavoriSection: riquadro "Altri articoli (non in magazzino)" con pulsante "Aggiungi articolo" (descrizione, q.tà, prezzo), badge nell elenco, righe nel PDF conto. Testato via API (131 → 115,50 su modifica) e screenshot.

## 2026-06 – Conto cliente esterno: righe articoli
- PDF conto esterno (pdf_builders build_conto_esterno): colonne DATA/DESCRIZIONE/Q.TÀ/PREZZO/IMPORTO; riga manodopera (ore × tariffa) + una riga per ogni articolo (magazzino e liberi) con quantità, prezzo unitario e importo nella colonna totali.

## 2026-06 – App dipendenti: articoli non in magazzino
- NuovoLavoro.jsx (PWA): riquadro "Altri articoli (non in magazzino)" + pulsante "Aggiungi articolo" (descrizione, q.tà, prezzo); Coda.jsx invia articoli_liberi; dipendenti.py li salva in lavori_pending e li passa a LavoroCreate in approvazione (costo = manodopera + liberi). ApprovaDialog e PendingTab li mostrano. Testato via API: pending → approva → costo 70 (60 manodopera + 10 articoli).

## 2026-06 – Scorte negative consentite nei lavori
- LavoriSection: rimosso il blocco "giacenza insufficiente"; ora avviso ambra e salvataggio consentito, il magazzino va in negativo (backend già lo permetteva; movimenti e ripristino in eliminazione verificati: 0 → -3 → 0).

## 2026-06 – Selezione articolo: solo nome ben visibile
- ArticoloPicker, righe articolo in LavoriSection, NuovoLavoro (PWA) e PreventivoEsternoDialog: nome articolo grande/leggibile, senza codice né giacenza (solo prezzo a destra).

## 2026-06 – Rinominato il programma: Gestionale GEBnautica
- Sostituito "Portomare" in titolo pagina, login, recupero PIN, sidebar (fallback), manifest PWA, email e PDF di fallback (il nome cantiere reale resta quello di Impostazioni). Cache SW rinominata gebnautica-app-v2.

## 2026-06 – Nuova sezione Consumi e ricavi mezzi
- routers/mezzi.py: CRUD mezzi (db.mezzi) e movimenti (db.mezzi_movimenti: mezzo_id, data, categoria incasso/carburante/riparazione/biglietti/pedaggio/assicurazione/altro, importo, descrizione); /mezzi/riepilogo (12 mesi + totale anno, filtro mezzo), /mezzi/anni, /mezzi/riepilogo.pdf (A4 orizzontale). Frontend /mezzi (Mezzi.jsx + mezzi/TabellaAnno, MezziDialogs), tile Home + nav. Home riepilogo: mezzi_movimenti.

## 2026-06 – Listino: altri servizi e prezzi
- Tariffe.servizi_extra [{nome, unita, prezzo}] (models, PUT /tariffe normalizza). Pagina Tariffe: card "Altri servizi e prezzi" con "Aggiungi servizio" (nome, unità, prezzo, elimina). Listino PDF: sezione "ALTRI SERVIZI" in coda. Token test salvato in /app/memory/tmp/tok.

## 2026-06 – Listino PDF compatto
- /tariffe/listino.pdf: gruppi distribuiti su due colonne bilanciate, font/padding ridotti; resta in 1 pagina A4 anche con 6 servizi extra.

## 2026-06 – Listino PDF: logo grande a sinistra
- Intestazione listino: logo 42x32mm a sinistra, nome azienda e contatti subito a destra del logo.

## 2026-06 – Impostazioni: backup su mobile
- Card Backup & Ripristino: pulsanti impilati a tutta larghezza su schermi piccoli (flex-col, w-full), affiancati da sm in su.

## 2026-06 – Home: scheda backup su mobile
- Home.jsx: card "Backup completo & Ripristino" e promemoria backup con pulsanti impilati a tutta larghezza su schermi piccoli.

## 2026-06 – Controllo mobile completo (390px)
- Verificate tutte le pagine e i tab con script di overflow: corretti TabsList (flex-wrap, h-auto globale in ui/tabs.jsx), pulsanti header Tubolari e Magazzino (flex-wrap), riga clienti esterni (flex-wrap), Home/Impostazioni backup. Tabelle larghe restano scorrevoli orizzontalmente nel loro riquadro senza allargare la pagina.

## 2026-06 – Schede mobile: clienti e Suzuki
- Clienti.jsx e suzuki/ModelliTab.jsx: su schermi < md elenco a schede compatte (nome, posto/barca/lunghezza, badge sosta/pagamento, totale, azioni); tabella nascosta su mobile (hidden md:block). Nessuno scorrimento laterale.

## 2026-06 – Gommoni: accessori optional sempre inseribili
- prezzoAccessorio: taglia senza prezzo specifico → prezzo base; PreventivoGommoneDialog non filtra più gli accessori senza prezzo per la taglia (mostra "prezzo da inserire", importo modificabile). Causa del bug "non mi fa inserire accessori su serie Job".

## 2026-06 – Schede mobile DDT, Rubrica e Gommoni
- DdtTab, RubricaTab, gommoni/CatalogoTab: schede compatte su schermi < md (tabella hidden md:block). Larghezza pagina = schermo.

## 2026-06 – DDT: dialog indirizzo fuori schermo
- ui/dialog.jsx: DialogContent max-h-[92vh] overflow-y-auto, p-4 sm:p-6 (globale). IndirizzoDialog larghezza adattiva; DdtDialog scroll interno solo da md; select rubrica w-full su mobile. Testato iteration_23.

## 2026-10-11 — Restyling mobile 'Lavori da approvare'
- ✅ `dipendenti/PendingTab.jsx`: lista trasformata in schede impilate (header data/origine/costo, cliente a tutta larghezza, chip Dipendente/Ore/Articoli, pulsanti Approva/Rifiuta a tutta larghezza in fondo). `Dipendenti.jsx`: tab a capo, padding/titolo ridotti su mobile. Verificato con screenshot 412px.

## 2026-10-11 — App dipendente: conferma uscita
- ✅ `AppDipendente.jsx`: il pulsante Esci apre un ConfirmDialog ('Esci dall'app'), con avviso del numero di lavori non ancora inviati. Aggiunto `beforeunload` quando loggato per chiedere conferma alla chiusura della scheda/app. Verificato con screenshot.

## 2026-10-11 — Aggiornamento automatico da GitHub (installazione Oracle)
- ✅ `deploy/updater/` (Dockerfile + updater.py): micro-servizio HTTP (porta 9000, token `UPDATER_TOKEN`) che fa `git fetch` per lo stato, e su `/update`: mongodump pre-update in `deploy/backups/`, `git reset --hard origin/<branch>`, `docker compose up -d --build backend frontend`; `/rollback` torna al commit precedente.
- ✅ `docker-compose.yml`: nuovo servizio `updater` (monta `${PROJECT_DIR}` allo stesso path + docker.sock); backend riceve `UPDATER_URL`. `.env.example` + INSTALLAZIONE.md §3b aggiornati (PROJECT_DIR, UPDATER_TOKEN, UPDATE_BRANCH).
- ✅ Backend `routers/aggiornamenti.py` (/api/aggiornamenti/stato|progresso|log|avvia|ripristina) → proxy verso updater; senza env restituisce `disponibile:false` con messaggio "solo su installazione Oracle".
- ✅ Frontend `impostazioni/AggiornamentiCard.jsx`: versione installata, Controlla aggiornamenti, lista novità, Aggiorna ora (conferma), progresso con polling e ricarica automatica, Ripristina versione precedente. Testato in anteprima con updater locale (stato OK, rollback senza precedente → errore gestito).

## 2026-10-11 — Modulo Calendario (/calendario)
- ✅ Backend `routers/calendario.py`: tipi modificabili (app_settings id=calendario_tipi, default Alaggio/Varo/Altro con colore), eventi (collection `calendario_eventi`: data, ora, titolo, tipo_id, note) CRUD + conteggio-mesi; `home_riepilogo.calendario_mese`.
- ✅ Frontend `Calendario.jsx` + `calendario/{MeseGriglia,ElencoEventi,EventoDialog,TipiDialog}.jsx`: vista mese grande, selettore mese/anno + frecce + Oggi, legenda, chip colorati (puntini su mobile), elenco del mese per giorno, dialog nuovo/modifica/elimina, dialog tipi (nome+colore, aggiungi/rimuovi). Tile in Home + voce sidebar. Testato iteration_24 (14/14 backend, frontend OK, mobile OK).
- ✅ (2026-10-11) `calendario/GiornoDialog.jsx`: toccando un giorno si apre il pannello "Agenda del giorno" con elenco grande (tipo, ora/Tutto il giorno, titolo, note complete), matita/cestino per riga, tasto "Aggiungi appuntamento" in fondo (data precompilata). Le intestazioni giorno nell'elenco mensile aprono lo stesso pannello. Verificato con screenshot mobile (apri → aggiungi → elimina).

## 2026-10-11 — Lettore codici a barre (Magazzino + App dipendenti)
- ✅ Libreria `@zxing/browser` (EAN/UPC/Code128/39/QR). Componenti `BarcodeScanner.jsx` (video + mirino, anti-duplicato 2,5s, vibrazione) e `BarcodeButton.jsx` (pulsante+dialog che restituisce il codice).
- ✅ Backend: campo `barcode` su Articolo/ArticoloCreate; ricerca `q` include barcode; `GET /magazzino/articoli/barcode/{codice}` (match esatto case-insensitive su barcode o codice → {trovato, articolo}); `MovimentoCreate` accetta cliente_id/cliente_nome; mobile /articoli espone barcode.
- ✅ Magazzino: tasto "Scansiona codice a barre" → `ScanBarcodeDialog`: scheda articolo (giacenza, acquisto, vendita +IVA), quantità, cliente opzionale, Carica/Scarica (modalità continua), Modifica articolo, "Nuovo articolo con questo codice" (barcode precompilato), input manuale. Campo "Codice a barre (EAN)" con icona scanner in ArticoloForm.
- ✅ App dipendenti: icona scanner accanto al picker articoli → aggiunge l'articolo (o +1 quantità) cercando barcode/codice nei dati locali (offline OK).
- Verificato con screenshot mobile (ricerca manuale, scarico, non trovato → nuovo articolo precompilato). Lettura reale dalla fotocamera da provare sul telefono (serve HTTPS).

## 2026-10-11 — Assistente vocale "Hall"
- ✅ Backend `routers/assistente.py`: POST /api/assistente/interpreta (Claude Sonnet 5 via EMERGENT_LLM_KEY, `ai_client.testo`; contesto = clienti anno corrente/precedente + articoli + tipi calendario; output JSON {azione, parametri, riepilogo, risposta, richiede_conferma}); ricerche (info_articolo, info_cliente, appuntamenti) eseguite subito; POST /api/assistente/esegui per scarico/carico articolo, nuovo lavoro, nuovo appuntamento, nuovo articolo (riusa le funzioni dei router). POST /api/mobile/assistente (chiave dipendente) → azione compila_lavoro.
- ✅ Frontend `components/hall/{useVoce.js, HallWidget.jsx, HallGestionale.jsx}`: FAB microfono (Home + Layout), sheet chat, dettatura Web Speech API it-IT, sintesi vocale (toggle Voce on/off), card di conferma, esempi. App dipendenti: HallWidget in NuovoLavoro compila il modulo (cliente, tipo, descrizione, ore, articoli) — solo online.
- Fix: EMERGENT_LLM_KEY in backend/.env era vuota (ora valorizzata); emergentintegrations aggiornata a 0.2.2.
- Fix post-test (iteration_25): `compilaDaHall` legge clienti/articoli freschi da mobileStore (la closure era stale al primo render) → il cliente viene ora associato correttamente. Test: 13/13 backend, frontend gestionale e app dipendenti OK.
- ✅ (2026-10-11) Hall: parola di attivazione «Hall» (toggle "Di' «Hall»" nel pannello, persistente in localStorage `hall_wake`): riconoscimento continuo in background quando il pannello è chiuso, riconosce "hall/al/ol…" e usa il resto della frase come comando (o chiede "Dimmi" e ascolta). Indicatore pulsante sul FAB. Errori microfono ora mostrati con messaggi chiari (not-allowed → aprire fuori dall'anteprima).
- ✅ (2026-10-11) Hall audio: sblocco della sintesi vocale al primo tap (FAB/mic/invia/conferma/esempi) perché su telefono l'audio parte solo dopo un gesto; `parla()` con cancel+resume+ritardo 80ms, riferimento all'utterance (bug GC), voce italiana. Toggle "Voce on" ora dice "Audio attivo" come prova. Chiusura pannello non interrompe più la risposta vocale.
- (2026-10-11) Hall: avviso in pannello quando l'app gira in iframe (anteprima Emergent): audio/microfono bloccati, pulsante "Apri in una nuova scheda".
- (2026-10-11) Assistente rinominato da Hall a GEB (UI, prompt, parola di attivazione «GEB», motivo movimenti).

## 2026-10-12 — Approvazione lavori: scelta del conto
- ✅ `dipendenti/ClientePicker.jsx` + `ApprovaDialog.jsx`: in approvazione si sceglie sempre a chi attribuire il lavoro — "Somma a cliente esistente" (elenco unico clienti rimessaggio + clienti esterni, ricerca, suggerimenti in base al nome dettato, pre-selezione automatica se c'è corrispondenza) oppure "Nuovo cliente esterno". Anche se il dipendente ha indicato un cliente trovato, si può cambiare. Backend: la voce pending approvata registra il cliente scelto.
- ✅ (2026-10-12) Pulsante GEB trascinabile (pointer events, soglia 8px tap/drag, aggancio al bordo sinistro/destro, posizione salvata in localStorage hall_fab_pos, clamp al resize). Verificato con Playwright.

## 2026-10-12 — Unisci clienti doppi
- ✅ Backend `routers/unisci.py`: POST /api/clienti/unisci e /api/esterni/unisci {principale_id, secondario_id, anteprima} → sposta lavori, lavori_pending, movimenti_magazzino (cliente_id) e preventivi_esterni (esterno_id) sul principale, elimina il secondario; con anteprima=true restituisce solo i conteggi (lavori, totale €, da approvare, movimenti, preventivi).
- ✅ Frontend `components/UnisciDialog.jsx` (ricerca principale, candidati simili in cima, anteprima, conferma) + icona "Unisci" nelle righe/schede di Clienti (btn-unisci-/m-unisci-) e Lavorazioni esterne (btn-unisci-esterno-). Verificato: esterni via API (1 lavoro 40€ spostato), rimessaggio via UI (scheda duplicata eliminata, lavoro passato al principale).

## 2026-10-13 — App dipendenti: Home con saluto + Listino magazzino
- ✅ `app-dipendente/HomeDipendente.jsx`: schermata iniziale con data, "Buongiorno/Buon pomeriggio/Buonasera, <nome>!" e tre scelte grandi (Aggiungi lavoro → pagina inserimento, Listino magazzino, Da inviare con badge). Nav inferiore a 4 tab con icone (Home, Lavoro, Listino, Da inviare).
- ✅ `app-dipendente/Listino.jsx`: ricerca per nome/codice/barcode/categoria + scanner, schede con codice, categoria, giacenza, prezzo vendita e IVA incl. Dati da `/api/mobile/articoli` (ora include categoria, unita_misura, prezzo_listino) salvati sul telefono (offline OK).

## 2026-10-13 — Memo cliente (rimessaggio) in calendario e app dipendenti
- ✅ Campo `memo` su Cliente/ClienteCreate; textarea "Memo" (giallo) in ClienteForm; riquadro Memo in ClienteDettaglio.
- ✅ Calendario: eventi con `cliente_id` opzionale (ricerca cliente in EventoDialog, titolo precompilato); GET eventi arricchiti con cliente_nome/cliente_barca/cliente_memo; memo evidenziato in GiornoDialog e icona "memo" nell'elenco mensile. GEB può passare cliente_id in nuovo_appuntamento.
- ✅ App dipendenti: /api/mobile/clienti include memo; in NuovoLavoro, scelto il cliente, compare "Memo del cantiere". Verificato con screenshot (calendario + app).
- ✅ (2026-10-13) Memo rapido: PATCH /api/clienti/{id}/memo + `components/MemoDialog.jsx`; icona post-it (gialla se presente) in ogni riga/scheda dell'elenco clienti (btn-memo-/m-memo-). Riconoscimento automatico del cliente dal titolo dell'appuntamento (cognome ≥3 lettere) sia in EventoDialog (memo mostrato mentre scrivi, collegamento automatico al salvataggio) sia lato backend `_arricchisci` per eventi già esistenti senza cliente_id (`cliente_auto`).
- ✅ (2026-10-13) Iniziali maiuscole automatiche: `helpers.capitalizza_nome` (gestisce apostrofi/trattini) applicata al salvataggio di clienti (nome/cognome), clienti esterni, dipendenti e nome cliente dettato dai dipendenti. Script una tantum `backend/scripts/normalizza_nomi.py` eseguito (13 clienti, 2 esterni, 1 dipendente normalizzati).
- 🐛 (2026-10-13) Fix pagina bianca dopo 'Unisci clienti': UnisciDialog chiamava onDone prima di onClose e il riepilogo leggeva sorgente.label con sorgente=null → ora onClose() prima di onDone() e guardia `principale && sorgente`. Riprodotto e verificato con Playwright (nessun pageerror).
- ✅ (2026-10-13) ApprovaDialog: articoli dal magazzino modificabili (ArticoloPicker, quantità, rimozione) e altri articoli liberi (descrizione/qta/prezzo) editabili in fase di approvazione; ore già editabili con ricalcolo costo. Dopo l'approvazione modifica da LavoriSection (scheda cliente). Verificato E2E (lavoro 3h + 2 anodi + libero → costo 198,36 €, scarico magazzino).
- ✅ (2026-10-13) Aggiornamenti: UPDATE_REPO (es. repo GitHub 'cantiere v10') allinea automaticamente il remote origin; stato espone repo/remoto; il Ripristino ora riporta anche il database (mongorestore --drop dal backup pre-update); testi di conferma aggiornati. Verificato updater in locale.
- ✅ (2026-10-14) `components/ListinoPicker.jsx`: tasto 'Dal listino' in Nuovo/Modifica lavoro (LavoriSection), Preventivo esterno e Approvazione lavori. Elenca le voci delle Tariffe (copertura/alaggio/varo/antivegetativa/movimentazione/taccaggio/scafo sporco €/m con scaglioni ≤5 m, sosta temporanea €/giorno, lavaggi fissi, manodopera €/h, servizi extra) → chiede la misura (metri/ore/giorni) → calcola e inserisce la riga con totale sul conto/preventivo. Verificato (Copertura 6,5 m → 78 €).
- ✅ (2026-10-14) Unità di misura standard listino (`lib/unita.js`: forfait, m, mq, lt, kg, ore, giorni, pz, km, movimento). Select in Tariffe → Altri servizi; ListinoPicker chiede la quantità secondo l'unità e calcola prezzo × quantità. Unità vecchie in testo libero mappate automaticamente.
- ✅ (2026-10-14) ListinoPicker: Copertura e Antivegetativa a mq = lunghezza × larghezza (larghezza proposta a scaglioni 2,5/3/4 come rimessaggio, modificabile); lavaggi inizio/fine stagione al metro. Verificato 7×2,8 m × 12 €/mq = 235,20 €.
- ✅ (2026-10-14) Unità nelle righe: ListinoPicker passa `unita` (mq/m/lt/h/gg…), salvata in articoli_liberi (lavori), righe preventivo esterno e snapshot articoli magazzino (unita_misura). PDF conto lavori e preventivo esterno mostrano 'q.tà unità' (es. 19.6 mq, 3 lt, 2 h).
- ✅ (2026-10-14) Aggiornamenti Oracle: blocco 'modifiche locali da proteggere' causato da file .bak e deploy/backups/ non tracciati. Aggiunti pattern a .gitignore e istruzioni (.git/info/exclude) in deploy/INSTALLAZIONE.md.
- ✅ (2026-10-15) Rimessaggio fuori sede: sezione 'Ritiro e consegna' (cliente-form/RitiroConsegnaSection.jsx) con luogo + prezzo per tratta; salvate in lavorazioni_extra con tipo ritiro/consegna + luogo (sanitizer helpers.py), incluse in totale/PDF ('Ritiro da …', 'Consegna a …'). Totale form ora include movimentazione/taccaggio.
- ✅ (2026-10-15) App dipendenti: tasto 'Dal listino' in Nuovo lavoro (NuovoLavoro.jsx) con calcolo mq copertura/antivegetativa e tutte le altre voci; endpoint GET /api/mobile/tariffe (chiave dipendente); ListinoPicker accetta prop fetchTariffe; unità salvata nella riga e mantenuta in approvazione.
- ✅ (2026-10-15) Deploy: Caddyfile no-cache su index/pagine (non /static), SW cache v3 → aggiornamenti visibili subito su PWA dipendenti.
- ✅ (2026-10-16) ListinoPicker completo: categorie Rimessaggio / Alaggio e varo / Lavaggi e manodopera / Manodopera motore (fasce HP, entrobordo) / Ricambi motore (girante, olio lt, filtro, candele, termostato, olio piede, anodi, ingrassaggio) / Altri servizi, con campo di ricerca. Stesso componente in approvazione lavori, lavori/preventivi e app dipendenti.
- ✅ (2026-10-16) Unione clienti incrociata: da Rimessaggio si può scegliere come principale un cliente di Lavorazioni esterne e viceversa (badge Esterno/Rimessaggio nell'elenco, anteprima indica il cambio di tipo). Backend unisci.py accetta principale_tipo/secondario_tipo.
- ✅ (2026-10-16) Lavori a voci separate: helper righe_lavoro (pdf_builders.py) e lib/righeLavoro.js → descrizione lavoro, Manodopera ore × tariffa, ogni articolo con q.tà/unità/prezzo. Applicato a PDF conto esterno, PDF preventivo/storico rimessaggio, elenco lavori (LavoriSection) e dettaglio cliente. lavori_storico ora include articoli (resync eseguito).
- ✅ (2026-10-16) PDF preventivo rimessaggio: tabella 'Storico lavori eseguiti' a voci separate (descrizione, manodopera, articoli) con totale lavori; rimosso limite 5 lavori.
- ✅ (2026-10-16) Privato/Azienda: campi tipo_soggetto, ragione_sociale, partita_iva, codice_sdi, pec su clienti rimessaggio ed esterni (components/SoggettoFiscale.jsx con validazione P.IVA 11 cifre / SDI 7 car.). Intestazione azienda + dati fiscali in PDF preventivo, conto esterno, preventivo esterno, contratto ({{partita_iva}} {{codice_sdi}} {{ragione_sociale}} {{pec}}), dettaglio cliente, export Excel.
- ✅ (2026-10-16) Anagrafica generale: collezione anagrafica (routers/anagrafica.py, dedupe per P.IVA/CF/cognome+nome, origine rimessaggio/esterni/manuale), pagina /anagrafica (CRUD, ricerca), conferma 'aggiungere all'anagrafica?' dopo nuovo cliente rimessaggio, tasto 'Da anagrafica' per precompilare il form cliente. Indipendente dalla cancellazione dei clienti.
- ✅ (2026-10-16) Lavorazioni esterne: tasto 'Da anagrafica' nel nuovo cliente esterno + conferma 'aggiungere all'anagrafica?' dopo creazione (POST /anagrafica/da-esterno).
- ✅ (2026-10-16) **Assistente officina** (`routers/officina.py`, `pages/Officina.jsx`, `pages/officina/*`): schede tecniche PDF/immagini (OCR AI se scansione)/testo → chunk indicizzati (officina_schede/officina_chunks); casi risolti (officina_casi) come memoria esperienza; chat Claude (ai_client.testo) con retrieval keyword su schede+casi, citazione fonti, storico per session_id (officina_chat); ricerca web Tavily opzionale (switch, chiave da .env TAVILY_API_KEY sovrascrivibile in Impostazioni, officina_config); voce (useVoce) in input e lettura risposte; "Salva come caso risolto". App dipendenti: tab Officina (/api/mobile/officina/*). Menu Officina → Assistente officina (/officina). File originali NON salvati su disco (solo testo estratto in Mongo).
- ✅ (2026-10-16) Officina scalabile a molte schede: indice full-text Mongo su officina_chunks (ensure_indexes allo startup) + fallback regex, filtro marca/modello nella chat (ChatIn.marca/modello, GET /officina/modelli anche mobile), schede raggruppate per marca/modello con filtri marca in SchedeTab. Test con 33 schede/1300 blocchi: risposta ~11 s, fonti corrette.
- ✅ (2026-10-16) Home: riquadro 'Assistente officina' (schede · casi) dopo Lavorazioni esterne; stats riepilogo include officina_schede/officina_casi.
- ✅ (2026-10-16) Officina → tab 'Codici errore' (officina_codici, CodiciTab.jsx): tabelle per marca (Suzuki, MFG/Mercury, …) e modello; import incolla-elenco (formati 'COD | descr | cause | controlli', 'COD descr', ';' tab) o da file TXT/CSV/PDF/foto; singolo codice; filtri marca, ricerca, elimina per marca. La chat riconosce i codici citati (match normalizzato c04=C-04) e li usa come fonte principale [Codice: …]. Mobile GET /api/mobile/officina/codici.
- ✅ (2026-10-16) Mobile gestionale: barra inferiore a riga singola scorrevole (+ Officina), padding main 4.5rem, chat officina altezza 100dvh-16.5rem con spazio per il tasto GEB, testata compatta; utility .no-scrollbar in index.css. Verificato nessun overflow orizzontale su officina/clienti/anagrafica/esterni/magazzino.
- ✅ (2026-10-16) Caricamento massivo schede: drag&drop di cartelle (webkitGetAsEntry) o 'Scegli una cartella' (webkitdirectory); deduci_marca_modello(nome, percorso) da nome file + sottocartelle (lista marche note, regex modelli DF140A/F115/MFS9.9/150EFI); progresso per file con esito marca/modello; GET /officina/schede/anteprima-nome.
- ✅ (2026-10-16) Officina: tasto 'Memo' nella chat (gestionale + app dipendenti) → dialog 'I miei memo' (officina_memo: titolo, testo, autore; CRUD, mobile solo lettura/aggiunta). I memo pertinenti entrano nel contesto AI come [Memo: …].
- ✅ (2026-10-16) Schede officina: modifica inline titolo/marca/modello dall'elenco (matita → campi → ✓), PATCH /officina/schede/{id} senza reindicizzare; datalist marche esistenti.
- ✅ (2026-10-16) Anagrafica: tasto 'Importa da Rimessaggio' (POST /anagrafica/importa-rimessaggio?anche_esterni=) con scelta Solo Rimessaggio / anche Esterni; dedupe per P.IVA/CF/cognome+nome tra anni; ConfirmDialog supporta opzione `terzo` (Annulla→null).
- ✅ (2026-10-16) **Fatturazione · Fatture in Cloud** (routers/fatturazione.py, impostazioni/FatturazioneCard.jsx, components/InviaFatturazioneButton.jsx): token manuale inserito da Impostazioni (verificato con /user/info, salvato in fatturazione_config, mai restituito), scelta azienda (/user/companies) e rilevamento IVA 22% (info/vat_types). Tasto "Invia a fatturazione" su dettaglio cliente rimessaggio, conto cliente esterno (anno selezionato) e preventivo esterno → upsert cliente (P.IVA/CF/SDI/PEC, ricerca per P.IVA o nome) + POST issued_documents tipo invoice (bozza) con righe separate (costi rimessaggio, extra, manodopera, articoli). Log in fatturazione_invii. Token NON ancora inserito dall'utente.
- ✅ (2026-10-16) **Stato fatture**: GET /fatturazione/stato-documento (tipo, rif_id, anno) → badge 'Bozza emessa · data' con link apri accanto al tasto, che diventa 'Reinvia a fatturazione' (conferma avvisa della bozza già emessa). Presente su conto rimessaggio, conto esterno e preventivi esterni.
- ✅ (2026-10-18) **Manuale d'uso PDF** (backend/manuale.py, routers/cantiere.py `/manuale/info` + `/manuale.pdf`, impostazioni/ManualeCard.jsx): 14 sezioni, copertina con versione (VERSIONE/DATA_VERSIONE in manuale.py + commit da git o APP_COMMIT build-arg passato dall'updater Oracle). REGOLA: ad ogni nuova funzione aggiornare SEZIONI e VERSIONE in backend/manuale.py.
- ✅ (2026-10-18) Tasti PDF Rimessaggio: tooltip "Preventivo PDF" / "Preventivo + Contratto", icona contratto colorata. deploy/.env.example + INSTALLAZIONE: TAVILY_API_KEY.
- ✅ (2026-10-18) Manuale PDF ampliato: 14 sezioni con procedure passo-passo + sezione 15 'Chiavi, password e accessi' (14 schede: dove si imposta, dove si ottiene, riquadro vuoto da compilare a penna). Lista CHIAVI in backend/manuale.py.
- ✅ (2026-10-18) **Siti di riferimento officina** (routers/officina_siti.py, officina/SitiCard.jsx): CRUD siti con priorità, crawler same-domain (bs4+lxml, max_pagine default 300) in background → pagine salvate come schede tipo 'web' (escluse dall'elenco schede) + chunks; chat le cita come [Sito: …] con url; Tavily: prima include_domains dei siti in ordine di priorità, poi web generale. mistermarine.it indicizzato (60 pag., limite test) — rilanciare l'indicizzazione per il limite pieno.
- ✅ (2026-10-18) **Foto targhetta motore** (officina.py POST /officina/targhetta + /api/mobile/officina/targhetta, officina/FotoTarghetta.jsx): foto da fotocamera (capture=environment) o galleria, compressa client-side a 1600px JPEG, vision AI → JSON marca/modello/matricola/anno/potenza; messaggio '[Foto targhetta] …' in chat con anteprima, filtro modello auto, prefill testo, motore+matricola proposti nel caso risolto.
- ✅ (2026-10-18) Scan DDT: fornitore obbligatorio (frontend disabilita Importa + backend 400). Auto-associazione del fornitore letto dall'AI a uno esistente (match nome), altrimenti campo 'crea nuovo fornitore' precompilato.
- ✅ (2026-10-18) Ricarichi categoria: POST /magazzino/ricarichi-categoria/applica?categoria= ricalcola prezzo_listino = acquisto×(1+ric%) (salta senza prezzo acquisto). UI: dopo salvataggio ricarico conferma 'Aggiorna prezzi' per la categoria; tasto per riga; tasto 'Aggiorna listino' per tutte.
- ✅ (2026-10-18) App dipendenti · Listino: solo codice, descrizione e prezzo al pubblico IVA inclusa (prezzo_pubblico calcolato server-side in /api/mobile/articoli: listino_ivato o listino×1.22); rimossi giacenza, prezzo netto, categoria/barcode e tasto scanner. Il backend non invia più giacenze né prezzi netti all'app.
- ✅ (2026-10-18) **App dipendenti · Comunicazione Capitaneria** (capitaneria.py mobile_router /api/mobile/capitaneria: impostazioni (email mascherata→email_impostata), comunicazioni GET/POST (creata_da), pdf, invia-email (inviata_da); app-dipendente/CapitaneriaMobile.jsx riusa ComunicazioneForm): tab 'Capitan.' nella nav (6 colonne) + voce Home; Salva / Salva e invia; elenco ultime 30 con stato.
- ✅ (2026-10-19) **Accesso: biometria su telefono, password ogni volta su PC** (routers/webauthn_lock.py con lib webauthn: /api/webauthn/* JWT e /api/mobile/webauthn/* X-Api-Key; challenge in Mongo TTL, consumata per valore da clientDataJSON; RP ID = WEBAUTHN_RP_ID o host; components/AppLock.jsx; lib/passkey.js con device_id; lib/auth.jsx: su PC sessionStorage 'geb_pc_sessione' altrimenti logout al check; impostazioni/BiometriaCard.jsx lista/revoca telefoni). Testato con autenticatore virtuale Playwright: enroll + sblocco automatico alla riapertura, PC richiede password a nuova apertura.
- ✅ (2026-10-19) App dipendenti · Listino: filtri Fornitore e Tipologia (categoria) a tendina; /api/mobile/articoli include 'fornitore' (nome). Con filtro attivo mostra fino a 300 articoli.
- ✅ (2026-10-19) App dipendenti · Nuovo lavoro: prezzo al pubblico IVA incl. nel picker articoli e sotto ogni articolo scelto (cad. + totale per quantità).
- ✅ (2026-10-19) ArticoloPicker prop 'filtri' (Fornitore/Tipologia; con filtro attivo elenco anche senza testo, max 60) usato nel Nuovo lavoro app dipendenti.
- ✅ (2026-10-19) Magazzino confezioni: U.M. cf → obbligatorio 'pezzi per confezione' (nuovo articolo e Scan DDT colonna Pz/CF); prezzi ÷ pezzi, giacenza × pezzi, U.M. → pz, salvato pezzi_confezione. Rettifica articoli esistenti: GET /magazzino/articoli-confezione + POST /magazzino/rettifica-confezione (movimento 'rettifica'); tasto 'Rettifica confezioni (n)' in Magazzino con RettificaConfezioniDialog.
- ✅ (2026-10-19) Conversione confezioni generalizzata (lib/confezioni.js + _conversione in magazzino.py): contenitori obbligatori cf→pz, rotolo/bobina→mt, latta/tanica/fusto/flacone→lt, sacco/secchio→kg; per lt/kg/mt/mq contenuto facoltativo (solo se prezzo della confezione intera). pezzi_confezione ora float. Rettifica dialog con due sezioni (obbligatori / facoltativi).
- ✅ (2026-10-19) App dipendenti: lavori salvati non ancora inviati modificabili (tasto matita in 'Invia' → NuovoLavoro con prop iniziale/onAnnulla, stesso client_uid, badge 'modificato').
- ✅ (2026-10-19) Fatturazione: controllo completezza prima dell'invio (POST /fatturazione/verifica → mancanti/soggetto/in_anagrafica; POST /fatturazione/completa-dati salva su clienti/clienti_esterni + upsert_anagrafica origine 'fatturazione'; /invia rifiuta 422 se incompleto). Privato: cognome, nome, indirizzo, CF. Azienda: ragione sociale, indirizzo, P.IVA, SDI. components/CompletaDatiFiscaliDialog.jsx con spunta 'Registra in Anagrafica generale' (default on); si apre anche se il contatto non è in anagrafica.
- ✅ (2026-10-19) Indirizzo separato (via/cap/citta/provincia) in anagrafica e dati fatturazione → FIC address_street/postal_code/city/province; fallback parsing del campo indirizzo libero (fiscale.separa_indirizzo). Validazione formale CF (checksum) e P.IVA (Luhn) backend (fiscale.py, usata in anagrafica._norm e fatturazione) e frontend (lib/fiscale.js) nel CompletaDatiFiscaliDialog.
- ✅ (2026-10-19) Indirizzo separato ovunque: components/IndirizzoFields.jsx (via/cap/citta/provincia, ricompone 'indirizzo', scompone il vecchio campo al primo apertura) incluso in SoggettoFiscale → Anagrafica, Rimessaggio (ClienteForm), Esterni (nuovo/modifica). Backend: ClienteCreate/Update, EsternoIn, AnagraficaIn con i 4 campi; indirizzo ricomposto server-side.


## 2026-10-19 — Clienti esteri
- Nuovo campo `nazione` (vuoto = Italia) in Anagrafica, Rimessaggio, Esterni e dialog dati fiscali.
- Se la nazione non è Italia: CF/P.IVA/CAP/provincia non validati e facoltativi; per fatturazione bastano nome+cognome (o ragione sociale). `indirizzo` composto include la nazione; `country` inviato a Fatture in Cloud.

## 2026-10-19 — Fix dialog fatturazione
- I click dentro il dialog 'Dati per la fatturazione' non aprono più la scheda lavori del cliente esterno (stopPropagation sul wrapper InviaFatturazioneButton).
- Il pulsante Salva elenca i campi mancanti per nome; placeholder 'es. …' per non confondere con valori reali.

## 2026-10-19 — Anagrafica generale come riferimento per i nomi
- Componente `AnagraficaSuggerimenti`: scrivendo cognome/nome in Rimessaggio (nuovo cliente), Esterni (nuovo), Nuova anagrafica e Approva lavoro → mostra le voci già in Anagrafica (un tap precompila) oppure avvisa 'verrà creato come nuovo cliente'.
- PWA: `/api/mobile/clienti` include le voci di Anagrafica non già clienti (id `ana:<id>`); il lavoro inviato porta `anagrafica_id` e in approvazione il cliente esterno nasce con dati fiscali/indirizzo copiati (`crea_esterno(anagrafica_id=)`).

## 2026-10-19 — Fix alaggio/varo nel listino lavori
- ListinoPicker moltiplicava la tariffa 'oltre 5 m' per i metri; ora è forfait fisso come nel backend (helpers.calcola_alaggio/varo). Riga inserita con quantità 1.

## 2026-10-19 — Fix Scan DDT
- U.M. lette dall'AI normalizzate (`normalizzaUm`: PZ/NR/N./CAD→pz, CONF/SC→cf, L→lt, M/ML→mt, M2→mq, RT→rotolo…); Select U.M. non riceve più valori fuori lista.
- Colonna Contenuto ora facoltativa anche per cf/rotolo/latta: se vuota il prezzo resta per unità così com'è (backend non blocca più l'import).

## 2026-10-19 — Fix PDF Suzuki non aggiornati
- Causa: cache browser su URL fisso. Aggiunti header no-cache a listino/caratteristiche PDF e `?v=timestamp` nei link (ModelliTab, ListinoConcessionarioEditor).

## 2026-10-20 — Lavagna condivisa
- Backend `routers/lavagna.py`: `/api/lavagna` (gestionale) e `/api/mobile/lavagna` (app, X-Api-Key) GET/POST/PUT/DELETE; collezione `lavagna` {testo, tipo memo|manca|commissione|urgente, fatto, autore, modificato_da, fatto_da}. Tutti possono modificare/cancellare.
- Frontend: componente `components/Lavagna.jsx` riusato in pagina `/lavagna` (menu + tile Home con contatore `stats.lavagna`) e nella PWA (tab Lavagna + voce Home).

## 2026-10-20 — Badge nuovi messaggi Lavagna (PWA)
- AppDipendente controlla `/mobile/lavagna` al login e ogni 60s; conta i messaggi non fatti con created_at > `localStorage.geb_lavagna_vista`; badge rosso sul tab e sulla voce Home; aprendo la Lavagna la data visita si aggiorna.

## 2026-10-21 — Sezione LaserLogo (porting app Lovable fornita dall'utente)
- Nuova pagina `/laser` (menu Officina + tile Home): da foto/PDF del logo a vettoriale SVG/DXF per taglio laser. 100% client-side.
- Lib `src/lib/laser/` (vectorize: d3-contour+simplify-js, contourEdit, files: PDF via pdfjs worker in /public, IndexedDB foto); UI `pages/laser/LaserLogo.jsx` + `LaserPannelli.jsx`.
- Funzioni: soglia/blur/semplifica/min area/inverti, zoom/pan d3-zoom, trascina/aggiungi/elimina punti, contorno manuale, delimita area, ruota, smussa/raddrizza, undo/redo, larghezza mm, export SVG/DXF.
- Dipendenze aggiunte: d3-contour, d3-selection, d3-zoom, simplify-js.

## 2026-10-21 — Riquadri Home spostabili
- `pages/HomeModuli.jsx`: pulsante 'Sposta riquadri' → modalità riordino con drag&drop e frecce; ordine salvato in localStorage `geb_home_ordine`; 'Ordine iniziale' per ripristinare.

## 2026-10-21 — Ordine riquadri Home condiviso
- `Cantiere.home_ordine: List[str]` (PUT /api/cantiere); HomeModuli salva su backend + localStorage e sincronizza dall'API al caricamento.

## 2026-10-21 — Riquadri Home stessa misura
- ModuleTile: h-full, min-h, titolo 1 riga, descrizione 2 righe (line-clamp), fascia statistica sempre presente (etichetta 'Apri'/statLabel se senza numero).

## 2026-10-21 — Fix descrizioni lunghe fuori margine + modifica lavori/preventivi
- Righe lavori (LavoriSection, ClienteDettaglio, Esterni, Archivio report, Pending, Preventivi esterni): testo con `[overflow-wrap:anywhere]` + line-clamp, contenitore min-w-0/overflow-hidden → i pulsanti Modifica/Elimina non escono più dal dialog.
- Preventivi esterni: pulsante 'Modifica' esplicito anche dopo la conversione in lavoro. Archivio report: 'Modifica lavoro' apre il lavoro approvato già in modifica (LavoriSection prop `editLavoroId`).

## 2026-10-21 — Sottotitoli lavaggi
- 'Lavaggio inizio stagione · coperta e gavoni' / 'Lavaggio fine stagione · coperta, gavoni, scafo, piede motore' in Tariffe, ListinoPicker, ClienteForm, ClienteDettaglio e PDF (preventivo annuale via `SOTTOTITOLI_VOCI`, storico anni).

## 2026-10-21 — Fix Scan DDT 'Gemini 503 high demand'
- `ai_client._gemini_direct`: 3 tentativi con attesa crescente su 503/429/500 e fallback automatico su gemini-2.5-flash-lite → gemini-2.0-flash → gemini-2.5-pro; timeout 180s; messaggio chiaro se tutti saturi.

## 2026-10-21 — Ricarichi magazzino: priorità categoria > fornitore, modifica singolo articolo
- `_default_markup_for_articolo`: categoria specifica vince sul fornitore. `applica-ricarico` fornitore: usa il ricarico di categoria dove esiste, salta articoli `ricarico_manuale` (forza=True per includerli). Ricalcolo categoria salta i manuali.
- Nuovo `PUT /api/magazzino/articoli/{id}/ricarico` {ricarico_percent|prezzo_listino, manuale}. UI: `RicaricoCell` (popover sulla % in tabella) con blocco/sblocco (lucchetto).

## 2026-10-22 — Mezzi: descrizione incassi
- Correzione: la descrizione va sotto ogni singolo movimento nell'elenco (su mobile riga a due livelli, `mov-desc-{id}`), non sotto il totale mese. Tabella anno/PDF invariati; `incassi_desc` resta disponibile nell'API.

## 2026-10-22 — Mezzi: incasso pagato/insoluto
- Campo `pagato` (default True) sui movimenti; `PUT /api/mezzi/movimenti/{id}/pagato`. Elenco: badge/importo verdi se pagato, rossi + 'insoluto' se no; pulsante toggle (check/alert) per riga incasso.

## 2026-10-22 — PDF preventivo: dettaglio motore quadra col totale
- `_build_motore_table`: se le righe ricambi (girante/olio/filtro/...) non raggiungono il totale ricambi salvato (tariffe cambiate o costo manuale) aggiunge 'Ricambi e materiali di consumo' / 'Altri ricambi / adeguamento' con la differenza. Con un solo motore il totale ricambi è ricavato da costo_manutenzione_motore − manodopera.

## 2026-10-22 — Fix ricambi motore calcolati con spunte disattivate
- Causa: `numero_candele or 4` / `numero_termostati or 1` trasformavano 0 in 4/1 (clienti.py create+update, preventivo.py). Ora 0 resta 0 → con tutte le spunte off ricambi = 0.

## 2026-10-23 — LaserLogo: scritte chiare e bandiere
- `sogliaAutomatica` (Otsu) + pulsante; slider 'Rileva colori' (saturazione) per bandiere/loghi colorati; 'Ricava nell'area' traccia solo dentro l'area delimitata (opts.area) sostituendo solo le forme interne.

## 2026-10-23 — LaserLogo foto condivise
- `routers/laser.py`: /api/laser/foto GET/POST/DELETE (collezione `laser_foto`, data URL JPEG, max 40, ~2 MB). files.js usa l'API al posto di IndexedDB → stesse foto da telefono e PC.

## 2026-10-23 — Fix perdita focus durante la digitazione
- Causa: componenti definiti dentro il render (`Wrap` in IndirizzoFields, `Riga` in RettificaConfezioniDialog) → remount a ogni tasto. Spostati fuori dal componente. Regola: mai definire componenti dentro il corpo di un altro componente.

## 2026-10-24 — LaserLogo: Raddrizza foto (prospettiva + tubolare)
- `lib/laser/raddrizza.js`: omografia 4 angoli → rettangolo + srotolamento cilindrico (slider curvatura 0..1, y_flat = R·asin). `RaddrizzaDialog` con angoli trascinabili, anteprima e creazione nuova foto '(raddrizzata)' salvata sul server.

## 2026-10-24 — Fatture in Cloud: invio come PROFORMA
- issued_documents type 'proforma' (non 'invoice'); URL proformas-view-{id}; testi UI/manuale aggiornati. La fattura definitiva viene trasformata dall'utente in Fatture in Cloud.

## 2026-10-24 — Fatture in Cloud: proforma (VERIFICATO dall'utente, invio reale riuscito)
- "Invia a fatturazione" crea una **proforma** (`type: proforma`) e non più una bozza di fattura; link `proformas-view-{id}`; testi UI/manuale "Proforma emessa". Da FIC l'utente la trasforma in fattura.
- Fix emersi nel test reale: ricerca cliente con sintassi query FIC (`name = '...'` / `vat_number = '...'`); `entity` completo (nome ecc.) nel documento; `payments_list` con scadenza unica pari al lordo; righe nota qty 1; IVA: vat_id recuperato all'invio, fallback `{id:0,value:22}` se il token non ha il permesso Impostazioni (salvataggio config non più bloccato dal 403 su vat_types); messaggio errore con dettaglio `validation_result` + log `FIC ...` in backend.
- Permessi token richiesti: Clienti (r/w), Proforma (r/w); Impostazioni facoltativo.
- Produzione: le modifiche richiedono Re-publish.

## 2026-10-24 — LaserLogo: contrasto locale
- Slider "Contrasto locale" (opts.locale, data-testid laser-locale): pixel acceso se più scuro dello sfondo circostante (blur ~3% dell'immagine) di almeno N livelli → rileva scritte grigio chiaro su fondo lucido (es. "747").

## 2026-10-25 — Importa clienti da Fatture in Cloud (TESTATO: 422 nuovi, 7 aggiornati)
- POST /api/fatturazione/importa-clienti: pagina /entities/clients (100/pagina), mappa company→azienda/ragione sociale, person→cognome+nome (prima parola = cognome), P.IVA/CF/SDI/PEC/email/telefono/indirizzo/paese; upsert_anagrafica origine "fatture_in_cloud" (no duplicati per P.IVA/CF/cognome+nome; non sovrascrive con vuoti). Ritorna nuovi/aggiornati/saltati/errori.
- UI: Anagrafica generale → tasto "Importa da Fatture in Cloud" (data-testid btn-importa-fic) con ConfirmDialog; badge origine "Fatture in Cloud".

## 2026-10-25 — LaserLogo: elimina punti nell'area + aggancio; cron import FIC
- Delimita area → "Elimina N punti": rimuove i singoli punti dentro il rettangolo (anche di forme solo parzialmente incluse; forme con <3 punti spariscono); i punti interni si colorano di rosso. contourEdit: pointInBox/countPointsInBox/deletePointsInBox.
- Contorno manuale: ogni tap si aggancia al punto esistente più vicino (raggio 3·r) di qualsiasi forma o del tracciato in corso (snapToPoint).
- Cron notturno: `.emergent/crons.yml` fic-importa-clienti alle 3:00 Europe/Rome → POST /api/cron/fic-importa-clienti (Bearer WEBHOOK_CRON_SECRET in backend/.env, idempotenza X-Webhook-Id, lavoro in BackgroundTasks, esito in fatturazione_config.ultimo_import). Card Impostazioni mostra ultimo import. Testato: 401 senza segreto; con segreto → 429 aggiornati.

## 2026-10-25 — Modifica lavoro: articoli dal magazzino anche in modifica
- LavoriSection: rimosso `!editing &&` sulla sezione "Articoli dal magazzino" (prima visibile solo su Nuovo lavoro). Il backend PUT /api/lavori/{id} già riallinea le giacenze per differenza. Testato: update con 2 pz → quantità 5→3, costo +ricambi; delete → 5.

## 2026-10-26 — Import FIC: conflitti con scelta utente
- importa-clienti ora ritorna `conflitti` (voce già presente per P.IVA/CF/nome con valori diversi e non vuoti su entrambi i lati; i vuoti FIC non sovrascrivono mai). POST /fatturazione/importa-clienti/applica [{anagrafica_id, dati_fic}] sovrascrive con i valori FIC scelti.
- UI: ConflittiFicDialog (pages/anagrafica) con checkbox per nominativo, "Lascia come sono" / "Aggiorna N con Fatture in Cloud". Testato backend (conflitto email rilevato e applicato).
- Nota Gagliano: su FIC mancano via e CAP → l'import non può portarli; all'invio proforma il gestionale aggiorna il cliente su FIC con i dati completi.
- _trova_esistente: omonimi (stesso cognome+nome) con codice fiscale diverso non vengono più uniti → creati come voci distinte (caso "LAMI STEFANO" x2 su FIC).

## 2026-10-26 — Fatture in Cloud: prezzi netti/lordi
- Config `prezzi_lordi` (PUT /fatturazione/config {prezzi_lordi}); card Impostazioni con due tasti Netti/Lordi (btn-prezzi-netti / btn-prezzi-lordi) + avviso di allineare FIC. Invio: con lordi → items `gross_price`, `use_gross_prices: true`, payments = somma righe; con netti → `net_price`, payments = netto×1.22. Manuale aggiornato. Testato PUT/GET config.

## 2026-10-26 — Fix build produzione (aggiornamento Oracle fallito)
- Causa: `ConflittiFicDialog.jsx` importava `api` come default export (`@/lib/api` esporta solo `{ api }`) → `yarn build` falliva nel Dockerfile. Corretto; `yarn build` ora "Compiled with warnings" (solo warning preesistenti). Regola: in frontend usare sempre `import { api } from "@/lib/api"`.

## 2026-10-27 — Magazzino: vendita segue acquisto
- ArticoloForm: cambiando Prezzo acquisto, Prezzo vendita si ricalcola con la % di ricarico corrente (pv/pa) o, se assente, con il default categoria>fornitore (GET /magazzino/ricarico-default). Backend PUT /articoli/{id}: se cambia solo prezzo_acquisto (vendita invariata) ricalcola listino mantenendo la %. Testato: 10→20 con listino 13 → 26; vendita manuale 30 rispettata.

## 2026-10-27 — Magazzino: tasti Azioni sempre visibili
- ArticoliTab: contenitore tabella `overflow-x-auto` (era overflow-hidden che tagliava le colonne), Table min-w 1100px, colonna Azioni sticky a destra (header + celle) con ombra. Verificato a 1366px: Modifica/Elimina cliccabili, resto scorrevole.

## 2026-10-27 — Magazzino: ricarico solo da fornitore
- Le categorie non incidono più sul prezzo: `_default_markup_for_articolo` usa solo `fornitori.ricarico_default_percent`; `applica_ricarico_fornitore` non salta più le categorie con ricarico specifico; tasto "Ricarichi categoria" rimosso dalla toolbar (endpoint/dialog lasciati inattivi). Articolo con ricarico manuale (lucchetto) resta rispettato. Testato: fornitore 40% + categoria 200% → listino 14 su acquisto 10.

## 2026-10-27 — Listino → conti clienti esterni
- Le righe aggiunte "Dal listino" ora salvano `listino_id`, `listino_q`, `listino_q2` (lavori.articoli_liberi e preventivi_esterni.righe). Al PUT /tariffe, `listino_sync.aggiorna_conti_esterni` ricalcola quantità/prezzo/totale di quelle righe (lavori non pagati, preventivi non convertiti) e il costo/imponibile; endpoint manuale POST /tariffe/aggiorna-conti-esterni. Righe inserite a mano non vengono toccate. Testato: manodopera 60→70 → lavoro 120→140, preventivo 180→210.
- Nota: le righe create prima di questa modifica non hanno listino_id e non si aggiornano automaticamente.

## 2026-10-27 — Spese: tipo COU
- Aggiunto tipo spesa `cou` ("COU – Contributo olii usati") in TIPI_SPESA (frontend), modello e prompt Scan DDT (riconoscimento automatico del contributo CONOU). Testato POST spesa tipo cou.

## 2026-10-27 — Scan DDT: prezzo unitario IVA esclusa
- Prima il prompt assumeva "Prezzo unitario = IVA compresa" e scorporava il 22% → acquisto errato (es. 6,53 letto come 5,xx). Ora l'AI restituisce `prezzo_unitario_netto` + `prezzi_ivati` (false di default per fatture/DDT con colonna %IVA); backend: acquisto = pu×(1−sconto), listino ivato = pu×1,22; sconto preso in valore assoluto ("-1.00%"). Frontend invariato (campi prezzo_listino_ivato/importo_netto).

## 2026-10-27 — Scan DDT: controllo totale
- L'AI restituisce anche `totale_imponibile` e `totale_documento`; nuovo componente `ControlloTotale.jsx` nel dialog Scan DDT: somma righe (qty×netto + spese) vs totale documento IVA esclusa (o totale ivato scorporato). Verde "Totale verificato" se differenza ≤ max(0,05 €, 0,2%), altrimenti avviso ambra con differenza; se il totale non è letto mostra solo la somma righe. Si aggiorna live modificando le righe.

## 2026-10-27 — Scan DDT "Impossibile analizzare"
- In anteprima la scansione reale funziona (test con fattura simulata: 6,53 netto, COU/trasporto, totali). Cause probabili lato utente: timeout axios globale 30 s troppo basso per DDT lunghi (ora 240 s su scan-ddt, 120 s su scan-articolo) oppure produzione non aggiornata / chiave AI assente. Messaggi d'errore resi espliciti (chiave AI mancante, risposta AI non leggibile, timeout).

## 2026-10-27 — Listino → conti esterni anche per righe vecchie
- `listino_sync._inferisci_listino`: per righe senza listino_id ricava voce e misure dalla descrizione generata dal picker ("Movimentazione barca 5 m", "Manodopera 2 h", "Copertura 6 × 2,5 m", "Girante × 2", nomi fissi manodopera motore, Alaggio/Varo barca N m, Sosta temporanea N giorni). Il ricalcolo ora scorre tutti i lavori non pagati con articoli_liberi e i preventivi non convertiti (righe non "articolo"). Testato sul lavoro Gagliano: movimentazione 15→17 €/m → costo 85→95 e ritorno.

## 2026-10-27 — Correttore ortografico in italiano
- `index.html` lang="it" (era "en"); Input (type text) e Textarea con `lang="it"` e `spellCheck` → il correttore del browser/tastiera segnala e corregge in italiano. Nota: il dizionario usato dipende dal browser/sistema (deve avere l'italiano installato).

## 2026-10-27 — Modifica lavoro: ricerca magazzino vuota
- Causa: `openEdit` non caricava `articoliMag` (solo `openNew`) → in modifica la ricerca "Articoli dal magazzino" non trovava nulla. Fix: `loadMagazzino()` condiviso chiamato in entrambi.
- Verificato in UI: in "Modifica lavoro" la ricerca magazzino trova gli articoli (es. "anodo" → Anodo alluminio Suzuki FB). openEdit mantiene anche listino_id delle righe libere.

## 2026-10-27 — Preventivi esterni: righe riordinabili
- Nuovo componente `components/RigheRiordinabili.jsx` (framer-motion Reorder): maniglia ⋮ a sinistra (drag con mouse) e pressione prolungata 350 ms su touch (vibrazione) per trascinare le righe su/giù. Usato in PreventivoEsternoDialog; chiavi `_k` locali rimosse al salvataggio.

## 2026-10-27 — PDF conto esterni
- Rimossa la dicitura finale "Importi IVA esclusa salvo diversa indicazione. Documento non valido ai fini fiscali." (pdf_builders.py). Verificato via estrazione testo del PDF.

## 2026-10-27 — Suzuki: allarme sotto-costo solo a video
- Rimosso dal PDF del preventivo Suzuki il riquadro rosso "ATTENZIONE: PREZZO SOTTO COSTO"; l'avviso resta nel calcolo/UI (`sotto_costo` nel calc).

## 2026-10-28 — Invio PDF su WhatsApp (ovunque) + documentazione gommoni
- Backend `routers/share.py`: POST /api/condividi/pdf (multipart, auth) salva il PDF in GridFS `share_pdf` con token e scadenza 30 gg → link pubblico GET /api/condividi/{token}.pdf (public_router, no auth). Testato: upload 200, link pubblico 200, token falso 404.
- Frontend `lib/whatsappPdf.js` + `components/WhatsAppPdfButton.jsx`: su telefono Web Share API con file allegato (apre WhatsApp con il PDF), altrimenti link temporaneo + wa.me. Tasto aggiunto in PdfPreviewOverlay (copre conti, preventivi esterni/Suzuki/gommoni/tubolari/rimessaggio, DDT, contratti, capitaneria, mezzi, servizio) e accanto ai PDF diretti: listini/caratteristiche gommoni e Suzuki, listino tariffe.
- Gommoni: "Invia documentazione" (CatalogoTab, tasto generale + icona per modello): dialog con scelta modello, cliente da anagrafica, email (allegati scheda tecnica + presentazione + omologazione via SMTP) e WhatsApp (wa.me con link pubblici /api/gommoni/share/{token}/{tipo}.pdf). Errori SMTP ora 400 con messaggio chiaro (in anteprima la password SMTP non è configurata → test email non eseguibile qui).

## 2026-10-28 — Gommoni: presentazione PDF o video
- upload_doc accetta per `presentazione` anche video (MP4/MOV/WebM, max 120 MB); salva `presentazione_mime` (aggiunto al modello). Nuovo GET /gommoni/modelli/{id}/doc/{tipo}/file (formato originale); link pubblico share con estensione .mp4 per video; email allega solo i PDF (il video va come link). DocumentoButton: accept PDF+video, player video in dialog, etichetta "(video)". Testato upload/mime/link pubblico/rifiuto video su omologazione.

## 2026-10-28 — Invio documentazione gommoni: + listino pubblico e accessori
- SHARE_TIPI esteso: `listino` (listino pubblico completo) e `accessori` (PDF accessori della serie del modello, IVA inclusa; fallback tutte le serie). Generati al volo, inclusi come allegati email e link WhatsApp.

## 2026-10-28 — Gommoni: Real (video) + Catalogo (PDF)
- DOC_TIPI: `presentazione` = "Real (video)" (solo video), nuovo `catalogo` (solo PDF), `omologazione` (PDF). Campi catalogo_* nel modello. Migrazione una tantum in anteprima: PDF di presentazione esistenti spostati su catalogo (in produzione rifare se servisse: script in questa sezione). DocumentoButton con 3 tasti; invio documentazione include Catalogo e Real.

## 2026-10-28 — Gommoni: "Accessori optional" al posto di Dotazioni testo libero
- Nuovo componente `gommoni/ListaAccessori.jsx` (tag + lista di scelta condivisa) usato per "Accessori di serie" (endpoint dotazioni-serie) e "Accessori optional" (nuovo endpoint GET/PUT /gommoni/accessori-optional-voci, settings id accessori_optional_voci). Campo modello `accessori_optional: List[str]`; il vecchio testo `dotazioni` viene proposto come voci al primo edit e nel PDF caratteristiche compare come "Accessori optional" (fallback al testo se la lista è vuota). Import AI etichetta aggiornata. Testato: voci dedup, salvataggio, PDF.

## 2026-10-29 — Listini: mese/anno + avvertenza
- `pdf_builders.listino_riferimento()` ("Giugno 2026") e `listino_nota_finale()` (grassetto 7.5pt: "Listino di riferimento: … · I prezzi sono soggetti a variazioni senza preavviso."). Applicati a: listino gommoni (pubblico/cantiere), accessori gommoni, listino Suzuki (pubblico/concessionario), listino magazzino, listino tariffe. Verificato via estrazione testo.


## 2026-10-29 — Invio documentazione gommoni: file reali
- Email: allega tutti i documenti compresi Catalogo PDF e video Real (fino a 20 MB; oltre, link di download). Nessun elenco link nel corpo.
- WhatsApp: condivisione nativa dei file (PDF + video) tramite Web Share API sul telefono; fallback ai link wa.me solo se il dispositivo non supporta la condivisione file.

## 2026-10-29 — Fatture in Cloud: cliente esistente
- `_entita` cerca il cliente per P.IVA, codice fiscale e nome; se esiste usa l'anagrafica FIC così com'è (nessun PUT/POST) e invia la proforma. Crea il cliente solo se davvero assente; errore duplicato ora spiegato.

## 2026-10-29 — Conferma prima di ogni cancellazione
- Tutte le rimozioni (anche righe/voci dentro moduli, foto laser, memo cliente, nuova chat officina, righe import AI, servizi extra tariffe, articoli in approvazione/app dipendente) passano da `confirmDialog`.

## 2026-10-30 — "Conto" → "Stima dei costi"
- Lavorazioni esterne: pulsanti, selettore anno, nome file e intestazione PDF usano "Stima dei costi" al posto di "Conto".

## 2026-10-30 — Riferimenti bancari nel PDF Stima dei costi
- In alto a destra nel PDF (lavorazioni esterne), sotto titolo e data, blocco "Riferimenti bancari per bonifico" (intestatario, banca, IBAN, BIC, causale) letto da Impostazioni → Documenti di servizio (`documenti_servizio`) ad ogni generazione: modifiche in impostazioni si riflettono subito.

## 2026-10-30 — PDF Stima dei costi: intestazione
- "STIMA DEI COSTI" e data in marrone, rimossa la riga "Tutti i lavori/Anno"; sotto il cliente compare il nome barca (nuovo campo `barca` su clienti esterni, modificabile dal dialog). Blocco banca: "IBAN intestato a:".

## 2026-10-30 — Riferimenti bancari sui preventivi
- Helper `banca_markup()` in pdf_builders; usato in alto a destra in: stima dei costi, preventivi esterni, preventivi Suzuki, preventivi gommoni. Dati sempre letti da `documenti_servizio` (Impostazioni).

## 2026-10-30 — Magazzino: ordinamento
- Selettore "Ordina per nome / per codice" nella barra filtri articoli (persistito in localStorage `mag_ordina`); ordinamento alfabetico naturale, vale anche dentro i gruppi per categoria.

## 2026-10-31 — Articoli da magazzino: prezzo IVA inclusa
- Helper `prezzoIvato` (frontend lib/api.js) e `prezzo_ivato` (backend lavori.py): lavori cantiere, approvazione report, stima costi usano il prezzo vendita IVA inclusa. Preventivi esterni: se IVA% > 0 prezzo netto (IVA aggiunta nel totale), altrimenti IVA inclusa. App dipendente già usava l'ivato.

## 2026-10-31 — PDF Stima dei costi: riga totale
- Accanto al totale "IVA inclusa"; rimosso il totale ore lavorate.

## 2026-10-31 — Magazzino: etichette prezzi
- Colonne tabella e campi form: "Prezzo acquisto + IVA", "Prezzo vendita + IVA".

## 2026-10-31 — Fornitori: ricarico % + IVA %
- Fornitore ha `iva_percent` (default 22). `iva_utils.py`: `iva_fornitori()` e `prezzo_ivato(art, iva_map)`. Articoli in lettura espongono `iva_percent` del fornitore; "Vendita IVA inc." in tabella/form/RicaricoCell/listino PDF/app dipendente/lavori usa l'IVA del fornitore. Form fornitore: due campi (Ricarico %, IVA %); colonna IVA % in tabella fornitori.

## 2026-10-31 — Preventivi esterni: IVA fornitore
- Il netto proposto da magazzino è prezzoIvato(a) / (1 + iva_pct preventivo): il cliente paga sempre il prezzo IVA inclusa calcolato con l'IVA del fornitore. Etichetta mostra netto + IVA% = ivato (e IVA fornitore se diversa).

## 2026-10-31 — Fornitori: ricarico in due valori con anteprima
- Form fornitore: Ricarico % + IVA % con esempio live (100 → ricaricato → finito, ricarico totale). Tabella fornitori: colonna "Totale (ric.+IVA)". Etichette articoli: Acquisto netto / Vendita netto / Prezzo finito IVA inc.

## 2026-10-31 — Magazzino: colonna Ricarico / IVA / Tot.
- RicaricoCell mostra ricarico fornitore, IVA fornitore e ricarico totale; popover e form articolo mostrano la catena acquisto netto + ricarico = vendita netto + IVA = prezzo al pubblico.

## 2026-10-31 — Valutazioni usato (nuovo modulo)
- Backend `routers/valutazioni.py` (`/api/valutazioni` POST/GET/DELETE, `/{id}/pdf`): quotazione AI (Claude via ai_client.testo) di motore (modello, anno, ore, stato) e/o gommone (modello, anno, stato, tubolari rifatti + anni); risultato JSON min/max/consigliato + fattori + commento; salvato in `valutazioni`. PDF su carta intestata via build_documento_servizio_pdf.
- Frontend `/valutazioni` (ValutazioniUsato.jsx + valutazioni/ValutazioneCard.jsx), tile in Home e voce menu. Anteprima PDF + tasto WhatsApp + elimina con conferma.

## 2026-10-31 — Valutazioni: elaborazione in background
- POST crea doc stato in_corso e lancia BackgroundTask; GET /{id} per polling; /{id}/riprova; parsing JSON tollerante con fino a 3 tentativi AI. Frontend fa polling ogni 3 s, mostra "in corso"/"errore + Riprova". Risolto errore "Valutazione non riuscita" da timeout 30 s.

## 2026-10-31 — Fix anteprima PDF valutazioni
- Bug: setter wrapper passava una funzione updater come URL; ora stato separato previewUrl/previewOpen/previewName come nelle altre pagine.

## 2026-10-31 — PDF valutazioni: simbolo euro
- Importi formattati "4.700 €" (simbolo dopo la cifra) per evitare la sovrapposizione del glifo € in Helvetica-Bold.

## 2026-10-31 — Valutazioni: foto del mezzo
- Fino a 4 foto per motore e 4 per gommone (compresse client-side a 1280px JPEG, FotoPicker.jsx). Backend usa `vision()` (Gemini) quando ci sono foto, salva le foto nel doc (escluse dalle liste), espone `n_foto`, `/{id}/foto`; PDF cita il numero di foto analizzate.

## 2026-10-31 — ai_client: modelli Gemini aggiornati
- Default gemini-3.6-flash, fallback 3.8-flash, 3.5-flash-lite, 2.5-*; 404/400 "model" passa al modello successivo invece di fallire; rimosso temperature (deprecato su Gemini 3).

## 2026-10-31 — FotoPicker: Scatta + Galleria
- Due tasti: "Scatta" (capture=environment) e "Galleria" (multiplo, senza capture) per caricare foto già presenti sul telefono.

## 2026-10-31 — Valutazioni: stato "usurato"
- Scala stati: ottimo, buono, usurato, pessimo (backend STATI + prompt + select frontend).

## 2026-10-31 — App dipendenti: Quotazione usato + funzioni per dipendente
- `valutazioni.mobile_router` (/api/mobile/valutazioni, API key) e `share.mobile_router` (/api/mobile/condividi/pdf). ValutazioniUsato accetta props `client`/`mobile`; WhatsAppPdfButton/condividiPdfWhatsApp accettano client+uploadPath. Voce "Quotazione usato" in home app.
- Dipendente.funzioni (None = tutte; lista di nuovo/listino/officina/capitaneria/quotazione/lavagna). PUT /dipendenti accetta funzioni; /mobile/me le restituisce; dependency `richiede(f)` su router mobile valutazioni/capitaneria/officina/lavagna (403). Gestionale: tasto "Funzioni" per dipendente (FunzioniDialog). App: home e barra filtrate (Da inviare sempre).

## 2026-10-31 — Dipendenti: layout mobile righe
- Riga dipendente in colonna su mobile (testo sopra, tasti sotto); dialog funzioni scrollabile.

## 2026-10-31 — App dipendenti: prezzi bloccati + listini PDF
- NuovoLavoro: prezzo articoli liberi in sola lettura (da listino tariffe); backend /mobile/lavori scarta prezzo_unitario degli articoli magazzino. Nuovi endpoint /mobile/listini e /mobile/listini/{gommoni|accessori|suzuki|magazzino}.pdf (listini pubblici); sezione "Listini al pubblico (PDF)" con apri + WhatsApp nella scheda Listino.

## 2026-10-31 — App dipendenti: Calendario + Foglio destinazione
- `calendario.mobile_router` (/api/mobile/calendario tipi/eventi GET+POST) e `ddt.mobile_router` (/api/mobile/ddt indirizzi, foglio-destinazione.pdf), funzioni "calendario" e "ddt" in FUNZIONI_APP. Nuove viste CalendarioMobile.jsx (mese, elenco, nuovo appuntamento) e DdtDestinazioneMobile.jsx (rubrica, destinatario, contenuto, PDF + WhatsApp). "Tutte" nel dialog funzioni salva ["*"] → None (include funzioni future).

## 2026-10-31 — Valutazioni: n° motori e tipo imbarcazione
- MotoreIn.numero (quotazione per l insieme dei motori); GommoneIn.tipo gommone|barca (campo payload resta `gommone`, etichetta "Imbarcazione"); tubolari solo per gommone; PDF e card aggiornati.

## 2026-11-01 — Fix valore barca 0 nelle valutazioni
- `_normalizza`: mappa alias chiavi AI (imbarcazione/barca→gommone, motori→motore), ricava il valore mancante da totale − altro mezzo, calcola totale se assente; prompt impone chiavi esatte e valori > 0.

## 2026-11-01 — Valutazioni: cestino anche in app dipendenti
- DELETE /api/mobile/valutazioni/{id}; tasto cestino (con conferma) visibile anche in modalità mobile.

## 2026-11-01 — Valutazioni: tipo motore
- MotoreIn.tipo fuoribordo|entrobordo|efb (TIPI_MOTORE); prompt/PDF/card aggiornati; select Tipo nel form.

## 2026-11-02 — Sincronizzazione bidirezionale PC locale ↔ online
- Vedi /app/memory/SYNC_INSTALLAZIONE_LOCALE.md. sync_log.py (registro modifiche + _sync_ts), routers/sync.py (peer endpoints con SYNC_TOKEN, client loop con SYNC_PEER_URL, LWW, primo allineamento snapshot, coda offline), SyncCard in Impostazioni. Testato con seconda istanza locale: allineamento iniziale, create/modifiche/cancellazioni in entrambe le direzioni, recupero dopo spegnimento. (File GridFS: vedi 2026-11-02 sotto.)

## 2026-11-02 — Sync dei file (cataloghi, video, PDF)
- gridfs_sync.py (SyncBucket) sostituisce AsyncIOMotorGridFSBucket in gommoni/share/condividi/backup e registra upload/delete in _sync_log; routers/sync.py: GET/PUT /api/sync/file, pull/push file nel loop, cancellazioni via /apply, snapshot dei bucket al primo allineamento. Testato con seconda istanza: upload PC→online, download, delete online→PC, upload online→PC, delete PC→online.

## 2026-11-02 — Manuale d uso aggiornato (v2026.11)
- manuale.py: nuove sezioni 11 Valutazioni usato, 16 Installazione PC + sync; aggiornati Magazzino (ricarico/IVA), Stima dei costi, App dipendenti (funzioni per dipendente, listini pubblici), Gommoni (file reali), Fatturazione (cliente esistente), Impostazioni (dati bancari, sync); scheda chiavi con SYNC_TOKEN.

## 2026-11-03 — Fix backup "timeout of 30000ms exceeded"
- backupFolder.js: download senza timeout axios; routers/backup.py: export in streaming (JSON generato progressivamente, nessun dump in memoria), esclusi _sync_log/_sync_state dal backup.

## 2026-11-03 — Backup: scelta cartella prima del download
- backupFolder.js: picker cartella/file aperto subito al click (gesto utente), poi download senza timeout; Impostazioni "Scarica backup" usa la stessa funzione; messaggio chiaro per Firefox (cartella Download).

## 2026-11-03 — Backup: fallback se il picker fallisce
- backupFolder.js: se showDirectoryPicker lancia errore (gesto utente scaduto / non supportato su telefono) si passa al download normale invece di mostrare errore.

## 2026-11-11 — LaserLogo: unione/separazione punti e forme
- contourEdit.js: snapExcluding, coincidentPoints, mergeShapes, splitShape, detachPoint, addIntersections. LaserLogo.jsx: barra "Magnete / Punti d incrocio / Unisci forme / Dividi forma / Stacca punto" (testid laser-*), trascinamento con aggancio magnetico, evidenza punti agganciati. Testato e2e via Playwright.

## 2026-11-11 — LaserLogo: Cancella tratto
- contourEdit.deleteBetween + bottone laser-cancella-tratto (due click: 1° punto, 2° punto; elimina i punti interni sul lato più corto). Testato e2e: 32→25 punti.

## 2026-11-11 — Fix Cancella tratto + forme aperte
- Bug: condizione adiacenza errata (fwd&&back). Ora due punti adiacenti → segmento rimosso e forma aperta (flag open sull array, conservato da keepOpen/copyPaths in tutte le operazioni); render polyline; export SVG senza Z, DXF LWPOLYLINE 70=0. Testato e2e.

## 2026-11-11 — App dipendenti: invio lavori tutti o singoli
- Coda.jsx: checkbox per lavoro, "Invia tutti (n)" / "Invia selezionati (n)", icona invio singolo per riga (btn-coda-send-*), Seleziona tutti; QR usa la selezione. AppDipendente.sincronizza(selezionati?). Testato e2e.

## 2026-11-14 — Backup diretto su cartella del PC
- backend/routers/backup.py: GET/PUT /api/backup/cartella (app_settings.backup_info.cartella_pc; su_pc = SYNC_PEER_URL presente), POST /api/backup/su-disco (scrive il JSON nella cartella, conserva 3 copie). backupFolder.js: se su_pc e cartella impostata usa il backend; CartellaBackupPc.jsx in Impostazioni. Manuale aggiornato. Testato via curl (rotazione copie, cartella non valida → 400).

## 2026-11-14 — Indicatore avanzamento backup
- components/BackupProgress.jsx (spinner + barra + messaggio, testid backup-progress); backupFolder.salvaBackupInCartella(onProgress) con MB ricevuti (download) o secondi trascorsi (backup su PC). Usato in Home e Impostazioni. Testato e2e.

## 2026-11-14 — Lavori dal cantiere: no cancellazione prima della visione
- Backend: DELETE /lavori-pending/{id} → 409 se in_attesa; POST /lavori-pending/elimina salta gli in_attesa (ritorna saltati). ArchivioTab: cestino/checkbox disabilitati per in_attesa con dicitura "in attesa di visione". Testato via curl.

## 2026-11-16 — Anteprima PDF: tutte le pagine
- PdfPreviewOverlay: render di tutte le pagine in colonna scorrevole; indicatore segue lo scroll, frecce scorrono alla pagina (testid pdf-preview-page-N). Vale per tutti i documenti. Testato con PDF a 3 pagine.

## 2026-11-16 — Anteprima PDF: tasto Stampa
- PdfPreviewOverlay: bottone Stampa (btn-print-preview) carica il PDF in iframe nascosto e chiama print(); fallback window.open. Verificato caricamento same-origin.

## 2026-11-16 — Sync: credenziali escluse (bug password online)
- Causa: la sync replicava users e app_settings.auth (PIN) → l online aveva preso password/PIN del PC. Fix: ESCLUSE += users, password_reset_tokens; DOC_ESCLUSI app_settings {auth, backup_info}; snapshot/apply/log li saltano; pulizia voci log all avvio del loop. Testato con 2 istanze: ciascuna mantiene la propria password e PIN.

## 2026-11-16 — Super password: accetta valore in chiaro o hash
- auth.verify_master_password: MASTER_PASSWORD_SHA256 può essere hash SHA-256 (64 hex) o password in chiaro. Recupero: /recupero-pin → "Super password".

## 2026-11-19 — Recupero password via email amministratore
- Cantiere.email_amministratore (Impostazioni → Dati cantiere). auth: GET /auth/codice-email/stato, POST /auth/codice-email (codice 6 cifre hash in app_settings.recupero_codice, 15 min, rate limit 60s, max 5 tentativi), POST /auth/codice-reset. email_service: build_recovery_code_email, send_email(fallback_proxy=True) → se SMTP fallisce usa proxy Emergent (Resend). RecuperoPin: scheda "Codice via email". recupero_codice escluso dalla sync. Testato: invio email (delivered@resend.dev), reset, login, riuso bloccato.

## 2026-11-19 — Seed credenziali: il cambio dei segreti ADMIN_PASSWORD/RECOVERY_PIN si applica sempre
- auth.seed_admin memorizza env_password_hash/env_pin_hash: se il segreto cambia, la nuova password/PIN viene applicata anche se erano stati personalizzati dall app. Testato.

## 2026-11-19 — Cambio PIN con password di accesso
- /auth/change-pin accetta current_pin oppure current_password (verificata dal DB). Impostazioni: campo "oppure password di accesso". Testato via curl.

## 2026-11-19 — Recupero con impronta, rimossa super password
- Rimossi verify_master_password e /auth/master-reset (MASTER_PASSWORD_SHA256 non più usata). webauthn_lock: public_router /api/webauthn/recupero/{stato,options,complete} (assertion su impronte del titolare → nuova password + login), /webauthn/impronte/{options,complete} con MAX_IMPRONTE=4. BiometriaCard: elenco (n/4), registra con nome, elimina. RecuperoPin: tab Impronta digitale, tab Super password rimosso. Manuale aggiornato. Testato e2e con autenticatore virtuale (registrazione, recupero, login).

## 2026-11-22 — Fix modifica lavoro: costo manodopera segue le ore
- LavoriSection.openEdit: costoManuale=true solo se costo ≠ ore×tariffa; link "ricalcola da ore" (btn-lavoro-ricalcola). Testato e2e.

## 2026-11-23 — Fix Scan DDT AI (404 gemini-2.0-flash)
- ai_client: modelli Gemini diretti aggiornati (gemini-3.8-flash primario; 3.6, 3.5-lite, 2.5; rimosso 2.0) + fallback automatico alla chiave Emergent se Gemini diretto fallisce (502/503). Verificato dal testing_agent: /app/test_reports/iteration_27.json (9/9 backend, frontend OK).

## 2026-11-23 — Impostazioni: Modello AI attivo
- routers/ai_config.py: GET/PUT /api/ai/config (app_settings.ai_config: modello_gemini, preferisci_emergent; elenco modelli Gemini da ListModels se chiave presente), POST /api/ai/test. ai_client: get_ai_config, stato_ai (ultimo provider/modello/errore), priorità Emergent opzionale con fallback incrociato. AiModelloCard in Impostazioni. ai_config escluso dalla sync. Testato via curl + screenshot.

## 2026-11-23 — Sidebar: email amministratore
- Layout.jsx mostra cantiere.email_amministratore (fallback user.email), aggiornata live via evento cantiere-changed emesso da Impostazioni al salvataggio.

## 2026-11-23 — Collegamento PC ↔ online con token dall'app
- Impostazioni → Sincronizzazione: «Genera token» (GEB-…), copia, inserimento manuale token + indirizzo dell'altra installazione, «Salva», «Prova collegamento».
- Config salvata in `_sync_config` (esclusa dalla sync), prevale su SYNC_TOKEN/SYNC_PEER_URL del .env; loop sync sempre attivo, cambio indirizzo azzera lo stato di allineamento.
- Endpoint: GET/PUT `/api/sync/config`, POST `/api/sync/genera-token`, POST `/api/sync/prova` (`routers/sync.py`, `impostazioni/SyncConfig.jsx`).
- Istruzioni aggiornate: manuale PDF (sez. 14, 16 e scheda chiavi) e `memory/SYNC_INSTALLAZIONE_LOCALE.md` con il collegamento da app. Backup: riconoscimento «installazione sul PC» ora usa anche l'indirizzo salvato dall'app.

## 2026-11-24 — Fix Lavorazioni esterne: anteprima nel tab Preventivi
- Nel tab Preventivi il tasto in alto diventa «Anteprima preventivo PDF» (ultimo preventivo); nel tab Lavori resta «Anteprima stima dei costi PDF». Tab riportato a Lavori alla chiusura.
- Mobile: righe preventivi a capo, dialog senza scorrimento laterale. Test: iteration_28 + screenshot 390px.



- Scelta preventivo: con più preventivi, «Anteprima preventivo PDF» apre la finestra «Quale preventivo vuoi vedere?» (numero, data, oggetto, stato, totale) e mostra quello scelto; con uno solo lo apre subito. Testato a 390px con dati TEST_ poi eliminati.
- Invio preventivo WhatsApp dalla lista di scelta: icona WhatsApp per riga (`scelta-preventivo-wa-<id>`); se il cliente ha telefono apre direttamente la sua chat (wa.me/39…) con messaggio e link PDF 30 giorni, altrimenti scelta contatto/condivisione nativa. `condividiPdfWhatsApp` accetta `opts.telefono`.



## 2026-11-24 — Aggiornamenti sul PC senza Docker
- Causa: sul PC (installato a mano) mancava il servizio updater (UPDATER_URL/TOKEN) → «solo Oracle».
- `deploy/updater/updater.py`: modalità `UPDATER_MODE=locale` (mongodump/mongorestore diretti, ricostruzione con `deploy/pc/ricostruisci.sh`, ascolto su 127.0.0.1).
- `deploy/pc/installa-aggiornamenti.sh` (sudo, una volta): crea servizio systemd `gebnautica-updater`, scrive UPDATER_URL/TOKEN in backend/.env, chiede i servizi da riavviare. Messaggio in Impostazioni e Manuale sez. 14/16 aggiornati.
- Verificato in anteprima: /status in modalità locale e backup mongodump. Non verificato sul PC reale.

## 2026-11-24 — Sync password e PIN tra PC e online (rivisto su specifica utente)
- `users` sincronizzata per email (sync_log `CHIAVE`), solo campi email/role/password_hash/password_customized/password_updated_at; `app_settings/auth` solo recovery_pin_hash/pin_customized/pin_updated_at (`CAMPI`, `filtra`). env_password_hash/env_pin_hash locali. Arrivo → *_customized=True (`sync._applica_credenziali`, crea l'utente se manca, mai cancellazioni). Seed in origin `nolog`. Update che non toccano campi sincronizzati non registrati. Rimosso il vecchio doc `credenziali_sync`. Locali: webauthn_*, password_reset_tokens, recupero_codice (codice email, non il PIN), ai_chiavi, ai_config, backup_info.
- Verificato con script (13/13): log per email, solo campi ammessi, arrivo password/PIN, utente nuovo senza id, tenuta dopo riavvio, seed non propagato, cambio PIN propagato; credenziali anteprima ripristinate.

## 2026-11-24 — Chiave AI inseribile dall'app (PC)
- Sul PC mancavano le chiavi AI nel .env. Impostazioni → Modello AI attivo → «Chiave Gemini di questa installazione»: PUT `/api/ai/chiave` verifica la chiave con Google e la salva in `app_settings/ai_chiavi` (locale, esclusa dalla sync, mai restituita). `ai_client.chiavi()` usa .env poi DB. Riquadro visibile solo dove manca la chiave Emergent.
- Verificato: chiave non valida rifiutata con messaggio; UI a 390px senza overflow (simulazione assenza chiavi). Chiave reale non testata.




## 2026-11-25 — Blocco dopo 20 tentativi errati
- `backend/blocco_accessi.py`: contatori separati password/PIN in `app_settings/blocco_accessi` (locale, non sincronizzato). Da 10 rimasti il messaggio mostra «Tentativi rimasti: N su 20»; al 20° errore 429 con blocco 1 ora (ora di Roma) e email di ALLERTA all'email amministratore (`build_alert_blocco_email`). Accesso corretto azzera; codice email o impronta sbloccano subito. Applicato a login, pin-reset, change-pin, change-password.
- Verificato: messaggi tentativi, blocco al 20°, password giusta rifiutata durante blocco, email inviata (202), sblocco → login OK.


## 2026-11-25 — Annulla eliminazione
- Ogni richiesta DELETE `/api/...` (middleware in server.py) registra in `_cestino` tutto ciò che cambia nella richiesta: documenti eliminati, stato precedente dei modificati (es. giacenze magazzino), documenti creati (es. movimenti di storno). Conservati 24 ore, esclusi dalla sync. Risposta con header `X-Cestino`. Il frontend (`lib/api.js`) mostra «Eliminato» con **Annulla** per 12 s, sopra l'avviso della sezione → POST `/api/cestino/{batch}/ripristina` annulla in ordine inverso (409 se nel frattempo è stato creato un codice uguale) e ricarica la pagina. Limite: i file (foto/PDF/cataloghi in GridFS) cancellati non tornano.
- Test: iteration_29 + `backend/tests/test_cestino_undo.py` 7/7 dopo la correzione (giacenze ripristinate), UI 390px con Annulla visibile. Nota: eliminando un cliente esterno i suoi preventivi non vengono cancellati (comportamento già esistente).

## 2026-11-25 — Fix import anagrafica da Fatture in Cloud: indirizzo e CAP
- Causa: la lista clienti FIC restituisce di default i campi «basic» (senza address_street/address_postal_code). Ora `importa_clienti` chiede `fieldset=detailed`; per i privati usa first_name/last_name se presenti. Verificato con lettura reale (5 clienti: basic 0 via/0 CAP, detailed 5/5). Reimportando, gli indirizzi mancanti si completano (upsert riempie i campi vuoti).

- 2026-11-25: DELETE `/api/esterni/{id}` ora elimina anche i `preventivi_esterni` del cliente (annullabile con lo stesso «Annulla»); testo conferma aggiornato. Verificato: 2 preventivi eliminati e ripristinati.


## 2026-11-25 — Cestino in Impostazioni
- Card «Cestino – eliminazioni recenti» (`impostazioni/CestinoCard.jsx`): GET `/api/cestino` elenca le eliminazioni degli ultimi 7 giorni (elemento principale ricavato dal percorso della richiesta, tipo, n. collegati, data) con «Ripristina» (conferma). Il ripristino salta i dati modificati dopo l'eliminazione (es. giacenze) e lo segnala. Verificato a 390px: cliente esterno + preventivo ripristinati.

## 2026-11-25 — Tariffe: voci e settori personalizzabili
- Ogni settore delle Tariffe ha «Aggiungi voce» (nome, unità, prezzo, elimina); nuovi settori creabili/rinominabili/eliminabili (`tariffe/VociSettore.jsx`, `tariffe/SettoriExtra.jsx`). Dati: `servizi_extra[].settore` + `settori_extra`. Voci senza settore restano in «Altri servizi». Listino PDF: le voci compaiono nel settore corrispondente o in un riquadro per il nuovo settore; il selettore «Dal listino» le raggruppa per settore. Le voci fisse restano non rinominabili (scelta predefinita).
- Verificato: voce in Sosta + settore nuovo salvati, ricaricati, presenti nel PDF; tariffe anteprima ripristinate.


- Lavori (rimessaggio ed esterni, `LavoriSection.jsx`): il menu «Tipo» elenca anche le voci di listino aggiunte, raggruppate «Listino · settore»; sceglierne una compila descrizione e costo (1 unità, ore=1 se a ora, costo segnato manuale) senza cambiare il tipo. Verificato a 390px.

## 2026-11-25 — Magazzino a tutto schermo su PC
- Pagina Magazzino senza limite di larghezza; tabella articoli da 1280px in su a colonne fisse in percentuale (tutto visibile senza scorrimento), prezzi su una riga; sotto 1280px resta lo scorrimento orizzontale. Verificato a 1920/1366/1280 (tabella = contenitore) e 390px.

## 2026-11-26 — Liberatoria potenziamento fuoribordo (pagina Suzuki)
- Tasto «Liberatoria potenziamento» in Suzuki → Modelli & Listino (`suzuki/LiberatoriaButton.jsx`): dati cliente (anche «Da anagrafica»), imbarcazione, motore (suggerimenti dai modelli Suzuki), matricola, HP da/a, intervento, luogo/data; testo modificabile con segnaposto, salvabile come predefinito (`app_settings/liberatoria_potenziamento`). PDF (`routers/liberatoria.py`, POST `/api/suzuki/liberatoria/pdf`) con intestazione cantiere e logo, tabella dati, testo, spazi firma cliente/cantiere; anteprima con Stampa, WhatsApp, Scarica. Il testo predefinito è un modello da far verificare a un consulente.
- 2026-11-26: aggiunto al testo predefinito il paragrafo «modifica ammessa esclusivamente per gare in circuiti chiusi o scopi dimostrativi, non per il normale uso del mezzo».

## 2026-11-26 — Scanner documenti
- Nuova pagina «Scanner» (/scanner, menu laterale e mobile): «Fotografa pagina» (fotocamera posteriore) o «Da galleria» (più file); per pagina filtro B/N (livelli automatici in grigio), Colore, Foto; ruota, sposta, elimina; timbro e firma prescansionati (`TimbroCard`: foto su foglio bianco, sfondo reso trasparente e ritagliato, salvati in `app_settings/scanner_timbro`) da posizionare/trascinare e ridimensionare su qualsiasi pagina (`TimbroEditor`). «Crea PDF» → POST `/api/scanner/pdf` (reportlab, A4 verticale/orizzontale secondo la pagina, timbro con trasparenza) → anteprima con Stampa/WhatsApp/Scarica. Nessun archivio, nessun OCR (scelte utente). Verificato a 390px: 2 pagine, rotazione, timbro trascinato, PDF 2 pagine con timbro.
- 2026-11-26: «Ritaglia e raddrizza» per pagina (`scanner/RitaglioEditor.jsx`): 4 angoli trascinabili sulla foto ruotata, correzione prospettica in `lib/scanImage.js` (omografia, `angoli` relativi), poi filtro. Ruotare azzera il ritaglio; ritaglio/rotazione tolgono il timbro della pagina. Verificato con foglio storto su fondo scuro: sfondo eliminato e righe raddrizzate.
- 2026-11-26: Angoli automatici: `trovaBordi()` in `lib/scanImage.js` (soglia Otsu + area chiara più grande + 4 punti estremi). A ogni foto i bordi vengono trovati e applicati; con una sola foto si apre subito l'editor col bordo proposto e il tasto «Conferma». Tasto «Trova bordi» nell'editor; dopo una rotazione i bordi vengono ricalcolati. Verificato a 390px con foglio storto: angoli giusti e pagina raddrizzata.
- 2026-11-26: Timbro su sfondo trasparente anche se la carta è beige o in ombra: `preparaTimbro` stima il colore della carta per zone (16x16 blocchi, 30% più chiaro), trasparenza in base a scurezza/tinta rispetto alla carta, colori bilanciati. Il timbro già salvato va ricaricato con «Sostituisci».
- 2026-11-28: Modulo «Dati per la fatturazione» (invio a Fatture in Cloud): tasto «Da anagrafica» per scegliere un nominativo dall'Anagrafica generale e copiarne i dati (via solo se presente nella voce). Finestra più larga su PC (fino a max-w-4xl, scelta anagrafica fino a 2xl) e corretto lo sbordamento a destra su telefono. Verificato a 1920px e 390px; cliente TEST_ eliminato.
- 2026-11-28: Voci con P.IVA = «Azienda» in automatico (`_norm` in anagrafica + migrazione all'avvio `migra_aziende_piva`: 117 voci aggiornate in preview, ragione sociale = cognome+nome se mancante; anche nel picker e nel modulo fatturazione). Invio a Fatture in Cloud sempre come documento elettronico: `e_invoice: true` + `ei_data.vat_kind = I` sulla proforma, `e_invoice: true` sul cliente (codice SDI 0000000 se manca, clienti italiani). Payload verificato con chiamate simulate; non inviato al conto reale.
- 2026-11-28: Prezzi sempre netti verso Fatture in Cloud: gli importi del gestionale sono IVA inclusa → `net_price = lordo / 1.22` (5 decimali), `use_gross_prices: false`, pagamento = imponibile + IVA 22%; rimossa la scelta Netti/Lordi dalle Impostazioni (ora testo informativo). Codice SDI non più obbligatorio per le aziende: se manca (anche con PEC) viene inviato 0000000. Verificato con invio simulato: 122 € + 3×10 € → netti 100 e 8,19672, totale 152 €.
- 2026-11-29: BUG «Il totale dei pagamenti non corrisponde al totale da pagare» (Cappellini Marco, 12.302 €): FIC arrotonda ogni riga al centesimo (netti a 5 decimali → lordo 12.302,02). Fix: netti a 2 decimali + correzione del centesimo su una riga con quantità 1 così il lordo = conteggio; importo pagamento preso da `POST /issued_documents/totals` di FIC (calcolo, non crea nulla). Verificato col calcolo reale di FIC: 12.302 → 12.302; 152 → 152; senza righe da 1 (233,80) il lordo può differire di 1 cent ma il pagamento coincide.
- 2026-11-30: Suzuki → scheda «Vendite» (`routers/suzuki_vendite.py`, `pages/suzuki/VenditeTab.jsx`, `VenditaDialog.jsx`, `VenditeRiepilogo.jsx`): registro motori venduti diviso per anno (bottoni anno), motore scelto dal listino (precompila listino al pubblico, vendita = offerta o pubblico, costo = prezzo concessionario IVA escl., contributo casa madre se in offerta), matricola obbligatoria e unica (409), nessun cliente (scelta utente). Ricavo = vendita/1,22 − costo + contributo. Riepilogo anno + per mese a schermo, Report PDF orizzontale (sintesi, mesi, dettaglio) + WhatsApp. Scheda Suzuki ricordata dopo ricarica. Testing agent iteration_30: backend 10/10, frontend flussi principali OK; sistemati gli appunti minori (anno selezionato sempre visibile, margine con la virgola, colonna «Costo netto»).
- 2026-12-08: App dipendenti — elenco Invii recuperabile dopo reinstallazione: `PUT /api/mobile/coda` (copia della coda del telefono, collezione `mobile_coda`, per dipendente) a ogni modifica e al ritorno della rete; `GET /api/mobile/coda` = copia + lavori già ricevuti dal cantiere (`lavori_pending`, ultimi 90 giorni) segnati come inviati. Al primo avvio dopo l'installazione/login (`pm_mobile_coda_verificata` assente) l'app recupera e unisce prima di sovrascrivere la copia; tasto «Recupera i lavori salvati sul cantiere»; `navigator.storage.persist()`. Limite: i lavori salvati offline e mai andati online prima della cancellazione non sono recuperabili. Verificato a 390px con dipendente TEST_ (ripristino 2 lavori, eliminazione riportata sul server), dati di prova eliminati.
- 2026-12-10: Capitaneria → scheda «Prosecuzione attività art. 68» (Allegato 3): `routers/capitaneria_art68.py` (collezione `capitaneria_art68`, CRUD, `/ultima`, PDF singolo e `/anno/{anno}/pdf` con tutte le comunicazioni dell'anno), `pages/capitaneria/Art68Tab.jsx` + `Art68Form.jsx`. La nuova comunicazione riprende i dati dell'ultima (prima volta: dati cantiere), con data di oggi e «valida per l'anno» corrente; archivio raggruppato per anno, duplica/modifica/elimina, WhatsApp. PDF A4 fedele al modulo con timbro e firma dello Scanner (opzione, predefinita sì). Scelte predefinite (utente non ha risposto): timbro sì, solo PDF senza email. Verificato API + PDF (1 e 2 pagine, con e senza timbro) e UI a 1920/390px; dati TEST_ eliminati.
- 2026-12-10: Promemoria rinnovo art. 68: `stato_rinnovo()` + `GET /api/capitaneria/art68/promemoria` (dicembre: manca la comunicazione per l'anno dopo, scadenza 31/12; gennaio-marzo: in ritardo se manca quella dell'anno in corso e ne esistono di anni precedenti). Banner arancione in Home e nella scheda art. 68 («Prepara ora» → `/capitaneria?tab=art68` / nuova comunicazione con «valida per» l'anno dopo se dicembre). Email all'amministratore tramite cron `art68-promemoria` (1, 10, 20, 28 dicembre ore 9 Europe/Rome, una al giorno al massimo, solo se manca), `.emergent/crons.yml`. Verificato: banner, link, 401 senza token, cron accettato ed email inviata (preview).
- 2026-12-10: Rimessaggio — voce selezionabile «Fermo e lavaggio motore»: tariffe `costo_fermo_lavaggio_fuoribordo` / `costo_fermo_lavaggio_entrobordo` (default 0, da impostare in Tariffe; anche nel PDF listino), toggle cliente `fermo_lavaggio_attivo` (default spento). `calcola_costi` aggiunge `fermo_lavaggio` ai ricambi di ogni motore attivo con la tariffa del suo tipo (2 motori = ×2, dentro «Manutenzione motore»); riga nel dettaglio motore della scheda e del PDF. Testing agent iteration_31: backend 11/11, frontend 100%.
- 2026-12-11: Alaggio e varo per destinazione: Tariffe divise in «Marina di Campo» (campi esistenti) e «Marciana Marina» (nuovi `alaggio_fino_5m_mm`, `alaggio_oltre_5m_mm`, `varo_fino_5m_mm`, `varo_oltre_5m_mm`, default 0), anche nel PDF listino. Scheda cliente: menu destinazione con Marina di Campo / Marciana Marina / Altra destinazione (cifre a mano, come prima). `calcola_alaggio/varo(..., dest)`; etichette «(Marciana Marina)» in scheda, PDF ed export. Verificato via API (4 m/8 m × 2 movimenti per le 3 destinazioni), PDF listino e screenshot.
- 2026-12-11: Rimessaggio → elenco clienti: tasto «Invia proforma a Fatture in Cloud» (icona ricevuta, `InviaFatturazioneButton` nuova modalità `compatto`) su ogni riga PC e card telefono, come in Lavorazioni esterne (prima era solo nel «conteggio dettagliato»). Spunta verde se già emessa. Stessa logica d'invio (prezzi netti, elettronica, dati mancanti → modulo). Verificato: 11 tasti PC + 11 telefono, apertura del modulo dati, nessun invio reale.
- 2026-12-11: Voce rinominata «Fermo e lavaggio motore (invernaggio)» ovunque. Fatture in Cloud: la riga sosta del rimessaggio esce come «Sosta annualità {anno-1}/{anno}» (es. 2025/2026), le altre voci senza anno (solo il nome: «Alaggio», «Varo», …) (`_etichetta_cliente`).
- 2026-12-11: Proforma rimessaggio con dettaglio motore: `pdf_builders.dettaglio_motori()` (condiviso PDF + proforma) produce per ogni motore le voci (manodopera, girante, olio × litri, filtro, candele, termostati, olio piede, anodi, ingrassaggio, invernaggio) con q.tà e prezzo unitario; la somma quadra sempre con `costo_manutenzione_motore` (riga «Altri ricambi / adeguamento», anche negativa, se i costi salvati non corrispondono più alle tariffe). Primo motore spento → non elencato. Nuova voce «Smaltimento rifiuti»: tariffa `costo_smaltimento_rifiuti` (cifra fissa per barca, default 0), cliente `smaltimento_attivo` (default acceso, interruttore) + `costo_smaltimento` (modificabile con override), inclusa in totali (elenco, riepilogo pagamenti, dettaglio, PDF, report con nuova categoria, stats, export, dati bancari, proforma). `helpers.COSTI_CLIENTE`. Testing agent iteration_32: backend 7/8 (corretto il caso primo motore spento), frontend 95%. Nota: durante il test il salvataggio Tariffe ha ricalcolato 10 clienti 2026 nel DB di anteprima (smaltimento rimosso subito dopo).
- 2026-12-11: Tariffe → «Salva tariffe» ora chiede conferma (ConfirmDialog a tre scelte): «Salva e ricalcola {anno}» (PUT + POST /tariffe/ricalcola), «Salva senza ricalcolare» (solo PUT), «Annulla» (niente). Verificato a 390px con chiamate intercettate (nessun dato modificato).
- 2026-12-11: Invio a Fatture in Cloud completa l'anagrafica: se il cliente esiste già su FIC (trovato per P.IVA/CF/nome), `_entita` invia `PUT /entities/clients/{id}` con i campi del gestionale diversi o mancanti (indirizzo, CAP, città, provincia, email, telefono, PEC, SDI, CF/P.IVA, nazione, e_invoice); il codice SDI 0000000 automatico non sovrascrive un SDI già presente su FIC. Se il PUT fallisce la proforma parte comunque (log). Nuovo cliente: creato con anagrafica completa come prima. Righe con importo negativo (adeguamento motore) non più scartate. Verificato con chiamate FIC simulate.
- 2026-12-14: Art. 68 sostituito col nuovo modulo ufficiale «Segnalazione Certificata di Inizio Attività (ex art. 68 C.N.)» (PDF compilabile fornito dall'utente, salvato in `backend/assets/art68_modello.pdf`, 3 pagine, 52 campi AcroForm). Record nuovi `modello: "v2"`: `_campi_v2()` mappa i campi (radio titolare/legale rappresentante, inizio/rinnovo, sub A/sub B, RSPP/medico/RLS, date divise gg/mm/aaaa), `_pdf_v2()` compila con pypdf mantenendo i campi modificabili (PDF singolo) o appiattito (export anno, unito anche ai vecchi v1), timbro/firma dello Scanner sopra la riga firma pag. 3. Frontend `Art68Form.jsx` (v2) + `Art68FormV1.jsx` (storico vecchio modello, modificabile). Nuova/duplica = sempre v2 precompilata dall'ultima. Verificato: 49/52 campi compilati, export 4 pagine (v2+v1), UI PC/390px.
- 2026-12-14: SCIA art. 68: date di nascita (sottoscritto, RSPP, medico, RLS) scritte a mano gg/mm/aaaa con barre automatiche (niente calendario); salvate come testo, `_gma` accetta gg/mm/aaaa e aaaa-mm-gg (vecchi dati convertiti in visualizzazione).
- 2026-12-15: Lavori (rimessaggio, esterni, archivio dipendenti): `ArticoloPicker` nuova opzione `elencoCompleto` → toccando la ricerca si apre tutto il magazzino (con conteggio, scorrimento, filtri Fornitore/Tipologia), prima servivano lettere e max 12 risultati. Tasto «Dal listino» anche in alto nella sezione articoli (le voci vanno in «Altri articoli»). Verificato: 73/73 articoli visibili, aggiunta articolo, apertura listino.
- 2026-12-15: Eliminata la sezione «Lavorazioni extra» dalla scheda cliente (con il relativo picker magazzino). Migrazione all'avvio `migra_lavorazioni_extra()` (routers/lavori.py, chiamata in server.py): le voci senza `tipo` diventano un lavoro «Altro» nello storico (data 1/1 dell'anno della scheda, articoli liberi con lo stesso importo) e vengono tolte da `lavorazioni_extra`; restano lì solo ritiro/consegna fuori sede (`tipo`). Totali invariati (preview: 3 clienti 2028).
- 2026-12-15: Lista unica dei costi: `pdf_builders.conteggio_cliente()` (sezioni Rimessaggio → Manutenzione motore voce per voce per ogni motore → Lavori eseguiti in ordine di data gg/mm/aaaa con le loro voci; subtotali + totale). Usata dal PDF preventivo/contratto (un'unica tabella VOCE/Q.TÀ/IMPORTO al posto delle 3 tabelle separate) e dal nuovo `GET /api/clienti/{id}/conteggio` mostrato nel «conteggio dettagliato» (`cliente-form/ConteggioUnico.jsx`). Verificato: totale uguale a quello salvato su tutti i 25 clienti, PDF e finestra su PC/390px.
- 2026-12-15: Proforma Fatture in Cloud (rimessaggio) nello stesso ordine della lista unica: `_righe_cliente` usa `conteggio_cliente` → righe-titolo a importo 0 (RIMESSAGGIO, MANUTENZIONE MOTORE, «1° Motore — N HP», LAVORI ESEGUITI, «gg/mm/aaaa · tipo — descrizione») + voci con q.tà e prezzo unitario; lavori presi da `lavori_storico` (come scheda/PDF). Sosta resta «Sosta annualità AAAA-1/AAAA». Verificato (simulazione, nessun invio): somma righe = totale cliente su 25/25.
- 2026-12-15: Scheda cliente rimessaggio: la sezione «Storico lavori» ora si chiama «Lavori extra» (`LavoriSection` prop `titolo`; nelle altre pagine resta «Storico lavori»).
- 2026-12-15: PDF preventivo/contratto: tolta la tabella duplicata «STORICO LAVORI ESEGUITI» sotto il totale (i lavori sono già nella lista unica).
- 2026-12-15: `_build_preventivo_pdf(..., completo=True)`: il PDF «dettaglio costi» della scheda cliente (`/clienti/{id}/preventivo.pdf`) e l'export massivo finiscono col TOTALE (`completo=False`: niente scadenze, note, condizioni, validità). Restano complete il Preventivo veloce (`/preventivo/pdf`) e Preventivo + contratto.
- 2026-12-15: Lista unica (scheda + PDF): la sosta si chiama «Sosta anno {anno-1}/{anno}» (es. 2025/2026); proforma resta «Sosta annualità …». Totale della lista: «TOTALE (IVA inclusa)» nel PDF e «TOTALE ANNUALE (IVA inclusa)» a schermo.
- 2026-11-26: Cursore «Più chiaro / Più scuro» per timbro e firma: dopo la foto compare un'anteprima grande su fondo a scacchi, il cursore (0-100) cambia soglia e tono dell'inchiostro in tempo reale, poi «Salva» o «Annulla». Verificato a 390px: l'anteprima cambia e viene salvata l'ultima versione (salvataggio simulato nel test, timbro reale non toccato).

- 2026-11-26: secondo documento «Segnalazione non conformità» (stesso componente con `tipo="non_conformita"`, testo dell'utente in `SEGNALAZIONE_DEFAULT`, impostazione `segnalazione_non_conformita`): lettera con luogo/data, destinatario, oggetto, dati motore, testo e firma del cantiere, senza firma del cliente. Endpoint `/api/suzuki/liberatoria/testo?tipo=` e `/pdf` con `tipo`. Verificato PDF 1 pagina e UI a 390px.



- 2026-12-16: Eliminata la riga automatica «Altri ricambi / adeguamento» dal dettaglio manutenzione motore (PDF, lista unica, proforma). Causa: il dettaglio veniva ricostruito con le tariffe attuali e la differenza col totale salvato diventava una riga inventata. Ora il dettaglio esatto viene salvato con la scheda (`motore_dettaglio_salvato`, anche nei ricalcoli tariffe/anno); se non torna col totale (importo a mano o schede vecchie) si mostra solo «Manutenzione motore» con il totale. Migrazione all avvio: salvato il dettaglio per le schede che tornano.
- 2026-12-16: Avviso «Scheda vecchia» nel dettaglio cliente quando la manutenzione motore mostra solo il totale: tasto «Aggiorna dettaglio» mostra prima l anteprima (motore e totale prima → dopo, con le tariffe attuali) e dopo conferma risalva la scheda (`POST /api/clienti/{id}/aggiorna-dettaglio-motore?conferma=`). Non compare per schede con importi inseriti a mano. Verificato a 390px su copia TEST_.
- 2026-12-16: Nel conteggio (schermo, PDF) le righe di intestazione «Motore — xx HP» e «data · lavoro» non riportano più l importo: le somme compaiono solo sulle righe «Totale ...». Verificato su PDF.

## 2026-12-18 — Sync PC → online: orologio sfasato
- Causa (riprodotta con 2 istanze, PC 1 ora indietro): «vince l ultima modifica» confrontava le ore dei due orologi; con il PC indietro le sue modifiche risultavano più vecchie e l online le scartava in silenzio (stato «ok», 0 in attesa). Online → PC funzionava.
- Fix `routers/sync.py`: a ogni giro misura lo scarto con l altra installazione (`_misura_scarto`, server_ts di /changes) e riporta le ore sull orologio giusto in invio, ricezione e file. Coda di invio indipendente dall orologio: flag `inviato` in `_sync_log` (azzerato a ogni modifica in `sync_log._log`), non più `push_ts`. Al primo giro dopo l aggiornamento (`orologio_v2`) reinvia le modifiche degli ultimi 30 giorni, così quelle scartate arrivano.
- SyncCard: avviso se lo scarto supera 1 minuto. Testato: PC sfasato e non, modifiche in entrambi i sensi, conflitti, nuovo cliente, recupero modifiche già scartate.

## 2026-12-18 — Sincronizzazione a specchio server ↔ più postazioni
- Server = centro (senza indirizzo); ogni postazione = indirizzo server + stesso token (uno per tutte). Il server rigira a ogni postazione anche le modifiche delle altre (`_sync_log.nodo` + `seq`; /changes esclude solo ciò che arriva dalla postazione stessa). Codice postazione `_sync_config.nodo`, elenco `_sync_nodi` mostrato in SyncCard sul server.
- Niente esclusioni: ora viaggiano anche cestino (con ripristino per codice), utenti completi, PIN, blocchi accessi, config/chiavi AI, passkey, backup_info. Restano locali solo i registri interni `_sync_*` e i segnaposto env_password_hash/env_pin_hash.
- `_sync_ts` delle modifiche ricevute conserva l ora originale. Al primo avvio della nuova versione ogni postazione si riallinea tutta (`specchio_v3`: snapshot dal server + invio di tutti i propri dati, vince il più recente).
- Testato con 3 installazioni (server, PC1 con orologio -1h, PC2): allineamento iniziale, creazioni/modifiche incrociate, cambio password su PC2 valido ovunque, config AI, eliminazione + cestino + ripristino da altra postazione, nessun doppione.

## 2026-12-19 — Ripristino backup dal server
- Causa probabile: invio unico con limite 30 s (axios) + file grande via internet/tunnel → «Errore durante il ripristino» generico.
- Fix: `lib/ripristino.js` invia il file a pezzi da 4 MB (`POST /api/restore/pezzo`), poi `POST /api/restore/avvia` lavora in background e `GET /api/restore/stato` mostra la fase; errore reale mostrato nel messaggio (Home e Impostazioni).
- Backup: esclusi `_sync_config`/`_sync_nodi` (non sovrascrive token del server); tutti gli archivi file GridFS (anche PDF condivisi) salvati come file e non più come collezioni; file rovinati saltati invece di troncare il backup (prima il JSON usciva illeggibile).
- Testato su copia dei dati: backup valido, ripristino a pezzi completato, token conservato, file non valido → messaggio chiaro.

## 2026-12-19 — Caddy dietro Cloudflare Tunnel
- deploy/Caddyfile: blocchi `http://{$DOMAIN}` e `http://{$APP_DOMAIN}` (solo :80, nessun redirect HTTPS → niente loop 308; HTTPS lo fa Cloudflare). Resto invariato. Validato con caddy validate/adapt e prova locale: nessun 308.

## 2026-12-19 — Sincronizzazione file GridFS (PDF, foto, allegati)
- Problemi: (1) al primo allineamento il PC segnava tutte le sue modifiche come inviate e `_invia_tutto` saltava le collezioni .files → i file del PC non arrivavano mai al server; documenti/file senza `_sync_ts` (precedenti alla sync) mai inviati. (2) `share_pdf` e `pdf_condivisi` non hanno `id` (chiave `token`) → mai sincronizzati. (3) `apply_changes` scriveva sempre per `id`. (4) Trasferimento interrotto poteva lasciare chunk orfani che bloccano il nuovo upload.
- Fix (`routers/sync.py`, `sync_log.py`): CHIAVE share_pdf/pdf_condivisi=token; `_invia_tutto` invia anche i file (confronta con `_mappa_remota` del server, invia mancanti o più recenti; quelli senza data con `solo_se_manca`); `_verifica_file` blocca il completamento se manca anche un file; flag `specchio_v4` forza un riallineamento completo; file con stesso ObjectId, nome, metadati, uploadDate; verifica lunghezza + SHA-256 in ricezione; pulizia chunk orfani del solo file in scrittura; `apply_changes` usa la chiave della collezione.
- Test (DB di prova): 19 file/397 chunk + 5 file/9 chunk + 5 share_pdf PC→server con hash identici; server spento a metà (non segnato completo) e PC spento a metà → ripresa completa, 0 orfani, 0 doppioni; nuovo PDF PC→server e server→PC; eliminazione dal server propagata al PC; test 3 installazioni ripassato.

## 2026-12-19 — Sync robusta per singolo elemento + QR app dipendenti
- Causa «Ultima sync riuscita: mai» su geb-desktop: 2 file share_pdf senza chunk #0 → CorruptGridFile in _invia_file non gestito → intero giro interrotto ogni volta prima di ultimo_ok/specchio_v4.
- sync.py: `_leggi_file` (verifica pezzi, Illeggibile, nessuna modifica), GET /file 422 per file rovinati, PUT /file 422 per impronta diversa, `_applica_una` per documento con `errori` restituiti da /apply, `_rete` 3 tentativi su errori temporanei, registro locale `_sync_problemi` (motivo, direzione, tentativi; non sincronizzato né in backup), `_riprova_ricezioni` + GET /doc, primo allineamento ripreso da dove si era fermato (`snap.fatte`), push con elementi rifiutati lasciati in coda, esito ok/avvisi/incompleto/errore; `ultimo_ok` solo se tutto il trasferibile è allineato (i file rovinati all origine restano segnalati come avvisi). Contatori per giro.
- sync_log.py: update senza documenti toccati non viene più registrato; blocco_accessi.ok scrive solo se serve.
- SyncCard: esito ultimo giro, elenco elementi non sincronizzati con motivo.
- QR dipendenti: GET/PUT /api/dipendenti/indirizzo-app (Impostazioni locali `_impostazioni_locali` > env APP_DIPENDENTI_URL > https://APP_DOMAIN), validazione schema+host; QR solo con URL valido, altrimenti errore. File: routers/dipendenti.py, pages/dipendenti/IndirizzoApp.jsx, DipendentiTab.jsx.
- Test in backend/tests/sync/: completo 24/24, rifiuti 3/3, GridFS + interruzioni ok, 3 postazioni ok. QR letto con zxing: u=http://192.168.1.100:8080.

## 2026-12-19 — Installazione app dipendenti (PWA) Android/iPhone
- Manifest separati: public/manifest-lavori.json (lavori.gebnautica.it, start/scope "/") e public/manifest-app-dipendente.json (percorso /app-dipendente). Il gestionale mantiene il suo manifest.json invariato.
- Icone PNG in public/app-icons (192, 512, maskable 192/512, apple-touch 180/167/152) generate da icon.svg.
- src/lib/pwaApp.js: imposta manifest/icone/meta iOS solo nelle pagine dell app, cattura beforeinstallprompt subito all avvio, registra sw.js con scope dell app (rimuove vecchia registrazione su "/" del gestionale).
- public/sw.js v4: rete prima, cache della pagina di partenza per apertura offline, API mai in cache.
- InstallaApp.jsx: pulsante «Installa sul telefono» (prompt nativo Android, istruzioni Condividi → Aggiungi alla schermata Home su iPhone, avviso se non Safari) su accesso e home dipendente.
- Test Chrome (CDP): nessun errore di installabilità, SW attivo, dominio lavori simulato ok, prompt nativo richiamato; iPhone simulato: istruzioni corrette.

## 2026-12-19 — iPhone: app dalla Home già collegata
- pwaApp.js: cookie geb_collega_app (Secure, SameSite=Strict, path dell app, 7 giorni) con chiave/indirizzo/nome scritto solo su iPhone in Safari quando il dipendente è collegato; alla prima apertura in modalità Home (standalone) LoginKey lo legge, lo cancella e usa la normale funzione Entra (verifica /me). Cancellato a ogni uscita o chiave non valida. iOS 17.2+ copia i cookie nell app della Home; iOS precedenti: chiave da inserire una volta. Android non usa il cookie.
- Test simulati: Safari→Home entra senza chiave, cookie consumato, riapertura collegata, chiave falsa respinta, uscita cancella cookie, Android invariato.

## 2026-12-20 — Componi ordine: parte vuoto
- ComponiOrdineDialog: niente articoli sotto scorta inseriti in automatico; scelto un fornitore compare il tasto «Sotto scorta di <fornitore> (N)» con elenco a spunta, «Spunta tutti», «Aggiungi selezionati» (quantità suggerita come prima). Sotto scorta = giacenza <= scorta minima con minima > 0.
- Articoli a giacenza 0 nei lavori: nessun blocco trovato nel codice (LavoriSection avvisa e va in negativo, backend non blocca) → chiesto all utente in quale schermata succede.
- 2026-12-20: «Sotto scorta» ora include anche gli articoli a giacenza 0 o negativa senza scorta minima (prima esclusi: per osculati contava sempre 0).
- 2026-12-20: PDF ordine (componi-pdf e ordine-fornitore.pdf): tabella solo Codice, Articolo, Q.tà richiesta (con unità); tolte Giacenza e Scorta minima.

## 2026-12-21 — Passkey Android «Attivazione non riuscita»
- Causa: register/options escludeva TUTTE le passkey dell account; dopo reinstallazione/apertura da icona il device_id cambia ma la passkey resta nel telefono → Android dopo la verifica rifiuta con InvalidStateError (ERROR_AUTHENTICATOR_PREVIOUSLY_REGISTERED), /register/complete mai chiamato.
- Fix webauthn_lock.py: register/options accetta {device_id} ed esclude solo le passkey di quel dispositivo (senza device_id comportamento invariato); nuovo POST /diagnostica (gestionale e /api/mobile) che scrive nel log nome/codice/messaggio/rp_id/origin (niente DB).
- passkey.js: descriviErrore() (spiegazione + nome + codice SimpleWebAuthn + messaggio), segnalazione al server per registrazione e sblocco; AppLock mostra l errore reale.
- Verificato con autenticatore virtuale Chrome (CDP): vecchie opzioni → InvalidStateError riprodotto; nuove → register/complete e app aperta; errore UV mostrato e registrato nel log.

## 2026-12-21 — Annualità non saldate riportate nel nuovo anno
- sospesi.py: anni_in_sospeso (catena cliente_prec_id, altrimenti stesso cognome+nome con una sola scheda per anno), con_sospesi (aggiunge _sospesi al doc), applica_saldo (pagare l anno salda i sospesi con saldato_con; togliere il pagamento li riapre).
- pdf_builders.conteggio_cliente: sezione «Annualità AAAA in sospeso» con dettaglio di quell anno, nel totale; righe sosta con anno_rif; righe lavori con flag lavoro. Usato da conteggio a schermo, PDF preventivo/contratto, export ZIP, proforma FIC (Sosta annualità dell anno giusto).
- anni.apri: nuovo anno con pagato False, data_pagamento None, cliente_prec_id (prima copiava lo stato di pagamento dell anno precedente).
- models.Cliente: cliente_prec_id, saldato_con.
- Verificato su schede TEST 2030/2031 (poi eliminate): totale con sospeso, pagamento a cascata e annullamento, saldo separato del 2030 rimuove il sospeso, PDF e righe FIC.
- 2026-12-21: Manuale PDF aggiornato a versione 2026.12 (conteggio unico, sospesi, tariffe alaggio/varo/fermo/smaltimento, ordine fornitori, app dipendenti lavori.gebnautica.it + installazione + QR, Art. 68, scanner, registro Suzuki, FIC netti/anagrafica, sync server↔postazioni, backup a pezzi, cestino).

## 2026-12-21 — APP_DOMAIN=:8080 nel frontend (correzione strutturale updater)
- Causa: l'updater lanciava `docker compose up` con `env={**os.environ}`. Il suo ambiente era rimasto congelato a un vecchio `.env` (APP_DOMAIN=:8080) e non veniva mai ricreato, perché SERVICES contiene solo backend e frontend. Le variabili dell'ambiente vincono su `.env` → Caddy creava un sito su `:8080` e lavori.gebnautica.it restava vuoto.
- Correzione (`deploy/updater/updater.py`): tutti i comandi docker usano un ambiente pulito (`_env_compose`) e `--env-file .env`. Dopo il rebuild parte `_verifica_domini()` (printenv nel frontend, config Caddy :2019, HTTP con Host) e l'aggiornamento va in errore se fallisce. Endpoint updater `/verifica` + proxy `GET /api/aggiornamenti/verifica`. L'updater si ricrea da solo tramite un container helper. Aggiunto lo script `deploy/verifica-domini.sh`.
- Test: `python3 deploy/updater/test_updater.py` 9/9. `caddy adapt` reale con APP_DOMAIN giusto/sbagliato conferma host e :8080.
- Da fare una volta sul server: `docker compose --env-file .env up -d --build --force-recreate updater frontend`.


## 2026-12-21 — Updater in esecuzione diverso dal repository (sostituzione verificata)
- Causa: `SERVICES` conteneva solo backend e frontend, quindi l'immagine dell'updater non veniva mai ricostruita. Il vecchio `_aggiorna_updater` (docker run -d, check=False, dopo "done") non c'era nel container e comunque ignorava gli errori. Il servizio updater aveva `env_file: .env` → APP_DOMAIN vecchio congelato.
- Correzione: compose updater senza env_file (solo le variabili necessarie). `_rebuild` = build di backend, frontend e updater, poi `up --force-recreate` di backend e frontend, poi controlli. `_aggiorna_updater` = `docker compose run` di un container di servizio che scrive l'esito su `backups/updater-helper.exit`: se il vecchio processo sopravvive o il codice è ≠0 → errore. Stato persistito in `backups/updater-run.json`. All'avvio `_riprendi`/`_completa_handoff`: sha256 di /srv/updater.py uguale a quello del repo, poi `verifica_compose` (config json, build arg, env dell'updater) e i controlli su domini/Caddy/HTTP → done oppure error con causa.
- Script: `deploy/ripara-updater.sh` (una tantum, env -i), `deploy/verifica-domini.sh` (anche hash dell'updater). Test 25/25 con docker simulato. Docker reale non disponibile nel preview.

## 2026-12-22 — Modulo art. 68 (SCIA): file caricato e precompilazione
- Il PDF caricato "Modulo EX ART 68.pdf" è identico a `backend/assets/art68_modello.pdf` (sha256 6350773f…): nessuna sostituzione necessaria.
- Precompilazione: «Nuova comunicazione» prende i dati dell'ultima e completa i campi vuoti con la scheda del cantiere (email, telefono, P.IVA, sede).
- Bug corretto nel PDF appiattito: i radio «titolare/legale rappresentante» e «inizio/rinnovo» uscivano entrambi pieni o vuoti (pypdf riusa lo stesso nome XObject per i widget dello stesso campo). Ora caselle e radio vengono appiattiti a mano con un nome univoco. Verificato con il PDF renderizzato.
- Scritte adattate alla casella: nei campi su una riga il corpo del testo scende da 9 pt (minimo 4,5) finché la scritta entra nella larghezza (via/piazza, codice fiscale, P.IVA, provincia…), sia nel PDF da archivio sia in quello modificabile. Nelle caselle P.IVA/CF e codice fiscale la scritta può anche crescere fino a 11,5 pt per riempire lo spazio.


## 2026-12-23 — Stima dei costi PDF (lavorazioni esterne) non aggiornata
- Nel preview non si riproduce: dopo la modifica di un lavoro (PUT /lavori) il PDF `/api/esterni/{id}/conto.pdf` riporta subito i nuovi valori (verificato con il cliente TEST_Stima, poi eliminato). Causa probabile sul server: URL che finiscono in `.pdf`, senza Cache-Control, messi in cache da Cloudflare/browser.
- Correzione: middleware `_no_cache_api` in server.py (`Cache-Control: no-store` su tutte le risposte /api non immagine, se non già impostato) e `_ts=<ora>` aggiunto in `openBlob` (pages/ddt/common.jsx) a ogni GET di PDF.



## 2026-12-23 — Falso errore della verifica Caddy nell'updater
- Causa: `wget http://localhost:2019/config/` con risposta Connection refused (API momentaneamente non disponibile) → output vuoto → la regex non trovava host → «siti assenti».
- Correzione (`updater.py`): `caddy_config()` riprova a intervalli crescenti (1, 2, 4, 8, poi 15 s) fino a 90 s, con timeout di 10 s per tentativo, e distingue `ok` / `non_disponibile` / `json_non_valido`. `caddy_host()` legge il JSON in modo strutturato (server, listen, route e subroute). Se l'API non risponde i siti non vengono dati per assenti: se entrambi i domini rispondono HTTP 200 con l'app c'è solo un **avviso**, altrimenti un errore. Restano i controlli su .env, risoluzione di compose, frontend, host realmente mancanti e :8080. Errori di verifica di tipo `VerificaFallita` (`errore_tipo=verifica`). `GET /verifica` superato chiude un vecchio errore di verifica in updater-run.json (anche nel formato del 23/12), mai errori di build, git o backup.
- `verifica-domini.sh`: stessi tentativi fino a 90 s e parsing JSON con python3. Test con docker finto: ok, lento, giù, json, host mancante.

## 2026-12-24 — Pulsante «Verifica ora domini e updater» (Impostazioni › Aggiornamenti)
- La card mostrava ancora il vecchio errore «Caddy non ha configurato… siti attivi: nessuno» (aggiornamento a 8464343, 24/12). Nuovo componente `VerificaDominiButton.jsx` che chiama `GET /api/aggiornamenti/verifica` e mostra l'esito (verde), i problemi (rosso) e gli avvisi (giallo). Se l'updater risponde 404 (versione vecchia) indica di lanciare `bash ripara-updater.sh`. Se la verifica passa, l'updater chiude l'errore di verifica e la card si ricarica.
- La card mostra anche gli `avvisi` salvati. Nella verifica manuale l'attesa dell'API Caddy è di 60 s (sotto il limite di 100 s di Cloudflare); timeout del proxy backend 150 s.
- Verificato con risposte simulate in Playwright: errore visibile → clic → «Tutto a posto», errore scomparso.

- Test: `python3 deploy/updater/test_updater.py` 42/42.

## 2026-12-24 — L'updater sul server non si sostituiva mai (blocco circolare)
- Sintomo: a 8e1a980 l'updater in esecuzione (sha ae21521f…) era diverso dal repository (1284a19f…), con l'errore «siti attivi: nessuno». Causa: `_rebuild()` eseguiva `_verifica_domini()` PRIMA di `_aggiorna_updater()`. La verifica del vecchio codice falliva (falso errore Caddy), quindi la sostituzione non partiva mai e la correzione non poteva arrivare. Causa probabile del Connection refused: `wget localhost:2019` nel container alpine risolve a ::1, mentre l'admin di Caddy ascolta su 127.0.0.1.
- Correzione: la verifica è stata tolta da `_rebuild`, la fa solo il nuovo updater in `_completa_handoff`. `CADDY_API` prova prima 127.0.0.1:2019 e poi localhost, a tentativi alternati (anche in verifica-domini.sh). Test 45/45.
- Sul server serve UNA volta `bash ripara-updater.sh` (il codice vecchio in esecuzione non può correggersi da solo).



## 2026-12-24 — Segnalazioni di sincronizzazione obsolete + svuotamento selettivo del cestino
- Cause: (1) `_invia_file` con file sparito tornava "ok" senza chiudere la segnalazione; (2) `_invia_modifiche` non chiudeva mai le segnalazioni dei file, nemmeno dopo una cancellazione accettata; (3) `_applica_una` con elemento già assente non chiudeva nulla; (4) segnalazioni storiche di elementi ormai inesistenti restavano per sempre; (5) BUG DATI: un documento/file cancellato in locale con una ricezione aperta veniva riscaricato da `_riprova_ricezioni` prima del push → rinasceva e la cancellazione in coda andava persa (dimostrato: test 5b/5c falliscono sul codice precedente).
- Correzioni sync.py: `_risolti()` (chiude invio+ricezione del solo elemento), `_eliminato_dopo()` (una cancellazione registrata qui con ts ≥ versione in arrivo vince: ultima modifica vince, applicata anche alle cancellazioni), `_pulisci_problemi()` all'inizio e alla fine di ogni giro (solo segnalazioni di INVIO di elementi che qui non esistono più), `store_file` chiude gli avvisi quando il file arriva integro (riparato). Esito "incompleto" calcolato sui problemi ancora aperti a fine giro; `/sync/stato` → `riepilogo {errori, danneggiati, in_attesa}` mostrato in SyncCard.
- Cestino: `POST /api/cestino/elimina {batch:[...]}` (elimina definitivamente le voci scelte, registrato → si propaga) + CestinoCard con caselle di selezione, «Seleziona tutti», «Elimina definitivamente (N)» con ConfirmDialog.
- Test: nuovo `tests/sync/test_pulizia_problemi.py` 33/33; `test_sync_completo.py` 24/24; `test_sync_rifiuti.py` 3/3; `test_tre_postazioni.sh` OK. Suite pytest `tests/` su DB isolato: nessuna nuova failure rispetto al codice precedente (≈176 failure preesistenti per login/dati di test non aggiornati).

## 2026-12-24 — Aggiornamento del PC fallito per il registro yarn momentaneamente giù
- Errore reale (sul PC locale, `deploy/pc/ricostruisci.sh`): `error Received malformed response from registry for "@typescript-eslint/eslint-plugin". The registry may be down.`, nascosto tra centinaia di avvisi di yarn e pip.
- `ricostruisci.sh`: `riprova()` (4 tentativi, pause di 15, 30 e 60 s) per pip e yarn install; yarn install saltato se package.json e yarn.lock sono invariati dall'ultima installazione riuscita (impronta in `node_modules/.geb-dipendenze`); `--frozen-lockfile` solo se esiste yarn.lock; pip `--disable-pip-version-check`.
- `updater.py` `_sintesi()`: nel messaggio d'errore solo le righe di errore vere (al massimo 5); il log completo resta nel file di log. Test 47/47.

## 2026-12-24 — PC: messaggio d'errore incompleto e updater mai riavviato
- Il messaggio mostrava solo la nota di pip: `_run` usava stderr se non vuoto e scartava stdout, dove c'era l'errore vero. Ora `_sintesi(stdout + stderr)`.
- Sul PC (LOCALE) il servizio updater non veniva mai riavviato: girava sempre il codice vecchio. Ora `CODICE_AVVIO` è l'impronta presa all'avvio; `_aggiorna_updater` in LOCALE, se il file su disco è cambiato, chiude l'aggiornamento e fa `os._exit(0)` dopo 3 s (systemd lo riavvia con Restart=always). `ricostruisci.sh` programma anche `systemd-run --on-active=15 systemctl restart gebnautica-updater.service`. `/verifica` in LOCALE controlla l'updater e restituisce una `nota`, mostrata nell'interfaccia.
- Corretta anche una f-string non valida in Python 3.11 (il PC usa 3.11). Test 51/51.

## 2026-12-24 — PC: aggiornamento fermato con il solo «[notice]» di pip
- L'updater interrompe già solo per codice di uscita ≠ 0. Sul PC lo script usciva con errore senza scrivere la causa, e il vecchio updater mostrava solo stderr, cioè il notice. Causa probabile: con `set -euo pipefail`, `IMPRONTA=$(cat package.json yarn.lock | sha256sum)` fallisce se yarn.lock manca (nel repository non c'è) e lo script termina in silenzio.
- `ricostruisci.sh`: `trap ERR` che scrive «ERRORE: fase «…»: comando «…» terminato con codice N»; impronta tollerante a yarn.lock assente; `PIP_DISABLE_PIP_VERSION_CHECK=1`; controlli che build/index.html sia stato rigenerato e che i servizi siano `systemctl is-active` dopo il riavvio; errore se il riavvio programmato dell'updater non riesce; `YARN` e `RIPROVA_PAUSA` sovrascrivibili (servono ai test).
- `updater.py`: `_run` registra sempre il comando, il codice di uscita e l'output completo; il messaggio d'errore contiene «codice N» e `_sintesi` non usa mai gli avvisi ([notice], warning…).
- Test con Python 3.11: 62/62, compresi pip con notice, errore pip reale, warning su stderr con uscita 0, yarn.lock assente, compilazione fallita e build non rigenerata.


## 2026-12-24 — File GridFS danneggiati: verifica reale ed eliminazione esplicita
- Prova reale sul PC (24/12, 12:46): dati allineati; restano 2 file share_pdf davvero danneggiati (6b056936aec52f39d4ef61dc e …61db, manca il blocco 0 su 1). L'avviso è corretto: i file esistono ancora.
- `_pulisci_problemi`: per i file che esistono ancora, l'avviso di invio resta solo se `_leggi_file` li trova davvero danneggiati; se sono tornati integri, l'avviso si chiude e l'invio torna in coda. Nuovo `POST /api/sync/problemi/elimina-file {coll, doc_id}`: su richiesta esplicita elimina solo un file segnalato come danneggiato (400 se non è segnalato, 409 se qui è integro: non lo tocca e chiude l'avviso). La cancellazione viene registrata (op delete, ts ora) e quindi propagata con la regola `_sync_ts`. Pulsante «Elimina file» in SyncCard, con ConfirmDialog.
- `sync_once(attendi=True)` per «Sincronizza ora»: aspetta un eventuale giro automatico in corso (`asyncio.Lock`) e poi ne esegue uno nuovo. Prima tornava subito con lo stato «in corso», da cui il test di conflitto instabile.
- Test: `test_pulizia_problemi.py` 48/48 (aggiunti: file sostituito, eliminato durante il giro, segnalazioni obsolete in entrambe le direzioni, riparato sul posto, eliminazione esplicita sul PC e sul server, nessuna perdita); `test_sync_completo` 24/24 (due volte); `test_sync_rifiuti` 3/3; `test_tre_postazioni` OK; updater 62/62.
- Lezione: `test_tre_postazioni.sh` lascia processi `/tmp/skew_run.py 8002` in ascolto; prima dei test fare `pkill -f skew_run.py` e non lanciare in parallelo test sulle stesse porte.




