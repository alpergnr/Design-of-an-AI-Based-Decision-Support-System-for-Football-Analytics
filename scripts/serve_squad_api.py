"""Loopback-only computational API for the local Saha application."""
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import socket
from pathlib import Path
import sys
import threading
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.squad import filter_candidates, solve_assignment, solve_scenario, validate_parameters
from football_dss import squad_current
from football_dss.assistant import chat as assistant_chat
from football_dss.assistant.store import open_store
from football_dss.assistant.tools import AssistantTools

POOL = json.loads((ROOT / "data/processed/squad_pool_2024_2025.json").read_text(encoding="utf-8"))
CURRENT_PATH = ROOT / "data/processed/squad_pool_current.json"
CURRENT = json.loads(CURRENT_PATH.read_text(encoding="utf-8")) if CURRENT_PATH.exists() else None
SEASON_POOL_DIR = ROOT / "data/processed/squad_pools"
SEASON_POOLS = {}
SEASON_LOCK = threading.Lock()


def season_pool(season):
    """Current pool for the current season, otherwise the past-season pool (loaded on first use)."""
    if season in (None, "") or (CURRENT and season == CURRENT["config"]["season"]):
        if CURRENT is None:
            raise ValueError("Güncel kadro havuzu oluşturulmadı. scripts/build_current_squad_pool.py çalıştırın.")
        return CURRENT
    if not isinstance(season, str) or len(season) != 9 or season[4] != "/":
        raise ValueError("Geçersiz sezon.")
    with SEASON_LOCK:
        if season not in SEASON_POOLS:
            path = SEASON_POOL_DIR / (season.replace("/", "_") + ".json")
            if not path.exists():
                raise ValueError(f"{season} için kadro havuzu yok. scripts/build_season_squad_pools.py çalıştırın.")
            SEASON_POOLS[season] = json.loads(path.read_text(encoding="utf-8"))
        return SEASON_POOLS[season]
ORIGINS = {"http://127.0.0.1:4173", "http://localhost:4173"}
BUSY = threading.BoundedSemaphore(1)
CHAT_BUSY = threading.BoundedSemaphore(1)
CHAT_QUEUE_SECONDS = 240     # a new question waits for the running one instead of failing at once


class ClientGone(Exception):
    """The browser closed the request (page reload, tab closed); stop calling the model."""


def client_gone(connection):
    """True when the peer has closed the socket (non-destructive peek)."""
    try:
        connection.setblocking(False)
        try:
            return connection.recv(1, socket.MSG_PEEK) == b""
        finally:
            connection.setblocking(True)
    except (BlockingIOError, InterruptedError):
        return False
    except OSError:
        return True
RESEARCH_PATH = ROOT / "apps/web/saha-analitik/dist/data/research_summary.json"
try:
    ASSISTANT = AssistantTools(open_store(ROOT), CURRENT,
                               json.loads(RESEARCH_PATH.read_text(encoding="utf-8")) if RESEARCH_PATH.exists() else None)
except (OSError, ValueError, KeyError) as error:  # the squad API keeps working without the assistant
    ASSISTANT = None
    print(f"Asistan veritabanı açılamadı: {error}", flush=True)


@lru_cache(maxsize=64)
def minimum_cost(formation, league, minimum_minutes):
    params = {"formation": formation, "league": league, "minimum_minutes": minimum_minutes}
    return solve_assignment(filter_candidates(POOL, params), POOL["config"]["formations"][formation], objective="cost",
                            time_limit=POOL["config"]["solver"]["time_limit_seconds"], mip_gap=POOL["config"]["solver"]["mip_rel_gap"])


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def send_json(self, status, data):
        payload = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        origin = self.headers.get("Origin")
        if origin in ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.headers.get("Origin") and self.headers["Origin"] not in ORIGINS:
            return self.send_json(403, {"error": "Kaynak izni yok."})
        if urlsplit(self.path).path == "/api/health":
            return self.send_json(200, {"kind": "saha-squad-local-v1", "pool_version": POOL["pool_version"], "current_pool_version": CURRENT["pool_version"] if CURRENT else None, "robust": CURRENT is not None, "assistant": ASSISTANT is not None})
        if urlsplit(self.path).path == "/api/chat/status":
            if ASSISTANT is None:
                return self.send_json(200, {"ollama": False, "model_installed": False, "message": "Asistan veritabanı yüklenemedi; servis terminalini kontrol edin."})
            return self.send_json(200, {**assistant_chat.status(), "dataset_version": ASSISTANT.dataset_version})
        self.send_json(404, {"error": "Uç nokta bulunamadı."})

    def do_OPTIONS(self):
        if self.headers.get("Origin") not in ORIGINS:
            return self.send_json(403, {"error": "Kaynak izni yok."})
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", self.headers["Origin"])
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Vary", "Origin")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        if urlsplit(self.path).path == "/api/chat":
            return self.handle_chat()
        if urlsplit(self.path).path != "/api/optimize":
            return self.send_json(404, {"error": "Uç nokta bulunamadı."})
        if self.headers.get("Origin") and self.headers["Origin"] not in ORIGINS:
            return self.send_json(403, {"error": "Kaynak izni yok."})
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return self.send_json(415, {"error": "JSON içerik gerekiyor."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16384:
                raise ValueError("İstek boyutu geçersiz.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            current = isinstance(payload, dict) and payload.get("mode") == "current"
            if current:
                selected_pool = season_pool(payload.get("season"))
                squad_current.validate(payload, selected_pool)
            else:
                params = validate_parameters(payload, POOL)
        except (ValueError, UnicodeError) as error:
            return self.send_json(400, {"error": str(error)})
        if not BUSY.acquire(blocking=False):
            return self.send_json(429, {"error": "Başka bir kadro hesaplanıyor. Kısa süre sonra tekrar dene."})
        try:
            if current:
                return self.send_json(200, squad_current.scenario(selected_pool, payload))
            floor = minimum_cost(params["formation"], params["league"], params["minimum_minutes"])
            result = solve_scenario(POOL, params, minimum_result=floor)
            self.send_json(200, result)
        except Exception:
            self.send_json(500, {"error": "Kadro hesabı tamamlanamadı. Uygulama terminalini kontrol edin."})
            raise
        finally:
            BUSY.release()

    def handle_chat(self):
        if self.headers.get("Origin") and self.headers["Origin"] not in ORIGINS:
            return self.send_json(403, {"error": "Kaynak izni yok."})
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return self.send_json(415, {"error": "JSON içerik gerekiyor."})
        if ASSISTANT is None:
            return self.send_json(503, {"error": "Asistan veritabanı yüklenemedi; servis terminalini kontrol edin."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 32768:
                raise ValueError("İstek boyutu geçersiz.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("Geçersiz istek.")
            messages = assistant_chat.clean_history(payload.get("messages"))
        except (ValueError, UnicodeError) as error:
            return self.send_json(400, {"error": str(error)})
        if not CHAT_BUSY.acquire(timeout=CHAT_QUEUE_SECONDS):
            return self.send_json(429, {"error": "Asistan hâlâ önceki soruyu yanıtlıyor. Biraz sonra tekrar dene."})
        connection = self.connection

        def post(path, payload, timeout):
            if client_gone(connection):
                raise ClientGone()
            return assistant_chat._post(path, payload, timeout)

        try:
            return self.send_json(200, assistant_chat.run_chat(ASSISTANT, messages, post=post))
        except ClientGone:
            self.close_connection = True
            return None
        except assistant_chat.AssistantUnavailable as error:
            return self.send_json(503, {"error": str(error)})
        except Exception:
            self.send_json(500, {"error": "Asistan yanıtı üretilemedi. Servis terminalini kontrol edin."})
            raise
        finally:
            CHAT_BUSY.release()

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 4174), Handler)
    server.daemon_threads = True
    print("Local squad API: http://127.0.0.1:4174", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
