import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { toast } from "sonner";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { confirmDialog } from "@/components/ConfirmDialog";
import { PdfPreviewOverlay } from "@/components/PdfPreviewOverlay";
import { WhatsAppPdfButton } from "@/components/WhatsAppPdfButton";
import { openBlob } from "@/pages/ddt/common";
import { Copy, FileText, Pencil, Plus, Trash2, Loader2, Archive } from "lucide-react";
import Art68Form from "./Art68Form";
import Art68FormV1 from "./Art68FormV1";
import { Art68Promemoria } from "./Art68Promemoria";

const OGGI = () => new Date().toISOString().slice(0, 10);
const dataIt = (d) => (d ? d.split("-").reverse().join("/") : "—");
const SENZA = ["id", "anno", "created_at", "updated_at"];
const ripulisci = (c) => Object.fromEntries(Object.entries(c).filter(([k]) => !SENZA.includes(k)));
// Le nuove comunicazioni usano sempre il modulo SCIA ex art. 68 (v2); i dati delle precedenti restano precompilati
const v2 = (c) => ({ ...c, modello: "v2", autorita: c.autorita || "PORTOFERRAIO", tipo_comunicazione: c.tipo_comunicazione || "rinnovo",
  qualita: (c.qualita || "titolare").toLowerCase(), con_timbro: c.con_timbro !== false });

// Prosecuzione attività art. 68: i dati inseriti restano e vengono riproposti, archivio diviso per anno
export default function Art68Tab() {
  const [lista, setLista] = useState(null);
  const [editing, setEditing] = useState(null);
  const [saving, setSaving] = useState(false);
  const [pdf, setPdf] = useState({ url: null, open: false, name: "" });
  const load = () => api.get("/capitaneria/art68").then((r) => setLista(r.data)).catch(() => toast.error("Errore caricamento"));
  useEffect(() => { load(); }, []);
  const set = (k, v) => setEditing((p) => ({ ...p, [k]: v }));

  const nuova = async () => {
    const oggi = new Date();
    const anno = String(oggi.getFullYear() + (oggi.getMonth() === 11 ? 1 : 0));
    const [u, c] = await Promise.all([api.get("/capitaneria/art68/ultima"), api.get("/cantiere")]).catch(() => [{ data: {} }, { data: {} }]);
    const cantiere = {
      qualita: "titolare", societa: c.data?.nome || "", piva_cf: c.data?.piva || "", telefono: c.data?.telefono || "", email: c.data?.email || "",
      sede_legale: c.data?.citta || "", sede_prov: c.data?.provincia || "", sede_via: c.data?.indirizzo || "", luogo: c.data?.citta || "", con_timbro: true,
    };
    // Dati dell'ultima comunicazione; quelli rimasti vuoti si completano dalla scheda del cantiere
    const ultima = u.data?.id ? Object.fromEntries(Object.entries(ripulisci(u.data)).filter(([, v]) => v !== "" && v != null)) : {};
    const base = { ...cantiere, ...ultima };
    setEditing(v2({ ...base, data: OGGI(), valida_anno: anno, data_inizio: `${anno}-01-01` }));
  };
  const salva = async () => {
    setSaving(true);
    try {
      const r = editing.id ? await api.put(`/capitaneria/art68/${editing.id}`, editing) : await api.post("/capitaneria/art68", editing);
      setEditing((p) => (p ? { ...p, id: r.data.id } : p)); await load();
      return r.data;
    } catch (e) { toast.error(e.response?.data?.detail || "Errore salvataggio"); return null; } finally { setSaving(false); }
  };
  const apri = async (url, name) => {
    try { setPdf((p) => ({ ...p, name })); await openBlob(api, "get", url, null, (u) => setPdf((p) => ({ ...p, url: typeof u === "function" ? u(p.url) : u })), (o) => setPdf((p) => ({ ...p, open: o }))); }
    catch { toast.error("PDF non generato"); }
  };
  const anteprima = async () => { const d = await salva(); if (d) apri(`/capitaneria/art68/${d.id}/pdf`, `Prosecuzione_art68_${d.anno}.pdf`); };
  const elimina = async (c) => {
    if (!(await confirmDialog(`Eliminare la comunicazione del ${dataIt(c.data)} (valida ${c.valida_anno || c.anno})?`, { title: "Elimina comunicazione", okLabel: "Elimina" }))) return;
    try { await api.delete(`/capitaneria/art68/${c.id}`); load(); } catch { toast.error("Eliminazione non riuscita"); }
  };
  const anni = lista ? [...new Set(lista.map((c) => c.anno))].sort((a, b) => b - a) : [];

  return (
    <div className="space-y-5" data-testid="art68-tab">
      <Art68Promemoria link={false} onPrepara={nuova} />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground max-w-2xl">Segnalazione Certificata di Inizio Attività (ex art. 68 Codice della Navigazione) sul modulo ufficiale compilabile della Capitaneria. La nuova riprende i dati dell'ultima: cambi solo quello che serve.</p>
        <Button onClick={nuova} data-testid="art68-nuova"><Plus className="w-4 h-4 mr-2" /> Nuova comunicazione</Button>
      </div>
      {!lista ? <Loader2 className="w-5 h-5 animate-spin" /> : lista.length === 0 ? (
        <Card className="p-8 text-sm text-muted-foreground" data-testid="art68-vuoto">Nessuna comunicazione salvata. Premi «Nuova comunicazione» per compilare il modulo.</Card>
      ) : anni.map((a) => (
        <Card key={a} className="overflow-hidden" data-testid={`art68-anno-${a}`}>
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 bg-muted/40 border-b">
            <div className="font-semibold flex items-center gap-2"><Archive className="w-4 h-4" /> Anno {a} <span className="text-xs text-muted-foreground font-normal">{lista.filter((c) => c.anno === a).length} comunicazioni</span></div>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" onClick={() => apri(`/capitaneria/art68/anno/${a}/pdf`, `Prosecuzione_art68_${a}.pdf`)} data-testid={`art68-esporta-${a}`}><FileText className="w-4 h-4 mr-1" /> Esporta anno PDF</Button>
              <WhatsAppPdfButton url={`/capitaneria/art68/anno/${a}/pdf`} filename={`Prosecuzione_art68_${a}.pdf`} size="icon" testId={`art68-wa-${a}`} />
            </div>
          </div>
          {lista.filter((c) => c.anno === a).map((c) => (
            <div key={c.id} className="flex flex-wrap items-center gap-3 px-4 py-3 border-t first:border-t-0" data-testid={`art68-riga-${c.id}`}>
              <div className="min-w-0 flex-1">
                <div className="font-medium truncate">{c.societa || c.sottoscritto || "Comunicazione"}</div>
                <div className="text-xs text-muted-foreground">{c.modello === "v2" ? "SCIA" : "Modello precedente"} · del {dataIt(c.data)} · {c.modello === "v2" ? (c.tipo_comunicazione || "—") : (c.variazioni ? "con variazioni" : "nessuna variazione")} · {c.attivita || "—"}</div>
              </div>
              <div className="flex gap-1">
                <Button size="icon" variant="ghost" aria-label="PDF" onClick={() => apri(`/capitaneria/art68/${c.id}/pdf`, `Prosecuzione_art68_${c.anno}.pdf`)} data-testid={`art68-pdf-${c.id}`}><FileText className="w-4 h-4" /></Button>
                <Button size="icon" variant="ghost" aria-label="Duplica" onClick={() => setEditing(v2({ ...ripulisci(c), data: OGGI() }))} data-testid={`art68-duplica-${c.id}`}><Copy className="w-4 h-4" /></Button>
                <Button size="icon" variant="ghost" aria-label="Modifica" onClick={() => setEditing(c)} data-testid={`art68-modifica-${c.id}`}><Pencil className="w-4 h-4" /></Button>
                <Button size="icon" variant="ghost" aria-label="Elimina" className="text-destructive" onClick={() => elimina(c)} data-testid={`art68-elimina-${c.id}`}><Trash2 className="w-4 h-4" /></Button>
              </div>
            </div>
          ))}
        </Card>
      ))}
      <Dialog open={!!editing} onOpenChange={(o) => { if (!o && !pdf.open) setEditing(null); }}>
        <DialogContent className="w-[calc(100vw-1.5rem)] max-w-4xl grid-cols-[minmax(0,1fr)] max-h-[92vh] overflow-y-auto" data-testid="art68-dialog"
          onInteractOutside={(e) => { if (pdf.open) e.preventDefault(); }} onEscapeKeyDown={(e) => { if (pdf.open) e.preventDefault(); }}>
          <DialogHeader>
            <DialogTitle>{editing?.id ? "Modifica" : "Nuova"} · {editing?.modello === "v2" ? "SCIA ex art. 68 C.N." : "Prosecuzione attività art. 68 (modello precedente)"}</DialogTitle>
            <DialogDescription>{editing?.modello === "v2" ? "Tutti i campi del modulo ufficiale: il PDF esce compilato e resta modificabile." : "Alla Capitaneria di Porto – Sezione Tecnica – 57037 Portoferraio"}</DialogDescription>
          </DialogHeader>
          {editing && (editing.modello === "v2" ? <Art68Form f={editing} set={set} /> : <Art68FormV1 f={editing} set={set} />)}
          <DialogFooter className="gap-2 flex-wrap sm:justify-between">
            <Button variant="outline" onClick={anteprima} disabled={saving} data-testid="art68-anteprima"><FileText className="w-4 h-4 mr-2" /> Salva e vedi PDF</Button>
            <Button onClick={async () => { if (await salva()) { toast.success("Salvata in archivio"); setEditing(null); } }} disabled={saving} data-testid="art68-salva">
              {saving ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Archive className="w-4 h-4 mr-2" />} Salva
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <PdfPreviewOverlay open={pdf.open} onClose={() => setPdf((p) => ({ ...p, open: false }))} url={pdf.url} filename={pdf.name} />
    </div>
  );
}
