"""Build the thesis (YTÜ DD-050 format) from recorded experiment outputs.

Every number in the text is read from reports/*.json at build time. References are
numbered in order of first citation, as the guide requires.

Full build (Word is needed for page numbers, equations and the PDF):
  python scripts/build_thesis.py
  powershell -ExecutionPolicy Bypass -File scripts/finalize_thesis_word.ps1 -Mode pages
  python scripts/build_thesis.py
  powershell -ExecutionPolicy Bypass -File scripts/finalize_thesis_word.ps1 -Mode final
The first Word pass converts the equations and reads the page of every heading, table and figure into
reports/thesis_pages.json; the second build writes them into the contents and lists as internal links;
the final pass converts the equations again, saves the DOCX and exports the PDF into Tez/.
"""
import json
from pathlib import Path
import re

from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
TITLE = "FUTBOL ANALİTİĞİ İÇİN YAPAY ZEKÂ TABANLI KARAR DESTEK SİSTEMİ TASARIMI"
FILE_NAME = "Futbol_Analitigi_Icin_Yapay_Zeka_Tabanli_Karar_Destek_Sistemi_Tasarimi"
OUT = ROOT / "Tez" / f"{FILE_NAME}.docx"
OUT.parent.mkdir(exist_ok=True)
J = lambda name: json.loads((ROOT / "reports" / name).read_text(encoding="utf-8"))
VALUE, CONF, SUB, ROB, CUR = J("role_value_experiment.json"), J("conformal_experiment.json"), J("subrole_experiment.json"), J("robust_squad_backtest.json"), J("current_squad_examples.json")
PROF = J("profile_experiment.json")
AE = J("assistant_evaluation.json")
# Page numbers read from the previous Word layout (scripts/finalize_thesis_word.ps1 -Mode pages); written as plain text.
PAGES_PATH = ROOT / "reports/thesis_pages.json"
PAGES = json.loads(PAGES_PATH.read_text(encoding="utf-8-sig")) if PAGES_PATH.exists() else {}
ROMAN = lambda n: {1: "i", 2: "ii", 3: "iii", 4: "iv", 5: "v", 6: "vi", 7: "vii", 8: "viii", 9: "ix", 10: "x", 11: "xi", 12: "xii",
                   13: "xiii", 14: "xiv", 15: "xv", 16: "xvi", 17: "xvii", 18: "xviii", 19: "xix", 20: "xx"}.get(n, str(n))
POOL = json.loads((ROOT / "data/processed/squad_pool_current.json").read_text(encoding="utf-8"))
WEB = json.loads((ROOT / "apps/web/saha-analitik/dist/data/manifest.json").read_text(encoding="utf-8"))
assert VALUE["model_id"] == WEB["market_values"]["model_id"]
import sys
sys.path.insert(0, str(ROOT / "src"))
from football_dss.assistant.tools import TOOL_SCHEMAS as _ALL_TOOLS  # noqa: E402
_N_FIXED_INT = sum(1 for t in _ALL_TOOLS if t["function"]["name"] != "sql_query")
_N_FIXED = {7: "yedi", 8: "sekiz", 9: "dokuz", 10: "on"}[_N_FIXED_INT]
_N_FIXED_EN = {7: "seven", 8: "eight", 9: "nine", 10: "ten"}[_N_FIXED_INT]


def num(v, d=0):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(v, d=1):
    return "%" + num(100 * v, d)


def mn(v, d=2):
    return num(v / 1e6, d)


# ---------------------------------------------------------------- references
REFS = {
    "playerank": "Pappalardo, L., Cintia, P., Ferragina, P., Massucco, E., Pedreschi, D. ve Giannotti, F. (2019), “PlayeRank: Data-driven Performance Evaluation and Player Ranking in Soccer via a Machine Learning Approach”, ACM Transactions on Intelligent Systems and Technology, 10(5), Makale 59, 1–27. DOI: 10.1145/3343172.",
    "vaep": "Decroos, T., Bransen, L., Van Haaren, J. ve Davis, J. (2019), “Actions Speak Louder than Goals: Valuing Player Actions in Soccer”, Proceedings of the 25th ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, 1851–1861. DOI: 10.1145/3292500.3330758.",
    "herm": "Herm, S., Callsen-Bracker, H.-M. ve Kreis, H. (2014), “When the Crowd Evaluates Soccer Players’ Market Values: Accuracy and Evaluation Attributes of an Online Community”, Sport Management Review, 17(4), 484–492. DOI: 10.1016/j.smr.2013.12.006.",
    "muller": "Müller, O., Simons, A. ve Weinmann, M. (2017), “Beyond Crowd Judgments: Data-Driven Estimation of Market Value in Association Football”, European Journal of Operational Research, 263(2), 611–624. DOI: 10.1016/j.ejor.2017.05.005.",
    "mchale": "McHale, I. G. ve Holmes, B. (2023), “Estimating Transfer Fees of Professional Footballers Using Advanced Performance Metrics and Machine Learning”, European Journal of Operational Research, 306(1), 389–399. DOI: 10.1016/j.ejor.2022.06.033.",
    "playervectors": "Decroos, T. ve Davis, J. (2019), “Player Vectors: Characterizing Soccer Players’ Playing Style from Match Event Streams”, Machine Learning and Knowledge Discovery in Databases (ECML PKDD 2019), LNCS 11908, Springer, 569–584. DOI: 10.1007/978-3-030-46133-1_34.",
    "aalbers": "Aalbers, B. ve Van Haaren, J. (2019), “Distinguishing Between Roles of Football Players in Play-by-Play Match Event Data”, Machine Learning and Data Mining for Sports Analytics (MLSA 2018), LNCS 11330, Springer, 31–41.",
    "pantuso": "Pantuso, G. (2017), “The Football Team Composition Problem: A Stochastic Programming Approach”, Journal of Quantitative Analysis in Sports, 13(3), 113–129. DOI: 10.1515/jqas-2017-0030.",
    "pantuso_cc": "Pantuso, G. ve Hvattum, L. M. (2019), “Maximizing Performance with an Eye on the Finances: A Chance-Constrained Model for Football Transfer Market Decisions”, arXiv ön baskısı, arXiv:1911.04689. https://arxiv.org/abs/1911.04689",
    "bertsimas": "Bertsimas, D. ve Sim, M. (2004), “The Price of Robustness”, Operations Research, 52(1), 35–53. DOI: 10.1287/opre.1030.0065.",
    "bental": "Ben-Tal, A., El Ghaoui, L. ve Nemirovski, A. (2009), Robust Optimization, Princeton University Press, Princeton. DOI: 10.1515/9781400831050.",
    "vovk": "Vovk, V., Gammerman, A. ve Shafer, G. (2005), Algorithmic Learning in a Random World, Springer, New York. DOI: 10.1007/b106715.",
    "lei": "Lei, J., G’Sell, M., Rinaldo, A., Tibshirani, R. J. ve Wasserman, L. (2018), “Distribution-Free Predictive Inference for Regression”, Journal of the American Statistical Association, 113(523), 1094–1111. DOI: 10.1080/01621459.2017.1307116.",
    "romano": "Romano, Y., Patterson, E. ve Candès, E. J. (2019), “Conformalized Quantile Regression”, Advances in Neural Information Processing Systems 32 (NeurIPS 2019), 3543–3553. https://arxiv.org/abs/1905.03222",
    "gibbs": "Gibbs, I. ve Candès, E. J. (2021), “Adaptive Conformal Inference Under Distribution Shift”, Advances in Neural Information Processing Systems 34 (NeurIPS 2021). https://arxiv.org/abs/2106.00170",
    "angelopoulos": "Angelopoulos, A. N. ve Bates, S. (2023), “Conformal Prediction: A Gentle Introduction”, Foundations and Trends in Machine Learning, 16(4), 494–591. DOI: 10.1561/2200000101.",
    "fbref": "akshankrithick (t.y.), “FBref 2017–2024 for Europe’s Top 5 Leagues”, Kaggle veri seti, kullanılan sürüm 2. https://www.kaggle.com/datasets/akshankrithick/fbref-2017-2024-for-europes-top-5-leagues",
    "s2425": "Sidorowicz, H. (t.y.), “Football Players Stats (2024–2025)”, Kaggle veri seti, kullanılan sürüm 43. https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025",
    "s2526": "Sidorowicz, H. (t.y.), “Football Players Stats (2025–2026)”, Kaggle veri seti, kullanılan sürüm 36; arşiv güncellemesi 1 Haziran 2026. https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2025-2026",
    "s2627": "Sidorowicz, H. (t.y.), “Football Players Stats (2026–2027)”, Kaggle veri seti, kullanılan sürüm 8; arşiv güncellemesi 20 Ekim 2026. https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2026-2027",
    "tm": "Caribou, D. (t.y.), “Football Data from Transfermarkt”, Kaggle veri seti, kullanılan sürüm 679; oyuncu ve tarihli piyasa değeri dosyaları. https://www.kaggle.com/datasets/davidcariboo/player-scores",
    "tmpause": "dcaribou (2026), “Dataset updates are paused — data is current to 6 July 2026”, transfermarkt-datasets, GitHub Discussion 383. Sağlayıcı açıklamasıdır; kullanılan kopyadaki en yeni fiyat tarihi ayrıca denetlenmiştir. https://github.com/dcaribou/transfermarkt-datasets/discussions/383",
    "pitfalls": "scikit-learn geliştiricileri (t.y.), “Common pitfalls and recommended practices”, resmî dokümantasyon. https://scikit-learn.org/stable/common_pitfalls.html",
    "ridge": "scikit-learn geliştiricileri (t.y.), “Ridge”, resmî API dokümantasyonu. https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html",
    "hgb": "scikit-learn geliştiricileri (t.y.), “HistGradientBoostingRegressor”, resmî API dokümantasyonu. https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html",
    "kmeans": "scikit-learn geliştiricileri (t.y.), “KMeans”, resmî API dokümantasyonu. https://scikit-learn.org/stable/modules/generated/sklearn.cluster.KMeans.html",
    "gmm": "scikit-learn geliştiricileri (t.y.), “Gaussian mixture models”, resmî kullanıcı rehberi. https://scikit-learn.org/stable/modules/mixture.html",
    "metrics": "scikit-learn geliştiricileri (t.y.), “Metrics and scoring: quantifying the quality of predictions”, resmî kullanıcı rehberi. https://scikit-learn.org/stable/modules/model_evaluation.html",
    "clustereval": "scikit-learn geliştiricileri (t.y.), “Clustering performance evaluation”, resmî kullanıcı rehberi. https://scikit-learn.org/stable/modules/clustering.html#clustering-performance-evaluation",
    "koenker": "Koenker, R. ve Bassett, G. (1978), “Regression Quantiles”, Econometrica, 46(1), 33–50.",
    "gneiting": "Gneiting, T. ve Raftery, A. E. (2007), “Strictly Proper Scoring Rules, Prediction, and Estimation”, Journal of the American Statistical Association, 102(477), 359–378. DOI: 10.1198/016214506000001437.",
    "logreg": "scikit-learn geliştiricileri (t.y.), “LogisticRegression”, resmî API dokümantasyonu. https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html",
    "arnott": "Arnott, D. ve Pervan, G. (2005), “A Critical Analysis of Decision Support Systems Research”, Journal of Information Technology, 20(2), 67–87. DOI: 10.1057/palgrave.jit.2000035.",
    "ji": "Ji, Z., Lee, N., Frieske, R., Yu, T., Su, D., Xu, Y., Ishii, E., Bang, Y. J., Madotto, A. ve Fung, P. (2023), “Survey of Hallucination in Natural Language Generation”, ACM Computing Surveys, 55(12), Makale 248, 1–38. DOI: 10.1145/3571730.",
    "toolformer": "Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., Lomeli, M., Zettlemoyer, L., Cancedda, N. ve Scialom, T. (2023), “Toolformer: Language Models Can Teach Themselves to Use Tools”, Advances in Neural Information Processing Systems 36 (NeurIPS 2023). https://arxiv.org/abs/2302.04761",
    "react": "Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K. ve Cao, Y. (2023), “ReAct: Synergizing Reasoning and Acting in Language Models”, International Conference on Learning Representations (ICLR 2023). https://arxiv.org/abs/2210.03629",
    "rag": "Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S. ve Kiela, D. (2020), “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks”, Advances in Neural Information Processing Systems 33 (NeurIPS 2020), 9459–9474. https://arxiv.org/abs/2005.11401",
    "selfrefine": "Madaan, A., Tandon, N., Gupta, P., Hallinan, S., Gao, L., Wiegreffe, S. ve diğerleri (2023), “Self-Refine: Iterative Refinement with Self-Feedback”, Advances in Neural Information Processing Systems 36 (NeurIPS 2023). https://arxiv.org/abs/2303.17651",
    "factscore": "Min, S., Krishna, K., Lyu, X., Lewis, M., Yih, W., Koh, P. W., Iyyer, M., Zettlemoyer, L. ve Hajishirzi, H. (2023), “FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation”, Proceedings of EMNLP 2023, 12076–12100. https://arxiv.org/abs/2305.14251",
    "qwen": "Qwen Ekibi (2024), “Qwen2.5 Technical Report”, arXiv ön baskısı, arXiv:2412.15115. https://arxiv.org/abs/2412.15115",
    "ollama": "Ollama geliştiricileri (t.y.), “Ollama API”, resmî dokümantasyon. https://github.com/ollama/ollama/blob/main/docs/api.md",
    "milp": "SciPy geliştiricileri (t.y.), “scipy.optimize.milp”, resmî API dokümantasyonu. https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html",
    "codd": "Codd, E. F. (1970), “A Relational Model of Data for Large Shared Data Banks”, Communications of the ACM, 13(6), 377–387. DOI: 10.1145/362384.362685.",
    "spider": "Yu, T., Zhang, R., Yang, K., Yasunaga, M., Wang, D., Li, Z., Ma, J., Li, I., Yao, Q., Roman, S., Zhang, Z. ve Radev, D. (2018), “Spider: A Large-Scale Human-Labeled Dataset for Complex and Cross-Domain Semantic Parsing and Text-to-SQL Task”, Proceedings of EMNLP 2018, 3911–3921. https://arxiv.org/abs/1809.08887",
    "sqlite_auth": "SQLite geliştiricileri (t.y.), “Compile-Time Authorization Callbacks (sqlite3_set_authorizer)”, resmî C arayüzü dokümantasyonu. https://www.sqlite.org/c3ref/set_authorizer.html",
}
order = []


def c(*keys):
    numbers = []
    for key in keys:
        assert key in REFS, key
        if key not in order:
            order.append(key)
        numbers.append(order.index(key) + 1)
    numbers.sort()
    parts, i = [], 0
    while i < len(numbers):
        j = i
        while j + 1 < len(numbers) and numbers[j + 1] == numbers[j] + 1:
            j += 1
        parts.append(str(numbers[i]) if i == j else f"{numbers[i]}–{numbers[j]}" if j > i + 1 else f"{numbers[i]}, {numbers[j]}")
        i = j + 1
    return "[" + ", ".join(parts) + "]"


# ---------------------------------------------------------------- document setup (DD-050)
doc = Document()
captions, figure_captions, bm = [], [], [100]


def field(par, instruction):
    run = par.add_run()
    for tag in ("begin", "instruction", "separate", "end"):
        el = OxmlElement("w:instrText" if tag == "instruction" else "w:fldChar")
        if tag == "instruction":
            el.set(qn("xml:space"), "preserve"); el.text = instruction
        else:
            el.set(qn("w:fldCharType"), tag)
        run._r.append(el)


def bookmark(par, name):
    bm[0] += 1
    a = OxmlElement("w:bookmarkStart"); a.set(qn("w:id"), str(bm[0])); a.set(qn("w:name"), name)
    b = OxmlElement("w:bookmarkEnd"); b.set(qn("w:id"), str(bm[0]))
    par._p.insert(0, a); par._p.append(b)


def setup_section(s, number=None):
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin, s.right_margin = Cm(3.5), Cm(2.5)
    s.top_margin = s.bottom_margin = Cm(3)
    s.footer_distance = Cm(1.5)
    s.header.is_linked_to_previous = False
    s.footer.is_linked_to_previous = False
    for par in s.header.paragraphs + s.footer.paragraphs:
        par.clear()
    if number:
        f = s.footer.paragraphs[0]; f.alignment = WD_ALIGN_PARAGRAPH.CENTER
        field(f, " PAGE ")
        pg = OxmlElement("w:pgNumType"); pg.set(qn("w:fmt"), number); pg.set(qn("w:start"), "2" if number == "lowerRoman" else "1")
        s._sectPr.append(pg)


setup_section(doc.sections[0])
for style in doc.styles:
    if style.type == 1:
        style.font.name = "Times New Roman"; style.font.size = Pt(12); style.font.color.rgb = RGBColor(0, 0, 0)
        rpr = style.element.get_or_add_rPr()
        fonts = rpr.find(qn("w:rFonts"))
        if fonts is None:
            fonts = OxmlElement("w:rFonts"); rpr.insert(0, fonts)
        for a in list(fonts.attrib):
            if "theme" in a.lower():
                del fonts.attrib[a]
        for key in ("ascii", "hAnsi", "eastAsia", "cs"):
            fonts.set(qn("w:" + key), "Times New Roman")
        pf = style.paragraph_format
        pf.line_spacing = 1; pf.space_before = Pt(0); pf.space_after = Pt(18); pf.first_line_indent = Cm(0)
        if style.element.pPr is not None:
            for x in list(style.element.pPr.findall(qn("w:pBdr"))):
                style.element.pPr.remove(x)
doc.styles["Normal"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
for name in ("Heading 1", "Heading 2", "Heading 3"):
    st = doc.styles[name]; st.font.bold = True; st.font.italic = False
    st.paragraph_format.keep_with_next = True; st.paragraph_format.space_after = Pt(18)
doc.styles["Heading 2"].paragraph_format.space_before = Pt(6)
doc.styles["Heading 3"].paragraph_format.space_before = Pt(6)
doc.styles["Title"].font.bold = True; doc.styles["Title"].font.size = Pt(12)
for name in ("TOC 1", "TOC 2", "TOC 3"):
    if name not in doc.styles:
        doc.styles.add_style(name, 1)
    st = doc.styles[name]; st.font.name = "Times New Roman"; st.font.size = Pt(12)
    st.paragraph_format.space_after = Pt(3); st.paragraph_format.line_spacing = 1
    st.paragraph_format.left_indent = Cm({"TOC 1": 0, "TOC 2": .6, "TOC 3": 1.2}[name])


def p(text, space=None, align=None):
    x = doc.add_paragraph(text.strip()); x.paragraph_format.widow_control = True
    if space is not None:
        x.paragraph_format.space_after = Pt(space)
    if align is not None:
        x.alignment = align
    return x


headings = []


def h(text, level=1, new=False):
    x = doc.add_heading(text, level)
    if new:
        x.paragraph_format.page_break_before = True
    key = "heading_" + str(len(headings) + 1); bookmark(x, key); headings.append((text, level, key))
    return x


CAPTION = re.compile(r"^((?:Şekil|Tablo) [A-Z0-9]+\.\d+)\s+(.*)$", re.S)


def caption(title, space_after):
    """DD-050 Ek 7/Ek 8: centred caption, number in bold, description in normal weight (same for figures and tables)."""
    label, text = CAPTION.match(title).groups()
    x = doc.add_paragraph(); x.alignment = WD_ALIGN_PARAGRAPH.CENTER
    x.paragraph_format.space_after = Pt(space_after); x.paragraph_format.widow_control = True
    x.add_run(label + " ").bold = True
    x.add_run(text)
    return x


TABLE_PT = 10   # one size for the text of every table (12 pt does not fit the wide tables)


def table(title, headers, rows, widths, size=None):
    # Caption above the table with one blank line (12 pt) between caption and table.
    size = TABLE_PT   # the per-table size argument is ignored on purpose: all tables use the same size
    cap = caption(title, 12); cap.paragraph_format.keep_with_next = True
    key = "table_" + str(len(captions) + 1); bookmark(cap, key); captions.append((title, key))
    t = doc.add_table(rows=1, cols=len(headers)); t.autofit = False; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for col, w in zip(t.columns, widths):
        col.width = Cm(w)
    for cell, text, w in zip(t.rows[0].cells, headers, widths):
        cell.text = text; cell.width = Cm(w)
    for row in rows:
        for cell, text, w in zip(t.add_row().cells, row, widths):
            cell.text = str(text); cell.width = Cm(w)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:" + edge); el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4"); el.set(qn("w:color"), "BFBFBF"); borders.append(el)
    t._tbl.tblPr.append(borders)
    for i, row in enumerate(t.rows):
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if i == 0:
            row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if i == 0:
                sh = OxmlElement("w:shd"); sh.set(qn("w:fill"), "EFEFEF"); cell._tc.get_or_add_tcPr().append(sh)
            for par in cell.paragraphs:
                par.paragraph_format.space_after = Pt(2); par.paragraph_format.space_before = Pt(2)
                par.paragraph_format.keep_with_next = len(t.rows) < 14 and i < len(t.rows) - 1
                par.alignment = WD_ALIGN_PARAGRAPH.LEFT
                for run in par.runs:
                    run.font.size = Pt(size); run.bold = i == 0
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


# Equations in Word's linear format (UnicodeMath). finalize_thesis_word.ps1 turns each one into a built-up
# Word equation (OMath), placed at the left margin with its number at the end of the line (DD-050 3.6).
EQ = {
    "3.1": "x̃_(if)=(90 x_(if))/m_i ,\u2003m_i>0",
    "4.1": "d_i=ln(1+V_i (t))-ln(1+V_i (s))",
    "4.2": "\"En küçükle\"\u2003∑_i▒(y_i-β_0-x_i^T β)^2 +λ∑_j▒β_j^2",
    "4.3": "F_m (x)=F_(m-1) (x)+η h_m (x)",
    "4.4": "q̂=S_((k)),\u2003k=⌈(n+1)(1-α)⌉",
    "4.5": "S_j=max{q_lo (x_j)-y_j,\u2009y_j-q_hi (x_j)},\u2003C(x)=[q_lo (x)-q̂,\u2009q_hi (x)+q̂]",
    "4.6": "IS_α (l,u;y)=(u-l)+2/α (l-y) 𝟙{y<l}+2/α (y-u) 𝟙{y>u}",
    "4.7": "P(r=k|z)=exp(w_k^T z+b_k )/(∑_l▒exp(w_l^T z+b_l ) )",
    "4.8": "q_i=100∑_f▒w_(rf) F_(rf) (x_(if) ),\u2003F_(rf) (x)=(|{j∈G_r:x_(jf)<x}|+0,5·|{j∈G_r:x_(jf)=x}|)/|G_r |",
    "4.9": "\"En büyükle\"\u2003∑_i▒∑_s▒q_(is) x_(is)",
    "4.10": "∑_i▒x_(is) =n_s,\u2003∀s∈S",
    "4.11": "∑_s▒x_(is) ≤1,\u2003∀i∈I;\u2003∑_(i∈I_p)▒y_i ≤1,\u2003∀p",
    "4.12": "∑_i▒c_i y_i ≤B,\u2003x_(is)∈{0,1}",
    "4.13": "∑_i▒c_i y_i +max┬(S⊆I,\u2009|S|≤Γ)⁡∑_(i∈S)▒d_i y_i ≤B",
    "4.14": "∑_i▒c_i y_i +Γz+∑_i▒p_i ≤B,\u2003z+p_i≥d_i y_i,\u2003z,\u2009p_i≥0",
    "4.15": "\"En küçükle\"\u2003∑_i▒‖z_i-μ_(c(i))‖^2",
    "4.16": "MAE=1/n ∑_(i=1)^n▒|V̂_i (t)-V_i (t)|",
    "4.17": "\"Kapsam\"=1/n ∑_(i=1)^n▒𝟙{l_i≤y_i≤u_i}",
    "4.18": "〖F1〗_k=(2P_k R_k)/(P_k+R_k ),\u2003\"makro-F1\"=1/K ∑_(k=1)^K▒〖F1〗_k",
    "4.19": "s(i)=(b(i)-a(i))/max{a(i),\u2009b(i)}",
    "4.20": "C_(ik)=100·1/|M_(ik) | ∑_(m∈M_(ik))▒P_(im)",
    "4.21": "Q_i^s=0,15·R_i+∑_k▒w_(s,r(i),k) C_(ik),\u2003∑_k▒w_(s,r,k) =0,85",
    "4.22": "b_(ij)=min{1,\u20091,0·δ_(ij)^((1))+0,6·δ_(ij)^((2))+0,3·δ_(ij)^((3))}",
    "4.23": "K=100·(∑_(i<j)▒a_(ij) b_(ij) y_i y_j)/D_f",
    "4.24": "\"En büyükle\"\u2003(1-λ)·1/n ∑_i▒∑_s▒q_(is) x_(is) +λ·K",
    "4.25": "w_(ij)≤y_i,\u2003w_(ij)≤y_j,\u2003∑_j▒w_(ij) ≤(n-1) y_i,\u20030≤w_(ij)≤1",
    "5.1": "P_(if)=100·(|{j∈G_i:x_(jf)<x_(if)}|+0,5·|{j∈G_i:x_(jf)=x_(if)}|)/|G_i |",
    "6.1": "∃e∈E:\u2003|a-e|≤max(0,5·10^(-d)·s,\u20090,01·|e|)",
}
equations = []


def equation(text, label):
    """Borderless one-row table: equation at the left margin, number right-aligned at the end of the line."""
    math = EQ[label]
    t = doc.add_table(rows=1, cols=2); t.autofit = False
    pr = t._tbl.tblPr
    ind = OxmlElement("w:tblInd"); ind.set(qn("w:w"), "0"); ind.set(qn("w:type"), "dxa"); pr.append(ind)
    mar = OxmlElement("w:tblCellMar")
    for side in ("left", "right"):
        el = OxmlElement("w:" + side); el.set(qn("w:w"), "0"); el.set(qn("w:type"), "dxa"); mar.append(el)
    pr.append(mar)
    for cell, width in zip(t.rows[0].cells, (13.6, 1.4)):
        cell.width = Cm(width); cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    left, right = t.rows[0].cells[0].paragraphs[0], t.rows[0].cells[1].paragraphs[0]
    for par, align in ((left, WD_ALIGN_PARAGRAPH.LEFT), (right, WD_ALIGN_PARAGRAPH.RIGHT)):
        par.alignment = align; par.paragraph_format.space_before = Pt(0); par.paragraph_format.space_after = Pt(12)
    run = left.add_run(math)
    bm[0] += 1
    a = OxmlElement("w:bookmarkStart"); a.set(qn("w:id"), str(bm[0])); a.set(qn("w:name"), f"eq_{len(equations) + 1}")
    b = OxmlElement("w:bookmarkEnd"); b.set(qn("w:id"), str(bm[0]))
    run._r.addprevious(a); run._r.addnext(b)
    right.add_run(f"({label})")
    equations.append((label, text))


def figure(filename, title, width=15):
    ip = doc.add_paragraph(); ip.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ip.paragraph_format.space_after = Pt(6); ip.paragraph_format.keep_with_next = True
    ip.add_run().add_picture(str(ROOT / "reports/assets" / filename), width=Cm(width))
    cap = caption(title, 18)
    key = "figure_" + str(len(figure_captions) + 1); bookmark(cap, key); figure_captions.append((title, key))


# ---------------------------------------------------------------- numbers
overall = VALUE["overall_paired_evaluation"]
model_mae, base_mae = overall["model"]["mae_eur"], overall["persistence"]["mae_eur"]
gain = 1 - model_mae / base_mae
fin = {k: v["pooled"] for k, v in CONF["final_test"].items()}
bt = {k: v["pooled"] for k, v in CONF["backtest"]["results"].items()}
chosen = CONF["chosen"]
cb = CONF["chosen_minus_split_bootstrap"]
full, red = SUB["feature_sets"]["full"], SUB["feature_sets"]["reduced"]
paired = ROB["paired_common_scenarios"]
n_common = paired["forecast"]["scenarios"]
cur26 = SUB["assignment_coverage_by_season"]["2026/2027"]
ex = {(e["budget_eur"] // 10**6, e["gamma"]): e for e in CUR["examples"]}

# ---------------------------------------------------------------- outer cover, inner cover, copyright page (DD-050 Ek 1, 2.2)
def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def cover():
    x = doc.add_paragraph(); x.alignment = WD_ALIGN_PARAGRAPH.CENTER; x.paragraph_format.space_after = Pt(25)
    x.add_run().add_picture(str(ROOT / "reports/assets/ytu_turkce_logo.png"), width=Cm(1.8))
    for text in ("YILDIZ TEKNİK ÜNİVERSİTESİ", "KİMYA-METALÜRJİ FAKÜLTESİ", "MATEMATİK MÜHENDİSLİĞİ BÖLÜMÜ"):
        x = p(text, 0, WD_ALIGN_PARAGRAPH.CENTER)
        for r in x.runs:
            r.bold = True
    x = p("BİTİRME ÇALIŞMASI", 0, WD_ALIGN_PARAGRAPH.CENTER); x.paragraph_format.space_before = Pt(40)
    for r in x.runs:
        r.bold = True
    x = p("FUTBOL ANALİTİĞİ İÇİN YAPAY ZEKÂ TABANLI\nKARAR DESTEK SİSTEMİ TASARIMI", 0); x.style = "Title"
    x.alignment = WD_ALIGN_PARAGRAPH.CENTER; x.paragraph_format.space_before = Pt(40)
    x = p("Tez Yöneticisi: Prof. Dr. Nazmiye Yahnioğlu", 0, WD_ALIGN_PARAGRAPH.CENTER); x.paragraph_format.space_before = Pt(60)
    x = p("21052020  Alper Güner", 0, WD_ALIGN_PARAGRAPH.CENTER); x.paragraph_format.space_before = Pt(30)
    x = p("İstanbul, 2026", 0, WD_ALIGN_PARAGRAPH.CENTER); x.paragraph_format.space_before = Pt(150)


cover()          # outer cover
page_break()
cover()          # inner cover (iç kapak)
page_break()
# Back of the inner cover: copyright sentence on the bottom lines of the page (12 pt).
# Word ignores "space before" at the top of a page, so an empty line of fixed height pushes the sentence down.
from docx.enum.text import WD_LINE_SPACING
x = doc.add_paragraph(); x.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
x.paragraph_format.line_spacing = Pt(600); x.paragraph_format.space_after = Pt(0)
x = p("© Bu tezin bütün hakları Yıldız Teknik Üniversitesi Matematik Mühendisliği Bölümü’ne aittir.", 0, WD_ALIGN_PARAGRAPH.LEFT)
for run in x.runs:
    run.bold = True; run.font.size = Pt(12)
x.paragraph_format.first_line_indent = Cm(0); x.paragraph_format.space_after = Pt(0)

# ---------------------------------------------------------------- front matter (İçindekiler starts at page ii)
setup_section(doc.add_section(WD_SECTION_START.NEW_PAGE), "lowerRoman")
x = doc.add_paragraph(style="Title"); x.alignment = WD_ALIGN_PARAGRAPH.LEFT; x.paragraph_format.space_after = Pt(12)
x.paragraph_format.tab_stops.add_tab_stop(Cm(15), WD_TAB_ALIGNMENT.RIGHT)
x.add_run("İÇİNDEKİLER"); x.add_run("\tSayfa").bold = False
toc_anchor = x._p


def list_heading(text):
    h(text, new=True)
    y = p("Sayfa", 6, WD_ALIGN_PARAGRAPH.RIGHT)
    return y._p


figure_anchor = list_heading("ŞEKİL LİSTESİ")
table_anchor = list_heading("TABLO LİSTESİ")


def symbol_list(rows, width=2.6):
    """DD-050 Ek 3/Ek 4: symbol or abbreviation, tab, explanation; alphabetical."""
    for key, text in rows:
        y = p("", 4, WD_ALIGN_PARAGRAPH.LEFT)
        y.paragraph_format.tab_stops.add_tab_stop(Cm(width))
        y.paragraph_format.left_indent = Cm(width); y.paragraph_format.first_line_indent = Cm(-width)
        y.add_run(key + "\t" + text)


h("SEMBOL LİSTESİ", new=True)
symbol_list([
    ("a(i)", "i gözleminin kendi kümesindeki noktalara ortalama uzaklığı"),
    ("aᵢⱼ", "i ve j oyuncularının alt rolleri komşuysa 1, değilse küçük sabit olan konum ağırlığı"),
    ("B", "Kadro bütçesi (EUR)"),
    ("b(i)", "i gözleminin en yakın diğer kümeye ortalama uzaklığı"),
    ("bᵢⱼ", "i ve j oyuncuları arasındaki kimya bağı"),
    ("C(x)", "x özellikli gözlem için konformal öngörü aralığı"),
    ("Cᵢₖ", "i oyuncusunun k yetkinliğindeki puanı"),
    ("cᵢ", "i oyuncusunun nominal maliyeti; 90 günlük değer öngörüsü (EUR)"),
    ("D_f", "f dizilişinde bütün slot çiftleri tam bağlı olsaydı elde edilecek ağırlıklı bağ toplamı"),
    ("dᵢ", "Değer modelinin hedefi olan logaritmik değişim; kadro modelinde maliyet sapması (konformal üst sınır − öngörü)"),
    ("E", "Asistanın sayı denetiminde araç sonuçlarındaki sayılardan oluşan kanıt kümesi"),
    ("f(x)", "Değer modelinin log(1 + EUR) ölçeğindeki nokta öngörüsü"),
    ("F(x)", "Referans gruba göre orta sıra yüzdelik fonksiyonu"),
    ("Gᵢ, G_r", "Yüzdelik hesabında karşılaştırma (referans) grubu"),
    ("I", "Aday oyuncu (profil) kümesi"),
    ("I_p", "Aynı kişiye ait profillerin kümesi"),
    ("K", "Kadronun kimya endeksi (0–100)"),
    ("mᵢ", "i profilinin oynama süresi (dakika)"),
    ("n", "Gözlem sayısı; kadro modelinde kadrodaki oyuncu sayısı (11)"),
    ("nₛ", "Dizilişin s slotu için gerektirdiği oyuncu sayısı"),
    ("Pᵢf", "i oyuncusunun f metriğindeki orta sıra yüzdeliği"),
    ("Pₖ, Rₖ", "k sınıfının kesinliği ve duyarlılığı"),
    ("q̂", "Kalibrasyon skorlarının sonlu örneklem düzeltmeli konformal kantili"),
    ("q_lo(x), q_hi(x)", "Alt (α/2) ve üst (1 − α/2) koşullu kantil modelleri"),
    ("qᵢ, qᵢₛ", "i oyuncusunun tercih puanı; s slotundaki tercih puanı"),
    ("Qᵢˢ", "i oyuncusunun s oyun planındaki plan puanı"),
    ("S", "Slot türleri kümesi; konformal yöntemde uyumsuzluk skoru"),
    ("s(i)", "i gözleminin silhouette değeri"),
    ("Vᵢ(s), Vᵢ(t)", "i oyuncusunun s karar ve t hedef tarihindeki kaynak değeri (EUR)"),
    ("wᵢⱼ", "Kimya modelinde yᵢyⱼ çarpımının yerine geçen sürekli değişken"),
    ("xᵢₛ", "i oyuncusu s slotuna atandığında 1, aksi durumda 0 olan karar değişkeni"),
    ("yᵢ", "i oyuncusu kadroya seçildiğinde 1, aksi durumda 0 olan karar değişkeni"),
    ("α", "Hedeflenen kapsam dışı kalma oranı (0,10)"),
    ("Γ", "Bertsimas–Sim belirsizlik bütçesi; maliyeti üst sınıra çıkabilecek en fazla oyuncu sayısı"),
    ("δᵢⱼ", "Kimya bağında kulüp ve milliyet göstergeleri (0 veya 1)"),
    ("λ", "Ridge düzenleme katsayısı; çok amaçlı kadro modelinde kimya ağırlığı"),
    ("|A|", "A kümesinin eleman sayısı"),
    ("𝟙{·}", "Koşul sağlandığında 1, aksi durumda 0 olan gösterge fonksiyonu"),
], 3.4)

h("KISALTMA LİSTESİ", new=True)
symbol_list(sorted([
    ("AM", "Attacking Midfielder (On numara)"),
    ("API", "Application Programming Interface (Uygulama Programlama Arayüzü)"),
    ("ARI", "Adjusted Rand Index (Düzeltilmiş Rand İndeksi)"),
    ("AS", "Araştırma Sorusu"),
    ("CB", "Centre-Back (Stoper)"),
    ("CM", "Central Midfielder (Merkez orta saha)"),
    ("CPU", "Central Processing Unit (Merkezî İşlem Birimi)"),
    ("CQR", "Conformalized Quantile Regression (Konformal Kantil Regresyonu)"),
    ("CSS", "Cascading Style Sheets (Basamaklı Stil Sayfaları)"),
    ("CSV", "Comma-Separated Values (Virgülle Ayrılmış Değerler)"),
    ("DF", "Defender (Defans)"),
    ("DM", "Defensive Midfielder (Ön libero)"),
    ("DOI", "Digital Object Identifier (Sayısal Nesne Tanımlayıcısı)"),
    ("ES", "ECMAScript (JavaScript dil standardı)"),
    ("EUR", "Euro"),
    ("FB", "Full-Back (Bek)"),
    ("FBref", "Football Reference (futbol istatistik sitesi)"),
    ("FW", "Forward (Forvet)"),
    ("GK", "Goalkeeper (Kaleci)"),
    ("GMM", "Gaussian Mixture Model (Gauss Karışım Modeli)"),
    ("GT", "Geriye Dönük Test"),
    ("HGB", "Histogram-based Gradient Boosting (Histogram Tabanlı Gradyan Artırma)"),
    ("HTML", "HyperText Markup Language (Köprü Metni İşaretleme Dili)"),
    ("HTTP", "HyperText Transfer Protocol (Köprü Metni Aktarım Protokolü)"),
    ("JSON", "JavaScript Object Notation (JavaScript Nesne Gösterimi)"),
    ("KB, MB, GB", "Kilobayt, Megabayt, Gigabayt"),
    ("LLM", "Large Language Model (Büyük Dil Modeli)"),
    ("MAE", "Mean Absolute Error (Ortalama Mutlak Hata)"),
    ("MF", "Midfielder (Orta saha)"),
    ("MILP", "Mixed-Integer Linear Programming (Karma Tamsayılı Doğrusal Programlama)"),
    ("NULL", "Veritabanında değeri bilinmeyen (gözlenmemiş) alan"),
    ("RAG", "Retrieval-Augmented Generation (Getirmeyle Desteklenmiş Üretim)"),
    ("SHA-256", "Secure Hash Algorithm 256-bit (256 Bitlik Güvenli Özet Algoritması)"),
    ("SQL", "Structured Query Language (Yapılandırılmış Sorgu Dili)"),
    ("ST", "Striker (Santrfor)"),
    ("URI", "Uniform Resource Identifier (Tekdüzen Kaynak Tanımlayıcısı)"),
    ("VAEP", "Valuing Actions by Estimating Probabilities (Olasılık Tahminiyle Aksiyon Değerleme)"),
    ("W", "Winger (Kanat)"),
    ("xG", "Expected Goals (Beklenen Gol)"),
], key=lambda kv: kv[0].casefold()), 2.6)

h("ÖNSÖZ", new=True)
p("Bu çalışma, Yıldız Teknik Üniversitesi Matematik Mühendisliği Bölümü bitirme çalışması kapsamında hazırlanmıştır. Çalışmada futbol oyuncularına ilişkin sezon istatistikleri ve tarihli piyasa değerleri, makine öğrenmesi, istatistiksel belirsizlik ölçümü ve tamsayılı optimizasyon yöntemleriyle bir karar destek sistemine dönüştürülmüştür.")
p("Tezdeki bütün sayısal bulgular, belge oluşturulurken kayıtlı deney dosyalarından okunmuştur; modeller veya veriler güncellendiğinde belge aynı betikle yeniden üretilebilir.")
p("Çalışma süresince desteğini esirgemeyen tez yöneticim Prof. Dr. Nazmiye Yahnioğlu’na teşekkür ederim.")
p("Alper Güner\nİstanbul, Aralık 2026", align=WD_ALIGN_PARAGRAPH.RIGHT)

h("ÖZET", new=True)
p(f"Bu çalışmada gözlemci ve kulüp yöneticilerine oyuncu inceleme, piyasa değeri öngörüsü ve bütçeli kadro planlamada destek veren bir karar destek sistemi tasarlanmıştır. Beş Avrupa liginin 2017/18–2026/27 dönemindeki on sezonundan {num(WEB['total_profiles'])} lig bazlı oyuncu-sezon profili üretilmiş; tarihli Transfermarkt kökenli değer kayıtlarıyla zaman sızıntısı denetlenerek birleştirilmiştir.")
p(f"Mevkiye özgü 90 günlük değer modeli, aynı {num(overall['model']['rows'])} son test gözleminde ortalama mutlak hatayı fiyatı sabit tutma referansına göre {mn(base_mae, 3)} milyon EUR’dan {mn(model_mae, 3)} milyon EUR’ya indirmiştir (%{num(100 * gain, 1)}). Öngörü belirsizliği için split, Mondrian, normalize ve konformal kantil regresyonu (CQR) yöntemleri karşılaştırılmıştır. Yalnız kalibrasyon dönemine dayanan seçim kuralı CQR’yi seçmiş; son test kapsamı %90 hedefe karşı {pct(fin['split']['coverage'])} düzeyinden {pct(fin[chosen]['coverage'])} düzeyine yükselmiş, Winkler aralık skoru %{num(100 * (1 - fin[chosen]['mean_interval_score_log'] / fin['split']['mean_interval_score_log']), 1)} iyileşmiştir.")
p(f"Stoper, bek, ön libero, merkez orta saha, on numara, kanat ve santrfor alt rolleri kaynak etiketlerinden alınmış; etiketi bulunmayan oyuncular için çok sınıflı lojistik regresyon kurulmuştur. Oyuncu bazında ayrılmış test kümesinde makro-F1 tam özelliklerle {num(full['holdout']['macro_f1'], 3)}, güncel kaynaklardaki kısıtlı özelliklerle {num(red['holdout']['macro_f1'], 3)} olarak ölçülmüştür.")
p(f"Kadro seçimi, alt rol slotları ve Bertsimas–Sim belirsizlik bütçesi Γ ile robust karma tamsayılı doğrusal programlama olarak modellenmiştir. Maliyet sapmaları konformal üst sınırlardan alınmıştır. Son test tarihlerinde yapılan geriye dönük denemede nominal planlarda gerçekleşen bütçe aşım oranı {pct(paired['forecast']['overrun_rate'])} iken Γ=2 ile {pct(paired['robust_g2']['overrun_rate'])}, Γ=5 ile {pct(paired['robust_g5']['overrun_rate'])} olmuş; tercih puanı kaybı sırasıyla %{num(paired['robust_g2']['score_loss_vs_forecast_pct'], 1)} ve %{num(paired['robust_g5']['score_loss_vs_forecast_pct'], 1)} düzeyinde kalmıştır. Model, oyun planına göre yetkinlik puanları ve oyuncular arası kimya ile çok amaçlı olarak genişletilmiş ve yerel bir web uygulamasında 2026/27 sezonu için kullanılabilir hâle getirilmiştir.")
p(f"Sistem, yerel bilgisayarda çalışan bir dil modeliyle doğal dilde soru sorulabilen bir asistanla tamamlanmıştır. Veriler normalize edilmiş ilişkisel bir SQLite veritabanında tutulmuştur. Asistan sayıları kendisi üretmemekte; veritabanını {_N_FIXED} sabit araçla ve salt okunur, denetimli SQL sorgularıyla sorgulamaktadır. Yanıttaki her sayı ve ad araç sonuçlarıyla otomatik denetlenmekte; kadro ve karşılaştırma yanıtları doğrudan araç sonucundan yazılmakta, yanıtın dili ayrıca kontrol edilmekte, sorun bulunursa yanıt bir kez düzeltilmektedir. {num(AE['summary']['questions'])} soruluk değerlendirmede araç seçimi doğruluğu {pct(AE['summary']['tool_accuracy'], 0)}, sayısal sadakat {pct(AE['summary']['numeric_faithfulness'])} olarak ölçülmüştür.")
h("ABSTRACT", new=True)
p(f"This thesis designs a decision support system for football scouting, market-value forecasting and budget-constrained squad planning. Ten seasons (2017/18–2026/27) of the five major European leagues were combined into {num(WEB['total_profiles'])} league-level player-season profiles and linked to dated market valuations under explicit information-time checks.")
p(f"A position-specific 90-day valuation model reduced mean absolute error on the same {num(overall['model']['rows'])} final-test observations from EUR {num(base_mae / 1e6, 3).replace(',', '.')} million (unchanged price) to EUR {num(model_mae / 1e6, 3).replace(',', '.')} million. Split, Mondrian, normalized and conformalized quantile regression (CQR) intervals were compared; a selection rule using only the calibration period chose CQR, which raised final-test coverage of the nominal 90% interval from {num(100 * fin['split']['coverage'], 1).replace(',', '.')}% to {num(100 * fin[chosen]['coverage'], 1).replace(',', '.')}% and improved the Winkler interval score.")
p(f"Detailed roles (centre-back, full-back, defensive, central and attacking midfielder, winger, centre-forward) were taken from source labels or estimated by a multinomial logistic classifier (held-out macro-F1 {num(full['holdout']['macro_f1'], 3).replace(',', '.')} with full and {num(red['holdout']['macro_f1'], 3).replace(',', '.')} with reduced features). Squad selection was formulated as a robust mixed-integer linear program with a Bertsimas–Sim budget of uncertainty. In an out-of-sample backtest, realized budget overruns fell from {num(100 * paired['forecast']['overrun_rate'], 1).replace(',', '.')}% for nominal plans to {num(100 * paired['robust_g2']['overrun_rate'], 1).replace(',', '.')}% with Γ=2 at a {num(paired['robust_g2']['score_loss_vs_forecast_pct'], 1).replace(',', '.')}% loss in preference score. The model was extended with game-plan competency scores and player chemistry, and the methods are available in a local web application for the 2026/27 season.")
p(f"The system is complemented by a natural-language assistant running on a local language model. The data are stored in a normalized relational SQLite database. The assistant does not generate numbers itself: it queries the database through {_N_FIXED_EN} fixed tools and through read-only, guarded SQL queries. Every number and name in an answer is checked automatically against the tool results, squad and comparison answers are written directly from the tool output, and the answer language is checked; an answer that fails a check is revised once. On a {num(AE['summary']['questions'])}-question evaluation, tool-selection accuracy was {num(100 * AE['summary']['tool_accuracy'], 0)}% and numeric faithfulness was {num(100 * AE['summary']['numeric_faithfulness'], 1).replace(',', '.')}%.")

# ================================================================= 1. GİRİŞ
setup_section(doc.add_section(WD_SECTION_START.NEW_PAGE), "decimal")
h("1. GİRİŞ")
p("Profesyonel futbolda oyuncu seçimi hem sportif hem finansal bir karar problemidir. Bir kulüp, sınırlı bütçeyle belirli mevki gereksinimlerini karşılayan ve oyun planına uyan oyuncuları bulmak zorundadır. Bu kararlar çoğu zaman gözlemci raporları, video incelemesi ve kamuya açık piyasa değeri tahminleriyle verilmektedir. Veri miktarı arttıkça, bu bilgilerin tutarlı biçimde birleştirilmesi ve belirsizliğin açıkça ifade edilmesi önem kazanmıştır.")
h("1.1. Problem Tanımı", 2)
p("Bu çalışmada ele alınan problem üç alt sorudan oluşmaktadır. Birincisi, bir oyuncunun kısa vadeli piyasa değerinin, karar anında bilinen bilgilerle ne kadar doğru öngörülebileceğidir. İkincisi, bu öngörünün belirsizliğinin istatistiksel olarak güvenilir bir aralıkla nasıl ifade edileceğidir. Üçüncüsü, belirsiz maliyetler altında mevki ve alt rol kısıtlarını sağlayan bir kadronun, bütçeyi aşma riskini kontrol ederek nasıl seçileceğidir.")
h("1.2. Amaç ve Araştırma Soruları", 2)
p("Çalışmanın amacı, veri kaynağını, yöntemini ve sınırlarını açıkça gösteren, yerel bilgisayarda çalışan bir karar destek sistemi tasarlamaktır. Bu amaçla aşağıdaki araştırma soruları belirlenmiştir:")
for text in (
    "AS1. Mevkiye özgü özellikler ve geçmiş fiyat bilgisi, 90 günlük piyasa değeri öngörüsünde fiyatı sabit tutan güçlü bir referansı geçebilir mi?",
    "AS2. Konformal yöntemler, zaman ayrımlı bir değerlendirmede hedeflenen %90 kapsama ne kadar yaklaşır ve hangi yapı daha bilgilendirici aralık verir?",
    "AS3. Sezon özeti istatistikleri, stoper/bek veya ön libero/on numara gibi alt rolleri ne doğrulukla ayırt edebilir?",
    "AS4. Konformal üst sınırlarla kurulan robust kadro modeli, gerçekleşen bütçe aşımını hangi tercih puanı kaybıyla azaltır?",
    "AS5. Yerel bir dil modeli, sabit araçlarla sınırlandırıldığında ve yanıtları otomatik denetlendiğinde, veritabanına sadık yanıtlar üretebilir mi?",
    "AS6. Oyun planına göre tanımlanan yetkinlik puanları ve oyuncular arası kimya, seçilen kadroyu nasıl değiştirir ve kimyanın bireysel puan açısından bedeli nedir?",
):
    p(text, 8)
h("1.3. Katkılar", 2)
p("Çalışmanın Matematik Mühendisliği açısından katkıları şunlardır: (i) bilgi zamanını koruyan, mevkiye özgü bir değer öngörüsü deney tasarımı; (ii) aynı nokta modeli üzerinde dört konformal aralık yapısının, son test kullanılmadan seçilen bir kuralla karşılaştırılması; (iii) kaynak etiketi ile istatistiksel sınıflandırıcıyı birlikte kullanan alt rol ataması; (iv) konformal aralıkların Bertsimas–Sim belirsizlik kümesine bağlandığı robust kadro modeli ve bu modelin gerçekleşmiş değerlerle geriye dönük testi; (v) tüm bunların kaynak türünü ve belirsizliği ayrı gösteren bir web arayüzünde birleştirilmesi; (vi) oyun planına göre yetkinlik puanları ve oyuncu kimyasını içeren çok amaçlı bir kadro modeli; (vii) normalize edilmiş ilişkisel bir veritabanı üzerinde, sayıları yalnız tanımlı araçlardan ve salt okunur SQL sorgularından alan, yanıtlarını otomatik sayı ve ad denetimi ile öz düzeltmeyle sınırlayan yerel bir dil modeli asistanının tasarımı ve ölçülmesi.")
p("Çalışma yeni bir öğrenme algoritması veya gerçek maç başarısını garanti eden bir sistem iddiasında bulunmamaktadır. Katkı, bilinen yöntemlerin bu karar probleminde nasıl birleştirildiği ve ölçülmüş deney sonuçlarıyla sınırlıdır.")
h("1.4. Tezin Yapısı", 2)
p("İkinci bölümde ilgili literatür özetlenmiştir. Üçüncü bölümde veri kaynakları ve ön işleme, dördüncü bölümde yöntemler ve matematiksel modeller açıklanmıştır. Beşinci bölümde sistemin mimarisi ve web uygulaması, altıncı bölümde yapay zekâ asistanının tasarımı ve değerlendirmesi sunulmuştur. Yedinci bölümde deneysel bulgular verilmiş, sekizinci bölümde sonuçlar tartışılmış ve öneriler sunulmuştur.")

# ================================================================= 2. LİTERATÜR
h("2. LİTERATÜR ÖZETİ", new=True)
p("Bu bölümde çalışmayla doğrudan ilişkili beş alan ele alınmıştır: oyuncu performansının ölçülmesi, piyasa değeri tahmini, oyuncu rolleri ile oyun tarzı, kadro optimizasyonu ve dil modellerinin araç kullanımı. Ayrıca öngörü belirsizliğinin dağılımdan bağımsız ifadesine ilişkin konformal yöntemler özetlenmiştir.")
h("2.1. Oyuncu Performansının Ölçülmesi", 2)
p(f"Pappalardo ve arkadaşlarının PlayeRank çalışması, oyuncu performansını çok boyutlu ve rolü gözeten bir çerçevede değerlendirmiştir {c('playerank')}. Bu yaklaşım, farklı mevkilerdeki oyuncuların aynı ölçütle sıralanmaması gerektiğini göstermesi bakımından bu çalışmadaki mevkiye özgü modelleme kararını desteklemektedir. Decroos ve arkadaşları ise VAEP yaklaşımıyla her top aksiyonunun gol olasılığına katkısını değerlemiştir {c('vaep')}. VAEP olay sırası ve saha konumu gerektirdiğinden, bu çalışmada kullanılan sezon özeti verisiyle doğrudan uygulanamamaktadır. Bu nedenle aksiyon değeri, piyasa değeri ve kadro tercih puanı ayrı kavramlar olarak ele alınmıştır.")
p("Kamuya açık futbol verisinde en yaygın biçim, oyuncunun sezon boyunca biriktirdiği sayımlardır: oynama süresi, gol, asist, şut, pas ve savunma aksiyonları. Bu sayımlar oyuncunun aldığı süreyle doğrudan büyüdüğünden, karşılaştırmalarda 90 dakika başına normalleştirme standart hâle gelmiştir. Normalleştirme farklı sürelerde oynayan oyuncuları karşılaştırılabilir kılar; ancak az dakikalı oyuncularda oranlar oynaklaşır ve aşırı değerler üretir. Bu çalışmada bu nedenle modellere en az dakika eşiğiyle girilmiş ve arayüzde düşük örneklem açıkça işaretlenmiştir.")
p("Beklenen gol (xG), bir şutun gole dönüşme olasılığını şutun konumu ve türü gibi özelliklerden tahmin eden bir ölçüttür. Bir oyuncunun xG toplamı, şans faktöründen arındırılmış bir hücum üretimi göstergesi olarak kullanılır. xG gibi olasılıksal ölçütler sezon özetlerine de girmiştir; ancak hesaplama yöntemi veri sağlayıcısına göre değiştiğinden farklı kaynakların xG değerleri birlikte kullanılmamalıdır. Bu çalışmada xG yalnız aynı kaynaktan gelen sezonlarda kullanılmış, xG bulunmayan güncel kaynakta sıfırla doldurulmamıştır.")
p("Sezon özetlerinin temel sınırı bağlam eksikliğidir: aynı sayıda kilit pas, topa çok sahip olan bir takımda ve kontra atak oynayan bir takımda farklı anlam taşır. Olay ve konum verisi bu bağlamı kısmen yakalar, fakat bu veriler genellikle ücretlidir ve kapsamı sınırlıdır. Bu tez, karar destek sisteminin kamuya açık sezon özetleriyle ne ölçüde kurulabileceğini incelemekte ve bu sınırı her bulguda ayrıca belirtmektedir.")
h("2.2. Piyasa Değeri ve Transfer Bedeli Tahmini", 2)
p(f"Herm ve arkadaşları, Transfermarkt topluluğunun piyasa değeri tahminlerinin gerçekleşen transfer bedellerini güçlü biçimde öngördüğünü göstermiştir {c('herm')}. Müller ve arkadaşları, beş büyük ligden 4.217 oyuncu ve altı sezonluk veriyle çok düzeyli regresyon kurarak veriye dayalı tahminlerin kalabalık tahminlerine yakın doğruluğa ulaşabileceğini ve onlara tamamlayıcı olabileceğini raporlamıştır {c('muller')}. McHale ve Holmes ise gelişmiş performans ölçütleri ve gradyan artırma modelleriyle transfer bedeli tahmininde doğrusal regresyona göre belirgin iyileşme elde etmiştir {c('mchale')}.")
p("Bu çalışmalar çoğunlukla değer düzeyini tahmin etmektedir. Bu tezde ise karar anında bilinen son fiyatın 90 gün sonraki değişimi öngörülmüştür. Bu tercih, fiyat düzeyinin büyük kısmını açıklayan geçmiş fiyatın referans olarak kullanılmasını ve modelin yalnız bu referansı geçtiği ölçüde değerli sayılmasını sağlamaktadır. Ayrıca değer tahminleri nokta değer olarak değil, belirsizlik aralığıyla birlikte sunulmuştur.")
p("Piyasa değerini belirleyen etkenler literatürde genel olarak dört grupta toplanmaktadır: oyuncunun yaşı ve gelişim evresi, mevkisi, performansı ve görünürlüğü (lig, kulüp, milli takım). Yaş etkisi doğrusal değildir; değer genellikle yirmili yaşların ortasına kadar artar, sonra düşer. Mevkiye göre de farklılık vardır: hücum oyuncularının değeri gol ve asistle güçlü ilişki gösterirken, savunma oyuncularında bu ilişki zayıftır. Bu gözlem, tek bir değer modeli yerine mevkiye özgü modellerin kurulmasının ve defans modelinden gol ve şut özelliklerinin çıkarılmasının gerekçesidir.")
p("Piyasa değeri ile transfer bedeli aynı kavram değildir. Transfer bedeli iki kulüp arasında pazarlıkla belirlenir ve sözleşme süresi, kulübün mali durumu ve alıcı sayısı gibi oyuncu dışı etkenlere bağlıdır. Piyasa değeri ise bir oyuncunun genel bir piyasada ne edebileceğine ilişkin bir tahmindir. Transfermarkt değerleri topluluk tarafından belirlendiğinden, zaman içinde kademeli olarak güncellenir; bu, değerin kısa vadede büyük ölçüde kendi geçmişiyle açıklanmasına yol açar. Finansal zaman serilerindeki rastgele yürüyüş referansına benzer biçimde, son değeri sabit tutan basit bir referansın güçlü olması bu nedenle şaşırtıcı değildir ve bir modelin değeri bu referansı geçmesiyle ölçülmelidir.")
h("2.3. Oyuncu Rolleri ve Oyun Tarzı", 2)
p(f"Decroos ve Davis, olay verisinden oyuncunun hangi bölgede hangi aksiyonları tercih ettiğini özetleyen “oyuncu vektörleri” önermiştir {c('playervectors')}. Aalbers ve Van Haaren, olay verisinden standart mevkinin ötesinde 21 oyuncu rolü tanımlamış ve uzman etiketleriyle denetimli sınıflandırma yapmıştır {c('aalbers')}. Bu tezde konum içeren olay verisi bulunmadığından, rol ayrımı sezon özeti istatistikleri üzerinden yapılmıştır. Bu durum özellikle sağ/sol ayrımı ve benzer istatistik izi bırakan roller için doğal bir sınırdır.")
p("Geleneksel mevki sınıfları (kaleci, defans, orta saha, forvet) oyuncunun sahadaki görevini kaba biçimde özetler. Aynı mevki içinde birbirinden çok farklı görevler bulunur: bir ön libero ile bir on numara aynı “orta saha” sınıfındadır, ancak birinin görevi top kazanmak, diğerininki şans yaratmaktır. Bu nedenle hem kadro planlamada hem benzer oyuncu aramada alt rol düzeyinde çalışmak gerekir. Alt rol etiketleri iki yoldan elde edilebilir: bir kaynağın atadığı etiketler veya istatistiklerden öğrenilen sınıflandırıcılar. Bu çalışmada ikisi birlikte kullanılmış, kaynağı bulunmayan oyuncular için sınıflandırıcı tahmini olasılığıyla birlikte gösterilmiştir.")
p("Denetimsiz yaklaşımda ise oyuncular istatistiklerine göre kümelenir ve kümeler sonradan yorumlanır. Bu yaklaşım önceden tanımlı rollere bağlı kalmadan oyun tarzı gruplarını ortaya çıkarabilir; ancak kümelerin sayısı ve anlamı veriye ve özellik seçimine duyarlıdır. Kümelerin kararlılığının ölçülmesi ve uzman yorumu olmadan taktik rol olarak adlandırılmaması bu nedenle önemlidir. Bu tezde kümeleme sonuçları “istatistiksel profil” olarak adlandırılmış ve benzer oyuncu aramasında yalnız uzaklık ölçüsü olarak kullanılmıştır.")
h("2.4. Kadro Seçimi ve Optimizasyon", 2)
p(f"Pantuso, futbol kadrosu oluşturma problemini oyuncu değerlerinin gelecekteki belirsizliğini senaryolarla modelleyen çok aşamalı stokastik programlama olarak formüle etmiştir {c('pantuso')}. Pantuso ve Hvattum ise performansı en büyüklerken finansal riski şans kısıtıyla sınırlayan bir model önermiştir {c('pantuso_cc')}. Bu yaklaşımlar belirsizliğin olasılık dağılımının bilindiğini veya senaryolarla temsil edilebildiğini varsaymaktadır.")
p("Bütçe kısıtı altında en değerli oyuncu kümesini seçmek, sırt çantası problemine benzeyen bir tamsayılı programlama problemidir. Mevki sayıları, aynı oyuncunun bir kez seçilmesi ve bütçe gibi kısıtlar eklendiğinde problem atama ve sırt çantası yapılarının birleşimine dönüşür. Bu tür problemler, oyuncu sayısı birkaç bin düzeyinde olduğunda modern karma tamsayılı çözücülerle saniyeler içinde optimal olarak çözülebilir. Kadro problemlerinin bir kısmı fantezi futbol oyunlarında da benzer biçimde ortaya çıkmakta ve kamuya açık örnek uygulamalarda tamsayılı programlamayla çözülmektedir.")
p("Belirsizliğin modellenmesinde üç ana yaklaşım vardır. Stokastik programlama belirsiz parametrelerin dağılımını veya senaryolarını kullanır ve beklenen değeri en iyiler. Şans kısıtlı programlama, kısıtın belirli bir olasılıkla sağlanmasını ister. Robust optimizasyon ise dağılım varsayımı yerine bir belirsizlik kümesi tanımlar ve kümenin her elemanı için uygunluk ister. Futbolda oyuncu değerlerinin dağılımını güvenilir biçimde tahmin etmek zor olduğundan, bu tezde dağılım yerine kalibre edilmiş aralıkları kullanan robust yaklaşım seçilmiştir.")
p(f"Robust optimizasyon ise belirsiz parametrelerin bir küme içinde değiştiğini varsayarak çözümün bu kümedeki her gerçekleşme için uygun kalmasını ister {c('bental')}. Bertsimas ve Sim, her parametreyi aynı anda en kötü değerine çeken aşırı muhafazakâr yaklaşım yerine, en fazla Γ parametrenin sapabildiği bir belirsizlik kümesi önermiş; bunun doğrusal bir karşılığının bulunduğunu ve tamsayılı problemlerde de kullanılabildiğini göstermiştir {c('bertsimas')}. Bu tezde belirsizlik kümesinin genişliği, dağılım varsayımı yapılmadan elde edilen konformal aralıklardan alınmıştır.")
h("2.5. Dağılımdan Bağımsız Öngörü Aralıkları", 2)
p(f"Konformal öngörü, değiştirilebilirlik varsayımı altında herhangi bir öngörü modelinin etrafında sonlu örneklemde geçerli kapsama sahip aralıklar kurar {c('vovk')}. Lei ve arkadaşları, regresyon için split konformal yöntemi ve yerel olarak ağırlıklandırılmış uzantısını incelemiştir {c('lei')}. Romano ve arkadaşları, kantil regresyonu {c('koenker')} ile konformal kalibrasyonu birleştiren CQR yöntemini önermiş ve değişken varyanslı verilerde daha kısa aralıklar elde etmiştir {c('romano')}. Gibbs ve Candès, verinin zamanla kaydığı durumlarda kapsamı koruyan uyarlamalı bir yöntem geliştirmiştir {c('gibbs')}. Angelopoulos ve Bates, bu alanı uygulamaya yönelik biçimde özetlemiştir {c('angelopoulos')}.")
p("Konformal öngörünün sağladığı garanti marjinaldir: aralıklar tüm gözlemler üzerinden ortalamada 1 − α kapsam sağlar, ancak belirli bir alt grupta (örneğin yüksek değerli oyuncularda) kapsam daha düşük olabilir. Bu sorunu azaltmak için kalibrasyonun gruplar içinde ayrı ayrı yapıldığı Mondrian konformal yöntem önerilmiştir; bu yöntemde her grup için ayrı bir kantil hesaplanır ve grup bazında kapsam sağlanır. Normalize ve kantil tabanlı yöntemler ise aralık genişliğini gözlemin özelliklerine göre uyarlayarak koşullu kapsama yaklaşmaya çalışır.")
p("Konformal garantinin temel varsayımı değiştirilebilirliktir: kalibrasyon ve test gözlemlerinin aynı dağılımdan geldiği ve sıralarının önemsiz olduğu kabul edilir. Zamana bağlı verilerde, özellikle piyasa koşullarının değiştiği durumlarda bu varsayım zayıflar. Bu tezin değer verisinde de transfer dönemleri, sezon sonu güncellemeleri ve piyasa genelindeki değer artışı nedeniyle dağılım zamanla kaymaktadır. Bu nedenle kapsam yalnız havuzlanmış olarak değil, hedef tarihine ve fiyat dilimine göre ayrıca raporlanmıştır.")
h("2.6. Dil Modelleri, Araç Kullanımı ve Halüsinasyon", 2)
p(f"Büyük dil modelleri, doğal dil sorularını anlama ve akıcı yanıt üretmede güçlüdür; ancak eğitim verisinde bulunmayan veya güncel olmayan bilgiyi doğru gibi sunabilirler. Ji ve arkadaşları, bu olguyu (halüsinasyon) doğal dil üretiminin farklı görevlerinde sınıflandırmış ve ölçme yöntemlerini derlemiştir {c('ji')}. Bu sorunu azaltmanın bir yolu, yanıtı dış bir bilgi kaynağına dayandırmaktır. Lewis ve arkadaşları, modelin yanıt üretmeden önce ilgili belgeleri getirip kullandığı RAG yaklaşımını önermiştir {c('rag')}.")
p(f"Bir başka yol, dil modelinin hesap makinesi, arama motoru veya veritabanı gibi araçları çağırmasıdır. Schick ve arkadaşları, modelin hangi aracı ne zaman çağıracağını kendi kendine öğrenebildiğini göstermiştir {c('toolformer')}. Yao ve arkadaşları, akıl yürütme adımlarını araç eylemleriyle dönüşümlü kullanan ReAct yaklaşımında, dış kaynaktan alınan gözlemlerin halüsinasyonu azalttığını raporlamıştır {c('react')}. Madaan ve arkadaşları ise modelin kendi çıktısına geri bildirim üretip yanıtını yinelemeli olarak düzelttiği Self-Refine yöntemini önermiştir {c('selfrefine')}.")
p(f"Doğal dildeki bir sorunun bir veritabanı sorgusuna (SQL) çevrilmesi de yoğun çalışılan bir problemdir. Yu ve arkadaşlarının Spider veri seti, modellerin daha önce görmediği şemalarda karmaşık SQL sorguları üretme becerisini ölçmek için yaygın bir ölçüt hâline gelmiştir {c('spider')}. Bu tür sistemlerde üretilen sorgunun yalnız doğruluğu değil, veriyi değiştirmemesi ve sistemi yormaması da önemlidir. Bu tezde serbest SQL, sabit araçların karşılayamadığı sayım ve gruplama soruları için ve yalnız okuma izniyle kullanılmıştır (Bölüm 6.5).")
p(f"Uzun yanıtların olgusal doğruluğunu ölçmek de ayrı bir araştırma konusudur. Min ve arkadaşları, yanıtı atomik olgulara ayırıp her birini bilgi kaynağıyla karşılaştıran FActScore ölçütünü önermiştir {c('factscore')}. Bu tezde benzer bir fikir sayısal iddialara uygulanmış; yanıttaki her sayının araç sonuçlarında karşılığı olup olmadığı otomatik olarak denetlenmiştir (Bölüm 6.7).")
h("2.7. Çalışmanın Konumu", 2)
table("Tablo 2.1 İlgili çalışmalar ve bu tezin konumu", ["Çalışma", "Problem", "Yöntem", "Belirsizlik"], [
    [f"Müller vd. {c('muller')}", "Piyasa değeri düzeyi", "Çok düzeyli regresyon", "Nokta tahmin"],
    [f"McHale ve Holmes {c('mchale')}", "Transfer bedeli", "Gradyan artırma", "Nokta tahmin"],
    [f"Pantuso {c('pantuso')}", "Kadro bileşimi", "Stokastik programlama", "Senaryo dağılımı"],
    [f"Pantuso ve Hvattum {c('pantuso_cc')}", "Transfer kararı", "Şans kısıtlı model", "Olasılık kısıtı"],
    ["Bu çalışma", "90 günlük değer, alt rol, kadro, doğal dil sorgu", "HGB/Ridge, CQR, robust MILP, araç çağıran yerel LLM", "Konformal aralık + Γ kümesi; sayı denetimi"],
], [3.6, 3.6, 4.2, 3.6])
p("Tablo 2.1’de görüldüğü gibi, bu tezin ayırt edici yönü değer öngörüsünün belirsizliğini kalibre edilmiş bir aralıkla ölçmesi ve bu aralığı doğrudan kadro optimizasyonunun belirsizlik kümesi olarak kullanmasıdır. Bunun bir yöntem yeniliği değil, bilinen yöntemlerin bu karar probleminde birleştirilmesi olduğu vurgulanmalıdır.")

# ================================================================= 3. VERİ
h("3. VERİ SETLERİ VE ÖN İŞLEME", new=True)
p("Bu bölümde kullanılan kaynaklar, kimlik eşleştirme, eksik verinin işlenmesi ve alt rol etiketlerinin kaynağı açıklanmıştır. Tüm kaynak dosyaları sürüm ve SHA-256 özetleriyle sabitlenmiştir.")
h("3.1. İstatistik Kaynakları", 2)
p(f"2017/18–2023/24 istatistikleri FBref kökenli çok sezonlu Kaggle arşivinden {c('fbref')}, 2024/25, 2025/26 ve 2026/27 istatistikleri ise H. Sidorowicz tarafından paylaşılan sürümlerden alınmıştır {c('s2425', 's2526', 's2627')}. Bu kaynaklar aynı tarihte güncellenen tek bir veri tabanı olarak varsayılmamıştır.")
table("Tablo 3.1 Veri kapsamı", ["Gösterge", "Değer"], [
    ["Ligler", "Premier League, La Liga, Serie A, Bundesliga, Ligue 1"],
    ["Dönem", "2017/18–2026/27, 10 sezon"],
    ["Kaynak kulüp-sezon kaydı", num(WEB["source_records"])],
    ["Lig bazlı oyuncu-sezon profili", num(WEB["total_profiles"])],
    ["2026/27 güncel profil", "2.210 profil, 2.190 geçici oyuncu kimliği"],
    ["2026/27 kaynak güncelleme tarihi", "20 Ekim 2026"],
], [6, 9])
p("Aynı oyuncu, sezon ve lig içindeki kulüp kayıtlarında sayım değişkenleri toplanmış; oranlar toplam pay ve paydadan yeniden hesaplanmıştır. Sayımlar için 90 dakika başına dönüşüm uygulanmıştır. Güncel kaynaklarda xG, ilerletici pas, kilit pas, toplam müdahale ve uzaklaştırma alanları bulunmamaktadır. Bu alanlar sıfır kabul edilmemiş, eksik olarak saklanmıştır.")
figure("veri_akisi.png", "Şekil 3.1 Kaynak veriden oyuncu profiline işleme akışı")
h("3.2. Piyasa Değerleri ve Kimlik Eşleştirme", 2)
p(f"Tarihli piyasa değerleri Transfermarkt kökenli veri setinin v679 sürümünden alınmıştır {c('tm')}. Kopyada 50.149 oyuncu ve 656.301 değer kaydı bulunmakta, en yeni değer tarihi 12 Haziran 2026’dır. Veri sağlayıcısı güncellemelerin durdurulduğunu açıklamıştır {c('tmpause')}. Bu nedenle arşivdeki değerler “güncel doğrulanmış değer” olarak sunulmamıştır.")
p("İstatistik kaynağında ortak kalıcı kimlik bulunmadığından ad (Unicode normalleştirmesi ile) ve doğum yılıyla geçici kimlik oluşturulmuştur. Piyasa değeri kaynağına yalnız tekil ve kesin ad–doğum yılı eşleşmesiyle bağlanılmıştır. 2026/27 için 2.190 geçici kimliğin 1.761’i (%80,41) bu kuralla eşleşmiştir.")
h("3.3. Alt Rol Etiketleri", 2)
p(f"Transfermarkt oyuncu dosyasındaki alt mevki alanı (sub_position) on üç değer içermektedir. Bu değerler Tablo 3.2’deki yedi saha oyuncusu alt rolüne indirgenmiştir. Sol ve sağ bek tek bir “bek” sınıfında birleştirilmiş, taraf bilgisi ayrı bir öznitelik olarak korunmuştur. Bu etiket, Haziran 2026 anlık görüntüsüdür; oyuncunun her sezondaki taktik rolünü göstermez.")
table("Tablo 3.2 Kaynak alt mevkilerinin alt rol sınıflarına eşlenmesi", ["Alt rol", "Kaynak etiketleri", "Eğitim örneği"], [
    ["Stoper (CB)", "Centre-Back", num(SUB["class_counts"]["CB"])],
    ["Bek (FB)", "Left-Back, Right-Back", num(SUB["class_counts"]["FB"])],
    ["Ön libero (DM)", "Defensive Midfield", num(SUB["class_counts"]["DM"])],
    ["Merkez orta saha (CM)", "Central Midfield", num(SUB["class_counts"]["CM"])],
    ["On numara (AM)", "Attacking Midfield", num(SUB["class_counts"]["AM"])],
    ["Kanat (W)", "Left/Right Winger, Left/Right Midfield", num(SUB["class_counts"]["W"])],
    ["Santrfor (ST)", "Centre-Forward, Second Striker", num(SUB["class_counts"]["ST"])],
], [4.2, 7.4, 3.4])

exec(compile((ROOT / "scripts/thesis_ext_data_method.py").read_text(encoding="utf-8"), "thesis_ext_data_method.py", "exec"), {**globals(), "SECTION": "data"})
exec(compile((ROOT / "scripts/thesis_ch_style_chemistry.py").read_text(encoding="utf-8"), "thesis_ch_style_chemistry.py", "exec"), {**globals(), "SECTION": "data"})

# ================================================================= 4. YÖNTEM
h("4. YÖNTEM VE MATEMATİKSEL MODELLER", new=True)
p("Sistem dört matematiksel bileşenden oluşmaktadır: mevkiye özgü değer öngörüsü, konformal öngörü aralıkları, alt rol sınıflandırması ve robust kadro optimizasyonu. Şekil 4.1 bileşenlerin görevlerini özetlemektedir.")
figure("model_mimarisi.png", "Şekil 4.1 Sistemde öğrenme ve optimizasyon bileşenlerinin görevleri")
h("4.1. Mevkiye Göre Değer Öngörüsü", 2)
p("Karar tarihi s ve hedef tarihi t = s + 90 gün olmak üzere, i oyuncusunun s tarihine kadar bilinen son kaynak değeri Vᵢ(s) ile gösterilmiştir. Hedef, Eşitlik (4.1)’deki logaritmik değişimdir.")
equation("dᵢ = ln(1 + Vᵢ(t)) − ln(1 + Vᵢ(s))", "4.1")
p(f"Her mevki ailesi (kaleci, defans, orta saha, forvet) için ayrı aday modeller kurulmuştur: fiyatı sabit tutma, Ridge regresyonu {c('ridge')} ve histogram tabanlı gradyan artırma {c('hgb')}. Adaylar yaş, lig, oynama süresi, fiyat geçmişi ve yalnız ilgili mevkiye uygun performans özellikleriyle beslenmiştir. Defans modeline gol, asist ve şut verilmemiştir. Ön işlem parametreleri yalnız eğitim döneminden öğrenilmiş {c('pitfalls')}, aday seçimi ayrı bir dönemde yapılmıştır. Ridge kaybı Eşitlik (4.2), gradyan artırmanın eklemeli yapısı Eşitlik (4.3) ile verilmiştir.")
equation("En küçükle  Σᵢ (yᵢ − β₀ − xᵢᵀβ)² + λ Σⱼ βⱼ²", "4.2")
equation("Fₘ(x) = Fₘ₋₁(x) + η hₘ(x)", "4.3")
table("Tablo 4.1 Değer modeli için zaman ayrımı", ["Aşama", "Hedef tarihleri", "Gözlem"], [
    ["Eğitim", "Ekim 2018 – Temmuz 2023", num(VALUE["phase_counts"]["training"]["rows"])],
    ["Aday seçimi", "Ekim 2023 – Nisan 2024", num(VALUE["phase_counts"]["selection"]["rows"])],
    ["Aralık kalibrasyonu", "Temmuz 2024 – Temmuz 2025", num(VALUE["phase_counts"]["calibration"]["rows"])],
    ["Son değerlendirme", "Ekim 2025, Ocak ve Nisan 2026", num(VALUE["phase_counts"]["evaluation"]["rows"])],
], [4.2, 7.4, 3.4])
figure("zaman_ayrimi.png", "Şekil 4.2 Değer deneyinde zaman ayrımı ve 90 günlük karar ufku")
h("4.2. Konformal Öngörü Aralıkları", 2)
p(f"f(x), değer modelinin log(1+EUR) ölçeğindeki nokta öngörüsü olsun. Kalibrasyon kümesi {{(xⱼ, yⱼ)}}ⱼ₌₁ⁿ üzerinde her yöntem bir uyumsuzluk skoru Sⱼ tanımlar. Değiştirilebilirlik varsayımı altında, Eşitlik (4.4)’teki sonlu örneklem düzeltmeli kantille kurulan aralık, yeni bir gözlem için en az 1 − α marjinal kapsam sağlar {c('vovk', 'lei')}.")
equation("q̂ = S₍ₖ₎,   k = ⌈(n + 1)(1 − α)⌉", "4.4")
p("Burada S₍ₖ₎ sıralanmış skorların k’ıncısıdır. Bu çalışmada α = 0,10 alınmış ve dört skor yapısı karşılaştırılmıştır:")
for text in (
    "Split konformal: Sⱼ = |yⱼ − f(xⱼ)|; aralık f(x) ± q̂. Her mevki için tek yarıçap kullanır; değer modelinin ilk aralık yapısıdır.",
    "Mondrian konformal: Aynı skor, karar anındaki fiyat diliminin oluşturduğu gruplarda ayrı ayrı kalibre edilir. Dilim sınırları yalnız eğitim verisinden belirlenmiştir.",
    "Normalize konformal: Sⱼ = |yⱼ − f(xⱼ)| / σ(xⱼ); aralık f(x) ± q̂·σ(x). σ(x), yalnız eğitim dönemiyle yeniden kurulan modelin seçim dönemindeki mutlak artıklarına uydurulan bir gradyan artırma modelidir.",
    f"Konformal kantil regresyonu (CQR): q_lo(x) ve q_hi(x), α/2 ve 1 − α/2 kantilleri için kantil kaybıyla {c('koenker')} eğitilmiş gradyan artırma modelleridir. Skor ve aralık Eşitlik (4.5)’te verilmiştir {c('romano')}.",
):
    p("• " + text, 8)
equation("Sⱼ = max{q_lo(xⱼ) − yⱼ, yⱼ − q_hi(xⱼ)},   C(x) = [q_lo(x) − q̂, q_hi(x) + q̂]", "4.5")
p(f"Her yöntemin ayrıca yalnız son iki kalibrasyon tarihini kullanan “yakın dönem” sürümü denenmiştir; bu, zaman içindeki kaymaya karşı basit bir uyarlamadır {c('gibbs')}. Aralıkların kalitesi kapsam ve Winkler aralık skoruyla ölçülmüştür {c('gneiting')}. [l, u] aralığı ve gerçekleşen y için skor Eşitlik (4.6)’dadır; düşük değer daha iyidir ve dar ama sık ıskalayan aralıklar cezalandırılır.")
equation("IS_α(l, u; y) = (u − l) + (2/α)(l − y)·1{y < l} + (2/α)(y − u)·1{y > u}", "4.6")
p("Seçim kuralı, son test sonuçlarına bakılmadan şöyle tanımlanmıştır: kalibrasyon döneminin ilk üç tarihiyle kalibre edilen aralıklar son iki tarihte puanlanır; havuzlanmış kapsamı en az %88 olan yöntemler arasından ortalama aralık skoru en düşük olan seçilir. Seçilen yöntem tüm kalibrasyon dönemiyle yeniden kalibre edilerek son testte raporlanır.")
h("4.3. Alt Rol Sınıflandırması", 2)
p(f"Kaynak etiketi bulunmayan oyuncular için çok sınıflı lojistik regresyon {c('logreg')} ve gradyan artırma sınıflandırıcısı, ana mevki ailesine göre çoğunluk sınıfı referansıyla karşılaştırılmıştır. Lojistik regresyonda K sınıf için olasılıklar Eşitlik (4.7)’deki softmax fonksiyonuyla verilir.")
equation("P(r = k | z) = exp(w_kᵀz + b_k) / Σₗ exp(w_lᵀz + b_l)", "4.7")
p("Özellikler, 90 dakika başına sayımların log(1 + x) dönüşümleri, pas isabeti ve kaynakta listelenen mevki aileleridir. İki özellik kümesi ayrı değerlendirilmiştir: 2017/18–2024/25 kaynaklarındaki on beş alanlı tam küme ve güncel kaynaklarda da bulunan altı alanlı kısıtlı küme (gol, asist, penaltısız gol, şut, kazanılan müdahale, top kesme). Eğitim 2021/22–2024/25 sezonlarındaki en az 600 dakikalı profillerle yapılmış; kaynak oyuncu kimliklerinin %20’si hiçbir seçimde kullanılmadan ayrılmıştır. Model seçimi oyuncu gruplu beş katlı çapraz doğrulamada makro-F1 ile yapılmıştır.")
h("4.4. Alt Rol Tercih Puanı", 2)
p("Kadro modelindeki tercih puanı, aynı sezon ve aynı alt roldeki referans gruba göre orta sıra yüzdeliklerinin insan tarafından belirlenen ağırlıklarla toplamıdır (Eşitlik 4.8). Burada r, i oyuncusunun alt rolü; G_r, aynı sezonda r alt rolünde oynayan referans oyuncuların kümesi; x_jf, j oyuncusunun f metriğindeki 90 dakika başına değeri ve w_rf, r rolünde f metriğine verilen ağırlıktır. |A| gösterimi A kümesinin eleman sayısıdır; dolayısıyla F_rf(x), referans gruptaki oyuncuların x değerinden küçük olanlarının oranına, x’e eşit olanların yarısının eklenmesiyle bulunur (orta sıra yüzdeliği). Eşitlerin yarım sayılması, aynı değere sahip oyuncuların aynı yüzdeliği almasını sağlar. Yalnız güncel kaynaklarda da bulunan alanlar kullanılmış, her alt role %20 oynama süresi ağırlığı verilmiştir. Bu puan öğrenilmiş kalite veya gelecek performans tahmini değildir.")
equation("qᵢ = 100 · Σ_f w_rf · F_rf(x_if),   F(x) = (#{a < x} + 0,5 · #{a = x}) / N", "4.8")
h("4.5. Robust Kadro Optimizasyonu", 2)
p("i ∈ I aday oyuncu, s ∈ S slot türü (kaleci, stoper, sol/sağ bek, ön libero, merkez orta saha, on numara, sol/sağ kanat, santrfor) ve nₛ dizilişin gerektirdiği oyuncu sayısı olsun. xᵢₛ ikili değişkeni oyuncunun slota atanmasını, yᵢ = Σₛ xᵢₛ oyuncunun seçilmesini gösterir. Aynı kişi birden fazla lig profiliyle aday olabildiğinden, p kişisine ait profillerin kümesi I_p ile gösterilmiştir. Nominal model Eşitlik (4.9)–(4.12) ile verilmiştir; Eşitlik (4.11) bir oyuncunun en fazla bir slota atanmasını ve aynı kişinin kadroya en fazla bir kez girmesini sağlar.")
equation("En büyükle  Σᵢ Σₛ qᵢₛ xᵢₛ", "4.9")
equation("Σᵢ xᵢₛ = nₛ   her s slotu için", "4.10")
equation("Σₛ xᵢₛ ≤ 1;  aynı yerel ve kaynak kimliğine ait profiller için Σ yᵢ ≤ 1", "4.11")
equation("Σᵢ cᵢ yᵢ ≤ B,   xᵢₛ ∈ {0, 1}", "4.12")
p("Slot uygunluğu alt role göre tanımlanmıştır; taraf bilgisi biliniyorsa oyuncu yalnız o taraftaki slota yerleşebilir. Komşu bir role yerleşen oyuncu (örneğin merkez orta saha slotundaki on numara) puanının %85’ini alır.")
p(f"Maliyet belirsizliği için cᵢ nominal maliyet (90 günlük öngörü), dᵢ = uᵢ − cᵢ ise konformal üst sınır uᵢ ile öngörü arasındaki fark olarak alınmıştır. Bertsimas–Sim yaklaşımında bütçe kısıtı, en fazla Γ oyuncunun maliyetinin üst sınıra çıktığı her durumda sağlanmalıdır {c('bertsimas')}:")
equation("Σᵢ cᵢ yᵢ + max { Σ(i∈S) dᵢ yᵢ : S ⊆ I, |S| ≤ Γ } ≤ B", "4.13")
p("İç en büyükleme problemi y sabitken doğrusal bir programdır; dualite ile Eşitlik (4.13), z ≥ 0 ve pᵢ ≥ 0 yardımcı değişkenleriyle Eşitlik (4.14)’teki doğrusal kısıtlara eşdeğerdir. Böylece model karma tamsayılı doğrusal program olarak kalır.")
equation("Σᵢ cᵢ yᵢ + Γ z + Σᵢ pᵢ ≤ B,   z + pᵢ ≥ dᵢ yᵢ,   z, pᵢ ≥ 0", "4.14")
p(f"Γ = 0 nominal modeli, Γ ≥ 11 ise her oyuncunun üst sınırda olduğu kutu (box) modelini verir. Problem SciPy MILP arayüzü {c('milp')} ile çözülmüş ve çözüm; slot sayıları, kimlik tekilliği ve en kötü durum maliyeti açısından ayrıca doğrulanmıştır. Küçük örneklerde kaba kuvvet aramasıyla elde edilen optimumla karşılaştırma yapılmıştır.")

h("4.6. İstatistiksel Profil ve Benzer Oyuncu Arama", 2)
p(f"Gözlemcilerin benzer oyuncu araması için tarihsel sezonlarda dokuz özellikli (şut, kilit pas, ilerletici pas ve taşıma, pas denemesi, pas isabeti, müdahale, top kesme, uzaklaştırma) istatistiksel profil modeli kurulmuştur. Defans, orta saha ve forvet için K-means {c('kmeans')} ve diyagonal kovaryanslı Gauss karışım modeli {c('gmm')} k = 2, 3, 4 adaylarıyla karşılaştırılmış; seçim doğrulama dönemi silhouette değeriyle yapılmış, kararlılık oyuncu bazlı yeniden örneklemede düzeltilmiş Rand indeksiyle ölçülmüştür {c('clustereval')}. K-means amacı Eşitlik (4.15)’te verilmiştir.")
equation("En küçükle  Σᵢ ‖zᵢ − μ_c(i)‖²", "4.15")
fams = PROF["families"]
p(f"Her üç ailede iki kümeli K-means seçilmiştir. Son dönem silhouette değerleri defans, orta saha ve forvette sırasıyla {num(fams['DF']['evaluation_silhouette'], 3)}, {num(fams['MF']['evaluation_silhouette'], 3)} ve {num(fams['FW']['evaluation_silhouette'], 3)}; bootstrap ARI ortalamaları {num(fams['DF']['bootstrap_ari_mean'], 3)}, {num(fams['MF']['bootstrap_ari_mean'], 3)} ve {num(fams['FW']['bootstrap_ari_mean'], 3)} bulunmuştur. Kümeler uzman tarafından doğrulanmış taktik roller değil, istatistiksel profillerdir. Benzer oyuncular aynı aile içinde standartlaştırılmış özellik uzayındaki Öklid uzaklığıyla sıralanır. Güncel kaynaklarda dokuz özelliğin tamamı bulunmadığından bu model 2025/26 ve 2026/27 sezonlarına uygulanmamıştır.")

exec(compile((ROOT / "scripts/thesis_ext_data_method.py").read_text(encoding="utf-8"), "thesis_ext_data_method.py", "exec"), {**globals(), "SECTION": "method"})
exec(compile((ROOT / "scripts/thesis_ch_style_chemistry.py").read_text(encoding="utf-8"), "thesis_ch_style_chemistry.py", "exec"), {**globals(), "SECTION": "method"})

# ================================================================= 5–6. SİSTEM TASARIMI VE ASİSTAN
exec(compile((ROOT / "scripts/thesis_ch_system_assistant.py").read_text(encoding="utf-8"), "thesis_ch_system_assistant.py", "exec"))

# ================================================================= 7. BULGULAR
h("7. DENEYSEL BULGULAR", new=True)
p("Bu bölümde değer modeli, konformal aralıklar, alt rol sınıflandırması ve robust kadro deneylerinin sonuçları sunulmuştur. Asistanın değerlendirmesi Bölüm 6.9’da verilmiştir. Tüm tablolar kayıtlı deney dosyalarından üretilmiştir.")
h("7.1. Değer Öngörüsü", 2)
fam_rows = []
for fam, label in (("GK", "Kaleci"), ("DF", "Defans"), ("MF", "Orta saha"), ("FW", "Forvet")):
    r = VALUE["families"][fam]["delta"]
    fam_rows.append([label, r["selected_candidate"], num(r["evaluation"]["rows"]), mn(r["evaluation"]["mae_eur"], 3), mn(r["persistence_evaluation"]["mae_eur"], 3)])
fam_rows.append(["Toplam", "—", num(overall["model"]["rows"]), mn(model_mae, 3), mn(base_mae, 3)])
table("Tablo 7.1 Mevkiye göre son test hataları (milyon EUR)", ["Mevki", "Seçilen aday", "n", "Model MAE", "Referans MAE"], fam_rows, [3, 3.6, 2.2, 3, 3.2])
ci = overall["bootstrap"]["model_minus_persistence_mae_eur_ci95"]
p(f"Aynı {num(overall['model']['rows'])} gözlemde MAE, fiyatı sabit tutma referansında {mn(base_mae, 3)} milyon EUR, modelde {mn(model_mae, 3)} milyon EUR bulunmuştur (%{num(100 * gain, 1)} azalma). Oyuncu bazlı 200 bootstrap tekrarıyla model eksi referans farkının %95 aralığı {mn(ci[0], 3)} ile {mn(ci[1], 3)} milyon EUR’dur. AS1 bu nedenle olumlu yanıtlanmıştır; ancak Tablo 7.2’de görüldüğü gibi Ocak 2026 tarihinde model referansın biraz gerisinde kalmıştır.")
table("Tablo 7.2 Hedef tarihine göre son test hataları (milyon EUR)", ["Hedef tarihi", "n", "Model MAE", "Referans MAE"],
      [[d, num(v["model"]["rows"]), mn(v["model"]["mae_eur"], 3), mn(v["persistence"]["mae_eur"], 3)] for d, v in VALUE["evaluation_by_date"].items()], [4, 3, 4, 4])
figure("mevki_mae.png", "Şekil 7.1 Mevkiye göre model ve sabit fiyat referansının MAE karşılaştırması")
h("7.2. Konformal Aralıklar", 2)
names = {"split": "Split", "mondrian": "Mondrian", "normalized": "Normalize", "cqr": "CQR"}
crow = []
for k in ("split", "mondrian", "normalized", "cqr", "split_recent", "mondrian_recent", "normalized_recent", "cqr_recent"):
    label = names[k.replace("_recent", "")] + (" (son 2 tarih)" if k.endswith("_recent") else "") + (" ✓" if k == chosen else "")
    crow.append([label, pct(bt[k]["coverage"]), num(bt[k]["mean_interval_score_log"], 3), pct(fin[k]["coverage"]), num(fin[k]["mean_interval_score_log"], 3), mn(fin[k]["median_width_eur"], 2)])
table("Tablo 7.3 Konformal yöntemlerin geriye dönük test ve son test sonuçları", ["Yöntem", "GT kapsam", "GT skor", "Son test kapsam", "Son test skor", "Medyan genişlik (mn €)"], crow, [3.8, 2, 1.8, 2.4, 2.2, 2.8], 10)
p(f"Tablo 7.3’te GT, kalibrasyon dönemi içindeki geriye dönük testi göstermektedir. Tüm yöntemler %88 kapsam koşulunu sağlamış; en düşük aralık skoruyla {names[chosen.replace('_recent', '')]} seçilmiştir. Son testte seçilen yöntemin kapsamı {pct(fin[chosen]['coverage'])}, split yönteminin {pct(fin['split']['coverage'])} olmuştur. Aralık skoru {num(fin['split']['mean_interval_score_log'], 3)} değerinden {num(fin[chosen]['mean_interval_score_log'], 3)} değerine düşmüştür. Oyuncu bazlı 500 bootstrap tekrarında kapsam farkının %95 aralığı +{num(100 * cb['coverage_difference_ci95'][0], 1)} ile +{num(100 * cb['coverage_difference_ci95'][1], 1)} puan, skor farkının aralığı {num(cb['interval_score_difference_ci95'][0], 3)} ile {num(cb['interval_score_difference_ci95'][1], 3)} arasındadır. Bedel olarak medyan aralık genişliği yaklaşık %{num(100 * (fin[chosen]['median_width_eur'] / fin['split']['median_width_eur'] - 1), 0)} artmıştır.")
figure("konformal_kapsam.png", "Şekil 7.2 Fiyat dilimine göre son test kapsamı: split ve CQR")
cond = CONF["conditional"]
tier_min = lambda name: min(v["coverage"] for v in cond[name]["by_price_tier"].values())
tier_max = lambda name: max(v["coverage"] for v in cond[name]["by_price_tier"].values())
p(f"Şekil 7.2, tek yarıçaplı split aralığının düşük fiyatlı oyuncularda kapsamı düşürüp yüksek fiyatlılarda gereksiz genişlediğini göstermektedir: fiyat dilimlerinde kapsam {pct(tier_min('split'))}–{pct(tier_max('split'))} aralığına yayılmaktadır. CQR’de bu aralık {pct(tier_min(chosen))}–{pct(tier_max(chosen))} düzeyine daralmıştır. Bu, kantil modellerinin oyuncunun özelliklerine göre asimetrik ve uyarlanabilir aralık üretmesinden kaynaklanmaktadır.")
table("Tablo 7.4 Hedef tarihine göre son test kapsamı", ["Hedef tarihi", "n", "Split", names[chosen.replace('_recent', '')]],
      [[d, num(v["rows"]), pct(v["coverage"]), pct(cond[chosen]["by_target_date"][d]["coverage"])] for d, v in cond["split"]["by_target_date"].items()], [4, 3, 4, 4])
p("Tablo 7.4’te Ekim 2025 ve Nisan 2026 tarihlerinde kapsamın %90’ın altında kaldığı görülmektedir. Kalibrasyon ve test dönemleri arasında piyasanın kayması değiştirilebilirlik varsayımını zayıflatmaktadır. Bu nedenle AS2’nin yanıtı şöyledir: CQR hedef kapsama belirgin biçimde yaklaşmış ve aralıkları daha bilgilendirici kılmıştır, fakat zamana göre kapsam garantisi sağlanamamıştır.")
p("Arda Güler örneğinde, 5 Haziran 2026 tarihli 90 milyon EUR kaynak değeriyle 90 günlük öngörü 102,7 milyon EUR’dur. Önceki split aralığı 73,5–143,4 milyon EUR iken CQR aralığı 70,9–119,3 milyon EUR olmuştur. Yüksek değerli oyuncularda fiyatın oransal olarak daha az değişmesi, üst sınırın daralmasına yol açmıştır.")
h("7.3. Alt Rol Sınıflandırması", 2)
rows = []
for label, item in (("Tam özellik", full), ("Kısıtlı özellik", red)):
    for cand in ("majority_by_family", "logistic", "hgb"):
        cv = item["cv_macro_f1_by_candidate"][cand]
        rows.append([label, {"majority_by_family": "Mevki çoğunluğu", "logistic": "Lojistik regresyon", "hgb": "Gradyan artırma"}[cand], num(cv["macro_f1"], 3), num(cv["balanced_accuracy"], 3)])
table("Tablo 7.5 Alt rol sınıflandırıcılarının çapraz doğrulama sonuçları", ["Özellik kümesi", "Aday", "Makro-F1", "Dengeli doğruluk"], rows, [3.6, 4.4, 3.3, 3.7])
p(f"Her iki özellik kümesinde de çapraz doğrulamada lojistik regresyon seçilmiştir. Ayrılmış {num(SUB['holdout_players'])} oyuncunun {num(full['holdout']['rows'])} profilinde makro-F1 tam özelliklerle {num(full['holdout']['macro_f1'], 3)} (doğruluk {pct(full['holdout']['accuracy'])}), kısıtlı özelliklerle {num(red['holdout']['macro_f1'], 3)} (doğruluk {pct(red['holdout']['accuracy'])}) bulunmuştur. Mevki çoğunluğu referansının makro-F1 değeri ise {num(full['holdout_majority_baseline']['macro_f1'], 3)} olarak kalmıştır.")
figure("altrol_karisiklik.png", "Şekil 7.3 Ayrılmış oyuncularda alt rol karışıklık matrisi (satır yüzdesi, tam özellik)", 12)
p(f"Şekil 7.3’te stoper ve bek sınıfları yüksek doğrulukla ayrılmaktadır. En çok karışan çiftler ön libero ile merkez orta saha ve on numara ile kanattır. Bu rollerin sezon özetlerinde benzer istatistik izi bırakması ve konum verisinin bulunmaması bu sonucun başlıca nedenidir. AS3 için yanıt, ana alt rol ayrımının mümkün olduğu, ancak orta saha içi ayrımların sezon özetleriyle sınırlı kaldığıdır. 2026/27 sezonunda alt rol temeli şöyledir: kaynak etiketi {num(cur26.get('transfermarkt_snapshot', 0))}, tam sınıflandırıcı {num(cur26.get('classifier_full', 0))}, kısıtlı sınıflandırıcı {num(cur26.get('classifier_reduced', 0))}, kaleci {num(cur26.get('listed_goalkeeper', 0))} profil.")
h("7.4. Robust Kadro Optimizasyonunun Geriye Dönük Testi", 2)
p(f"Son test hedef tarihlerinin (Ekim 2025, Ocak 2026, Nisan 2026) her biri için karar 90 gün önce verilmiş gibi kurulmuştur. Aday havuzu, hedef tarihte yeni değer kaydı bulunan, 2024/25’te en az 900 dakika oynayan oyunculardan oluşmuştur ({', '.join(num(v) for v in ROB['pool_sizes'].values())} oyuncu). Maliyet olarak karar anındaki son fiyat veya değer modelinin öngörüsü, sapma olarak CQR üst sınırı ile öngörü farkı kullanılmıştır. Kadronun gerçekleşen maliyeti hedef tarihteki kaynak değerlerinin toplamıdır. 4-3-3 alt rollü dizilişte beş bütçe (30, 60, 100, 150, 250 milyon EUR) ile tüm ligler ve tek tek ligler birlikte 90 senaryo oluşturulmuştur.")
rob_rows = []
for k, label in (("last_price", "Son fiyat (Γ=0)"), ("forecast", "Öngörü (Γ=0)"), ("robust_g1", "Robust Γ=1"), ("robust_g2", "Robust Γ=2"), ("robust_g3", "Robust Γ=3"), ("robust_g5", "Robust Γ=5"), ("robust_g11", "Kutu (Γ=11)")):
    s = ROB["summary"][k]
    rob_rows.append([label, pct(paired[k]["overrun_rate"]), num(paired[k]["mean_score"], 1), "%" + num(paired[k]["score_loss_vs_forecast_pct"], 2), mn(s["mean_overrun_eur_when_over"], 2)])
table(f"Tablo 7.6 Ortak {num(n_common)} senaryoda bütçe aşımı ve tercih puanı", ["Strateji", "Aşım oranı", "Ortalama puan", "Puan kaybı", "Aşım tutarı (mn €)"], rob_rows, [3.8, 2.6, 3, 2.6, 3])
p(f"Tablo 7.6’daki son sütun, aşım gerçekleşen senaryolardaki ortalama aşım tutarıdır. Nominal öngörü planlarında gerçekleşen maliyet, senaryoların {pct(paired['forecast']['overrun_rate'])} oranında bütçeyi aşmıştır. Bu oran Γ=2 ile {pct(paired['robust_g2']['overrun_rate'])}, Γ=5 ile {pct(paired['robust_g5']['overrun_rate'])} düzeyine inmiş, kutu modelinde hiç aşım olmamıştır. Buna karşılık tercih puanı kaybı sırasıyla %{num(paired['robust_g2']['score_loss_vs_forecast_pct'], 1)}, %{num(paired['robust_g5']['score_loss_vs_forecast_pct'], 1)} ve %{num(paired['robust_g11']['score_loss_vs_forecast_pct'], 1)} olmuştur. Son fiyatla planlama da {pct(paired['last_price']['overrun_rate'])} aşım oranıyla güvenli değildir.")
figure("robust_bedel.png", "Şekil 7.4 Belirsizlik bütçesi Γ’ya göre bütçe aşım oranı ve tercih puanı kaybı")
figure("robust_butce.png", "Şekil 7.5 Bütçe düzeyine göre gerçekleşen maliyetin bütçeye oranı")
p(f"Şekil 7.4 “sağlamlığın bedeli” eğrisini göstermektedir: küçük Γ değerleri aşım riskinin büyük kısmını düşük bir puan kaybıyla ortadan kaldırmaktadır. AS4’ün yanıtı bu bulgudur. Senaryolar aynı oyuncu havuzlarını paylaştığından bağımsız denemeler değildir; oranlar betimsel olarak yorumlanmalıdır. Ortalama çözüm süresi {num(sum(r['seconds'] for r in ROB['records']) / len(ROB['records']), 2)} saniyedir.")
h("7.5. Güncel Sezon Uygulaması", 2)
cov = POOL["coverage"]
p(f"2026/27 sezonu için aday havuzu, 2025/26’da büyük beş ligde en az 900 dakika oynayan, alt rolü bulunan ve tarihli fiyatı olan oyunculardan oluşturulmuştur. {num(cov['current_players'])} güncel oyuncudan havuza giren oyuncu sayısı {num(cov['usable_players'])} olmuştur. {num(cov['exclusions'].get('no_completed_2025_26_profile_with_900_minutes', 0))} oyuncu tamamlanmış sezon verisi, {num(cov['exclusions'].get('no_dated_price_forecast', 0))} oyuncu ise tarihli fiyat bulunmadığı için dışarıda kalmıştır. Karar tarihi 24 Ekim 2026’dır.")
cur_rows = []
for budget in (100, 150):
    for gamma in (0, 2, 5):
        e = ex[(budget, gamma)]
        nominal_worst = e["comparison"]["nominal_worst_case_at_gamma_eur"] if e["comparison"] else e["worst_case_cost_eur"]
        cur_rows.append([num(budget), str(gamma), mn(e["nominal_cost_eur"], 1), mn(e["worst_case_cost_eur"], 1), num(e["total_score"], 1), mn(nominal_worst, 1)])
table("Tablo 7.7 Güncel sezon (2026/27) 4-3-3 robust kadro örnekleri", ["Bütçe (mn €)", "Γ", "Nominal maliyet", "En kötü durum", "Tercih puanı", "Nominal kadronun en kötü durumu"], cur_rows, [2.4, 1.2, 2.6, 2.6, 2.4, 3.8], 10)
e = ex[(150, 2)]
p(f"Tablo 7.7’de 150 milyon EUR bütçe ve Γ=2 ile seçilen kadronun en kötü durum maliyeti {mn(e['worst_case_cost_eur'], 1)} milyon EUR’dur; aynı bütçeyle belirsizliği yok sayan nominal kadronun Γ=2 altındaki en kötü durum maliyeti ise {mn(e['comparison']['nominal_worst_case_at_gamma_eur'], 1)} milyon EUR’ya çıkmaktadır. Robust kadronun tercih puanı kaybı %{num(e['comparison']['score_loss_pct'], 2)} düzeyindedir.")
exec(compile((ROOT / "scripts/thesis_ch_style_chemistry.py").read_text(encoding="utf-8"), "thesis_ch_style_chemistry.py", "exec"), {**globals(), "SECTION": "results"})

# ================================================================= 8. SONUÇ
h("8. SONUÇLAR VE ÖNERİLER", new=True)
p("Bu çalışmada futbol oyuncu verileri, makine öğrenmesi, dağılımdan bağımsız belirsizlik ölçümü, tamsayılı optimizasyon ve araç çağıran bir dil modeli tek bir karar destek sisteminde birleştirilmiştir. Araştırma sorularına verilen yanıtlar aşağıda özetlenmiştir.")
h("8.1. Sonuçlar", 2)
for text in (
    f"AS1: Mevkiye özgü 90 günlük değer modeli, güçlü fiyatı sabit tutma referansına göre MAE’yi %{num(100 * gain, 1)} azaltmıştır; iyileşme her hedef tarihinde tekrarlanmamıştır.",
    f"AS2: CQR, son testte kapsamı {pct(fin['split']['coverage'])} düzeyinden {pct(fin[chosen]['coverage'])} düzeyine çıkarmış ve fiyat dilimleri arasında kapsamı dengelemiştir. Zaman içindeki kayma nedeniyle bazı tarihlerde kapsam hedefin altında kalmıştır.",
    f"AS3: Alt roller tam özelliklerle {num(full['holdout']['macro_f1'], 3)}, kısıtlı özelliklerle {num(red['holdout']['macro_f1'], 3)} makro-F1 ile ayırt edilmiştir; orta saha içi ayrımlar en zor sınıflardır.",
    f"AS4: Robust kadro modeli, Γ=2 ile gerçekleşen bütçe aşım oranını {pct(paired['forecast']['overrun_rate'])} düzeyinden {pct(paired['robust_g2']['overrun_rate'])} düzeyine düşürmüş, tercih puanından yalnız %{num(paired['robust_g2']['score_loss_vs_forecast_pct'], 1)} kaybettirmiştir.",
    f"AS5: Yerel dil modeli asistanı {num(AE['summary']['questions'])} sorunun {num(round(AE['summary']['tool_accuracy'] * AE['summary']['questions']))} tanesinde doğru aracı seçmiş, yanıtlardaki sayıların {pct(AE['summary']['numeric_faithfulness'])} kadarı veritabanıyla eşleşmiştir. Sabit araçların karşılamadığı sayım ve sıralama soruları salt okunur SQL aracıyla yanıtlanabilmiştir. Doğru sayının yanlış bağlamda kullanılması gibi hatalar ise bu denetimle yakalanamaz.",
    "AS6: Oyun planları seçilen kadroyu belirgin biçimde değiştirmiş ve kadroların yetkinlik profilleri planın amacıyla uyumlu çıkmıştır. Kimya ağırlığının küçük değerleri, tercih puanından sınırlı bir kayıpla kimya endeksini belirgin biçimde artırmıştır; plan ağırlıklarının duyarlılığı Bölüm 7.6’da raporlanmıştır.",
):
    p("• " + text, 8)
h("8.2. Sınırlılıklar", 2)
for text in (
    "Güncel piyasa değerleri doğrulanmamıştır; kaynak arşivi 12 Haziran 2026’da sona ermektedir. Öngörüler tarihli kaynak fiyatına dayanır.",
    "Sezon özetlerinin izleyen 1 Temmuz’da erişilebilir olduğu varsayılmıştır; eski yayın sürümleri bulunmadığından bu varsayım arşivle kanıtlanamamıştır.",
    "Alt rol etiketleri tarihsiz bir anlık görüntüdür. Geriye dönük kadro testinde Haziran 2026 etiketinin kullanılması, karar tarihinden sonraki mevki bilgisini sınırlı ölçüde içermektedir.",
    "Tercih puanı insan tarafından seçilmiş ağırlıklarla tanımlanmıştır; maç başarısını, oyuncu uyumunu, maaşı ve transfer edilebilirliği ölçmez.",
    "Geriye dönük testte yalnız hedef tarihte yeni değer kaydı bulunan oyuncular değerlendirilebilmiştir; senaryolar bağımsız değildir.",
    "Güncel kaynaklarda gelişmiş pas ve savunma alanları eksik olduğundan kısıtlı özellik kümesi kullanılmak zorunda kalınmıştır.",
    f"Asistan {num(AE['summary']['questions'])} soruluk küçük bir kümeyle ve tek çalıştırmayla değerlendirilmiştir; yanıt süresi ekran kartı olmayan bir bilgisayarda yaklaşık bir ila üç dakikadır. Sayı denetimi sayının varlığını denetler, ait olduğu oyuncu ve sezonu denetlemez.",
):
    p("• " + text, 8)
h("8.3. Öneriler ve Gelecek Çalışmalar", 2)
for text in (
    f"Zamana göre kapsamı korumak için uyarlamalı konformal yöntemin {c('gibbs')} her yeni değer kaydıyla çevrimiçi güncellenmesi.",
    "Manuel doğrulanmış güncel piyasa değerlerinin sisteme eklenmesi ve bu değerlerle öngörü aralıklarının ileriye dönük izlenmesi.",
    "Sözleşme süresi, yaş eğrisi ve sakatlık bilgisinin, bilgi zamanı korunarak değer modeline eklenmesi.",
    "Tercih puanı ve oyun planı ağırlıklarının uzman değerlendirmesiyle kalibre edilmesi.",
    "Olay verisi erişimi sağlanırsa konum tabanlı rol ve oyun tarzı modellerinin eklenmesi.",
    "Oyun planı ağırlıklarının teknik direktör ve gözlemcilerle doğrulanması; kimya bağının (aynı kulüp, milliyet) maç verisiyle (birlikte oynanan dakika, pas ağları) zenginleştirilmesi.",
    "2026/27 için gelişmiş istatistiklerin yeniden erişilebilir bir kaynaktan (ör. Understat yeniden açıldığında) eklenmesi.",
    "Asistanda sayıların oyuncu, sezon ve metrikle birlikte denetlenmesi (bağlamsal denetim); kadro ve karşılaştırmada olduğu gibi diğer araçlarda da yanıtın araç sonucundan şablonla üretilmesi; bağımsız kişilerce hazırlanmış daha büyük bir soru kümesiyle ve uzman puanlamasıyla değerlendirme.",
    "SQL aracının ürettiği sorguların, her sorgu için beklenen sonuç tablosuyla karşılaştırıldığı ayrı bir doğal dilden SQL’e değerlendirme kümesinin hazırlanması.",
    "Ortak özellik kümesiyle güncel sezon (2025/26–2026/27) için tarz ve benzerlik modelinin kurulması.",
):
    p("• " + text, 8)

# ---------------------------------------------------------------- references
h("KAYNAKLAR", new=True)
for i, key in enumerate(order, 1):
    x = p(f"[{i}] {REFS[key]}", 10)
    x.alignment = WD_ALIGN_PARAGRAPH.LEFT
    x.paragraph_format.left_indent = Cm(0.9); x.paragraph_format.first_line_indent = Cm(-0.9)
unused = [k for k in REFS if k not in order]

h("EK A. YENİDEN ÜRETİM ADIMLARI", new=True)
p("Aşağıdaki komutlar proje klasöründe, .venv-models Python ortamıyla çalıştırılır. Her adımın çıktısı reports/ veya data/processed/ klasörüne kaydedilir; kurulum adımları README.md dosyasında verilmiştir.")
for text in (
    "1. python scripts/run_conformal_experiment.py ve apply_conformal_intervals.py — konformal yöntem karşılaştırması ve seçilen aralıkların güncel öngörülere uygulanması",
    "2. python scripts/train_subroles.py — alt rol sınıflandırıcısı ve atamalar",
    "3. python scripts/run_robust_backtest.py — robust kadro geriye dönük testi",
    "4. python scripts/build_current_squad_pool.py, build_season_squad_pools.py ve run_current_squad_examples.py — kadro havuzları",
    "5. python scripts/run_style_chemistry_experiment.py — oyun planı ve kimya deneyleri",
    "6. python scripts/export_web_data.py, add_first_half_advanced.py, add_season_extras.py, export_value_history.py ve export_research_summary.py — web verisi",
    "7. python -m unittest discover -s tests ve npm test — doğrulama",
    "8. npm run dev (apps/web/saha-analitik) — web uygulaması ve yerel API; ilk açılışta ilişkisel asistan veritabanı (data/processed/assistant.sqlite) kendiliğinden kurulur",
    "9. python scripts/evaluate_assistant.py — asistan değerlendirmesi (Ollama ve qwen2.5:7b gerekir)",
    "10. python scripts/build_thesis_figures.py ve build_thesis_figures_sistem.py — şekiller",
    "11. python scripts/build_thesis.py, finalize_thesis_word.ps1 -Mode pages, build_thesis.py, finalize_thesis_word.ps1 -Mode final — bu belge (Tez/ klasörü)",
):
    p(text, 6, WD_ALIGN_PARAGRAPH.LEFT)

h("EK B. ASİSTAN DEĞERLENDİRMESİNİN TAM YANITLARI", new=True)
p("Bu ekte Bölüm 6.9’daki değerlendirmede asistanın verdiği yanıtlar düzeltilmeden verilmiştir. Her yanıtın altında kullanılan araçlar, denetlenen ve doğrulanan sayı adedi ile yanıt süresi gösterilmiştir.")
for i, r in enumerate(AE["results"], 1):
    x = p(f"Soru {i}. {r['question']}", 4); x.runs[0].bold = True
    for line in (r["answer"] or r.get("error") or "").replace("**", "").splitlines():
        if line.strip():
            y = p(line.strip(), 3, WD_ALIGN_PARAGRAPH.LEFT); y.paragraph_format.left_indent = Cm(0.6)
    z = p(f"Araç: {', '.join(r['used_tools']) or 'yok (dil modeli çağrılmadı)'} · doğrulanan sayı: {r['numbers_verified']}/{r['numbers_checked']}" + (" · öz düzeltme uygulandı" if r.get("self_corrected") else "") + f" · süre: {num(r['seconds'], 1)} sn", 14, WD_ALIGN_PARAGRAPH.LEFT)
    for run in z.runs:
        run.italic = True

from football_dss.assistant import store as _store  # noqa: E402
from football_dss.assistant.tools import EXTRAS_TR as _EXTRAS_TR  # noqa: E402
_db = _store.open_store(ROOT)
_counts = _store.table_counts(_db)
h("EK C. VERİ SÖZLÜĞÜ", new=True)
p("Bu ekte asistanın kullandığı ilişkisel veritabanının tabloları (Tablo C.1) ve sorgularda kullanılan players görünümünün alanları (Tablo C.2) verilmiştir. Sayım alanları sezon toplamıdır; 90 dakika başına değerler Eşitlik (3.1) ile hesaplanır. Eksik değer (NULL) gözlenmemiş anlamına gelir ve sıfırla karıştırılmaz. Tablo ve alan listeleri belge üretilirken veritabanı şemasından okunmuştur.")
_TABLE_DESC = {
    "player": "Oyuncu (kişi): ad, doğum yılı, milliyet, tercih edilen ayak", "club": "Kulüp adları",
    "season": "Sezonlar ve devam eden sezon işareti", "profile": "Lig bazlı oyuncu-sezon profili ve sezon istatistikleri",
    "profile_club": "Profil–kulüp ilişkisi (bir sezonda iki kulüp olabilir)", "market_value": "Profilin değeri, türü, tarihi ve konformal aralığı",
    "first_half": "2025/26 ilk yarı gelişmiş istatistikleri", "season_extra": "2025/26–2026/27 ek sezon sonu istatistikleri",
    "style": "Tarz modelinin küme ve standartlaştırılmış vektörü", "meta": "Şema ve veri sürümü bilgisi",
}
_rows = []
for _name in ("player", "club", "season", "profile", "profile_club", "market_value", "first_half", "season_extra", "style", "meta"):
    _pk = [r[1] for r in _db.execute(f"PRAGMA table_info({_name})") if r[5]]
    _fk = sorted({r[2] for r in _db.execute(f"PRAGMA foreign_key_list({_name})")})
    _rows.append([_name, ", ".join(sorted(_pk, key=lambda c: [r[1] for r in _db.execute(f"PRAGMA table_info({_name})")].index(c))), ", ".join(_fk) or "—", num(_counts[_name]), _TABLE_DESC[_name]])
table("Tablo C.1 Veritabanı tabloları, anahtarları ve satır sayıları", ["Tablo", "Birincil anahtar", "Başvurduğu tablo", "Satır", "İçerik"], _rows, [2.6, 3.2, 2.8, 1.6, 4.8], 9)
_DESC = {
    "profile_id": "Lig bazlı oyuncu-sezon profilinin kimliği (ps_ önekli özet)", "player_id": "Sezonlar arası geçici oyuncu kimliği (ad + doğum yılı)",
    "player_name": "Kaynaktaki oyuncu adı", "name_norm": "Aksansız, küçük harfli ad (arama için)", "birth_year": "Doğum yılı",
    "age": "Kaynakta bildirilen yaş", "season": "Sezon (ör. 2025/2026)", "season_start": "Sezonun başladığı yıl", "league": "Lig",
    "clubs": "Sezon içindeki kulüp(ler)", "clubs_norm": "Aksansız kulüp adları (arama için)", "position": "Ana mevki ailesi: GK, DF, MF, FW",
    "subrole": "Alt rol: GK, CB, FB, DM, CM, AM, W, ST", "side": "Taraf (L/R), kaynakta varsa", "foot": "Tercih edilen ayak",
    "contract_expiration_date": "Sözleşme bitişi (Haziran 2026 anlık görüntüsü)", "core_quality_ok": "Temel kalite denetimini geçti mi (1/0)",
    "minutes": "Oynama süresi (dakika)", "appearances": "Maç sayısı", "goals": "Gol", "assists": "Asist", "non_penalty_goals": "Penaltısız gol",
    "expected_goals": "Beklenen gol (xG)", "non_penalty_xg": "Penaltısız xG", "shots": "Şut", "key_passes": "Kilit pas",
    "progressive_passes": "İlerletici pas", "progressive_carries": "İlerletici taşıma", "passes_completed": "Tamamlanan pas",
    "passes_attempted": "Pas denemesi", "pass_completion_pct": "Pas isabeti (%)", "tackles": "Müdahale", "tackles_won": "Kazanılan müdahale",
    "interceptions": "Top kesme", "clearances": "Uzaklaştırma", "saves": "Kurtarış (kaleci)", "goals_against": "Yenilen gol (kaleci)",
    "clean_sheets": "Gol yemeden bitirilen maç (kaleci)", "value_kind": "Değer türü: kaynak kaydı, arşiv, model tahmini",
    "value_eur": "Değer (EUR)", "value_lower_eur": "Konformal aralık alt sınırı (EUR)", "value_upper_eur": "Konformal aralık üst sınırı (EUR)",
    "value_date": "Değer tarihi veya tahmin hazırlama tarihi", "value_verified_current": "Güncel kaynaktan doğrulandı mı (1/0)",
    "nation": "Milliyet (FBref ülke kodu; eski sezonlarda boş olabilir)",
}
_FH_TR = {"minutes": "dakika", "xg": "xG", "npxg": "penaltısız xG", "xag": "beklenen asist", "key_passes": "kilit pas",
          "shot_creating_actions": "şut yaratan aksiyon", "progressive_passes": "ilerletici pas", "progressive_carries": "ilerletici taşıma",
          "progressive_receptions": "ilerletici top alma", "passes_penalty_area": "ceza sahasına pas", "pass_completion_pct": "pas isabeti (%)",
          "tackles": "müdahale", "tackles_won": "kazanılan müdahale", "interceptions": "top kesme", "clearances": "uzaklaştırma",
          "blocks": "blok", "recoveries": "top kazanma", "aerials_won_pct": "kazanılan hava topu (%)", "takeons_won": "başarılı çalım", "touches": "topla buluşma"}
_TYPE_TR = {"TEXT": "metin", "INTEGER": "tamsayı", "REAL": "sayı", "": "—"}
_rows = []
for _r in _db.execute("PRAGMA table_info(players)"):
    _name, _type = _r[1], _r[2]
    if _name.startswith("fh_"):
        _desc = "2025/26 ilk yarı: " + _FH_TR.get(_name[3:], _name[3:])
    elif _name.startswith("ex_"):
        _desc = "Ek sezon sonu: " + _EXTRAS_TR.get(_name[3:], _name[3:])
    else:
        _desc = _DESC.get(_name, "")
    _rows.append([_name, _TYPE_TR.get(_type, _type.lower()), _desc])
table("Tablo C.2 players görünümünün alanları", ["Alan", "Tür", "Anlam"], _rows, [4.8, 1.8, 8.4], 9)

# ---------------------------------------------------------------- Özgeçmiş (DD-050 Ek 6), from the student's CV
CV = {
    "Ad Soyad": "Alper Güner",
    "Doğum Tarihi": "01.01.2003",
    "Doğum yeri": "Şişli/İstanbul",
    "Lise": "2017 - 2021 İstanbul Atatürk Anadolu Lisesi, Beyoğlu",
    "Üniversite": "2021 - 2026 Yıldız Teknik Üniversitesi, Kimya-Metalürji Fakültesi, Matematik Mühendisliği Bölümü",
    # most recent internship first
    "Staj Yaptığı Yerler": ["DIGITURK, Ön Yüz Geliştirici Stajyeri - İstanbul (Beşiktaş) - (Ağustos - Eylül 2025)",
                            "NOVACON, Veri Analisti Stajyeri - İstanbul (Maltepe) - (Temmuz - Ağustos 2025)"],
    "Yabancı Dil": "İngilizce (B2)",
}
h("ÖZGEÇMİŞ", new=True)
for _label, _value in CV.items():
    for _i, _text in enumerate(_value if isinstance(_value, list) else [_value]):
        _y = p("", 4, WD_ALIGN_PARAGRAPH.LEFT)
        _y.paragraph_format.tab_stops.add_tab_stop(Cm(5))
        _y.paragraph_format.left_indent = Cm(5); _y.paragraph_format.first_line_indent = Cm(-5)
        _y.add_run((_label if _i == 0 else "") + "\t" + (_text if _text else "…"))


# ---------------------------------------------------------------- contents and lists: internal links with page numbers
def _run(text=None, tab=False):
    r = OxmlElement("w:r")
    if tab:
        r.append(OxmlElement("w:tab"))
    else:
        t = OxmlElement("w:t"); t.set(qn("xml:space"), "preserve"); t.text = text; r.append(t)
    return r


def link_entry(anchor, text, page, indent=0.0, space_before=0):
    """One contents/list line: the whole line is a link to the bookmark (clickable in Word and in the PDF)."""
    par = doc.add_paragraph(); par.style = doc.styles["TOC 1"]
    pf = par.paragraph_format
    pf.left_indent = Cm(indent); pf.right_indent = Cm(0.8); pf.space_after = Pt(4); pf.space_before = Pt(space_before)
    pf.tab_stops.add_tab_stop(Cm(15), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    par.alignment = WD_ALIGN_PARAGRAPH.LEFT
    link = OxmlElement("w:hyperlink"); link.set(qn("w:anchor"), anchor); link.set(qn("w:history"), "1")
    link.append(_run(text)); link.append(_run(tab=True)); link.append(_run(page))
    par._p.append(link)
    return par


FRONT = {"ŞEKİL LİSTESİ", "TABLO LİSTESİ", "SEMBOL LİSTESİ", "KISALTMA LİSTESİ", "ÖNSÖZ", "ÖZET", "ABSTRACT"}


def page_text(key, front=False):
    if key not in PAGES:
        return "…"
    return ROMAN(PAGES[key]) if front else str(PAGES[key])


def add_list(anchor, items):
    for title, key in reversed(items):
        anchor.addnext(link_entry(key, title, page_text(key))._p)


def add_toc(anchor):
    lines = []
    for text, level, key in headings:
        space = 12 if text == "KAYNAKLAR" else 0
        lines.append(link_entry(key, text, page_text(key, text in FRONT), {1: 0, 2: 0.6, 3: 1.2}[level], space))
    for par in reversed(lines):
        anchor.addnext(par._p)


add_toc(toc_anchor)
add_list(figure_anchor, figure_captions)
add_list(table_anchor, captions)
doc.save(OUT)
print(json.dumps({"output": str(OUT.relative_to(ROOT)), "references": len(order), "unused_references": [k for k in REFS if k not in order],
                  "tables": len(captions), "figures": len(figure_captions), "equations": len(equations)}, ensure_ascii=False))
