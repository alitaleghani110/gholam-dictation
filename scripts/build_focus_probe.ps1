$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$fw=Join-Path $env:SystemRoot 'Microsoft.NET\Framework64\v4.0.30319'
$csc=Join-Path $fw 'csc.exe'
$source=Join-Path $root 'src\focus_probe_warm.cs'
$out=Join-Path $root 'bin\focus-probe-warm.exe'
if(!(Test-Path -LiteralPath $csc)){throw '.NET Framework 4.x x64 C# compiler required.'}
$refs=@('UIAutomationClient.dll','UIAutomationTypes.dll','WindowsBase.dll') | ForEach-Object {Join-Path (Join-Path $fw 'WPF') $_}
foreach($ref in $refs){if(!(Test-Path -LiteralPath $ref)){throw "Missing .NET Framework WPF assembly: $ref"}}
$argsList=@('/nologo','/target:exe','/optimize+',("/out:"+$out))
foreach($ref in $refs){$argsList+=("/reference:"+$ref)}
$argsList+=$source
& $csc @argsList
if($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $out)){throw 'Focus helper compilation failed'}
Write-Output 'FOCUS_PROBE_BUILT'
