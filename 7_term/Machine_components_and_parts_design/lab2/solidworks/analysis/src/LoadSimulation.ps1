# Windows PowerShell 5.1, 64-bit. Open SOLIDWORKS first.
# Load the installed Simulation add-in for the current session only.
$ErrorActionPreference = 'Stop'
$root = 'C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS'
$interop = Join-Path $root 'api\redist\SolidWorks.Interop.sldworks.dll'
$addin = Join-Path $root 'Simulation\cosworks.dll'
foreach ($file in @($interop, $addin)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "SOLIDWORKS file not found: $file"
    }
}

if (-not ('Lab2SimulationLoader' -as [type])) {
    [void][Reflection.Assembly]::LoadFrom($interop)
    Add-Type -ReferencedAssemblies $interop -TypeDefinition @'
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;

public static class Lab2SimulationLoader
{
    public static int Load(string path)
    {
        ISldWorks app = (ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        return app.LoadAddIn(path);
    }
}
'@
}

try {
    $result = [Lab2SimulationLoader]::Load($addin)
} catch {
    throw "Open SOLIDWORKS and wait for startup to finish. $($_.Exception.GetBaseException().Message)"
}

# swLoadAddinError_e
switch ($result) {
    0 { Write-Output 'SOLIDWORKS Simulation loaded.' }
    2 { Write-Output 'SOLIDWORKS Simulation is already loaded.' }
    1 { throw 'SOLIDWORKS could not load Simulation (1).' }
    3 { throw "SOLIDWORKS could not find $addin (3)." }
    4 { throw 'Add-ins are disabled in this SOLIDWORKS session (4).' }
    5 { throw 'SOLIDWORKS reported an add-in conflict (5).' }
    6 { throw 'SOLIDWORKS reported an add-in registration error (6).' }
    7 { throw 'SOLIDWORKS reported a Simulation license error (7).' }
    default { throw "SOLIDWORKS LoadAddIn failed with code $result." }
}
