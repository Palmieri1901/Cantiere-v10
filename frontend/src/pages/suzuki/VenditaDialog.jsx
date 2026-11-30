import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Loader2 } from "lucide-react";
import { Field, fmt } from "./common";

const VUOTA = { data: "", modello_id: "", modello: "", codice: "", matricola: "", prezzo_pubblico: 0, prezzo_vendita: 0, costo: 0, contributo: 0, note: "" };

// Registra o modifica la vendita di un motore: il modello dal listino precompila listino, costo e contributo
export default function VenditaDialog({ open, onOpenChange, vendita, anno, modelli, iva, onSaved }) {
  const [f, setF] = useState(VUOTA);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!open) return;
    const oggi = new Date().toISOString().slice(0, 10);
    setF(vendita ? { ...VUOTA, ...vendita } : { ...VUOTA, data: String(anno) === oggi.slice(0, 4) ? oggi : `${anno}-01-01` });
  }, [open, vendita, anno]);
  const set = (k, v) => setF((x) => ({ ...x, [k]: v }));
  const scegli = (id) => {
    const m = modelli.find((x) => x.id === id);
    if (!m) { set("modello_id", ""); return; }
    const offerta = Number(m.prezzo_offerta) > 0;
    setF((x) => ({ ...x, modello_id: m.id, modello: `Suzuki ${m.modello}`, codice: m.codice || "", prezzo_pubblico: m.prezzo_pubblico || 0,
      prezzo_vendita: offerta ? m.prezzo_offerta : (m.prezzo_pubblico || 0), costo: m.prezzo_listino || 0, contributo: offerta ? (m.contributo_offerta || 0) : 0 }));
  };
  const imponibile = Number(f.prezzo_vendita || 0) / (1 + iva / 100);
  const ricavo = imponibile - Number(f.costo || 0) + Number(f.contributo || 0);
  const salva = async () => {
    setBusy(true);
    const body = { ...f, ...Object.fromEntries(["prezzo_pubblico", "prezzo_vendita", "costo", "contributo"].map((k) => [k, Number(f[k]) || 0])) };
    try {
      if (vendita?.id) await api.put(`/suzuki/vendite/${vendita.id}`, body); else await api.post("/suzuki/vendite", body);
      toast.success(vendita?.id ? "Vendita aggiornata" : "Vendita registrata");
      onOpenChange(false); onSaved(body.data.slice(0, 4));
    } catch (e) { toast.error(e.response?.data?.detail || "Salvataggio non riuscito"); } finally { setBusy(false); }
  };
  const num = (k, label) => (
    <Field label={label}><Input type="number" step="0.01" min="0" value={f[k]} onChange={(e) => set(k, e.target.value)} className="font-mono-num" data-testid={`vendita-${k}`} /></Field>
  );
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="w-[calc(100vw-1.5rem)] sm:max-w-2xl grid-cols-[minmax(0,1fr)] max-h-[92vh] overflow-y-auto" data-testid="vendita-dialog">
        <DialogHeader>
          <DialogTitle>{vendita?.id ? "Modifica vendita" : "Registra vendita motore"}</DialogTitle>
          <DialogDescription>Scegli il motore dal listino: listino, costo d'acquisto e contributo si compilano da soli e puoi correggerli.</DialogDescription>
        </DialogHeader>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-5 gap-y-3 min-w-0">
          <Field label="Motore dal listino" className="sm:col-span-2">
            <select value={f.modello_id} onChange={(e) => scegli(e.target.value)} className="w-full h-10 rounded-md border border-input bg-background px-3 text-sm" data-testid="vendita-modello-select">
              <option value="">— scegli dal listino —</option>
              {modelli.map((m) => <option key={m.id} value={m.id}>{m.modello}{m.codice ? ` (${m.codice})` : ""} · {fmt(m.prezzo_pubblico)}</option>)}
            </select>
          </Field>
          <Field label="Modello (come appare nel report)"><Input value={f.modello} onChange={(e) => set("modello", e.target.value)} data-testid="vendita-modello" /></Field>
          <Field label="Matricola"><Input value={f.matricola} onChange={(e) => set("matricola", e.target.value.toUpperCase())} className="uppercase font-mono-num" data-testid="vendita-matricola" /></Field>
          <Field label="Data vendita"><Input type="date" value={f.data} onChange={(e) => set("data", e.target.value)} data-testid="vendita-data" /></Field>
          {num("prezzo_pubblico", "Prezzo di listino (IVA incl.)")}
          {num("prezzo_vendita", "Prezzo di vendita (IVA incl.)")}
          {num("costo", "Costo d'acquisto (IVA escl.)")}
          {num("contributo", "Contributo casa madre (IVA escl.)")}
          <div className="rounded-md border bg-muted/30 p-3 text-sm self-end" data-testid="vendita-anteprima-ricavo">
            Imponibile <b className="font-mono-num">{fmt(imponibile)}</b> · Ricavo <b className={`font-mono-num ${ricavo < 0 ? "text-destructive" : "text-emerald-700"}`}>{fmt(ricavo)}</b>
          </div>
          <Field label="Note" className="sm:col-span-2"><Textarea rows={2} value={f.note} onChange={(e) => set("note", e.target.value)} data-testid="vendita-note" /></Field>
        </div>
        <DialogFooter className="gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)} data-testid="vendita-annulla">Annulla</Button>
          <Button onClick={salva} disabled={busy || !f.modello.trim() || !f.matricola.trim() || !f.data} data-testid="vendita-salva">
            {busy && <Loader2 className="w-4 h-4 mr-2 animate-spin" />} Salva
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
