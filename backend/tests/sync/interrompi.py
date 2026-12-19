"""Spegne il processo sulla porta indicata appena il server ha ricevuto almeno N file (interruzione a metà)."""
import os
import signal
import subprocess
import sys
import time

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
porta, soglia = sys.argv[1], int(sys.argv[2])
coll = MongoClient(os.environ["MONGO_URL"])["synctest_8003"]["gommoni_omologazioni.files"]
t0 = time.time()
while time.time() - t0 < 60:
    n = coll.count_documents({})
    if n >= soglia:
        pid = subprocess.run(["pgrep", "-f", f"port {porta}"], capture_output=True, text=True).stdout.split()
        for p in pid:
            os.kill(int(p), signal.SIGKILL)
        print(f"processo {porta} interrotto con {n} file sul server")
        break
    time.sleep(0.005)
