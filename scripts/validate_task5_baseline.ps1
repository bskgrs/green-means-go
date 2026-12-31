param(
    [string]$CanonicalRoot='C:\Projects\green-means-go',
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [ValidateSet('Feasibility','PointRun')][string]$Mode='Feasibility'
)
$ErrorActionPreference='Stop'
$packageRoot=Split-Path -Parent $PSScriptRoot
. (Join-Path $packageRoot 'reports\task5_baseline\baseline_core.ps1')
function Hash($p){(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant()}
function Count-By($rows,$field){$out=[ordered]@{};foreach($g in @($rows | Group-Object $field | Sort-Object Name)){$out[$g.Name]=$g.Count};return $out}
if(Test-Path -LiteralPath $OutputDirectory){throw 'Output must be a new directory'}
$paths=[ordered]@{laps=(Join-Path $CanonicalRoot 'outputs\runs\20260927T181654726439Z\original\completed_laps.json');ledger=(Join-Path $CanonicalRoot 'reports\task4_closure\original\transitions.json')}
$hashes=[ordered]@{};foreach($name in $paths.Keys){$hashes[$name]=Hash $paths[$name]}
$laps=Get-Content -LiteralPath $paths.laps -Raw | ConvertFrom-Json
$ledger=Get-Content -LiteralPath $paths.ledger -Raw | ConvertFrom-Json
$lapMap=@{};$linkMap=@{}
foreach($l in $laps){$k="$($l.session_id)|$($l.driver_number)|$($l.lap_number)";if($lapMap.ContainsKey($k)){throw 'Duplicate lap'};$lapMap[$k]=$l}
foreach($l in $ledger){$k="$($l.session)|$($l.driver)|$($l.origin_lap)|$($l.R)";if($linkMap.ContainsKey($k)){throw 'Duplicate link'};$linkMap[$k]=$l}
$feasible=@();$points=@();$evaluation=@()
foreach($link in @($ledger | Sort-Object origin_time,session,driver,origin_lap,R)){
    $q=Get-Origin $link
    $h=Get-History $q $lapMap $linkMap
    $count=@($h.history).Count;$distinct=@($h.history | ForEach-Object {$_.age} | Select-Object -Unique).Count
    foreach($method in @('B0','B1','B2')){
        $possible=($h.reasons.Count -eq 0 -and $count -gt 0)
        if($method -eq 'B2'){$possible=($possible -and $distinct -ge 2)}
        $reasons=@($h.reasons)
        if($method -eq 'B2' -and $count -gt 0 -and $distinct -lt 2){$reasons+='trend_not_identified'}
        $usedCount=$count;if($method -eq 'B0' -and $count -gt 0){$usedCount=1}
        $feasible += [pscustomobject][ordered]@{key=$link.key;R=$q.R;baseline=$method;origin_selected=$q.selected;driver=$q.driver;stint=$q.stint;compound=$q.compound;origin_age=$q.age;
            candidate_mathematically_available=$possible;abstention_reasons=$reasons;suffix_count=$count;history_count=$usedCount;distinct_ages=$distinct;
            history_keys=@($h.history | ForEach-Object {$_.key});origin_time=$q.time;target_status=$link.target_status;scenario_status=$link.realized_status;
            candidate_evaluable=($possible -and $link.realized_status -eq 'SUPPORTED');direct_support_status=$q.direct_status;borrow_level=0;
            target_scenario_age=$(if($null -eq $q.age){$null}else{$q.age+1});extrapolation_status=$(if($possible){'EXTRAPOLATED_AGE'}else{'UNKNOWN'})}
    }
    if($Mode -ne 'PointRun'){continue}
    foreach($method in @('B0','B1')){
        # Construct and freeze the feature-only prediction before revealing n+1.
        $p=Get-PointRecord $q $h $method
        $frozen=$p | ConvertTo-Json -Depth 8 -Compress
        $points+=$p
        $targetKey="$($q.session)|$($q.driver)|$($q.n+1)";$target=$null
        if($lapMap.ContainsKey($targetKey)){$target=$lapMap[$targetKey]}
        $observed=($null -ne $target);$evaluable=($p.point_available -and $observed -and $link.realized_status -eq 'SUPPORTED')
        $forecastError=$null;if($evaluable){$forecastError=[double]$target.lap_time_s-$p.point_forecast_s}
        if(($p | ConvertTo-Json -Depth 8 -Compress) -cne $frozen){throw 'Prediction mutated after reveal'}
        $evaluation += [pscustomobject][ordered]@{key=$link.key;R=$q.R;baseline=$method;origin_selected=$q.selected;driver=$q.driver;stint=$q.stint;compound=$q.compound;
            point_available=$p.point_available;target_observed=$observed;target_status=$link.target_status;
            availability_cell=('FORECAST_'+$(if($p.point_available){'AVAILABLE'}else{'UNAVAILABLE'})+'_TARGET_'+$(if($observed){'OBSERVED'}else{'UNOBSERVED'}));
            target_value_s=$(if($observed){$target.lap_time_s}else{$null});scenario_status=$link.realized_status;evaluable=$evaluable;error_s=$forecastError}
    }
}
$summary=@()
foreach($r in @('R0','R1','R2','R3')){foreach($method in @('B0','B1','B2')){
    $rows=@($feasible | Where-Object {$_.origin_selected -and $_.R -eq $r -and $_.baseline -eq $method})
    $available=@($rows | Where-Object {$_.candidate_mathematically_available})
    $summary += [pscustomobject][ordered]@{R=$r;baseline=$method;eligible_origins=$rows.Count;mathematically_available=$available.Count;abstentions=$rows.Count-$available.Count;
        candidate_evaluable=@($rows | Where-Object {$_.candidate_evaluable}).Count;history_size=(Count-By $available 'history_count');
        suffix_size=(Count-By $available 'suffix_count');drivers=(Count-By $available 'driver');driver_stints=(Count-By $available 'stint');
        joint_driver_stints=@($available | Group-Object driver,stint | Sort-Object Name | ForEach-Object {[pscustomobject]@{group=$_.Name;count=$_.Count}});
        compounds=(Count-By $available 'compound');origin_age_min=($available.origin_age | Measure-Object -Minimum).Minimum;origin_age_max=($available.origin_age | Measure-Object -Maximum).Maximum;
        extrapolated=$available.Count;direct_support=0;borrowing_level=0;reasons=(Count-By @($rows | ForEach-Object {foreach($reason in $_.abstention_reasons){[pscustomobject]@{reason=$reason}}}) 'reason')}
}}
$metrics=@()
if($Mode -eq 'PointRun'){
    foreach($r in @('R0','R1','R2','R3')){foreach($method in @('B0','B1')){
        $rows=@($evaluation | Where-Object {$_.origin_selected -and $_.R -eq $r -and $_.baseline -eq $method})
        $scored=@($rows | Where-Object {$_.evaluable})
        $groups=@();foreach($g in @($scored | Group-Object driver,stint,compound | Sort-Object Name)){$groups += [pscustomobject]@{group=$g.Name;metrics=(Get-ErrorSummary $g.Group.error_s)}}
        $metrics += [pscustomobject]@{R=$r;baseline=$method;availability=(Count-By $rows 'availability_cell');metrics=(Get-ErrorSummary $scored.error_s);driver_stint_compound=$groups}
    }}
}
foreach($name in $paths.Keys){if((Hash $paths[$name]) -ne $hashes[$name]){throw 'Input mutation'}}
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
$feasible | ConvertTo-Json -Depth 9 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'feasibility.json') -Encoding UTF8
$summary | ConvertTo-Json -Depth 9 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'feasibility_summary.json') -Encoding UTF8
if($Mode -eq 'PointRun'){
    $points | ConvertTo-Json -Depth 9 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'point_forecasts.json') -Encoding UTF8
    $evaluation | ConvertTo-Json -Depth 9 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'evaluation.json') -Encoding UTF8
    $metrics | ConvertTo-Json -Depth 9 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'metrics.json') -Encoding UTF8
}
[ordered]@{mode=$Mode;inputs=$hashes;script_hash=(Hash $PSCommandPath);core_hash=(Hash (Join-Path $packageRoot 'reports\task5_baseline\baseline_core.ps1'));origins=$ledger.Count;feasibility_records=$feasible.Count;point_records=$points.Count;inputs_unchanged=$true;regression_fitted=$false;python_executed=$false;new_randomness=$false} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'validation.json') -Encoding UTF8
$summary | Select-Object R,baseline,eligible_origins,mathematically_available,abstentions,candidate_evaluable | ConvertTo-Json -Depth 4
