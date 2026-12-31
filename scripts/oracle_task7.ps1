param([string]$CanonicalRoot='C:\Projects\green-means-go',[Parameter(Mandatory=$true)][string]$PhaseADirectory,[Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference='Stop';$root=Split-Path -Parent $PSScriptRoot
. (Join-Path $CanonicalRoot 'reports\task5_baseline\baseline_core.ps1')
. (Join-Path $CanonicalRoot 'reports\task6_pace_evolution\diagnostic_core.ps1')
. (Join-Path $root 'reports\task7_shrinkage\loss_core.ps1')
if(Test-Path $OutputDirectory){throw 'New output directory required'}
if(-not (Test-Path (Join-Path $root 'reports\task7_shrinkage\phase_a_gate.md'))){throw 'Missing Phase A decision'}
$rows=Get-Content (Join-Path $PhaseADirectory 'rows.json') -Raw|ConvertFrom-Json;$results=@();$curve=@();$groups=@()
foreach($r in @('R0','R1','R2','R3')){$a=@($rows|Where-Object {$_.R -eq $r});$fit=Get-LambdaFit $a
    $results+=[pscustomobject]@{R=$r;label='RETROSPECTIVE ORACLE / NOT FORECAST-VALID / NOT DEPLOYABLE';fit=$fit;B0=(Get-ErrorSummary @($a|ForEach-Object {$_.actual_change}));MAE_optimum=(Get-ErrorSummary @($a|ForEach-Object {$_.actual_change-$fit.lambda*$_.T}));RMSE_optimum=(Get-ErrorSummary @($a|ForEach-Object {$_.actual_change-$fit.rmse_lambda*$_.T}))}
    foreach($i in 0..20){$lambda=$i/20.;$curve+=[pscustomobject]@{R=$r;lambda=$lambda;label='RETROSPECTIVE ORACLE';metrics=(Get-ErrorSummary @($a|ForEach-Object {$_.actual_change-$lambda*$_.T}))}}
    foreach($g in @($a|Group-Object driver,stint|Sort-Object Name)){$groups+=[pscustomobject]@{R=$r;dimension='driver_stint';group=$g.Name;fit=(Get-LambdaFit $g.Group)}}
    foreach($g in @($a|Group-Object driver,stint,episode|Sort-Object Name)){$segment=@();$last=-999;$index=0;foreach($v in @($g.Group|Sort-Object origin_lap)){if($segment.Count -and $v.origin_lap -ne $last+1){$groups+=[pscustomobject]@{R=$r;dimension='sequence';group=($g.Name+'|'+$index);fit=(Get-LambdaFit $segment)};$segment=@();$index++};$segment+=$v;$last=$v.origin_lap};if($segment.Count){$groups+=[pscustomobject]@{R=$r;dimension='sequence';group=($g.Name+'|'+$index);fit=(Get-LambdaFit $segment)}}}
}
New-Item -ItemType Directory -Path $OutputDirectory|Out-Null
foreach($entry in @(@('summary',$results),@('curve',$curve),@('groups',$groups))){ConvertTo-Json -InputObject @($entry[1]) -Depth 10|Set-Content (Join-Path $OutputDirectory ($entry[0]+'.json')) -Encoding UTF8}
[ordered]@{label='RETROSPECTIVE ORACLE / NOT FORECAST-VALID / NOT DEPLOYABLE';input_hash=(Get-FileHash (Join-Path $PhaseADirectory 'rows.json')).Hash.ToLowerInvariant();policy_hash=(Get-FileHash (Join-Path $root 'docs\trend_shrinkage_policy.md')).Hash.ToLowerInvariant();core_hash=(Get-FileHash (Join-Path $root 'reports\task7_shrinkage\loss_core.ps1')).Hash.ToLowerInvariant();script_hash=(Get-FileHash $PSCommandPath).Hash.ToLowerInvariant();python_executed=$false}|ConvertTo-Json|Set-Content (Join-Path $OutputDirectory 'validation.json') -Encoding UTF8
$results|ConvertTo-Json -Depth 7
