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
# API di Caddy: tentativi con intervalli crescenti fino a 90 s; "non raggiungibile" non significa "siti assenti"
caddy=""; caddy_stato="non_disponibile"; inizio=$SECONDS; pausa=1; n=0
while :; do
  # 127.0.0.1 prima: "localhost" nel container alpine può risolvere a ::1, dove Caddy non ascolta
  url=$( [ $((n % 2)) -eq 0 ] && echo http://127.0.0.1:2019/config/ || echo http://localhost:2019/config/ ); n=$((n + 1))
  if out=$(dc exec -T frontend wget -q -T 10 -O- "$url" 2>&1) && [ -n "$out" ]; then
    if echo "$out" | python3 -c "import sys,json; assert isinstance(json.load(sys.stdin), dict)" 2>/dev/null; then caddy="$out"; caddy_stato=ok; break; fi
    caddy_stato=json_non_valido
  fi
  [ $((SECONDS - inizio)) -ge 90 ] && break
  sleep "$pausa"; pausa=$(( pausa * 2 > 15 ? 15 : pausa * 2 ))
done
caddy_info() {  # $1 = host | listen
  echo "$caddy" | python3 -c "
import sys, json
cfg = json.load(sys.stdin); host, listen = set(), set()
def rotte(rr):
    for r in rr or []:
        for m in r.get('match') or []: host.update(m.get('host') or [])
        for h in r.get('handle') or []: rotte(h.get('routes'))
for s in (((cfg.get('apps') or {}).get('http') or {}).get('servers') or {}).values():
    listen.update(s.get('listen') or []); rotte(s.get('routes'))
print('\n'.join(sorted(host if '$1' == 'host' else listen)))"
}
http_ok=0
for var in DOMAIN APP_DOMAIN; do
  atteso=$(val "$var")
  if [ -z "$atteso" ] || [[ "$atteso" == :* ]]; then ko "$var in .env non è un dominio: «$atteso»"; continue; fi
  risolto=$(echo "$config" | python3 -c "import sys,json; print(json.load(sys.stdin)['services']['frontend']['environment'].get('$var',''))" 2>/dev/null)
  [ "$risolto" = "$atteso" ] || ko "docker compose risolve $var=«$risolto» invece di «$atteso»"
  ricevuto=$(dc exec -T frontend printenv "$var" 2>/dev/null | tr -d '\r')
  [ "$ricevuto" = "$atteso" ] || ko "il frontend ha $var=«$ricevuto» invece di «$atteso»"
  if [ "$caddy_stato" = ok ]; then
    caddy_info host | grep -qxF "$atteso" || ko "Caddy non ha configurato il sito $atteso (siti attivi: $(caddy_info host | xargs))"
  fi
  codice=$(dc exec -T frontend wget -qS -O /dev/null --header "Host: $atteso" http://localhost:80/ 2>&1 | awk '/HTTP\//{print $2}' | tail -n1)
  if [ "$codice" = "200" ]; then http_ok=$((http_ok + 1)); else ko "$atteso non risponde con l'app (HTTP ${codice:-nessuna risposta})"; fi
done
if [ "$caddy_stato" = ok ]; then
  caddy_info listen | grep -qx ':8080' && ko "Caddy ha un sito sulla porta :8080"
else
  nota="API di Caddy $( [ "$caddy_stato" = json_non_valido ] && echo 'con risposta non leggibile' || echo 'non raggiungibile per 90 s'): siti configurati non verificabili"
  if [ "$http_ok" -eq 2 ]; then echo "AVVISO: $nota; entrambi i domini rispondono con l'app"; else ko "$nota"; fi
fi
if [ "$errori" -eq 0 ]; then echo "OK: updater allineato al repository; $(val DOMAIN) e $(val APP_DOMAIN) $( [ "$caddy_stato" = ok ] && echo 'configurati e raggiungibili' || echo 'raggiungibili (configurazione Caddy non verificata)')"; else exit 1; fi
