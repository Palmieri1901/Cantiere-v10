#!/usr/bin/env bash
# Da lanciare UNA VOLTA sul server (cartella deploy) se l'updater in esecuzione è una versione vecchia:
# ricostruisce updater, backend e frontend con le sole variabili di deploy/.env e poi esegue tutti i controlli.
#   bash ripara-updater.sh
set -euo pipefail
cd "$(dirname "$0")"
pulito() { env -i PATH="$PATH" HOME="${HOME:-/root}" ${DOCKER_HOST:+DOCKER_HOST="$DOCKER_HOST"} "$@"; }
pulito docker compose --env-file .env build updater backend frontend
pulito docker compose --env-file .env up -d --no-deps --force-recreate updater backend frontend
sleep 10
bash ./verifica-domini.sh
