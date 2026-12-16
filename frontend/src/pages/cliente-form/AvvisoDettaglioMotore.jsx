import { useState } from "react";
import { toast } from "sonner";
import { AlertTriangle, Loader2, RefreshCw } from "lucide-react";
import { api, fmtEuro } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { confirmDialog } from "@/components/ConfirmDialog";

// Avviso per le schede vecchie in cui la manutenzione motore mostra solo il totale
export default function AvvisoDettaglioMotore({ clienteId, onSalvato }) {
  const [busy, setBusy] = useState(false);
  const aggiorna = async () => {
    setBusy(true);
    try {
      const { data: a } = await api.post(`/clienti/${clienteId}/aggiorna-dettaglio-motore`);
      const uguale = Math.abs(a.totale_dopo - a.totale_prima) < 0.01;
      const msg = uguale
        ? `La scheda viene risalvata con le tariffe attuali.\nIl totale resta ${fmtEuro(a.totale_prima)}.`
        : `La scheda viene risalvata con le tariffe attuali.\nManutenzione motore: ${fmtEuro(a.motore_prima)} → ${fmtEuro(a.motore_dopo)}\nTotale annuale: ${fmtEuro(a.totale_prima)} → ${fmtEuro(a.totale_dopo)}`;
      const ok = await confirmDialog(msg, { title: "Aggiorna dettaglio motore", okLabel: "Salva", danger: false });
      if (!ok) return;
      await api.post(`/clienti/${clienteId}/aggiorna-dettaglio-motore?conferma=true`);
      toast.success("Scheda salvata: dettaglio motore aggiornato");
      onSalvato();
    } catch {
      toast.error("Aggiornamento non riuscito");
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="mb-3 flex flex-col sm:flex-row sm:items-center gap-2 p-3 rounded-md border border-amber-400/60 bg-amber-50 text-amber-900 text-sm" data-testid="avviso-dettaglio-motore">
      <AlertTriangle className="w-4 h-4 shrink-0" />
      <span className="flex-1">Scheda vecchia: la manutenzione motore mostra solo il totale. Risalvala per avere il dettaglio voce per voce.</span>
      <Button size="sm" variant="outline" onClick={aggiorna} disabled={busy} data-testid="avviso-dettaglio-motore-btn">
        {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />} Aggiorna dettaglio
      </Button>
    </div>
  );
}
