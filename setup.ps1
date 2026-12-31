param(
    [string]$PythonExe,
    [string]$RuntimeCache,
    [switch]$DesktopShortcut,
    [switch]$AutoStart
)
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$node=(Get-Command node.exe -ErrorAction Stop).Source
$nodeVersion=& $node --version
if($LASTEXITCODE -or $nodeVersion -notmatch '^v24[.]'){throw 'Node.js 24 required'}
Write-Output $nodeVersion
if(!$PythonExe){$PythonExe=(Get-Command python.exe -ErrorAction Stop).Source}
& $PythonExe -c "import sys,struct; assert sys.version_info[:2]==(3,11) and struct.calcsize('P')==8, 'Python 3.11 x64 required'"
if($LASTEXITCODE){throw 'Python 3.11 x64 required. Supply -PythonExe with its executable path.'}
$venv=Join-Path $root '.venv'; $py=Join-Path $venv 'Scripts\python.exe'
if(!(Test-Path -LiteralPath $py)){& $PythonExe -m venv $venv; if($LASTEXITCODE){throw 'venv failed'}}
& $py -m pip install --only-binary=:all: --index-url https://pypi.org/simple -r (Join-Path $root 'requirements.txt')
if($LASTEXITCODE){throw 'Dependency installation failed'}
& $py -m pip check; if($LASTEXITCODE){throw 'Dependency verification failed'}
$argsList=@((Join-Path $root 'scripts\bootstrap_runtime.py'))
if($RuntimeCache){$argsList+=@('--cache-root',$RuntimeCache)}
& $py @argsList
if($LASTEXITCODE){throw 'Runtime verification failed'}
& (Join-Path $root 'scripts\build_focus_probe.ps1')
& $py -m unittest discover -s (Join-Path $root 'tests') -v
if($LASTEXITCODE){throw 'Tests failed'}
& $py (Join-Path $root 'src\gholam_suite.py') --ui-test
if($LASTEXITCODE){throw 'UI test failed'}
function Add-AppShortcut([string]$folder,[bool]$tray){
    $name=Join-Path $folder 'Gholam Suite.lnk'
    $sh=New-Object -ComObject WScript.Shell
    if(Test-Path -LiteralPath $name){
        $old=$sh.CreateShortcut($name)
        if($old.TargetPath -ne (Join-Path $venv 'Scripts\pythonw.exe')){throw "Existing shortcut not owned by this project: $name"}
    }
    $sc=$sh.CreateShortcut($name); $sc.TargetPath=(Join-Path $venv 'Scripts\pythonw.exe')
    $sc.Arguments='"'+(Join-Path $root 'src\gholam_suite.py')+'"'
    if($tray){$sc.Arguments+=' --tray'}
    $sc.WorkingDirectory=$root; $sc.IconLocation=(Join-Path $root 'assets\gholam.ico')+',0'
    $sc.Description='Gholam Suite - local dictation and progress'; $sc.Save()
}
if($DesktopShortcut){Add-AppShortcut ([Environment]::GetFolderPath('Desktop')) $false}
if($AutoStart){
    $startup=[Environment]::GetFolderPath('Startup')
    foreach($legacy in @('Gholam Dictation.lnk','Gholam Progress.lnk')){if(Test-Path -LiteralPath (Join-Path $startup $legacy)){Write-Warning ('Legacy startup shortcut exists: '+$legacy+'. Exit the old app and remove its shortcut after verifying Suite.')}}
    Add-AppShortcut $startup $true
}
Write-Output 'SETUP_COMPLETE. Start with .venv\Scripts\pythonw.exe src\gholam_suite.py'
