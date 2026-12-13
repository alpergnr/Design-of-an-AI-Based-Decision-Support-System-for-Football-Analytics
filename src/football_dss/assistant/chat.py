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
7. Araç "hata" dönerse hatayı kullanıcıya aktarma: argümanları hata mesajına göre düzeltip aracı tekrar çağır.
8. Mevki için: bek/stoper/6/8/10/kanat/santrfor -> subrole (FB, CB, DM, CM, AM, W, ST); kaleci/defans/orta saha/forvet -> position (GK, DF, MF, FW).
9. Değer modeli hatası (MAE), kapsama oranı, alt rol F1, bütçe aşımı gibi deney ve model sonuçları için research_findings; sezon sezon gelişim için player_history kullan.
10. Hazır araçların karşılamadığı sayım, gruplama veya ortalama sorularında (ör. 'Bundesliga'da kaç Arjantinli oyuncu var', 'en çok faul yapan oyuncular') sql_query ile tek bir SELECT yaz; players görünümünü kullan ve sezonu filtrele.
11. Proje kapsamı dışındaki sorulara (genel sohbet, maç tahmini, bahis vb.) kısaca kapsamı açıkla.
12. Yanıtı kısa tut (en fazla yaklaşık 120 kelime): madde işaretleri, en fazla 8 satır, tablo yok. Yalnız sorulanı yanıtla.
13. Karşılaştırmada hangi oyuncunun önde olduğunu araç sonucundaki "karsilastirma" alanından al; sayıları kendin kıyaslama.
14. Futbol terimlerini Türkçe yaz: asist (asistan değil), gol, maç, dakika; ondalıkta virgül kullan (1,07)."""


SELF_CHECK = ("Otomatik denetim yanıtında şu sorunları buldu: {issues}. Yanıtını yalnız yukarıdaki araç sonuçlarını "
              "kullanarak ve tamamen Türkçe olarak yeniden yaz. Araç sonucunda olmayan oyuncu, sayı veya hesap ekleme; "
              "bilgi yoksa 'veride yok' de. Yalnız düzeltilmiş yanıtı yaz.")

# Scripts that never belong in a Turkish answer (Cyrillic, Hebrew/Arabic, Thai, CJK, Hangul, full-width forms).
# Small multilingual models sometimes switch language in the middle of an answer.
FOREIGN_SCRIPT = re.compile(r"[\u0400-\u04ff\u0590-\u06ff\u0e00-\u0e7f\u3000-\u30ff\u3400-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]")


def foreign_script(text):
    """Number of characters in a script that does not belong in a Turkish answer."""
    return len(FOREIGN_SCRIPT.findall(text or ""))


def strip_foreign_script(text):
    """Last resort when the correction still switches language: cut every line at its first foreign character."""
    kept = []
    for line in (text or "").splitlines():
        match = FOREIGN_SCRIPT.search(line)
        if match:
            line = line[:match.start()]
            if line.count("(") > line.count(")"):          # do not leave an unclosed bracket behind
                line = line[:line.rfind("(")]
            line = line.rstrip(" ,;:(-–")
            if not re.search(r"[^\W\d_]{3}", line):       # nothing but numbers or punctuation left
                continue
            if not line.rstrip().endswith((".", "!", "?")):
                line = line.rstrip() + "."
        kept.append(line)
    return "\n".join(kept).strip()


POSITION_ORDER = ("Kaleci", "Sağ bek", "Stoper", "Sol bek", "Ön libero", "Merkez orta saha", "On numara",
                  "Sağ kanat", "Sol kanat", "Santrfor")


def _mn(eur):
    return f"{eur / 1e6:.1f}".replace(".", ",") + " mn €"


def format_squad_answer(result):
    """Squad answer written straight from the build_squad result.

    The model used to copy the eleven players into its answer and sometimes dropped, repeated or moved one; the
    lineup is now formatted from the tool result, so it is exactly the optimised squad."""
    params = result.get("parametreler") or {}
    squad = result.get("kadro") or []
    head = [f"{result.get('sezon') or params.get('season', '')} sezonu"]
    if params.get("league"):
        head.append(params["league"])
    if params.get("formation"):
        head.append(f"{params['formation']} dizilişi")
    if params.get("budget_eur"):
        head.append(f"{_mn(params['budget_eur'])} bütçe")
    if result.get("oyun_plani"):
        head.append(f"oyun planı: {result['oyun_plani']}")
    lines = ["Robust kadro modeli: " + ", ".join(head) + "."]
    order = {name: i for i, name in enumerate(POSITION_ORDER)}
    groups = {}
    for item in squad:
        groups.setdefault(item.get("pozisyon", ""), []).append(item)
    for position in sorted(groups, key=lambda name: order.get(name, len(order))):
        players = ", ".join(f"{item.get('oyuncu')} ({item.get('kulup')}, {_mn(item.get('maliyet_eur') or 0)})" for item in groups[position])
        lines.append(f"- {position}: {players}")
    if result.get("toplam_tahmini_maliyet_eur") is not None:
        total = f"Toplam tahmini maliyet {_mn(result['toplam_tahmini_maliyet_eur'])}"
        if result.get("en_kotu_durum_maliyeti_eur") is not None:
            total += (f"; en fazla Γ = {params.get('gamma', '')} oyuncunun maliyeti konformal üst sınıra çıksa bile "
                      f"{_mn(result['en_kotu_durum_maliyeti_eur'])} ile bütçe içinde kalır")
        lines.append(total + ".")
    if result.get("kimya_endeksi") is not None:
        lines.append(f"Kimya endeksi: {str(result['kimya_endeksi']).replace('.', ',')}.")
    lines.append("Maliyetler değer modelinin öngörüsüdür, kesin transfer bedeli değildir.")
    return "\n".join(lines)


def _num_tr(value):
    text = f"{value:g}" if isinstance(value, float) else str(value)
    return text.replace(".", ",")


def format_comparison_answer(result):
    """Comparison answer written straight from the compare_players result.

    The model used to restate the numbers and sometimes attached one player's value to the other ("both 1,07"),
    which no number check can catch because the value itself is real. Returns None when a player was not found or
    is ambiguous, so that the model can ask the user instead."""
    cards = result.get("oyuncular") or []
    comparison = result.get("karsilastirma") or {}
    if len(cards) < 2 or not comparison or any(not card.get("oyuncu") for card in cards):
        return None
    lines = [f"{result.get('sezon', '')} sezonu karşılaştırması:"]
    for card in cards:
        info = ", ".join(str(card[k]) for k in ("kulup", "lig") if card.get(k))
        extra = ", ".join(x for x in (f"{card['yas']} yaş" if card.get("yas") else "", card.get("alt_rol") or card.get("mevki") or "") if x)
        lines.append(f"- {card['oyuncu']} ({info}{', ' + extra if extra else ''})")
    for label, text in comparison.items():
        ordered = text.replace("eşit: ", "")
        ordered = " ".join(_num_tr(float(token)) if re.fullmatch(r"\d+\.\d+", token) else token for token in ordered.split(" "))
        lines.append(f"- {label[0].upper() + label[1:]}: {ordered}" + (" (eşit)" if text.startswith("eşit") else ""))
    values = []
    for card in cards:
        value = card.get("guncel_piyasa_degeri") or {}
        if value.get("eur"):
            kind = str(value.get("turu") or "").replace(" (", ", ").replace(")", "")
            values.append(f"{card['oyuncu']} {_mn(value['eur'])}" + (f" ({kind}, {value['tarih']})" if kind and value.get("tarih") else ""))
    if values:
        lines.append("- Piyasa değeri: " + "; ".join(values))
    lines.append("Sayılar sezon toplamıdır; “90 dakikada gol+asist” oranı oynanan dakikaya göre hesaplanmıştır. "
                 "Piyasa değeri transfer bedeli değildir.")
    return "\n".join(lines)


METRIC_WORDS = {"gol": ("gol",), "asist": ("asist",), "dakika": ("dakika",), "maç": ("mac",), "xG": ("xg",),
                "kilit pas": ("kilit pas",), "ilerletici pas": ("ilerletici pas",), "kazanılan müdahale": ("mudahale",),
                "pas arası": ("pas aras",)}
MORE_LESS = re.compile(r"daha (fazla|cok|yuksek|az|dusuk) ((?:\w+ ){0,2}\w+)")


def verify_comparisons(answer, comparisons):
    """Sentences such as "Mbappé daha fazla asist yapmış" must agree with the tool's ordering for that metric."""
    from .store import normalize
    issues = []
    for comparison in comparisons:
        orders = {}
        for label, text in comparison.items():
            if text.startswith("eşit"):
                continue
            names = [re.sub(r"\s[\d.,-]+$", "", part.strip()) for part in text.split(">")]
            orders[label] = [normalize(name).split()[-1] for name in names if name]
        players = {key for order in orders.values() for key in order}
        for sentence in re.split(r"[.;!?\n]+(?:\s|$)", answer or ""):
            text = normalize(sentence)
            for match in MORE_LESS.finditer(text):
                metric = next((label for label, words in METRIC_WORDS.items() if label in orders
                               and any(match.group(2).startswith(word) or f" {word}" in f" {match.group(2)}" for word in words)), None)
                if metric is None:
                    continue
                before = text[:match.start()]
                # The subject is the last player named before "daha ..."; a name in the ablative ("Mbappé'den")
                # is the one compared against, not the subject.
                named = [(m.start(), key) for key in players
                         for m in re.finditer(rf"\b{re.escape(key)}(?:'?(?:den|dan|ten|tan)\b)?", before) if m.group(0) == key]
                if not named:
                    continue
                subject = max(named)[1]
                leader, last = orders[metric][0], orders[metric][-1]
                more = match.group(1) in ("fazla", "cok", "yuksek")
                if (more and subject != leader) or (not more and subject != last):
                    issues.append(f"{metric}: araç sonucuna göre sıralama {comparison[metric]}")
    return list(dict.fromkeys(issues))


ASISTAN = ((re.compile(r"(\d)\s+asistanla\b"), r"\1 asistle"), (re.compile(r"(\d)\s+asistan(?:ı|i)?\b"), r"\1 asist"),
           (re.compile(r"\b(daha (?:fazla|çok|az))\s+asistan\b"), r"\1 asist"),
           (re.compile(r"\basistan(?=\s+(?:vermi|yapm|getir|katkı))"), "asist"))


def fix_terms(text):
    """'8 asistan' (assistant) is a frequent slip of small models for '8 asist'."""
    for pattern, replacement in ASISTAN:
        text = pattern.sub(replacement, text)
    return strip_internal_ids(text)


INTERNAL_ID = re.compile(r"\b(?:p|pr|c)_[0-9a-f]{12,}\b")
ID_SENTENCE = re.compile(r"[^.!?\n]*\b(?:player_id|profile_id|kimli\w*)\b[^.!?\n]*\b(?:p|pr|c)_[0-9a-f]{12,}\b[^.!?\n]*[.!?]?", re.I)


def strip_internal_ids(text):
    """Tool results carry database keys (p_…); they mean nothing to the user and are removed from the answer."""
    text = ID_SENTENCE.sub("", text)
    text = re.sub(r"\s*\((?:player_id:?\s*)?(?:p|pr|c)_[0-9a-f]{12,}\)", "", text)
    return INTERNAL_ID.sub("", text).replace("  ", " ")


def verify_squad(answer, squads):
    """A squad answer must give every player of the tool result once and with the tool's position.

    Names are real (they occur in the tool result), so the name check cannot catch a model that moves a player to
    another slot, drops one or writes one twice."""
    from .store import normalize
    issues = []
    lines = [" " + normalize(re.sub(r"[^\w\s-]", " ", line)) + " " for line in (answer or "").splitlines()]
    for squad in squads:
        players = [(normalize(item.get("oyuncu", "")), item.get("oyuncu", ""), item.get("pozisyon", "")) for item in squad]
        positions = sorted({normalize(pos) for _, _, pos in players if pos}, key=len, reverse=True)
        for key, name, position in players:
            hits = [line for line in lines if f" {key} " in line]
            if not hits:
                issues.append(f"{name} ({position}) yanıtta yok")
            elif len(hits) > 1 and len({line for line in hits}) > 1:
                issues.append(f"{name} birden fazla satırda")
            for line in hits:
                named = [pos for pos in positions if f" {pos} " in line]
                if named and normalize(position) not in named:
                    issues.append(f"{name} araç sonucunda {position}, yanıtta başka mevkide")
                    break
    return issues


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


def _evidence_text(parts):
    """Normalised text of the question and every tool result, for name/club checks."""
    return " " + " ".join(parts).casefold() + " "


def verify_entities(tools, answer, evidence_parts):
    """Club names and player names in the answer that do not occur in the question or in any tool result."""
    finder = getattr(tools, "find_entities", None)
    if finder is None:
        return []
    from .store import normalize
    import re as _re
    body = " " + normalize(_re.sub(r"[^\w\s-]", " ", " ".join(evidence_parts))) + " "
    clubs, players = finder(answer)
    return [name for name in clubs + players if f" {name} " not in body]


def not_found_answer(unknown):
    lines = []
    for item in unknown:
        line = f"“{item['name']}” adında bir oyuncu veya kulüp veritabanında bulunamadı."
        if item.get("suggestions"):
            line += " Şunu mu demek istediniz: " + ", ".join(item["suggestions"]) + "?"
        lines.append(line)
    lines.append("Veritabanı 2017/18–2026/27 sezonlarında Premier League, La Liga, Serie A, Bundesliga ve Ligue 1’de oynayan oyuncuları kapsar; "
                 "bu kapsamın dışındaki kişiler hakkında bilgi üretilmez.")
    return "\n".join(lines)


SEASON_IN_QUESTION = re.compile(r"\b(20\d\d)\s*[/-]\s*(20\d\d|\d\d)\b")
# Questions a single-season profile cannot answer: let the model pick player_history / similar_players / build_squad.
MULTI_SEASON_WORDS = re.compile(r"gelisim|sezon sezon|kariyer|gecmis|yillar|benze|alternatif|karsilastir|kadro|trend")
MAX_ANSWER_TOKENS = 450   # CPU writes ~6 tokens/s; a long answer alone can take minutes


def normalize_text(text):
    from .store import normalize
    return normalize(text)


def question_season(question):
    """'2024/25', '2024-2025' -> '2024/2025'; None when the question names no season."""
    match = SEASON_IN_QUESTION.search(question)
    if not match:
        return None
    start, end = int(match.group(1)), match.group(2)
    end = int(end) if len(end) == 4 else 2000 + int(end)
    return f"{start}/{start + 1}" if end == start + 1 else None


def prefetch_profiles(tools, known, question):
    """Profiles of the players named in the question, read before the model runs (season from the question)."""
    getter = getattr(tools, "get_player", None)
    if getter is None:
        return []
    season = question_season(question)
    out = []
    if len(known) != 1 or MULTI_SEASON_WORDS.search(normalize_text(question)):          # several players -> compare_players is the right tool; prefetching would be read twice
        return []
    for item in known:
        arguments = {"player_id": item["player_id"], **({"season": season} if season else {})}
        try:
            card = getter(**arguments)
        except ToolError:
            continue
        if isinstance(card, dict) and not card.get("belirsiz"):
            out.append((arguments, card))
    return out


def run_chat(tools, messages, model=None, post=None):
    """Answer the last user message. `post` can be injected for tests."""
    post = post or _post
    model = model or OLLAMA_MODEL
    history = clean_history(messages)
    question = history[-1]["content"]
    started = time.monotonic()
    linker = getattr(tools, "link_names", None)
    links = linker(question) if linker else {"known": [], "unknown": []}
    facts = [card for card in (tools.fact_card(item["player_id"]) for item in links["known"][:3]) if card] if links["known"] else []
    if links["unknown"] and not links["known"]:
        # Nothing in the question matches the database: answer deterministically instead of letting the model guess.
        answer = not_found_answer(links["unknown"])
        return {"answer": answer, "tools": [], "verification": {"checked": 0, "verified": 0, "unverified": [], "unverified_entities": [], "foreign_script": 0, "squad_issues": [], "comparison_issues": []},
                "first_pass": None, "grounding": links, "facts": [], "model": "veritabanı denetimi (dil modeli çağrılmadı)",
                "seconds": round(time.monotonic() - started, 1)}
    # The system prompt and tool schemas never change between questions, so Ollama keeps them in its prompt cache.
    # Everything question-specific (grounding note, prefetched profiles) goes after the user's question instead:
    # a second system message would be merged into the first one and invalidate the cache for every question.
    system = SYSTEM_PROMPT.format(latest=tools.latest, completed=tools.completed)
    evidence = set()
    evidence_parts = [m["content"] for m in history if m["role"] == "user"]
    for message in history:
        if message["role"] == "user":
            for _, candidates, _, _ in extract_numbers(message["content"]):
                evidence.update(candidates)
    for card in facts:
        collect_numbers(card, evidence)
        evidence_parts.append(json.dumps(card, ensure_ascii=False))
    trace = []
    squads = []   # squads returned by build_squad, for the squad check
    comparisons = []   # metric orderings returned by compare_players
    squad_answer = None   # answer formatted straight from a tool result (squad or comparison)
    note = []
    if links["known"]:
        note.append("Sorudaki oyuncular veritabanında şu kayıtlarla eşleşti (araç çağırırken bu player_id değerlerini kullan): "
                    + "; ".join(f"{item['name']} (player_id {item['player_id']})" for item in links["known"]) + ".")
        prefetched = prefetch_profiles(tools, links["known"], question)
        for arguments, card in prefetched:
            text = json.dumps(card, ensure_ascii=False, separators=(",", ":"))
            collect_numbers(card, evidence)
            evidence_parts.append(text)
            trace.append({"tool": "get_player", "arguments": arguments, "ok": True, "ms": 0, "prefetched": True,
                          "result_chars": len(text)})
            note.append("get_player sonucu: " + text[:MAX_TOOL_CHARS])
        if prefetched:
            note.append("Soru yalnız bu profillerle yanıtlanabiliyorsa araç çağırmadan hemen yanıtla. Başka sezon, karşılaştırma, "
                        "sezon geçmişi, arama, benzer oyuncu veya kadro gerekiyorsa uygun aracı çağır.")
    if links["unknown"]:
        note.append("Şu adlar veritabanında YOK; bunlar hakkında hiçbir bilgi verme, yalnız bulunamadığını söyle: "
                    + ", ".join(item["name"] for item in links["unknown"]) + ".")
    if note:
        note.append("Kulüp, lig ve sayıları yalnız araç sonuçlarından al; araç sonucunda olmayan kulüp veya oyuncu adı yazma.")
        history = [*history[:-1], {"role": "user", "content": question + "\n\n[Veritabanı notu] " + " ".join(note)}]
    conversation = [{"role": "system", "content": system}, *history]
    answer = None
    for round_number in range(MAX_TOOL_ROUNDS + 1):
        payload = {"model": model, "messages": conversation, "stream": False, "keep_alive": "30m",
                   "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": MAX_ANSWER_TOKENS}}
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
                if name == "build_squad" and isinstance(result, dict) and isinstance(result.get("kadro"), list) and result["kadro"]:
                    squads.append(result["kadro"])
                    squad_answer = format_squad_answer(result)
                if name == "compare_players" and isinstance(result, dict) and result.get("karsilastirma"):
                    comparisons.append(result["karsilastirma"])
                    squad_answer = squad_answer or format_comparison_answer(result)
                step["ok"] = True
            except ToolError as error:
                result = {"hata": str(error)}
                step["ok"] = False
                step["error"] = str(error)
            step["ms"] = round(1000 * (time.monotonic() - tool_started))
            text = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
            evidence_parts.append(text)
            if len(text) > MAX_TOOL_CHARS:
                text = text[:MAX_TOOL_CHARS] + "…(kısaltıldı)"
            step["result_chars"] = len(text)
            trace.append(step)
            conversation.append({"role": "tool", "content": text, "tool_name": name})
        if squad_answer:
            # Squads and comparisons are written from the tool result; no model round is needed to copy them.
            answer = squad_answer
            break
    if not answer:
        answer = "Bu soruya veriye dayalı bir yanıt üretemedim. Soruyu daha belirgin (oyuncu adı, sezon, lig) yazmayı dene."

    def check(text):
        result = verify_numbers(text, evidence)
        result["unverified_entities"] = verify_entities(tools, text, evidence_parts)
        result["foreign_script"] = foreign_script(text)
        result["squad_issues"] = verify_squad(text, squads)
        result["comparison_issues"] = verify_comparisons(text, comparisons)
        return result

    def problems(result):
        return (len(result["unverified"]) + len(result["unverified_entities"]) + len(result["squad_issues"])
                + len(result["comparison_issues"]) + (1 if result["foreign_script"] else 0))

    answer = fix_terms(answer)

    verification = check(answer)
    first_pass = None
    if problems(verification) and (trace or facts) and not squad_answer:
        # One self-correction round: tell the model what the checks found.
        first_pass = {"answer": answer, "verification": verification}
        items = []
        if verification["unverified"] or verification["unverified_entities"]:
            items.append("şu sayılar veya adlar hiçbir araç sonucunda yok: " + ", ".join(
                verification["unverified"] + [f"“{name}” adı" for name in verification["unverified_entities"]]))
        if verification["squad_issues"]:
            items.append("kadro araç sonucuyla uyuşmuyor (" + "; ".join(verification["squad_issues"])
                         + "), kadroyu araç sonucundaki mevki–oyuncu eşleşmeleriyle aynen yaz")
        if verification["comparison_issues"]:
            items.append("karşılaştırma cümlesi araç sonucuyla çelişiyor (" + "; ".join(verification["comparison_issues"])
                         + "), hangi oyuncunun önde olduğunu karsilastirma alanından al")
        if verification["foreign_script"]:
            items.append("yanıtın bir kısmı Türkçe değil")
        conversation.append({"role": "assistant", "content": answer})
        conversation.append({"role": "user", "content": SELF_CHECK.format(issues="; ".join(items))})
        reply = post("/api/chat", {"model": model, "messages": conversation, "stream": False, "keep_alive": "30m",
                                   "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": MAX_ANSWER_TOKENS}}, 300)
        revised = fix_terms(((reply.get("message") or {}).get("content") or "").strip())
        if revised:
            revised_check = check(revised)
            if problems(revised_check) <= problems(verification):
                answer, verification = revised, revised_check
    if verification["foreign_script"]:
        # Never show a mixed-language answer: keep only the Turkish part.
        answer = strip_foreign_script(answer) or "Yanıt üretilirken bir dil hatası oluştu. Soruyu tekrar sorabilirsin."
        verification = check(answer)
        verification["foreign_script_removed"] = True
    if verification["comparison_issues"]:
        # Still contradicting the tool after the correction round: state the tool's ordering explicitly.
        answer += "\nNot (otomatik denetim): araç sonucuna göre " + "; ".join(
            issue.replace(": araç sonucuna göre sıralama", " sıralaması") for issue in verification["comparison_issues"]) + "."
        verification = check(answer)
        verification["comparison_note_added"] = True
    return {"answer": answer, "tools": trace, "verification": verification, "first_pass": first_pass, "grounding": links,
            "facts": facts, "model": model, "seconds": round(time.monotonic() - started, 1)}
