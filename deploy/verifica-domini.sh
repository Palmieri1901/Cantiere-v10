#!/usr/bin/env bash
# Controlli dopo un aggiornamento (da lanciare sul server nella cartella deploy):  bash verifica-domini.sh
# 1) updater nel container = deploy/updater/updater.py  2) APP_DOMAIN/DOMAIN risolti da compose e ricevuti dal frontend
# 3) siti configurati da Caddy  4) risposta HTTP dei due domini. Esce con errore se un controllo non passa.
set -u
cd "$(dirname "$0")"
dc() { env -i PATH="$PATH" HOME="${HOME:-/root}" ${DOCKER_HOST:+DOCKER_HOST="$DOCKER_HOST"} docker compose --env-file .env "$@"; }
val() { grep -E "^[[:space:]]*$1=" .env | tail -n1 | cut -d= -f2- | sed -e 's/[[:space:]]#.*$//' -e 's/^["'\'']//' -e 's/["'\'']$//' | xargs; }
errori=0
ko() { echo "ERRORE: $*"; errori=$((errori + 1)); }

repo=$(sha256sum updater/updater.py | cut -d' ' -f1)
attivo=$(dc exec -T updater sha256sum /srv/updater.py 2>/dev/null | cut -d' ' -f1)
[ "$attivo" = "$repo" ] || ko "l'updater in esecuzione (${attivo:-non raggiungibile}) è diverso da updater/updater.py ($repo): lanciare bash ripara-updater.sh"
upd_env=$(dc exec -T updater printenv APP_DOMAIN 2>/dev/null | tr -d '\r')
[ -z "$upd_env" ] || ko "il container updater ha APP_DOMAIN=«$upd_env» (non deve averlo): lanciare bash ripara-updater.sh"

config=$(dc config --format json 2>/dev/null)
caddy=$(dc exec -T frontend wget -qO- http://localhost:2019/config/ 2>/dev/null)
for var in DOMAIN APP_DOMAIN; do
  atteso=$(val "$var")
  if [ -z "$atteso" ] || [[ "$atteso" == :* ]]; then ko "$var in .env non è un dominio: «$atteso»"; continue; fi
  risolto=$(echo "$config" | python3 -c "import sys,json; print(json.load(sys.stdin)['services']['frontend']['environment'].get('$var',''))" 2>/dev/null)
  [ "$risolto" = "$atteso" ] || ko "docker compose risolve $var=«$risolto» invece di «$atteso»"
  ricevuto=$(dc exec -T frontend printenv "$var" 2>/dev/null | tr -d '\r')
  [ "$ricevuto" = "$atteso" ] || ko "il frontend ha $var=«$ricevuto» invece di «$atteso»"
  echo "$caddy" | grep -q "\"$atteso\"" || ko "Caddy non ha configurato il sito $atteso"
  codice=$(dc exec -T frontend wget -qS -O /dev/null --header "Host: $atteso" http://localhost:80/ 2>&1 | awk '/HTTP\//{print $2}' | tail -n1)
  [ "$codice" = "200" ] || ko "$atteso non risponde con l'app (HTTP ${codice:-nessuna risposta})"
done
echo "$caddy" | grep -q '":8080"' && ko "Caddy ha un sito sulla porta :8080"
if [ "$errori" -eq 0 ]; then echo "OK: updater allineato al repository; $(val DOMAIN) e $(val APP_DOMAIN) configurati e raggiungibili"; else exit 1; fi
