# Word pass for the thesis (ASCII-only file: Windows PowerShell 5.1 reads scripts without BOM as ANSI).
#   -Mode pages : convert the equations, then read the page of every heading/table/figure bookmark
#                 -> reports/thesis_pages.json (build_thesis.py writes them into the contents and lists)
#   -Mode final : convert the equations, save the DOCX and the PDF into Tez/ (links of the contents and lists are kept)
# Full build:
#   python scripts/build_thesis.py
#   powershell -ExecutionPolicy Bypass -File scripts/finalize_thesis_word.ps1 -Mode pages
#   python scripts/build_thesis.py
#   powershell -ExecutionPolicy Bypass -File scripts/finalize_thesis_word.ps1 -Mode final
# Equations are written by build_thesis.py in Word's linear format (UnicodeMath) inside bookmarks eq_N; here each one
# becomes a built-up Word equation (OMath), display style, left aligned (DD-050: equation starts at the left margin,
# its number stands at the end of the line). Word works on copies in the temp folder (ASCII path).
# Paths handed to Word are plain [string]s: a Join-Path result is a wrapped PowerShell object, and passing it to
# SaveAs2/ExportAsFixedFormat as the PDF file name made Word stall indefinitely.
param(
    [ValidateSet("pages", "final")][string]$Mode = "pages",
    [string]$Name = "Futbol_Analitigi_Icin_Yapay_Zeka_Tabanli_Karar_Destek_Sistemi_Tasarimi"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$docx = Join-Path $root "Tez\$Name.docx"
[string]$work = Join-Path $env:TEMP "thesis_work.docx"
[string]$outPdf = Join-Path $env:TEMP "thesis_final.pdf"
Copy-Item $docx $work -Force
$t0 = Get-Date
$word = New-Object -ComObject Word.Application
$word.Visible = $false; $word.DisplayAlerts = 0; $word.ScreenUpdating = $false
try {
    $doc = $word.Documents.Open($work, $false, $false, $false)
    $doc.OMathJc = 3            # wdOMathJcLeft
    $doc.OMathLeftMargin = 0
    $names = @($doc.Bookmarks | ForEach-Object { $_.Name } | Where-Object { $_ -like "eq_*" })
    $converted = 0
    foreach ($n in $names) {
        $r = $doc.Bookmarks.Item($n).Range
        if ($r.OMaths.Count -eq 0) {
            $null = $doc.OMaths.Add($r)
            $om = $r.OMaths.Item(1)
            $om.BuildUp()
            $om.Type = 0            # wdOMathDisplay
            $om.Justification = 3   # left
            $converted++
        }
    }
    Write-Output ("Denklem: {0}" -f $converted)
    if ($Mode -eq "pages") {
        $doc.Repaginate()
        $pages = [ordered]@{}
        foreach ($bm in $doc.Bookmarks) {
            if ($bm.Name -match '^(heading|table|figure)_\d+$') {
                $pages[$bm.Name] = [int]$bm.Range.Information(1)   # 1 = wdActiveEndAdjustedPageNumber
            }
        }
        $out = Join-Path $root "reports\thesis_pages.json"
        [System.IO.File]::WriteAllText($out, ($pages | ConvertTo-Json -Compress), (New-Object System.Text.UTF8Encoding($false)))
        Write-Output ("Sayfa numarasi okundu: {0} yer imi" -f $pages.Count)
        $doc.Close($false)
    } else {
        $doc.Save()
        $doc.SaveAs2($outPdf, 17)      # 17 = wdFormatPDF
        $doc.Close($false)
        Copy-Item $work $docx -Force
        Copy-Item $outPdf (Join-Path $root "Tez\$Name.pdf") -Force
        Write-Output ("DOCX ve PDF: Tez\{0}" -f $Name)
    }
    Write-Output ("Sure: {0:N0} sn" -f ((Get-Date) - $t0).TotalSeconds)
} finally {
    $word.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
    Remove-Item $work, $outPdf -ErrorAction SilentlyContinue
}
