param([string]$CanonicalRoot='C:\Projects\green-means-go', [Parameter(Mandatory=$true)][string]$ReportPath)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
. (Join-Path $root 'reports\task5_baseline\baseline_core.ps1')
$passed=@()
function Check($condition,$name){if(-not $condition){throw "Failed: $name"};$script:passed+=$name}
function Encode($value){$value | ConvertTo-Json -Depth 9 -Compress}
function Fixture {
    $laps=@{};$links=@{}
    foreach($n in 1..4){
        $laps["S|D|$n"]=[pscustomobject]@{lap_end_session_s=($n*100);lap_time_s=(100+$n);tyre_life_laps=$n;stint_number=1;compound='I';source_row_index=$n}
        $links["S|D|$n|R0"]=[pscustomobject]@{session='S';driver='D';driver_code='DRV';origin_lap=$n;target_lap=($n+1);origin_time=($n*100);target_end=(($n+1)*100);R='R0';origin_eligible=$true;
            stint=1;compound='I';age=$n;episode='E';rain=$false;weather_status='KNOWN';weather_time=($n*100);track='1';origin_support='UNSUPPORTED';realized_status='SUPPORTED';target_status='CONFIRMED'}
    }
    return [pscustomobject]@{laps=$laps;links=$links;q=(Get-Origin $links['S|D|3|R0'])}
}
$f=Fixture;$h=Get-History $f.q $f.laps $f.links
$p0=Get-PointRecord $f.q $h 'B0';$p1=Get-PointRecord $f.q $h 'B1'
Check ($h.history.Count -eq 3) 'maximal_contiguous_suffix'
Check ($p0.point_forecast_s -eq 103) 'B0_uses_current_completed_origin'
Check ($p1.point_forecast_s -eq 102) 'B1_odd_median'
Check ((Get-Median @(100,102)) -eq 101) 'even_median_midpoint'
Check ($p0.direct_support -eq $false -and $p0.extrapolation_status -eq 'EXTRAPOLATED_AGE') 'borrowed_not_direct_and_age_extrapolation'
Check ($null -eq $p0.interval_level -and -not $p0.distribution_available) 'no_fabricated_uncertainty'
$f.q.age=$null;$f.q.direct_status='UNKNOWN';$empty=Get-History $f.q $f.laps $f.links;$p=Get-PointRecord $f.q $empty 'B0'
Check (-not $p.point_available -and $null -eq $p.direct_support) 'missing_age_abstains_and_unknown_not_false'
$f=Fixture;$f.laps['S|D|3'].lap_end_session_s=301
Check ((Get-History $f.q $f.laps $f.links).history.Count -eq 0) 'future_ended_origin_rejected'
$f=Fixture;$f.links['S|D|2|R0'].target_end=301
Check ((Get-History $f.q $f.laps $f.links).history.Count -eq 1) 'future_ended_history_link_not_used'
$fullFuture=Encode (Get-PointRecord $f.q (Get-History $f.q $f.laps $f.links) 'B1')
$f.links.Remove('S|D|2|R0')
Check ($fullFuture -ceq (Encode (Get-PointRecord $f.q (Get-History $f.q $f.laps $f.links) 'B1'))) 'future_link_presence_cannot_change_metadata'
$f=Fixture;$normal=Encode (Get-PointRecord $f.q (Get-History $f.q $f.laps $f.links) 'B1')
$reversedLaps=@{};$reversedLinks=@{}
foreach($k in @($f.laps.Keys | Sort-Object -Descending)){$reversedLaps[$k]=$f.laps[$k]}
foreach($k in @($f.links.Keys | Sort-Object -Descending)){$reversedLinks[$k]=$f.links[$k]}
Check ($normal -ceq (Encode (Get-PointRecord $f.q (Get-History $f.q $reversedLaps $reversedLinks) 'B1'))) 'input_order_invariant'
$f=Fixture;$f.links['S|D|2|R0'].realized_status='UNKNOWN'
Check ((Get-History $f.q $f.laps $f.links).history.Count -eq 1) 'unknown_transition_breaks_suffix'
$f=Fixture;$f.links['S|D|2|R0'].rain=$true
Check ((Get-History $f.q $f.laps $f.links).history.Count -eq 1) 'rainfall_regime_break'
$f=Fixture;$f.laps.Remove('S|D|2')
Check ((Get-History $f.q $f.laps $f.links).history.Count -eq 1) 'missing_lap_not_skipped'
$f=Fixture;$f.q.R='R1'
Check ((Get-History $f.q $f.laps $f.links).history.Count -eq 1) 'R_history_not_pooled'
$f=Fixture;$f.links.Remove('S|D|2|R0');$one=Get-History $f.q $f.laps $f.links;$p=Get-PointRecord $f.q $one 'B1'
Check ($p.baseline_used -eq 'B1' -and $p.point_forecast_s -eq 103 -and $null -eq $p.fallback_reason) 'one_value_median_not_fallback'
$refused=$false;try{Get-PointRecord $f.q $one 'B2' | Out-Null}catch{$refused=$true}
Check $refused 'B2_refused_no_fallback'
$f=Fixture;$before=Encode (Get-PointRecord $f.q (Get-History $f.q $f.laps $f.links) 'B1')
$f.links['S|D|3|R0'].realized_status='UNKNOWN';$f.links['S|D|3|R0'].target_status='QUARANTINED';$f.links['S|D|3|R0'].target_end=99999
$f.laps['S|D|4'].lap_time_s=999999;$f.laps['S|D|4'].compound='X'
$after=Encode (Get-PointRecord (Get-Origin $f.links['S|D|3|R0']) (Get-History $f.q $f.laps $f.links) 'B1')
Check ($before -ceq $after) 'query_target_mutation_invariant'
$f=Fixture;$before=(Get-PointRecord $f.q (Get-History $f.q $f.laps $f.links) 'B0').point_forecast_s
$f.laps['S|D|3'].lap_time_s=120;$after=(Get-PointRecord $f.q (Get-History $f.q $f.laps $f.links) 'B0').point_forecast_s
Check ($before -ne $after -and $after -eq 120) 'admitted_past_positive_control'
$m=Get-ErrorSummary @(-1,3)
Check ($m.mae_s -eq 2 -and $m.median_absolute_error_s -eq 2 -and [math]::Abs($m.rmse_s-[math]::Sqrt(5)) -lt 1e-12 -and $m.mean_error_s -eq 1) 'metric_arithmetic'
Check ($null -eq (Get-ErrorSummary @()).mae_s) 'empty_metrics_null_not_zero'

# Real-data prefix/suffix invariance on every selected origin. Only feature payloads
# are compared; full input hashes necessarily change when input files change.
$completed=Get-Content -LiteralPath (Join-Path $CanonicalRoot 'outputs\runs\20260927T181654726439Z\original\completed_laps.json') -Raw | ConvertFrom-Json
$ledger=Get-Content -LiteralPath (Join-Path $CanonicalRoot 'reports\task4_closure\original\transitions.json') -Raw | ConvertFrom-Json
$allLaps=@{};$allLinks=@{};$driverLaps=@{};$driverLinks=@{}
foreach($l in $completed){$k="$($l.session_id)|$($l.driver_number)|$($l.lap_number)";$allLaps[$k]=$l;if(-not $driverLaps.ContainsKey($l.driver_number)){$driverLaps[$l.driver_number]=@()};$driverLaps[$l.driver_number]+=$l}
foreach($l in $ledger){$k="$($l.session)|$($l.driver)|$($l.origin_lap)|$($l.R)";$allLinks[$k]=$l;$dk="$($l.driver)|$($l.R)";if(-not $driverLinks.ContainsKey($dk)){$driverLinks[$dk]=@()};$driverLinks[$dk]+=$l}
$comparisons=0;$origins=0;$maxHistoryViolation=0
foreach($l in $ledger){
    if(-not $l.origin_eligible){continue}
    $q=Get-Origin $l;$prefixLaps=@{};$prefixLinks=@{}
    foreach($v in $driverLaps[$q.driver]){if($v.lap_number -le $q.n -and $null -ne $v.lap_end_session_s -and $v.lap_end_session_s -le $q.time){$prefixLaps["$($v.session_id)|$($v.driver_number)|$($v.lap_number)"]=$v}}
    foreach($v in $driverLinks["$($q.driver)|$($q.R)"]){if($v.origin_lap -lt $q.n -and $null -ne $v.target_end -and $v.target_end -le $q.time){$prefixLinks["$($v.session)|$($v.driver)|$($v.origin_lap)|$($v.R)"]=$v}}
    $fullH=Get-History $q $allLaps $allLinks;$prefixH=Get-History $q $prefixLaps $prefixLinks
    foreach($method in @('B0','B1')){
        $full=Get-PointRecord $q $fullH $method;$prefix=Get-PointRecord $q $prefixH $method
        if((Encode $full) -cne (Encode $prefix)){throw "Real prefix leak: $($l.key) $method"}
        if($full.point_available -and $full.max_history_end -gt $q.time){$maxHistoryViolation++}
        $comparisons++
    }
    $origins++
}
Check ($maxHistoryViolation -eq 0) 'all_real_history_ends_before_or_at_origin'
if(Test-Path -LiteralPath $ReportPath){throw 'Refusing to overwrite test evidence'}
New-Item -ItemType Directory -Path (Split-Path -Parent $ReportPath) -Force | Out-Null
[ordered]@{focused_tests_passed=$passed.Count;tests=$passed;real_origins_checked=$origins;real_B0_B1_prefix_comparisons=$comparisons;prefix_mismatches=0;future_history_violations=$maxHistoryViolation;scope='Whitelisted forecast payload invariance; frozen retrospective cohort, not upstream live replay';python_executed=$false} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $ReportPath -Encoding UTF8
"Passed $($passed.Count) focused checks; $comparisons real-data prefix comparisons."
