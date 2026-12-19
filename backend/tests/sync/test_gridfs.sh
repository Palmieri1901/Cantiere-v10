set -u
cd /app/backend
pkill -f "port 800[234]"; sleep 2
python3 /tmp/gridfs_test.py seed
start(){ (DB_NAME=synctest_$1 SYNC_INTERVAL=4 nohup python3 -m uvicorn server:app --host 127.0.0.1 --port $1 >> /tmp/sync_$1.log 2>&1 &); }
: > /tmp/sync_8002.log; : > /tmp/sync_8003.log
start 8003; start 8002; sleep 14
L(){ curl -s -X POST localhost:$1/api/auth/login -H "Content-Type: application/json" -d '{"password":"admin"}' | python3 -c "import sys,json;print(json.load(sys.stdin).get('token',''))"; }
J="Content-Type: application/json"
T3=$(L 8003); T2=$(L 8002)
TOK=$(curl -s -X POST localhost:8003/api/sync/genera-token -H "Authorization: Bearer $T3" | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
echo "== INTERRUZIONE 1: server spento a metà trasferimento"
python3 /tmp/interrompi.py 8003 4 &
IP=$!
curl -s -X PUT localhost:8002/api/sync/config -H "Authorization: Bearer $T2" -H "$J" -d "{\"token\":\"$TOK\",\"peer\":\"http://127.0.0.1:8003\"}" -o /dev/null
wait $IP; sleep 6
curl -s localhost:8002/api/sync/stato -H "Authorization: Bearer $T2" | python3 -c "import sys,json;d=json.load(sys.stdin);print('stato PC: errore=',d['ultimo_errore'][:90])"
python3 -c "
from pymongo import MongoClient; import os
from dotenv import load_dotenv; load_dotenv('.env')
print('allineamento segnato completo?', bool((MongoClient(os.environ['MONGO_URL'])['synctest_8002']['_sync_state'].find_one({'id':'peer'}) or {}).get('specchio_v4')))"
echo "== INTERRUZIONE 2: riparte il server, poi si spegne il PC a metà"
python3 /tmp/interrompi.py 8002 10 &
IP=$!
start 8003; wait $IP
python3 /tmp/gridfs_test.py verifica | head -2
echo "== RIPRESA"
start 8002; sleep 40
python3 /tmp/gridfs_test.py verifica
python3 -c "
from pymongo import MongoClient; import os
from dotenv import load_dotenv; load_dotenv('.env')
print('allineamento segnato completo?', bool((MongoClient(os.environ['MONGO_URL'])['synctest_8002']['_sync_state'].find_one({'id':'peer'}) or {}).get('specchio_v4')))"
T3=$(L 8003); T2=$(L 8002)
echo "== NUOVO PDF in entrambe le direzioni"
(printf '%%PDF-1.4\n'; head -c 700000 /dev/urandom) > /tmp/nuovo_pc.pdf; (printf '%%PDF-1.4\n'; head -c 300000 /dev/urandom) > /tmp/nuovo_srv.pdf
curl -s -X POST localhost:8002/api/condividi/pdf -H "Authorization: Bearer $T2" -F "file=@/tmp/nuovo_pc.pdf" -F "filename=nuovo_dal_pc.pdf" | head -c 80; echo
curl -s -X POST localhost:8003/api/condividi/pdf -H "Authorization: Bearer $T3" -F "file=@/tmp/nuovo_srv.pdf" -F "filename=nuovo_dal_server.pdf" | head -c 80; echo
M=$(curl -s -X POST localhost:8002/api/gommoni/modelli -H "Authorization: Bearer $T2" -H "$J" -d '{"modello":"TEST_Modello"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
curl -s -X POST localhost:8002/api/gommoni/modelli/$M/doc/omologazione -H "Authorization: Bearer $T2" -F "file=@/tmp/nuovo_pc.pdf;type=application/pdf" -o /dev/null -w "upload omologazione PC %{http_code}\n"
sleep 14
python3 /tmp/gridfs_test.py verifica
echo "== ELIMINAZIONE file omologazione dal server"
curl -s -X DELETE localhost:8003/api/gommoni/modelli/$M/doc/omologazione -H "Authorization: Bearer $T3" -o /dev/null -w "delete server %{http_code}\n"
sleep 14
python3 /tmp/gridfs_test.py verifica
grep -h "Traceback\|ERROR" /tmp/sync_800*.log | sort | uniq -c | head -5
