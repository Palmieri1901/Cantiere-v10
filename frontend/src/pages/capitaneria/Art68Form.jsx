import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";

const Campo = ({ label, children, className = "" }) => (
  <label className={`space-y-1 min-w-0 block ${className}`}>
    <span className="text-xs font-medium text-muted-foreground">{label}</span>
    {children}
  </label>
);

// Allegato 3 – campi del modulo «Prosecuzione attività» art. 68
export default function Art68Form({ f, set }) {
  const t = (k, label, extra = {}) => (
    <Campo label={label} className={extra.className}>
      <Input type={extra.type || "text"} value={f[k] || ""} onChange={(e) => set(k, extra.upper ? e.target.value.toUpperCase() : e.target.value)}
        maxLength={extra.max} className={extra.upper ? "uppercase" : ""} data-testid={`art68-${k.replace(/_/g, "-")}`} />
    </Campo>
  );
  const sezione = (titolo) => <div className="sm:col-span-6 pt-2 text-xs font-semibold uppercase tracking-wider text-primary">{titolo}</div>;
  return (
    <div className="grid grid-cols-1 sm:grid-cols-6 gap-x-4 gap-y-3 min-w-0">
      {sezione("Il sottoscritto")}
      {t("sottoscritto", "Nome e cognome", { className: "sm:col-span-3", upper: true })}
      {t("nato_a", "Nato/a a", { className: "sm:col-span-2", upper: true })}
      {t("nato_prov", "Prov.", { max: 2, upper: true })}
      {t("nato_il", "Il", { type: "date", className: "sm:col-span-2" })}
      {t("residente_a", "Residente a", { className: "sm:col-span-3", upper: true })}
      {t("residente_prov", "Prov.", { max: 2, upper: true })}
      {t("via", "In via", { className: "sm:col-span-3", upper: true })}
      {t("civico", "N°")}
      {t("telefono", "Recapito telefonico", { className: "sm:col-span-2" })}
      {sezione("Società / Ditta")}
      {t("qualita", "In qualità di", { className: "sm:col-span-2" })}
      {t("societa", "Società/Ditta", { className: "sm:col-span-4", upper: true })}
      {t("piva_cf", "P.I./C.F.", { className: "sm:col-span-2", upper: true })}
      {t("sede_legale", "Sede legale a", { className: "sm:col-span-3", upper: true })}
      {t("sede_prov", "Prov.", { max: 2, upper: true })}
      {t("sede_via", "In via", { className: "sm:col-span-4", upper: true })}
      {t("sede_civico", "N°")}
      {t("iscrizione_data", "Iscritto nei registri art. 68 in data", { type: "date", className: "sm:col-span-3" })}
      {sezione("Comunica")}
      {t("attivita", "La prosecuzione dell'attività di", { className: "sm:col-span-6", upper: true })}
      {t("aree", "Da svolgere nell'ambito delle aree", { className: "sm:col-span-6", upper: true })}
      {t("protocollo_n", "Vostro protocollo n°", { className: "sm:col-span-2" })}
      {t("protocollo_data", "In data", { type: "date", className: "sm:col-span-2" })}
      {t("autorizzata_il", "Già autorizzata il giorno", { type: "date", className: "sm:col-span-2" })}
      {t("per_anno", "Per l'anno", { max: 4, className: "sm:col-span-2" })}
      {sezione("Dichiara")}
      <div className="sm:col-span-6 space-y-2" data-testid="art68-variazioni">
        {[[false, "Non sono intervenute variazioni rispetto alla prima iscrizione"], [true, "Sono intervenute variazioni, come da comunicazione in data…"]].map(([val, label]) => (
          <button type="button" key={String(val)} onClick={() => set("variazioni", val)} data-testid={`art68-variazioni-${val ? "si" : "no"}`}
            className={`w-full text-left rounded-md border px-3 py-2 text-sm transition-colors ${f.variazioni === val ? "border-primary bg-primary/5 font-medium" : "hover:bg-muted/50"}`}>
            {f.variazioni === val ? "☒" : "☐"} {label}
          </button>
        ))}
      </div>
      {f.variazioni && t("variazioni_data", "Comunicazione variazioni in data", { type: "date", className: "sm:col-span-2" })}
      {sezione("Firma")}
      {t("luogo", "Luogo", { className: "sm:col-span-2" })}
      {t("data", "Data", { type: "date", className: "sm:col-span-2" })}
      {t("valida_anno", "Valida per tutto l'anno", { max: 4, className: "sm:col-span-2" })}
      <label className="sm:col-span-6 flex items-center gap-2 text-sm">
        <Checkbox checked={f.con_timbro !== false} onCheckedChange={(v) => set("con_timbro", !!v)} data-testid="art68-con-timbro" />
        Metti nel PDF il timbro e la firma salvati nello Scanner
      </label>
    </div>
  );
}
