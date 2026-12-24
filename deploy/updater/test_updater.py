"""Test dell'updater senza Docker (comandi docker simulati): ambiente di docker compose, risoluzione di APP_DOMAIN,
domini Caddy, risposta HTTP, corrispondenza updater sorgente/container, sostituzione dell'updater.
Esecuzione: python3 deploy/updater/test_updater.py"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

REAL_RUN = subprocess.run  # gli scenari sostituiscono subprocess.run: per i test con comandi veri serve l'originale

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
OROLOGIO = [0.0]
u.time.sleep = lambda s: OROLOGIO.__setitem__(0, OROLOGIO[0] + s)  # tempo simulato: niente attese reali
u.time.monotonic = lambda: OROLOGIO[0]
ESITI = []


def ok(nome, cond, extra=""):
    ESITI.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + nome + (f"  [{extra}]" if extra else ""))


chiamate = []


class Finto:
    def __init__(self, out="", code=0):
        self.stdout, self.stderr, self.returncode = out, "", code


def scenario(fe_env, caddy_hosts, http_ok=True, compose_env=None, build_arg=None, updater_env=None, helper=None, caddy="ok", caddy_falliti=0):
    """helper: (codice, log) scritto dal container di servizio quando viene lanciato, None = non scrive nulla.
    caddy: ok | giu (Connection refused) | json (risposta non JSON); caddy_falliti: tentativi rifiutati prima di rispondere."""
    compose_env = compose_env or fe_env
    stato_caddy = {"falliti": caddy_falliti, "chiamate": 0}

    def run(cmd, cwd=None, capture_output=True, text=True, env=None):
        chiamate.append((cmd, env))
        if "printenv" in cmd:
            return Finto(fe_env.get(cmd[-1], ""))
        if "wget" in cmd:
            stato_caddy["chiamate"] += 1
            if caddy == "giu" or stato_caddy["chiamate"] <= stato_caddy["falliti"]:
                r = Finto("", 1)
                r.stderr = "wget: can't connect to remote host (127.0.0.1): Connection refused"
                return r
            if caddy == "json":
                return Finto("<html>errore</html>")
            return Finto(json.dumps({"apps": {"http": {"servers": {
                "srv0": {"listen": [":80"], "routes": [{"match": [{"host": [h]}], "handle": [{"handler": "subroute", "routes": [{"handle": []}]}]}
                                                       for h in caddy_hosts if not h.startswith(":")]},
                **({"srv1": {"listen": [":8080"], "routes": [{"handle": []}]}} if ":8080" in caddy_hosts else {})}}}}))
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
    u._http = lambda url, host: (200, '<div id="root"></div>') if http_ok else (0, "connessione rifiutata")
    u.subprocess.run = run
    return stato_caddy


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

# --- API di Caddy: indisponibile, lenta, JSON non valido, host mancanti ---
OROLOGIO[0] = 0
sc = scenario(GIUSTO, SITI, caddy="ok", caddy_falliti=3)
avv = []
p = u.verifica_domini(avv)
ok("Caddy rifiuta i primi 3 tentativi poi risponde: nessun errore", p == [] and avv == [] and sc["chiamate"] == 4, f"{p} {avv}")

OROLOGIO[0] = 0
sc = scenario(GIUSTO, SITI, caddy="giu")
avv = []
p = u.verifica_domini(avv)
ok("API Caddy gi\u00f9 ma domini HTTP 200: nessun falso errore, solo avviso", p == [] and avv and "non raggiungibile" in avv[0], f"{p} {avv}")
ok("API Caddy gi\u00f9: non dichiara assenti i siti", not any("non ha configurato" in x for x in p + avv))
ok("API Caddy: tentativi ripetuti fino a 90 s con intervalli crescenti", 88 <= OROLOGIO[0] <= 92 and 5 <= sc["chiamate"] <= 12, f"{OROLOGIO[0]} s, {sc['chiamate']} tentativi")

OROLOGIO[0] = 0
scenario(GIUSTO, SITI, caddy="giu", http_ok=False)
p = u.verifica_domini([])
ok("API Caddy gi\u00f9 e domini non rispondono: errore reale (HTTP + Caddy non verificabile)",
   any("non risponde" in x for x in p) and any("non verificabili" in x for x in p) and not any("non ha configurato" in x for x in p), "; ".join(p))

OROLOGIO[0] = 0
scenario(GIUSTO, SITI, caddy="json")
avv = []
p = u.verifica_domini(avv)
ok("API Caddy con risposta non JSON: distinta dall'assenza dei siti", avv and "non leggibile" in avv[0] and p == [], f"{p} {avv}")
OROLOGIO[0] = 0
scenario(GIUSTO, SITI, caddy="json")
ok("verifica senza raccolta avvisi: Caddy non verificabile resta un problema", any("non leggibile" in x for x in u.verifica_domini()))

OROLOGIO[0] = 0
scenario(GIUSTO, ["gestionale.gebnautica.it"])
p = u.verifica_domini([])
ok("host lavori.gebnautica.it davvero assente: errore", any("Caddy non ha configurato il sito lavori.gebnautica.it" in x for x in p), "; ".join(p))
ok("host assente: indica i siti attivi", any("siti attivi: gestionale.gebnautica.it" in x for x in p))

# --- indirizzo dell'API: 127.0.0.1 (localhost pu\u00f2 essere ::1 nel container) ---
OROLOGIO[0] = 0
scenario(GIUSTO, SITI)
chiamate.clear()
u.caddy_config(5)
url_caddy = [c[-1] for c, e in chiamate if "wget" in c]
ok("API Caddy interrogata prima su 127.0.0.1", url_caddy and url_caddy[0] == "http://127.0.0.1:2019/config/", str(url_caddy))
orig = u.subprocess.run


def solo_ipv4(cmd, **kw):
    if "wget" in cmd and "localhost" in cmd[-1]:
        r = type("R", (), {"returncode": 1, "stdout": "", "stderr": "wget: can't connect to remote host ([::1]:2019): Connection refused"})()
        return r
    return orig(cmd, **kw)


u.subprocess.run = solo_ipv4
esito, cfg = u.caddy_config(5)
ok("localhost=::1 rifiutato ma 127.0.0.1 risponde: configurazione letta", esito == "ok" and u.caddy_host(cfg)[0] == set(SITI))

# --- ordine: la verifica domini non pu\u00f2 bloccare la sostituzione dell'updater ---
scenario({"DOMAIN": "gestionale.gebnautica.it", "APP_DOMAIN": ":8080"}, [":8080"])
chiamate.clear()
try:
    u._rebuild()
    ok("rebuild non esegue la verifica (la fa il nuovo updater)", not any("wget" in c or "printenv" in c for c, e in chiamate))
except Exception as e:  # noqa: BLE001
    ok("rebuild non esegue la verifica (la fa il nuovo updater)", False, str(e))

h, lst = u.caddy_host({"apps": {"http": {"servers": {"a": {"listen": [":443"], "routes": [
    {"handle": [{"handler": "subroute", "routes": [{"match": [{"host": ["annidato.it"]}]}]}]}]}}}}})
ok("lettura strutturata: host in subroute annidate", h == {"annidato.it"} and lst == {":443"})
ok("lettura strutturata: configurazione vuota", u.caddy_host({}) == (set(), set()))

# --- updater-run.json: vecchio errore di verifica chiuso da una verifica positiva ---
VECCHIO = "Verifica dopo l'aggiornamento NON superata: Caddy non ha configurato il sito gestionale.gebnautica.it (DOMAIN); siti attivi: nessuno"
for nome, stato0, attesa in [("vecchio errore di verifica (formato 23/12) chiuso dopo verifica OK", {"stato": "error", "errore": VECCHIO}, "done"),
                             ("errore di tipo verifica chiuso dopo verifica OK", {"stato": "error", "errore": "x", "errore_tipo": "verifica"}, "done"),
                             ("errore di build NON nascosto da una verifica OK", {"stato": "error", "errore": "docker compose build \u2192 errore"}, "error")]:
    u._state.clear()
    u._state.update(stato0)
    u._esito_verifica_manuale([], [])
    with open(u.RUN_FILE) as f:
        salvato = json.load(f)
    ok(nome, salvato["stato"] == attesa and (attesa == "error" or salvato["errore"] == ""), salvato.get("errore", ""))
u._state.clear()
u._state.update({"stato": "error", "errore": VECCHIO, "errore_tipo": "verifica"})
u._esito_verifica_manuale(["lavori.gebnautica.it non risponde con l'app (HTTP 502)"], [])
ok("verifica manuale fallita: l'errore resta e la causa \u00e8 aggiornata", u._state["stato"] == "error" and "502" in u._state["verifica"])

OROLOGIO[0] = 0
scenario(GIUSTO, SITI, caddy="giu")
u._state.clear()
u._verifica_domini()
ok("aggiornamento: API Caddy gi\u00f9 ma domini OK \u2192 superato con avviso", u._state["verifica"] == "ok" and u._state["avvisi"])
OROLOGIO[0] = 0
scenario(GIUSTO, ["gestionale.gebnautica.it"])
try:
    u._verifica_domini()
    ok("aggiornamento: host davvero mancante \u2192 fallito con tipo verifica", False)
except u.VerificaFallita as e:
    ok("aggiornamento: host davvero mancante \u2192 fallito con tipo verifica", u._tipo(e) == "verifica" and "lavori.gebnautica.it" in str(e))

# --- messaggio d'errore: solo le righe vere, non gli avvisi di yarn/pip ---
rumore = ("[notice] A new release of pip is available: 26.3 -> 26.3.1 " + "warning react-scripts > eslint@8.57.1: This version is no longer supported. " * 60
          + "error Received malformed response from registry for \"@typescript-eslint%2feslint-plugin\". The registry may be down.")
s = u._sintesi(rumore)
ok("errore di yarn estratto dagli avvisi", s.startswith("error Received malformed response") and "warning" not in s and len(s) < 300, s)
ok("senza righe di errore: ultime righe", u._sintesi("a\nb\nc") == "a | b | c")
ok("errore su stdout non coperto dalla nota di pip su stderr",
   "yarn build fallita" in u._sintesi("== Frontend\nerror yarn build fallita\n\n[notice] A new release of pip is available"))

# --- PC senza Docker: il servizio updater si riavvia se il codice su disco \u00e8 cambiato ---
u.LOCALE, timer = True, []
u.threading.Timer = lambda s, f: type("T", (), {"start": lambda self: timer.append(s)})()
orig_src = u.SOURCE
u.SOURCE = os.path.join(tmp, "updater_nuovo.py")
with open(u.SOURCE, "w") as f:
    f.write("# nuovo codice\n")
u._state.clear()
u._aggiorna_updater()
ok("PC: codice cambiato \u2192 aggiornamento chiuso e riavvio programmato", timer == [3] and u._state.get("stato") == "done")
ok("PC: verifica segnala updater non riavviato", any("gebnautica-updater non \u00e8 stato riavviato" in p for p in u.verifica_updater()))
u.SOURCE = orig_src
timer.clear()
u._aggiorna_updater()
ok("PC: codice invariato \u2192 nessun riavvio", timer == [] and u.verifica_updater() == [])
u.LOCALE = False

# --- codice di uscita reale: avvisi su stderr non sono errori (comandi veri, non simulati) ---
u.subprocess.run = REAL_RUN
u.LOCALE = True
NOTICE = "[notice] A new release of pip is available: 26.3 -> 26.3.1\n[notice] To update, run: /home/geb/Cantiere-v10/backend/venv/bin/python3.11 -m pip install --upgrade pip"
try:
    out = u._run(["bash", "-c", f"echo 'Successfully installed x'; printf '%s\\n' '{NOTICE}' >&2; exit 0"], cwd=tmp)
    ok("pip riuscito con [notice] su stderr: nessun errore", "Successfully" in out)
except RuntimeError as e:
    ok("pip riuscito con [notice] su stderr: nessun errore", False, str(e))
try:
    u._run(["bash", "-c", "echo 'compilazione...'; echo 'warning qualcosa di deprecato' >&2; exit 0"], cwd=tmp)
    ok("comando riuscito con warning su stderr: nessun errore", True)
except RuntimeError as e:
    ok("comando riuscito con warning su stderr: nessun errore", False, str(e))
try:
    u._run(["bash", "-c", f"echo 'ERROR: Could not find a version that satisfies the requirement fastapi==99.0' >&2; printf '%s\\n' '{NOTICE}' >&2; exit 1"], cwd=tmp)
    ok("errore pip reale: aggiornamento interrotto", False)
except RuntimeError as e:
    m = str(e).split("→", 1)[1]
    ok("errore pip reale: aggiornamento interrotto con la riga ERROR", "codice 1" in m and "fastapi==99.0" in m and "[notice]" not in m, m)
try:
    u._run(["bash", "-c", f"echo '== Frontend'; printf '%s\\n' '{NOTICE}' >&2; exit 2"], cwd=tmp)
    ok("uscita 2 con solo avvisi: errore", False)
except RuntimeError as e:
    m = str(e).split("→", 1)[1]
    ok("uscita ≠ 0 con solo avvisi: errore con codice, senza spacciare il notice per causa", "codice 2" in m and "[notice]" not in m and "solo avvisi" in m, m)
with open(u.LOG_FILE) as f:
    registro = f.read()
ok("registro completo: comandi, codici e anche gli avvisi", "[codice 1]" in registro and "fastapi==99.0" in registro and "[notice]" in registro)

# --- deploy/pc/ricostruisci.sh vero, con pip/yarn finti ---
RIC = os.path.join(QUI, "..", "pc", "ricostruisci.sh")


def progetto(pip_corpo, yarn_corpo="exit 0", lock=True):
    p = tempfile.mkdtemp(dir=tmp)
    os.makedirs(os.path.join(p, "backend"))
    os.makedirs(os.path.join(p, "frontend"))
    open(os.path.join(p, "backend", "requirements.txt"), "w").write("fastapi\n")
    open(os.path.join(p, "frontend", "package.json"), "w").write("{}\n")
    if lock:
        open(os.path.join(p, "frontend", "yarn.lock"), "w").write("# lock\n")
    for nome, corpo in (("pip", pip_corpo), ("yarn", yarn_corpo)):
        f = os.path.join(p, nome)
        open(f, "w").write("#!/bin/bash\n" + corpo + "\n")
        os.chmod(f, 0o755)
    return p


def ricostruisci(p, frontend="1"):
    env = {"PATH": os.environ["PATH"], "HOME": tmp, "PROJECT_DIR": p, "BACKEND_PIP": os.path.join(p, "pip"),
           "YARN": os.path.join(p, "yarn"), "FRONTEND_BUILD": frontend, "PC_SERVICES": "", "RIPROVA_PAUSA": "0"}
    return REAL_RUN(["bash", RIC], capture_output=True, text=True, env=env)


BUILD_OK = 'if [ "$1" = build ]; then mkdir -p build && echo "<div id=root>" > build/index.html; fi; echo "warning qualcosa" >&2; exit 0'
p = progetto(f"printf '%s\\n' '{NOTICE}' >&2; exit 0", BUILD_OK)
r = ricostruisci(p)
ok("ricostruisci: pip con [notice] e yarn con warning → completato", r.returncode == 0 and "== Fatto" in r.stdout, r.stdout + r.stderr)
ok("ricostruisci: frontend compilato e verificato", os.path.exists(os.path.join(p, "frontend", "build", "index.html")) and "Compilazione frontend: completata" in r.stdout)
p = progetto("echo 'ERROR: No matching distribution found for fastapi' >&2; exit 1")
r = ricostruisci(p, "0")
ok("ricostruisci: errore pip reale → codice ≠ 0 con fase e causa", r.returncode != 0 and "No matching distribution" in r.stderr and "fase «Dipendenze backend»" in r.stderr, r.stderr[-400:])
p = progetto("exit 0", BUILD_OK, lock=False)
r = ricostruisci(p)
ok("ricostruisci: yarn.lock assente non è un errore", r.returncode == 0, r.stderr[-400:])
p = progetto("exit 0", 'if [ "$1" = build ]; then echo "Failed to compile."; exit 1; fi; exit 0')
r = ricostruisci(p)
ok("ricostruisci: compilazione fallita → errore con fase", r.returncode != 0 and "fase «Compilazione frontend»" in r.stderr, r.stderr[-400:])
p = progetto("exit 0", "exit 0")
r = ricostruisci(p)
ok("ricostruisci: build/index.html non rigenerato → errore", r.returncode != 0 and "non è stato rigenerato" in r.stderr, r.stderr[-400:])
u.LOCALE = False

print(f"\nRISULTATO: {sum(ESITI)}/{len(ESITI)} superati")
shutil.rmtree(tmp)
sys.exit(0 if all(ESITI) else 1)
