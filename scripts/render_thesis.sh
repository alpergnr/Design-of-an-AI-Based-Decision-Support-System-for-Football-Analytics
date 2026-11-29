#!/usr/bin/env bash
# Two-pass build: render once, read front-matter page positions, rebuild, render final PDF (LibreOffice).
set -e
cd "$(dirname "$0")/.."
SOFFICE=${SOFFICE:-soffice}
python3 scripts/build_thesis.py
tmp=$(mktemp -d); cp reports/Tez_Taslagi_v1.docx "$tmp/"
(cd "$tmp" && $SOFFICE --headless --convert-to pdf Tez_Taslagi_v1.docx >/dev/null 2>&1)
python3 - "$tmp/Tez_Taslagi_v1.pdf" <<'PY'
import json, subprocess, sys
roman = lambda n: {1:'i',2:'ii',3:'iii',4:'iv',5:'v',6:'vi',7:'vii',8:'viii',9:'ix',10:'x',11:'xi',12:'xii'}[n]
pages = {}
for title in ("ŞEKİL LİSTESİ", "TABLO LİSTESİ", "SEMBOL VE KISALTMA LİSTESİ", "ÖNSÖZ", "ÖZET", "ABSTRACT"):
    for n in range(2, 14):
        text = subprocess.run(["pdftotext", "-f", str(n), "-l", str(n), sys.argv[1], "-"], capture_output=True, text=True).stdout.strip()
        if text.splitlines() and text.splitlines()[0].strip() == title:
            pages[title] = roman(n); break
json.dump(pages, open("reports/thesis_front_pages.json", "w", encoding="utf-8"), ensure_ascii=False)
print(pages)
PY
python3 scripts/build_thesis.py
(cd "$tmp" && cp "$OLDPWD/reports/Tez_Taslagi_v1.docx" . && $SOFFICE --headless --convert-to pdf Tez_Taslagi_v1.docx >/dev/null 2>&1)
cp "$tmp/Tez_Taslagi_v1.pdf" reports/Tez_Taslagi_v1.pdf
echo "PDF: reports/Tez_Taslagi_v1.pdf"
