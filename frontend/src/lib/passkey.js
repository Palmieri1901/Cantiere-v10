import { startAuthentication, startRegistration } from "@simplewebauthn/browser";

export const isMobile = () => !!navigator.userAgentData?.mobile || /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Macintosh/.test(navigator.userAgent));
export const supportaBiometria = () => !!(window.PublicKeyCredential && navigator.credentials && window.isSecureContext);

export const deviceId = () => {
  let id = localStorage.getItem("geb_device_id");
  if (!id) { id = crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`; localStorage.setItem("geb_device_id", id); }
  return id;
};
const deviceNome = () => { const ua = navigator.userAgent; return /iPhone/.test(ua) ? "iPhone" : /iPad/.test(ua) ? "iPad" : /Android/.test(ua) ? "Android" : "Telefono"; };

// client = istanza axios (api o mobileApi()), base = "/webauthn"
export async function statoBiometria(client, base = "/webauthn") {
  const r = await client.get(`${base}/status`, { params: { device_id: deviceId() } });
  return r.data;
}

// Nome e messaggio reali di un errore WebAuthn (SimpleWebAuthn aggiunge un codice), per mostrarli all'utente
const SPIEGAZIONI = {
  InvalidStateError: "su questo telefono esiste già una passkey registrata per questo accesso",
  NotAllowedError: "richiesta annullata o scaduta",
  NotSupportedError: "il telefono non supporta questo tipo di passkey",
  SecurityError: "indirizzo del sito non valido per le passkey",
  AbortError: "richiesta interrotta",
  ConstraintError: "verifica dell'identità (impronta/sequenza) non disponibile",
  UnknownError: "errore del gestore delle passkey del telefono",
  NotReadableError: "errore del gestore delle passkey del telefono",
};
export function descriviErrore(e) {
  if (e?.response) return `${e.response.data?.detail || "errore del server"} (HTTP ${e.response.status})`;
  const nome = e?.cause?.name || e?.name || "Errore";
  const msg = e?.cause?.message || e?.message || "";
  return `${SPIEGAZIONI[nome] ? `${SPIEGAZIONI[nome]} — ` : ""}${nome}${e?.code ? ` [${e.code}]` : ""}: ${msg}`.trim();
}

const segnala = (client, base, fase, e) => client.post(`${base}/diagnostica`, {
  fase, nome: e?.cause?.name || e?.name || "", codice: e?.code || "", messaggio: e?.cause?.message || e?.message || "", user_agent: navigator.userAgent,
}).catch(() => {});

export async function registraBiometria(client, base = "/webauthn") {
  const o = await client.post(`${base}/register/options`, { device_id: deviceId() });
  let att;
  try {
    att = await startRegistration({ optionsJSON: typeof o.data === "string" ? JSON.parse(o.data) : o.data });
  } catch (e) {
    segnala(client, base, "registrazione", e);
    throw e;
  }
  await client.post(`${base}/register/complete`, { ...att, device_id: deviceId(), device_nome: deviceNome() });
}

export async function sbloccaBiometria(client, base = "/webauthn") {
  const o = await client.post(`${base}/unlock/options`, { device_id: deviceId() });
  let ass;
  try {
    ass = await startAuthentication({ optionsJSON: typeof o.data === "string" ? JSON.parse(o.data) : o.data });
  } catch (e) {
    segnala(client, base, "sblocco", e);
    throw e;
  }
  await client.post(`${base}/unlock/complete`, { ...ass, device_id: deviceId() });
}

export async function registraImpronta(client, nome) {
  const o = await client.post("/webauthn/impronte/options");
  const att = await startRegistration({ optionsJSON: typeof o.data === "string" ? JSON.parse(o.data) : o.data });
  await client.post("/webauthn/impronte/complete", { ...att, device_id: deviceId(), device_nome: nome || deviceNome() });
}

// Recupero password con impronta (senza login): restituisce la risposta di login
export async function recuperaConImpronta(client, newPassword) {
  const o = await client.post("/webauthn/recupero/options");
  const ass = await startAuthentication({ optionsJSON: typeof o.data === "string" ? JSON.parse(o.data) : o.data });
  const r = await client.post("/webauthn/recupero/complete", { ...ass, device_id: deviceId(), new_password: newPassword });
  return r.data;
}

const KEY = "geb_sbloccato";
export const isSbloccato = () => sessionStorage.getItem(KEY) === "1";
export const segnaSbloccato = () => sessionStorage.setItem(KEY, "1");
export const resetSblocco = () => sessionStorage.removeItem(KEY);
