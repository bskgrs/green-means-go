param([Parameter(Mandatory=$true)][string]$GateId)
$ErrorActionPreference='Stop'
$manifest=Join-Path $PSScriptRoot 'gate_plan.json';$plan=Get-Content $manifest -Raw|ConvertFrom-Json
$stateFile=Join-Path $PSScriptRoot 'gate_state.json'
if(Test-Path $stateFile){$state=Get-Content $stateFile -Raw|ConvertFrom-Json}else{$state=[pscustomobject]@{status='ACTIVE';results=@(foreach($g in $plan){[pscustomobject]@{id=$g.id;status='NOT_RUN';exit_code=$null;reason=$null;started=$null;finished=$null;report_sha256=$null}})}}
if($state.status -cne 'ACTIVE'){throw 'ACCEPTANCE_STOPPED'}
if(@($state.results|Where-Object status -CEQ 'RUNNING').Count){throw 'GATE_ALREADY_RUNNING_OR_INTERRUPTED'}
$next=@($state.results|Where-Object status -CEQ 'NOT_RUN'|Select-Object -First 1)
if($next.Count -ne 1 -or $next[0].id -cne $GateId){throw 'GATE_ORDER_VIOLATION'}
$gate=@($plan|Where-Object id -CEQ $GateId)[0];$result=@($state.results|Where-Object id -CEQ $GateId)[0]
$logs=Join-Path $PSScriptRoot 'gates';New-Item -ItemType Directory -Force -Path $logs|Out-Null
if(Test-Path -LiteralPath $gate.report){throw 'GATE_REPORT_ALREADY_EXISTS'}
$result.started=[DateTime]::UtcNow.ToString('o');$result.status='RUNNING'
$state|ConvertTo-Json -Depth 20|Set-Content $stateFile -Encoding utf8
$reason=$null;$exitCode=$null;$process=$null
try{
 $psi=New-Object Diagnostics.ProcessStartInfo;$psi.FileName=$gate.runtime;$psi.UseShellExecute=$false;$psi.CreateNoWindow=$true;$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true
  if([IO.Path]::GetFileName($gate.runtime) -ieq 'powershell.exe'){
  $nativeModules=Join-Path ([IO.Path]::GetDirectoryName($gate.runtime)) 'Modules'
  $utilityManifest=Join-Path $nativeModules 'Microsoft.PowerShell.Utility/Microsoft.PowerShell.Utility.psd1'
  if(-not [IO.File]::Exists($utilityManifest)){throw 'NATIVE_PS5_UTILITY_MANIFEST_MISSING'}
  $psi.EnvironmentVariables['PSModulePath']=$nativeModules
 }
 $psi.Arguments='-NoProfile -ExecutionPolicy Bypass -EncodedCommand '+[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($gate.command))
 $process=New-Object Diagnostics.Process;$process.StartInfo=$psi
 if(-not $process.Start()){throw 'GATE_PROCESS_START_FAILED'}
 $out=$process.StandardOutput.ReadToEndAsync();$err=$process.StandardError.ReadToEndAsync()
 if(-not $process.WaitForExit([int]$gate.timeout_ms)){$process.Kill();$process.WaitForExit();throw 'GATE_TIMEOUT'}
 $exitCode=$process.ExitCode
 [IO.File]::WriteAllText((Join-Path $logs ($GateId+'.stdout.log')),$out.GetAwaiter().GetResult())
 [IO.File]::WriteAllText((Join-Path $logs ($GateId+'.stderr.log')),$err.GetAwaiter().GetResult())
 if($exitCode -ne 0){throw ('GATE_EXIT_'+$exitCode)}
 if(-not (Test-Path -LiteralPath $gate.report)){throw 'GATE_RESULT_MISSING'}
 $report=Get-Content -LiteralPath $gate.report -Raw|ConvertFrom-Json
 if($report.status -cne 'PASS'){throw 'GATE_RESULT_NOT_PASS'}
 $result.report_sha256=(Get-FileHash -LiteralPath $gate.report).Hash.ToLowerInvariant()
}catch{$reason=$_.Exception.Message}
finally{if($null -ne $process){if(-not $process.HasExited){$process.Kill();$process.WaitForExit()};$process.Dispose()}}
$result.exit_code=$exitCode;$result.reason=$reason;$result.finished=[DateTime]::UtcNow.ToString('o');$result.status=$(if($reason){'FAIL'}else{'PASS'})
if($reason){$state.status='FAIL_STOP'}elseif(@($state.results|Where-Object status -CNE 'PASS').Count -eq 0){$state.status='PASS'}
$state|ConvertTo-Json -Depth 20|Set-Content $stateFile -Encoding utf8
Write-Host ($GateId+' '+$result.status+' '+$reason)
if($reason){exit 1}