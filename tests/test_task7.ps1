param([string]$CanonicalRoot='C:\Projects\green-means-go',[Parameter(Mandatory=$true)][string]$ReportPath)
$ErrorActionPreference='Stop';$root=Split-Path -Parent $PSScriptRoot
. (Join-Path $CanonicalRoot 'reports\task5_baseline\baseline_core.ps1')
. (Join-Path $CanonicalRoot 'reports\task6_pace_evolution\diagnostic_core.ps1')
. (Join-Path $CanonicalRoot 'reports\task6_pace_evolution\trend_core.ps1')
. (Join-Path $root 'reports\task7_shrinkage\loss_core.ps1')
. (Join-Path $root 'reports\task7_shrinkage\shrinkage_core.ps1')
$passed=@();function Check($v,$name){if(-not $v){throw "FAIL $name"};$script:passed+=$name}
function Encode($v){ConvertTo-Json -InputObject $v -Depth 18 -Compress}
function Fixture {
    $lm=@{};$tm=@{};foreach($n in 1..7){$lm["S|D|$n"]=[pscustomobject]@{lap_end_session_s=100*$n;lap_time_s=(101-$n);tyre_life_laps=$n;stint_number=1;compound='I';source_row_index=$n}
        $tm["S|D|$n|R0"]=[pscustomobject]@{session='S';driver='D';driver_code='D';origin_lap=$n;target_lap=($n+1);origin_time=100*$n;target_end=100*($n+1);R='R0';origin_eligible=$true;stint=1;compound='I';age=$n;episode='E';rain=$false;weather_status='KNOWN';weather_time=100*$n;track='1';origin_support='UNSUPPORTED';realized_status='SUPPORTED';target_status='CONFIRMED'}}
    return [pscustomobject]@{laps=$lm;links=$tm;q=(Get-Origin $tm['S|D|4|R0'])}
}
$fit=Get-LambdaFit @([pscustomobject]@{T=4.;actual_change=1.})
Check ($fit.lambda -eq .25 -and $fit.rmse_lambda -eq .25) 'fractional_MAE_RMSE_optimum_no_integer_rounding'
Check ((Get-LambdaFit @([pscustomobject]@{T=1.;actual_change=-1.})).lambda -eq 0) 'negative_optimum_constrained_to_zero'
Check ((Get-LambdaFit @([pscustomobject]@{T=1.;actual_change=2.})).lambda -eq 1) 'above_one_constrained'
$fit=Get-LambdaFit @([pscustomobject]@{T=1.;actual_change=0.},[pscustomobject]@{T=1.;actual_change=1.})
Check ($fit.minimizer_low -eq 0 -and $fit.minimizer_high -eq 1 -and $fit.lambda -eq 0) 'flat_interval_smallest_minimizer'
Check (-not (Get-LambdaFit @()).identified) 'empty_loss_unidentified'
Check (-not (Get-LambdaFit @([pscustomobject]@{T=0.;actual_change=2.})).identified) 'zero_increment_unidentified'
$f=Fixture;$p=Get-ShrinkageRecord $f.q $f.laps $f.links
Check ($p.lambda_value -eq 1 -and $p.shrinkage_prediction -eq 96 -and $p.lambda_training_count -eq 2) 'linear_fixture_learns_only_revealed_pairs'
Check ($p.lambda_history_end -eq $f.q.time) 'equal_origin_completion_is_permitted'
Check ($p.lambda_training_keys -notcontains 'S|D|4|5|R0') 'current_target_not_training'
$f.q=Get-Origin $f.links['S|D|2|R0'];$p=Get-ShrinkageRecord $f.q $f.laps $f.links
Check ($p.lambda_source -eq 'COLD_START_B0' -and $p.lambda_value -eq 0 -and $p.shrinkage_prediction -eq $p.B0_prediction) 'explicit_cold_start'
$f.q=Get-Origin $f.links['S|D|1|R0'];$p=Get-ShrinkageRecord $f.q $f.laps $f.links
Check ($p.lambda_source -eq 'B0_NO_TREND' -and $null -eq $p.trend_increment -and $p.point_available) 'no_trend_not_imputed_zero'
$f.q.age=$null;$f.q.direct_status='UNKNOWN';$p=Get-ShrinkageRecord $f.q $f.laps $f.links
Check (-not $p.point_available -and $null -eq $p.lambda_value -and $null -eq $p.direct_support) 'unknown_origin_abstains'
$f=Fixture;$p=Get-ShrinkageRecord $f.q $f.laps $f.links;$before=Encode $p
$f.laps['S|D|5'].lap_time_s=900;$f.links['S|D|4|R0'].realized_status='UNKNOWN'
Check ($before -ceq (Encode (Get-ShrinkageRecord $f.q $f.laps $f.links))) 'target_and_current_scenario_mutation'
$f.laps['S|D|6'].lap_time_s=800;$f.laps['S|D|6'].tyre_life_laps=999
Check ($before -ceq (Encode (Get-ShrinkageRecord $f.q $f.laps $f.links))) 'future_value_age_mutation'
$f.laps['S|D|3'].lap_time_s=120
Check ($before -cne (Encode (Get-ShrinkageRecord $f.q $f.laps $f.links))) 'legitimate_past_positive_control'
$f=Fixture;$f.links['S|D|3|R0'].realized_status='UNKNOWN';$p=Get-ShrinkageRecord $f.q $f.laps $f.links
Check ($p.lambda_training_count -eq 0) 'compatibility_break_resets_learning'
$f=Fixture;$f.q.R='R1';Check ((Get-ShrinkageRecord $f.q $f.laps $f.links).lambda_training_count -eq 0) 'no_cross_R_learning'
$f=Fixture;$reversed=@{};foreach($k in @($f.laps.Keys|Sort-Object -Descending)){$reversed[$k]=$f.laps[$k]}
Check ((Encode (Get-ShrinkageRecord $f.q $reversed $f.links)) -ceq (Encode (Get-ShrinkageRecord $f.q $f.laps $f.links))) 'input_order_invariant'

$laps=Get-Content (Join-Path $CanonicalRoot 'outputs\runs\20260927T181654726439Z\original\completed_laps.json') -Raw|ConvertFrom-Json
$links=Get-Content (Join-Path $CanonicalRoot 'reports\task4_closure\original\transitions.json') -Raw|ConvertFrom-Json
$lm=@{};$tm=@{};$dl=@{};$dt=@{};foreach($v in $laps){$lm["$($v.session_id)|$($v.driver_number)|$($v.lap_number)"]=$v;if(-not $dl.ContainsKey($v.driver_number)){$dl[$v.driver_number]=@()};$dl[$v.driver_number]+=$v};foreach($v in $links){$tm["$($v.session)|$($v.driver)|$($v.origin_lap)|$($v.R)"]=$v;$k="$($v.driver)|$($v.R)";if(-not $dt.ContainsKey($k)){$dt[$k]=@()};$dt[$k]+=$v}
$prefix=0;$targetTests=0;$futureTests=0;$provenance=0;$weighted=0
foreach($l in $links){if(-not $l.origin_eligible){continue};$q=Get-Origin $l;$p=Get-ShrinkageRecord $q $lm $tm;$full=Encode $p;$pl=@{};$pt=@{}
    foreach($v in $dl[$q.driver]){if($v.lap_number -le $q.n -and $v.lap_end_session_s -le $q.time){$pl["$($v.session_id)|$($v.driver_number)|$($v.lap_number)"]=$v}}
    foreach($v in $dt["$($q.driver)|$($q.R)"]){if($v.origin_lap -lt $q.n -and $null -ne $v.target_end -and $v.target_end -le $q.time){$pt["$($v.session)|$($v.driver)|$($v.origin_lap)|$($v.R)"]=$v}}
    if($full -cne (Encode (Get-ShrinkageRecord $q $pl $pt))){throw "Prefix failure $($l.key)"};$prefix++
    $tk="$($q.session)|$($q.driver)|$($q.n+1)";if($lm.ContainsKey($tk)){$save=$lm[$tk].lap_time_s;try{$lm[$tk].lap_time_s+=1000;if($full -cne (Encode (Get-ShrinkageRecord $q $lm $tm))){throw 'Target leak'}}finally{$lm[$tk].lap_time_s=$save};$targetTests++}
    $changed=@();try{foreach($v in $dl[$q.driver]){if($v.lap_number -gt $q.n+1){$changed+=@{row=$v;time=$v.lap_time_s;age=$v.tyre_life_laps};$v.lap_time_s=99999;$v.tyre_life_laps=999}};if($changed.Count){if($full -cne (Encode (Get-ShrinkageRecord $q $lm $tm))){throw 'Future leak'};$futureTests++}}finally{foreach($v in $changed){$v.row.lap_time_s=$v.time;$v.row.tyre_life_laps=$v.age}}
    foreach($v in $p.lambda_training_records){if($v.target_lap -gt $q.n -or $v.target_end -gt $q.time -or $v.origin_lap -ge $q.n){throw 'Training cutoff violation'};if([math]::Abs(($v.target_value-$v.B0)-$v.actual_change) -gt 1e-9 -or [math]::Abs(($v.B2-$v.B0)-$v.T) -gt 1e-9){throw 'Training arithmetic'};$provenance++}
    if($p.lambda_source -eq 'PAST_ONLY_LEVEL0_MAE'){
        # Independent weighted-median characterization of absolute-loss minimizer.
        $items=@($p.lambda_training_records|Where-Object {$_.T -ne 0}|ForEach-Object {[pscustomobject]@{ratio=($_.actual_change/$_.T);weight=[math]::Abs($_.T)}}|Sort-Object ratio)
        $half=($items.weight|Measure-Object -Sum).Sum/2.;$cum=0.;$answer=$null;foreach($v in $items){$cum+=$v.weight;if($cum -ge $half){$answer=$v.ratio;break}}
        $answer=[math]::Max([double]0,[math]::Min([double]1,[double]$answer));if([math]::Abs($answer-$p.lambda_value) -gt 1e-9){throw 'Independent weighted median mismatch'};$weighted++
    }
}
if(Test-Path $ReportPath){throw 'Do not overwrite evidence'}
[ordered]@{focused_checks=$passed.Count;checks=$passed;prefix_comparisons=$prefix;target_mutations=$targetTests;future_mutations=$futureTests;training_records_checked=$provenance;independent_lambda_checks=$weighted;failures=0;python_executed=$false;script_hash=(Get-FileHash $PSCommandPath).Hash.ToLowerInvariant()}|ConvertTo-Json -Depth 6|Set-Content $ReportPath -Encoding UTF8
"PASS focused=$($passed.Count) prefix=$prefix target=$targetTests future=$futureTests lambda=$weighted"
