# Run from any location. Intermediate files stay in tex/build.
$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$buildDir = Join-Path $projectDir 'build'
$outputDir = Join-Path $projectDir 'output\pdf'
New-Item -ItemType Directory -Path $buildDir, $outputDir -Force | Out-Null
$xelatex = (Get-Command xelatex -ErrorAction Stop).Source
$arguments = @(
    '-output-directory=build'
    '-interaction=nonstopmode'
    '-halt-on-error'
    '-file-line-error'
    'main.tex'
)
Push-Location $projectDir
try {
    $previous = ''
    for ($pass=1; $pass -le 6; $pass++) {
        & $xelatex @arguments
        if ($LASTEXITCODE -ne 0) {
            throw "XeLaTeX failed on pass $pass. Check $buildDir\main.log."
        }
        $current = (Get-Content -Raw -Encoding UTF8 -LiteralPath "$buildDir\main.aux", "$buildDir\main.toc", "$buildDir\main.out") -join ' '
        if ($pass -ge 3 -and $previous -ceq $current) { break }
        $previous = $current
    }
    if ($pass -gt 6) { throw "Cross references are unstable. Check $buildDir\main.log." }
    if (Select-String -Quiet -LiteralPath "$buildDir\main.log" -Pattern 'undefined references|undefined citations|multiply defined|Missing character:') {
        throw "Unresolved references or missing characters. Check $buildDir\main.log."
    }
    Copy-Item -LiteralPath "$buildDir\main.pdf" -Destination "$outputDir\main.pdf" -Force
}
finally {
    Pop-Location
}
Write-Host "Done: $outputDir\main.pdf"
