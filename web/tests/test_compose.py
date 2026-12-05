"""docker-compose.yml, .env.example e Dockerfile, letti senza usare Docker.

Controllano le regole della specifica (§10). L'avvio vero si prova a parte, con Docker.
"""

import ast
import http.server
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

import pytest
import yaml
from dotenv import dotenv_values

RADICE = Path(__file__).resolve().parents[2]
COMPOSE = RADICE / "docker-compose.yml"
ESEMPIO = RADICE / ".env.example"
OBBLIGATORIE = {"POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"}
AGENTE = {
    "LMSTUDIO_URL": "http://host.docker.internal:1234/v1",
    "MODELLO": "google/gemma-4-e4b",
    "MCP_PRODOTTI_URL": "http://mcp_prodotti:8001/mcp",
    "MCP_LINEE_GUIDA_URL": "http://mcp_linee_guida:8002/mcp",
}
FACOLTATIVE = {"AGENTE_TIMEOUT": "120", "LOG_LEVEL": "INFO"} | AGENTE
# ${NOME}, ${NOME:-predefinito}, ${NOME:?messaggio}; "$$" è un dollaro vero, non una variabile.
VARIABILE = re.compile(r"(?<!\$)\$\{(\w+)(?:(:?[-?])([^}]*))?\}")


@pytest.fixture(scope="module")
def testo():
    return COMPOSE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def compose(testo):
    return yaml.safe_load(testo)


@pytest.fixture(scope="module")
def servizi(compose):
    return compose["services"]


def usate(valore):
    """Variabili usate nei valori (non nei commenti): {nome: {(operatore, testo)}}."""
    trovate = {}
    if isinstance(valore, dict):
        parti = [usate(v) for v in valore.values()]
    elif isinstance(valore, list):
        parti = [usate(v) for v in valore]
    else:
        parti = [{nome: {(op, resto)}} for nome, op, resto in VARIABILE.findall(str(valore))]
    for parte in parti:
        for nome, forme in parte.items():
            trovate.setdefault(nome, set()).update(forme)
    return trovate


def test_servizi(servizi):
    assert set(servizi) == {"frontend", "backend", "agente", "mcp_prodotti", "db"}


def test_nessun_servizio_resta_fuori_da_up(servizi):
    assert not [nome for nome, s in servizi.items() if "profiles" in s]


def test_nome_del_progetto_fisso(compose):
    # Altrimenti il volume delle chat cambierebbe nome con la cartella del clone.
    assert compose["name"] == "assistente-spesa"


# --- Porte ---


@pytest.mark.parametrize(
    ("servizio", "porte"),
    [
        ("frontend", ["127.0.0.1:8002:8002"]),
        ("backend", ["127.0.0.1:8001:8001"]),
        ("agente", None),
        ("mcp_prodotti", None),
        ("db", None),
    ],
)
def test_porte_sul_pc(servizi, servizio, porte):
    assert servizi[servizio].get("ports") == porte
    assert "network_mode" not in servizi[servizio]


# --- Immagini ---


@pytest.mark.parametrize(
    ("servizio", "dockerfile"),
    [
        ("frontend", "frontend/Dockerfile"),
        ("backend", "backend/Dockerfile"),
    ],
)
def test_immagini_di_web(servizi, servizio, dockerfile):
    assert servizi[servizio]["build"] == {"context": "./web", "dockerfile": dockerfile}
    assert (RADICE / "web" / dockerfile).is_file()


@pytest.mark.parametrize("componente", ["agente", "mcp_prodotti"])
def test_immagini_dei_componenti(servizi, componente):
    # Cartella intera: come costruirla lo decide il Dockerfile del responsabile.
    assert servizi[componente]["build"] == f"./{componente}"
    assert (RADICE / componente / "Dockerfile").is_file()


def test_immagine_di_postgres_con_versione(servizi):
    assert servizi["db"]["image"] == "postgres:17.12-alpine"


@pytest.mark.parametrize("cartella", ["frontend", "backend"])
def test_dockerfile_con_versione_fissata(cartella):
    righe = (RADICE / "web" / cartella / "Dockerfile").read_text(encoding="utf-8").splitlines()
    assert [r for r in righe if r.startswith("FROM ")] == ["FROM python:3.13-slim"]


def test_agente_finto_solo_per_i_test():
    # Si avvia con "python -m agente_finto": un'immagine farebbe pensare che serva ancora a Compose.
    assert "agente_finto" not in COMPOSE.read_text(encoding="utf-8")
    assert not (RADICE / "web/agente_finto/Dockerfile").exists()


# --- Ordine di avvio e controlli di salute ---


def test_ordine_di_avvio(servizi):
    attese = {nome: s.get("depends_on") for nome, s in servizi.items()}
    assert attese == {
        "frontend": {"backend": {"condition": "service_healthy"}},
        # L'agente basta che sia avviato: la pagina deve aprirsi anche se non risponde.
        "backend": {"db": {"condition": "service_healthy"}, "agente": {"condition": "service_started"}},
        "agente": None,
        "mcp_prodotti": None,
        "db": None,
    }


@pytest.mark.parametrize(
    ("servizio", "indirizzo"),
    [
        # Il front-end non ha un suo /salute: /api/salute è del back-end.
        ("frontend", "http://127.0.0.1:8002/"),
        ("backend", "http://127.0.0.1:8001/salute"),
        ("agente", "http://127.0.0.1:8000/salute"),
    ],
)
def test_salute_con_python(servizi, servizio, indirizzo):
    controllo = servizi[servizio]["healthcheck"]
    comando = controllo["test"]
    # Python e non curl, che nelle immagini "slim" non c'è.
    assert comando[:3] == ["CMD", "python", "-c"]
    assert len(comando) == 4
    assert re.findall(r"http://[^'\"]+", comando[3]) == [indirizzo]
    compile(comando[3], "healthcheck", "exec")
    assert "timeout=" in comando[3]


class _Salute(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(self.server.stato)
        self.end_headers()

    def log_message(self, *argomenti):
        pass


@pytest.mark.parametrize("servizio", ["frontend", "backend", "agente"])
@pytest.mark.parametrize(("stato", "riuscito"), [(200, True), (503, False)])
def test_salute_ignora_il_proxy_di_docker(servizi, servizio, stato, riuscito):
    """Docker può passare un proxy ai container: verso 127.0.0.1 non va usato, o nulla diventa healthy."""
    codice = servizi[servizio]["healthcheck"]["test"][3]
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Salute) as server:
        server.stato = stato
        threading.Thread(target=server.serve_forever, daemon=True).start()
        codice = re.sub(r"127\.0\.0\.1:\d+", f"127.0.0.1:{server.server_port}", codice)
        ambiente = {k: v for k, v in os.environ.items() if k.lower() not in ("no_proxy", "http_proxy")}
        # Porta 9: nessun proxy in ascolto.
        esito = subprocess.run([sys.executable, "-c", codice], env=ambiente | {"http_proxy": "http://127.0.0.1:9"},
                               capture_output=True, timeout=30)
        server.shutdown()
    assert (esito.returncode == 0) is riuscito, esito.stderr.decode(errors="replace")


def test_tempi_del_controllo_di_salute_dell_agente(servizi):
    """Il suo /salute interroga LM Studio e i server MCP: 2 s per collegarsi e 2 s per leggere."""
    controllo = servizi["agente"]["healthcheck"]
    attesa = int(re.search(r"timeout=(\d+)", controllo["test"][3])[1])
    assert attesa > 4
    # Docker non deve interrompere il comando prima che scada la sua attesa (avvio di Python compreso).
    assert int(controllo["timeout"].removesuffix("s")) >= attesa + 2
    # Ogni controllo apre anche due collegamenti MCP: più di rado degli altri servizi.
    assert int(controllo["interval"].removesuffix("s")) >= 15


def test_salute_del_database(servizi):
    tipo, comando = servizi["db"]["healthcheck"]["test"]
    assert tipo == "CMD-SHELL"
    # -h 127.0.0.1: alla prima creazione il server provvisorio ascolta solo sul socket locale.
    assert comando == "pg_isready -h 127.0.0.1 -U $${POSTGRES_USER} -d $${POSTGRES_DB}"


def test_prodotti_senza_controllo_di_salute(servizi):
    # Manca /salute nel server di Emanuele: si aggiunge quando arriva.
    assert "healthcheck" not in servizi["mcp_prodotti"]


# --- Configurazione ---


def test_indirizzi_interni(servizi):
    fissi = {
        "frontend": {"FRONTEND_HOST": "0.0.0.0", "FRONTEND_PORTA": "8002", "BACKEND_URL": "http://backend:8001"},
        "backend": {
            "BACKEND_HOST": "0.0.0.0",
            "BACKEND_PORTA": "8001",
            "AGENTE_URL": "http://agente:8000",
            "POSTGRES_HOST": "db",
            "POSTGRES_PORTA": "5432",
        },
    }
    for servizio, attesi in fissi.items():
        ambiente = servizi[servizio]["environment"]
        assert {k: ambiente.get(k) for k in attesi} == attesi, servizio


def test_stesso_tempo_massimo_per_front_end_e_back_end(servizi):
    attese = {servizi[s]["environment"]["AGENTE_TIMEOUT"] for s in ("frontend", "backend")}
    assert attese == {"${AGENTE_TIMEOUT:-120}"}


def test_livello_dei_log(servizi):
    assert {servizi[s]["environment"]["LOG_LEVEL"] for s in ("frontend", "backend")} == {"${LOG_LEVEL:-INFO}"}


def test_variabili_dell_agente(servizi):
    # Solo queste: indirizzo e porta di ascolto li fissa il suo Dockerfile.
    assert servizi["agente"]["environment"] == {n: f"${{{n}:-{v}}}" for n, v in AGENTE.items()}


def test_variabili_dell_agente_come_nel_suo_codice():
    """Se Emanuele aggiunge, rinomina o cambia una variabile, Compose va aggiornato."""
    codice = ast.parse((RADICE / "agente/src/agente/config.py").read_text(encoding="utf-8"))
    lette = {
        nodo.args[0].value: nodo.args[1].value
        for nodo in ast.walk(codice)
        if isinstance(nodo, ast.Call) and ast.unparse(nodo.func) == "os.environ.get"
    }
    assert {n: v for n, v in lette.items() if n not in ("AGENTE_HOST", "AGENTE_PORT")} == AGENTE


def test_agente_ascolta_nella_rete_di_docker():
    righe = (RADICE / "agente/Dockerfile").read_text(encoding="utf-8")
    assert "AGENTE_HOST=0.0.0.0" in righe and "AGENTE_PORT=8000" in righe


def test_credenziali_solo_a_database_e_back_end(servizi):
    con_password = {nome for nome, s in servizi.items() if "POSTGRES_PASSWORD" in str(s)}
    assert con_password == {"db", "backend"}
    # env_file darebbe tutto il .env, password compresa, anche a chi non serve.
    assert not [nome for nome, s in servizi.items() if "env_file" in s]


def test_credenziali_mai_scritte_nel_file(servizi):
    for servizio in ("db", "backend"):
        for nome in OBBLIGATORIE:
            valore = servizi[servizio]["environment"][nome]
            assert re.fullmatch(r"\$\{" + nome + r":\?[^}]+\}", valore), (servizio, nome)


def test_senza_env_compose_si_ferma_con_le_istruzioni(compose):
    variabili = usate(compose)
    assert set(variabili) == OBBLIGATORIE | set(FACOLTATIVE)
    for nome in OBBLIGATORIE:
        # ":?" e non "?": anche una variabile vuota è un errore.
        assert {(op, "copiare .env.example in .env" in messaggio) for op, messaggio in variabili[nome]} == {(":?", True)}
    for nome, predefinito in FACOLTATIVE.items():
        assert variabili[nome] == {(":-", predefinito)}


def test_esempio_con_tutte_le_variabili():
    esempio = dotenv_values(ESEMPIO)
    assert set(esempio) == OBBLIGATORIE | set(FACOLTATIVE)
    assert all(esempio.values())
    # Gli stessi valori predefiniti del Compose: copiare il file non cambia il comportamento.
    assert {n: esempio[n] for n in FACOLTATIVE} == FACOLTATIVE


def test_password_dell_esempio_e_un_segnaposto():
    assert dotenv_values(ESEMPIO)["POSTGRES_PASSWORD"] == "CAMBIARE_PASSWORD"


def test_env_fuori_da_git_e_dalle_immagini():
    regole = (RADICE / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in regole
    assert not [r for r in regole if r.startswith((".env.", ".env*", "*.example"))]
    assert ".env" in (RADICE / "web/.dockerignore").read_text(encoding="utf-8").splitlines()


# --- Dati e host ---


def test_chat_in_un_volume(compose, servizi):
    assert list(compose["volumes"]) == ["dati-postgres"]
    assert servizi["db"]["volumes"] == ["dati-postgres:/var/lib/postgresql/data"]
    assert "tmpfs" not in servizi["db"]


def test_agente_raggiunge_il_pc_anche_su_linux(servizi):
    # LM Studio gira sul PC, non in un container.
    assert servizi["agente"]["extra_hosts"] == ["host.docker.internal:host-gateway"]
