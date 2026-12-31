param(
    [string]$CanonicalRoot='C:\Projects\green-means-go',
    [ValidateRange(1,3600)][int]$TimeoutSeconds=600,
    [ValidateRange(1,2)][int]$MaximumAttempts=2,
    [ValidateRange(0,60)][int]$RetryDelaySeconds=5
)
$ErrorActionPreference='Stop'
$implementationRoot=Split-Path -Parent $PSScriptRoot
$helperDirectory=Join-Path $implementationRoot 'reports/task8_1_continuation'
$seal=Get-Content -LiteralPath (Join-Path $helperDirectory 'implementation_manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
foreach($p in $seal.files.PSObject.Properties){
    if([IO.Path]::IsPathRooted($p.Name) -or $p.Name -match '(^|[\\/])\.\.([\\/]|$)'){throw 'Invalid implementation path'}
    $hash=(Get-FileHash -LiteralPath (Join-Path $implementationRoot $p.Name) -Algorithm SHA256).Hash.ToLowerInvariant()
    if($hash -cne $p.Value){throw "Continuation implementation changed: $($p.Name)"}
}
. (Join-Path $helperDirectory 'continuation_core.ps1')
$manifest=Read-ContinuationJson (Join-Path $helperDirectory 'reuse_manifest.json')
$freeze=Read-ContinuationJson (Join-Path $helperDirectory 'parent_freeze.json')
# Validate every historical hash before accepting any reuse or launching Python.
Assert-ContinuationPlan $manifest $CanonicalRoot
Assert-ContinuationFrozen $freeze $CanonicalRoot
if(-not ('GmgContinuation.JobRunner' -as [type])){Add-Type -Path (Join-Path $helperDirectory 'process_runner.cs')}
$python=Join-Path $CanonicalRoot '.venv/Scripts/python.exe'
$id=New-ContinuationRunId
$logRoot=Join-Path $CanonicalRoot "reports/runs/$id"
$outputRoot=Join-Path $CanonicalRoot "outputs/runs/$id"
New-Item -ItemType Directory -Path $logRoot | Out-Null
New-Item -ItemType Directory -Path $outputRoot | Out-Null
$status=[ordered]@{run_id=$id;historical_run_id=$manifest.historical_run_id;
    task8_1_status='INCOMPLETE';task8_2_status='NOT_STARTED';task8_status='ACTIVE';sprint2_status='ACTIVE';
    execution_status='STARTED';timeout_seconds=$TimeoutSeconds;maximum_attempts=$MaximumAttempts;
    retry_delay_seconds=$RetryDelaySeconds;retry_targets=(Get-ContinuationSets).retry;
    acquisition_outcomes=@();forecast_models_run=$false;characterization_run=$false;validation_panel_selected=$false;
    context_quality_review_pending=$manifest.pending_context_review;failure_reason=$null}
$provenance=[ordered]@{run_id=$id;source_run_id=$manifest.historical_run_id;
    reuse_mode='IMMUTABLE_REFERENCES_NO_COPY_NO_REBUILD';reuse=$manifest.reuse;development=$manifest.development;
    accepted_source_ledger_sha256=$manifest.accepted_ledger_sha256;
    continuation_implementation_manifest_sha256=Get-ContinuationHash (Join-Path $helperDirectory 'implementation_manifest.json');
    parent_freeze_sha256=Get-ContinuationHash (Join-Path $helperDirectory 'parent_freeze.json');new_acquisitions=@()}
$inputs=New-Object Collections.Generic.List[object]
$inputs.Add([ordered]@{session_id='2025-01-R';load_status='REUSED_SNAPSHOT';failure_reason=$null;
    dataset_directory=$manifest.development.dataset_directory;recovery_directory=$manifest.development.recovery_directory;
    provenance_role='DEVELOPMENT_REFERENCE'})
foreach($record in $manifest.reuse){$inputs.Add([ordered]@{session_id=$record.session_id;load_status='REUSED_SNAPSHOT';
    failure_reason=$null;dataset_directory=$record.dataset_directory;recovery_directory=$record.recovery_directory;
    provenance_role='VERIFIED_HISTORICAL_REUSE';source_run_id=$record.original_run_id})}
foreach($sid in (Get-ContinuationSets).retry){$inputs.Add([ordered]@{session_id=$sid;load_status='NOT_ATTEMPTED';
    failure_reason=$null;dataset_directory=$null;recovery_directory=$null;provenance_role='NEW_BOUNDED_ATTEMPTS';
    continuation_classification='UNKNOWN'})}
function Save-ContinuationCheckpoint {
    Write-ContinuationJson (Join-Path $logRoot 'inputs.json') @($inputs.ToArray() | Sort-Object {$_.session_id})
    Write-ContinuationJson (Join-Path $logRoot 'provenance.json') $provenance
    Write-ContinuationJson (Join-Path $logRoot 'status.json') $status
}
function Invoke-ContinuationStage($StageArguments,[string]$Prefix,[string]$Stage,[string]$Sid) {
    $r=Invoke-ContinuationProcess $python $StageArguments $CanonicalRoot ($Prefix+'.stdout.log') ($Prefix+'.stderr.log') $TimeoutSeconds $Stage $Sid
    Write-ContinuationJson ($Prefix+'.process.json') $r
    return $r
}
Save-ContinuationCheckpoint
$reuseIndex=0
try {
    $preflight=Invoke-ContinuationStage @('-B','-c',"import sys,fastf1; assert (3,11) <= sys.version_info[:2] < (3,12); assert fastf1.__version__ == '3.8.3'; print(sys.version); print(fastf1.__version__)") (Join-Path $logRoot 'preflight') 'PREFLIGHT' ''
    if(-not $preflight.CleanupVerified){throw 'UNSAFE_PROCESS_CLEANUP'}
    if($preflight.Status -ne 'EXITED' -or $preflight.ExitCode -ne 0){throw 'Project Python/FastF1 preflight failed; environment unchanged'}
    $reuseIndex=0
    foreach($record in $manifest.reuse){
        Assert-ContinuationDataset $record.dataset_directory $record.session_id
        Assert-ContinuationRecovery $record.recovery_directory $record.dataset_directory $CanonicalRoot
        $reuseIndex++
        Write-Host ('[REUSE {0:00}/20] {1} VERIFIED' -f $reuseIndex,$record.session_id)
    }
    $targetIndex=0
    foreach($sid in (Get-ContinuationSets).retry){
        $targetIndex++;$round=[int]$sid.Substring(5,2)
        Write-Host "[RETRY $targetIndex/3] $sid"
        $entry=@($inputs | Where-Object {$_.session_id -ceq $sid})[0]
        $raceDirectory=Join-Path $outputRoot $sid
        New-Item -ItemType Directory -Path $raceDirectory | Out-Null
        $retry=Invoke-ContinuationRetry $sid $MaximumAttempts {
            param($attemptNumber)
            $attemptId='attempt_{0:00}' -f $attemptNumber
            $attemptLog=Join-Path $logRoot "$sid/$attemptId"
            $attemptData=Join-Path $raceDirectory $attemptId
            New-Item -ItemType Directory -Path $attemptLog | Out-Null
            New-Item -ItemType Directory -Path $attemptData | Out-Null
            $original=Join-Path $attemptData 'original'
            $entry.load_status='LOAD_STARTED';$entry.continuation_classification='UNKNOWN'
            Save-ContinuationCheckpoint
            $process=Invoke-ContinuationStage @('-B','-m','green_means_go','--year','2025','--round',([string]$round),
                '--session','R','--cache',(Join-Path $CanonicalRoot '.cache/fastf1'),'--output',$original) (Join-Path $attemptLog 'load') 'ACQUIRE' $sid
            $stderrPath=Join-Path $attemptLog 'load.stderr.log'
            $stderr=$(if(Test-Path -LiteralPath $stderrPath){[IO.File]::ReadAllText($stderrPath)}else{$process.Error})
            $classification=Get-ContinuationFailure $process $stderr 'ACQUIRE'
            if($process.Status -eq 'EXITED' -and $process.ExitCode -eq 0 -and $process.CleanupVerified){
                try{Assert-ContinuationDataset $original $sid;$classification='ACQUIRED_COMPLETE'}catch{$classification='OBSERVATION_FAILURE'}
            }
            $partialHashes=[ordered]@{}
            if(Test-Path -LiteralPath $original){foreach($file in Get-ChildItem -LiteralPath $original -File){$partialHashes[$file.Name]=Get-ContinuationHash $file.FullName}}
            $item=[ordered]@{session_id=$sid;attempt=$attemptNumber;classification=$classification;artifact_sha256=$partialHashes;
                process=$process;timeout_seconds=$TimeoutSeconds;dataset_directory=$original;
                stdout_path=(Join-Path $attemptLog 'load.stdout.log');stderr_path=(Join-Path $attemptLog 'load.stderr.log');
                cache_evidence=Get-ContinuationCacheEvidence $stderr ($process.Status -eq 'TIMED_OUT')}
            Write-ContinuationJson (Join-Path $attemptLog 'attempt.json') $item
            return [pscustomobject]$item
        } $RetryDelaySeconds
        if($null -eq $retry.success){
            $last=$retry.attempts[-1]
            $entry.load_status='LOAD_OR_BUILD_FAILED';$entry.continuation_classification=$last.classification
            $entry.failure_reason="$($last.classification): $($last.stderr_path)"
        }else{
            $original=$retry.success.dataset_directory
            $entry.dataset_directory=$original;$entry.load_status='PARTIAL'
            $entry.continuation_classification='OBSERVATION_FAILURE'
            $attemptBase=Split-Path -Parent $original
            $attemptLog=Split-Path -Parent $retry.success.stdout_path
            try {
                $rebuilt=Join-Path $attemptBase 'rebuilt'
                $p=Invoke-ContinuationStage @('-B','-m','green_means_go','--snapshot',(Join-Path $original 'source_snapshot.json'),'--output',$rebuilt) (Join-Path $attemptLog 'rebuild') 'REBUILD' $sid
                if(-not $p.CleanupVerified){throw 'UNSAFE_PROCESS_CLEANUP'}
                if($p.Status -ne 'EXITED' -or $p.ExitCode -ne 0){throw 'Observation rebuild process failed or timed out'}
                $matched=Compare-ContinuationRebuild $original $rebuilt
                $entry.continuation_classification='RECOVERY_FAILURE'
                $recovery=Join-Path $attemptBase 'recovery'
                $p=Invoke-ContinuationStage @('-B','-m','green_means_go.recovery','--completed',(Join-Path $original 'completed_laps.json'),
                    '--snapshot',(Join-Path $original 'source_snapshot.json'),'--output',$recovery,'--all-definitions') (Join-Path $attemptLog 'recovery') 'RECOVERY' $sid
                if(-not $p.CleanupVerified){throw 'UNSAFE_PROCESS_CLEANUP'}
                if($p.Status -ne 'EXITED' -or $p.ExitCode -ne 0){throw 'Recovery process failed or timed out'}
                Assert-ContinuationRecovery $recovery $original $CanonicalRoot
                $entry.recovery_directory=$recovery;$entry.load_status='LOADED';$entry.continuation_classification='ACQUIRED_COMPLETE'
                $provenance.new_acquisitions+= [ordered]@{session_id=$sid;successful_attempt=$retry.success.attempt;
                    dataset_directory=$original;recovery_directory=$recovery;original_rebuild_sha256=$matched;
                    recovery_manifest_sha256=Get-ContinuationHash (Join-Path $recovery 'manifest.json')}
            }catch{
                $entry.failure_reason=$_.Exception.Message
                if($entry.failure_reason -match 'UNSAFE_PROCESS_CLEANUP'){throw}
            }
        }
        $status.acquisition_outcomes+=[ordered]@{session_id=$sid;classification=$entry.continuation_classification;
            load_status=$entry.load_status;attempts=$retry.attempts;failure_reason=$entry.failure_reason}
        Write-Host "[DONE] $sid $($entry.continuation_classification)"
        Save-ContinuationCheckpoint
    }
    $status.execution_status='READY_FOR_BLIND_CHARACTERIZATION_REVIEW_REQUIRED'
    # Deliberately stop at handoff. No characterization, thresholds, panel or forecasts.
}catch{
    $status.execution_status='FAILED_OR_INTERRUPTED';$status.failure_reason=$_.Exception.Message
}finally{
    try{Assert-ContinuationPlan $manifest $CanonicalRoot;Assert-ContinuationFrozen $freeze $CanonicalRoot;
        $status.historical_and_frozen_hashes_unchanged=$true}
    catch{$status.execution_status='INTEGRITY_FAILURE';$status.failure_reason=$_.Exception.Message;$status.historical_and_frozen_hashes_unchanged=$false}
    Save-ContinuationCheckpoint
}
Write-Host "Continuation: $($status.execution_status). Reused: $reuseIndex/20. Evidence: $logRoot"
Write-Host 'Task8.1 INCOMPLETE; Task8.2 NOT_STARTED; Task8 ACTIVE; Sprint2 ACTIVE.'
if($status.execution_status -ne 'READY_FOR_BLIND_CHARACTERIZATION_REVIEW_REQUIRED'){throw 'Continuation requires saved-evidence investigation'}
