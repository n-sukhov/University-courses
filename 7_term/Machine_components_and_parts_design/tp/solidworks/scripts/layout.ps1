param([string]$PythonExe='C:\Program Files\Blender Foundation\Blender 5.1\5.1\python\bin\python.exe',[switch]$InstallDependencies)
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
$prior=$env:PYTHONPATH
try{
    New-Item -Force -ItemType Directory -Path tmp/sheets,../dxf | Out-Null
    $deps=Join-Path $PSScriptRoot 'deps'
    if($InstallDependencies){
        & $PythonExe -m pip install --target $deps --disable-pip-version-check -r requirements.txt
        if($LASTEXITCODE -ne 0){throw 'Cannot install dependencies'}
    }
    $env:PYTHONPATH=$deps+';'+(Resolve-Path '../../tex/data').Path
    foreach($step in 'housing','gears','clutch','assembly','structure','package'){
        & $PythonExe -X utf8 -B "layout/$step.py"
        if($LASTEXITCODE -ne 0){throw "Failed script $step.py"}
    }
}
finally{
    $env:PYTHONPATH=$prior
    Pop-Location
}
