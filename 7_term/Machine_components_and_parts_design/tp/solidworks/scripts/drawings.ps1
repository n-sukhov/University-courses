param(
    [string]$Sheets = '1-15',
    [switch]$CompileOnly,
    [switch]$Verify,
    [switch]$IsometricOnly,
    [switch]$Refresh,
    [string]$Template = 'C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\Drawing.DRWDOT',
    [string]$Interop = 'C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\api\redist\SolidWorks.Interop.sldworks.dll',
    [string]$Python = 'C:\Program Files\Blender Foundation\Blender 5.1\5.1\python\bin\python.exe'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
foreach ($dir in @("$root\previews", "$PSScriptRoot\logs")) {
    [void](New-Item -ItemType Directory -Path $dir -Force)
}
if ($Refresh -or !(Test-Path -LiteralPath "$PSScriptRoot\sheets")) {
    & $Python -X utf8 -B "$PSScriptRoot\sheets.py"
    if ($LASTEXITCODE -ne 0) { throw "sheets.py failed" }
}
$numbers = foreach ($interval in $Sheets.Split(',')) {
    if ($interval -match '^(\d+)-(\d+)$') { [int]$Matches[1]..[int]$Matches[2] }
    elseif ($interval -match '^\d+$') { [int]$interval }
    else { throw 'Use -Sheets 1-15 or -Sheets "2,5,7-9"' }
}
$files = foreach ($id in $numbers) {
    $pattern = '{0:D2}_*.sheet' -f $id
    $match = @(Get-ChildItem -LiteralPath "$PSScriptRoot\sheets" -File -Filter $pattern)
    if ($match.Count -ne 1) { throw "Missing or ambiguous $pattern" }
    $match[0].FullName
}
[void][Reflection.Assembly]::LoadFrom($Interop)
$code = Get-Content -LiteralPath "$PSScriptRoot\Drawings.cs" -Raw -Encoding UTF8
Add-Type -TypeDefinition $code -ReferencedAssemblies @($Interop,'System.Core.dll')
if ($CompileOnly) { Write-Output "Compiled. Sheets: $(@($files).Count)"; return }
if (!(Test-Path -LiteralPath $Template)) { throw "Missing $Template" }
if ([Threading.Thread]::CurrentThread.ApartmentState -ne 'STA') { throw 'Run with powershell.exe -STA' }
[KudmDrawing]::Run([string[]]@($files), $Template, !$IsometricOnly, $Verify.IsPresent)
