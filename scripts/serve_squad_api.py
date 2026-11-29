"""Loopback-only computational API for the local Saha application."""
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.squad import filter_candidates, solve_assignment, solve_scenario, validate_parameters
from football_dss import squad_current

POOL = json.loads((ROOT / "data/processed/squad_pool_2024_2025.json").read_text(encoding="utf-8"))
CURRENT_PATH = ROOT / "data/processed/squad_pool_current.json"
CURRENT = json.loads(CURRENT_PATH.read_text(encoding="utf-8")) if CURRENT_PATH.exists() else None
ORIGINS = {"http://127.0.0.1:4173", "http://localhost:4173"}
BUSY = threading.BoundedSemaphore(1)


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
            return self.send_json(200, {"kind": "saha-squad-local-v1", "pool_version": POOL["pool_version"], "current_pool_version": CURRENT["pool_version"] if CURRENT else None, "robust": CURRENT is not None})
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
        if urlsplit(self.path).path != "/api/optimize":
            return self.send_json(404, {"error": "Uç nokta bulunamadı."})
        if self.headers.get("Origin") and self.headers["Origin"] not in ORIGINS:
            return self.send_json(403, {"error": "Kaynak izni yok."})
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return self.send_json(415, {"error": "JSON içerik gerekiyor."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError("İstek boyutu geçersiz.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            current = isinstance(payload, dict) and payload.get("mode") == "current"
            if current:
                if CURRENT is None:
                    raise ValueError("Güncel kadro havuzu oluşturulmadı. scripts/build_current_squad_pool.py çalıştırın.")
                squad_current.validate(payload, CURRENT)
            else:
                params = validate_parameters(payload, POOL)
        except (ValueError, UnicodeError) as error:
            return self.send_json(400, {"error": str(error)})
        if not BUSY.acquire(blocking=False):
            return self.send_json(429, {"error": "Başka bir kadro hesaplanıyor. Kısa süre sonra tekrar dene."})
        try:
            if current:
                return self.send_json(200, squad_current.scenario(CURRENT, payload))
            floor = minimum_cost(params["formation"], params["league"], params["minimum_minutes"])
            result = solve_scenario(POOL, params, minimum_result=floor)
            self.send_json(200, result)
        except Exception:
            self.send_json(500, {"error": "Kadro hesabı tamamlanamadı. Uygulama terminalini kontrol edin."})
            raise
        finally:
            BUSY.release()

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
