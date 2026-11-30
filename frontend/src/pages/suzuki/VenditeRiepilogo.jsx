import { Card } from "@/components/ui/card";
import { fmt } from "./common";

const Box = ({ label, value, testId, tono = "" }) => (
  <Card className="p-4" data-testid={testId}>
    <div className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">{label}</div>
    <div className={`mt-1 text-lg sm:text-xl font-semibold font-mono-num whitespace-nowrap ${tono}`}>{value}</div>
  </Card>
);

// Totali dell'anno e tabella per mese
export default function VenditeRiepilogo({ r }) {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Box label="Motori venduti" value={r.n} testId="vendite-tot-n" />
        <Box label="Fatturato (IVA incl.)" value={fmt(r.fatturato)} testId="vendite-tot-fatturato" />
        <Box label="Ricavo" value={fmt(r.ricavo)} testId="vendite-tot-ricavo" tono={r.ricavo < 0 ? "text-destructive" : "text-emerald-700"} />
        <Box label="Margine sull'imponibile" value={`${Number(r.margine_perc).toLocaleString("it-IT")}%`} testId="vendite-tot-margine" />
      </div>
      {r.mesi.length > 0 && (
        <Card className="overflow-x-auto" data-testid="vendite-mesi">
          <table className="w-full text-sm min-w-[560px] whitespace-nowrap">
            <thead className="bg-muted/40 text-xs uppercase tracking-wider text-muted-foreground">
              <tr>{["Mese", "Motori", "Fatturato", "Imponibile", "Costo netto", "Ricavo"].map((h, i) => <th key={h} className={`px-3 py-2 ${i ? "text-right" : "text-left"}`}>{h}</th>)}</tr>
            </thead>
            <tbody>
              {r.mesi.map((m) => (
                <tr key={m.mese} className="border-t" data-testid={`vendite-mese-${m.mese}`}>
                  <td className="px-3 py-2">{m.nome}</td>
                  <td className="px-3 py-2 text-right font-mono-num">{m.n}</td>
                  <td className="px-3 py-2 text-right font-mono-num">{fmt(m.fatturato)}</td>
                  <td className="px-3 py-2 text-right font-mono-num">{fmt(m.imponibile)}</td>
                  <td className="px-3 py-2 text-right font-mono-num">{fmt(m.costo - m.contributo)}</td>
                  <td className="px-3 py-2 text-right font-mono-num font-semibold">{fmt(m.ricavo)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
