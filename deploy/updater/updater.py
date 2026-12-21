"""Servizio updater: riceve i comandi dal backend ed esegue git pull + rebuild dei container."""
import json
import os
import re
import subprocess
import threading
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

_lock = threading.Lock()
_state = {"stato": "idle", "fase": "", "errore": "", "iniziato": None, "terminato": None}


def _run(cmd, cwd=PROJECT_DIR, check=True, env=None):
    if env is None and cmd[0] == "docker" and not LOCALE:
        env = _env_compose("")  # mai le variabili dell'app ereditate dal container (vedi _env_compose)
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
    _log(f"$ {' '.join(cmd)}\n{r.stdout}{r.stderr}")
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} → {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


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
    _run(["docker", "compose", "--env-file", ".env", "up", "-d", "--build", "--remove-orphans", *SERVICES], cwd=DEPLOY_DIR, env=_env_compose(sha))
    _verifica_domini()


def _http(url: str, host: str) -> tuple:
    import urllib.request
    req = urllib.request.Request(url, headers={"Host": host})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read(200000).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return getattr(e, "code", 0), str(e)


def verifica_domini() -> list:
    """Controlli dopo l'aggiornamento: variabili del frontend, configurazione caricata da Caddy, risposta dei due domini.
    Ritorna l'elenco dei problemi (vuoto = tutto a posto)."""
    env = _env_file()
    problemi = []
    for var in ("DOMAIN", "APP_DOMAIN"):
        atteso = env.get(var, "").strip()
        if not atteso or atteso.startswith(":") or "://" in atteso:
            problemi.append(f"{var} in deploy/.env non è un dominio valido: «{atteso}»")
            continue
        ricevuto = _run(["docker", "compose", "--env-file", ".env", "exec", "-T", "frontend", "printenv", var], cwd=DEPLOY_DIR, check=False)
        if ricevuto != atteso:
            problemi.append(f"il frontend ha {var}=«{ricevuto}» invece di «{atteso}»")
    caddy = _run(["docker", "compose", "--env-file", ".env", "exec", "-T", "frontend", "wget", "-qO-", "http://localhost:2019/config/"], cwd=DEPLOY_DIR, check=False)
    try:
        host_caddy = set(re.findall(r'"host":\[([^\]]*)\]', caddy))
        host_caddy = {h.strip('"') for gruppo in host_caddy for h in gruppo.split(",")}
    except Exception:  # noqa: BLE001
        host_caddy = set()
    for var in ("DOMAIN", "APP_DOMAIN"):
        d = env.get(var, "").strip()
        if d and not d.startswith(":") and d not in host_caddy:
            problemi.append(f"Caddy non ha configurato il sito {d} ({var}); siti attivi: {', '.join(sorted(host_caddy)) or 'nessuno'}")
    if '":8080"' in caddy:
        problemi.append("Caddy ha un sito sulla porta :8080 (APP_DOMAIN vuoto o sbagliato al momento dell'avvio)")
    for var in ("DOMAIN", "APP_DOMAIN"):
        d = env.get(var, "").strip()
        if d and not d.startswith(":"):
            codice, corpo = _http("http://frontend:80/", d)
            if codice != 200 or 'id="root"' not in corpo:
                problemi.append(f"{d} non risponde con l'app (HTTP {codice})")
    return problemi


def _verifica_domini():
    _set(fase="Verifica dei domini…")
    import time
    for tentativo in range(6):  # Caddy impiega qualche secondo a partire
        problemi = verifica_domini()
        if not problemi:
            _log("verifica domini: OK")
            _set(verifica="ok")
            return
        time.sleep(5)
    _set(verifica="; ".join(problemi))
    raise RuntimeError("Verifica dopo l'aggiornamento NON superata: " + "; ".join(problemi))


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


def _aggiorna_updater():
    """Ricrea anche l'updater (nuovo codice e ambiente riletto da .env). Lo fa un container a parte, perché l'updater
    non può sostituire sé stesso mentre è in esecuzione."""
    if LOCALE:
        return
    deploy_dir = os.path.join(PROJECT_DIR, "deploy")
    _run(["docker", "run", "-d", "--rm", "-v", "/var/run/docker.sock:/var/run/docker.sock", "-v", f"{PROJECT_DIR}:{PROJECT_DIR}",
          "-w", deploy_dir, "docker:27-cli", "sh", "-c", "sleep 5; docker compose --env-file .env up -d --build --no-deps updater"], check=False)


def do_update():
    try:
        _set(stato="running", errore="", iniziato=datetime.now(timezone.utc).isoformat(), terminato=None)
        prev_hash = _run(["git", "rev-parse", "HEAD"])
        backup = _backup_db(prev_hash[:7])
        _save_prev({"precedente": _commit_info(prev_hash), "backup": backup})
        _set(fase="Scaricamento aggiornamenti da GitHub…")
        _allinea_remote()
        _run(["git", "fetch", "origin", BRANCH])
        _run(["git", "reset", "--hard", f"origin/{BRANCH}"])
        _rebuild()
        _set(stato="done", fase="Aggiornamento completato", terminato=datetime.now(timezone.utc).isoformat())
        _aggiorna_updater()
    except Exception as e:
        _log(f"ERRORE: {e}")
        _set(stato="error", errore=str(e), fase="", terminato=datetime.now(timezone.utc).isoformat())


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
        _set(stato="running", errore="", iniziato=datetime.now(timezone.utc).isoformat(), terminato=None)
        _set(fase=f"Ripristino versione {prev['precedente']['hash']}…")
        _run(["git", "reset", "--hard", prev["precedente"]["hash"]])
        if prev.get("backup") and os.path.exists(os.path.join(DEPLOY_DIR, "backups", prev["backup"])):
            _restore_db(prev["backup"])
        _rebuild()
        _set(stato="done", fase="Versione precedente ripristinata (programma e database)", terminato=datetime.now(timezone.utc).isoformat())
    except Exception as e:
        _log(f"ERRORE rollback: {e}")
        _set(stato="error", errore=str(e), fase="", terminato=datetime.now(timezone.utc).isoformat())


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
                return self._send(200, {"ok": True, "problemi": [], "nota": "installazione senza Docker: nessun controllo dei domini"})
            problemi = verifica_domini()
            return self._send(200, {"ok": not problemi, "problemi": problemi})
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
    HTTPServer(("127.0.0.1" if LOCALE else "0.0.0.0", int(os.environ.get("UPDATER_PORT", "9000"))), Handler).serve_forever()
