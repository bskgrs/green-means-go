param([Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../reports/task8_2_executor/executor_core.ps1')
$new=@(Read-ExecutorJson (Join-Path $OutputDirectory 'native_evaluation.json'))
$old5=@(Read-ExecutorJson "$CanonicalRoot/outputs/runs/task5_20261004/final_original/evaluation.json")
$old6=@(Read-ExecutorJson "$CanonicalRoot/outputs/runs/task6_20261004/original/evaluation.json")
$old7=@(Read-ExecutorJson "$CanonicalRoot/outputs/runs/task7_20261004/rolling_origin_final/evaluation.json")
$map=@{};foreach($e in $new){$k=$e.key+'|'+$e.model;if($map.ContainsKey($k)){throw 'Duplicate evaluation'};$map[$k]=$e}
$checks=0;$fail=New-Object Collections.Generic.List[object]
function Check($a,$b,$path){$script:checks++;if($null -eq $a -or $null -eq $b){$same=$null -eq $a -and $null -eq $b}elseif($a -is [ValueType] -and $b -is [ValueType] -and $a -isnot [bool] -and $b -isnot [bool]){$same=[Math]::Abs([double]$a-[double]$b) -le 1e-9}else{$same=$a -ceq $b};if(-not $same){$fail.Add([pscustomobject]@{path=$path;actual=$a;expected=$b})}}
foreach($old in $old5+$old6+$old7){
 $model=$(if($old.PSObject.Properties.Name -contains 'baseline'){$old.baseline}elseif($old.PSObject.Properties.Name -contains 'shrinkage_error'){'S1'}else{'B2'})
 $e=$map[$old.key+'|'+$model]
 foreach($pair in @(@('origin_eligible','origin_selected'),@('point_available','point_available'),@('target_observed','target_observed'),@('target_status','target_status'),@('scenario_status','scenario_status'),@('scored','evaluable'))){Check $e.($pair[0]) $old.($pair[1]) ($old.key+'|'+$model+'/'+$pair[0])}
 $targetField=$(if($model -eq 'S1'){'target_value'}else{'target_value_s'});$errorField=$(if($model -eq 'S1'){'shrinkage_error'}else{'error_s'})
 Check $e.target_value $old.$targetField ($e.key+'/target');Check $e.error_target_minus_forecast_s $old.$errorField ($e.key+'/error')
}
if($fail.Count){$fail|ConvertTo-Json -Depth 20|Set-Content -LiteralPath (Join-Path $OutputDirectory 'evaluation_mismatches.json');throw 'SCIENTIFIC_EVALUATION_PARITY_MISMATCH'}
$oldMetrics=@(Read-ExecutorJson "$CanonicalRoot/outputs/runs/task5_20261004/final_original/metrics.json")
$oldSummary6=@(Read-ExecutorJson "$CanonicalRoot/outputs/runs/task6_20261004/original/summary.json")
$oldSummary7=@(Read-ExecutorJson "$CanonicalRoot/outputs/runs/task7_20261004/rolling_origin_final/summary.json")
$oldPairs6=@(Read-ExecutorJson "$CanonicalRoot/outputs/runs/task6_20261004/original/paired.json")
$oldPairs7=@(Read-ExecutorJson "$CanonicalRoot/outputs/runs/task7_20261004/rolling_origin_final/paired.json")
$summary=@()
foreach($r in @('R0','R1','R2','R3')){
 $metrics=@{};$pairs=@{}
 foreach($model in @('B0','B1','B2','S1')){$rows=@($new|Where-Object {$_.R -eq $r -and $_.model -eq $model -and $_.scored});$metrics[$model]=Get-ErrorSummary $rows.error_target_minus_forecast_s}
 foreach($old in @($oldMetrics|Where-Object R -EQ $r)){foreach($p in $old.metrics.PSObject.Properties){Check $metrics[$old.baseline].($p.Name) $p.Value ($r+'/'+$old.baseline+'/'+$p.Name)}}
 foreach($candidate in @('B1','B2','S1')){
  $members=@($new|Where-Object {$_.R -eq $r -and $_.model -eq $candidate -and $_.scored -and $map[$_.key+'|B0'].scored}|Sort-Object key)
  foreach($e in $members){Check $e.target_value $map[$e.key+'|B0'].target_value ($e.key+'/paired_target')}
  $pairs[$candidate]=[pscustomobject]@{keys=@($members.key);B0=(Get-ErrorSummary @($members|ForEach-Object {$map[$_.key+'|B0'].error_target_minus_forecast_s}));candidate=(Get-ErrorSummary $members.error_target_minus_forecast_s)}
  if($candidate -ne 'B1'){$reference=$(if($candidate -eq 'B2'){@($oldPairs6|Where-Object R -EQ $r)}else{@($oldPairs7|Where-Object R -EQ $r)});Check ($members.key -join ';') (($reference.key|Sort-Object)-join ';') ($r+'/'+$candidate+'/pair_keys')}
 }
 $s6=@($oldSummary6|Where-Object R -EQ $r)[0];$s7=@($oldSummary7|Where-Object R -EQ $r)[0]
 foreach($p in $s6.paired.B0.PSObject.Properties){Check $pairs.B2.B0.($p.Name) $p.Value ($r+'/B2pairB0/'+$p.Name)}
 foreach($p in $s6.paired.B2.PSObject.Properties){Check $pairs.B2.candidate.($p.Name) $p.Value ($r+'/B2pair/'+$p.Name)}
 foreach($p in $s7.full_paired.B0.PSObject.Properties){Check $pairs.S1.B0.($p.Name) $p.Value ($r+'/S1pairB0/'+$p.Name)}
 foreach($p in $s7.full_paired.S.PSObject.Properties){Check $pairs.S1.candidate.($p.Name) $p.Value ($r+'/S1pair/'+$p.Name)}
 $summary += [pscustomobject]@{R=$r;metrics=$metrics;pairs=$pairs}
}
$result=[ordered]@{result=$(if($fail.Count){'FAIL'}else{'PASS'});checks=$checks;rows=$new.Count;summary=$summary;mismatches=@($fail.ToArray());external_performance=$false;oracle=$false}
[IO.File]::WriteAllText((Join-Path $OutputDirectory 'evaluation_parity.json'),($result|ConvertTo-Json -Depth 100),(New-Object Text.UTF8Encoding($false)))
if($fail.Count){throw 'SCIENTIFIC_AGGREGATE_PARITY_MISMATCH'}
Write-Host ('Evaluation/key/pair/aggregate parity PASS; checks='+$checks)
