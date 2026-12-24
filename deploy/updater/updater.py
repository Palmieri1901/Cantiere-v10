"""Servizio updater: riceve i comandi dal backend ed esegue git pull + rebuild dei container."""
import hashlib
import json
import os
import subprocess
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

PROJECT_DIR = os.environ["PROJECT_DIR"]
DEPLOY_DIR = os.path.join(PROJECT_DIR, "deploy")
TOKEN = os.environ["UPDATER_TOKEN"]
BRANCH = os.environ.get("UPDATE_BRANCH", "main")
REPO = os.environ.get("UPDATE_REPO", "").strip()  # es. https://github.com/utente/cantiere-v10.git
DB_NAME = os.environ.get("DB_NAME", "portomare")
STATE_FILE = os.path.join(DEPLOY_DIR, "backups", "updater-state.json")
LOG_FILE = os.path.join(DEPLOY_DIR, "backups", "updater.log")
SERVICES = ["backend", "frontend"]
LOCALE = os.environ.get("UPDATER_MODE", "docker") == "locale"  # PC senza Docker (servizi systemd)
REBUILD_CMD = os.environ.get("REBUILD_CMD") or os.path.join(DEPLOY_DIR, "pc", "ricostruisci.sh")
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
RUN_FILE = os.path.join(DEPLOY_DIR, "backups", "updater-run.json")  # stato dell'ultimo aggiornamento, sopravvive al riavvio
SOURCE = os.path.join(DEPLOY_DIR, "updater", "updater.py")
HELPER = "cantiere-updater-helper"
HELPER_EXIT = os.path.join(DEPLOY_DIR, "backups", "updater-helper.exit")
HELPER_LOG = os.path.join(DEPLOY_DIR, "backups", "updater-helper.log")
DC = ["docker", "compose", "--env-file", ".env"]

_lock = threading.Lock()
_state = {"stato": "idle", "fase": "", "errore": "", "iniziato": None, "terminato": None}


def _run(cmd, cwd=PROJECT_DIR, check=True, env=None):
    if env is None and cmd[0] == "docker" and not LOCALE:
        env = _env_compose("")  # mai le variabili dell'app ereditate dal container (vedi _env_compose)
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
    _log(f"$ {' '.join(cmd)}  [codice {r.returncode}]\n{r.stdout}{r.stderr}")  # registro completo, sempre
    if check and r.returncode != 0:  # conta SOLO il codice di uscita: stderr può contenere semplici avvisi
        uscita = (r.stdout or "") + "\n" + (r.stderr or "")
        raise RuntimeError(f"{' '.join(cmd)} → codice {r.returncode}: {_sintesi(uscita.strip())}")
    return r.stdout.strip()


AVVISI = ("[notice]", "warning", "npm warn", "deprecation", "info ", "== ")


def _sintesi(testo: str) -> str:
    """Righe utili di un comando FALLITO: prima gli errori veri (yarn/pip/npm/python), mai gli avvisi (pip [notice],
    warning di yarn). Senza righe di errore: le ultime righe non di avviso. Il log completo resta in LOG_FILE."""
    righe = [x.strip() for x in testo.replace(" warning ", "\nwarning ").replace(" error ", "\nerror ").splitlines() if x.strip()]
    errori = [x for x in righe if x.lower().startswith(("error", "npm err", "fatal", "traceback", "failed", "e:"))
              or "Error:" in x or "ERRORE" in x]
    altre = [x for x in righe if not x.lower().startswith(AVVISI)]
    scelte = errori[-5:] or altre[-5:]
    if not scelte:
        return "nessun messaggio d'errore (solo avvisi): vedi il registro deploy/backups/updater.log"
    return " | ".join(scelte)[:1500]


def _log(msg):
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, "a") as f:
        f.write(f"[{datetime.now(timezone.utc).isoformat(timespec='seconds')}] {msg}\n")


def _load_prev():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def _save_prev(d):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(d, f)


def _commit_info(ref):
    out = _run(["git", "log", "-1", "--format=%h|%cI|%s", ref], check=False)
    if not out or "|" not in out:
        return None
    h, d, s = out.split("|", 2)
    s = s.strip()
    return {"hash": h, "data": d, "messaggio": s[:160] + ("…" if len(s) > 160 else "")}


def _allinea_remote():
    if not REPO:
        return
    attuale = _run(["git", "remote", "get-url", "origin"], check=False)
    if attuale != REPO:
        if attuale:
            _run(["git", "remote", "set-url", "origin", REPO])
        else:
            _run(["git", "remote", "add", "origin", REPO])


def status():
    fetch_err = ""
    try:
        _allinea_remote()
        _run(["git", "fetch", "origin", BRANCH])
    except Exception as e:
        fetch_err = str(e).splitlines()[-1][:200]
    corrente = _commit_info("HEAD")
    remoto = _commit_info(f"origin/{BRANCH}")
    behind = int(_run(["git", "rev-list", "--count", f"HEAD..origin/{BRANCH}"], check=False) or 0)
    novita = []
    if behind:
        out = _run(["git", "log", "--format=%h|%cI|%s", f"HEAD..origin/{BRANCH}"], check=False)
        for line in out.splitlines():
            h, d, s = line.split("|", 2)
            novita.append({"hash": h, "data": d, "messaggio": s.strip()[:160]})
    prev = _load_prev()
    with _lock:
        st = dict(_state)
    return {
        "disponibile": True, "branch": BRANCH, "repo": REPO or _run(["git", "remote", "get-url", "origin"], check=False), "corrente": corrente, "remoto": remoto,
        "aggiornamenti": behind, "novita": novita, "errore_fetch": fetch_err,
        "precedente": prev.get("precedente"), "backup_pre_update": prev.get("backup"),
        **st,
    }


def _set(**kw):
    with _lock:
        _state.update(kw)
        snap = dict(_state)
    try:
        os.makedirs(os.path.dirname(RUN_FILE), exist_ok=True)
        with open(RUN_FILE, "w") as f:
            json.dump(snap, f)
    except OSError as e:
        _log(f"stato non salvato: {e}")


def _sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


CODICE_AVVIO = _sha256(os.path.abspath(__file__))  # codice davvero in esecuzione (sul PC il file su disco cambia col git reset)


def _env_file() -> dict:
    """Valori ATTUALI di deploy/.env (riletti a ogni uso: l'ambiente dell'updater è fermo a quando è stato creato)."""
    out = {}
    with open(os.path.join(DEPLOY_DIR, ".env"), encoding="utf-8") as f:
        for riga in f:
            riga = riga.strip()
            if not riga or riga.startswith("#") or "=" not in riga:
                continue
            k, v = riga.split("=", 1)
            v = v.split(" #", 1)[0].strip()
            out[k.strip().removeprefix("export ").strip()] = v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in "'\"" else v
    return out


def _env_compose(sha: str) -> dict:
    """Ambiente pulito per docker compose: SOLO cio che serve a docker, mai le variabili dell'app ereditate dal container
    (Compose dà loro la precedenza su .env: un vecchio APP_DOMAIN=:8080 rimasto qui sovrascriveva quello giusto)."""
    base = {k: os.environ[k] for k in ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONFIG", "DOCKER_CERT_PATH", "DOCKER_TLS_VERIFY") if k in os.environ}
    return {**base, "APP_COMMIT": sha}


def _rebuild():
    _set(fase="Ricostruzione container (può richiedere alcuni minuti)…")
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=PROJECT_DIR, capture_output=True, text=True).stdout.strip()
    if LOCALE:
        return _run(["bash", REBUILD_CMD], env={**os.environ, "APP_COMMIT": sha})
    env = _env_compose(sha)
    _run([*DC, "build", *SERVICES, "updater"], cwd=DEPLOY_DIR, env=env)  # anche l'immagine dell'updater col nuovo codice
    _run([*DC, "up", "-d", "--no-deps", "--force-recreate", "--remove-orphans", *SERVICES], cwd=DEPLOY_DIR, env=env)
    # La verifica dei domini la fa il NUOVO updater dopo la sostituzione (_completa_handoff): così un errore nel codice
    # di verifica non può mai impedire che arrivi la sua correzione.


def verifica_updater() -> list:
    """Il codice in esecuzione deve essere identico a deploy/updater/updater.py del repository."""
    try:
        attivo, repo = CODICE_AVVIO, _sha256(SOURCE)
    except OSError as e:
        return [f"impossibile confrontare l'updater con il repository: {e}"]
    if attivo != repo:
        dove = "il servizio gebnautica-updater non è stato riavviato" if LOCALE else "il container updater non è stato ricostruito"
        return [f"l'updater in esecuzione (sha256 {attivo[:12]}…) non corrisponde a deploy/updater/updater.py del repository "
                f"(sha256 {repo[:12]}…): {dove}"]
    return []


def verifica_compose(env: dict) -> list:
    """Come Docker Compose risolve le variabili (stesso ambiente pulito usato per l'aggiornamento)."""
    out = _run([*DC, "config", "--format", "json"], cwd=DEPLOY_DIR, check=False)
    try:
        servizi = json.loads(out)["services"]
    except Exception:  # noqa: BLE001
        return [f"docker compose config non leggibile: {out[:200]}"]
    problemi = []
    fe = servizi.get("frontend", {})
    for var in ("DOMAIN", "APP_DOMAIN"):
        risolto = (fe.get("environment") or {}).get(var)
        if risolto != env.get(var):
            problemi.append(f"docker compose risolve {var}=«{risolto}» per il frontend invece di «{env.get(var)}»")
    arg = ((fe.get("build") or {}).get("args") or {}).get("REACT_APP_APP_DIPENDENTI_HOST")
    if arg != env.get("APP_DOMAIN"):
        problemi.append(f"il frontend viene compilato con REACT_APP_APP_DIPENDENTI_HOST=«{arg}» invece di «{env.get('APP_DOMAIN')}»")
    fuori = [v for v in ("DOMAIN", "APP_DOMAIN", "FRONTEND_URL") if v in ((servizi.get("updater") or {}).get("environment") or {})]
    if fuori:
        problemi.append(f"il servizio updater riceve {', '.join(fuori)}: non deve (rimuovere env_file dal servizio updater)")
    return problemi


def _http(url: str, host: str) -> tuple:
    import urllib.request
    req = urllib.request.Request(url, headers={"Host": host})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read(200000).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return getattr(e, "code", 0), str(e)


def verifica_domini(avvisi: list = None, attesa_caddy: int = 90) -> list:
    """Controlli dopo l'aggiornamento: variabili del frontend, configurazione caricata da Caddy, risposta dei due domini.
    Ritorna l'elenco dei problemi (vuoto = tutto a posto)."""
    env = _env_file()
    problemi = verifica_compose(env)
    for var in ("DOMAIN", "APP_DOMAIN"):
        atteso = env.get(var, "").strip()
        if not atteso or atteso.startswith(":") or "://" in atteso:
            problemi.append(f"{var} in deploy/.env non è un dominio valido: «{atteso}»")
            continue
        ricevuto = _run([*DC, "exec", "-T", "frontend", "printenv", var], cwd=DEPLOY_DIR, check=False)
        if ricevuto != atteso:
            problemi.append(f"il frontend ha {var}=«{ricevuto}» invece di «{atteso}»")
    domini = [env.get(v, "").strip() for v in ("DOMAIN", "APP_DOMAIN")]
    domini = [d for d in domini if d and not d.startswith(":") and "://" not in d]
    http_ok = []
    for d in domini:
        codice, corpo = _http("http://frontend:80/", d)
        if codice != 200 or 'id="root"' not in corpo:
            problemi.append(f"{d} non risponde con l'app (HTTP {codice})")
        else:
            http_ok.append(d)
    esito, dato = caddy_config(attesa_caddy)
    if esito == "ok":
        host, listen = caddy_host(dato)
        for var in ("DOMAIN", "APP_DOMAIN"):
            d = env.get(var, "").strip()
            if d in domini and d not in host:
                problemi.append(f"Caddy non ha configurato il sito {d} ({var}); siti attivi: {', '.join(sorted(host)) or 'nessuno'}")
        if ":8080" in listen:
            problemi.append("Caddy ha un sito sulla porta :8080 (APP_DOMAIN vuoto o sbagliato al momento dell'avvio)")
    else:
        # API di Caddy non interrogabile: NON significa siti assenti. Se entrambi i domini rispondono con l'app,
        # Caddy li sta servendo → avviso; altrimenti l'errore HTTP sopra resta il problema reale.
        motivo = {"non_disponibile": f"API di Caddy non raggiungibile per {attesa_caddy} s",
                  "json_non_valido": "API di Caddy ha risposto con una configurazione non leggibile"}[esito]
        nota = f"{motivo} ({dato}): siti configurati non verificabili"
        if avvisi is not None and len(http_ok) == len(domini) == 2:
            avvisi.append(nota + "; entrambi i domini rispondono con l'app")
        else:
            problemi.append(nota)
    return problemi


CADDY_API = ["http://127.0.0.1:2019/config/", "http://localhost:2019/config/"]


def caddy_config(attesa_max: int = 90):
    """Configurazione attiva di Caddy, con tentativi a intervalli crescenti fino a attesa_max secondi.
    Ritorna ("ok", dict) | ("non_disponibile", motivo) | ("json_non_valido", motivo)."""
    inizio, pausa, esito = time.monotonic(), 1, ("non_disponibile", "nessun tentativo")
    n = 0
    while True:
        # Caddy ascolta su 127.0.0.1:2019; "localhost" nel container alpine può risolvere a ::1 → Connection refused
        url = CADDY_API[n % len(CADDY_API)]
        n += 1
        r = subprocess.run([*DC, "exec", "-T", "frontend", "wget", "-q", "-T", "10", "-O-", url],
                           cwd=DEPLOY_DIR, capture_output=True, text=True, env=_env_compose(""))
        if r.returncode != 0 or not r.stdout.strip():
            esito = ("non_disponibile", (r.stderr or r.stdout or f"codice {r.returncode}").strip()[:200])
        else:
            try:
                cfg = json.loads(r.stdout)
                if isinstance(cfg, dict):
                    return "ok", cfg
                esito = ("json_non_valido", f"tipo {type(cfg).__name__}")
            except ValueError as e:
                esito = ("json_non_valido", str(e)[:200])
        trascorso = time.monotonic() - inizio
        if trascorso >= attesa_max:
            _log(f"verifica Caddy: {esito[0]} dopo {int(trascorso)} s: {esito[1]}")
            return esito
        time.sleep(min(pausa, max(0.1, attesa_max - trascorso)))
        pausa = min(pausa * 2, 15)


def caddy_host(cfg: dict) -> tuple:
    """Host e indirizzi di ascolto dei server HTTP di Caddy (route e subroute annidate)."""
    host, listen = set(), set()

    def rotte(routes):
        for r in routes or []:
            for m in r.get("match") or []:
                host.update(m.get("host") or [])
            for h in r.get("handle") or []:
                rotte(h.get("routes"))
    for srv in (((cfg.get("apps") or {}).get("http") or {}).get("servers") or {}).values():
        listen.update(srv.get("listen") or [])
        rotte(srv.get("routes"))
    return host, listen


class VerificaFallita(RuntimeError):
    pass


def _tipo(e) -> str:
    return "verifica" if isinstance(e, VerificaFallita) or str(e).startswith("Verifica dopo l'aggiornamento NON superata") else ""


def _verifica_domini():
    _set(fase="Verifica dei domini…")
    for tentativo in range(3):  # il frontend può impiegare qualche secondo a rispondere
        avvisi = []
        problemi = verifica_domini(avvisi, attesa_caddy=90 if tentativo == 0 else 30)
        if not problemi:
            _log("verifica domini: OK" + (" (avvisi: " + "; ".join(avvisi) + ")" if avvisi else ""))
            _set(verifica="ok", avvisi=avvisi)
            return
        time.sleep(5)
    _set(verifica="; ".join(problemi), avvisi=avvisi)
    raise VerificaFallita("Verifica dopo l'aggiornamento NON superata: " + "; ".join(problemi))


def _backup_db(tag):
    _set(fase="Backup del database…")
    name = f"pre-update-{tag}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.gz"
    if LOCALE:
        os.makedirs(os.path.join(DEPLOY_DIR, "backups"), exist_ok=True)
        _run(["mongodump", f"--uri={MONGO_URL}", f"--db={DB_NAME}", f"--archive={os.path.join(DEPLOY_DIR, 'backups', name)}", "--gzip"])
        return name
    _run(["docker", "compose", "exec", "-T", "mongo", "mongodump", "--uri=mongodb://localhost:27017",
          f"--db={DB_NAME}", f"--archive=/tmp/{name}", "--gzip"], cwd=DEPLOY_DIR)
    _run(["sh", "-c", f"docker compose cp mongo:/tmp/{name} ./backups/{name}"], cwd=DEPLOY_DIR)
    return name


def _leggi_helper():
    try:
        with open(HELPER_EXIT) as f:
            codice = int(f.read().strip() or "1")
    except (OSError, ValueError):
        return None, ""
    try:
        with open(HELPER_LOG) as f:
            log = f.read()[-600:].strip()
    except OSError:
        log = ""
    return codice, log


def _aggiorna_updater():
    """Sostituisce il container updater con l'immagine appena costruita. Lo fa un container di servizio (stessa immagine
    nuova), perché un processo non può ricreare il proprio container; l'esito viene scritto su disco e letto sia da
    questo processo (se sopravvive = sostituzione fallita) sia dal nuovo updater all'avvio (_riprendi)."""
    if LOCALE:
        if CODICE_AVVIO != _sha256(SOURCE):  # PC: systemd (Restart=always) riavvia il servizio col nuovo codice
            _log("updater: nuovo codice su disco, riavvio del servizio gebnautica-updater")
            _set(stato="done", fase="Aggiornamento completato", terminato=datetime.now(timezone.utc).isoformat())
            threading.Timer(3, lambda: os._exit(0)).start()
        return
    _set(fase="Riavvio dell'updater con il nuovo codice…", handoff=True)
    for p in (HELPER_EXIT, HELPER_LOG):
        if os.path.exists(p):
            os.remove(p)
    _run(["docker", "rm", "-f", HELPER], check=False)
    _run([*DC, "run", "-d", "--rm", "--no-deps", "--name", HELPER, "-w", DEPLOY_DIR, "updater", "sh", "-c",
          f"docker compose --env-file .env up -d --no-deps --force-recreate updater > {HELPER_LOG} 2>&1; echo $? > {HELPER_EXIT}"],
         cwd=DEPLOY_DIR, env=_env_compose(""))
    for _ in range(120):  # fino a 4 minuti
        codice, log = _leggi_helper()
        if codice is not None:
            if codice != 0:
                raise RuntimeError(f"ricreazione del container updater fallita (codice {codice}): {log}")
            break
        time.sleep(2)
    else:
        raise RuntimeError("ricreazione del container updater: nessun esito dopo 4 minuti (vedi backups/updater-helper.log)")
    time.sleep(30)  # se il container fosse stato ricreato questo processo sarebbe già terminato
    raise RuntimeError("il container updater non è stato sostituito: è ancora in esecuzione il vecchio codice")


def _completa_handoff():
    """Eseguito dal NUOVO updater all'avvio, se l'aggiornamento era in fase di riavvio: esito + controlli finali."""
    try:
        for _ in range(60):
            codice, log = _leggi_helper()
            if codice is not None:
                break
            time.sleep(2)
        if codice is None:
            raise RuntimeError("esito della ricreazione dell'updater non trovato (vedi backups/updater-helper.log)")
        if codice != 0:
            raise RuntimeError(f"ricreazione del container updater fallita (codice {codice}): {log}")
        problemi = verifica_updater()
        if problemi:
            raise VerificaFallita("Verifica dopo l'aggiornamento NON superata: " + "; ".join(problemi))
        _verifica_domini()
        _set(stato="done", handoff=False, fase="Aggiornamento completato e verificato (updater, frontend, domini)",
             terminato=datetime.now(timezone.utc).isoformat())
        _log("aggiornamento completato: updater sostituito e verificato")
    except Exception as e:
        _log(f"ERRORE: {e}")
        _set(stato="error", handoff=False, errore=str(e), errore_tipo=_tipo(e), fase="", terminato=datetime.now(timezone.utc).isoformat())


def _esito_verifica_manuale(problemi: list, avvisi: list):
    """Una verifica ripetuta e superata chiude un vecchio errore di VERIFICA (non errori di build, backup, git…)."""
    with _lock:
        st = dict(_state)
    if st.get("stato") == "running":
        return
    ora = datetime.now(timezone.utc).isoformat()
    if problemi:
        return _set(verifica="; ".join(problemi), avvisi=avvisi, verificato=ora)
    if st.get("stato") == "error" and (st.get("errore_tipo") == "verifica" or _tipo(RuntimeError(st.get("errore") or ""))):
        _log(f"verifica ripetuta superata: chiuso l'errore precedente «{st.get('errore')}»")
        return _set(stato="done", errore="", errore_tipo="", verifica="ok", avvisi=avvisi, verificato=ora,
                    fase="Aggiornamento completato (verifica ripetuta superata)")
    _set(verifica="ok", avvisi=avvisi, verificato=ora)


def _riprendi():
    try:
        with open(RUN_FILE) as f:
            st = json.load(f)
    except (OSError, ValueError):
        return
    with _lock:
        _state.update(st)
    if st.get("stato") != "running":
        return
    if st.get("handoff") and not LOCALE:
        return threading.Thread(target=_completa_handoff, daemon=True).start()
    _set(stato="error", errore="aggiornamento interrotto: l'updater si è riavviato prima della fine", fase="",
         terminato=datetime.now(timezone.utc).isoformat())


def do_update():
    try:
        _set(stato="running", errore="", errore_tipo="", verifica="", avvisi=[], handoff=False, iniziato=datetime.now(timezone.utc).isoformat(), terminato=None)
        prev_hash = _run(["git", "rev-parse", "HEAD"])
        backup = _backup_db(prev_hash[:7])
        _save_prev({"precedente": _commit_info(prev_hash), "backup": backup})
        _set(fase="Scaricamento aggiornamenti da GitHub…")
        _allinea_remote()
        _run(["git", "fetch", "origin", BRANCH])
        _run(["git", "reset", "--hard", f"origin/{BRANCH}"])
        _rebuild()
        _aggiorna_updater()  # in Docker non ritorna: il processo viene sostituito, il nuovo updater chiude l'aggiornamento
        _set(stato="done", fase="Aggiornamento completato", terminato=datetime.now(timezone.utc).isoformat())
    except Exception as e:
        _log(f"ERRORE: {e}")
        _set(stato="error", handoff=False, errore=str(e), errore_tipo=_tipo(e), fase="", terminato=datetime.now(timezone.utc).isoformat())


def _restore_db(name):
    _set(fase="Ripristino del database dalla copia di sicurezza…")
    if LOCALE:
        return _run(["mongorestore", f"--uri={MONGO_URL}", "--drop", "--gzip", f"--archive={os.path.join(DEPLOY_DIR, 'backups', name)}"])
    _run(["sh", "-c", f"docker compose cp ./backups/{name} mongo:/tmp/{name}"], cwd=DEPLOY_DIR)
    _run(["docker", "compose", "exec", "-T", "mongo", "mongorestore", "--uri=mongodb://localhost:27017", "--drop", "--gzip",
          f"--archive=/tmp/{name}"], cwd=DEPLOY_DIR)


def do_rollback():
    try:
        prev = _load_prev()
        if not prev.get("precedente"):
            raise RuntimeError("Nessuna versione precedente registrata")
        _set(stato="running", errore="", errore_tipo="", verifica="", avvisi=[], handoff=False, iniziato=datetime.now(timezone.utc).isoformat(), terminato=None)
        _set(fase=f"Ripristino versione {prev['precedente']['hash']}…")
        _run(["git", "reset", "--hard", prev["precedente"]["hash"]])
        if prev.get("backup") and os.path.exists(os.path.join(DEPLOY_DIR, "backups", prev["backup"])):
            _restore_db(prev["backup"])
        _rebuild()
        _aggiorna_updater()
        _set(stato="done", fase="Versione precedente ripristinata (programma e database)", terminato=datetime.now(timezone.utc).isoformat())
    except Exception as e:
        _log(f"ERRORE rollback: {e}")
        _set(stato="error", handoff=False, errore=str(e), errore_tipo=_tipo(e), fase="", terminato=datetime.now(timezone.utc).isoformat())


def _start(fn):
    with _lock:
        if _state["stato"] == "running":
            return False
    threading.Thread(target=fn, daemon=True).start()
    return True


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _auth(self):
        if self.headers.get("X-Updater-Token") != TOKEN:
            self._send(401, {"detail": "token non valido"})
            return False
        return True

    def do_GET(self):
        if not self._auth():
            return
        if self.path == "/status":
            return self._send(200, status())
        if self.path == "/state":
            with _lock:
                return self._send(200, dict(_state))
        if self.path == "/log":
            try:
                with open(LOG_FILE) as f:
                    lines = f.readlines()[-200:]
            except FileNotFoundError:
                lines = []
            return self._send(200, {"log": "".join(lines)})
        if self.path == "/verifica":
            if LOCALE:
                problemi = verifica_updater()
                return self._send(200, {"ok": not problemi, "problemi": problemi, "avvisi": [],
                                        "nota": "installazione senza Docker: controllato l'updater (i domini non si verificano sul PC)"})
            avvisi = []
            problemi = verifica_updater() + verifica_domini(avvisi, attesa_caddy=60)  # sotto il limite di 100 s di Cloudflare
            _esito_verifica_manuale(problemi, avvisi)
            return self._send(200, {"ok": not problemi, "problemi": problemi, "avvisi": avvisi})
        self._send(404, {"detail": "not found"})

    def do_POST(self):
        if not self._auth():
            return
        if self.path == "/update":
            ok = _start(do_update)
        elif self.path == "/rollback":
            ok = _start(do_rollback)
        else:
            return self._send(404, {"detail": "not found"})
        self._send(200 if ok else 409, {"avviato": ok})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    subprocess.run(["git", "config", "--global", "--add", "safe.directory", "*"], check=False)
    _log("updater avviato")
    _riprendi()
    HTTPServer(("127.0.0.1" if LOCALE else "0.0.0.0", int(os.environ.get("UPDATER_PORT", "9000"))), Handler).serve_forever()
