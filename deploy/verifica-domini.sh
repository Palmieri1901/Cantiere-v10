#!/usr/bin/env bash
# Controllo dei due domini dopo un aggiornamento (da lanciare sul server nella cartella deploy):
#   bash verifica-domini.sh
# Confronta deploy/.env con le variabili del frontend e con i siti configurati da Caddy, poi prova a caricare le pagine.
set -u
cd "$(dirname "$0")"
val() { grep -E "^[[:space:]]*$1=" .env | tail -n1 | cut -d= -f2- | sed -e 's/[[:space:]]#.*$//' -e 's/^["'\'']//' -e 's/["'\'']$//' | xargs; }
errori=0
ko() { echo "ERRORE: $*"; errori=$((errori + 1)); }
caddy=$(docker compose --env-file .env exec -T frontend wget -qO- http://localhost:2019/config/ 2>/dev/null)
for var in DOMAIN APP_DOMAIN; do
  atteso=$(val "$var")
  ricevuto=$(docker compose --env-file .env exec -T frontend printenv "$var" 2>/dev/null | tr -d '\r')
  if [ -z "$atteso" ] || [[ "$atteso" == :* ]]; then ko "$var in .env non è un dominio: «$atteso»"; continue; fi
  [ "$ricevuto" = "$atteso" ] || ko "il frontend ha $var=«$ricevuto» invece di «$atteso»"
  echo "$caddy" | grep -q "\"$atteso\"" || ko "Caddy non ha configurato il sito $atteso"
  codice=$(docker compose --env-file .env exec -T frontend wget -qS -O /dev/null --header "Host: $atteso" http://localhost:80/ 2>&1 | awk '/HTTP\//{print $2}' | tail -n1)
  [ "$codice" = "200" ] || ko "$atteso non risponde con l'app (HTTP ${codice:-nessuna risposta})"
done
echo "$caddy" | grep -q '":8080"' && ko "Caddy ha un sito sulla porta :8080"
stale=$(docker compose --env-file .env exec -T updater printenv APP_DOMAIN 2>/dev/null | tr -d '\r')
[ -n "$stale" ] && [ "$stale" != "$(val APP_DOMAIN)" ] && echo "AVVISO: l'updater ha ancora APP_DOMAIN=«$stale» (valore vecchio): ricrealo con docker compose --env-file .env up -d --build --force-recreate updater"
if [ "$errori" -eq 0 ]; then echo "OK: $(val DOMAIN) e $(val APP_DOMAIN) configurati e raggiungibili"; else exit 1; fi
