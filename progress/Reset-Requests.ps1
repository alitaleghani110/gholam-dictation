[CmdletBinding()]
param([string]$StateDir,[ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$')][string]$Id,[ValidatePattern('^[0-9a-f]{32}$')][string]$RequestId,[ValidateSet('accepted','completed','declined','cancelled')][string]$Resolution,[ValidateLength(0,400)][string]$Note='')
$ErrorActionPreference='Stop'
if(!$StateDir){$StateDir=Join-Path $PSScriptRoot 'state'}
$dir=Join-Path $StateDir 'reset-requests'
if($Resolution){
 if(!$Id -or !$RequestId){throw 'Id and exact RequestId are required'}
 $path=Join-Path $dir ($Id+'.json')
 $r=Get-Content -LiteralPath $path -Raw -Encoding UTF8|ConvertFrom-Json
 if($r.version -ne 1 -or $r.project_id -ne $Id -or $r.request_id -ne $RequestId -or $r.status -notin @('pending','accepted')){throw 'Request no longer pending or accepted'}
 $r.status=$Resolution
 $r|Add-Member -NotePropertyName resolved_at -NotePropertyValue ([DateTimeOffset]::UtcNow.ToString('o')) -Force
 $r|Add-Member -NotePropertyName outcome -NotePropertyValue $Note -Force
 $tmp=$path+'.'+[guid]::NewGuid().ToString('N')+'.tmp'
 [IO.File]::WriteAllText($tmp,($r|ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
 [IO.File]::Replace($tmp,$path,$tmp+'.bak')
 $r|ConvertTo-Json -Depth 4 -Compress
}else{
 $all=@(Get-ChildItem -LiteralPath $dir -Filter '*.json' -File -ErrorAction SilentlyContinue|ForEach-Object{
  try{$r=Get-Content -LiteralPath $_.FullName -Raw -Encoding UTF8|ConvertFrom-Json;if($r.version -eq 1 -and $r.project_id -match '^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$' -and $r.request_id -match '^[0-9a-f]{32}$' -and $r.status -in @('pending','accepted') -and (!$Id -or $r.project_id -eq $Id)){$r}}catch{}
 })
 ConvertTo-Json -InputObject $all -Depth 4 -Compress
}
