param([Parameter(Mandatory=$true)][string]$InputPath,[Parameter(Mandatory=$true)][string]$OutputPath)
$ErrorActionPreference='Stop'
$workspacePath=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$sourcePath=[IO.Path]::GetFullPath($InputPath)
$pdfPath=[IO.Path]::GetFullPath($OutputPath)
foreach ($targetPath in @($sourcePath,$pdfPath)) {
    if (-not $targetPath.StartsWith($workspacePath+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {throw 'Path outside workspace'}
}
$word=$null
$document=$null
$saveNothing=0
try {
    $word=New-Object -ComObject Word.Application
    $word.Visible=$false
    $word.DisplayAlerts=0
    $word.AutomationSecurity=3
    $document=$word.Documents.Open($sourcePath,$false,$false,$false)
    $document.Repaginate()
    $document.Fields.Update() | Out-Null
    foreach ($toc in $document.TablesOfContents) {$toc.Update()}
    foreach ($toc in $document.TablesOfContents) {
        $toc.Range.Font.Name='Times New Roman'
        $toc.Range.Font.Size=12
        $toc.Range.ParagraphFormat.SpaceBefore=0
        $toc.Range.ParagraphFormat.SpaceAfter=0
        $toc.Range.ParagraphFormat.LineSpacingRule=0
        # Word places the closing field in a separate empty paragraph. Keep that
        # structural paragraph from creating a completely blank continuation page.
        $tail=$document.Range($toc.Range.End,[Math]::Min($toc.Range.End+1,$document.Content.End))
        if ([String]::IsNullOrWhiteSpace($tail.Paragraphs.Item(1).Range.Text)) {
            $tail.Paragraphs.Item(1).Range.Font.Size=1
            $tail.ParagraphFormat.SpaceBefore=0
            $tail.ParagraphFormat.SpaceAfter=0
            $tail.ParagraphFormat.LineSpacingRule=4
            $tail.ParagraphFormat.LineSpacing=1
        }
    }
    $document.Repaginate()
    foreach ($field in $document.Fields) {
        if ($field.Code.Text.Trim() -match '^(PAGEREF|PAGE)\b') {$field.Update() | Out-Null}
    }
    foreach ($toc in $document.TablesOfContents) {$toc.UpdatePageNumbers()}
    $document.Save()
    $document.ExportAsFixedFormat($pdfPath,17)
    Write-Output ('PDF: '+$pdfPath)
    Write-Output ('Pages: '+$document.ComputeStatistics(2))
} finally {
    try {if ($null -ne $document) {$document.Close([ref]$saveNothing)}} finally {
        if ($null -ne $word) {$word.Quit([ref]$saveNothing)}
    }
}
