param([Parameter(Mandatory=$true)][string]$RunDirectory,[Parameter(Mandatory=$true)][string]$ResultDirectory)
$ErrorActionPreference='Stop'
$module=Join-Path (Split-Path -Parent $PSScriptRoot) 'reports/task8_2_executor'
foreach($name in @('reconciliation_barrier.ps1','independent_reconciler.ps1','independent_arithmetic.ps1')){. (Join-Path $module $name)}
$runPath=[IO.Path]::GetFullPath($RunDirectory).TrimEnd('\');$resultRoot=[IO.Path]::GetFullPath($ResultDirectory).TrimEnd('\')
$primary=Join-Path $runPath 'primary'
if($resultRoot -ieq $primary -or $resultRoot.StartsWith($primary+'\',[StringComparison]::OrdinalIgnoreCase) -or $primary.StartsWith($resultRoot+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'RECONCILIATION_OUTPUT_OVERLAP'}
if(Test-Path -LiteralPath $resultRoot){throw 'RECONCILIATION_RESULT_DIRECTORY_MUST_BE_NEW'}
$contextPath=Join-Path $runPath 'reconciliation_context.json';$context=Read-ReconciliationJson $contextPath
if($context.stage -cne 'PRIMARY_EVALUATION_COMPLETE' -or $context.run_directory -cne $runPath){throw 'RECONCILIATION_CONTEXT_STAGE_OR_RUN'}
New-Item -ItemType Directory -Path $resultRoot|Out-Null
$failure=@();$arithmetic=$null;$audit=$null;$status='FAIL'
try{
 Assert-ReconciliationHashes $primary $context.primary_artifact_hashes -ExactSet
 foreach($entry in @(Get-ReconciliationEntries $context.input_artifact_hashes)){if((Get-ReconciliationHash $entry.Name) -cne $entry.Value){throw 'RECONCILIATION_INPUT_DRIFT'}}
 foreach($entry in @(Get-ReconciliationEntries $context.identity_file_hashes)){if((Get-ReconciliationHash $entry.Name) -cne $entry.Value){throw 'RECONCILIATION_IDENTITY_DRIFT'}}
 if($context.mode -ceq 'ExternalAuthorized'){
  $expected=@(2..24|ForEach-Object {'2025-{0:00}-R' -f $_});if(($context.session_ids -join '|') -cne ($expected -join '|')){throw 'RECONCILIATION_EXTERNAL_UNIVERSE'}
 }elseif($context.mode -ceq 'Validation'){if(@($context.session_ids|Where-Object {$_ -cne '2025-01-R' -and $_ -cnotmatch '^SYNTHETIC-'}).Count){throw 'RECONCILIATION_VALIDATION_SCOPE'}}else{throw 'RECONCILIATION_UNSUPPORTED_MODE'}
 if(@($context.session_ids|Where-Object {$_ -cmatch '^2024-'}).Count -or (Test-Path -LiteralPath (Join-Path $runPath 'oracle_diagnostic'))){throw 'RECONCILIATION_ORACLE_OR_HOLDOUT_PRESENT'}
 $audit=Invoke-IndependentReconciliation $runPath $context
 $arithmetic=Invoke-IndependentArithmetic $audit $context
 $contextReports=Assert-IndependentContextReports $audit $context $runPath
 Assert-ReconciliationHashes $primary $context.primary_artifact_hashes -ExactSet
 $status='PASS'
}catch{$failure+= [ordered]@{message=$_.Exception.Message;position=$_.InvocationInfo.PositionMessage;stack=$_.ScriptStackTrace}}
$checks=[ordered]@{result=$status;checks=$(if($status -ceq 'PASS'){$script:ReconciliationChecks}else{@()});failures=$failure;arithmetic=$arithmetic;context_reports=$(if($status -ceq 'PASS'){$contextReports}else{$null});scope=$context.mode;oracle_executed=$false;production_functions_imported=$false}
Save-ReconciliationJson (Join-Path $resultRoot 'scientific_checks.json') $checks
if($null -ne $audit){Save-ReconciliationJson (Join-Path $resultRoot 'support_semantic_audit.json') $audit.support_semantic_audit}
$result=[ordered]@{schema_version='independent-primary-reconciliation/1.0.0';status=$status;run_id=$context.run_id;authorization_seal_hash=$context.authorization_seal_hash;design_hash=$context.design_hash;executor_hash=$context.executor_hash;race_universe_hash=$context.race_universe_hash;panel_hash=$context.panel_hash;R_hash=$context.R_hash;context_hash=(Get-ReconciliationHash $contextPath);reconciler_hash=$context.reconciler_hash;primary_artifact_hashes=$context.primary_artifact_hashes;input_artifact_hashes=$context.input_artifact_hashes;checks_executed=$(if($status -ceq 'PASS'){$script:ReconciliationChecks}else{@()});checks_passed=$(if($status -ceq 'PASS'){$script:ReconciliationChecks.Count}else{0});checks_failed=$failure.Count;failure_details=$failure;timestamp=[DateTime]::UtcNow.ToString('o');scientific_checks_hash=(Get-ReconciliationHash (Join-Path $resultRoot 'scientific_checks.json'))}
Save-ReconciliationJson (Join-Path $resultRoot 'reconciliation_result.json') $result
if($status -cne 'PASS'){throw 'INDEPENDENT_RECONCILIATION_FAIL_PRESERVED'}
$null=Assert-ReconciliationResult $runPath (Join-Path $resultRoot 'reconciliation_result.json')
Write-Host ('Independent reconciliation PASS; '+$context.run_id)
