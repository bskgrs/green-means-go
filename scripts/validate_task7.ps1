param([string]$CanonicalRoot='C:\Projects\green-means-go',[Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference='Stop';$root=Split-Path -Parent $PSScriptRoot
. (Join-Path $CanonicalRoot 'reports\task5_baseline\baseline_core.ps1')
. (Join-Path $CanonicalRoot 'reports\task6_pace_evolution\diagnostic_core.ps1')
. (Join-Path $CanonicalRoot 'reports\task6_pace_evolution\trend_core.ps1')
. (Join-Path $root 'reports\task7_shrinkage\loss_core.ps1')
. (Join-Path $root 'reports\task7_shrinkage\shrinkage_core.ps1')
if(Test-Path $OutputDirectory){throw 'New output directory required'}
if(-not(Test-Path (Join-Path $root 'reports\task7_shrinkage\phase_c_gate.md'))){throw 'Missing Phase C gate'}
$lapPath=Join-Path $CanonicalRoot 'outputs\runs\20260927T181654726439Z\original\completed_laps.json';$linkPath=Join-Path $CanonicalRoot 'reports\task4_closure\original\transitions.json'
$laps=Get-Content $lapPath -Raw|ConvertFrom-Json;$links=Get-Content $linkPath -Raw|ConvertFrom-Json;$lm=@{};$tm=@{}
foreach($v in $laps){$lm["$($v.session_id)|$($v.driver_number)|$($v.lap_number)"]=$v};foreach($v in $links){$tm["$($v.session)|$($v.driver)|$($v.origin_lap)|$($v.R)"]=$v}
$points=@();$evaluations=@();$paired=@()
foreach($l in @($links|Sort-Object origin_time,session,driver,origin_lap,R)){$q=Get-Origin $l;$p=Get-ShrinkageRecord $q $lm $tm;$frozen=$p|ConvertTo-Json -Depth 15 -Compress;$points+=$p
    $tk="$($q.session)|$($q.driver)|$($q.n+1)";$target=$null;if($lm.ContainsKey($tk)){$target=$lm[$tk]};$observed=($null -ne $target);$evaluable=($p.point_available -and $observed -and $l.realized_status -eq 'SUPPORTED');$e0=$null;$e2=$null;$es=$null
    if($evaluable){$e0=[double]$target.lap_time_s-$p.B0_prediction;$es=[double]$target.lap_time_s-$p.shrinkage_prediction;if($p.B2_available){$e2=[double]$target.lap_time_s-$p.B2_prediction}
        $paired+=[pscustomobject][ordered]@{key=$l.key;R=$q.R;driver=$q.driver;stint=$q.stint;compound=$q.compound;episode=$q.episode;origin_lap=$q.n;B2_common=$p.B2_available;lambda_source=$p.lambda_source;lambda=$p.lambda_value;training_count=$p.lambda_training_count;B0_error=$e0;B2_error=$e2;S_error=$es;delta=([math]::Abs($es)-[math]::Abs($e0))}}
    $evaluations+=[pscustomobject]@{key=$l.key;origin_selected=$q.selected;R=$q.R;point_available=$p.point_available;target_observed=$observed;target_status=$l.target_status;target_value=$(if($observed){$target.lap_time_s}else{$null});scenario_status=$l.realized_status;evaluable=$evaluable;B0_error=$e0;B2_error=$e2;shrinkage_error=$es}
    if(($p|ConvertTo-Json -Depth 15 -Compress) -cne $frozen){throw 'Reveal changed forecast'}}
function Metrics($a){$a=@($a);return [pscustomobject]@{n=$a.Count;B0=(Get-ErrorSummary @($a|ForEach-Object {$_.B0_error}));S=(Get-ErrorSummary @($a|ForEach-Object {$_.S_error}));delta=(Get-Distribution @($a|ForEach-Object {$_.delta}));numerical_tie_tolerance_s=1e-9;improved=@($a|Where-Object {$_.delta -lt -1e-9}).Count;tied=@($a|Where-Object {[math]::Abs($_.delta) -le 1e-9}).Count;worsened=@($a|Where-Object {$_.delta -gt 1e-9}).Count}}
$summary=@();$groups=@()
foreach($r in @('R0','R1','R2','R3')){$p=@($points|Where-Object {$_.origin_selected -and $_.R_policy -eq $r});$e=@($paired|Where-Object {$_.R -eq $r});$summary+=[pscustomobject]@{R=$r;eligible=$p.Count;B0_available=@($p|Where-Object {$_.B0_available}).Count;B2_available=@($p|Where-Object {$_.B2_available}).Count;S_available=@($p|Where-Object {$_.point_available}).Count;abstained=@($p|Where-Object {-not $_.point_available}).Count;lambda_sources=(Get-Counts $p 'lambda_source');training_counts=(Get-Counts $p 'lambda_training_count');lambda_distribution=(Get-Distribution @($p|Where-Object {$_.lambda_source -eq 'PAST_ONLY_LEVEL0_MAE'}|ForEach-Object {$_.lambda_value}));full_paired=(Metrics $e);B2_common=(Metrics @($e|Where-Object {$_.B2_common}));learned=(Metrics @($e|Where-Object {$_.lambda_source -eq 'PAST_ONLY_LEVEL0_MAE'}));compounds=(Get-Counts $e 'compound')}
    foreach($field in @('driver','lambda_source','training_count','episode','compound')){foreach($g in @($e|Group-Object $field|Sort-Object Name)){$groups+=[pscustomobject]@{R=$r;dimension=$field;group=$g.Name;metrics=(Metrics $g.Group)}}};foreach($g in @($e|Group-Object driver,stint|Sort-Object Name)){$groups+=[pscustomobject]@{R=$r;dimension='driver_stint';group=$g.Name;metrics=(Metrics $g.Group)}}}
New-Item -ItemType Directory -Path $OutputDirectory|Out-Null
foreach($entry in @(@('point_forecasts',$points),@('evaluation',$evaluations),@('paired',$paired),@('summary',$summary),@('groups',$groups))){ConvertTo-Json -InputObject @($entry[1]) -Depth 18|Set-Content (Join-Path $OutputDirectory ($entry[0]+'.json')) -Encoding UTF8}
$hashes=[ordered]@{};foreach($path in @($lapPath,$linkPath,(Join-Path $CanonicalRoot 'reports\task5_baseline\baseline_core.ps1'),(Join-Path $CanonicalRoot 'reports\task6_pace_evolution\diagnostic_core.ps1'),(Join-Path $CanonicalRoot 'reports\task6_pace_evolution\trend_core.ps1'),(Join-Path $root 'reports\task7_shrinkage\loss_core.ps1'),(Join-Path $root 'reports\task7_shrinkage\shrinkage_core.ps1'),(Join-Path $root 'docs\trend_shrinkage_policy.md'),(Join-Path $root 'reports\task7_shrinkage\phase_c_gate.md'),$PSCommandPath)){$hashes[(Split-Path $path -Leaf)]=(Get-FileHash $path).Hash.ToLowerInvariant()}
[ordered]@{inputs=$hashes;origin_records=$points.Count;oracle_read=$false;python_executed=$false;randomness=$false;scope='FROZEN_COHORT_PSEUDO_REALTIME_SHADOW'}|ConvertTo-Json -Depth 5|Set-Content (Join-Path $OutputDirectory 'validation.json') -Encoding UTF8
$summary|Select-Object R,S_available,full_paired,B2_common,learned|ConvertTo-Json -Depth 8

