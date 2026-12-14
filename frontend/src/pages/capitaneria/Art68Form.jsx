import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Checkbox } from "@/components/ui/checkbox";

const Campo = ({ label, children, className = "" }) => (
  <label className={`space-y-1 min-w-0 block ${className}`}>
    <span className="text-xs font-medium text-muted-foreground">{label}</span>
    {children}
  </label>
);

const Scelta = ({ value, set, opzioni, testId }) => (
  <div className="flex flex-col sm:flex-row gap-2" data-testid={testId}>
    {opzioni.map(([val, label]) => (
      <button type="button" key={val} onClick={() => set(value === val ? "" : val)} data-testid={`${testId}-${val.replace(/\s+/g, "-").toLowerCase()}`}
        className={`flex-1 text-left rounded-md border px-3 py-2 text-sm transition-colors ${value === val ? "border-primary bg-primary/5 font-medium" : "hover:bg-muted/50"}`}>
        {value === val ? "◉" : "○"} {label}
      </button>
    ))}
  </div>
);

// Data scritta a mano gg/mm/aaaa (le barre si aggiungono da sole); accetta anche date salvate come aaaa-mm-gg
const aIt = (v) => (/^\d{4}-\d{2}-\d{2}/.test(v || "") ? v.slice(0, 10).split("-").reverse().join("/") : v || "");
const maschera = (v) => {
  const n = v.replace(/\D/g, "").slice(0, 8);
  return [n.slice(0, 2), n.slice(2, 4), n.slice(4, 8)].filter(Boolean).join("/");
};

// Segnalazione Certificata di Inizio Attività (ex art. 68 C.N.) – stessi campi del PDF compilabile della Capitaneria
export default function Art68Form({ f, set }) {
  const t = (k, label, extra = {}) => (
    <Campo label={label} className={extra.className}>
      {extra.nascita ? (
        <Input inputMode="numeric" placeholder="gg/mm/aaaa" value={aIt(f[k])} onChange={(e) => set(k, maschera(e.target.value))} maxLength={10} className="font-mono-num" data-testid={`art68-${k.replace(/_/g, "-")}`} />
      ) : (
        <Input type={extra.type || "text"} value={f[k] || ""} onChange={(e) => set(k, extra.upper ? e.target.value.toUpperCase() : e.target.value)}
          maxLength={extra.max} className={extra.upper ? "uppercase" : ""} data-testid={`art68-${k.replace(/_/g, "-")}`} />
      )}
    </Campo>
  );
  const sezione = (titolo) => <div className="sm:col-span-6 pt-3 text-xs font-semibold uppercase tracking-wider text-primary">{titolo}</div>;
  const persona = (pre, titolo) => (
    <>
      {t(`${pre}_nome`, `${titolo} · cognome e nome`, { className: "sm:col-span-3", upper: true })}
      {t(`${pre}_nato_a`, "Nato/a a", { className: "sm:col-span-1", upper: true })}
      {t(`${pre}_prov`, "Prov.", { max: 2, upper: true })}
      {t(`${pre}_nato_il`, "Il", { nascita: true })}
    </>
  );
  return (
    <div className="grid grid-cols-1 sm:grid-cols-6 gap-x-4 gap-y-3 min-w-0">
      {t("autorita", "All'Autorità marittima di", { className: "sm:col-span-3", upper: true })}
      {sezione("Il/La sottoscritto/a")}
      {t("sottoscritto", "Cognome e nome", { className: "sm:col-span-3", upper: true })}
      {t("codice_fiscale", "Codice fiscale", { className: "sm:col-span-3", upper: true, max: 16 })}
      {t("nato_a", "Nato/a a", { className: "sm:col-span-3", upper: true })}
      {t("nato_prov", "Prov.", { max: 2, upper: true })}
      {t("nato_il", "Il", { nascita: true, className: "sm:col-span-2" })}
      {t("residente_a", "Residente a", { className: "sm:col-span-2", upper: true })}
      {t("residente_prov", "Prov.", { max: 2, upper: true })}
      {t("via", "Via/piazza", { className: "sm:col-span-2", upper: true })}
      {t("civico", "N.")}
      <Campo label="In qualità di" className="sm:col-span-6">
        <Scelta value={(f.qualita || "").toLowerCase()} set={(v) => set("qualita", v)} opzioni={[["titolare", "Titolare"], ["legale rappresentante", "Legale rappresentante"]]} testId="art68-qualita" />
      </Campo>
      {sezione("Società / ditta")}
      {t("societa", "Società/ditta", { className: "sm:col-span-4", upper: true })}
      {t("piva_cf", "P.IVA/CF", { className: "sm:col-span-2", upper: true })}
      {t("sede_legale", "Sede legale in", { className: "sm:col-span-3", upper: true })}
      {t("sede_prov", "Prov.", { max: 2, upper: true })}
      {t("sede_via", "Via/piazza", { className: "sm:col-span-2", upper: true })}
      {t("sede_civico", "N.")}
      {t("telefono", "Telefono", { className: "sm:col-span-2" })}
      {t("email", "Email", { className: "sm:col-span-3", type: "email" })}
      {t("pec", "PEC", { className: "sm:col-span-3", type: "email" })}
      {sezione("Comunica")}
      <div className="sm:col-span-6">
        <Scelta value={f.tipo_comunicazione || ""} set={(v) => set("tipo_comunicazione", v)} opzioni={[["inizio", "L'inizio dell'attività continuativa/occasionale"], ["rinnovo", "Il rinnovo dell'attività continuativa/occasionale"]]} testId="art68-tipo" />
      </div>
      <Campo label="Relativa a (tipo di attività da svolgere)" className="sm:col-span-6">
        <Textarea rows={2} value={f.attivita || ""} onChange={(e) => set("attivita", e.target.value.toUpperCase())} className="uppercase" data-testid="art68-attivita" />
      </Campo>
      {t("ora_inizio", "A partire dalle ore", { type: "time" })}
      {t("data_inizio", "Del giorno", { type: "date", className: "sm:col-span-2" })}
      {t("porto", "Nell'ambito del porto di", { className: "sm:col-span-3", upper: true })}
      {sezione("Dichiara")}
      <Campo label="Procedimenti antimafia pendenti (solo se presenti: nominativi e situazione)" className="sm:col-span-6">
        <Textarea rows={2} value={f.procedimenti_antimafia || ""} onChange={(e) => set("procedimenti_antimafia", e.target.value)} data-testid="art68-procedimenti-antimafia" />
      </Campo>
      <Campo label="Procedimenti penali pendenti (solo se presenti: nominativi e casellari)" className="sm:col-span-6">
        <Textarea rows={2} value={f.procedimenti_penali || ""} onChange={(e) => set("procedimenti_penali", e.target.value)} data-testid="art68-procedimenti-penali" />
      </Campo>
      <div className="sm:col-span-6">
        <Scelta value={f.sicurezza || ""} set={(v) => set("sicurezza", v)} testId="art68-sicurezza"
          opzioni={[["A", "sub A – ho adempiuto agli obblighi di sicurezza (D.Lgs. 81/2008) e nominato RSPP, medico e RLS"], ["B", "sub B – non sono soggetto alla suddetta normativa"]]} />
      </div>
      {f.sicurezza === "A" && (
        <>
          {persona("rspp", "RSPP")}
          {persona("medico", "Medico competente")}
          {persona("rls", "RLS")}
        </>
      )}
      {sezione("Firma")}
      {t("luogo", "Luogo", { className: "sm:col-span-2" })}
      {t("data", "Data", { type: "date", className: "sm:col-span-2" })}
      {t("valida_anno", "Anno di riferimento (archivio)", { max: 4, className: "sm:col-span-2" })}
      <label className="sm:col-span-6 flex items-center gap-2 text-sm">
        <Checkbox checked={f.con_timbro !== false} onCheckedChange={(v) => set("con_timbro", !!v)} data-testid="art68-con-timbro" />
        Metti nel PDF il timbro e la firma salvati nello Scanner
      </label>
    </div>
  );
}
