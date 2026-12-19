import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Download, Share, SquarePlus, MoreVertical, CheckCircle2 } from "lucide-react";
import { apriPromptInstall, getPromptInstall, isIos, isIosSafari, isStandalone } from "@/lib/pwaApp";
import { mobileStore } from "@/lib/mobileStore";

const Passo = ({ n, children, testId }) => (
  <li className="flex gap-3 items-start" data-testid={testId}><span className="w-6 h-6 rounded-full bg-primary text-primary-foreground text-xs grid place-items-center shrink-0">{n}</span><span className="pt-0.5">{children}</span></li>
);

const IstruzioniIos = ({ collegato }) => (
  <ol className="space-y-3 text-sm" data-testid="istruzioni-ios">
    {!isIosSafari() && <li className="text-amber-800 bg-amber-50 border border-amber-200 rounded-md p-2 text-xs" data-testid="ios-apri-safari">Se non vedi la voce, apri questa pagina con <b>Safari</b>.</li>}
    {!collegato && <li className="text-amber-800 bg-amber-50 border border-amber-200 rounded-md p-2 text-xs" data-testid="ios-entra-prima">Consiglio: <b>entra prima con la tua chiave</b> qui in Safari, poi aggiungi l'icona: così l'app si apre già collegata.</li>}
    <Passo n={1} testId="ios-passo-1">Tocca <b>Condividi</b> <Share className="inline w-4 h-4 -mt-1 text-primary" /> (in basso, oppure in alto su iPad).</Passo>
    <Passo n={2} testId="ios-passo-2">Scorri e tocca <b>Aggiungi alla schermata Home</b> <SquarePlus className="inline w-4 h-4 -mt-1 text-primary" />.</Passo>
    <Passo n={3} testId="ios-passo-3">Tocca <b>Aggiungi</b> in alto a destra: l'icona <b>GEB Lavori</b> compare nella schermata Home.</Passo>
    <li className="text-xs text-muted-foreground" data-testid="ios-nota-collegamento">Con iOS 17.2 o successivo l'app aggiunta si apre già collegata alla tua chiave (per 7 giorni dall'ultimo accesso in Safari). Con iOS più vecchi, alla prima apertura dall'icona inserisci la chiave una sola volta.</li>
  </ol>
);

const IstruzioniAndroid = () => (
  <ol className="space-y-3 text-sm" data-testid="istruzioni-android">
    <Passo n={1} testId="android-passo-1">Apri il menu di Chrome <MoreVertical className="inline w-4 h-4 -mt-1 text-primary" /> in alto a destra.</Passo>
    <Passo n={2} testId="android-passo-2">Tocca <b>Installa app</b> (o <b>Aggiungi a schermata Home</b> → <b>Installa</b>).</Passo>
    <li className="text-xs text-muted-foreground">Se la voce non c'è, l'app potrebbe essere già installata: cerca l'icona <b>GEB Lavori</b> tra le app.</li>
  </ol>
);

// Pulsante «Installa sul telefono»: Android/Chrome apre l'installazione nativa, iPhone mostra i passaggi di Safari
export function InstallaApp({ compatto = false }) {
  const [pronto, setPronto] = useState(!!getPromptInstall());
  const [aperto, setAperto] = useState(false);
  const [installata, setInstallata] = useState(false);
  useEffect(() => {
    const h = () => setPronto(!!getPromptInstall());
    const fatto = () => setInstallata(true);
    window.addEventListener("pwa-install-change", h);
    window.addEventListener("appinstalled", fatto);
    return () => { window.removeEventListener("pwa-install-change", h); window.removeEventListener("appinstalled", fatto); };
  }, []);
  if (isStandalone()) return null;
  const installa = async () => {
    if (pronto && !isIos()) {
      const esito = await apriPromptInstall();
      if (esito === "accepted") setInstallata(true);
      return;
    }
    setAperto(true);
  };
  return (
    <div className={compatto ? "" : "mt-6 p-4 rounded-lg border border-dashed border-border bg-muted/30 text-xs text-muted-foreground space-y-2"} data-testid="install-box">
      {!compatto && <div className="font-semibold text-foreground flex items-center gap-1.5"><Download className="w-3.5 h-3.5" /> Icona sul telefono</div>}
      {installata ? (
        <div className="flex items-center gap-2 text-emerald-700 text-sm" data-testid="install-fatta"><CheckCircle2 className="w-4 h-4" /> App installata: aprila dall'icona GEB Lavori.</div>
      ) : (
        <Button size="sm" variant={compatto ? "outline" : "default"} className={`w-full ${compatto ? "" : "bg-primary hover:bg-primary/90"}`} onClick={installa} data-testid="btn-installa-app">
          <Download className="w-4 h-4 mr-2" /> Installa sul telefono
        </Button>
      )}
      <Dialog open={aperto} onOpenChange={setAperto}>
        <DialogContent className="max-w-sm" data-testid="install-dialog">
          <DialogHeader>
            <DialogTitle>Installa GEB Lavori</DialogTitle>
            <DialogDescription>Aggiungi l'icona alla schermata principale per aprire l'app direttamente.</DialogDescription>
          </DialogHeader>
          {isIos() ? <IstruzioniIos collegato={!!mobileStore.getKey()} /> : <IstruzioniAndroid />}
          <Button variant="outline" onClick={() => setAperto(false)} data-testid="install-dialog-chiudi">Ho capito</Button>
        </DialogContent>
      </Dialog>
    </div>
  );
}
