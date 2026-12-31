param([string]$CanonicalRoot='C:\Projects\green-means-go')
$ErrorActionPreference='Stop'
# Owner-executed acquisition only: accepted observation/recovery modules, no forecasts.
. (Join-Path $PSScriptRoot 'characterize_task8_1.ps1') -CanonicalRoot $CanonicalRoot -FunctionsOnly
function Invoke-T81Python([string[]]$Arguments,[string]$LogPath) {
    # Windows PowerShell may wrap ordinary native stderr as nonterminating errors.
    # The process exit code, rather than FastF1's stderr logging, decides success.
    $ErrorActionPreference='Continue'
    & $script:python @Arguments 1> ($LogPath+'.stdout.log') 2> ($LogPath+'.stderr.log')
    $ErrorActionPreference='Stop'
    if($LASTEXITCODE -ne 0){throw "Python command failed ($LASTEXITCODE); see $LogPath"}
}
$python=Join-Path $CanonicalRoot '.venv/Scripts/python.exe'
if(-not (Test-Path -LiteralPath $python)){throw 'Project-local Python is unavailable'}
$schedule=Join-Path $CanonicalRoot 'reports/task8_1_schedule_source_2025.json'
$freeze=Read-T81Json (Join-Path $CanonicalRoot 'reports/task8_1_launcher_fix/model_freeze.json')
foreach($p in $freeze.files.PSObject.Properties){
    if((Get-T81Hash (Join-Path $CanonicalRoot $p.Name)) -cne $p.Value){throw "Frozen artifact changed: $($p.Name)"}
}
if((Get-T81Hash $schedule) -cne $freeze.schedule_sha256){throw 'Frozen schedule changed'}
$universe=@(Get-T81Universe (Read-T81Json $schedule))
$id='task8_1_'+[DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffffffZ')
$logs=Join-Path $CanonicalRoot "reports/runs/$id"; $data=Join-Path $CanonicalRoot "outputs/runs/$id"
New-Item -ItemType Directory -Path $logs | Out-Null
New-Item -ItemType Directory -Path $data | Out-Null
$status=[ordered]@{run_id=$id;task8_1_status='INCOMPLETE';task8_2_status='NOT_STARTED';forecast_models_run=$false;steps=[ordered]@{}}
$entries=@();$errors=@();$rebuilds=@()
Push-Location $CanonicalRoot
try {
    Invoke-T81Python @('-B','-c',"import fastf1; assert fastf1.__version__ == '3.8.3'; print(fastf1.__version__)") (Join-Path $logs 'fastf1_version')
    Invoke-T81Python @('-B','-m','unittest','discover','-s','tests','-v') (Join-Path $logs 'regression_tests')
    $status.steps.regression_tests='EXECUTED_PASS_SEE_LOG_FOR_COUNT'
    foreach($race in $universe){
        $sid=$race.session_id
        $entry=[ordered]@{session_id=$sid;load_status='NOT_ATTEMPTED';failure_reason=$null;dataset_directory=$null;recovery_directory=$null}
        try {
            if($race.development_status -ceq 'DEVELOPMENT'){
                $entry.dataset_directory=Join-Path $CanonicalRoot 'outputs/runs/20260927T181654726439Z/original'
                $entry.recovery_directory=Join-Path $CanonicalRoot 'outputs/runs/task3_4_20260929T192458769773Z/original'
                $entry.load_status='REUSED_SNAPSHOT'
            }else{
                $sessionDir=Join-Path $data $sid
                New-Item -ItemType Directory -Path $sessionDir | Out-Null
                $original=Join-Path $sessionDir 'original'; $rebuilt=Join-Path $sessionDir 'rebuilt'
                Invoke-T81Python @('-B','-m','green_means_go','--year','2025','--round',([string]$race.round),'--session','R','--cache',(Join-Path $CanonicalRoot '.cache/fastf1'),'--output',$original) (Join-Path $logs "$sid-load")
                $entry.dataset_directory=$original
                Invoke-T81Python @('-B','-m','green_means_go','--snapshot',(Join-Path $original 'source_snapshot.json'),'--output',$rebuilt) (Join-Path $logs "$sid-rebuild")
                foreach($f in @('source_snapshot.json','completed_laps.json','unconfirmed_laps.json','validation.json','completed_laps.csv')){
                    $a=Join-Path $original $f;$b=Join-Path $rebuilt $f
                    # Empty builds do not create CSV. Absence is explicit and not a success.
                    if(-not (Test-Path -LiteralPath $a) -or -not (Test-Path -LiteralPath $b)){throw "Observation output unavailable: $f"}
                    $ha=Get-T81Hash $a;$hb=Get-T81Hash $b
                    $rebuilds += [ordered]@{session_id=$sid;file=$f;original_sha256=$ha;rebuilt_sha256=$hb;match=($ha -ceq $hb)}
                    if($ha -cne $hb){throw "Observation rebuild differs: $f"}
                }
                $recovery=Join-Path $sessionDir 'recovery'
                Invoke-T81Python @('-B','-m','green_means_go.recovery','--completed',(Join-Path $original 'completed_laps.json'),'--snapshot',(Join-Path $original 'source_snapshot.json'),'--output',$recovery,'--all-definitions') (Join-Path $logs "$sid-recovery")
                $entry.recovery_directory=$recovery
                $entry.load_status='LOADED'
            }
        }catch{
            $available=$entry.dataset_directory -and (Test-Path -LiteralPath (Join-Path $entry.dataset_directory 'validation.json'))
            $entry.load_status=$(if($available){'PARTIAL'}else{'LOAD_OR_BUILD_FAILED'});$entry.failure_reason=$_.Exception.Message
            $errors += [ordered]@{session_id=$sid;reason=$entry.failure_reason}
        }
        $entries += [pscustomobject]$entry
        Write-T81Json (Join-Path $logs 'inputs.json') $entries
    }
    $originalTable=Join-Path $data 'characterization_original';$rebuiltTable=Join-Path $data 'characterization_rebuilt'
    & (Join-Path $PSScriptRoot 'characterize_task8_1.ps1') -CanonicalRoot $CanonicalRoot -SchedulePath $schedule -InputManifest (Join-Path $logs 'inputs.json') -OutputDirectory $originalTable
    & (Join-Path $PSScriptRoot 'characterize_task8_1.ps1') -CanonicalRoot $CanonicalRoot -SchedulePath $schedule -InputManifest (Join-Path $logs 'inputs.json') -OutputDirectory $rebuiltTable
    foreach($f in @('validation_universe_2025.json','race_characterization_2025.json','race_characterization_2025.csv','validation_panel_2025.json','blindness_manifest.json')){
        $ha=Get-T81Hash (Join-Path $originalTable $f);$hb=Get-T81Hash (Join-Path $rebuiltTable $f)
        $rebuilds += [ordered]@{session_id='ALL';file=$f;original_sha256=$ha;rebuilt_sha256=$hb;match=($ha -ceq $hb)}
        if($ha -cne $hb){throw "Characterization rebuild differs: $f"}
    }
    $status.steps.characterization='EXECUTED_DETERMINISTIC_REVIEW_REQUIRED'
    $status.task8_1_status='AWAITING_STATISTICAL_REVIEW'
}catch{
    $status.failure_reason=$_.Exception.Message
}finally{
    Pop-Location
    $status.session_failures=$errors
    $status.reproducibility=$rebuilds
    $status.dataset_directory=$data
    foreach($p in $freeze.files.PSObject.Properties){
        if((Get-T81Hash (Join-Path $CanonicalRoot $p.Name)) -cne $p.Value){$status.task8_1_status='INCOMPLETE';$status.preservation_failure=$p.Name}
    }
    Write-T81Json (Join-Path $logs 'status.json') $status
}
Write-Output "Task 8.1 execution status: $($status.task8_1_status). Evidence: $logs. Task 8.2 NOT_STARTED."
if($status.task8_1_status -eq 'INCOMPLETE'){throw 'Task 8.1 execution did not pass; inspect saved status'}
