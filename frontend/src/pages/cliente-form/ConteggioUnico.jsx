import { useEffect, useState } from "react";
import { api, fmtEuro } from "@/lib/api";
import { Loader2 } from "lucide-react";
import AvvisoDettaglioMotore from "./AvvisoDettaglioMotore";

// Lista unica dei costi (come nel PDF): rimessaggio, manutenzione motore voce per voce, lavori eseguiti con le date
export default function ConteggioUnico({ clienteId, aggiornato }) {
  const [d, setD] = useState(null);
  const [rev, setRev] = useState(0);
  useEffect(() => {
    setD(null);
    api.get(`/clienti/${clienteId}/conteggio`).then((r) => setD(r.data)).catch(() => setD({ sezioni: [], totale: 0, errore: true }));
  }, [clienteId, aggiornato, rev]);
  if (!d) return <div className="py-6 flex justify-center"><Loader2 className="w-5 h-5 animate-spin" /></div>;
  return (
    <div data-testid="conteggio-unico">
      {d.motore_solo_totale && <AvvisoDettaglioMotore clienteId={clienteId} onSalvato={() => setRev((x) => x + 1)} />}
      <div className="rounded-md border border-border overflow-hidden">
        {d.sezioni.length === 0 && <div className="p-4 text-sm text-muted-foreground">{d.errore ? "Conteggio non disponibile" : "Nessun costo configurato"}</div>}
        {d.sezioni.map((s, si) => (
          <div key={s.titolo} data-testid={`conteggio-sezione-${si}`}>
            <div className={`px-3 py-1.5 text-xs font-semibold uppercase tracking-wider ${s.sospeso_anno ? "bg-amber-700 text-white" : "bg-primary/90 text-primary-foreground"}`} data-testid={s.sospeso_anno ? `conteggio-sospeso-${s.sospeso_anno}` : undefined}>{s.titolo}</div>
            {s.righe.map((r, i) => (
              <div key={i} className={`flex items-baseline gap-3 px-3 py-1.5 text-sm border-b border-border/50 ${r.gruppo ? "bg-muted/50 font-medium" : ""}`}>
                <span className={`flex-1 min-w-0 [overflow-wrap:anywhere] ${r.rientro ? "pl-4 text-muted-foreground" : ""}`}>
                  {r.voce}{r.sotto && <span className="block text-[11px] text-muted-foreground leading-tight">{r.sotto}</span>}
                </span>
                <span className="w-14 text-right text-xs text-muted-foreground font-mono-num shrink-0">{r.qta_txt || ""}</span>
                <span className="w-24 text-right font-mono-num shrink-0">{r.importo != null ? fmtEuro(r.importo) : ""}</span>
              </div>
            ))}
            <div className="flex justify-between px-3 py-1.5 text-sm font-semibold border-b border-border" data-testid={`conteggio-subtotale-${si}`}>
              <span>Totale {s.titolo.toLowerCase()}</span><span className="font-mono-num text-primary">{fmtEuro(s.subtotale)}</span>
            </div>
          </div>
        ))}
      </div>
      <div className="mt-3 flex justify-between items-baseline p-4 rounded-md bg-primary text-primary-foreground" data-testid="dettaglio-totale">
        <span className="font-display text-lg">TOTALE ANNUALE <span className="text-sm opacity-80">(IVA inclusa)</span></span>
        <span className="font-mono-num text-2xl font-semibold">{fmtEuro(d.totale)}</span>
      </div>
    </div>
  );
}
