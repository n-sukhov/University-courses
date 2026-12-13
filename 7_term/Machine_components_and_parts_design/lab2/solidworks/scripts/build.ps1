param(
    [ValidateSet('Model', 'Drawings', 'Verify')]
    [string]$Stage = 'Model'
)

$ErrorActionPreference = 'Stop'
$solidworksInterop = 'C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\api\redist\SolidWorks.Interop.sldworks.dll'
[void][Reflection.Assembly]::LoadFrom($solidworksInterop)
$outputDirectory = Split-Path -Parent $PSScriptRoot

if ($Stage -eq 'Model') {
    Add-Type -LiteralPath @((Join-Path $PSScriptRoot 'Geometry.cs'), (Join-Path $PSScriptRoot 'Model.cs')) -ReferencedAssemblies @($solidworksInterop, 'System.Core.dll')
    [Lab2Model]::Build($outputDirectory)
} elseif ($Stage -eq 'Drawings') {
    Add-Type -LiteralPath (Join-Path $PSScriptRoot 'Drawings.cs') -ReferencedAssemblies @($solidworksInterop, 'System.Core.dll')
    [Lab2Drawings]::Build($outputDirectory)
} else {
    Add-Type -LiteralPath (Join-Path $PSScriptRoot 'Verify.cs') -ReferencedAssemblies @($solidworksInterop, 'System.Core.dll')
    [Lab2Verify]::Check($outputDirectory)
}
