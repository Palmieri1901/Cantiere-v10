"""Manuale d'uso del Gestionale GEBnautica: contenuti + generazione PDF. Aggiornare VERSIONE e le sezioni ad ogni nuova funzione."""
import io
import os
import subprocess
from datetime import date

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

VERSIONE = "2026.12"
DATA_VERSIONE = "21/12/2026"

# Ogni sezione: (titolo, [paragrafo | ("-", voce) | ("!", nota) | ("#", sottotitolo) | ("1", passo numerato)])
SEZIONI = [
    ("1. Primi passi", [
        "Il Gestionale GEBnautica funziona nel browser da computer, tablet e telefono. L'indirizzo è quello del cantiere (es. https://gestionale.tuodominio.it). Su telefono conviene aggiungerlo alla schermata Home: Chrome → menu ⋮ → Aggiungi a schermata Home; Safari → Condividi → Aggiungi a Home.",
        ("#", "Accesso"),
        ("1", "Apri l'indirizzo del gestionale: compare la pagina di accesso con il solo campo Password."),
        ("1", "Inserisci la password del cantiere (minimo 5 caratteri) e premi Entra. Da PC la password viene richiesta a ogni apertura del browser; da telefono l'accesso resta memorizzato ma a ogni apertura viene richiesto lo sblocco biometrico (impronta, volto o codice del telefono), attivato al primo accesso. I telefoni registrati si gestiscono in Impostazioni → Sblocco biometrico."),
        ("1", "Password dimenticata: dalla pagina di accesso premi «Password dimenticata» e scegli uno dei tre modi: PIN di recupero, Codice via email (inviato all'email amministratore) oppure Impronta digitale (registrata in Impostazioni); si imposta una nuova password e si entra subito."),
        ("!", "Sicurezza: dopo 20 password o PIN sbagliati l'accesso con quel metodo si blocca per 1 ora (dagli ultimi 10 tentativi il messaggio mostra quanti ne restano) e parte una email di ALLERTA all'email amministratore. Per sbloccare subito usa «Password dimenticata» → Codice via email oppure Impronta digitale."),
        ("#", "Struttura delle schermate"),
        ("-", "Home: riquadri dei moduli con i numeri chiave (clienti dell'anno, articoli, lavori da approvare, clienti esterni, preventivi, modelli, valutazioni usato). Premendo un riquadro si apre il modulo."),
        ("!", "Prima di cancellare qualunque cosa (clienti, articoli, preventivi, valutazioni, documenti) il programma chiede sempre conferma. Subito dopo compare il tasto «Annulla» per tornare indietro; le voci eliminate restano comunque in Impostazioni → Cestino – eliminazioni recenti, da dove si ripristinano (eliminando un cliente esterno si eliminano anche i suoi preventivi, ripristinabili insieme)."),
        ("-", "Menu laterale (computer) / barra inferiore scorrevole (telefono): Home, Rimessaggio, Anagrafica, Magazzino, Lavori dal cantiere, Lavorazioni esterne, Assistente officina, Tubolari, Suzuki, Gommoni, DDT, Calendario, Report, Impostazioni."),
        ("-", "Anno di lavoro: selettore in alto a sinistra. Clienti, posti barca, conti e statistiche si riferiscono sempre all'anno scelto. Da Impostazioni rimessaggio si crea un nuovo anno copiando i clienti da quello precedente."),
        ("-", "Assistente vocale GEB: pulsante rotondo con microfono. Si trascina dove non dà fastidio. Si attiva dicendo \"GEB\" oppure premendolo; risponde a voce e chiede sempre conferma prima di modificare dati."),
        ("!", "Se dopo un aggiornamento qualcosa non compare, chiudi completamente il browser o l'app installata e riaprila."),
    ]),
    ("2. Rimessaggio: clienti e barche", [
        "Elenco dei clienti in rimessaggio per l'anno selezionato. Ogni scheda mostra nominativo, posto, tipo barca, lunghezza, totale del conto e stato pagamento. In alto: ricerca per nome, filtro tipo sosta, filtro pagamento.",
        ("#", "Inserire un nuovo cliente"),
        ("1", "Premi Nuovo cliente (oppure Da anagrafica per riprendere un contatto già salvato)."),
        ("1", "Scegli Privato o Azienda. Per l'azienda compila ragione sociale, P.IVA, codice SDI e PEC: compariranno nell'intestazione di preventivi, contratti e fatture."),
        ("1", "Compila nome e cognome (le iniziali diventano maiuscole da sole), telefono, email, indirizzo."),
        ("1", "Barca: tipo (gommone, barca, …), lunghezza e larghezza in metri, motore, targa/matricola. I costi si calcolano dalle Tariffe in base a queste misure."),
        ("1", "Tipo sosta: Coperto, Su piazzale, Piazzale temporaneo, Fuori sede. Per il fuori sede indica luogo e prezzo di Ritiro e di Consegna: entrano nel totale e nei PDF."),
        ("1", "Servizi: spunta copertura (a mq), alaggio e varo (destinazione Marina di Campo, Marciana Marina oppure Altra destinazione con importo a mano), antivegetativa, lavaggio inizio/fine stagione, Fermo e lavaggio motore (invernaggio: tariffa fuoribordo o entrobordo, raddoppiata con due motori), manutenzione motore, Smaltimento rifiuti (attivo su tutti, si può togliere), maggiorazione scafo sporco. Ogni importo è modificabile a mano."),
        ("1", "Salva. Il programma chiede se aggiungere il contatto anche all'Anagrafica generale."),
        ("#", "Icone sulla scheda cliente (da sinistra)"),
        ("-", "Spunta verde / X rossa: segna Pagato o Non pagato."),
        ("-", "Occhio: dettaglio completo del cliente con il conteggio in un'unica lista: voci del rimessaggio (Sosta anno 2025/2026 ecc.), manutenzione motore voce per voce (olio, filtri, candele, anodi…), lavori eseguiti in ordine di data; le righe di intestazione non hanno importo, i totali sono solo accanto a Totale rimessaggio, Totale manutenzione motore, Totale lavori eseguiti e al TOTALE (IVA inclusa). Da qui anche PDF e Invia a fatturazione."),
        ("-", "Se compare l'avviso giallo «dettaglio motore non disponibile» (schede vecchie con solo il totale), premi Aggiorna dettaglio: vedi prima come cambia l'importo con le tariffe attuali, poi Salva."),
        ("-", "Stima dei costi (ex \"Conto\"): PDF con titolo e data in marrone, solo il nome della barca, totale con dicitura IVA inclusa (senza somma delle ore) e in alto a destra le coordinate bancarie per il bonifico, lette da Impostazioni → Dati bancari."),
        ("-", "Foglio: Preventivo PDF (anteprima, stampa, condivisione)."),
        ("-", "Foglio con firma (colorato): Preventivo + Contratto in un unico PDF, con il testo del contratto impostato in Contratti."),
        ("-", "Nota adesiva: memo sul cliente (es. \"portare batteria\"); visibile anche in Calendario e nell'app dipendenti. Diventa gialla quando c'è un memo."),
        ("-", "Matita: modifica. Frecce che si uniscono: unisci con un altro cliente doppio (anche con un cliente delle Lavorazioni esterne). Cestino: elimina."),
        ("#", "Lavori extra e lavori dal cantiere"),
        "Nella modifica del cliente, sezione Lavori extra, si aggiungono i lavori con data, descrizione, ore e articoli scelti da tutto il Magazzino o voci «Dal listino» (con prezzo già compilato); gli articoli a giacenza 0 si possono inserire comunque (il magazzino va in negativo). I lavori registrati dai dipendenti e approvati compaiono nello stesso elenco con righe separate: dettaglio lavoro, manodopera (ore × tariffa), articoli con quantità e unità.",
        ("#", "Annualità non saldate"),
        "Se un cliente non ha saldato un anno precedente (non segnato Pagato), nel conteggio del nuovo anno compare in arancione la sezione «Annualità 2026 in sospeso» con tutto il dettaglio di quell'anno: entra nel totale da pagare, nel PDF e nella proforma. Segnare Pagato il nuovo anno salda anche le annualità in sospeso (togliere il pagamento le riapre); se l'anno vecchio viene saldato a parte, il sospeso sparisce da solo. Con più anni non saldati compare una sezione per ciascuno.",
        ("!", "Eliminare un cliente dal Rimessaggio NON elimina il contatto dall'Anagrafica generale. Unire due clienti sposta lavori e storico sul cliente che resta."),
    ]),
    ("3. Posti barca, Tariffe, Impostazioni rimessaggio", [
        ("#", "Posti barca"),
        "Elenco dei posti numerati per anno con il cliente assegnato. Da qui si assegna, libera o sposta un cliente. I posti liberi sono evidenziati.",
        ("#", "Tariffe"),
        ("-", "Scaglioni per lunghezza (fino a X metri → prezzo) per sosta, movimentazione, taccaggio. Alaggio e varo hanno due sezioni con le stesse voci: Marina di Campo e Marciana Marina. La larghezza proposta per scaglione serve al calcolo dei mq."),
        ("-", "Voci fisse: Fermo e lavaggio motore (invernaggio) con prezzo fuoribordo ed entrobordo; Smaltimento rifiuti (cifra fissa per barca). Si possono aggiungere voci nuove nei settori esistenti (sosta, lavaggi stagionali, ricambi…) e creare settori nuovi: le voci nuove compaiono anche nella scelta rapida dei lavori con il prezzo già compilato."),
        ("-", "Salvando le Tariffe il programma chiede conferma prima di ricalcolare tutti i clienti dell'anno."),
        ("-", "Listino voci: ogni voce ha nome, prezzo e unità di misura: forfait, €/m, €/mq, €/lt, €/kg, €/ora, €/giorno, €/pezzo, €/km, movimento. Le voci al mq chiedono lunghezza × larghezza; quelle al metro chiedono la lunghezza; le altre la quantità."),
        ("-", "Il listino alimenta il selettore Listino in: lavorazioni extra, lavori dei dipendenti, preventivi esterni, app dipendenti."),
        ("-", "Listino prezzi PDF: stampa del listino da consegnare al cliente."),
        ("#", "Impostazioni rimessaggio"),
        "Tariffa oraria manodopera, testi predefiniti di preventivo, maggiorazioni, creazione nuovo anno (copia clienti dall'anno precedente: nel nuovo anno ogni scheda riparte da Non pagato e resta collegata a quella dell'anno prima, così le annualità non saldate vengono riportate), tipologie del calendario.",
    ]),
    ("4. Anagrafica generale", [
        "Archivio unico dei contatti (privati e aziende), indipendente da Rimessaggio ed Esterni: resta anche se il cliente viene cancellato dagli altri moduli.",
        ("-", "Si alimenta: (a) confermando la richiesta quando si crea un nuovo cliente in Rimessaggio o Esterni; (b) con il tasto Importa da Rimessaggio/Esterni per i contatti già esistenti; (c) a mano con Nuovo contatto."),
        ("-", "Dati: tipo (privato/azienda), nome, ragione sociale, P.IVA, codice fiscale, SDI, PEC, indirizzo, telefono, email, note."),
        ("-", "Da anagrafica: nelle pagine Rimessaggio ed Esterni precompila il nuovo cliente scegliendo un contatto dall'elenco con ricerca."),
    ]),
    ("5. Magazzino", [
        "Articoli con codice, codice a barre EAN, descrizione, fornitore, giacenza, prezzo di acquisto e di vendita (entrambi indicati + IVA), unità di misura. Ricerca per nome, codice o fornitore; elenco ordinabile per nome articolo o per codice.",
        ("#", "Ricarico e IVA"),
        ("-", "Per ogni fornitore (e per singolo articolo) si impostano due valori: Ricarico fornitore % e IVA %. Il programma mostra anche il Ricarico totale risultante."),
        ("-", "Prezzo di vendita al pubblico = prezzo di acquisto netto + ricarico fornitore + IVA. Esempio: acquisto 10 €, ricarico 50%, IVA 22% → 15 € + IVA = 18,30 €."),
        ("-", "Quando un articolo viene richiamato dal magazzino (lavori, stime, preventivi esterni) viene sempre preso il prezzo IVA inclusa; nei preventivi esterni la voce \"+ IVA\" usa l'aliquota del fornitore. I listini PDF riportano il prezzo finale calcolato."),
        ("#", "Operazioni"),
        ("1", "Nuovo articolo: compila i campi o premi Scansiona per leggere il codice a barre con la fotocamera del telefono."),
        ("1", "Carico: aumenta la giacenza (arrivo merce) indicando quantità e fornitore."),
        ("1", "Scarico: diminuisce la giacenza; si può collegare a un cliente o a un lavoro, così l'articolo compare nel conto e nel PDF con quantità e unità."),
        ("1", "Scanner rapido: dalla pagina Magazzino premi l'icona fotocamera, inquadra il codice: se esiste apre l'articolo, altrimenti propone di crearlo."),
        ("-", "Listino PDF: stampa dell'elenco articoli con prezzi di vendita."),
        ("-", "Sotto scorta: gli articoli con giacenza bassa sono evidenziati."),
        ("#", "Ordine ai fornitori"),
        ("1", "Magazzino → Componi ordine: l'ordine si apre sempre vuoto."),
        ("1", "Scegli il fornitore: compare il tasto «Sotto scorta di … (N)» con i suoi articoli a giacenza 0 o sotto la scorta minima. Spunta quelli da ordinare (o «Spunta tutti») e premi «Aggiungi selezionati»: entrano con la quantità consigliata, modificabile. Si possono aggiungere anche altri articoli."),
        ("1", "Scarica PDF: per ogni fornitore solo codice, articolo e quantità richiesta."),
    ]),
    ("6. Lavori dal cantiere (approvazione)", [
        "I lavori registrati dai dipendenti dall'app arrivano qui in attesa di approvazione. Il numero di lavori da approvare compare in Home.",
        ("1", "Apri il lavoro: dipendente, data, cliente indicato, descrizione, ore, articoli usati, voci di listino, foto/note."),
        ("1", "Correggi se serve: cambia il cliente (Rimessaggio o Esterno, con ricerca), accorpa a un conto esistente, modifica le ore, aggiungi/rimuovi articoli dal magazzino o voci dal Listino completo."),
        ("1", "Approva: il lavoro entra nello storico del cliente e nel conto dell'anno; gli articoli vengono scaricati dal magazzino. Rifiuta per eliminarlo."),
        ("-", "Se il cliente indicato non esiste viene creato tra i clienti esterni (con conferma)."),
    ]),
    ("7. App dipendenti", [
        "Indirizzo: https://lavori.gebnautica.it (oppure /app-dipendente sull'indirizzo del gestionale). Ogni dipendente accede con la propria chiave personale, creata dal titolare nella pagina Dipendenti.",
        ("#", "Installare l'app sul telefono"),
        ("-", "Android (Chrome): premi «Installa sul telefono» e conferma: l'icona GEB Lavori compare tra le app e l'app si apre già collegata."),
        ("-", "iPhone (Safari): premi «Installa sul telefono» e segui i passaggi Condividi → Aggiungi alla schermata Home → Aggiungi. Conviene entrare prima con la chiave in Safari: da iOS 17.2 l'icona si apre già collegata (con iOS più vecchi la chiave va inserita una volta)."),
        ("#", "Creare un dipendente e la sua chiave"),
        ("1", "Gestionale → Dipendenti → Nuovo dipendente: nome e, se vuoi, tariffa oraria."),
        ("1", "Premi Genera chiave: compare la chiave con il QR da far scansionare all'app (si può rigenerare in qualsiasi momento; la vecchia smette di funzionare). Il QR contiene l'indirizzo dell'app indicato nella stessa pagina (es. https://lavori.gebnautica.it oppure http://192.168.1.100:8080): se manca o non è completo compare un avviso e il QR non viene creato."),
        ("1", "Il dipendente apre l'app, scansiona il QR o scrive la chiave e resta collegato; a ogni apertura l'app chiede impronta/volto (attivato al primo accesso). Se l'attivazione non riesce compare il motivo preciso (es. passkey già presente, verifica annullata)."),
        ("-", "Elenco invii Capitaneria: resta salvato sul gestionale, quindi ricompare anche reinstallando l'app."),
        ("#", "Funzioni attivabili per ogni dipendente"),
        "Nella pagina Dipendenti, con il tasto Funzioni app, il titolare sceglie per ciascun dipendente quali sezioni dell'app sono visibili: lavori, listino magazzino, assistente officina, Capitaneria, Quotazione usato, Listino motori Suzuki, Listino gommoni, DDT destinazione, Calendario. Le funzioni disattivate non sono raggiungibili neppure via collegamento diretto.",
        ("!", "I dipendenti non possono mai modificare prezzi: vedono soltanto i listini al pubblico (Suzuki, gommoni, magazzino) in PDF."),
        ("#", "Cosa può fare il dipendente"),
        ("-", "Home con saluto e tasto Aggiungi lavoro."),
        ("-", "Quotazione usato: stessa valutazione AI del gestionale (sezione 11), con PDF e invio WhatsApp; Calendario del cantiere; Foglio DDT destinazione; Listini Suzuki e gommoni in PDF."),
        ("-", "Nuovo lavoro: cliente (ricerca tra rimessaggio ed esterni o nome nuovo), descrizione, ore, articoli dal magazzino (anche con scanner), voci dal Listino con calcolo per unità (mq = lunghezza × larghezza), note."),
        ("-", "I miei lavori: elenco dei lavori inviati con stato (in attesa / approvato)."),
        ("-", "Listino magazzino con ricerca; memo dei clienti; Assistente officina (stesse schede e codici del gestionale)."),
        ("-", "Comunicazione Capitaneria: avviso preventivo di alaggio/varo con autogrù per Marina di Campo o Marciana Marina, precompilato con i dati del cantiere; Salva (il titolare la invia dal gestionale) oppure Salva e invia via email all'ufficio; PDF e stato inviata/da inviare."),
        ("-", "Uscita: l'app chiede conferma prima di chiudere o scollegarsi."),
    ]),
    ("8. Lavorazioni esterne", [
        "Clienti non in rimessaggio: basta il nominativo (privato o azienda). Qui finiscono anche i clienti creati approvando i lavori dei dipendenti.",
        ("-", "Nuovo cliente esterno: scegli Privato/Azienda, scrivi il nominativo, Aggiungi; oppure Da anagrafica."),
        ("-", "Riga cliente: totale lavori, Preventivo (nuovo preventivo), Stima dei costi PDF (per l'anno scelto in alto a destra o per tutti gli anni), Invia a fatturazione, matita (modifica dati fiscali), frecce (unisci), cestino, freccia > (apri lavori e preventivi)."),
        ("-", "Lavori: elenco per anno con righe separate; si aggiungono a mano o arrivano dai dipendenti."),
        ("-", "Preventivi esterni: numerazione automatica, oggetto, righe con descrizione, quantità, unità e prezzo (dal Listino o libere), note; PDF e Invia a fatturazione; eliminazione con conferma."),
    ]),
    ("9. Assistente officina", [
        "Assistente tecnico per la diagnosi. Risponde SOLO in base a: schede tecniche caricate, tabelle codici errore, casi risolti salvati, memo operatore; cita sempre la fonte usata ([Scheda: …], [Caso: …], [Web: …]). Disponibile da Home, dal menu e nell'app dipendenti.",
        ("#", "Schede tecniche"),
        ("1", "Scheda Schede → Carica: scegli uno o più file PDF, DOCX, TXT o immagini, oppure trascina un'intera cartella di manuali."),
        ("1", "Marca e modello vengono ricavati dal nome del file (es. \"Suzuki DF140 manuale.pdf\" → Suzuki / DF140; \"MFS 9.9\" riconosciuto). Si correggono al volo dall'elenco."),
        ("1", "Il testo viene estratto e indicizzato; le schede sono filtrabili per marca/modello."),
        ("#", "Codici errore"),
        "Scheda Codici: tabelle per marca (Suzuki, MFG, …) con codice, descrizione, causa e rimedio. Si importano da file o si inseriscono a mano; nelle risposte i codici trovati sono la fonte principale (es. \"Suzuki C-04\").",
        ("#", "Consultazione e memoria"),
        ("1", "Chat: indica marca/modello (facoltativo), scrivi il problema o il codice e invia."),
        ("1", "Dopo la riparazione premi Salva come caso risolto: descrizione, soluzione, marca/modello. Il caso diventa memoria per le volte successive."),
        ("1", "Memo: appunti rapidi dell'operatore (es. coppie di serraggio ricorrenti) sempre considerati nelle risposte."),
        ("#", "Foto della targhetta / matricola"),
        "Nella chat premi Foto targhetta (fotocamera) o l'icona galleria: fotografa l'etichetta del motore e l'AI legge marca, modello, matricola, anno e potenza. I dati compaiono nella conversazione, il filtro modello si imposta da solo e vengono proposti nel caso risolto (motore e matricola nelle note). Funziona anche dall'app dipendenti.",
        ("#", "Siti di riferimento"),
        "Scheda Impostazioni dell'assistente → Siti di riferimento: scrivi l'indirizzo (es. www.mistermarine.it) e premi Aggiungi e indicizza. Le pagine del sito vengono lette e salvate come schede: l'assistente le sfoglia anche senza ricerca web e le cita come [Sito: nome · pagina] con il link. Con la ricerca web attiva, i siti scelti vengono cercati per primi nell'ordine di priorità (frecce ↑↓). Il tasto con le frecce circolari rilegge il sito per aggiornarlo.",
        ("#", "Ricerca web (facoltativa)"),
        "Scheda Impostazioni dell'assistente → Ricerca web (Tavily): incolla la chiave Tavily e salva. Da quel momento l'interruttore \"Consulta anche il web\" nella chat è attivabile e si può scegliere se tenerlo acceso per impostazione predefinita. Senza chiave l'interruttore resta grigio.",
    ]),
    ("10. Vendita: Tubolari, Fuoribordo Suzuki, Gommoni GEB", [
        ("-", "Tubolari: preventivi di rifacimento tubolari con misure, materiale, accessori; PDF per il cliente; elenco con ricerca."),
        ("-", "Fuoribordo Suzuki: catalogo motori con potenze e prezzi (aggiornabile), preventivo con permuta/accessori e PDF. Registro vendite diviso per anno: motore dal listino, matricola, prezzo di listino, di vendita e costo; report a schermo e in PDF con fatturato totale e ricavo."),
        ("-", "Gommoni GEB: modelli, dotazioni, accessori; preventivo gommone + motore e PDF. Per ogni modello si caricano Omologazione (PDF), Catalogo (PDF) e Real (video): quando si condividono con WhatsApp vengono inviati i file veri, non un collegamento."),
        ("-", "Tutti i preventivi (esterni, Suzuki, gommoni) riportano in alto a destra le coordinate bancarie impostate in Impostazioni → Dati bancari."),
        ("-", "Tutti i listini PDF indicano mese/anno e la nota \"I prezzi sono soggetti a variazioni senza preavviso\"."),
    ]),
    ("11. Valutazioni usato (AI)", [
        "Da Home → Valutazioni usato. Calcola una quotazione di mercato (stile Eurotax) di un motore, di un'imbarcazione o di entrambi insieme usando l'intelligenza artificiale. Disponibile anche nell'app dipendenti se la funzione Quotazione è attiva.",
        ("1", "Motore: numero di motori, tipologia (fuoribordo, entrobordo, entrofuoribordo con piede poppiero), modello, anno, ore di moto, stato generale (ottimo, buono, usurato, pessimo)."),
        ("1", "Imbarcazione: scelta Barca o Gommone, modello, anno, stato; per il gommone anche se i tubolari sono nuovi e di quanti anni."),
        ("1", "Foto (facoltative ma consigliate): dal telefono si scattano con la fotocamera o si scelgono dalla galleria, sia del motore sia dell'imbarcazione. L'AI le analizza (corrosione, usura, danni) e corregge stato e valore."),
        ("1", "Premi Valuta: la valutazione viene elaborata in pochi secondi (stato In corso → Pronta). Il risultato mostra valore minimo, massimo e consigliato con motivazione."),
        ("-", "Report PDF su carta intestata del cantiere, con Condividi su WhatsApp (viene inviato il PDF). Cestino per eliminare una valutazione, con conferma."),
        ("!", "La quotazione è indicativa e va sempre verificata di persona sul mezzo."),
    ]),
    ("12. Documenti, Calendario, Report", [
        ("-", "DDT & Destinazione: documenti di trasporto con mittente, destinatario, colli, causale; numerazione e PDF."),
        ("-", "Contratti: testo del contratto di rimessaggio con segnaposto (nome cliente, barca, anno, importi) che viene stampato insieme al preventivo."),
        ("-", "Documenti di servizio, Capitaneria, Mezzi: moduli dedicati con stampa PDF (dichiarazioni, comunicazioni, elenco mezzi del cantiere). Tra i documenti di servizio: liberatoria per il potenziamento di un fuoribordo (ammessa solo per gare in circuito chiuso o dimostrazioni) e segnalazione di non conformità del motore."),
        ("-", "Capitaneria → Prosecuzione attività Art. 68: modulo SCIA compilabile (campi a scelta come l'originale, data di nascita scritta a mano gg/mm/aaaa), archivio per anno con PDF; il modulo resta precompilato per l'anno dopo. A dicembre arriva il promemoria: va presentato entro fine anno."),
        ("-", "Scanner documenti: foto con il telefono di una o più pagine, bordi trovati da soli (si correggono trascinando i 4 angoli), timbro e firma su fondo trasparente con cursore più chiaro/più scuro; il PDF si scarica o si invia."),
        ("-", "Calendario: vista annuale e mensile. Appuntamenti con tipologia (alaggio, varo, consegna, …) modificabile da Impostazioni rimessaggio; memo dei clienti; dettaglio del giorno con modifica ed eliminazione."),
        ("-", "Report ed Export: incassi per anno, pagati/non pagati, esportazione dati."),
    ]),
    ("13. Fatturazione con Fatture in Cloud", [
        "Il gestionale non emette fatture: le prepara come BOZZE su Fatture in Cloud, dove si controllano e si emettono.",
        ("#", "Collegamento (una sola volta)"),
        ("1", "Su Fatture in Cloud: Impostazioni → Applicazioni e integrazioni → Autenticazione manuale → crea un token con permessi su Clienti, Fatture e Proforma (lettura/scrittura). Copialo."),
        ("1", "Nel gestionale: Impostazioni → Fatturazione · Fatture in Cloud → incolla il token → Verifica e salva. Il token resta solo sul server, non viene mai mostrato."),
        ("1", "Scegli l'azienda (se ne hai più di una). L'aliquota IVA 22% viene rilevata automaticamente."),
        ("1", "Prezzi inviati: sempre netti (IVA esclusa). I conteggi del gestionale sono IVA inclusa: il programma scorpora da solo il 22%, così Fatture in Cloud non aggiunge l'IVA due volte."),
        ("#", "Inviare un documento"),
        ("1", "Premi Invia a fatturazione sul dettaglio del cliente in Rimessaggio, sulla riga del cliente esterno (per l'anno scelto) o su un preventivo esterno."),
        ("1", "Controllo dati: il documento parte solo se il cliente è completo. Privato: nome, cognome, indirizzo, codice fiscale. Azienda: ragione sociale, indirizzo, P.IVA, codice SDI. Se manca qualcosa (o il contatto non è in Anagrafica generale) si apre la finestra per completare i dati, con la spunta \"Registra in Anagrafica generale\" già attiva."),
        ("1", "Conferma: se il cliente è già presente in Fatture in Cloud (stesso codice fiscale o P.IVA) viene riutilizzato senza crearne un doppione; altrimenti viene creato o aggiornato con l'anagrafica completa (indirizzo, CAP, email, telefono, CF, P.IVA, SDI, PEC). Chi ha la P.IVA è registrato come Azienda, la fattura è sempre elettronica e senza SDI né PEC si usa il codice 0000000. Poi viene creata una fattura PROFORMA con le stesse righe del conteggio (dal Rimessaggio: sosta con «Sosta annualità 2025/2026», manutenzione motore voce per voce, lavori con data, eventuali annualità in sospeso); la fattura definitiva si genera poi da Fatture in Cloud (Trasforma in fattura)."),
        ("-", "Nella finestra di invio si può aprire l'Anagrafica generale per scegliere o aggiungere il nominativo."),
        ("1", "Accanto al tasto compare Proforma emessa · data con il link \"apri\"; il tasto diventa Reinvia (crea una nuova proforma)."),
    ]),
    ("14. Impostazioni", [
        ("-", "Cantiere: logo, denominazione, dati fiscali, indirizzo, contatti: compaiono in tutti i PDF."),
        ("-", "Dati bancari: intestatario, banca, IBAN; compaiono in alto a destra su stime dei costi e preventivi. Se cambiano, tutti i PDF successivi li aggiornano da soli."),
        ("-", "Email amministratore (Dati cantiere): indirizzo a cui viene inviato il codice temporaneo per il recupero password (pagina «Password dimenticata» → «Codice via email», codice a 6 cifre valido 15 minuti). La vecchia password non è mai recuperabile: si imposta sempre una nuova."),
        ("-", "Sincronizzazione server ↔ postazioni: collegamento con la chiave token (Genera token sul server, Copia, inserimento del token e dell'indirizzo del server sulle postazioni, Salva, Prova collegamento), esito dell'ultimo giro, modifiche in attesa, elementi non sincronizzati con il motivo e tasto Sincronizza ora (vedi sezione 16)."),
        ("-", "Sicurezza: cambio password del gestionale (serve quella attuale)."),
        ("-", "PIN di recupero master: cambio del PIN usato per reimpostare la password (con il PIN attuale oppure con la password di accesso)."),
        ("-", "Modello AI attivo: mostra quale modello e quale chiave (Gemini diretta o Emergent) sono in uso, permette di scegliere il modello Gemini, dare priorità alla chiave Emergent e fare una prova immediata."),
        ("-", "Impronte digitali: fino a 4 impronte/volti registrati su telefoni o PC con lettore; servono per lo sblocco rapido e per recuperare la password."),
        ("-", "Backup & Ripristino: Scarica backup salva un file con tutti i dati e i file; Ripristina da file lo ricarica (sostituisce i dati attuali, con conferma) inviandolo a pezzi, con avanzamento a schermo: funziona anche con backup grandi via internet. Il collegamento di sincronizzazione non viene toccato. Fai un backup prima di ogni aggiornamento e almeno una volta al mese."),
        ("-", "Cestino – eliminazioni recenti: elenco delle cancellazioni con il tasto Ripristina."),
        ("-", "Manuale d'uso: questo PDF."),
        ("-", "Fatturazione: collegamento Fatture in Cloud."),
        ("-", "Aggiornamenti (installazione sul proprio server o sul PC): mostra versione installata e disponibile con elenco novità; Aggiorna esegue backup automatico, scarica e ricostruisce; Ripristina torna alla versione precedente. Sul PC senza Docker va prima installato il servizio (sezione 16)."),
    ]),
    ("15. Installazione sul proprio server e aggiornamenti", [
        "Il programma gira su un server (es. Oracle Cloud) in contenitori Docker: frontend, backend, database MongoDB, Caddy (HTTPS automatico) e updater. Le istruzioni complete sono nel file deploy/INSTALLAZIONE.md del repository.",
        ("1", "Sul server: git clone del repository GitHub (salvato da Emergent con \"Save to GitHub\"), poi cd deploy, cp .env.example .env, nano .env per compilare dominio, password iniziale, PIN, chiavi (vedi sezione 17)."),
        ("1", "Avvio: APP_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build. Al primo avvio Caddy ottiene il certificato HTTPS per il dominio."),
        ("1", "Aggiornamenti: da Emergent premi Save to GitHub; sul gestionale vai in Impostazioni → Aggiornamenti → Aggiorna. Backup automatico, pull e ricostruzione; in caso di problemi Ripristina."),
        ("!", "I file .env e i backup non vengono mai pubblicati su GitHub: conservane una copia (anche su questo manuale, sezione 17)."),
    ]),
    ("16. Installazione sul PC (Ubuntu) e sincronizzazione con il server", [
        "Il gestionale gira sul server (sempre acceso) e può girare anche su una o più postazioni (es. PC dell'ufficio, installazione da terminale su Ubuntu). Il server è il centro: tutte le copie sono a specchio con gli stessi dati e gli stessi file (cataloghi, PDF, foto, omologazioni).",
        ("#", "Come funziona"),
        ("-", "Ogni 30 secondi ogni postazione riceve dal server le novità (anche quelle fatte dalle altre postazioni) e invia le proprie. Si lavora indifferentemente su una o sull'altra; una terza postazione si collega allo stesso modo con lo stesso token."),
        ("-", "Senza internet la postazione continua a funzionare in tutto e per tutto; le modifiche restano in coda e partono da sole appena torna la connessione. In caso di interruzione il trasferimento riprende da dove si era fermato."),
        ("-", "Se la postazione è spenta mentre si lavora sul server, all'accensione recupera subito tutto quello che è stato fatto nel frattempo."),
        ("-", "Se lo stesso dato viene modificato in due posti, vince l'ultima modifica in ordine di tempo (anche se l'orologio di un PC è sfasato: viene compensato e segnalato)."),
        ("-", "Viaggiano tutti i dati: anche utenti, password, PIN, chiavi, impostazioni, cestino e file. Restano di ogni installazione solo la password/PIN iniziali scritti nel file .env e l'indirizzo dell'app dipendenti."),
        ("-", "Ogni file viene controllato (dimensione e impronta). Un file rovinato non blocca il resto: viene elencato tra gli «elementi non sincronizzati» con il motivo e va ricaricato. «Ultima sync riuscita» si aggiorna solo quando tutto ciò che si può trasferire è arrivato."),
        ("#", "Configurazione (una sola volta)"),
        ("1", "Sul server: Impostazioni → Sincronizzazione → premi «Genera token» (chiave che inizia con GEB-), poi «Copia». L'indirizzo dell'altra installazione qui resta vuoto; più in basso compare l'elenco delle postazioni collegate."),
        ("1", "Su ogni postazione: stessa schermata → incolla il token nel campo «Chiave token di collegamento» (si può anche scrivere a mano, minimo 16 caratteri; l'occhio lo mostra/nasconde) e scrivi l'indirizzo completo del server, es. https://gestionale.gebnautica.it. Premi «Salva»."),
        ("1", "Premi «Prova collegamento»: «Collegamento riuscito» conferma che le installazioni si riconoscono; se compare «il token non coincide» ricopia il token dal server e salva di nuovo."),
        ("1", "Da quel momento la sincronizzazione parte da sola, senza riavvii. La prima volta la postazione scarica tutto dal server e invia tutto quello che ha (dati e file); poi lavora in modo incrementale."),
        ("1", "Controllo: la stessa scheda mostra a cosa è collegata, ultima sync riuscita, esito e contatori dell'ultimo giro, modifiche in attesa, elementi non sincronizzati e il tasto Sincronizza ora."),
        ("-", "Se generi un nuovo token sul server, il vecchio smette di funzionare: va incollato anche sulle postazioni. Se cambi l'indirizzo, la postazione rifà l'allineamento completo."),
        ("-", "In alternativa (installazioni tecniche) restano valide le voci SYNC_TOKEN e SYNC_PEER_URL nel file backend/.env; quanto salvato dall'app ha la precedenza."),
        ("#", "Backup sul PC"),
        ("-", "Sul PC, in Impostazioni → Backup compare «Cartella dei backup su questo PC»: scrivi il percorso (es. una cartella in Documenti, oppure una chiavetta o un disco esterno sotto /media) e premi Imposta cartella. Da quel momento «Salva backup» (Home) e «Scarica backup» salvano il file direttamente lì, con qualsiasi browser; restano le ultime 3 copie."),
        ("!", "Il token è una password condivisa tra le due installazioni: non comunicarlo a nessuno. Dopo ogni aggiornamento del programma aggiornare entrambe le copie."),
        ("#", "Aggiornamenti sul PC (installazione senza Docker)"),
        ("-", "Se in Impostazioni → Aggiornamenti compare «Servizio aggiornamenti non installato», il PC non ha ancora il servizio che scarica e installa le nuove versioni. Si installa una sola volta."),
        ("1", "Sul PC apri il Terminale nella cartella del programma (quella scaricata con git clone) e scrivi: git pull"),
        ("1", "Poi: sudo bash deploy/pc/installa-aggiornamenti.sh. Lo script mostra i servizi del gestionale trovati sul PC: scrivi i nomi da riavviare (es. quello del backend e del frontend) e conferma la ricostruzione del frontend."),
        ("1", "Al termine apri Impostazioni → Aggiornamenti → Controlla aggiornamenti: da quel momento Aggiorna fa da solo backup del database, scarica la nuova versione da GitHub, reinstalla e riavvia; Ripristina torna alla versione precedente."),
        ("-", "Per pubblicare una nuova versione: su Emergent premi Save to GitHub, poi sul PC premi Aggiorna. La versione online si aggiorna ripubblicando."),
        ("-", "Se qualcosa non va, il registro è nel file deploy/backups/updater.log; il servizio si chiama gebnautica-updater (sudo systemctl status gebnautica-updater)."),
    ]),
]

# Schede compilabili a penna: (nome, dove si imposta, dove si ottiene / note)
CHIAVI = [
    ("Indirizzo del gestionale (dominio)", "deploy/.env → DOMAIN; registrato presso il fornitore del dominio con record A verso l'IP del server", "Es. gestionale.tuodominio.it"),
    ("Password del gestionale", "Prima installazione: deploy/.env → ADMIN_PASSWORD. Poi: Impostazioni → Sicurezza → Cambia password", "Minimo 5 caratteri. Unica per il cantiere"),
    ("PIN di recupero master", "Prima installazione: deploy/.env → RECOVERY_PIN. Poi: Impostazioni → PIN di recupero", "Serve per reimpostare la password da /recupero-pin"),
    ("Email del titolare", "deploy/.env → ADMIN_EMAIL e OWNER_EMAIL", "Riceve le email di recupero password"),
    ("Chiavi dipendenti (app)", "Gestionale → Dipendenti → Genera chiave (una per dipendente)", "Rigenerabile; la vecchia smette di funzionare"),
    ("Token Fatture in Cloud", "Impostazioni → Fatturazione · Fatture in Cloud → Verifica e salva", "Fatture in Cloud → Impostazioni → Applicazioni e integrazioni → Autenticazione manuale (permessi Clienti + Fatture)"),
    ("Chiave Gemini (assistente GEB, officina, DDT con AI)", "Impostazioni → Modello AI attivo → Chiave Gemini di questa installazione (oppure deploy/.env → GEMINI_API_KEY)", "aistudio.google.com → Get API key; va inserita su ogni installazione (es. sul PC)"),
    ("Chiave Tavily (ricerca web officina)", "Assistente officina → Impostazioni → Ricerca web, oppure deploy/.env → TAVILY_API_KEY", "app.tavily.com → API Keys"),
    ("Email di invio (SMTP)", "deploy/.env → SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM", "Dal proprio provider di posta (es. Gmail: password per le app)"),
    ("Repository GitHub", "deploy/.env → UPDATE_REPO (e UPDATE_BRANCH=main)", "Creato da Emergent con Save to GitHub"),
    ("Token updater", "deploy/.env → UPDATER_TOKEN", "Stringa casuale: openssl rand -hex 24"),
    ("Segreto JWT", "deploy/.env → JWT_SECRET", "Stringa casuale lunga; cambiarla scollega tutti i dispositivi"),
    ("Token sincronizzazione server ↔ postazioni", "Impostazioni → Sincronizzazione: Genera token sul server, incollarlo su ogni postazione con l'indirizzo del server", "Stesso valore ovunque; rigenerabile (il vecchio smette di funzionare)"),
    ("Indirizzo app dipendenti (QR)", "Gestionale → Dipendenti e chiavi → Indirizzo dell'app (oppure variabile APP_DIPENDENTI_URL del backend)", "Es. https://lavori.gebnautica.it o http://192.168.1.100:8080"),
    ("Accesso al server (Oracle)", "Console Oracle Cloud → istanza; accesso SSH con chiave privata", "IP pubblico, utente (es. ubuntu), percorso della chiave .pem"),
    ("Account Emergent", "app.emergent.sh", "Email e metodo di accesso"),
]


def versione_app() -> dict:
    sha = os.environ.get("APP_COMMIT", "")
    if not sha:
        try:
            sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=3, cwd=os.path.dirname(__file__)).stdout.strip()
        except Exception:  # noqa: BLE001
            sha = ""
    return {"versione": VERSIONE, "data": DATA_VERSIONE, "commit": sha[:7], "sezioni": len(SEZIONI) + 1}


def build_manuale_pdf(cantiere_doc: dict) -> bytes:
    buf = io.BytesIO()
    st = getSampleStyleSheet()
    TEAK, INK, MUTED, LINE = colors.HexColor("#A64B2A"), colors.HexColor("#1E2A3A"), colors.HexColor("#5B6478"), colors.HexColor("#D9D2C7")
    title = ParagraphStyle("t", parent=st["Title"], fontName="Helvetica-Bold", fontSize=26, textColor=INK, leading=30, alignment=0, spaceAfter=4)
    sub = ParagraphStyle("s", parent=st["Normal"], fontSize=11, textColor=MUTED, leading=15)
    h1 = ParagraphStyle("h1", parent=st["Heading1"], fontName="Helvetica-Bold", fontSize=15, textColor=TEAK, leading=18, spaceBefore=14, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=st["Heading2"], fontName="Helvetica-Bold", fontSize=11, textColor=INK, leading=14, spaceBefore=8, spaceAfter=3)
    body = ParagraphStyle("b", parent=st["Normal"], fontSize=10, leading=14, textColor=INK, spaceAfter=4)
    bullet = ParagraphStyle("bl", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=3)
    nota = ParagraphStyle("n", parent=body, backColor=colors.HexColor("#FBF3EE"), borderColor=TEAK, borderWidth=0.5, borderPadding=5, leftIndent=4, spaceBefore=4, spaceAfter=8)
    toc = ParagraphStyle("toc", parent=body, fontSize=10.5, leading=16)
    small = ParagraphStyle("sm", parent=body, fontSize=8.5, leading=11, textColor=MUTED, spaceAfter=0)
    kname = ParagraphStyle("kn", parent=body, fontName="Helvetica-Bold", fontSize=10.5, spaceAfter=0)
    v = versione_app()
    nome = (cantiere_doc or {}).get("nome") or "Cantiere nautico"

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 10 * mm, f"Gestionale GEBnautica · Manuale d'uso · versione {v['versione']}" + (f" ({v['commit']})" if v["commit"] else ""))
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Pagina {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm, title="Manuale d'uso Gestionale GEBnautica")
    el = [Spacer(1, 40 * mm), Paragraph("Gestionale GEBnautica", title), Paragraph("Manuale d'uso e istruzioni del programma", sub), Spacer(1, 6 * mm)]
    info = Table([["Cantiere", nome], ["Versione", f"{v['versione']}" + (f" · build {v['commit']}" if v["commit"] else "")], ["Aggiornato al", v["data"]], ["Stampato il", date.today().strftime("%d/%m/%Y")]], colWidths=[35 * mm, 110 * mm])
    info.setStyle(TableStyle([("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 9.5), ("TEXTCOLOR", (0, 0), (0, -1), MUTED), ("TEXTCOLOR", (1, 0), (1, -1), INK),
                              ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("TOPPADDING", (0, 0), (-1, -1), 5)]))
    el += [info, Spacer(1, 12 * mm), Paragraph("Indice", h1)]
    el += [Paragraph(t, toc) for t, _ in SEZIONI]
    el.append(Paragraph("17. Chiavi, password e accessi (da compilare a penna)", toc))
    el.append(PageBreak())
    for titolo, voci in SEZIONI:
        el.append(Paragraph(titolo, h1))
        n = 0
        for x in voci:
            if isinstance(x, str):
                n = 0
                el.append(Paragraph(x, body))
            elif x[0] == "-":
                el.append(Paragraph(x[1], bullet, bulletText="•"))
            elif x[0] == "#":
                n = 0
                el.append(Paragraph(x[1], h2))
            elif x[0] == "1":
                n += 1
                el.append(Paragraph(x[1], bullet, bulletText=f"{n}."))
            else:
                el.append(Paragraph(f"<b>Nota.</b> {x[1]}", nota))

    el.append(PageBreak())
    el.append(Paragraph("17. Chiavi, password e accessi (da compilare a penna)", h1))
    el.append(Paragraph("Per ogni chiave: dove si imposta nel programma, dove si ottiene, e un riquadro vuoto per scriverla a penna. Conserva questo foglio in un luogo sicuro: le chiavi non sono salvate su GitHub e non si possono recuperare dal programma.", body))
    el.append(Spacer(1, 3 * mm))
    W = A4[0] - 36 * mm
    for nome_k, dove, fonte in CHIAVI:
        box = Table([[""]], colWidths=[W], rowHeights=[14 * mm])
        box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, INK), ("BACKGROUND", (0, 0), (-1, -1), colors.white)]))
        t = Table([[Paragraph(nome_k, kname)], [Paragraph(f"<b>Dove si imposta:</b> {dove}", small)], [Paragraph(f"<b>Dove si ottiene / note:</b> {fonte}", small)], [box]], colWidths=[W])
        t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                               ("BOTTOMPADDING", (0, 2), (0, 2), 3), ("LINEBELOW", (0, -1), (-1, -1), 0.3, LINE), ("BOTTOMPADDING", (0, -1), (-1, -1), 7)]))
        el += [KeepTogether(t), Spacer(1, 3 * mm)]
    doc.build(el, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
