"""Thesis figures for the conformal, sub-role and robust-squad experiments (from recorded JSON)."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/assets"
SPLIT, CQR, INK, GRID = "#c97a1e", "#13905c", "#222222", "#dddddd"
plt.rcParams.update({"font.family": "DejaVu Serif", "font.size": 10, "axes.edgecolor": "#888888", "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})


def load(name):
    return json.loads((ROOT / "reports" / name).read_text(encoding="utf-8"))


def pct(v):
    return f"%{100 * v:.0f}"


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=220)
    plt.close(fig)


def coverage_by_tier(conformal):
    tiers = ["<1M", "1-3M", "3-10M", "10-30M", ">=30M"]
    labels = ["<1 mn €", "1–3 mn €", "3–10 mn €", "10–30 mn €", "≥30 mn €"]
    split = [conformal["conditional"]["split"]["by_price_tier"][t]["coverage"] for t in tiers]
    chosen = [conformal["conditional"][conformal["chosen"]]["by_price_tier"][t]["coverage"] for t in tiers]
    x = np.arange(len(tiers)); w = 0.36
    fig, ax = plt.subplots(figsize=(7.2, 3.7))
    b1 = ax.bar(x - w / 2 - 0.01, split, w, color=SPLIT, label="Split konformal")
    b2 = ax.bar(x + w / 2 + 0.01, chosen, w, color=CQR, label="CQR (seçilen yöntem)", hatch="///", edgecolor="white", linewidth=0)
    target = ax.axhline(0.9, color="#555555", linestyle="--", linewidth=1, label="Hedef kapsam (%90)")
    for bars in (b1, b2):
        for bar in bars:
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.012, pct(bar.get_height()), ha="center", fontsize=8,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.6})
    ax.set_xticks(x, labels); ax.set_ylim(0.5, 1.04); ax.set_ylabel("Son test kapsamı")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"%{100 * v:.0f}"))
    ax.set_xlabel("Karar anında bilinen fiyat dilimi"); ax.grid(axis="y", color=GRID, linewidth=.6); ax.set_axisbelow(True)
    # Legend above the axes so it never covers a bar.
    ax.legend(handles=[b1, b2, target], frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=8.5,
              handlelength=2.2, columnspacing=1.8)
    save(fig, "konformal_kapsam")


def method_comparison(conformal):
    order = ["split", "mondrian", "normalized", "cqr"]
    names = ["Split", "Mondrian", "Normalize", "CQR"]
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    for i, key in enumerate(order):
        for recent, marker in ((False, "o"), (True, "s")):
            k = key + ("_recent" if recent else "")
            cov = conformal["final_test"][k]["pooled"]["coverage"]; score = conformal["final_test"][k]["pooled"]["mean_interval_score_log"]
            ax.scatter(score, cov, s=46, marker=marker, color=CQR if key == "cqr" else SPLIT if key == "split" else "#5b6f8f",
                       edgecolor="white", linewidth=1, zorder=3)
            ax.annotate(names[i] + (" (son 2 tarih)" if recent else ""), (score, cov), xytext=(5, 4 if not recent else -10), textcoords="offset points", fontsize=7.5)
    ax.axhline(0.9, color="#555555", linestyle="--", linewidth=1)
    ax.set_xlabel("Ortalama Winkler aralık skoru (log ölçek, düşük daha iyi)"); ax.set_ylabel("Son test kapsamı")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"%{100 * v:.0f}"))
    ax.grid(color=GRID, linewidth=.6); ax.set_axisbelow(True)
    save(fig, "konformal_yontemler")


def confusion(subroles):
    names = {"CB": "Stoper", "FB": "Bek", "DM": "Ön libero", "CM": "Merkez OS", "AM": "On numara", "W": "Kanat", "ST": "Santrfor"}
    item = subroles["feature_sets"]["full"]["holdout_confusion"]
    m = np.array(item["matrix"], dtype=float); share = m / m.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(6.2, 5.0))
    ax.imshow(share, cmap="Greens", vmin=0, vmax=1)
    labels = [names[l] for l in item["labels"]]
    ax.set_xticks(range(len(labels)), labels, rotation=35, ha="right"); ax.set_yticks(range(len(labels)), labels)
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, f"{100 * share[i, j]:.0f}", ha="center", va="center", fontsize=8, color="white" if share[i, j] > .55 else INK)
    ax.set_xlabel("Tahmin edilen alt rol"); ax.set_ylabel("Kaynak etiketi")
    for s in ax.spines.values(): s.set_visible(False)
    save(fig, "altrol_karisiklik")


def robustness(robust):
    order = ["forecast", "robust_g1", "robust_g2", "robust_g3", "robust_g5", "robust_g11"]
    labels = ["0", "1", "2", "3", "5", "11"]
    p = robust["paired_common_scenarios"]
    overrun = [p[k]["overrun_rate"] for k in order]; loss = [p[k]["score_loss_vs_forecast_pct"] / 100 for k in order]
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.0))
    for ax, values, color, title, top in ((axes[0], overrun, SPLIT, "Bütçe aşım oranı", .6), (axes[1], loss, CQR, "Tercih puanı kaybı (Γ=0'a göre)", .06)):
        ax.plot(labels, values, color=color, marker="o", linewidth=2, markersize=6, markeredgecolor="white")
        for x, v in zip(labels, values):
            ax.annotate(f"%{100 * v:.1f}", (x, v), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=7.5)
        ax.set_ylim(0, top); ax.set_title(title, fontsize=10); ax.set_xlabel("Belirsizlik bütçesi Γ")
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"%{100 * v:.0f}"))
        ax.grid(axis="y", color=GRID, linewidth=.6); ax.set_axisbelow(True)
    save(fig, "robust_bedel")


def budget_curve(robust):
    records = [r for r in robust["records"] if "score" in r and r["league"] == "Tüm ligler"]
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    for name, color, label, style in (("forecast", SPLIT, "Nominal (Γ=0)", "-"), ("robust_g2", CQR, "Robust Γ=2", "-"), ("robust_g5", "#5b6f8f", "Robust Γ=5", "--")):
        budgets = sorted({r["budget_m"] for r in records})
        ratio = [np.mean([r["realized_cost"] / (r["budget_m"] * 1e6) for r in records if r["strategy"] == name and r["budget_m"] == b]) for b in budgets]
        ax.plot([str(b) for b in budgets], ratio, color=color, marker="o", linestyle=style, label=label, markeredgecolor="white")
    ax.axhline(1, color="#555555", linestyle=":", linewidth=1)
    ax.set_xlabel("Bütçe (milyon €) · tüm ligler, üç hedef tarihin ortalaması"); ax.set_ylabel("Gerçekleşen maliyet / bütçe")
    ax.grid(axis="y", color=GRID, linewidth=.6); ax.set_axisbelow(True); ax.legend(frameon=False, fontsize=8)
    save(fig, "robust_butce")


if __name__ == "__main__":
    conformal, subroles, robust = load("conformal_experiment.json"), load("subrole_experiment.json"), load("robust_squad_backtest.json")
    coverage_by_tier(conformal); method_comparison(conformal); confusion(subroles); robustness(robust); budget_curve(robust)
    print("figures written")
