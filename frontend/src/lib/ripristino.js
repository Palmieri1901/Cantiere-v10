import { api } from "./api";

const PEZZO = 4 * 1024 * 1024;
const attendi = (ms) => new Promise((r) => setTimeout(r, ms));

// Invia il backup a pezzi e segue il ripristino sul server: nessun limite di tempo o dimensione
export async function ripristinaBackup(data, onFase) {
  const blob = new Blob([JSON.stringify(data)], { type: "application/json" });
  const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
  const tot = Math.max(1, Math.ceil(blob.size / PEZZO));
  for (let i = 0; i < tot; i++) {
    onFase?.(`Invio file ${Math.round(((i + 1) / tot) * 100)}%`);
    await api.post(`/restore/pezzo?upload_id=${id}&indice=${i}`, blob.slice(i * PEZZO, (i + 1) * PEZZO), { headers: { "Content-Type": "application/octet-stream" }, timeout: 300000 });
  }
  await api.post(`/restore/avvia?upload_id=${id}`);
  for (;;) {
    await attendi(1500);
    const { data: s } = await api.get(`/restore/stato?upload_id=${id}`);
    onFase?.(s.fase);
    if (s.stato === "finito") return s.restored;
    if (s.stato === "errore") throw new Error(s.messaggio || "Ripristino non riuscito");
  }
}

export const erroreRipristino = (e) => e?.response?.data?.detail || e?.message || "Errore durante il ripristino";
