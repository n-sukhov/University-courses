param([ValidateSet('Parts','Assembly','Check','Preview','Weights','Refresh','Compile','Info')][string]$Stage='Parts',[string]$Numbers='')
$ErrorActionPreference = 'Stop'
$lib = 'C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\api\redist\SolidWorks.Interop.sldworks.dll'
[void][Reflection.Assembly]::LoadFrom($lib)
$files = @('Geometry','Gears','Spring','Reducer','Hardware','Housing','Clutch','Assembly','Masses') | ForEach-Object {
    $path = Join-Path $PSScriptRoot "$_.cs"
    if(Test-Path -LiteralPath $path){$path}
}
Add-Type -LiteralPath $files -ReferencedAssemblies @($lib,'System.Core.dll')
if ($Stage -ne 'Compile') {
    [Reducer]::Run((Split-Path -Parent $PSScriptRoot),$Stage,$Numbers)
}
