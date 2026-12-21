"""Test dell'updater senza Docker (comandi docker simulati): ambiente di docker compose, risoluzione di APP_DOMAIN,
domini Caddy, risposta HTTP, corrispondenza updater sorgente/container, sostituzione dell'updater.
Esecuzione: python3 deploy/updater/test_updater.py"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile

QUI = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp()
os.makedirs(os.path.join(tmp, "deploy", "backups"))
os.makedirs(os.path.join(tmp, "deploy", "updater"))
SORGENTE = os.path.join(tmp, "deploy", "updater", "updater.py")
shutil.copy(os.path.join(QUI, "updater.py"), SORGENTE)
with open(os.path.join(tmp, "deploy", ".env"), "w") as f:
    f.write("# configurazione\nDOMAIN=gestionale.gebnautica.it\nAPP_DOMAIN=\"lavori.gebnautica.it\"  # app dipendenti\nPROJECT_DIR=/x\n")
os.environ.update(PROJECT_DIR=tmp, UPDATER_TOKEN="t", APP_DOMAIN=":8080", FRONTEND_URL="http://:8080")  # ambiente vecchio
spec = importlib.util.spec_from_file_location("updater", os.path.join(QUI, "updater.py"))
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)
u.time.sleep = lambda s: None
ESITI = []


def ok(nome, cond, extra=""):
    ESITI.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + nome + (f"  [{extra}]" if extra else ""))


chiamate = []


class Finto:
    def __init__(self, out="", code=0):
        self.stdout, self.stderr, self.returncode = out, "", code


def scenario(fe_env, caddy_hosts, http_ok=True, compose_env=None, build_arg=None, updater_env=None, helper=None):
    """helper: (codice, log) scritto dal container di servizio quando viene lanciato, None = non scrive nulla."""
    compose_env = compose_env or fe_env

    def run(cmd, cwd=None, capture_output=True, text=True, env=None):
        chiamate.append((cmd, env))
        if "printenv" in cmd:
            return Finto(fe_env.get(cmd[-1], ""))
        if "wget" in cmd:
            return Finto('{"apps":{"http":{"servers":{"srv0":{"listen":[":80"],"routes":[{"match":[{"host":['
                         + ",".join(f'"{h}"' for h in caddy_hosts) + ']}]}]}}}}}')
        if "config" in cmd:
            return Finto(json.dumps({"services": {
                "frontend": {"environment": compose_env, "build": {"args": {"REACT_APP_APP_DIPENDENTI_HOST": build_arg or compose_env.get("APP_DOMAIN")}}},
                "updater": {"environment": updater_env or {"PROJECT_DIR": "/x", "UPDATER_TOKEN": "t"}}}}))
        if "run" in cmd and helper:
            with open(u.HELPER_EXIT, "w") as f:
                f.write(str(helper[0]))
            with open(u.HELPER_LOG, "w") as f:
                f.write(helper[1])
        return Finto("abc1234")
    u.subprocess.run = run
    u._http = lambda url, host: (200, '<div id="root"></div>') if http_ok else (0, "connessione rifiutata")


GIUSTO = {"DOMAIN": "gestionale.gebnautica.it", "APP_DOMAIN": "lavori.gebnautica.it"}
SITI = ["gestionale.gebnautica.it", "lavori.gebnautica.it"]

ok("lettura .env (virgolette e commenti)", u._env_file()["APP_DOMAIN"] == "lavori.gebnautica.it")
env = u._env_compose("abc")
ok("docker compose non riceve APP_DOMAIN/FRONTEND_URL vecchi dell'updater", "APP_DOMAIN" not in env and "FRONTEND_URL" not in env and env["APP_COMMIT"] == "abc")

scenario(GIUSTO, SITI)
chiamate.clear()
u._rebuild()
build = [c for c in chiamate if "build" in c[0]]
up = [c for c in chiamate if "up" in c[0]]
ok("rebuild costruisce anche l'immagine dell'updater", build and "updater" in build[0][0] and "--env-file" in build[0][0])
ok("frontend ricreato sempre (--force-recreate) con --env-file .env", up and "--force-recreate" in up[0][0] and "frontend" in up[0][0] and "--env-file" in up[0][0])
ok("nessun comando docker riceve le variabili dell'app", all("APP_DOMAIN" not in (e or {}) for c, e in chiamate if c[0] == "docker"))
ok("verifica OK con configurazione giusta", u.verifica_domini() == [])

scenario(GIUSTO, SITI, compose_env={"DOMAIN": "gestionale.gebnautica.it", "APP_DOMAIN": ":8080"})
p = u.verifica_domini()
ok("errore se docker compose risolve APP_DOMAIN diverso da .env", any("risolve APP_DOMAIN=\u00ab:8080\u00bb" in x for x in p), p[0] if p else "")
ok("errore se il frontend viene compilato con l'host sbagliato", any("REACT_APP_APP_DIPENDENTI_HOST" in x for x in p))
scenario(GIUSTO, SITI, updater_env={"APP_DOMAIN": ":8080"})
ok("errore se il servizio updater riceve APP_DOMAIN", any("servizio updater riceve APP_DOMAIN" in x for x in u.verifica_domini()))

scenario({"DOMAIN": "gestionale.gebnautica.it", "APP_DOMAIN": ":8080"}, ["gestionale.gebnautica.it", ":8080"], compose_env=GIUSTO)
p = u.verifica_domini()
ok("errore se il frontend riceve APP_DOMAIN=:8080", any("il frontend ha APP_DOMAIN=\u00ab:8080\u00bb" in x for x in p))
ok("errore se Caddy non configura lavori.gebnautica.it", any("Caddy non ha configurato il sito lavori.gebnautica.it" in x for x in p))
scenario(GIUSTO, SITI, http_ok=False)
ok("errore se il sito dipendenti non risponde", any("lavori.gebnautica.it non risponde" in x for x in u.verifica_domini()))
scenario({"DOMAIN": "gestionale.gebnautica.it", "APP_DOMAIN": ":8080"}, [":8080"])
try:
    u._verifica_domini()
    ok("verifica fallita = eccezione con la causa", False)
except RuntimeError as e:
    ok("verifica fallita = eccezione con la causa", "NON superata" in str(e))

# corrispondenza updater in esecuzione / repository
ok("updater uguale al repository: nessun problema", u.verifica_updater() == [])
with open(SORGENTE, "a") as f:
    f.write("\n# nuova versione nel repository\n")
p = u.verifica_updater()
ok("updater diverso dal repository: errore con gli hash", p and "non corrisponde" in p[0] and "sha256" in p[0], p[0] if p else "")
shutil.copy(os.path.join(QUI, "updater.py"), SORGENTE)

# sostituzione dell'updater (vecchio processo)
for nome, helper, attesa in [("ricreazione fallita \u2192 errore con il log", (1, "no such image"), "fallita (codice 1): no such image"),
                             ("container non sostituito \u2192 errore", (0, ""), "non \u00e8 stato sostituito"),
                             ("nessun esito \u2192 errore", None, "nessun esito")]:
    scenario(GIUSTO, SITI, helper=helper)
    for p_ in (u.HELPER_EXIT, u.HELPER_LOG):
        if os.path.exists(p_):
            os.remove(p_)
    try:
        u._aggiorna_updater()
        ok(nome, False)
    except RuntimeError as e:
        ok(nome, attesa in str(e), str(e))
lanci = [c for c, e in chiamate if "run" in c]
ok("il container di servizio usa compose run con ambiente pulito", lanci and "--env-file" in lanci[0] and "--force-recreate" in lanci[0][-1])

# avvio del nuovo updater dopo la sostituzione
def riprendi(helper, stato_prec="running", handoff=True):
    with open(u.RUN_FILE, "w") as f:
        json.dump({"stato": stato_prec, "handoff": handoff, "fase": "Riavvio"}, f)
    for p_ in (u.HELPER_EXIT, u.HELPER_LOG):
        if os.path.exists(p_):
            os.remove(p_)
    if helper:
        with open(u.HELPER_EXIT, "w") as f:
            f.write(str(helper[0]))
    u.threading.Thread = lambda target, daemon: type("T", (), {"start": lambda self: target()})()
    u._riprendi()
    with open(u.RUN_FILE) as f:
        return json.load(f)


scenario(GIUSTO, SITI)
st = riprendi((0, ""))
ok("nuovo updater: tutto verificato \u2192 completato", st["stato"] == "done" and not st["handoff"], st.get("errore", ""))
scenario({"DOMAIN": "gestionale.gebnautica.it", "APP_DOMAIN": ":8080"}, [":8080"])
st = riprendi((0, ""))
ok("nuovo updater: dominio sbagliato \u2192 aggiornamento fallito con causa", st["stato"] == "error" and "APP_DOMAIN" in st["errore"])
scenario(GIUSTO, SITI)
with open(SORGENTE, "a") as f:
    f.write("\n# diverso\n")
st = riprendi((0, ""))
ok("nuovo updater: codice diverso dal repository \u2192 fallito", st["stato"] == "error" and "non corrisponde" in st["errore"])
shutil.copy(os.path.join(QUI, "updater.py"), SORGENTE)
st = riprendi((2, ""))
ok("nuovo updater: helper con errore \u2192 fallito", st["stato"] == "error" and "codice 2" in st["errore"])
st = riprendi(None, handoff=False)
ok("riavvio a met\u00e0 aggiornamento \u2192 segnato interrotto", st["stato"] == "error" and "interrotto" in st["errore"])
st = riprendi(None, stato_prec="done", handoff=False)
ok("esito precedente conservato dopo il riavvio", st["stato"] == "done")

print(f"\nRISULTATO: {sum(ESITI)}/{len(ESITI)} superati")
shutil.rmtree(tmp)
sys.exit(0 if all(ESITI) else 1)
