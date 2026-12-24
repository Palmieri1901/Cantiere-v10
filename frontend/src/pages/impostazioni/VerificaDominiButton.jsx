import { useState } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { ShieldCheck, Loader2, AlertTriangle, CheckCircle2 } from "lucide-react";

const VECCHIO_UPDATER = "L'updater in esecuzione sul server è una versione vecchia e non ha questo controllo: sul server, nella cartella deploy, lancia «bash ripara-updater.sh».";

// Ripete i controlli dopo l'aggiornamento (updater, domini, Caddy, HTTP); se passano chiude il vecchio errore di verifica
export function VerificaDominiButton({ onDone }) {
  const [inCorso, setInCorso] = useState(false);
  const [esito, setEsito] = useState(null);

  const verifica = async () => {
    setInCorso(true);
    setEsito(null);
    try {
      const r = await api.get("/aggiornamenti/verifica", { timeout: 180000 });
      setEsito(r.data);
      toast[r.data.ok ? "success" : "error"](r.data.ok ? "Verifica superata" : "Verifica non superata");
      onDone?.();
    } catch (e) {
      const msg = e.response?.status === 404 ? VECCHIO_UPDATER : (e.response?.data?.detail || "Verifica non riuscita");
      setEsito({ ok: false, problemi: [msg], avvisi: [] });
    } finally { setInCorso(false); }
  };

  return (
    <div className="mt-3" data-testid="verifica-domini">
      <Button variant="outline" size="sm" onClick={verifica} disabled={inCorso} data-testid="btn-verifica-domini">
        {inCorso ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <ShieldCheck className="w-4 h-4 mr-2" />}
        {inCorso ? "Verifica in corso (fino a 2 minuti)…" : "Verifica ora domini e updater"}
      </Button>
      {esito?.ok && (
        <p className="text-xs text-emerald-700 mt-2 flex items-center gap-1" data-testid="verifica-domini-ok">
          <CheckCircle2 className="w-3.5 h-3.5" /> {esito.nota ? `Tutto a posto: ${esito.nota}` : "Tutto a posto: updater allineato, gestionale e app dipendenti configurati e raggiungibili"}
        </p>
      )}
      {(esito?.problemi || []).map((p) => (
        <p key={p} className="text-xs text-destructive mt-1.5 flex items-start gap-1" data-testid="verifica-domini-problema">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" /> {p}
        </p>
      ))}
      {(esito?.problemi || []).some((p) => p.includes("non corrisponde") || p === VECCHIO_UPDATER) && (
        <div className="mt-3 rounded-md border border-destructive/40 bg-destructive/5 p-3 text-xs space-y-1.5" data-testid="verifica-ripara-updater">
          <p className="font-medium text-destructive">Sul server gira ancora l'updater vecchio: «Aggiorna ora» non può sostituirlo, perché è proprio quel codice che si blocca.</p>
          <p>Una sola volta, dal terminale del server (nella cartella del programma):</p>
          <pre className="bg-muted rounded px-2 py-1.5 font-mono-num overflow-x-auto select-all" data-testid="verifica-comando-ripara">cd deploy && bash ripara-updater.sh</pre>
          <p>Al termine deve comparire «OK»; poi premi di nuovo «Verifica ora domini e updater». Dagli aggiornamenti successivi basterà «Aggiorna ora».</p>
        </div>
      )}
      {(esito?.avvisi || []).map((a) => (
        <p key={a} className="text-xs text-amber-700 mt-1.5 flex items-start gap-1" data-testid="verifica-domini-avviso">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" /> {a}
        </p>
      ))}
    </div>
  );
}
