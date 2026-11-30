import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { toast } from "sonner";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { confirmDialog } from "@/components/ConfirmDialog";
import { PdfPreviewOverlay } from "@/components/PdfPreviewOverlay";
import { WhatsAppPdfButton } from "@/components/WhatsAppPdfButton";
import { openBlob } from "@/pages/ddt/common";
import { FileText, Pencil, Plus, Trash2, Loader2 } from "lucide-react";
import { fmt } from "./common";
import VenditaDialog from "./VenditaDialog";
import VenditeRiepilogo from "./VenditeRiepilogo";

const ORA = new Date().getFullYear();
const dataIt = (d) => d.split("-").reverse().join("/");

// Registro vendite motori diviso per anno, con report ricavi
export default function VenditeTab() {
  const [anno, setAnno] = useState(ORA);
  const [anni, setAnni] = useState([]);
  const [dati, setDati] = useState(null);
  const [modelli, setModelli] = useState([]);
  const [iva, setIva] = useState(22);
  const [edit, setEdit] = useState(null);
  const [pdf, setPdf] = useState({ url: null, open: false, busy: false });
  const load = async (a = anno) => {
    try {
      const [r, y] = await Promise.all([api.get("/suzuki/vendite", { params: { anno: a } }), api.get("/suzuki/vendite/anni")]);
      setDati(r.data); setAnni(y.data);
    } catch { toast.error("Errore caricamento vendite"); }
  };
  useEffect(() => { load(anno); /* eslint-disable-next-line */ }, [anno]);
  useEffect(() => {
    api.get("/suzuki/modelli").then((r) => setModelli(r.data)).catch(() => {});
    api.get("/cantiere").then((r) => setIva(Number(r.data?.iva_percentuale) || 22)).catch(() => {});
  }, []);
  const minimo = Math.min(ORA, anno, ...anni.map((x) => x.anno));
  const elencoAnni = Array.from({ length: ORA + 1 - minimo + 1 }, (_, i) => ORA + 1 - i);
  const elimina = async (v) => {
    if (!(await confirmDialog(`Eliminare la vendita del motore ${v.modello} (matricola ${v.matricola})?`, { title: "Elimina vendita", okLabel: "Elimina" }))) return;
    try { await api.delete(`/suzuki/vendite/${v.id}`); load(); } catch { toast.error("Eliminazione non riuscita"); }
  };
  const apriPdf = async () => {
    setPdf((p) => ({ ...p, busy: true }));
    try { await openBlob(api, "get", `/suzuki/vendite/report.pdf?anno=${anno}`, null, (u) => setPdf((p) => ({ ...p, url: typeof u === "function" ? u(p.url) : u })), (o) => setPdf((p) => ({ ...p, open: o }))); }
    catch { toast.error("PDF non generato"); } finally { setPdf((p) => ({ ...p, busy: false })); }
  };
  return (
    <div className="space-y-5" data-testid="vendite-tab">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex flex-wrap gap-1.5" data-testid="vendite-anni">
          {elencoAnni.map((a) => {
            const n = anni.find((x) => x.anno === a)?.n;
            return <Button key={a} size="sm" variant={a === anno ? "default" : "outline"} onClick={() => setAnno(a)} data-testid={`vendite-anno-${a}`}>{a}{n ? ` · ${n}` : ""}</Button>;
          })}
        </div>
        <div className="flex flex-wrap gap-2 sm:ml-auto">
          <Button onClick={() => setEdit({})} data-testid="btn-nuova-vendita"><Plus className="w-4 h-4 mr-2" /> Registra vendita</Button>
          <Button variant="outline" onClick={apriPdf} disabled={pdf.busy} data-testid="btn-report-vendite-pdf">
            {pdf.busy ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <FileText className="w-4 h-4 mr-2" />} Report PDF
          </Button>
          <WhatsAppPdfButton url={`/suzuki/vendite/report.pdf?anno=${anno}`} filename={`Report_vendite_Suzuki_${anno}.pdf`} size="icon" testId="wa-report-vendite" />
        </div>
      </div>
      {!dati ? <Loader2 className="w-5 h-5 animate-spin" /> : (
        <>
          <VenditeRiepilogo r={dati.riepilogo} />
          <Card className="overflow-x-auto" data-testid="vendite-elenco">
            {dati.vendite.length === 0 ? (
              <p className="p-6 text-sm text-muted-foreground" data-testid="vendite-vuoto">Nessun motore venduto nel {anno}. Premi «Registra vendita» per aggiungerne uno.</p>
            ) : (
              <table className="w-full text-sm min-w-[760px] [&_td.font-mono-num]:whitespace-nowrap">
                <thead className="bg-muted/40 text-xs uppercase tracking-wider text-muted-foreground">
                  <tr>{["Data", "Motore", "Matricola", "Listino", "Vendita", "Ricavo", ""].map((h, i) => <th key={i} className={`px-3 py-2 ${i > 2 ? "text-right" : "text-left"}`}>{h}</th>)}</tr>
                </thead>
                <tbody>
                  {dati.vendite.map((v) => (
                    <tr key={v.id} className="border-t" data-testid={`vendita-riga-${v.id}`}>
                      <td className="px-3 py-2 whitespace-nowrap">{dataIt(v.data)}</td>
                      <td className="px-3 py-2">{v.modello}{v.note && <div className="text-xs text-muted-foreground">{v.note}</div>}</td>
                      <td className="px-3 py-2 font-mono-num">{v.matricola}</td>
                      <td className="px-3 py-2 text-right font-mono-num text-muted-foreground">{fmt(v.prezzo_pubblico)}</td>
                      <td className="px-3 py-2 text-right font-mono-num">{fmt(v.prezzo_vendita)}</td>
                      <td className={`px-3 py-2 text-right font-mono-num font-semibold ${v.ricavo < 0 ? "text-destructive" : "text-emerald-700"}`}>{fmt(v.ricavo)}</td>
                      <td className="px-2 py-2 text-right whitespace-nowrap">
                        <Button size="icon" variant="ghost" onClick={() => setEdit(v)} aria-label="Modifica" data-testid={`vendita-modifica-${v.id}`}><Pencil className="w-4 h-4" /></Button>
                        <Button size="icon" variant="ghost" onClick={() => elimina(v)} aria-label="Elimina" className="text-destructive" data-testid={`vendita-elimina-${v.id}`}><Trash2 className="w-4 h-4" /></Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </>
      )}
      <VenditaDialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)} vendita={edit?.id ? edit : null} anno={anno} modelli={modelli} iva={iva}
        onSaved={(a) => { if (Number(a) !== anno) setAnno(Number(a)); else load(); }} />
      <PdfPreviewOverlay open={pdf.open} onClose={() => setPdf((p) => ({ ...p, open: false }))} url={pdf.url} filename={`Report_vendite_Suzuki_${anno}.pdf`} />
    </div>
  );
}
