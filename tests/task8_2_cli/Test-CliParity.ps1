param([Parameter(Mandatory=$true)][string]$RunDirectory,[Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'json_array_reader.ps1')
$canonical='C:\Projects\green-means-go'
if(Test-Path -LiteralPath $OutputDirectory){throw 'Evidence exists'}
New-Item -ItemType Directory -Path $OutputDirectory|Out-Null
$mismatches=New-Object Collections.Generic.List[object];$comparisons=0;$maxDifference=0.
. (Join-Path $PSScriptRoot 'parity_assertions.ps1')
$expected=@{};foreach($path in @('outputs/runs/task5_20261004/final_original/point_forecasts.json','outputs/runs/task6_20261004/original/point_forecasts.json','outputs/runs/task7_20261004/rolling_origin_final/point_forecasts.json')){
 $records=Read-ParityJsonArrayFile (Join-Path $canonical $path)
 foreach($row in $records){$model=$(if($row.PSObject.Properties.Name -contains 'baseline_requested'){$row.baseline_requested}else{'S1'});$key="$($row.session_id)|$($row.driver_number)|$($row.origin_lap)|$($row.target_lap)|$($row.R_policy)|$model";if($expected.ContainsKey($key)){throw 'HISTORICAL_DUPLICATE_KEY'};$expected[$key]=$row}
}
$transitions=Read-ParityJsonArrayFile (Join-Path $RunDirectory 'primary/prediction_phase/2025-01-R-transitions.json')
$historical=Read-ParityJsonArrayFile (Join-Path $canonical 'reports/task4_closure/original/transitions.json')
$transitionMap=@{};foreach($row in $historical){if($transitionMap.ContainsKey($row.key)){throw 'HISTORICAL_TRANSITION_DUPLICATE'};$transitionMap[$row.key]=$row}
$seen=New-Object 'Collections.Generic.HashSet[string]';foreach($row in $transitions){if(-not $seen.Add($row.key) -or -not $transitionMap.ContainsKey($row.key)){throw 'TRANSITION_KEY_MISMATCH'};Compare-Parity $row $transitionMap[$row.key] $row.key}
if($seen.Count -ne $transitionMap.Count -or $seen.Count -ne 3432 -or -not $seen.SetEquals([string[]]@($transitionMap.Keys))){throw 'TRANSITION_MEMBERSHIP_MISMATCH'}
$packets=Read-ParityJsonArrayFile (Join-Path $RunDirectory 'primary/prediction_phase/2025-01-R-predictions.json')
$seen.Clear();$native=New-Object Collections.Generic.List[object]
foreach($row in $packets){if($row.key -isnot [string]){throw 'NONSCALAR_PACKET_KEY'};foreach($model in @('B0','B1','B2','S1')){$key=$row.key+'|'+$model;if(-not $seen.Add($key) -or -not $expected.ContainsKey($key)){throw 'CLI_KEY_MISMATCH'};Compare-Parity $row.forecasts.$model $expected[$key] $key;$native.Add([pscustomobject]@{key=$row.key;model=$model;payload=$row.forecasts.$model})}}
if($seen.Count -ne $expected.Count -or $seen.Count -ne 13728 -or -not $seen.SetEquals([string[]]@($expected.Keys))){throw 'CLI_MEMBERSHIP_MISMATCH'}
$report=[ordered]@{result=$(if($mismatches.Count){'FAIL'}else{'PASS'});transitions=$transitions.Count;native_payloads=$seen.Count;fields=$comparisons;max_numeric_difference=$maxDifference;mismatches=@($mismatches.ToArray());point_tolerance_s=1e-9;lambda_slope_tolerance=1e-12;canonical_historical_comparison=$true;external_performance=$false;oracle_executed=$false}
[IO.File]::WriteAllText((Join-Path $OutputDirectory 'native_parity.json'),($report|ConvertTo-Json -Depth 100),(New-Object Text.UTF8Encoding($false)))
if($report.result -cne 'PASS'){throw 'CLI_NATIVE_PARITY_FAILED'}
# Read only emitted fields: no prediction or outcome recomputation.
$issued=@{};foreach($line in [IO.File]::ReadLines((Join-Path $RunDirectory 'primary/forecast_issuance.jsonl'))){$row=ConvertFrom-Json -InputObject $line;$key="$($row.session_id)|$($row.driver_number)|$($row.origin_lap)|$($row.target_lap)|$($row.R)|$($row.model)";if($issued.ContainsKey($key)){throw 'DUPLICATE_ISSUANCE_KEY'};$issued[$key]=$row}
$evaluation=New-Object Collections.Generic.List[object];$scoreKeys=New-Object 'Collections.Generic.HashSet[string]'
foreach($line in [IO.File]::ReadLines((Join-Path $RunDirectory 'primary/scored_forecasts.jsonl'))){$row=ConvertFrom-Json -InputObject $line;$full=$row.issuance_ref;if(-not $issued.ContainsKey($full) -or -not $scoreKeys.Add($full)){throw 'SCORE_ISSUANCE_KEY_MISMATCH'};$i=$issued[$full];$key=$full.Substring(0,$full.LastIndexOf('|'));$evaluation.Add([pscustomobject]@{key=$key;session_id=$row.session_id;driver_number=$row.driver_number;origin_lap=$row.origin_lap;target_lap=$row.target_lap;R=$row.R;model=$row.model;origin_eligible=$i.origin_eligible;point_available=$i.model_forecastable;target_observed=($null -ne $row.target_source_ref);target_status=$row.target_status;scenario_status=$row.scenario_status;scored=$row.scored;target_value=$row.target_time_s;error_target_minus_forecast_s=$row.error_target_minus_forecast_s})}
if($scoreKeys.Count -ne $issued.Count -or $issued.Count -ne $expected.Count){throw 'EMITTED_LEDGER_MEMBERSHIP_MISMATCH'}
foreach($entry in @(@('native_forecasts.json',@($native.ToArray())),@('native_evaluation.json',@($evaluation.ToArray())),@('transitions.json',$transitions))){[IO.File]::WriteAllText((Join-Path $OutputDirectory $entry[0]),(ConvertTo-Json -InputObject $entry[1] -Depth 100),(New-Object Text.UTF8Encoding($false)))}
& (Join-Path $PSScriptRoot 'Test-EvaluationParity.ps1') -OutputDirectory $OutputDirectory
Write-Host ('CLI parity PASS; transitions='+$transitions.Count+' payloads='+$seen.Count)
