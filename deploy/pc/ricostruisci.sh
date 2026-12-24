#!/usr/bin/env bash
# Ricostruisce il gestionale sul PC (installazione senza Docker) dopo il git pull dell'updater.
# Variabili (impostate da installa-aggiornamenti.sh nel servizio systemd):
#   PROJECT_DIR, PC_SERVICES (servizi systemd da riavviare), BACKEND_PIP, FRONTEND_BUILD (1 = yarn build)
set -euo pipefail
cd "$PROJECT_DIR"

# Ripete un comando che scarica da internet: un registro momentaneamente giù non deve far fallire l'aggiornamento
riprova() {
  local n=1 attesa=15
  until "$@"; do
    if [ "$n" -ge 4 ]; then echo "ERRORE: fallito dopo $n tentativi: $*" >&2; return 1; fi
    echo "== tentativo $n non riuscito (rete o registro non disponibile): riprovo tra ${attesa}s" >&2
    sleep "$attesa"; n=$((n + 1)); attesa=$((attesa * 2))
  done
}

echo "== Dipendenze backend"
PIP="${BACKEND_PIP:-}"
if [ -z "$PIP" ]; then
  for c in backend/venv/bin/pip backend/.venv/bin/pip venv/bin/pip .venv/bin/pip; do [ -x "$c" ] && PIP="$c" && break; done
fi
PIP="${PIP:-pip3}"
riprova "$PIP" install -q --disable-pip-version-check -r backend/requirements.txt --extra-index-url https://d33sy5i8bnduwe.cloudfront.net/simple/

if [ "${FRONTEND_BUILD:-1}" = "1" ] && [ -f frontend/package.json ]; then
  echo "== Frontend"
  cd frontend
  RUN_USER="$(stat -c %U .)"
  come_utente() { if [ "$(id -u)" = "0" ] && [ "$RUN_USER" != "root" ]; then sudo -u "$RUN_USER" -H bash -lc "$1"; else bash -lc "$1"; fi; }
  # Dipendenze reinstallate solo se package.json / yarn.lock sono cambiati dall'ultima installazione riuscita
  IMPRONTA="$(cat package.json yarn.lock 2>/dev/null | sha256sum | cut -d' ' -f1)"
  SEGNO="node_modules/.geb-dipendenze"
  if [ -d node_modules ] && [ "$(cat "$SEGNO" 2>/dev/null)" = "$IMPRONTA" ]; then
    echo "== Dipendenze frontend invariate: installazione saltata"
  else
    LOCK=""; [ -f yarn.lock ] && LOCK="--frozen-lockfile"
    riprova come_utente "yarn install $LOCK --network-timeout 600000 --silent"
    come_utente "echo '$IMPRONTA' > '$SEGNO'"
  fi
  come_utente "REACT_APP_COMMIT=${APP_COMMIT:-} yarn build"
  cd ..
fi

echo "== Riavvio servizi: ${PC_SERVICES:-nessuno}"
for s in ${PC_SERVICES:-}; do systemctl restart "$s"; done
# Anche l'updater deve girare col codice appena scaricato: riavvio programmato fuori dal suo processo (che sta eseguendo questo script)
if command -v systemd-run >/dev/null 2>&1 && systemctl cat gebnautica-updater.service >/dev/null 2>&1; then
  systemd-run --quiet --on-active=15 --unit="geb-riavvio-updater-$(date +%s)" systemctl restart gebnautica-updater.service \
    && echo "== Updater: riavvio tra 15 s con il nuovo codice" || echo "== Updater: riavvio programmato non riuscito (riavvialo a mano)" >&2
fi
echo "== Fatto"
