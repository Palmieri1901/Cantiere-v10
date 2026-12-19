import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { toast } from "sonner";
import { AlertTriangle, ExternalLink } from "lucide-react";

// Indirizzo (IP/nome + porta) con cui i telefoni raggiungono questa installazione: usato nel QR delle chiavi
export const useIndirizzoApp = () => {
  const [ind, setInd] = useState(null);
  const load = () => api.get("/dipendenti/indirizzo-app").then((r) => setInd(r.data));
  useEffect(() => { load(); }, []);
  return [ind, setInd];
};

export function IndirizzoAppCard({ ind, onChange }) {
  const [val, setVal] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { setVal(ind?.origine === "Impostazioni" ? ind.url || "" : ""); }, [ind]);
  const salva = async () => {
    setBusy(true);
    try { const r = await api.put("/dipendenti/indirizzo-app", { url: val }); onChange(r.data); toast.success("Indirizzo salvato"); }
    catch (e) { toast.error(e?.response?.data?.detail || "Indirizzo non valido"); }
    finally { setBusy(false); }
  };
  if (!ind) return null;
  return (
    <div className="space-y-2" data-testid="indirizzo-app-card">
      {ind.url ? (
        <p className="text-xs text-muted-foreground">I telefoni si collegano a <b className="font-mono text-foreground" data-testid="indirizzo-app-url">{ind.url}</b> ({ind.origine}). App:{" "}
          <a href={ind.link_app} target="_blank" rel="noreferrer" className="text-primary underline inline-flex items-center gap-1" data-testid="link-app-dipendente">{ind.link_app} <ExternalLink className="w-3 h-3" /></a></p>
      ) : (
        <div className="flex gap-2 text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-md p-2" data-testid="indirizzo-app-errore"><AlertTriangle className="w-4 h-4 shrink-0" />{ind.errore}</div>
      )}
      <div className="flex gap-2 max-w-md">
        <Input value={val} onChange={(e) => setVal(e.target.value)} placeholder="http://192.168.1.100:8080" data-testid="input-indirizzo-app" />
        <Button variant="outline" onClick={salva} disabled={busy} data-testid="btn-salva-indirizzo-app">Salva</Button>
      </div>
      <p className="text-[11px] text-muted-foreground">Indirizzo di questa installazione raggiungibile dai telefoni (rete del cantiere o internet). Lascia vuoto per usare quello della configurazione del server.</p>
    </div>
  );
}
