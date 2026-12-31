param([string]$CanonicalRoot='C:\Projects\green-means-go',[Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference='Stop'
$packageRoot=Split-Path -Parent $PSScriptRoot
$helpers=Join-Path $packageRoot 'reports/task8_1_continuation'
. (Join-Path $helpers 'continuation_core.ps1')
if(Test-Path -LiteralPath $OutputDirectory){throw 'Test evidence directory must be new'}
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
Add-Type -Path (Join-Path $helpers 'process_runner.cs')
$checks=New-Object Collections.Generic.List[object]
function Assert-CT([string]$Name,[bool]$Condition){$checks.Add([ordered]@{name=$Name;passed=$Condition});if(-not $Condition){throw "FAIL: $Name"}}
function Throws-CT([scriptblock]$Action){try{& $Action;return $false}catch{return $true}}
try {
    Assert-CT 'Windows PowerShell 5.1' ($PSVersionTable.PSVersion.Major -eq 5 -and $PSVersionTable.PSVersion.Minor -eq 1)
    $sets=Get-ContinuationSets
    Assert-CT 'exact three targets' (($sets.retry -join ',') -ceq '2025-10-R,2025-11-R,2025-24-R')
    Assert-CT 'exact 20 complement reuse' ($sets.reuse.Count -eq 20 -and -not @($sets.reuse | Where-Object {$_ -cin $sets.retry}).Count)
    $manifest=Read-ContinuationJson (Join-Path $helpers 'reuse_manifest.json')
    Assert-ContinuationPlan $manifest $CanonicalRoot
    Assert-CT '432 historical hashes and reuse provenance' (@($manifest.historical_files.PSObject.Properties).Count -eq 432)
    $freeze=Read-ContinuationJson (Join-Path $helpers 'parent_freeze.json')
    Assert-ContinuationFrozen $freeze $CanonicalRoot
    Assert-CT '36 frozen statistical and existing implementation hashes' (@($freeze.files.PSObject.Properties).Count -eq 36)
    $bad=Read-ContinuationJson (Join-Path $helpers 'reuse_manifest.json')
    $first=@($bad.reuse[0].artifact_sha256.PSObject.Properties)[0]
    $first.Value='0000000000000000000000000000000000000000000000000000000000000000'
    Assert-CT 'corrupted reuse fails closed' (Throws-CT {Assert-ContinuationPlan $bad $CanonicalRoot})
    Assert-CT 'unexpected retry race rejected' (Throws-CT {Assert-ContinuationStage 'ACQUIRE' '2025-02-R'})
    Assert-CT 'forecast stage prohibited' (Throws-CT {Assert-ContinuationStage 'B0' '2025-10-R'})
    Assert-CT 'oracle stage prohibited' (Throws-CT {Assert-ContinuationStage 'ORACLE' '2025-10-R'})
    Assert-CT 'duplicate reuse identity rejected' (Throws-CT {Assert-ContinuationSet @('x','x') @('x','y') 'reuse'})
    Assert-CT 'path traversal prohibited' (Throws-CT {Assert-ContinuationRelativePath '../model.py'})
    $calls=New-Object Collections.Generic.List[int]
    $rr=Invoke-ContinuationRetry '2025-10-R' 2 {param($n);$calls.Add($n);[pscustomobject]@{classification='ACQUISITION_TIMEOUT'}}
    Assert-CT 'retry finite and capped at two' ($calls.Count -eq 2 -and $rr.attempts.Count -eq 2 -and $null -eq $rr.success)
    Assert-CT 'invalid retry count rejected' (Throws-CT {Invoke-ContinuationRetry '2025-10-R' 3 {}})
    $calls.Clear()
    $rr=Invoke-ContinuationRetry '2025-24-R' 2 {param($n);$calls.Add($n);[pscustomobject]@{classification='ACQUIRED_COMPLETE'}}
    Assert-CT 'success ends retries immediately' ($calls.Count -eq 1 -and $rr.success.classification -eq 'ACQUIRED_COMPLETE')
    Assert-CT 'unsafe cleanup aborts before another retry' (Throws-CT {Invoke-ContinuationRetry '2025-11-R' 2 {param($n);[pscustomobject]@{classification='UNSAFE_PROCESS_CLEANUP'}}})
    $fake=[pscustomobject]@{Status='EXITED';CleanupVerified=$true;ExitCode=1}
    Assert-CT 'missing laps unavailable, no weakened completion' ((Get-ContinuationFailure $fake 'ValueError: The source laps table is unavailable' 'ACQUIRE') -eq 'ACQUISITION_UNAVAILABLE')
    Assert-CT 'observation defect distinguished' ((Get-ContinuationFailure $fake 'ValueError: duplicate schema' 'ACQUIRE') -eq 'OBSERVATION_FAILURE')
    Assert-CT 'recovery failure distinguished' ((Get-ContinuationFailure $fake 'ValueError' 'RECOVERY') -eq 'RECOVERY_FAILURE')
    $fake.Status='TIMED_OUT'
    Assert-CT 'timeout distinguished from parser failure' ((Get-ContinuationFailure $fake '' 'ACQUIRE') -eq 'ACQUISITION_TIMEOUT')
    $cache=Get-ContinuationCacheEvidence "Using cached data for session_info`nNo cached data found for driver_info. Loading data..." $true
    Assert-CT 'cache hit missing and timeout retained' (($cache.events | ForEach-Object state) -join ',' -ceq 'CACHE_HIT,MISSING,TIMED_OUT')
    $cache=Get-ContinuationCacheEvidence "No cached data found for session_info`nData has been written to cache!" $true
    Assert-CT 'completed cache write not mislabeled as pending fetch timeout' (-not @($cache.events | Where-Object state -eq 'TIMED_OUT').Count)
    Assert-CT 'unobserved components unknown, never absence' ($cache.unknown_components.Count -gt 0 -and -not $cache.cache_completeness_claim)
    Assert-CT 'new run IDs unique and separate from source' ((New-ContinuationRunId) -cne (New-ContinuationRunId))
    $pairHashes=0
    foreach($record in $manifest.reuse){
        Assert-ContinuationDataset $record.dataset_directory $record.session_id
        Assert-ContinuationRecovery $record.recovery_directory $record.dataset_directory $CanonicalRoot
        $rebuild=Join-Path $CanonicalRoot "outputs/runs/$($manifest.historical_run_id)/$($record.session_id)/rebuilt"
        $pairHashes+=(Compare-ContinuationRebuild $record.dataset_directory $rebuild).Count
    }
    Assert-CT '20 reused datasets and recovery internals verified' ($pairHashes -eq 100)
    $python=Join-Path $CanonicalRoot '.venv/Scripts/python.exe'
    $prefix=Join-Path $OutputDirectory 'positive'
    $p=[GmgContinuation.JobRunner]::Run($python,@('-B','-c',"import sys; assert (3,11) <= sys.version_info[:2] < (3,12); print('quoted string')"),$CanonicalRoot,($prefix+'.out'),($prefix+'.err'),20,$false)
    Write-ContinuationJson ($prefix+'.json') $p
    Assert-CT 'actual isolated native Python and quoted argv' ($p.Status -eq 'EXITED' -and $p.ExitCode -eq 0 -and $p.CleanupVerified -and
        [IO.File]::ReadAllText($prefix+'.out').Trim() -ceq 'quoted string')
    $prefix=Join-Path $OutputDirectory 'negative'
    $p=[GmgContinuation.JobRunner]::Run($python,@('-B','-c','import sys; sys.exit(7)'),$CanonicalRoot,($prefix+'.out'),($prefix+'.err'),20,$false)
    Write-ContinuationJson ($prefix+'.json') $p
    Assert-CT 'nonzero exit preserved' ($p.Status -eq 'EXITED' -and $p.ExitCode -eq 7 -and $p.CleanupVerified)
    $prefix=Join-Path $OutputDirectory 'argv'
    $argvValue='a "b" C:\ending\'
    $p=[GmgContinuation.JobRunner]::Run($python,@('-B','-c','import sys; print(sys.argv[1])',$argvValue),$CanonicalRoot,($prefix+'.out'),($prefix+'.err'),20,$false)
    Write-ContinuationJson ($prefix+'.json') $p
    Assert-CT 'embedded double quotes and trailing backslash survive argv' ($p.ExitCode -eq 0 -and $p.CleanupVerified -and [IO.File]::ReadAllText($prefix+'.out').Trim() -ceq $argvValue)
    $prefix=Join-Path $OutputDirectory 'blocking_tree'
    $blocking="import subprocess,sys,time; c=subprocess.Popen([sys.executable,'-B','-c','import time; time.sleep(60)']); print(c.pid,flush=True); time.sleep(60)"
    $p=[GmgContinuation.JobRunner]::Run($python,@('-B','-c',$blocking),$CanonicalRoot,($prefix+'.out'),($prefix+'.err'),3,$false)
    Write-ContinuationJson ($prefix+'.json') $p
    Assert-CT 'blocking acquisition bounded' ($p.Status -eq 'TIMED_OUT' -and $p.ElapsedSeconds -lt 15)
    Assert-CT 'job tree cleanup verified' ($p.CleanupVerified -and $p.RemainingProcesses -eq 0)
    $childText=[IO.File]::ReadAllText($prefix+'.out').Trim()
    Assert-CT 'synthetic child actually started' ($childText -match '^\d+$')
    $childId=[int]$childText
    Assert-CT 'no orphan Python child remains' ($null -eq (Get-Process -Id $childId -ErrorAction SilentlyContinue))
    Assert-CT 'termination method recorded' ($p.TerminationMethod -eq 'FORCED_JOB_TIMEOUT_NO_GRACEFUL_CLI_CHANNEL')
    Assert-CT 'new JSON checkpoint provenance saved' ((Read-ContinuationJson ($prefix+'.json')).ProcessId -eq $p.ProcessId)
    Assert-ContinuationPlan $manifest $CanonicalRoot
    Assert-ContinuationFrozen $freeze $CanonicalRoot
    Assert-CT 'source and models unchanged after synthetic processes' $true
}finally{
    Write-ContinuationJson (Join-Path $OutputDirectory 'tests.json') ([ordered]@{checks=@($checks.ToArray());executed=$checks.Count;
        failures=@($checks | Where-Object passed -eq $false).Count;actual_continuation_executed=$false;
        race_endpoints_contacted=$false;characterization_executed=$false;forecasts_executed=$false;source_policy_changed=$false})
}
Write-Host "Continuation tests: $($checks.Count) PASS. No race acquisition."
