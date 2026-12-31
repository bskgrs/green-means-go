param([string]$CanonicalRoot='C:\Projects\green-means-go',[Parameter(Mandatory=$true)][string]$ReportPath)
$ErrorActionPreference='Stop';$root=Split-Path -Parent $PSScriptRoot
. (Join-Path $CanonicalRoot 'reports\task5_baseline\baseline_core.ps1')
. (Join-Path $root 'reports\task6_pace_evolution\diagnostic_core.ps1')
. (Join-Path $root 'reports\task6_pace_evolution\trend_core.ps1')
$passed=@();function Check($ok,$name){if(-not $ok){throw "FAIL: $name"};$script:passed+=$name}
function Encode($v){ConvertTo-Json -InputObject $v -Depth 12 -Compress}
function Fixture {
    $lm=@{};$tm=@{};foreach($n in 1..6){$lm["S|D|$n"]=[pscustomobject]@{lap_end_session_s=($n*100);lap_time_s=(102-2*$n);tyre_life_laps=($n+10);stint_number=1;compound='I';source_row_index=$n}
        $tm["S|D|$n|R0"]=[pscustomobject]@{session='S';driver='D';driver_code='DRV';origin_lap=$n;target_lap=($n+1);origin_time=($n*100);target_end=(($n+1)*100);R='R0';origin_eligible=$true;stint=1;compound='I';age=($n+10);episode='E';rain=$false;weather_status='KNOWN';weather_time=($n*100);track='1';origin_support='UNSUPPORTED';realized_status='SUPPORTED';target_status='CONFIRMED'}}
    return [pscustomobject]@{laps=$lm;links=$tm;q=(Get-Origin $tm['S|D|3|R0'])}
}
$f=Fixture;$h=Get-History $f.q $f.laps $f.links;$p=Get-TrendRecord $f.q $h
Check ([math]::Abs($p.point_forecast_s-94) -lt 1e-12 -and $p.local_pace_slope_seconds_per_age_unit -eq -2 -and $p.location_at_origin_s -eq 96) 'hand_calculated_linear_prediction'
Check ($p.age_zero_intercept_s -eq 122 -and $p.centering_age -eq 12 -and $p.sxx -eq 2) 'centered_parameter_arithmetic'
Check ((Get-Geometry $h.history).age_lap_aliased) 'age_lap_alias_detected'
$shift=Encode $p;$f.q.age-=10;foreach($v in $f.laps.Values){$v.tyre_life_laps-=10};foreach($v in $f.links.Values){$v.age-=10};$z=Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links)
Check ($z.point_forecast_s -eq $p.point_forecast_s -and $z.local_pace_slope_seconds_per_age_unit -eq -2) 'coordinate_shift_prediction_invariant'
$f=Fixture;$f.q=Get-Origin $f.links['S|D|2|R0'];$p=Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links)
Check ($p.point_forecast_s -eq 96 -and $p.zero_residual_df -and $null -eq $p.interval_level) 'two_points_identified_not_precise'
$f.q=Get-Origin $f.links['S|D|1|R0'];$p=Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links)
Check (-not $p.point_available -and $null -eq $p.point_forecast_s -and $null -eq $p.baseline_used -and $null -eq $p.fallback_reason) 'single_point_abstention_no_fallback'
$f=Fixture;$f.q.age=$null;$f.q.direct_status='UNKNOWN';$p=Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links)
Check (-not $p.point_available -and $null -eq $p.direct_support) 'unknown_origin_preserved'
$f=Fixture;$h=Get-History $f.q $f.laps $f.links;foreach($v in $h.history){$v.age=13};$p=Get-TrendRecord $f.q $h
Check (-not $p.point_available -and 'no_age_variation' -in $p.abstention_reasons) 'constant_age_abstains'
$f=Fixture;$h=Get-History $f.q $f.laps $f.links;$h.history[1].lap=5
Check (-not (Get-TrendRecord $f.q $h).point_available) 'numbered_gap_abstains'
$f=Fixture;$h=Get-History $f.q $f.laps $f.links;$h.history[1].end=100
Check (-not (Get-TrendRecord $f.q $h).point_available) 'unordered_completion_abstains'
$f=Fixture;$h=Get-History $f.q $f.laps $f.links;$h.history[1].key=$h.history[0].key
Check (-not (Get-TrendRecord $f.q $h).point_available) 'duplicate_history_abstains'
$f=Fixture;$h=Get-History $f.q $f.laps $f.links;$h.history[1].value=[double]::NaN
Check (-not (Get-TrendRecord $f.q $h).point_available) 'nonfinite_history_abstains'
$f=Fixture;$p=Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links);$original=Encode $p
Check ($p.direct_support -eq $false -and $p.extrapolation_status -eq 'EXTRAPOLATED_AGE' -and $p.borrowing_level -eq 0 -and $p.strict_support_forecast_status -eq 'INSUFFICIENT_EVIDENCE') 'support_and_extrapolation_unchanged'
$f.laps['S|D|4'].lap_time_s=999;$f.links['S|D|3|R0'].realized_status='UNKNOWN'
Check ($original -ceq (Encode (Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links)))) 'target_outcome_and_scenario_mutation'
Check (($f.laps['S|D|4'].lap_time_s-$p.point_forecast_s) -eq 905) 'revealed_target_changes_only_error'
$f.laps['S|D|5'].lap_time_s=777;$f.laps['S|D|5'].tyre_life_laps=1000;$f.links['S|D|5|R0'].stint=999
Check ($original -ceq (Encode (Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links)))) 'later_future_mutation_payload_invariant'
$f.laps['S|D|3'].lap_time_s+=3
Check ($original -cne (Encode (Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links)))) 'admitted_past_positive_control'
$f=Fixture;$f.links['S|D|2|R0'].target_end=999;$a=Encode (Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links));$f.links.Remove('S|D|2|R0')
Check ($a -ceq (Encode (Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links)))) 'future_link_absence_metadata_invariant'
$f=Fixture;$reordered=@{};foreach($k in @($f.laps.Keys|Sort-Object -Descending)){$reordered[$k]=$f.laps[$k]}
Check ((Encode (Get-TrendRecord $f.q (Get-History $f.q $reordered $f.links))) -ceq (Encode (Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links)))) 'input_order_invariant'
$f=Fixture;$f.q.R='R1';Check (-not (Get-TrendRecord $f.q (Get-History $f.q $f.laps $f.links)).point_available) 'R_history_not_pooled'
$d=Get-Distribution @(-2,0,2,4);Check ($d.mean -eq 1 -and $d.median -eq 1 -and $d.q1 -eq -0.5 -and $d.q3 -eq 2.5) 'linear_quantile_arithmetic'
Check ($null -eq (Get-Distribution @()).mean) 'empty_distribution_null'
$m=Get-PairedSummary @([pscustomobject]@{B0_error_s=-2;B2_error_s=1;delta_s=-1},[pscustomobject]@{B0_error_s=1;B2_error_s=3;delta_s=2})
Check ($m.n -eq 2 -and $m.delta.mean -eq 0.5 -and $m.improved -eq 1 -and $m.worsened -eq 1 -and $m.B2.mae_s-$m.B0.mae_s -eq $m.delta.mean) 'paired_loss_identity'

$laps=Get-Content (Join-Path $CanonicalRoot 'outputs\runs\20260927T181654726439Z\original\completed_laps.json') -Raw|ConvertFrom-Json
$ledger=Get-Content (Join-Path $CanonicalRoot 'reports\task4_closure\original\transitions.json') -Raw|ConvertFrom-Json
$lm=@{};$tm=@{};$dl=@{};$dt=@{}
foreach($l in $laps){$lm["$($l.session_id)|$($l.driver_number)|$($l.lap_number)"]=$l;if(-not $dl.ContainsKey($l.driver_number)){$dl[$l.driver_number]=@()};$dl[$l.driver_number]+=$l}
foreach($l in $ledger){$tm["$($l.session)|$($l.driver)|$($l.origin_lap)|$($l.R)"]=$l;$k="$($l.driver)|$($l.R)";if(-not $dt.ContainsKey($k)){$dt[$k]=@()};$dt[$k]+=$l}
$prefixCount=0;$targetCount=0;$futureCount=0
foreach($l in $ledger){if(-not $l.origin_eligible){continue};$q=Get-Origin $l;$pl=@{};$pt=@{}
    foreach($v in $dl[$q.driver]){if($v.lap_number -le $q.n -and $null -ne $v.lap_end_session_s -and $v.lap_end_session_s -le $q.time){$pl["$($v.session_id)|$($v.driver_number)|$($v.lap_number)"]=$v}}
    foreach($v in $dt["$($q.driver)|$($q.R)"]){if($v.origin_lap -lt $q.n -and $null -ne $v.target_end -and $v.target_end -le $q.time){$pt["$($v.session)|$($v.driver)|$($v.origin_lap)|$($v.R)"]=$v}}
    $full=Encode (Get-TrendRecord $q (Get-History $q $lm $tm));$prefix=Encode (Get-TrendRecord $q (Get-History $q $pl $pt))
    if($full -cne $prefix){throw "Prefix mismatch $($l.key)"};$prefixCount++
    $targetKey="$($q.session)|$($q.driver)|$($q.n+1)";if($lm.ContainsKey($targetKey)){$save=$lm[$targetKey].lap_time_s;try{$lm[$targetKey].lap_time_s+=1000;if($full -cne (Encode (Get-TrendRecord $q (Get-History $q $lm $tm)))){throw 'Target mutation changed payload'}}finally{$lm[$targetKey].lap_time_s=$save};$targetCount++}
    $changed=@();try{foreach($v in $dl[$q.driver]){if($v.lap_number -gt $q.n+1){$changed+=@{row=$v;time=$v.lap_time_s;age=$v.tyre_life_laps};$v.lap_time_s=99999;$v.tyre_life_laps=999}}
        if($changed.Count){if($full -cne (Encode (Get-TrendRecord $q (Get-History $q $lm $tm)))){throw 'Future mutation changed payload'};$futureCount++}
    }finally{foreach($v in $changed){$v.row.lap_time_s=$v.time;$v.row.tyre_life_laps=$v.age}}
}
if(Test-Path $ReportPath){throw 'Refuse evidence overwrite'}
New-Item -ItemType Directory -Path (Split-Path -Parent $ReportPath) -Force|Out-Null
[ordered]@{focused_checks=$passed.Count;passed=$passed;real_prefix_comparisons=$prefixCount;real_target_mutations=$targetCount;real_future_mutations=$futureCount;mismatches=0;python_executed=$false;scope='Frozen cohort and origin payload, not live feed reconstruction';test_sha256=(Get-FileHash $PSCommandPath).Hash.ToLowerInvariant()}|ConvertTo-Json -Depth 6|Set-Content $ReportPath -Encoding UTF8
"Passed $($passed.Count) checks; prefix=$prefixCount target=$targetCount future=$futureCount"
