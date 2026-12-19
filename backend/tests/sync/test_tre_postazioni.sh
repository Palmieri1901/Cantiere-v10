set -u
cd /app/backend
pkill -f "port 800[234]"; pkill -f skew_run; sleep 2
python3 -c "
from pymongo import MongoClient; import os
from dotenv import load_dotenv; load_dotenv('.env')
c=MongoClient(os.environ['MONGO_URL']); [c.drop_database(d) for d in ('synctest_8002','synctest_8003','synctest_8004')]"
(DB_NAME=synctest_8003 SYNC_INTERVAL=5 nohup python3 -m uvicorn server:app --host 127.0.0.1 --port 8003 > /tmp/sync_8003.log 2>&1 &)
(DB_NAME=synctest_8002 SYNC_INTERVAL=5 PYTHONPATH=/app/backend nohup python3 /tmp/skew_run.py 8002 > /tmp/sync_8002.log 2>&1 &)
(DB_NAME=synctest_8004 SYNC_INTERVAL=5 nohup python3 -m uvicorn server:app --host 127.0.0.1 --port 8004 > /tmp/sync_8004.log 2>&1 &)
sleep 14
L(){ curl -s -X POST localhost:$1/api/auth/login -H "Content-Type: application/json" -d "{\"password\":\"${2:-admin}\"}" | python3 -c "import sys,json;print(json.load(sys.stdin).get('token',''))"; }
H(){ echo "Authorization: Bearer $1"; }
J="Content-Type: application/json"
nomi(){ curl -s "localhost:$1/api/clienti?anno=2026" -H "$(H $2)" | python3 -c "import sys,json;print(sorted((c['cognome'],c.get('memo') or '') for c in json.load(sys.stdin)))"; }
T3=$(L 8003); T2=$(L 8002); T4=$(L 8004)
C(){ echo "{\"nome\":\"TEST\",\"cognome\":\"$1\",\"anno\":2026,\"tipo_barca\":\"gommone\",\"tipo_sosta\":\"dentro\",\"lunghezza\":6}"; }
curl -s -X POST localhost:8003/api/clienti -H "$(H $T3)" -H "$J" -d "$(C TEST_Server)" -o /dev/null
curl -s -X POST localhost:8002/api/clienti -H "$(H $T2)" -H "$J" -d "$(C TEST_Pc1Prima)" -o /dev/null
curl -s -X PUT localhost:8003/api/ai/config -H "$(H $T3)" -H "$J" -d '{"modello_gemini":"gemini-2.5-pro","preferisci_emergent":false}' -o /dev/null
TOK=$(curl -s -X POST localhost:8003/api/sync/genera-token -H "$(H $T3)" | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
for p in 8002 8004; do T=$([ $p = 8002 ] && echo $T2 || echo $T4); curl -s -X PUT localhost:$p/api/sync/config -H "$(H $T)" -H "$J" -d "{\"token\":\"$TOK\",\"peer\":\"http://127.0.0.1:8003\"}" -o /dev/null; done
sleep 20
echo "== 1) allineamento iniziale (atteso su tutti: TEST_Server, TEST_Pc1Prima)"
for p in 8002 8003 8004; do T=$(L $p); echo "$p $(nomi $p $T)"; done
echo "== 2) PC1 crea, PC2 modifica server-client, server crea"
curl -s -X POST localhost:8002/api/clienti -H "$(H $T2)" -H "$J" -d "$(C TEST_DaPc1)" -o /dev/null
ID=$(curl -s "localhost:8004/api/clienti?anno=2026" -H "$(H $T4)" | python3 -c "import sys,json;print([c['id'] for c in json.load(sys.stdin) if c['cognome']=='Test_server'][0])")
curl -s -X PATCH localhost:8004/api/clienti/$ID/memo -H "$(H $T4)" -H "$J" -d '{"memo":"da PC2"}' -o /dev/null
curl -s -X POST localhost:8003/api/clienti -H "$(H $T3)" -H "$J" -d "$(C TEST_DaServer2)" -o /dev/null
echo "== 3) password cambiata su PC2"
curl -s -X POST localhost:8004/api/auth/change-password -H "$(H $T4)" -H "$J" -d '{"current_password":"admin","new_password":"Nuova!Pass2026"}' | head -c 120; echo
sleep 25
for p in 8002 8003 8004; do T=$(L $p Nuova!Pass2026); echo "$p login nuova pass: $([ -n "$T" ] && echo OK || echo NO) $(nomi $p $T)"; done
echo "== 4) AI config e cestino su PC1"
T2=$(L 8002 Nuova!Pass2026)
curl -s localhost:8002/api/ai/config -H "$(H $T2)" | head -c 150; echo
ID1=$(curl -s "localhost:8002/api/clienti?anno=2026" -H "$(H $T2)" | python3 -c "import sys,json;print([c['id'] for c in json.load(sys.stdin) if c['cognome']=='Test_dapc1'][0])")
curl -s -X DELETE localhost:8002/api/clienti/$ID1 -H "$(H $T2)" -o /dev/null -w "delete %{http_code}\n"
sleep 22
T4=$(L 8004 Nuova!Pass2026); T3=$(L 8003 Nuova!Pass2026)
for p in 8002 8003 8004; do T=$(L $p Nuova!Pass2026); echo "$p $(nomi $p $T) cestino: $(curl -s localhost:$p/api/cestino -H "$(H $T)" | python3 -c "import sys,json;print([(x['nome']) for x in json.load(sys.stdin)])")"; done
echo "== 5) ripristino dal cestino su PC2"
B=$(curl -s localhost:8004/api/cestino -H "$(H $T4)" | python3 -c "import sys,json;print(json.load(sys.stdin)[0]['batch'])")
curl -s -X POST localhost:8004/api/cestino/$B/ripristina -H "$(H $T4)"; echo
sleep 22
for p in 8002 8003 8004; do T=$(L $p Nuova!Pass2026); echo "$p $(nomi $p $T)"; done
curl -s localhost:8003/api/sync/stato -H "$(H $T3)" | python3 -c "import sys,json;d=json.load(sys.stdin);print('postazioni', [p['nome'] for p in d['postazioni']])"
curl -s localhost:8002/api/sync/stato -H "$(H $(L 8002 Nuova!Pass2026))"; echo
grep -h "ERROR\|Traceback\|sync:" /tmp/sync_800*.log | grep -v "credenziali aggiornate" | head -8
