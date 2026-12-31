param([string]$CanonicalRoot='C:\Projects\green-means-go',[Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference='Stop';$root=Split-Path -Parent $PSScriptRoot
. (Join-Path $CanonicalRoot 'reports\task5_baseline\baseline_core.ps1')
. (Join-Path $root 'reports\task6_pace_evolution\diagnostic_core.ps1')
. (Join-Path $root 'reports\task6_pace_evolution\trend_core.ps1')
if(Test-Path -LiteralPath $OutputDirectory){throw 'Use a new output directory'}
$gate=Join-Path $root 'reports\task6_pace_evolution\implementation_gate.md'
if((Get-Content $gate -Raw) -notmatch 'Decision A:'){throw 'Phase A implementation gate missing'}
$paths=[ordered]@{laps=(Join-Path $CanonicalRoot 'outputs\runs\20260927T181654726439Z\original\completed_laps.json');ledger=(Join-Path $CanonicalRoot 'reports\task4_closure\original\transitions.json');B0B1=(Join-Path $CanonicalRoot 'outputs\runs\task5_20261004\final_original\evaluation.json');policy=(Join-Path $root 'docs\pace_evolution_policy.md');gate=$gate;diagnostic=(Join-Path $root 'reports\task6_pace_evolution\diagnostic_core.ps1');trend=(Join-Path $root 'reports\task6_pace_evolution\trend_core.ps1');parent=(Join-Path $CanonicalRoot 'reports\task5_baseline\baseline_core.ps1');script=$PSCommandPath}
$hashes=[ordered]@{};foreach($k in $paths.Keys){$hashes[$k]=(Get-FileHash $paths[$k]).Hash.ToLowerInvariant()}
$laps=Get-Content $paths.laps -Raw|ConvertFrom-Json;$ledger=Get-Content $paths.ledger -Raw|ConvertFrom-Json;$old=Get-Content $paths.B0B1 -Raw|ConvertFrom-Json
$lm=@{};$tm=@{};$em=@{};foreach($l in $laps){$lm["$($l.session_id)|$($l.driver_number)|$($l.lap_number)"]=$l};foreach($l in $ledger){$tm["$($l.session)|$($l.driver)|$($l.origin_lap)|$($l.R)"]=$l};foreach($e in $old){if($e.baseline -eq 'B0'){$em[$e.key]=$e}}
$points=@();$eval=@();$paired=@()
foreach($l in @($ledger|Sort-Object origin_time,session,driver,origin_lap,R)){
    $q=Get-Origin $l;$h=Get-History $q $lm $tm;$p=Get-TrendRecord $q $h
    $frozen=$p|ConvertTo-Json -Depth 10 -Compress;$points+=$p
    # Outcome reveal is deliberately outside the point function.
    $targetKey="$($q.session)|$($q.driver)|$($q.n+1)";$target=$null;if($lm.ContainsKey($targetKey)){$target=$lm[$targetKey]}
    $observed=($null -ne $target);$evaluable=($p.point_available -and $observed -and $l.realized_status -eq 'SUPPORTED');$forecastError=$null
    if($evaluable){$forecastError=[double]$target.lap_time_s-$p.point_forecast_s}
    $eval+=[pscustomobject][ordered]@{key=$l.key;R=$q.R;driver=$q.driver;stint=$q.stint;compound=$q.compound;origin_selected=$q.selected;point_available=$p.point_available;target_observed=$observed;target_status=$l.target_status;scenario_status=$l.realized_status;evaluable=$evaluable;target_value_s=$(if($observed){$target.lap_time_s}else{$null});error_s=$forecastError}
    if($evaluable){$b0=$em[$l.key];if(-not $b0.evaluable){throw 'Unpaired B0 target'}
        $paired+=[pscustomobject][ordered]@{key=$l.key;R=$q.R;driver=$q.driver;stint=$q.stint;compound=$q.compound;episode=$q.episode;origin_lap=$q.n;origin_age=$q.age;history_count=$p.history_count;B0_error_s=$b0.error_s;B2_error_s=$forecastError;delta_s=([math]::Abs($forecastError)-[math]::Abs($b0.error_s))}}
    if(($p|ConvertTo-Json -Depth 10 -Compress) -cne $frozen){throw 'Forecast changed after reveal'}
}
$summaries=@();$groups=@();$sequences=@();$lagPairs=@()
foreach($r in @('R0','R1','R2','R3')){
    $s=@($points|Where-Object {$_.origin_selected -and $_.R_policy -eq $r});$a=@($s|Where-Object {$_.point_available});$p=@($paired|Where-Object {$_.R -eq $r})
    $summaries+=[pscustomobject][ordered]@{R=$r;eligible=$s.Count;available=$a.Count;abstained=($s.Count-$a.Count);reasons=(Get-Counts @($s|ForEach-Object {foreach($v in $_.abstention_reasons){[pscustomobject]@{reason=$v}}}) 'reason');history_count=(Get-Counts $a 'history_count');slopes=(Get-Distribution @($a|ForEach-Object {$_.local_pace_slope_seconds_per_age_unit}));paired=(Get-PairedSummary $p);compounds=(Get-Counts $p 'compound');drivers=(Get-Counts $p 'driver');joint_driver_stints=@($p|Group-Object driver,stint).Count}
    foreach($field in @('driver','history_count','origin_age','compound','episode')){foreach($g in @($p|Group-Object $field|Sort-Object Name)){$groups+=[pscustomobject]@{R=$r;dimension=$field;group=$g.Name;performance=(Get-PairedSummary $g.Group)}}}
    foreach($g in @($p|Group-Object driver,stint|Sort-Object Name)){$groups+=[pscustomobject]@{R=$r;dimension='driver_stint';group=$g.Name;performance=(Get-PairedSummary $g.Group)}}
    foreach($g in @($p|Group-Object driver,stint,episode|Sort-Object Name)){
        $ordered=@($g.Group|Sort-Object origin_lap);$seq=@();$previous=$null
        foreach($v in $ordered){if($null -ne $previous -and $v.origin_lap -ne $previous.origin_lap+1){$sequences+=[pscustomobject]@{R=$r;group=$g.Name;first=$seq[0].origin_lap;last=$seq[-1].origin_lap;performance=(Get-PairedSummary $seq)};$seq=@()}
            if($null -ne $previous -and $v.origin_lap -eq $previous.origin_lap+1){$lagPairs+=[pscustomobject]@{R=$r;group=$g.Name;origin_lap=$v.origin_lap;B0_previous=$previous.B0_error_s;B0_current=$v.B0_error_s;B2_previous=$previous.B2_error_s;B2_current=$v.B2_error_s;B2_same_nonzero_sign=($previous.B2_error_s*$v.B2_error_s -gt 0)}}
            $seq+=$v;$previous=$v}
        if($seq.Count){$sequences+=[pscustomobject]@{R=$r;group=$g.Name;first=$seq[0].origin_lap;last=$seq[-1].origin_lap;performance=(Get-PairedSummary $seq)}}
    }
}
$dependence=@();foreach($r in @('R0','R1','R2','R3')){$s=@($lagPairs|Where-Object {$_.R -eq $r});$dependence+=[pscustomobject]@{R=$r;B0_lag=(Get-Relationship @($s|ForEach-Object {[pscustomobject]@{x=$_.B0_previous;y=$_.B0_current}}));B2_lag=(Get-Relationship @($s|ForEach-Object {[pscustomobject]@{x=$_.B2_previous;y=$_.B2_current}}));B2_same_nonzero_sign=@($s|Where-Object {$_.B2_same_nonzero_sign}).Count;no_gap_bridging=$true}}
foreach($k in $paths.Keys){if((Get-FileHash $paths[$k]).Hash.ToLowerInvariant() -ne $hashes[$k]){throw 'Input changed'}}
New-Item -ItemType Directory -Path $OutputDirectory|Out-Null
foreach($entry in @(@('point_forecasts',$points),@('evaluation',$eval),@('paired',$paired),@('summary',$summaries),@('groups',$groups),@('sequences',$sequences),@('lag_pairs',$lagPairs),@('dependence',$dependence))){ConvertTo-Json -InputObject @($entry[1]) -Depth 12|Set-Content (Join-Path $OutputDirectory ($entry[0]+'.json')) -Encoding UTF8}
[ordered]@{phase='B';inputs=$hashes;point_records=$points.Count;paired_records=$paired.Count;python_executed=$false;randomness=$false;origin_frozen_before_reveal=$true}|ConvertTo-Json -Depth 5|Set-Content (Join-Path $OutputDirectory 'validation.json') -Encoding UTF8
$summaries|Select-Object R,eligible,available,abstained,paired|ConvertTo-Json -Depth 7
