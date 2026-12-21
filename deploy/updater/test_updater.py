"""Test dell'updater senza Docker: ambiente passato a docker compose e verifica dei domini (comandi simulati).
Esecuzione: python3 deploy/updater/test_updater.py"""
import importlib.util
import os
import sys
import tempfile

tmp = tempfile.mkdtemp()
os.makedirs(os.path.join(tmp, "deploy", "backups"))
with open(os.path.join(tmp, "deploy", ".env"), "w") as f:
    f.write("# configurazione\nDOMAIN=gestionale.gebnautica.it\nAPP_DOMAIN=\"lavori.gebnautica.it\"  # app dipendenti\nPROJECT_DIR=/x\n")
os.environ.update(PROJECT_DIR=tmp, UPDATER_TOKEN="t", APP_DOMAIN=":8080", FRONTEND_URL="http://:8080")  # ambiente vecchio dell'updater
spec = importlib.util.spec_from_file_location("updater", os.path.join(os.path.dirname(__file__), "updater.py"))
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)
ESITI = []


def ok(nome, cond, extra=""):
    ESITI.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + nome + (f"  [{extra}]" if extra else ""))


chiamate = []


class Finto:
    def __init__(self, out="", code=0):
        self.stdout, self.stderr, self.returncode = out, "", code


def finto_run(frontend_env, caddy_hosts, http_ok=True):
    def run(cmd, cwd=None, capture_output=True, text=True, env=None):
        chiamate.append((cmd, env))
        if "printenv" in cmd:
            return Finto(frontend_env.get(cmd[-1], ""))
        if "wget" in cmd:
            return Finto('{"apps":{"http":{"servers":{"srv0":{"listen":[":80"],"routes":[{"match":[{"host":[' + ",".join(f'"{h}"' for h in caddy_hosts) + ']}]}]}}}}}')
        return Finto("abc1234")
    u.subprocess.run = run
    u._http = lambda url, host: (200, '<div id="root"></div>') if http_ok else (0, "connessione rifiutata")


ok("lettura .env (virgolette e commenti)", u._env_file()["APP_DOMAIN"] == "lavori.gebnautica.it")
env = u._env_compose("abc")
ok("docker compose non riceve APP_DOMAIN/FRONTEND_URL vecchi dell'updater", "APP_DOMAIN" not in env and "FRONTEND_URL" not in env and env["APP_COMMIT"] == "abc")

finto_run({"DOMAIN": "gestionale.gebnautica.it", "APP_DOMAIN": "lavori.gebnautica.it"}, ["gestionale.gebnautica.it", "lavori.gebnautica.it"])
chiamate.clear()
u._rebuild()
up = [c for c in chiamate if "up" in c[0]][0]
ok("rebuild usa --env-file .env e ambiente pulito", "--env-file" in up[0] and "APP_DOMAIN" not in up[1])
ok("tutti i comandi docker senza le variabili dell'app", all("APP_DOMAIN" not in (e or {}) for c, e in chiamate if c[0] == "docker"))
ok("verifica OK con configurazione giusta", u.verifica_domini() == [])

finto_run({"DOMAIN": "gestionale.gebnautica.it", "APP_DOMAIN": ":8080"}, ["gestionale.gebnautica.it", ":8080"])
p = u.verifica_domini()
ok("errore se il frontend riceve APP_DOMAIN=:8080", any("APP_DOMAIN=\u00ab:8080\u00bb" in x for x in p), "; ".join(p))
ok("errore se Caddy non configura lavori.gebnautica.it", any("Caddy non ha configurato il sito lavori.gebnautica.it" in x for x in p))

finto_run({"DOMAIN": "gestionale.gebnautica.it", "APP_DOMAIN": "lavori.gebnautica.it"}, ["gestionale.gebnautica.it", "lavori.gebnautica.it"], http_ok=False)
ok("errore se il dominio non risponde", any("non risponde" in x for x in u.verifica_domini()))

u.time = __import__("time")
u.time.sleep = lambda s: None
finto_run({"DOMAIN": "gestionale.gebnautica.it", "APP_DOMAIN": ":8080"}, [":8080"])
try:
    u._verifica_domini()
    ok("aggiornamento segnato in errore se la verifica fallisce", False)
except RuntimeError as e:
    ok("aggiornamento segnato in errore se la verifica fallisce", "NON superata" in str(e))

print(f"\nRISULTATO: {sum(ESITI)}/{len(ESITI)} superati")
sys.exit(0 if all(ESITI) else 1)
