import { InviaFatturazioneButton } from "@/components/InviaFatturazioneButton";
import ConteggioUnico from "@/pages/cliente-form/ConteggioUnico";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { API } from "@/lib/api";
import { FileText, Anchor, StickyNote } from "lucide-react";

const SOSTA_LABEL = {
  dentro: "Al coperto",
  fuori: "Su piazzale (fuori)",
  fuori_sede: "Fuori sede",
  temporanea: "Temporanea",
};

export default function ClienteDettaglio({ open, onOpenChange, cliente }) {
  if (!cliente) return null;
  const c = cliente;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto" data-testid="cliente-dettaglio">
        <DialogHeader>
          <DialogTitle className="font-display text-2xl flex items-center gap-2">
            <Anchor className="w-5 h-5 text-primary" />
            {c.tipo_soggetto === "azienda" && c.ragione_sociale ? c.ragione_sociale : `${c.cognome} ${c.nome}`}
          </DialogTitle>
          <DialogDescription>
            {c.tipo_soggetto === "azienda" && c.ragione_sociale && <span className="block text-xs" data-testid="dettaglio-fiscale">Rif. {c.cognome} {c.nome}{c.partita_iva ? ` · P.IVA ${c.partita_iva}` : ""}{c.codice_sdi ? ` · SDI ${c.codice_sdi}` : ""}{c.pec ? ` · PEC ${c.pec}` : ""}</span>}
            Conteggio dettagliato dei costi annuali. Anno <b>{c.anno}</b>.
          </DialogDescription>
        </DialogHeader>

        {/* Info sintesi */}
        <div className="grid grid-cols-2 gap-3 pt-2">
          <div className="p-3 rounded-md bg-muted/40 border border-border">
            <div className="label-mini mb-1">Imbarcazione</div>
            <div className="text-sm"><b>{c.tipo_barca || "—"}</b></div>
            <div className="text-xs text-muted-foreground">Lunghezza: {c.lunghezza} m</div>
            {c.posto_barca && (
              <div className="text-xs text-muted-foreground">Posto #{String(c.posto_barca).padStart(3, "0")}</div>
            )}
          </div>
          <div className="p-3 rounded-md bg-muted/40 border border-border">
            <div className="label-mini mb-1">Sosta</div>
            <Badge variant="outline" className="text-xs">{SOSTA_LABEL[c.tipo_sosta] || c.tipo_sosta}</Badge>
            {c.tipo_sosta === "temporanea" && (
              <div className="text-xs text-muted-foreground mt-1">Giorni: {c.giorni_sosta_temporanea || 0}</div>
            )}
            {c.pagato && <div className="text-xs text-emerald-700 mt-1">Pagato {c.data_pagamento ? `il ${c.data_pagamento}` : ""}</div>}
            {!c.pagato && <div className="text-xs text-amber-700 mt-1">Non pagato</div>}
          </div>
        </div>
        {c.memo && (
          <div className="mt-3 p-3 rounded-md border border-amber-300 bg-amber-50 text-amber-950" data-testid="dettaglio-memo">
            <div className="label-mini mb-1 flex items-center gap-1.5 text-amber-800"><StickyNote className="w-3.5 h-3.5" /> Memo</div>
            <div className="text-sm whitespace-pre-wrap">{c.memo}</div>
          </div>
        )}

        <Separator className="my-4" />

        <ConteggioUnico clienteId={c.id} aggiornato={c.updated_at} />

        <DialogFooter className="mt-4 flex-col sm:flex-row gap-2">
          <InviaFatturazioneButton tipo="cliente" id={c.id} anno={c.anno} nome={`${c.cognome} ${c.nome}`} variant="outline" size="default" />
          <Button variant="outline" asChild data-testid="btn-dettaglio-pdf">
            <a href={`${API}/clienti/${c.id}/preventivo.pdf`} download target="_blank" rel="noreferrer">
              <FileText className="w-4 h-4 mr-2" /> Scarica preventivo PDF
            </a>
          </Button>
          <Button onClick={() => onOpenChange(false)} data-testid="btn-dettaglio-chiudi">Chiudi</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
