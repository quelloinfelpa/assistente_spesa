"""Esegue un caso di prova passando dal front-end (http://127.0.0.1:8080/api/...), come la pagina.

Uso: python caso.py <nome_caso> <file_uscita.json> "<domanda 1>" ["<domanda 2>" ...]
Tutte le domande vanno nella stessa conversazione nuova. Salva richieste, risposte, codici HTTP,
durate e la conversazione riletta dal database (GET /api/chat/{id}).
"""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = "http://127.0.0.1:8080/api"
APRI = urllib.request.build_opener(urllib.request.ProxyHandler({}))
PROGETTO = ["docker", "compose", "-p", "prova_web"]
REPO = "C:/Users/Ciccio/AppData/Local/Temp/claude/s/494083889424/scratchpad/prova_web/repo"


def chiama(metodo, percorso, corpo=None, timeout=760):
    dati = None if corpo is None else json.dumps(corpo).encode("utf-8")
    req = urllib.request.Request(BASE + percorso, data=dati, method=metodo)
    if dati is not None:
        req.add_header("Content-Type", "application/json")
    inizio = time.perf_counter()
    try:
        with APRI.open(req, timeout=timeout) as r:
            stato, testo = r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        stato, testo = e.code, e.read().decode("utf-8")
    durata = round(time.perf_counter() - inizio, 1)
    try:
        corpo_r = json.loads(testo) if testo else None
    except ValueError:
        corpo_r = testo
    return stato, durata, corpo_r


def log_agente(da, da_utc):
    # --since ha la precisione del secondo: si tengono solo le righe con timestamp >= inizio esatto.
    r = subprocess.run(PROGETTO + ["logs", "--no-color", "-t", "--since", da, "agente"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       cwd=REPO)
    righe = []
    for riga in r.stdout.splitlines():
        parti = riga.split("|", 1)
        ts = parti[1].strip().split(" ", 1)[0] if len(parti) == 2 else ""
        if ts >= da_utc:
            righe.append(riga)
    return righe


def main():
    nome, uscita, domande = sys.argv[1], sys.argv[2], sys.argv[3:]
    stato, _, chat = chiama("POST", "/chat", {})
    assert stato == 201, (stato, chat)
    chat_id = chat["id"]
    turni = []
    for domanda in domande:
        adesso = datetime.now(timezone.utc)
        da = adesso.astimezone().isoformat(timespec="seconds")
        da_utc = adesso.strftime("%Y-%m-%dT%H:%M:%S.%f")
        print(f"[{nome}] chat {chat_id}: invio {domanda!r} alle {da}", flush=True)
        stato, durata, corpo = chiama("POST", f"/chat/{chat_id}/messaggi", {"messaggio": domanda})
        righe = log_agente(da, da_utc)
        chiamate_modello = sum("chat/completions" in r for r in righe)
        avvisi = [r for r in righe if "WARNING" in r or "ERROR" in r]
        turni.append({"domanda": domanda, "inizio": da, "http": stato, "durata_s": durata,
                      "chiamate_modello_log": chiamate_modello, "avvisi_log_agente": avvisi,
                      "risposta_api": corpo})
        strumenti = []
        if isinstance(corpo, dict) and "risposta" in corpo:
            strumenti = [(s["nome"], s["esito"], s.get("codice"), s["durata_ms"])
                         for s in corpo["risposta"]["strumenti"]]
        print(f"[{nome}] HTTP {stato} in {durata} s, chiamate modello {chiamate_modello}, "
              f"strumenti {strumenti}", flush=True)
    stato_r, _, riletta = chiama("GET", f"/chat/{chat_id}")
    risultato = {"caso": nome, "chat_id": chat_id, "turni": turni,
                 "rilettura": {"http": stato_r, "chat": riletta}}
    with open(uscita, "w", encoding="utf-8") as f:
        json.dump(risultato, f, ensure_ascii=False, indent=2)
    print(f"[{nome}] salvato in {uscita}", flush=True)


if __name__ == "__main__":
    main()
