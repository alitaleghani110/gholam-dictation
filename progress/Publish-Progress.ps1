[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$')][string]$Id,
 [Parameter(Mandatory=$true)][ValidateLength(1,120)][string]$Title,
 [ValidateSet('running','waiting','complete','failed','paused')][string]$Status='running',
 [ValidateRange(0,100)][int]$Percent,
 [ValidateRange(0,1000000000)][int]$Done,
 [ValidateRange(1,1000000000)][int]$Total,
 [ValidateLength(0,400)][string]$Action='',
 [ValidateLength(0,1000)][string]$Log='',
 [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$SourceLanguage='fa',
 [ValidateLength(0,120)][string]$TitleEn='',
 [ValidateLength(0,400)][string]$ActionEn='',
 [ValidateLength(0,1000)][string]$LogEn='',
 [string]$LanguageTextJson,
 [string]$StateDir
)
$ErrorActionPreference='Stop'
if (!$StateDir) { $StateDir = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'state' }
if ($PSBoundParameters.ContainsKey('Done') -xor $PSBoundParameters.ContainsKey('Total')) {throw 'Done and Total must be supplied together'}
if ($PSBoundParameters.ContainsKey('Total') -and $Done -gt $Total) {throw 'Done exceeds Total'}
if ($PSBoundParameters.ContainsKey('Total') -and $PSBoundParameters.ContainsKey('Percent')) {throw 'Specify either Percent or Done/Total'}
$p=$null
if($Status -eq 'complete'){$p=100}
elseif($PSBoundParameters.ContainsKey('Total')){$p=[math]::Floor(100.0*$Done/$Total)}
elseif($PSBoundParameters.ContainsKey('Percent')){$p=$Percent}
if($Status -ne 'complete' -and $p -eq 100){$p=99}
$dir=[IO.Path]::GetFullPath($StateDir)
[IO.Directory]::CreateDirectory($dir)|Out-Null
$path=Join-Path $dir ($Id+'.json')
$mutex=New-Object Threading.Mutex($false,('Local\GholamProgressWriter_'+$Id))
$held=$false
try {
 try{$held=$mutex.WaitOne(5000)}catch [Threading.AbandonedMutexException]{$held=$true}
 if(!$held){throw 'Progress feed is busy'}
 $logs=@();$prior=$null
 if(Test-Path -LiteralPath $path){try{$prior=Get-Content -LiteralPath $path -Raw -Encoding UTF8|ConvertFrom-Json; $logs=@($prior.logs|Where-Object {$_ -ne $null}|Select-Object -Last 59)}catch{}}
 $now=[DateTimeOffset]::UtcNow.ToString('o')
 $ti=[ordered]@{};$ai=[ordered]@{};$li=[ordered]@{}
 if($prior -and $prior.title -eq $Title -and $prior.title_i18n){foreach($v in $prior.title_i18n.PSObject.Properties){$ti[$v.Name]=[string]$v.Value}}
 if($prior -and $prior.action -eq $Action -and $prior.action_i18n){foreach($v in $prior.action_i18n.PSObject.Properties){$ai[$v.Name]=[string]$v.Value}}
 $ti[$SourceLanguage]=$Title;$ai[$SourceLanguage]=$Action
 if($Log){$li[$SourceLanguage]=$Log}
 if($TitleEn){$ti['en']=$TitleEn};if($ActionEn){$ai['en']=$ActionEn};if($LogEn){$li['en']=$LogEn}
 if($LanguageTextJson){
  $map=$LanguageTextJson|ConvertFrom-Json
  foreach($entry in $map.PSObject.Properties){
   if($entry.Name -notmatch '^[A-Za-z0-9_-]{1,24}$'){throw 'Invalid translation language'}
   $v=$entry.Value
   if($v.title){if(([string]$v.title).Length -gt 120){throw 'Title too long'};$ti[$entry.Name]=[string]$v.title}
   if($v.action){if(([string]$v.action).Length -gt 400){throw 'Action too long'};$ai[$entry.Name]=[string]$v.action}
   if($v.log){if(([string]$v.log).Length -gt 1000){throw 'Log too long'};$li[$entry.Name]=[string]$v.log}
  }
 }
 if($Log){$logs+=@([ordered]@{at=$now;text=$Log;text_i18n=$li;source_language=$SourceLanguage})}
 $data=[ordered]@{version=1;id=$Id;title=$Title;title_i18n=$ti;status=$Status;percent=$p;action=$Action;action_i18n=$ai;source_language=$SourceLanguage;updated=$now;logs=@($logs)}
 $tmp=$path+'.'+[guid]::NewGuid().ToString('N')+'.tmp'
 [IO.File]::WriteAllText($tmp,($data|ConvertTo-Json -Depth 6),([Text.UTF8Encoding]::new($false)))
 if([IO.File]::Exists($path)){
  $back=$tmp+'.bak'
  for($attempt=0;$attempt -lt 5;$attempt++){
   try{[IO.File]::Replace($tmp,$path,$back);break}catch [IO.IOException]{if($attempt -ge 4){throw};Start-Sleep -Milliseconds 100}
  }
  if([IO.File]::Exists($back)){[IO.File]::Delete($back)}
 }else{[IO.File]::Move($tmp,$path)}
 $rp=Join-Path (Join-Path $dir 'reset-requests') ($Id+'.json')
 if(Test-Path -LiteralPath $rp){try{$rq=Get-Content -LiteralPath $rp -Raw -Encoding UTF8|ConvertFrom-Json;if($rq.project_id -eq $Id -and $rq.request_id -match '^[0-9a-f]{32}$' -and $rq.status -in @('pending','accepted')){$data['reset_request']=$rq}}catch{}}
 $data|ConvertTo-Json -Depth 6 -Compress
}finally{if($held){$mutex.ReleaseMutex()};$mutex.Dispose()}
