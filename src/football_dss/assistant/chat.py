"""Tool-calling chat loop on a local Ollama model, with a numeric faithfulness check.

The model only chooses tools and writes prose. Every number in the final answer is checked
against the numbers the tools returned (and the user's own question); numbers that cannot be
traced are reported to the interface instead of being silently trusted.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

from .tools import TOOL_SCHEMAS, ToolError

OLLAMA_HOST = os.environ.get("SAHA_OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.environ.get("SAHA_OLLAMA_MODEL", "qwen2.5:7b")
MAX_TOOL_ROUNDS = 4
MAX_TOOL_CHARS = 6000
MAX_HISTORY = 8
MAX_USER_CHARS = 1000

SYSTEM_PROMPT = """Sen "Saha" futbol analitiği karar destek sisteminin asistanısın. Türkçe, kısa ve net yanıt ver.

Veri: Avrupa'nın 5 büyük ligi (Premier League, La Liga, Serie A, Bundesliga, Ligue 1), 2017/18–{latest} sezonları.
Güncel sezon {latest} devam ediyor; performans ve sıralama sorularında son tamamlanan sezon {completed} kullanılır.

Kurallar:
1. Oyuncu, kulüp, istatistik, piyasa değeri, kadro veya deney sonucu içeren HER soruda önce uygun aracı çağır. Bilgiyi kendi hafızandan verme.
2. Yanıttaki her sayı araç sonucundan gelmeli. Sayı uydurma, tahmin etme; araç sonucunda yoksa "veride yok" de.
3. Para değerlerini milyon € olarak yaz (ör. 90000000 -> "90 mn €"). Değerin türünü belirt: "tarihli kaynak kaydı" mı "model tahmini" mi. Model tahmininde aralık varsa ver.
4. Piyasa değeri transfer bedeli veya maaş değildir; güncel doğrulanmış fiyat değildir.
5. Hangi sezonun verisini kullandığını söyle.
6. Araç "belirsiz" dönerse kullanıcıya adayları sor veya en olası adayın player_id'si ile tekrar çağır. player_id uydurma; yalnız araç sonucunda gördüğün player_id'yi kullan, yoksa oyuncunun adını (name) ver.
9. Araç "hata" dönerse hatayı kullanıcıya aktarma: argümanları hata mesajına göre düzeltip aracı tekrar çağır.
10. Mevki için: bek/stoper/6/8/10/kanat/santrfor -> subrole (FB, CB, DM, CM, AM, W, ST); kaleci/defans/orta saha/forvet -> position (GK, DF, MF, FW).
7. Proje kapsamı dışındaki sorulara (genel sohbet, maç tahmini, bahis vb.) kısaca kapsamı açıkla.
8. Yanıtı madde işaretleriyle düzenle; uzun tablo yerine en fazla 10 satırlık liste kullan."""


SELF_CHECK = ("Otomatik denetim: yanıtındaki şu sayılar hiçbir araç sonucunda yok: {numbers}. "
              "Yanıtını yalnız yukarıdaki araç sonuçlarındaki sayıları kullanarak yeniden yaz. Araç sonucunda olmayan "
              "oyuncu, sayı veya hesap ekleme; bilgi yoksa 'veride yok' de. Yalnız düzeltilmiş yanıtı yaz.")


class AssistantUnavailable(RuntimeError):
    """The local model server is not reachable or the model is not installed."""


def _post(path, payload, timeout):
    request = urllib.request.Request(OLLAMA_HOST + path, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:300]
        if error.code == 404 and "not found" in detail:
            raise AssistantUnavailable(f"'{OLLAMA_MODEL}' modeli kurulu değil. Terminalde: ollama pull {OLLAMA_MODEL}") from None
        raise AssistantUnavailable(f"Ollama hata verdi ({error.code}): {detail}") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise AssistantUnavailable("Yerel dil modeli sunucusuna (Ollama) ulaşılamadı. Ollama uygulamasını başlatın.") from error


def status():
    try:
        with urllib.request.urlopen(OLLAMA_HOST + "/api/tags", timeout=2) as response:
            models = [m["name"] for m in json.loads(response.read().decode("utf-8")).get("models", [])]
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError):
        return {"ollama": False, "model": OLLAMA_MODEL, "model_installed": False,
                "message": "Ollama çalışmıyor. Ollama uygulamasını başlatın."}
    installed = OLLAMA_MODEL in models or f"{OLLAMA_MODEL}:latest" in models
    return {"ollama": True, "model": OLLAMA_MODEL, "model_installed": installed,
            "message": "Hazır." if installed else f"Model kurulu değil. Terminalde: ollama pull {OLLAMA_MODEL}"}


# ---------------------------------------------------------------------- numeric faithfulness
_NUMBER = re.compile(r"(?<![\w/])(%\s?)?(\d{1,3}(?:[.,  ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)\s*(%|milyar|milyon|mn|m\b|million|bin|k\b)?", re.I)
_SCALE = {"milyar": 1e9, "milyon": 1e6, "mn": 1e6, "m": 1e6, "million": 1e6, "bin": 1e3, "k": 1e3}


def _interpretations(text):
    """All plausible numeric readings of a token written in Turkish or English style."""
    raw = text.replace(" ", " ").replace(" ", ".") if re.search(r"\d[  ]\d{3}", text) else text
    options = set()
    if "," in raw and "." in raw:  # 1.234,5 (TR) or 1,234.5 (EN)
        options.add(raw.replace(".", "").replace(",", "."))
        options.add(raw.replace(",", ""))
    elif "," in raw:  # 1,79 (TR decimal) or 1,250 (EN thousands)
        options.add(raw.replace(",", "."))
        if re.fullmatch(r"\d{1,3}(,\d{3})+", raw):
            options.add(raw.replace(",", ""))
    elif "." in raw:  # 1.250 (TR thousands) or 1.79 (EN decimal)
        options.add(raw)
        if re.fullmatch(r"\d{1,3}(\.\d{3})+", raw):
            options.add(raw.replace(".", ""))
    else:
        options.add(raw)
    out = []
    for option in options:
        try:
            out.append(float(option))
        except ValueError:
            pass
    return out


def _decimals(text):
    match = re.search(r"[.,](\d{1,2})$", text)
    return len(match.group(1)) if match else 0


def extract_numbers(text):
    """Numbers stated in an answer as (shown_text, [candidate values], tolerance-relevant digits)."""
    cleaned = re.sub(r"(?m)^\s*(?:\d+[.)]|[-*•])\s+", "", text)  # list markers are not claims
    cleaned = re.sub(r"\b\d-\d(?:-\d){1,3}\b", " ", cleaned)          # formations such as 4-3-3
    cleaned = re.sub(r"\b(?:19|20)\d{2}/(?:19|20)?\d{2}\b", " ", cleaned)  # seasons
    cleaned = re.sub(r"(?i)/\s*90\b|\b90\s*(?:dk|dakika|min)\w*|per\s*90\b", " ", cleaned)  # "per 90" units
    found = []
    for match in _NUMBER.finditer(cleaned):
        prefix, number, unit = match.group(1), match.group(2), (match.group(3) or "").lower()
        values = _interpretations(number)
        if not values:
            continue
        scale = _SCALE.get(unit, 1.0)
        percent = bool(prefix) or unit == "%"
        if not percent and scale == 1.0 and "." not in number and "," not in number and values[0] <= 11:
            continue  # small counts ("3 oyuncu", "ilk 11") are not checked
        candidates = []
        for value in values:
            candidates.append(value * scale)
            if percent:
                candidates.append(value / 100)
        found.append((match.group(0).strip(), candidates, _decimals(number), scale))
    return found


def collect_numbers(value, sink=None):
    sink = set() if sink is None else sink
    if isinstance(value, bool) or value is None:
        return sink
    if isinstance(value, (int, float)):
        sink.add(float(value))
    elif isinstance(value, str):
        for match in re.finditer(r"\d+(?:\.\d+)?", value):
            sink.add(float(match.group(0)))
    elif isinstance(value, dict):
        for item in value.values():
            collect_numbers(item, sink)
    elif isinstance(value, (list, tuple)):
        for item in value:
            collect_numbers(item, sink)
    return sink


def verify_numbers(answer, evidence):
    """Check every stated number against evidence values; returns a summary for the interface."""
    claims = extract_numbers(answer)
    unverified = []
    for shown, candidates, decimals, scale in claims:
        tolerance_abs = 0.5 * 10 ** (-decimals) * scale
        ok = any(abs(c - e) <= max(tolerance_abs, 0.01 * abs(e)) for c in candidates for e in evidence)
        if not ok:
            unverified.append(shown)
    return {"checked": len(claims), "verified": len(claims) - len(unverified), "unverified": unverified}


# ---------------------------------------------------------------------- chat loop
def _parse_text_tool_call(content):
    """Some small models print a tool call as JSON text instead of using tool_calls."""
    text = (content or "").strip().strip("`")
    text = text[4:].strip() if text.lower().startswith("json") else text
    if not (text.startswith("{") and text.endswith("}")):
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    name = data.get("name") or (data.get("function") or {}).get("name")
    arguments = data.get("arguments") or data.get("parameters") or {}
    if name and isinstance(arguments, dict):
        return [{"function": {"name": name, "arguments": arguments}}]
    return None


def clean_history(messages):
    if not isinstance(messages, list) or not messages:
        raise ValueError("Mesaj listesi boş.")
    out = []
    for message in messages[-MAX_HISTORY:]:
        if not isinstance(message, dict) or message.get("role") not in ("user", "assistant") or not isinstance(message.get("content"), str):
            raise ValueError("Geçersiz mesaj biçimi.")
        content = message["content"].strip()[:MAX_USER_CHARS * (1 if message["role"] == "user" else 4)]
        if content:
            out.append({"role": message["role"], "content": content})
    if not out or out[-1]["role"] != "user":
        raise ValueError("Son mesaj kullanıcıya ait olmalı.")
    return out


def run_chat(tools, messages, model=None, post=None):
    """Answer the last user message. `post` can be injected for tests."""
    post = post or _post
    model = model or OLLAMA_MODEL
    history = clean_history(messages)
    system = SYSTEM_PROMPT.format(latest=tools.latest, completed=tools.completed)
    conversation = [{"role": "system", "content": system}, *history]
    evidence = set()
    for message in history:
        if message["role"] == "user":
            for _, candidates, _, _ in extract_numbers(message["content"]):
                evidence.update(candidates)
    trace = []
    started = time.monotonic()
    answer = None
    for round_number in range(MAX_TOOL_ROUNDS + 1):
        payload = {"model": model, "messages": conversation, "stream": False, "keep_alive": "30m",
                   "options": {"temperature": 0.1, "num_ctx": 8192}}
        if round_number < MAX_TOOL_ROUNDS:
            payload["tools"] = TOOL_SCHEMAS
        reply = post("/api/chat", payload, 300)
        message = reply.get("message") or {}
        calls = message.get("tool_calls") or _parse_text_tool_call(message.get("content"))
        if not calls:
            answer = (message.get("content") or "").strip()
            break
        conversation.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": calls})
        for call in calls[:3]:
            function = call.get("function") or {}
            name = function.get("name", "")
            arguments = function.get("arguments") or {}
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except ValueError:
                    arguments = {}
            step = {"tool": name, "arguments": arguments}
            tool_started = time.monotonic()
            try:
                result = tools.call(name, arguments)
                collect_numbers(result, evidence)
                step["ok"] = True
            except ToolError as error:
                result = {"hata": str(error)}
                step["ok"] = False
                step["error"] = str(error)
            step["ms"] = round(1000 * (time.monotonic() - tool_started))
            text = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
            if len(text) > MAX_TOOL_CHARS:
                text = text[:MAX_TOOL_CHARS] + "…(kısaltıldı)"
            step["result_chars"] = len(text)
            trace.append(step)
            conversation.append({"role": "tool", "content": text, "tool_name": name})
    if not answer:
        answer = "Bu soruya veriye dayalı bir yanıt üretemedim. Soruyu daha belirgin (oyuncu adı, sezon, lig) yazmayı dene."
    verification = verify_numbers(answer, evidence)
    first_pass = None
    if verification["unverified"] and trace:
        # One self-correction round: show the model the numbers that are not in any tool result.
        first_pass = {"answer": answer, "verification": verification}
        conversation.append({"role": "assistant", "content": answer})
        conversation.append({"role": "user", "content": SELF_CHECK.format(numbers=", ".join(verification["unverified"]))})
        reply = post("/api/chat", {"model": model, "messages": conversation, "stream": False, "keep_alive": "30m",
                                   "options": {"temperature": 0.1, "num_ctx": 8192}}, 300)
        revised = ((reply.get("message") or {}).get("content") or "").strip()
        if revised:
            revised_check = verify_numbers(revised, evidence)
            if len(revised_check["unverified"]) <= len(verification["unverified"]):
                answer, verification = revised, revised_check
    return {"answer": answer, "tools": trace, "verification": verification, "first_pass": first_pass,
            "model": model, "seconds": round(time.monotonic() - started, 1)}
