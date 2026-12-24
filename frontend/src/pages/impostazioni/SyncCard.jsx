import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { toast } from "sonner";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { RefreshCw, Cloud, CloudOff, Loader2, Trash2 } from "lucide-react";
import SyncConfig from "./SyncConfig";
import { confirmDialog } from "@/components/ConfirmDialog";

const quando = (ts) => (ts ? new Date(ts * 1000).toLocaleString("it-IT") : "mai");
const ESITI = { ok: "tutto allineato", avvisi: "tutto allineato, tranne i file illeggibili elencati sotto", incompleto: "non completo, si riprova da solo", errore: "interrotto (rete o server), si riprova da solo" };

// Elementi che non è stato possibile sincronizzare, con il motivo (restano finché non vanno a buon fine)
// File danneggiato: si può eliminare ovunque su richiesta esplicita (un file integro non viene mai toccato)
const EliminaDanneggiato = ({ p, onDone }) => {
  const [busy, setBusy] = useState(false);
  const elimina = async () => {
    if (!await confirmDialog(`Eliminare definitivamente il file danneggiato ${p.doc_id} (${p.motivo})? Verrà eliminato qui e sulle altre postazioni alla prossima sincronizzazione. Non si può annullare.`, { title: "Elimina file danneggiato", okLabel: "Elimina" })) return;
    setBusy(true);
    try {
      await api.post("/sync/problemi/elimina-file", { coll: p.coll, doc_id: p.doc_id });
      toast.success("File danneggiato eliminato: la cancellazione arriverà alle altre postazioni");
      onDone();
    } catch (e) { toast.error(e.response?.data?.detail || "Eliminazione non riuscita"); onDone(); } finally { setBusy(false); }
  };
  return (
    <Button size="sm" variant="outline" className="h-6 px-2 ml-2 text-[11px]" onClick={elimina} disabled={busy} data-testid={`sync-elimina-file-${p.doc_id}`}>
      {busy ? <Loader2 className="w-3 h-3 mr-1 animate-spin" /> : <Trash2 className="w-3 h-3 mr-1" />} Elimina file
    </Button>
  );
};

const ProblemiSync = ({ problemi, totale, riepilogo, onDone }) => (
  <div className="sm:col-span-2 mt-2 border border-amber-200 bg-amber-50 rounded-md p-2 text-xs" data-testid="sync-problemi">
    <div className="font-medium text-amber-900 mb-1" data-testid="sync-problemi-riepilogo">
      {riepilogo ? [riepilogo.errori && `${riepilogo.errori} da riprovare`, riepilogo.danneggiati && `${riepilogo.danneggiati} file danneggiati (non trasferibili)`].filter(Boolean).join(" · ") : `${totale} elementi non sincronizzati`}
    </div>
    {problemi.map((p) => (
      <div key={`${p.direzione}-${p.coll}-${p.doc_id}`} className="py-0.5 break-words" data-testid={`sync-problema-${p.doc_id}`}>
        <span className="font-mono">{p.coll.replace(/\.files$/, " (file)")} · {p.doc_id}</span> — {p.direzione === "invio" ? "invio al server" : "ricezione dal server"}: {p.motivo}
        {p.illeggibile && <span className="text-amber-800"> (danneggiato: finché è rovinato non si può copiare)</span>}
        {p.illeggibile && p.coll.endsWith(".files") && <EliminaDanneggiato p={p} onDone={onDone} />}
      </div>
    ))}
  </div>
);

// Stato della sincronizzazione tra questa installazione e il peer (PC locale ↔ online)
export default function SyncCard() {
  const [s, setS] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => api.get("/sync/stato").then((r) => setS(r.data)).catch(() => {});
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t); }, []);
  const ora = async () => {
    setBusy(true);
    try {
      const r = await api.post("/sync/ora"); setS((p) => ({ ...p, ...r.data }));
      const e = r.data.esito;
      if (e === "errore") toast.error(`Sincronizzazione interrotta: ${r.data.ultimo_errore}`);
      else if (e === "incompleto") toast.warning(`Sincronizzazione non completa: ${r.data.ultimo_errore}`);
      else toast.success(e === "avvisi" ? "Sincronizzazione completata (con file illeggibili segnalati)" : "Sincronizzazione completata");
      load();
    }
    catch (e) { toast.error(e.response?.data?.detail || "Errore"); } finally { setBusy(false); }
  };
  if (!s) return null;
  const online = s.esito !== "errore" && s.esito !== "incompleto" && s.ultimo_ok;
  return (
    <Card className="p-5 space-y-3" data-testid="sync-card">
      <div className="flex items-center justify-between gap-3">
        <div>
          <div className="font-semibold flex items-center gap-2">{s.configurato ? (online ? <Cloud className="w-4 h-4 text-emerald-600" /> : <CloudOff className="w-4 h-4 text-amber-600" />) : <Cloud className="w-4 h-4 text-muted-foreground" />} Sincronizzazione server ↔ postazioni</div>
          <div className="text-xs text-muted-foreground mt-0.5">Server e postazioni sono copie a specchio di tutti i dati (anche utenti, password, PIN e chiavi). In caso di conflitto vince l'ultima modifica.</div>
        </div>
        {s.peer && <Button size="sm" variant="outline" onClick={ora} disabled={busy || s.in_corso} data-testid="sync-ora">{busy || s.in_corso ? <Loader2 className="w-4 h-4 mr-1.5 animate-spin" /> : <RefreshCw className="w-4 h-4 mr-1.5" />} Sincronizza ora</Button>}
      </div>
      {s.peer ? (
        <div className="grid sm:grid-cols-2 gap-x-6 gap-y-1 text-sm" data-testid="sync-dettagli">
          <div><span className="text-muted-foreground">Collegata al server:</span> <span className="font-mono text-xs break-all">{s.peer}</span></div>
          <div><span className="text-muted-foreground">Ultima sync riuscita:</span> <span data-testid="sync-ultimo-ok">{quando(s.ultimo_ok)}</span></div>
          <div><span className="text-muted-foreground">In attesa di invio:</span> <b data-testid="sync-pendenti">{s.in_attesa_di_invio}</b> modifiche</div>
          <div><span className="text-muted-foreground">Ultimo giro — inviati / ricevuti:</span> <span data-testid="sync-contatori">{s.inviati} / {s.ricevuti}</span></div>
          {s.ultimo_ciclo && <div className="sm:col-span-2 text-xs text-muted-foreground" data-testid="sync-esito">Ultimo giro {quando(s.ultimo_ciclo)}: {ESITI[s.esito] || s.esito}</div>}
          {Math.abs(s.scarto_orologio || 0) >= 60 && <div className="sm:col-span-2 text-amber-700 text-xs" data-testid="sync-scarto-orologio">L'orologio di questo computer è {s.scarto_orologio > 0 ? "indietro" : "avanti"} di {Math.round(Math.abs(s.scarto_orologio) / 60)} minuti rispetto al server: la sincronizzazione lo compensa da sola, ma conviene correggere data e ora del computer.</div>}
          {s.ultimo_errore && <div className="sm:col-span-2 text-amber-700 text-xs" data-testid="sync-errore">{s.esito === "incompleto" ? s.ultimo_errore : `Offline o server non raggiungibile: ${s.ultimo_errore}. Le modifiche restano in coda e partiranno al ritorno della connessione.`}</div>}
          {s.problemi_totale > 0 && <ProblemiSync problemi={s.problemi} totale={s.problemi_totale} riepilogo={s.riepilogo} onDone={load} />}
        </div>
      ) : (
        <div className="text-sm text-muted-foreground space-y-2" data-testid="sync-non-configurato">
          <div>Questa è l'installazione <b>{s.token_presente ? "server (centro della sincronizzazione)" : "senza token di sincronizzazione"}</b>.
          {s.token_presente ? " Su ogni postazione inserisci l'indirizzo di questo server e lo stesso token." : " Genera un token qui sotto per abilitare la sincronizzazione."}</div>
          {s.postazioni?.length > 0 && (
            <div data-testid="sync-postazioni">
              <div className="font-medium text-foreground">Postazioni collegate</div>
              {s.postazioni.map((p) => (
                <div key={p.id} className="flex justify-between gap-3 text-xs border-b py-1" data-testid={`sync-postazione-${p.id}`}>
                  <span className="truncate">{p.nome || "Postazione"}</span><span>ultimo contatto {quando(p.ultimo_contatto)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
      <SyncConfig onChange={load} />
    </Card>
  );
}
