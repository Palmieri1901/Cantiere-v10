#!/usr/bin/env bash
# Ricostruisce il gestionale sul PC (installazione senza Docker) dopo il git pull dell'updater.
# Variabili (impostate da installa-aggiornamenti.sh nel servizio systemd):
#   PROJECT_DIR, PC_SERVICES (servizi systemd da riavviare), BACKEND_PIP, FRONTEND_BUILD (1 = yarn build)
# Esito: SOLO il codice di uscita conta. Avvisi su stderr (pip [notice], warning di yarn) non sono errori.
# Ogni errore vero termina con una riga "ERRORE: ..." su stderr che dice fase, comando e codice.
set -Eeuo pipefail
FASE="avvio"
trap 'c=$?; echo "ERRORE: fase «$FASE»: comando «$BASH_COMMAND» terminato con codice $c" >&2' ERR
cd "$PROJECT_DIR"
export PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INPUT=1  # niente "[notice] A new release of pip"
YARN="${YARN:-yarn}"

# Ripete un comando che scarica da internet: un registro momentaneamente giù non deve far fallire l'aggiornamento
riprova() {
  local tentativo=1 attesa="${RIPROVA_PAUSA:-15}"
  until "$@"; do
    if [ "$tentativo" -ge 4 ]; then echo "ERRORE: fase «$FASE»: fallito dopo $tentativo tentativi: $*" >&2; return 1; fi
    echo "== tentativo $tentativo non riuscito (rete o registro non disponibile): riprovo tra ${attesa}s" >&2
    sleep "$attesa"; tentativo=$((tentativo + 1)); attesa=$((attesa * 2))
  done
}

FASE="Dipendenze backend"
echo "== $FASE"
PIP="${BACKEND_PIP:-}"
if [ -z "$PIP" ]; then
  for c in backend/venv/bin/pip backend/.venv/bin/pip venv/bin/pip .venv/bin/pip; do
    if [ -x "$c" ]; then PIP="$c"; break; fi
  done
fi
PIP="${PIP:-pip3}"
riprova "$PIP" install -q --disable-pip-version-check -r backend/requirements.txt --extra-index-url https://d33sy5i8bnduwe.cloudfront.net/simple/
echo "== $FASE: completate"

if [ "${FRONTEND_BUILD:-1}" = "1" ] && [ -f frontend/package.json ]; then
  FASE="Frontend"
  echo "== $FASE"
  cd frontend
  RUN_USER="$(stat -c %U .)"
  come_utente() { if [ "$(id -u)" = "0" ] && [ "$RUN_USER" != "root" ]; then sudo -u "$RUN_USER" -H bash -lc "$1"; else bash -lc "$1"; fi; }
  # Dipendenze reinstallate solo se package.json / yarn.lock sono cambiati (yarn.lock può mancare: non è un errore)
  IMPRONTA="$({ cat package.json; cat yarn.lock 2>/dev/null || true; } | sha256sum | cut -d' ' -f1)"
  SEGNO="node_modules/.geb-dipendenze"
  if [ -d node_modules ] && [ "$(cat "$SEGNO" 2>/dev/null || true)" = "$IMPRONTA" ]; then
    echo "== Dipendenze frontend invariate: installazione saltata"
  else
    FASE="Dipendenze frontend"
    LOCK=""; [ -f yarn.lock ] && LOCK="--frozen-lockfile"
    riprova come_utente "$YARN install $LOCK --network-timeout 600000 --silent"
    come_utente "mkdir -p node_modules && echo '$IMPRONTA' > '$SEGNO'"
  fi
  FASE="Compilazione frontend"
  INIZIO=$(date +%s)
  come_utente "REACT_APP_COMMIT=${APP_COMMIT:-} $YARN build"
  if [ ! -f build/index.html ] || [ "$(stat -c %Y build/index.html)" -lt "$INIZIO" ]; then
    echo "ERRORE: fase «$FASE»: build/index.html non è stato rigenerato" >&2; exit 1
  fi
  echo "== $FASE: completata"
  cd ..
fi

FASE="Riavvio servizi"
echo "== $FASE: ${PC_SERVICES:-nessuno}"
for s in ${PC_SERVICES:-}; do systemctl restart "$s"; done
for s in ${PC_SERVICES:-}; do
  attivo=""
  for _ in $(seq 1 30); do systemctl is-active --quiet "$s" && { attivo=1; break; }; sleep 1; done
  [ -n "$attivo" ] || { echo "ERRORE: fase «$FASE»: il servizio $s non è attivo dopo il riavvio" >&2; systemctl status "$s" --no-pager -n 15 >&2 || true; exit 1; }
  echo "== $s attivo"
done
# Anche l'updater deve girare col codice appena scaricato: riavvio programmato fuori dal suo processo (che sta eseguendo questo script)
if command -v systemd-run >/dev/null 2>&1 && systemctl cat gebnautica-updater.service >/dev/null 2>&1; then
  if systemd-run --quiet --on-active=15 --unit="geb-riavvio-updater-$(date +%s)" systemctl restart gebnautica-updater.service; then
    echo "== Updater: riavvio tra 15 s con il nuovo codice"
  else
    echo "ERRORE: fase «Riavvio updater»: riavvio programmato non riuscito: riavvialo con sudo systemctl restart gebnautica-updater" >&2; exit 1
  fi
fi
echo "== Fatto"
