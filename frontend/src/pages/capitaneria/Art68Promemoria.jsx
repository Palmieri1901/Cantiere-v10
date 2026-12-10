import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { CalendarClock } from "lucide-react";

// Avviso di dicembre: comunicazione art. 68 per l'anno nuovo da fare entro il 31/12
export const Art68Promemoria = ({ link = true, onPrepara, className = "" }) => {
  const [s, setS] = useState(null);
  useEffect(() => { api.get("/capitaneria/art68/promemoria").then((r) => setS(r.data)).catch(() => {}); }, []);
  if (!s?.mostra) return null;
  const testo = s.ritardo
    ? <>La comunicazione per il <b>{s.anno}</b> andava fatta entro il <b>{s.scadenza}</b>: risulta ancora mancante.</>
    : <>Entro il <b>{s.scadenza}</b> va fatta la comunicazione valida per il <b>{s.anno}</b> ({s.giorni === 0 ? "scade oggi" : s.giorni === 1 ? "manca 1 giorno" : `mancano ${s.giorni} giorni`}).</>;
  const btn = <Button size="sm" className="bg-amber-600 hover:bg-amber-700 text-white shrink-0 w-full sm:w-auto" onClick={onPrepara} data-testid="art68-promemoria-btn">Prepara ora</Button>;
  return (
    <div className={`flex flex-col sm:flex-row items-stretch sm:items-center gap-3 rounded-lg border-2 border-amber-400 bg-amber-50 px-4 py-3 text-amber-900 ${className}`} data-testid="art68-promemoria">
      <CalendarClock className="w-5 h-5 shrink-0 text-amber-600 hidden sm:block" />
      <div className="flex-1 text-sm">
        <div className="font-semibold">Promemoria Capitaneria · Prosecuzione attività art. 68</div>
        <div>{testo}</div>
      </div>
      {link ? <Link to="/capitaneria?tab=art68" className="shrink-0">{btn}</Link> : btn}
    </div>
  );
};
