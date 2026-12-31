$ErrorActionPreference='Stop'
$root=$PSScriptRoot;$pwsh=(Get-Process -Id $PID).Path;$checks=@()
foreach($mode in @('exit_failure','missing_report','timeout','malformed_report','valid_sequence')){
 $dir=Join-Path $root ('runner_self_'+$mode);New-Item -ItemType Directory -Path $dir|Out-Null;Copy-Item (Join-Path $root 'Invoke-Gate.ps1') $dir
 $a=Join-Path $dir 'a.json';$b=Join-Path $dir 'b.json';$marker=Join-Path $dir 'b_started.txt'
 $command=switch($mode){'exit_failure'{'exit 7'};'missing_report'{'exit 0'};'timeout'{'Start-Sleep -Seconds 5'};'malformed_report'{"[IO.File]::WriteAllText('$a','{}')"};'valid_sequence'{"[IO.File]::WriteAllText('$a','{`"status`":`"PASS`"}')"}}
 $plan=@([ordered]@{id='a';runtime=$pwsh;command=$command;report=$a;timeout_ms=$(if($mode -ceq 'timeout'){250}else{10000})},[ordered]@{id='b';runtime=$pwsh;command="[IO.File]::WriteAllText('$marker','started');[IO.File]::WriteAllText('$b','{`"status`":`"PASS`"}')";report=$b;timeout_ms=10000})
 $plan|ConvertTo-Json -Depth 10|Set-Content (Join-Path $dir 'gate_plan.json') -Encoding utf8
 & $pwsh -NoProfile -File (Join-Path $dir 'Invoke-Gate.ps1') -GateId a *> (Join-Path $dir 'a_invocation.log');$firstExit=$LASTEXITCODE
 $state=Get-Content (Join-Path $dir 'gate_state.json') -Raw|ConvertFrom-Json
 if($mode -ceq 'valid_sequence'){
  if($firstExit -ne 0 -or $state.results[0].status -cne 'PASS' -or $state.results[1].status -cne 'NOT_RUN'){throw 'RUNNER_VALID_A'}
  & $pwsh -NoProfile -File (Join-Path $dir 'Invoke-Gate.ps1') -GateId b *> (Join-Path $dir 'b_invocation.log')
  if($LASTEXITCODE -ne 0 -or -not (Test-Path $marker)){throw 'RUNNER_VALID_B'}
 }else{
  $expected=switch($mode){'exit_failure'{'GATE_EXIT_7'};'missing_report'{'GATE_RESULT_MISSING'};'timeout'{'GATE_TIMEOUT'};'malformed_report'{'GATE_RESULT_NOT_PASS'}}
  if($firstExit -eq 0 -or $state.status -cne 'FAIL_STOP' -or $state.results[0].reason -cne $expected -or $state.results[1].status -cne 'NOT_RUN'){throw ('RUNNER_FAIL_STATE '+$mode)}
  & $pwsh -NoProfile -File (Join-Path $dir 'Invoke-Gate.ps1') -GateId b *> (Join-Path $dir 'b_blocked.log')
  if($LASTEXITCODE -eq 0 -or (Test-Path $marker)){throw ('RUNNER_FAILED_TO_BLOCK '+$mode)}
 }
 $checks+=[ordered]@{case=$mode;status='PASS';first_exit=$firstExit;next_invoked=($mode -ceq 'valid_sequence')}
}
[ordered]@{status='PASS';checks=$checks.Count;cases=$checks;fixture_gates_only=$true;dependent_processes_parallel=$false}|ConvertTo-Json -Depth 12|Set-Content (Join-Path $root 'runner_self_test.json') -Encoding utf8
Write-Host 'Sequential runner self-test PASS: 5 scenarios'