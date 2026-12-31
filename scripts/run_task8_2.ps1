param([string]$CanonicalRoot='C:\Projects\green-means-go',[ValidateSet('Validation','ExternalAuthorized')][string]$Mode='Validation',[Parameter(Mandatory=$true)][string]$OutputDirectory,[string]$AuthorizationPath,[ValidateSet('Produce','Finalize')][string]$Action='Produce',[string]$RunId,[string]$ReconciliationPath)
$ErrorActionPreference='Stop';$savedOutput=$OutputDirectory;$repoRoot=$CanonicalRoot
$module=Join-Path (Split-Path -Parent $PSScriptRoot) 'reports/task8_2_executor'
. (Join-Path $module 'executor_core.ps1') -CanonicalRoot $repoRoot
foreach($file in @('reconciliation_barrier.ps1','execution_flow.ps1','report_core.ps1','ledger_core.ps1','phase_barrier.ps1','panel_core.ps1','cohort_core.ps1','session_runner.ps1')){. (Join-Path $module $file)}
$OutputDirectory=$savedOutput
$sessions=@(if($Mode -ceq 'Validation'){'2025-01-R'}else{2..24|ForEach-Object {'2025-{0:00}-R' -f $_}})
foreach($session in $sessions){Assert-ExecutorScope $session $Mode $AuthorizationPath}
if($Action -ceq 'Finalize'){Complete-ReconciledExecution $OutputDirectory $ReconciliationPath $Mode $AuthorizationPath;exit}
if(-not $RunId){$RunId='task8_2-'+[Guid]::NewGuid().ToString('N')}
if($Mode -ceq 'ExternalAuthorized'){$auth=Read-ExecutorJson $AuthorizationPath;if($auth.run_id -cne $RunId){throw 'AUTHORIZATION_RUN_ID_REQUIRED'}}
if(Test-Path -LiteralPath $OutputDirectory){throw 'Output must be new; historical evidence is immutable'}
$outputPath=[IO.Path]::GetFullPath($OutputDirectory)
foreach($p in $registry.input_file_sha256.PSObject.Properties){if($outputPath.StartsWith(([IO.Path]::GetDirectoryName($p.Name).TrimEnd('\')+'\'),[StringComparison]::OrdinalIgnoreCase)){throw 'Output overlaps frozen evidence'}}
New-Item -ItemType Directory -Path $OutputDirectory|Out-Null
$privateRoot=Join-Path $OutputDirectory 'primary/prediction_phase';New-Item -ItemType Directory -Path $privateRoot -Force|Out-Null
$phase=New-ExecutorPhase $Mode;$phase.executor_acceptance='PASS';$phase.authorization=$AuthorizationPath
if($Mode -ceq 'ExternalAuthorized'){Set-ExecutorPhase $phase 'EXECUTOR_ACCEPTED';Set-ExecutorPhase $phase 'EXTERNAL_EXECUTION_AUTHORIZED'}
$inputHashes=[ordered]@{};$predictionHashes=[ordered]@{}
function Save-RunJson([string]$Path,$Object){if(Test-Path -LiteralPath $Path){throw 'Do not overwrite run artifact'};[IO.File]::WriteAllText($Path,(ConvertTo-Json -InputObject $Object -Depth 100 -Compress),(New-Object Text.UTF8Encoding($false)))}
# Phase 1 for the entire universe: no query-target evaluation occurs here.
foreach($session in $sessions){
 Write-Host ('Origin-only predictions: '+$session)
 $data=Get-ExecutorSessionInput $session $Mode $AuthorizationPath
 foreach($path in $data.paths.Values){$inputHashes[$path]=Get-ExecutorHash $path}
 $links=@(New-ExecutorTransitions $data.completed $data.quarantine $data.snapshot $data.recovery $session $Mode $AuthorizationPath)
 $predictions=Invoke-ExecutorPredictions $data.completed $links $session $Mode $AuthorizationPath
 $path=Join-Path $privateRoot ($session+'-predictions.json');Save-RunJson $path $predictions.forecasts;$predictionHashes[$path]=Get-ExecutorHash $path
 Save-RunJson (Join-Path $privateRoot ($session+'-transitions.json')) $links
}
if($Mode -ceq 'ExternalAuthorized'){Set-ExecutorPhase $phase 'PREDICTIONS_COMPLETE'}else{$phase.stage='PREDICTIONS_COMPLETE'}
# Phase 2 reads only the already frozen prediction packet for each race.
$allIssued=New-Object Collections.Generic.List[object];$allScoring=New-Object Collections.Generic.List[object];$allLearning=New-Object Collections.Generic.List[object]
$raceMetrics=@();$pairMetrics=@();$denominators=@();$supportReports=@();$allPairs=@();$allForecastRows=@();$raceReportIndex=@{}
foreach($session in $sessions){
 Write-Host ('Frozen prediction evaluation: '+$session)
 $data=Get-ExecutorSessionInput $session $Mode $AuthorizationPath
 $links=@(Read-ExecutorJson (Join-Path $privateRoot ($session+'-transitions.json')))
 $predictionFile=Join-Path $privateRoot ($session+'-predictions.json')
 if((Get-ExecutorHash $predictionFile) -cne $predictionHashes[$predictionFile]){throw 'FROZEN_PREDICTION_DRIFT'}
 $points=@(Read-ExecutorJson $predictionFile);$state=New-ExecutorSessionState $data.completed $links $session $Mode $AuthorizationPath
 $run=[pscustomobject]@{state=$state;forecasts=$points;predictions_sha256=$predictionHashes[$predictionFile]}
 $evaluated=Complete-ExecutorEvaluation $run $links
 $ledgers=New-ExecutorLedgers $state $links $points $evaluated.evaluation $RunId ([ordered]@{prediction_packet_sha256=$predictionHashes[$predictionFile];frozen_design_sha256=(Get-ExecutorHash (Join-Path $repoRoot 'reports/task8_2_design/frozen_dependencies.json'))})
 foreach($row in $ledgers.issuance){$allIssued.Add($row)};foreach($row in $ledgers.scoring){$allScoring.Add($row)};foreach($row in $ledgers.s1_audit){$allLearning.Add($row)}
 $sessionPairs=@();foreach($r in @('R0','R1','R2','R3')){
  foreach($model in @('B0','B1','B2','S1')){$raceMetrics+=Get-ExecutorMetric $evaluated.evaluation $session $r $model 'FULL_METHOD' $Mode $AuthorizationPath;$denominators+=Get-ExecutorDenominator $evaluated.evaluation $session $r $model $Mode $AuthorizationPath;$supportReports+=Get-ExecutorSupportReport $ledgers.issuance $evaluated.evaluation $session $r $model $Mode $AuthorizationPath}
  foreach($candidate in @('B1','B2','S1')){$pairs=@(Get-ExecutorPairs $evaluated.evaluation $candidate $r $Mode $AuthorizationPath);$allPairs+=$pairs;$metric=Get-ExecutorPairMetric $pairs $session $r $candidate 'PRIMARY' $Mode $AuthorizationPath;$pairMetrics+=$metric;$sessionPairs+=$metric;if($candidate -ceq 'S1'){$pairMetrics+=Get-ExecutorS1CohortReports $pairs $evaluated.evaluation $points $session $r $Mode $AuthorizationPath}}
 };$raceReportIndex[$session]=$sessionPairs;$allForecastRows+=$points
}
Set-ExecutorPhase $phase 'PRIMARY_EVALUATION_COMPLETE'
$files=@();foreach($entry in @(@('issuance',@($allIssued.ToArray())),@('scoring',@($allScoring.ToArray())),@('s1_audit',@($allLearning.ToArray())),@('race_metrics',$raceMetrics),@('paired_comparisons',$pairMetrics),@('denominators',$denominators),@('support',$supportReports))){$files+=Write-ExecutorArtifact $OutputDirectory $entry[0] $entry[1] $Mode $AuthorizationPath}
$panel=@(Get-ExecutorPanelMetadata);if($Mode -ceq 'ExternalAuthorized'){foreach($row in $panel){$row.R_reports=@($raceReportIndex[$row.session_id]);$row.interpretation='Frozen four-race panel; overlapping roles count each race once. Same exact paired metrics as the full universe.'}}
$files+=Write-ExecutorArtifact $OutputDirectory 'panel_report' $panel $Mode $AuthorizationPath
$macro=@();$micro=@();foreach($r in @('R0','R1','R2','R3')){foreach($candidate in @('B1','B2','S1')){$p=@($allPairs|Where-Object {$_.R -ceq $r -and $_.candidate -ceq $candidate});$season=Get-ExecutorSeason $p $sessions @() $candidate $r 'PRIMARY' $Mode $AuthorizationPath;$macro+=$season.macro;$micro+=$season.micro}}
$files+=Write-ExecutorArtifact $OutputDirectory 'macro_report' $macro $Mode $AuthorizationPath
$files+=Write-ExecutorArtifact $OutputDirectory 'micro_report' $micro $Mode $AuthorizationPath
$codeHashes=[ordered]@{};foreach($file in Get-ChildItem -LiteralPath $module -File|Sort-Object Name){$codeHashes[$file.Name]=Get-ExecutorHash $file.FullName};$codeHashes['run_task8_2.ps1']=Get-ExecutorHash $PSCommandPath
$configuration=Get-ExecutorTextHash (($sessions -join '|')+'|'+$Mode+'|external-validation-execution/1.0.0')
foreach($p in $registry.dependency_sha256.PSObject.Properties){if((Get-ExecutorHash (Join-Path $repoRoot $p.Name)) -cne $p.Value){throw 'FROZEN_DEPENDENCY_DRIFT_BEFORE_FREEZE'}}
foreach($p in $registry.input_file_sha256.PSObject.Properties){if((Get-ExecutorHash $p.Name) -cne $p.Value){throw 'FROZEN_INPUT_DRIFT_BEFORE_FREEZE'}}
$manifest=[pscustomobject][ordered]@{design_version=$script:ExecutorSchemas.design_version;run_id=$RunId;stage='PRIMARY_VALIDATED';input_sha256=$inputHashes;dependency_sha256=$registry.dependency_sha256;executor_sha256=$codeHashes;configuration_sha256=$configuration;runtime=[ordered]@{PowerShell=$PSVersionTable.PSVersion.ToString();mode=$Mode;live_validated=$false};tests_executed=@('runtime_schema_validation','prediction_packet_hash_before_scoring','prediction_packet_immutability','unique_artifact_keys','frozen_hashes_before_primary_freeze');checks=[ordered]@{oracle_executed=$false;all_source_origins_retained=$true;race_count=$sessions.Count};reconciliation=[ordered]@{issuance=$allIssued.Count;scoring=$allScoring.Count;s1_audit=$allLearning.Count;denominator_records=$denominators.Count};failures=@();execution_status=$(if($Mode -ceq 'Validation'){'NOT_STARTED'}else{'EXECUTED_AWAITING_REVIEW'});task8_2_status='AWAITING_STATISTICAL_REVIEW'}
Save-RunJson (Join-Path $OutputDirectory 'validation_draft.json') $manifest
Save-ReconciliationContext $OutputDirectory $RunId $Mode $AuthorizationPath $sessions $inputHashes $configuration $manifest
Write-Host 'Primary evaluation complete; independent reconciliation and explicit finalization required.'
