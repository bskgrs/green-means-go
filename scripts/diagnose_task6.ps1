param([string]$CanonicalRoot='C:\Projects\green-means-go',[Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference='Stop';$root=Split-Path -Parent $PSScriptRoot
. (Join-Path $CanonicalRoot 'reports\task5_baseline\baseline_core.ps1')
. (Join-Path $root 'reports\task6_pace_evolution\diagnostic_core.ps1')
if(Test-Path -LiteralPath $OutputDirectory){throw 'Use a new output directory'}
$paths=[ordered]@{laps='outputs\runs\20260927T181654726439Z\original\completed_laps.json';ledger='reports\task4_closure\original\transitions.json';evaluation='outputs\runs\task5_20261004\final_original\evaluation.json';recovery='outputs\runs\task3_4_20260929T192458769773Z\original\recovery.json'}
$data=@{};$hashes=[ordered]@{};foreach($k in $paths.Keys){$p=Join-Path $CanonicalRoot $paths[$k];$hashes[$k]=(Get-FileHash $p).Hash.ToLowerInvariant();$data[$k]=Get-Content $p -Raw|ConvertFrom-Json}
$lm=@{};$tm=@{};$em=@{};$rm=@{}
foreach($l in $data.laps){$lm["$($l.session_id)|$($l.driver_number)|$($l.lap_number)"]=$l}
foreach($l in $data.ledger){$tm["$($l.session)|$($l.driver)|$($l.origin_lap)|$($l.R)"]=$l}
foreach($l in $data.evaluation){$em["$($l.key)|$($l.baseline)"]=$l}
foreach($l in $data.recovery){$rm["$($l.session_id)|$($l.driver_number)|$($l.lap_number)|$($l.sensitivity_definition)"]=$l}
$rows=@();$errors=@()
foreach($l in @($data.ledger|Sort-Object origin_time,driver,origin_lap,R)){
    $q=Get-Origin $l;$h=Get-History $q $lm $tm;$g=Get-Geometry $h.history
    $rows+=[pscustomobject][ordered]@{key=$l.key;R=$q.R;selected=$q.selected;driver=$q.driver;stint=$q.stint;compound=$q.compound;origin_lap=$q.n;origin_age=$q.age;episode=$q.episode;history_keys=@($h.history|ForEach-Object {$_.key});stop_reason=$h.stop_reason;origin_reasons=$h.reasons;geometry=$g}
    $b0=$em["$($l.key)|B0"];$b1=$em["$($l.key)|B1"]
    if($b0.evaluable){$rec=$rm["$($q.session)|$($q.driver)|$($q.n)|$($q.R)"]
        $errors+=[pscustomobject][ordered]@{key=$l.key;R=$q.R;driver=$q.driver;stint=$q.stint;compound=$q.compound;episode=$q.episode;origin_lap=$q.n;origin_age=$q.age;history_count=$g.n;
            release_distance_s=$(if($null -ne $rec.recovery.release_session_s){$q.time-$rec.recovery.release_session_s}else{$null});clean_witness_count_at_origin_start=$rec.recovery.confirmed_clean_witness_count;
            B0_error_s=$b0.error_s;B1_error_s=$b1.error_s;B1_minus_B0_s=($b0.error_s-$b1.error_s);B1_minus_B0_absolute_error_s=([math]::Abs($b1.error_s)-[math]::Abs($b0.error_s));previous_change_s=$(if($g.first_differences_s.Count){$g.first_differences_s[-1]}else{$null})}}
}
$summary=@();$groups=@()
foreach($r in @('R0','R1','R2','R3')){
    $s=@($rows|Where-Object {$_.selected -and $_.R -eq $r});$valid=@($s|Where-Object {$null -ne $_.geometry.fit});$e=@($errors|Where-Object {$_.R -eq $r});$pairs=@($e|Where-Object {$null -ne $_.previous_change_s}|ForEach-Object {[pscustomobject]@{x=$_.previous_change_s;y=$_.B0_error_s}})
    $summary+=[pscustomobject][ordered]@{R=$r;selected=$s.Count;history_count=(Get-Counts @($s|ForEach-Object {[pscustomobject]@{n=$_.geometry.n}}) 'n');breaks=(Get-Counts $s 'stop_reason');identified=$valid.Count;aliased=@($valid|Where-Object {$_.geometry.age_lap_aliased}).Count;invalid_geometry=@($s|Where-Object {-not $_.geometry.geometry_valid}).Count;
        age_span=(Get-Distribution @($valid|ForEach-Object {$_.geometry.age_span}));time_span_s=(Get-Distribution @($valid|ForEach-Object {$_.geometry.end_time_span_s}));slope=(Get-Distribution @($valid|ForEach-Object {$_.geometry.fit.slope}));
        first_difference=(Get-Distribution @($valid|ForEach-Object {$_.geometry.first_differences_s}));second_difference=(Get-Distribution @($valid|ForEach-Object {$_.geometry.second_differences_s}));residual_scale=(Get-Distribution @($valid|ForEach-Object {$_.geometry.residual_scale_s}));
        loo_max_slope_change=(Get-Distribution @($valid|ForEach-Object {$_.geometry.loo_max_slope_change}));growing_slope_change=(Get-Distribution @($valid|ForEach-Object {$_.geometry.growing_history_slope_change}));endpoint_leverage=(Get-Distribution @($valid|ForEach-Object {$_.geometry.endpoint_leverage}));
        B0=(Get-ErrorSummary @($e|ForEach-Object {$_.B0_error_s}));B1=(Get-ErrorSummary @($e|ForEach-Object {$_.B1_error_s}));B1_location_gap=(Get-Distribution @($e|ForEach-Object {$_.B1_minus_B0_s}));B1_paired_delta=(Get-Distribution @($e|ForEach-Object {$_.B1_minus_B0_absolute_error_s}));previous_change_relationship=(Get-Relationship $pairs)}
    foreach($field in @('history_count','origin_age','driver','compound','episode','origin_lap','clean_witness_count_at_origin_start','release_distance_s')){foreach($g in @($e|Group-Object $field|Sort-Object Name)){$groups+=[pscustomobject]@{R=$r;dimension=$field;group=$g.Name;B0=(Get-ErrorSummary @($g.Group|ForEach-Object {$_.B0_error_s}));B1=(Get-ErrorSummary @($g.Group|ForEach-Object {$_.B1_error_s}));delta=(Get-Distribution @($g.Group|ForEach-Object {$_.B1_minus_B0_absolute_error_s}))}}}
    foreach($g in @($e|Group-Object driver,stint|Sort-Object Name)){$groups+=[pscustomobject]@{R=$r;dimension='driver_stint';group=$g.Name;B0=(Get-ErrorSummary @($g.Group|ForEach-Object {$_.B0_error_s}));B1=(Get-ErrorSummary @($g.Group|ForEach-Object {$_.B1_error_s}));delta=(Get-Distribution @($g.Group|ForEach-Object {$_.B1_minus_B0_absolute_error_s}))}}
}
foreach($k in $paths.Keys){if((Get-FileHash (Join-Path $CanonicalRoot $paths[$k])).Hash.ToLowerInvariant() -ne $hashes[$k]){throw 'Input changed'}}
New-Item -ItemType Directory -Path $OutputDirectory|Out-Null
foreach($entry in @(@('histories',$rows),@('baseline_diagnostics',$errors),@('summary',$summary),@('baseline_groups',$groups))){ConvertTo-Json -InputObject @($entry[1]) -Depth 12|Set-Content (Join-Path $OutputDirectory ($entry[0]+'.json')) -Encoding UTF8}
[ordered]@{phase='A';inputs=$hashes;target_forecasts_issued=$false;diagnostic_ols_only=$true;python_executed=$false;policy_sha256=(Get-FileHash (Join-Path $root 'docs\pace_evolution_policy.md')).Hash.ToLowerInvariant();script_sha256=(Get-FileHash $PSCommandPath).Hash.ToLowerInvariant();diagnostic_core_sha256=(Get-FileHash (Join-Path $root 'reports\task6_pace_evolution\diagnostic_core.ps1')).Hash.ToLowerInvariant();baseline_core_sha256=(Get-FileHash (Join-Path $CanonicalRoot 'reports\task5_baseline\baseline_core.ps1')).Hash.ToLowerInvariant()}|ConvertTo-Json -Depth 6|Set-Content (Join-Path $OutputDirectory 'validation.json') -Encoding UTF8
$summary|ConvertTo-Json -Depth 8
