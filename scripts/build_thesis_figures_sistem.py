"""Thesis figures for the system chapters: architecture, assistant answer flow and assistant evaluation.

Run with a Python that has matplotlib (e.g. `py scripts/build_thesis_figures_sistem.py`). Evaluation numbers are
read from reports/assistant_evaluation.json.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from football_dss.assistant.tools import TOOL_SCHEMAS  # noqa: E402
N_TOOLS = len(TOOL_SCHEMAS)
OUT = ROOT / "reports/assets"
INK, MUTED, GRID = "#222222", "#666666", "#dddddd"
NAVY, LIME, GREEN, SAND, BLUE = "#1e293b", "#a3e635", "#13905c", "#c97a1e", "#3b6ea5"
plt.rcParams.update({"font.family": "DejaVu Serif", "font.size": 9, "axes.edgecolor": "#888888", "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def box(ax, x, y, w, h, title, lines=(), color=NAVY, fill="#f5f7fa"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.015", linewidth=1.2, edgecolor=color, facecolor=fill))
    ax.text(x + w / 2, y + h - 0.028, title, ha="center", va="top", fontsize=8.6, fontweight="bold", color=color)
    for i, line in enumerate(lines):
        ax.text(x + w / 2, y + h - 0.068 - i * 0.034, line, ha="center", va="top", fontsize=7.2, color=INK)


def arrow(ax, a, b, text=None, color=MUTED, style="-|>", rad=0.0, dashed=False):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=10, color=color, linewidth=1.1,
                                 connectionstyle=f"arc3,rad={rad}", linestyle="--" if dashed else "-"))
    if text:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.018, text, ha="center", fontsize=6.8, color=MUTED, style="italic")


def architecture():
    fig, ax = plt.subplots(figsize=(7.4, 5.6)); ax.set_xlim(0.03, 1.03); ax.set_ylim(0, 1); ax.axis("off")
    box(ax, 0.06, 0.79, 0.26, 0.15, "İstatistik arşivleri", ["FBref / Kaggle, 10 sezon", "sürüm + SHA-256 kilidi"], SAND)
    box(ax, 0.37, 0.79, 0.26, 0.15, "Piyasa değerleri", ["Transfermarkt v679", "tarihli değer kayıtları"], SAND)
    box(ax, 0.68, 0.79, 0.30, 0.15, "Alt mevki etiketleri", ["Transfermarkt sub_position", "Haziran 2026 anlık"], SAND)
    box(ax, 0.06, 0.53, 0.28, 0.20, "Veri hazırlama", ["birleştirme, kimlik eşleme", "bilgi zamanı denetimi", "football.sqlite"], BLUE)
    box(ax, 0.38, 0.53, 0.28, 0.20, "Modeller", ["değer modeli + CQR aralığı", "alt rol sınıflandırıcı", "profil (K-means)"], BLUE)
    box(ax, 0.70, 0.53, 0.28, 0.20, "Web dışa aktarım", ["players_*.json (10 sezon)", "squad_pool_current.json", "value_history.json"], BLUE)
    box(ax, 0.06, 0.29, 0.40, 0.19, "Hesaplama API'si 127.0.0.1:4174", ["/api/optimize: robust kadro MILP", "/api/chat: araç çağıran asistan", "ilişkisel assistant.sqlite (salt okunur)"], GREEN)
    box(ax, 0.52, 0.29, 0.34, 0.19, "Yerel dil modeli :11434", ["Ollama · qwen2.5:7b", "yalnız tanımlı araçları çağırır", "internet bağlantısı gerekmez"], GREEN)
    box(ax, 0.06, 0.03, 0.92, 0.19, "saha. web uygulaması 127.0.0.1:4173 (statik HTML + ES modülleri)",
        ["Keşfet · Kısa liste · Karşılaştır · Kadro planla · Bulgular · Veri ve yöntem",
         "yüzen asistan paneli · değer türü, tarih ve belirsizlik her ekranda ayrı gösterilir"], NAVY, "#eef2f6")
    for x in (0.19, 0.50):
        arrow(ax, (x, 0.79), (x if x < 0.3 else 0.52, 0.73))
    arrow(ax, (0.83, 0.79), (0.55, 0.73), rad=0.15)
    arrow(ax, (0.34, 0.63), (0.38, 0.63)); arrow(ax, (0.66, 0.63), (0.70, 0.63))
    arrow(ax, (0.76, 0.53), (0.30, 0.48), rad=-0.1)
    ax.text(0.60, 0.505, "aday havuzu", fontsize=6.8, color=MUTED, style="italic", ha="center")
    arrow(ax, (0.93, 0.53), (0.93, 0.22))
    ax.text(0.945, 0.38, "statik\nJSON", fontsize=6.8, color=MUTED, style="italic", ha="left")
    arrow(ax, (0.46, 0.40), (0.52, 0.40), style="<|-|>")
    arrow(ax, (0.26, 0.29), (0.26, 0.22), style="<|-|>")
    ax.text(0.275, 0.245, "fetch / JSON", fontsize=6.8, color=MUTED, style="italic", ha="left")
    save(fig, "sistem_mimarisi")


def assistant_flow():
    fig, ax = plt.subplots(figsize=(7.6, 4.8)); ax.set_xlim(-0.02, 1.02); ax.set_ylim(0, 1); ax.axis("off")
    box(ax, 0.00, 0.76, 0.19, 0.18, "Kullanıcı sorusu", ["doğal dil, Türkçe", "son 8 mesaj"], NAVY)
    box(ax, 0.26, 0.76, 0.19, 0.18, "Sohbet döngüsü", ["ad eşleme, ön okuma", f"araç şemaları ({N_TOOLS})"], BLUE)
    box(ax, 0.52, 0.76, 0.17, 0.18, "Dil modeli", ["qwen2.5:7b", "sıcaklık 0,1"], GREEN)
    box(ax, 0.81, 0.76, 0.19, 0.18, "Araç katmanı", [f"{N_TOOLS - 1} sabit araç", "salt okunur SQL"], SAND)
    box(ax, 0.81, 0.40, 0.19, 0.20, "Veri ve çözücü", ["ilişkisel SQLite", "robust MILP", "deney özetleri"], SAND)
    box(ax, 0.53, 0.40, 0.19, 0.20, "Yanıt taslağı", ["araç sonuçlarından", "kaynak türü + sezon"], GREEN)
    box(ax, 0.26, 0.40, 0.19, 0.20, "Yanıt denetimi", ["sayı, ad, kadro, dil", "araç sonuçlarıyla uyumlu mu?"], BLUE)
    box(ax, 0.26, 0.03, 0.19, 0.20, "Öz düzeltme", ["1 tur; doğrulanamayan", "içerik geri bildirilir"], SAND)
    box(ax, 0.00, 0.40, 0.17, 0.20, "Arayüz", ["yanıt, denetim", "rozeti, araçlar"], NAVY)
    arrow(ax, (0.19, 0.85), (0.26, 0.85)); arrow(ax, (0.45, 0.85), (0.52, 0.85))
    arrow(ax, (0.69, 0.88), (0.81, 0.88)); ax.text(0.75, 0.905, "araç çağrısı", fontsize=6.6, color=MUTED, ha="center", style="italic")
    arrow(ax, (0.81, 0.82), (0.69, 0.82), dashed=True); ax.text(0.75, 0.785, "≤ 4 tur", fontsize=6.6, color=MUTED, ha="center", style="italic")
    arrow(ax, (0.905, 0.76), (0.905, 0.60))
    arrow(ax, (0.81, 0.50), (0.72, 0.50)); ax.text(0.765, 0.52, "JSON", fontsize=6.6, color=MUTED, ha="center", style="italic")
    arrow(ax, (0.53, 0.50), (0.45, 0.50))
    arrow(ax, (0.26, 0.50), (0.17, 0.50)); ax.text(0.215, 0.62, "tümü\ndoğrulandı", fontsize=6.6, color=MUTED, ha="center", style="italic")
    arrow(ax, (0.355, 0.40), (0.355, 0.23)); ax.text(0.37, 0.31, "doğrulanamayan sayı/ad var", fontsize=6.6, color=MUTED, ha="left", style="italic")
    arrow(ax, (0.26, 0.13), (0.085, 0.40), rad=-0.25); ax.text(0.02, 0.22, "yeniden\ndenetlenmiş\nyanıt", fontsize=6.6, color=MUTED, ha="left", style="italic")
    save(fig, "asistan_akisi")


def assistant_evaluation():
    run = json.loads((ROOT / "reports/assistant_evaluation.json").read_text(encoding="utf-8"))
    short = ["Genç bekler", "Arda Güler geçmişi", "Haaland–Mbappé", "Saka'ya benzeyen", "4-2-3-1 kadro", "Değer modeli hatası",
             "La Liga gol krallığı", "Haaland değeri", "Veride olmayan ad", "Lamine Yamal kulübü", "Haaland xG, kilit pas",
             "Brezilyalı sayısı (SQL)", "Sarı kart (SQL)"]
    labels = short[:len(run["results"])]
    rates = [r["numbers_verified"] / r["numbers_checked"] if r["numbers_checked"] else 1.0 for r in run["results"]]
    seconds = [r["seconds"] for r in run["results"]]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.8, 3.9), gridspec_kw={"width_ratios": [1.1, 1]})
    x = list(range(len(labels)))
    ax.bar(x, rates, 0.62, color=GREEN)
    for i, (v, r) in enumerate(zip(rates, run["results"])):
        ax.text(i, v + 0.02, f"{r['numbers_verified']}/{r['numbers_checked']}", ha="center", fontsize=6.4)
    ax.set_xticks(x, [f"S{i + 1}" for i in x], fontsize=7); ax.set_ylim(0, 1.15); ax.set_ylabel("Doğrulanan sayı oranı")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"%{100 * v:.0f}"))
    ax.grid(axis="y", color=GRID, linewidth=.6); ax.set_axisbelow(True)
    total = f"%{100 * run['summary']['numeric_faithfulness']:.1f}".replace(".", ",")
    ax.set_title(f"Sayısal sadakat (toplam {total})", fontsize=8.5)
    bx.barh(x, seconds, 0.62, color=BLUE)
    for i, v in enumerate(seconds):
        bx.text(v + 2, i, f"{v:.0f} sn", va="center", fontsize=6.6)
    bx.set_yticks(x, [f"S{i + 1} " + l.replace("\n", " ") for i, l in enumerate(labels)], fontsize=6.4); bx.invert_yaxis()
    bx.set_xlabel("Yanıt süresi (sn)"); bx.set_xlim(0, max(seconds) * 1.25); bx.grid(axis="x", color=GRID, linewidth=.6); bx.set_axisbelow(True)
    bx.set_title(f"Medyan {run['summary']['median_seconds']:.0f} sn (işlemci)".replace(".", ","), fontsize=8.5)
    fig.tight_layout()
    save(fig, "asistan_degerlendirme")


def database_schema():
    """Entity-relationship diagram of the assistant database (tables, keys, 1–N links)."""
    fig, ax = plt.subplots(figsize=(7.8, 5.0)); ax.set_xlim(-0.015, 1.015); ax.set_ylim(0, 1); ax.axis("off")
    row, head = 0.033, 0.05

    def entity(x, y, w, name, keys, fields, color):
        h = head + 0.022 + row * (len(keys) + len(fields))
        ax.add_patch(FancyBboxPatch((x, y - h), w, h, boxstyle="round,pad=0.004,rounding_size=0.01", linewidth=1.1, edgecolor=color, facecolor="#f5f7fa"))
        ax.add_patch(FancyBboxPatch((x, y - head), w, head, boxstyle="round,pad=0.004,rounding_size=0.01", linewidth=0, facecolor=color))
        ax.text(x + w / 2, y - head / 2, name, ha="center", va="center", fontsize=8.2, fontweight="bold", color="white")
        for i, text in enumerate(list(keys) + list(fields)):
            ax.text(x + 0.01, y - head - 0.022 - i * row, text, fontsize=6.6, va="center", color=INK, fontweight="bold" if i < len(keys) else "normal")
        return {"l": x, "r": x + w, "t": y, "b": y - h, "cx": x + w / 2, "cy": y - h / 2}

    player = entity(0.00, 0.98, 0.25, "player", ["PK player_id"], ["player_name, name_norm", "birth_year, nation, foot"], NAVY)
    season = entity(0.00, 0.62, 0.25, "season", ["PK season"], ["season_start", "in_progress"], NAVY)
    style = entity(0.00, 0.30, 0.25, "style", ["PK, FK profile_id", "FK season"], ["family, cluster, z"], SAND)
    profile = entity(0.335, 0.86, 0.33, "profile", ["PK profile_id", "FK player_id", "FK season"],
                     ["league, age, position, subrole", "minutes, goals, assists, xG, ...", "UNIQUE (player_id, season, league)"], BLUE)
    club = entity(0.75, 0.98, 0.25, "club", ["PK club_id"], ["club_name (UNIQUE)", "club_norm"], NAVY)
    link = entity(0.75, 0.70, 0.25, "profile_club", ["PK, FK profile_id", "PK, FK club_id"], ["ord (kaynak sırası)"], BLUE)
    value = entity(0.335, 0.30, 0.20, "market_value", ["PK, FK profile_id"], ["value_kind, value_eur", "alt/üst sınır, tarih"], SAND)
    half = entity(0.555, 0.30, 0.20, "first_half", ["PK, FK profile_id"], ["2025/26 ilk yarı", "xG, xAG, ..."], SAND)
    extra = entity(0.775, 0.30, 0.225, "season_extra", ["PK, FK profile_id"], ["isabetli şut, orta,", "kart, kaleci, ..."], SAND)

    def edge(a, b, label, at=0.5, dx=0.0, dy=0.012):
        arrow(ax, a, b, style="-")
        ax.text(a[0] + (b[0] - a[0]) * at + dx, a[1] + (b[1] - a[1]) * at + dy, label, ha="center", fontsize=6.4, color=MUTED, style="italic")
    edge((player["r"], player["cy"]), (profile["l"], profile["t"] - 0.08), "1 — N")
    edge((season["r"], season["cy"]), (profile["l"], profile["b"] + 0.05), "1 — N")
    edge((season["cx"], season["b"]), (style["cx"], style["t"]), "1 — N", dx=0.04, dy=0)
    edge((profile["r"], profile["cy"] + 0.04), (link["l"], link["cy"]), "1 — N")
    edge((club["cx"], club["b"]), (link["cx"], link["t"]), "1 — N", dx=0.04, dy=0)
    edge((profile["l"] + 0.02, profile["b"]), (style["r"], style["t"] - 0.03), "1 — 0..1", dx=-0.02)
    edge((value["cx"], profile["b"]), (value["cx"], value["t"]), "1 — 1", dx=0.035, dy=0)
    edge((profile["cx"] + 0.06, profile["b"]), (half["cx"], half["t"]), "1 — 0..1", dx=0.045, dy=0)
    edge((profile["r"] - 0.02, profile["b"]), (extra["cx"], extra["t"]), "1 — 0..1", dx=0.04, dy=0)
    ax.text(0.5, 0.035, "players görünümü (VIEW): profile + player + season + market_value; first_half, season_extra ve kulüp adları LEFT JOIN ile",
            ha="center", fontsize=6.8, color=INK, style="italic")
    save(fig, "veritabani_semasi")


def style_profiles():
    path = ROOT / "reports/style_chemistry_experiment.json"
    if not path.exists():
        return
    exp = json.loads(path.read_text(encoding="utf-8"))
    rows = exp["styles"]["100"]
    styles = ["dengeli", "pres", "sahiplik", "kontra", "kanat", "blok"]
    style_tr = ["Dengeli", "Yüksek pres", "Topa sahip\nolma", "Hızlı hücum", "Kanat ve\norta", "Savunma\nbloğu"]
    comps = ["bitiricilik", "sans_yaratma", "ilerletme", "pas_guvenligi", "top_kazanma", "hava", "orta", "dripling", "takim_etkisi"]
    comp_tr = ["Bitiricilik", "Şans yaratma", "İlerletme", "Pas güvenliği", "Top kazanma", "Hava hakimiyeti", "Orta", "Dripling", "Takım etkisi"]
    data = [[rows[s]["competency_means"].get(c) or 0 for c in comps] for s in styles]
    fig, ax = plt.subplots(figsize=(7.6, 3.6))
    image = ax.imshow(data, cmap="Greens", vmin=30, vmax=85, aspect="auto")
    for i, row in enumerate(data):
        for j, v in enumerate(row):
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7.2, color="white" if v > 68 else INK)
    ax.set_xticks(range(len(comps)), comp_tr, fontsize=7, rotation=30, ha="right")
    ax.set_yticks(range(len(styles)), style_tr, fontsize=7.4)
    ax.spines[:].set_visible(False)
    cbar = fig.colorbar(image, ax=ax, fraction=0.025, pad=0.02); cbar.ax.tick_params(labelsize=7); cbar.set_label("Ortalama yüzdelik", fontsize=7.5)
    fig.tight_layout()
    save(fig, "oyun_plani_profilleri")


def chemistry_tradeoff():
    path = ROOT / "reports/style_chemistry_experiment.json"
    if not path.exists():
        return
    exp = json.loads(path.read_text(encoding="utf-8"))
    colors = {"60": SAND, "100": BLUE, "150": GREEN}
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    for budget, rows in exp["chemistry"].items():
        lams = sorted(rows, key=float)
        xs = [rows[l]["chemistry_index"] for l in lams]; ys = [rows[l]["mean_score"] for l in lams]
        ax.plot(xs, ys, "-o", color=colors.get(budget, INK), linewidth=1.6, markersize=4, label=f"{budget} mn €")
        labelled = set()
        for l, x, y in zip(lams, xs, ys):
            if float(l) in (0, 0.1, 0.2, 0.3) and (round(x, 2), round(y, 2)) not in labelled:
                labelled.add((round(x, 2), round(y, 2)))
                ax.annotate(f"λ={float(l):g}".replace(".", ","), (x, y), textcoords="offset points", xytext=(4, 4), fontsize=6.4, color=MUTED)
    ax.set_xlabel("Kimya endeksi (0–100)"); ax.set_ylabel("Ortalama tercih puanı")
    ax.grid(color=GRID, linewidth=.6); ax.set_axisbelow(True); ax.legend(frameon=False, fontsize=7.5, title="Bütçe", title_fontsize=7.5)
    fig.tight_layout()
    save(fig, "kimya_odunlesim")


if __name__ == "__main__":
    architecture(); assistant_flow(); assistant_evaluation(); style_profiles(); chemistry_tradeoff()
    database_schema()
    print("veritabani_semasi.png, sistem_mimarisi.png, asistan_akisi.png, asistan_degerlendirme.png, oyun_plani_profilleri.png, kimya_odunlesim.png")
