param([string]$CanonicalRoot='C:\Projects\green-means-go',[Parameter(Mandatory=$true)][string]$ReportPath)
$ErrorActionPreference='Stop';$saveReport=$ReportPath
. (Join-Path $PSScriptRoot '../reports/task8_2_executor/executor_core.ps1') -CanonicalRoot $CanonicalRoot
. (Join-Path $PSScriptRoot '../reports/task8_2_executor/report_core.ps1')
$ReportPath=$saveReport;$passed=New-Object Collections.Generic.List[string]
function Test-Check($Condition,[string]$Name){if(-not $Condition){throw ('FAIL '+$Name)};$passed.Add($Name)}
function Test-Reject([scriptblock]$Action,[string]$Name){$rejected=$false;try{& $Action}catch{$rejected=$true};Test-Check $rejected $Name}
function Test-Encode($Value){ConvertTo-Json -InputObject $Value -Depth 100 -Compress}
function Test-Fixture([string]$Session,[double]$Offset=0){
 $laps=@();$links=@();foreach($n in 1..7){$laps += [pscustomobject]@{session_id=$Session;driver_number='D';lap_number=$n;lap_end_session_s=100*$n;lap_time_s=101-$n+$Offset;tyre_life_laps=$n;stint_number=1;compound='I';source_row_index=$n}
  $links += [pscustomobject]@{key="$Session|D|$n|$($n+1)|R0";session=$Session;driver='D';driver_code='D';origin_lap=$n;target_lap=$n+1;origin_time=100*$n;target_end=100*($n+1);R='R0';origin_eligible=$true;stint=1;compound='I';age=$n;episode='E';rain=$false;weather_status='KNOWN';weather_time=100*$n;track='1';origin_support='UNSUPPORTED';realized_status='SUPPORTED';target_status='CONFIRMED'}
 };return [pscustomobject]@{laps=$laps;links=$links}
}
Test-Check (@($registry.dependency_sha256.PSObject.Properties).Count -eq 36) '36_frozen_dependencies_verified_before_import'
Test-Check (@($registry.input_file_sha256.PSObject.Properties).Count -eq 253) '253_frozen_inputs_verified'
Test-Reject {Assert-ExecutorScope '2025-02-R'} 'external_default_rejected'
Test-Reject {Assert-ExecutorScope '2024-01-R'} '2024_rejected'
Test-Reject {Assert-ExecutorScope '2025-02-R' 'ExternalAuthorized'} 'external_missing_authorization_rejected'
Assert-ExecutorScope '2025-01-R';$passed.Add('Australia_validation_allowed')
$a=Test-Fixture 'SYNTHETIC-A';$b=Test-Fixture 'SYNTHETIC-B' 50
$sa=New-ExecutorSessionState $a.laps $a.links 'SYNTHETIC-A';$pa=Get-ExecutorForecast $sa $a.links[3]
$sb=New-ExecutorSessionState $b.laps $b.links 'SYNTHETIC-B';$pb=Get-ExecutorForecast $sb $b.links[3]
foreach($model in @('B0','B1','B2','S1')){Test-Check (@($pb.$model.history_keys|Where-Object {$_ -cnotmatch '^SYNTHETIC-B\|'}).Count -eq 0) ($model+'_history_session_isolated')}
Test-Check (@($pb.S1.lambda_training_keys|Where-Object {$_ -cnotmatch '^SYNTHETIC-B\|'}).Count -eq 0) 'S1_training_session_isolated'
Test-Check ($pb.S1.shrinkage_prediction-$pa.S1.shrinkage_prediction -eq 50) 'session_B_uses_own_values'
Test-Reject {New-ExecutorSessionState ($a.laps+$b.laps) $a.links 'SYNTHETIC-A'} 'mixed_sessions_rejected'
Test-Reject {Get-ExecutorForecast $sb $a.links[3]} 'foreign_origin_rejected'
Test-Reject {New-ExecutorSessionState ($a.laps+@($a.laps[0])) $a.links 'SYNTHETIC-A'} 'duplicate_laps_rejected'
$cold=Get-ExecutorForecast $sa $a.links[1];Test-Check ($cold.S1.lambda_value -eq 0 -and $cold.S1.lambda_source -ceq 'COLD_START_B0') 'cold_start_zero'
$noTrend=Get-ExecutorForecast $sa $a.links[0];Test-Check ($null -eq $noTrend.S1.trend_increment -and $noTrend.S1.lambda_source -ceq 'B0_NO_TREND') 'no_trend_null_T'
$fit=Get-LambdaFit @([pscustomobject]@{T=1.;actual_change=0.},[pscustomobject]@{T=1.;actual_change=1.})
Test-Check ($fit.lambda -eq 0 -and $fit.minimizer_high -eq 1) 'smallest_minimizer_tie'
$original=Test-Encode $pa;$a.laps[4].lap_time_s+=1000;$mut=New-ExecutorSessionState $a.laps $a.links 'SYNTHETIC-A'
Test-Check ($original -ceq (Test-Encode (Get-ExecutorForecast $mut $a.links[3]))) 'synthetic_current_target_no_leak'
$before=@(Get-ExecutorEvaluation $sa $a.links[3] $pa);$after=@(Get-ExecutorEvaluation $mut $a.links[3] $pa)
Test-Check ($after[0].error_target_minus_forecast_s-$before[0].error_target_minus_forecast_s -eq 1000) 'target_mutation_changes_score_only'
$a.laps[5].lap_time_s+=2000;$a.laps[5].tyre_life_laps=999;$mut=New-ExecutorSessionState $a.laps $a.links 'SYNTHETIC-A'
Test-Check ($original -ceq (Test-Encode (Get-ExecutorForecast $mut $a.links[3]))) 'synthetic_future_no_leak'
$a.laps[2].lap_time_s+=20;$mut=New-ExecutorSessionState $a.laps $a.links 'SYNTHETIC-A'
Test-Check ($original -cne (Test-Encode (Get-ExecutorForecast $mut $a.links[3]))) 'past_positive_control'
$lapPath=Join-Path $CanonicalRoot 'outputs/runs/20260927T181654726439Z/original/completed_laps.json'
$laps=@(Read-ExecutorJson $lapPath);$links=@(Read-ExecutorJson (Join-Path $CanonicalRoot 'reports/task4_closure/original/transitions.json'))
$state=New-ExecutorSessionState $laps $links '2025-01-R';$tested=0;$training=0;$independentLambda=0;$scoringChanges=0
foreach($r in @('R0','R1','R2','R3')){
 $selected=@($links|Where-Object {$_.R -ceq $r -and $_.origin_eligible}|Sort-Object origin_time)
 $chosen=@();foreach($link in $selected){$p=Get-ExecutorForecast $state $link;if($p.S1.lambda_source -eq 'PAST_ONLY_LEVEL0_MAE' -and $p.S1.lambda_training_count -ge 2){$chosen+= $link;if($chosen.Count -eq 3){break}}}
 foreach($link in $chosen){
  $p=Get-ExecutorForecast $state $link;$encoded=Test-Encode $p
  $prefixLaps=@($laps|Where-Object {$_.lap_end_session_s -le $link.origin_time});$prefixLinks=@($links|Where-Object {$_.origin_time -le $link.origin_time})
  $prefix=New-ExecutorSessionState $prefixLaps $prefixLinks '2025-01-R'
  Test-Check ($encoded -ceq (Test-Encode (Get-ExecutorForecast $prefix $link))) ($link.key+'_prefix_all_models')
  $targetKey="2025-01-R|$($link.driver)|$($link.target_lap)";$changed=New-ExecutorSessionState $laps $links '2025-01-R';$changed.lapMap[$targetKey].lap_time_s+=1000
  Test-Check ($encoded -ceq (Test-Encode (Get-ExecutorForecast $changed $link))) ($link.key+'_target_all_payloads')
  $before=@(Get-ExecutorEvaluation $state $link $p);$after=@(Get-ExecutorEvaluation $changed $link $p)
  if($before[0].scored){Test-Check ([Math]::Abs($after[0].error_target_minus_forecast_s-$before[0].error_target_minus_forecast_s-1000) -le 1e-9) ($link.key+'_score_changed');$scoringChanges++}
  foreach($v in $changed.lapMap.Values){if($v.lap_number -gt $link.target_lap -and $v.driver_number -ceq $link.driver){$v.lap_time_s=90000;$v.tyre_life_laps=999}}
  Test-Check ($encoded -ceq (Test-Encode (Get-ExecutorForecast $changed $link))) ($link.key+'_future_all_payloads')
  foreach($t in $p.S1.lambda_training_records){
   Test-Check ($t.origin_lap -lt $link.origin_lap -and $t.target_lap -le $link.origin_lap -and $t.target_end -le $link.origin_time) ($t.key+'_cutoff')
   $past=$state.linkMap["2025-01-R|$($link.driver)|$($t.origin_lap)|$r"];$issued=Get-ExecutorForecast $state $past
   Test-Check ($issued.B0.point_available -and $issued.B2.point_available -and [Math]::Abs($issued.B0.point_forecast_s-$t.B0) -le 1e-9 -and [Math]::Abs($issued.B2.point_forecast_s-$t.B2) -le 1e-9 -and $past.stint -eq $link.stint -and $past.compound -ceq $link.compound -and $past.episode -ceq $link.episode -and $past.rain -ceq $link.rain) ($t.key+'_prior_issued_reconstruction');$training++
  }
  $ratios=@($p.S1.lambda_training_records|Where-Object T -NE 0|ForEach-Object {[pscustomobject]@{ratio=$_.actual_change/$_.T;weight=[Math]::Abs($_.T)}}|Sort-Object ratio);$half=($ratios.weight|Measure-Object -Sum).Sum/2;$cum=0.;$answer=$null
  foreach($v in $ratios){$cum+=$v.weight;if($cum -ge $half){$answer=$v.ratio;break}};$answer=[Math]::Max(0.,[Math]::Min(1.,[double]$answer))
  Test-Check ([Math]::Abs($answer-$p.S1.lambda_value) -le 1e-9) ($link.key+'_independent_weighted_median_lambda');$independentLambda++;$tested++
 }
}
if(Test-Path -LiteralPath $ReportPath){throw 'Evidence already exists'}
$result=[ordered]@{result='PASS';checks=$passed.Count;names=@($passed.ToArray());Australian_origins=$tested;training_pairs_reconstructed=$training;independent_lambda_checks=$independentLambda;target_score_changes=$scoringChanges;external_performance=$false;oracle_executed=$false;python_executed=$false;runtime=$PSVersionTable.PSVersion.ToString()}
[IO.File]::WriteAllText($ReportPath,($result|ConvertTo-Json -Depth 100),(New-Object Text.UTF8Encoding($false)));Write-Host ('Executor adapter tests PASS: '+$passed.Count)
