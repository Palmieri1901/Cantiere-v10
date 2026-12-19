import { isAppDipendentiHost } from "@/lib/appHost";

// Installazione dell'app dipendenti sul telefono (PWA). Riguarda SOLO le pagine dell'app, mai il gestionale.
let promptInstall = null;
const avvisa = () => window.dispatchEvent(new Event("pwa-install-change"));

export const isAppDipendentiPage = () => isAppDipendentiHost() || window.location.pathname.startsWith("/app-dipendente");
export const isIos = () => /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
export const isIosSafari = () => isIos() && !/crios|fxios|edgios|opios|gsa\//i.test(navigator.userAgent);
export const isStandalone = () => window.matchMedia?.("(display-mode: standalone)").matches || window.navigator.standalone === true;
export const getPromptInstall = () => promptInstall;

export async function apriPromptInstall() {
  const evt = promptInstall;
  if (!evt) return "non-disponibile";
  promptInstall = null;
  avvisa();
  await evt.prompt();
  const { outcome } = await evt.userChoice;
  return outcome;
}

const head = (sel, crea) => document.head.querySelector(sel) || document.head.appendChild(crea());
const meta = (name, content) => { head(`meta[name="${name}"]`, () => Object.assign(document.createElement("meta"), { name })).setAttribute("content", content); };
const link = (rel, href, extra = {}) => { const l = head(`link[rel="${rel}"]`, () => Object.assign(document.createElement("link"), { rel })); l.href = href; Object.entries(extra).forEach(([k, v]) => l.setAttribute(k, v)); };

export function setupAppDipendentiPwa() {
  if (!isAppDipendentiPage()) return;
  const suHost = isAppDipendentiHost();
  const scope = suHost ? "/" : "/app-dipendente";
  link("manifest", suHost ? "/manifest-lavori.json" : "/manifest-app-dipendente.json");
  link("apple-touch-icon", "/app-icons/apple-touch-icon-180.png", { sizes: "180x180" });
  link("icon", "/app-icons/icon-192.png", { type: "image/png" });
  meta("apple-mobile-web-app-capable", "yes");
  meta("mobile-web-app-capable", "yes");
  meta("apple-mobile-web-app-title", "GEB Lavori");
  meta("apple-mobile-web-app-status-bar-style", "default");
  meta("application-name", "GEB Lavori");
  document.title = "GEB Lavori";
  // l'evento arriva anche prima che la pagina di accesso sia pronta: lo si conserva qui
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); promptInstall = e; avvisa(); });
  window.addEventListener("appinstalled", () => { promptInstall = null; avvisa(); });
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", async () => {
      try {
        if (!suHost) {  // vecchia registrazione su tutto il sito del gestionale: si limita all'app
          const regs = await navigator.serviceWorker.getRegistrations();
          await Promise.all(regs.filter((r) => new URL(r.scope).pathname === "/").map((r) => r.unregister()));
        }
        await navigator.serviceWorker.register("/sw.js", { scope });
      } catch { /* senza service worker l'app funziona comunque online */ }
    });
  }
}
