param(
    [Parameter(Mandatory=$true)][string]$InputPath,
    [Parameter(Mandatory=$true)][string]$OutputPath
)
$ErrorActionPreference = 'Stop'
$sourcePath = [System.IO.Path]::GetFullPath($InputPath)
$pdfPath = [System.IO.Path]::GetFullPath($OutputPath)
$workspacePath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
if (-not $sourcePath.StartsWith($workspacePath + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase)) { throw 'Input outside workspace' }
if (-not $pdfPath.StartsWith($workspacePath + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase)) { throw 'Output outside workspace' }
if (-not (Test-Path -LiteralPath $sourcePath -PathType Leaf)) { throw 'Input DOCX missing' }
$word = $null
$document = $null
$saveNothing = 0
try {
    # Recover only this helper's previously interrupted hidden single-document instance.
    try {
        $prior = [Runtime.InteropServices.Marshal]::GetActiveObject('Word.Application')
        if ((-not $prior.Visible) -and $prior.Documents.Count -eq 1 -and $prior.Documents.Item(1).FullName -eq $sourcePath) {
            $prior.Documents.Item(1).Close([ref]$saveNothing)
            $prior.Quit([ref]$saveNothing)
        }
    } catch { }
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    $document = $word.Documents.Open($sourcePath, $false, $true, $false)
    $document.ExportAsFixedFormat($pdfPath, 17)
    Write-Output $pdfPath
} finally {
    try {
        if ($null -ne $document) { $document.Close([ref]$saveNothing) }
    } finally {
        if ($null -ne $word) { $word.Quit([ref]$saveNothing) }
    }
}
