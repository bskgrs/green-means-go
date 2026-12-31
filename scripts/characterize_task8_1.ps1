param(
    [string]$CanonicalRoot = 'C:\Projects\green-means-go',
    [string]$SchedulePath,
    [string]$InputManifest,
    [string]$OutputDirectory,
    [switch]$FunctionsOnly
)
$ErrorActionPreference = 'Stop'

# This file never imports or executes forecasting or oracle functions.
function Get-T81Field($Object, [string]$Name) {
    if ($null -eq $Object) { return $null }
    if ($Object -is [Collections.IDictionary]) { return $Object[$Name] }
    $p = $Object.PSObject.Properties[$Name]
    if ($null -ne $p) { return $p.Value }
    return $null
}
function Read-T81Json([string]$Path) {
    $value = [IO.File]::ReadAllText($Path, [Text.Encoding]::UTF8) | ConvertFrom-Json
    # Normalize Windows PowerShell 5.1 versus PowerShell 7 array enumeration.
    foreach ($item in $value) { Write-Output $item }
}
function Get-T81Hash([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Write-T81Json([string]$Path, $Value) {
    $encoding = New-Object Text.UTF8Encoding($false)
    [IO.File]::WriteAllText($Path, (ConvertTo-Json -InputObject $Value -Depth 100), $encoding)
}
function Get-T81Fraction($Numerator, $Denominator) {
    if ($null -eq $Numerator -or $null -eq $Denominator -or $Denominator -eq 0) { return $null }
    return [double]$Numerator / [double]$Denominator
}
function Get-T81Quantile($Values, [double]$Probability) {
    $a = @($Values | Where-Object { $null -ne $_ } | Sort-Object)
    if (-not $a.Count) { return $null }
    $p = ($a.Count - 1) * $Probability
    $i = [int][Math]::Floor($p); $j = [int][Math]::Ceiling($p)
    return [double]$a[$i] + ($p - $i) * ([double]$a[$j] - [double]$a[$i])
}
function Get-T81Distribution($Values) {
    $a = @($Values | Where-Object { $null -ne $_ } | Sort-Object)
    return [ordered]@{n=$a.Count; min=Get-T81Quantile $a 0; q1=Get-T81Quantile $a .25;
        median=Get-T81Quantile $a .5; q3=Get-T81Quantile $a .75; max=Get-T81Quantile $a 1}
}
function Get-T81Coverage($Rows, [string[]]$Fields) {
    $n = @($Rows).Count
    if (-not $n) { return 'UNKNOWN' }
    $known = @($Rows | Where-Object {
        $r = $_; @($Fields | Where-Object { $null -eq (Get-T81Field $r $_) }).Count -eq 0
    }).Count
    if ($known -eq $n) { return 'PASS' }
    if ($known -eq 0) { return 'UNKNOWN' }
    return 'PARTIAL'
}
function Get-T81Universe($Schedule) {
    $result = @()
    foreach ($p in $Schedule.round_number.PSObject.Properties) {
        $index = $p.Name; $round = [int]$p.Value
        if ($round -le 0) { continue }
        $raceSlots = @(1..5 | Where-Object { (Get-T81Field (Get-T81Field $Schedule "session$_") $index) -ceq 'Race' })
        if ($raceSlots.Count -ne 1) { throw "Schedule does not define exactly one GP Race for round $round" }
        $name = Get-T81Field $Schedule.event_name $index
        $development = $round -eq 1 -and $name -ceq 'Australian Grand Prix'
        if ($round -eq 1 -and -not $development) { throw 'Development identity mismatch' }
        $result += [pscustomobject][ordered]@{season=2025;round=$round;event_name=$name;
            session_id=('2025-{0:00}-R' -f $round);session_type='R';
            development_status=$(if($development){'DEVELOPMENT'}else{'UNSEEN_VALIDATION_CANDIDATE'});
            contamination_status=$(if($development){'KNOWN_DEVELOPMENT_USE'}else{'NO_USE_FOUND_IN_REVIEWED_TASK4_7_EVIDENCE'});
            schedule_index=$index;race_session_slot=$raceSlots[0]}
    }
    $rounds = @($result.round | Select-Object -Unique)
    if ($rounds.Count -ne $result.Count -or @($result | Where-Object development_status -eq 'DEVELOPMENT').Count -ne 1) {
        throw 'Invalid schedule identities'
    }
    return @($result | Sort-Object round)
}
function Get-T81Episodes($Snapshot, [string[]]$Codes) {
    $table = Get-T81Field $Snapshot 'track_status'
    $source = @(Get-T81Field $table 'rows') | Where-Object { $null -ne $_ }
    if (-not @($source).Count) { return $null }
    $states = @()
    foreach ($g in @($source | Where-Object { $null -ne $_.Time } | Group-Object Time)) {
        $codesAtTime = @($g.Group.Status | Select-Object -Unique)
        $states += [pscustomobject]@{time=[double]$g.Group[0].Time;code=$(if($codesAtTime.Count -eq 1){[string]$codesAtTime[0]}else{$null})}
    }
    $states = @($states | Sort-Object time)
    if (-not $states.Count) { return $null }
    $count = 0; $previous = $false
    foreach ($s in $states) {
        $active = $s.code -cin $Codes
        if ($active -and -not $previous) { $count++ }
        $previous = $active
    }
    # Counts are observed episodes; unknown transitions can split/hide episodes.
    return $count
}
function Get-T81Descriptor($Race, $Entry) {
    $out = [ordered]@{}
    foreach ($p in $Race.PSObject.Properties) { $out[$p.Name] = $p.Value }
    $out['policy_version'] = 'multi-race-validation/1.0.0'
    $out['load_status'] = 'NOT_ATTEMPTED'; $out['failure_reason'] = $null
    $out['data_quality_status'] = 'UNKNOWN'; $out['quality_components'] = $null
    $developmentExcluded=$Race.development_status -ceq 'DEVELOPMENT'
    $out['full_season_eligible'] = $(if($developmentExcluded){$false}else{$null})
    $out['panel_eligible'] = $(if($developmentExcluded){$false}else{$null})
    $out['eligibility_reason'] = $(if($developmentExcluded){'DEVELOPMENT_EXCLUDED'}else{'UNASSESSED_DATA_NOT_LOADED'})
    foreach ($field in @('source_laps','confirmed_laps','quarantine_laps','quarantine_fraction','driver_count','source_driver_count',
        'source_stint_count','pit_in_count','pit_out_count','pit_context_count','pit_context_fraction',
        'drivers_with_pit_activity','sc_episode_count','vsc_episode_count','red_episode_count',
        'sc_exposure_count','sc_exposure_fraction','vsc_exposure_count','vsc_exposure_fraction','clear_only_laps','track_context_unknown_laps','pit_context_unknown_laps',
        'red_exposure_count','restart_lap_count','rainfall_true_laps','rainfall_false_laps','rainfall_unknown_laps',
        'rainfall_true_fraction_all_confirmed','rainfall_true_fraction_known','weather_stale_count',
        'weather_category','source_rainfall_category','usable_weather_laps','usable_rainfall_true_laps','usable_rainfall_false_laps','usable_rainfall_true_fraction','compound_count','compound_distribution',
        'compound_driver_counts','compound_stint_counts','tyre_age_known_fraction','tyre_age_distribution',
        'tyre_age_by_compound','stints_per_driver','confirmed_laps_per_source_stint','short_stint_count','zero_confirmed_source_stint_count',
        'R0_count','R1_count','R2_count','R3_count','recovery_status_counts','missingness','source_missingness',
        'source_duplicate_key_groups','confirmed_keys_unique','consistency','quality_flag_counts',
        'source_snapshot_sha256','input_file_sha256','fastf1_version','quarantine_reasons',
        'quarantine_control_exposure','new_state_flags','temperature_ranges','unknown_source_stint_records')) {
        $out[$field] = $null
    }
    if ($null -eq $Entry) { return [pscustomobject]$out }
    $out.load_status = $Entry.load_status
    $out.failure_reason = Get-T81Field $Entry 'failure_reason'
    if ($Entry.load_status -notin @('LOADED','REUSED_SNAPSHOT','PARTIAL')) {
        if($Entry.load_status -ne 'NOT_ATTEMPTED'){
            $out.data_quality_status='FAIL';$out.full_season_eligible=$false;$out.panel_eligible=$false
            $out.eligibility_reason='LOAD_OR_BUILD_FAILED'
        }
        return [pscustomobject]$out
    }
    try {
        $dir = $Entry.dataset_directory
        $snap = Read-T81Json (Join-Path $dir 'source_snapshot.json')
        $laps = @(Read-T81Json (Join-Path $dir 'completed_laps.json'))
        $quarantine = @(Read-T81Json (Join-Path $dir 'unconfirmed_laps.json'))
        $validation = Read-T81Json (Join-Path $dir 'validation.json')
        if ($snap.metadata.session_id -cne $Race.session_id -or $snap.metadata.session_type -cne 'R' -or
            $snap.metadata.season -ne 2025 -or $snap.metadata.round_number -ne $Race.round -or
            $snap.metadata.event_name -cne $Race.event_name) { throw 'Snapshot identity mismatch' }
        if ($snap.metadata.fastf1_version -cne '3.8.3' -or
            $snap.metadata.normalization_version -cne 'fastf1-snapshot/1.1.0' -or
            $validation.observation_rule_version -cne 'completed-driver-lap/1.0.0') { throw 'Frozen source/observation version mismatch' }
        $hashes = [ordered]@{}
        foreach ($file in @('source_snapshot.json','completed_laps.json','unconfirmed_laps.json','validation.json')) {
            $hashes[$file] = Get-T81Hash (Join-Path $dir $file)
        }
        $out.input_file_sha256 = $hashes; $out.source_snapshot_sha256 = $validation.source_snapshot_sha256
        $out.fastf1_version = $snap.metadata.fastf1_version
        $source = @($snap.laps.rows); $n = $laps.Count
        $out.source_laps = $source.Count; $out.confirmed_laps = $n; $out.quarantine_laps = $quarantine.Count
        $out.quarantine_fraction = Get-T81Fraction $quarantine.Count $source.Count
        $out.driver_count = @($laps.driver_number | Select-Object -Unique).Count
        $out.source_driver_count = @($source | Where-Object { $null -ne $_.DriverNumber } | ForEach-Object { [string]$_.DriverNumber } | Select-Object -Unique).Count
        $out.confirmed_keys_unique = @($laps | Group-Object session_id,driver_number,lap_number | Where-Object Count -gt 1).Count -eq 0
        $out.source_duplicate_key_groups = @($source | Where-Object { $null -ne $_.DriverNumber -and $null -ne $_.LapNumber } |
            Group-Object DriverNumber,LapNumber | Where-Object Count -gt 1).Count
        $out.missingness = $validation.missingness; $out.consistency = $validation.consistency
        $out.quality_flag_counts = $validation.quality_flag_counts
        $out.quarantine_reasons = $validation.completion_exclusion_counts
        $sourceMissing = [ordered]@{}
        foreach ($field in @('LapTime','Sector1Time','Sector2Time','Sector3Time','Compound','TyreLife','Stint','TrackStatus','PitInTime','PitOutTime')) {
            $available = $field -cin @($snap.laps.columns)
            $missing = $(if($available){@($source | Where-Object { $null -eq (Get-T81Field $_ $field) }).Count}else{$null})
            $sourceMissing[$field] = [ordered]@{column_available=$available;null_count=$missing;denominator=$source.Count;
                null_fraction=Get-T81Fraction $missing $source.Count}
        }
        $out.source_missingness = $sourceMissing
        $out.clear_only_laps=@($laps | Where-Object { $_.track_context_complete -eq $true -and
            @($_.track_status_codes).Count -eq 1 -and $_.track_status_codes[0] -ceq '1' -and $_.track_status_raw -ceq '1' }).Count
        $out.track_context_unknown_laps=@($laps | Where-Object { $_.track_context_complete -ne $true }).Count
        if($out.track_context_unknown_laps -eq $n){$out.clear_only_laps=$null}
        $out.pit_context_unknown_laps=@($laps | Where-Object { $null -eq $_.is_inlap -or $null -eq $_.is_outlap }).Count
        $out.pit_in_count = @($laps | Where-Object is_inlap -eq $true).Count
        $out.pit_out_count = @($laps | Where-Object is_outlap -eq $true).Count
        if (-not @($laps | Where-Object { $null -ne $_.is_inlap }).Count) { $out.pit_in_count=$null }
        if (-not @($laps | Where-Object { $null -ne $_.is_outlap }).Count) { $out.pit_out_count=$null }
        $pit = @($laps | Where-Object { $_.is_inlap -eq $true -or $_.is_outlap -eq $true })
        $out.pit_context_count = $pit.Count; $out.pit_context_fraction = Get-T81Fraction $pit.Count $n
        $out.drivers_with_pit_activity = @($pit.driver_number | Select-Object -Unique).Count
        if (-not @($laps | Where-Object { $null -ne $_.is_inlap -and $null -ne $_.is_outlap }).Count -and -not $pit.Count) {
            $out.pit_context_count=$null; $out.pit_context_fraction=$null; $out.drivers_with_pit_activity=$null
        }
        foreach ($kind in @('sc','vsc','red')) {
            $fields = $(if($kind -eq 'vsc'){@('vsc_overlap_s','vsc_ending_overlap_s')}elseif($kind -eq 'red'){@('red_flag_overlap_s')}else{@('sc_overlap_s')})
            $known = @($laps | Where-Object { $r=$_; @($fields | Where-Object { $null -eq (Get-T81Field $r $_) }).Count -eq 0 })
            $exposed = @($known | Where-Object { $r=$_; @($fields | Where-Object { (Get-T81Field $r $_) -gt 0 }).Count -gt 0 }).Count
            $out["${kind}_exposure_count"] = $(if($known.Count){$exposed}else{$null})
            if ($kind -ne 'red') { $out["${kind}_exposure_fraction"] = Get-T81Fraction $out["${kind}_exposure_count"] $n }
            $codes = $(if($kind -eq 'sc'){@('4')}elseif($kind -eq 'vsc'){@('6','7')}else{@('5')})
            $out["${kind}_episode_count"] = Get-T81Episodes $snap $codes
        }
        $restartKnown = @($laps | Where-Object { $null -ne $_.is_restart_lap })
        $out.restart_lap_count = $(if($restartKnown.Count){@($restartKnown | Where-Object is_restart_lap -eq $true).Count}else{$null})
        $qcontrol = [ordered]@{}
        foreach ($kind in @('sc','vsc','red_flag')) {
            $fields = $(if($kind -eq 'vsc'){@('vsc_overlap_s','vsc_ending_overlap_s')}else{@("${kind}_overlap_s")})
            $qcontrol[$kind] = [ordered]@{
                positive_overlap=@($quarantine | Where-Object { $r=$_; @($fields | Where-Object { (Get-T81Field $r $_) -gt 0 }).Count -gt 0 }).Count;
                unknown_overlap=@($quarantine | Where-Object { $r=$_; @($fields | Where-Object { $null -eq (Get-T81Field $r $_) }).Count -gt 0 }).Count}
        }
        $out.quarantine_control_exposure = $qcontrol
        $out.rainfall_true_laps = @($laps | Where-Object { $_.rainfall_observed -ceq $true }).Count
        $out.rainfall_false_laps = @($laps | Where-Object { $_.rainfall_observed -ceq $false }).Count
        $out.rainfall_unknown_laps = $n - $out.rainfall_true_laps - $out.rainfall_false_laps
        $out.rainfall_true_fraction_all_confirmed = Get-T81Fraction $out.rainfall_true_laps $n
        $out.rainfall_true_fraction_known = Get-T81Fraction $out.rainfall_true_laps ($n - $out.rainfall_unknown_laps)
        if($out.rainfall_unknown_laps -eq $n){$out.rainfall_true_fraction_all_confirmed=$null}
        $out.weather_stale_count = @($laps | Where-Object { 'weather_sample_stale' -cin $_.quality_flags }).Count
        $usable = @($laps | Where-Object { $null -ne $_.rainfall_observed -and $null -ne $_.weather_sample_session_s -and
            'weather_sample_stale' -cnotin $_.quality_flags -and 'weather_unavailable' -cnotin $_.quality_flags })
        $rainTrueCount = @($usable | Where-Object rainfall_observed -eq $true).Count
        $rainFalseCount = @($usable | Where-Object rainfall_observed -eq $false).Count
        $out.usable_weather_laps=$usable.Count; $out.usable_rainfall_true_laps=$rainTrueCount; $out.usable_rainfall_false_laps=$rainFalseCount
        $out.usable_rainfall_true_fraction=Get-T81Fraction $rainTrueCount $usable.Count
        $out.weather_category = $(if(-not $usable.Count){'WEATHER_INSUFFICIENT'}elseif($rainTrueCount -and $rainFalseCount){'MIXED_RAINFALL_OBSERVED'}elseif($rainTrueCount){'RAINFALL_OBSERVED'}else{'NO_RAINFALL_OBSERVED'})
        $weather = @(Get-T81Field (Get-T81Field $snap 'weather_data') 'rows') | Where-Object { $null -ne $_ }
        $wt = @($weather | Where-Object { $null -ne $_.Time -and $_.Rainfall -ceq $true }).Count
        $wf = @($weather | Where-Object { $null -ne $_.Time -and $_.Rainfall -ceq $false }).Count
        $out.source_rainfall_category = $(if($wt -and $wf){'MIXED_RAINFALL_OBSERVED'}elseif($wt){'RAINFALL_OBSERVED'}elseif($wf){'NO_RAINFALL_OBSERVED'}else{'WEATHER_INSUFFICIENT'})
        $temperatures = [ordered]@{}
        foreach ($field in @('air_temp_c','track_temp_c')) { $temperatures[$field] = Get-T81Distribution @($usable | ForEach-Object { Get-T81Field $_ $field }) }
        $out.temperature_ranges = $temperatures
        $compounds = [ordered]@{}; $driversByCompound = [ordered]@{}; $stintsByCompound = [ordered]@{}; $agesByCompound = [ordered]@{}
        foreach ($group in @($laps | Group-Object { if($null -eq $_.compound){'<NULL>'}else{$_.compound} } | Sort-Object Name)) {
            $compounds[$group.Name] = $group.Count
            $driversByCompound[$group.Name] = @($group.Group.driver_number | Select-Object -Unique).Count
            $stintsByCompound[$group.Name] = @($group.Group | Where-Object { $null -ne $_.stint_number } | Group-Object driver_number,stint_number).Count
            $ages = @($group.Group | Where-Object { $null -ne $_.tyre_life_laps } | ForEach-Object tyre_life_laps)
            $agesByCompound[$group.Name] = [ordered]@{distribution=Get-T81Distribution $ages;distinct_age_values=@($ages | Select-Object -Unique).Count}
        }
        $out.compound_distribution=$compounds; $out.compound_driver_counts=$driversByCompound; $out.compound_stint_counts=$stintsByCompound
        $out.compound_count=@($compounds.Keys | Where-Object { $_ -ne '<NULL>' }).Count
        if($out.compound_count -eq 0){$out.compound_count=$null}
        $out.tyre_age_by_compound=$agesByCompound; $out.tyre_age_distribution=Get-T81Distribution @($laps | ForEach-Object tyre_life_laps)
        $out.tyre_age_known_fraction=Get-T81Fraction @($laps | Where-Object { $null -ne $_.tyre_life_laps }).Count $n
        $all = @($laps) + @($quarantine)
        $sourceStints = @($all | Where-Object { $null -ne $_.driver_number -and $null -ne $_.stint_number } | Group-Object driver_number,stint_number)
        $out.unknown_source_stint_records = $all.Count - @($sourceStints.Group).Count
        $out.source_stint_count=$sourceStints.Count
        if(-not $sourceStints.Count){$out.source_stint_count=$null}
        $lengths=@($sourceStints | ForEach-Object { @($_.Group | Where-Object completion_status -eq 'confirmed').Count })
        $out.confirmed_laps_per_source_stint=Get-T81Distribution $lengths
        $out.short_stint_count=@($lengths | Where-Object { $_ -lt 2 }).Count
        $out.zero_confirmed_source_stint_count=@($lengths | Where-Object { $_ -eq 0 }).Count
        if(-not $sourceStints.Count){$out.short_stint_count=$null}
        if(-not $sourceStints.Count){$out.zero_confirmed_source_stint_count=$null}
        $perDriver=@($sourceStints | ForEach-Object { $_.Group[0].driver_number } | Group-Object | ForEach-Object Count)
        $out.stints_per_driver=Get-T81Distribution $perDriver
        $checks = @($validation.checks.PSObject.Properties | Where-Object { $_.Value -ne $true })
        $structural = -not $checks.Count -and $n -gt 0 -and $out.confirmed_keys_unique -and $all.Count -eq $source.Count -and
            @($laps | Where-Object { $_.completion_status -cne 'confirmed' -or $_.source_generated -cne $false -or $null -eq $_.lap_time_s -or $_.lap_time_s -le 0 }).Count -eq 0
        $components=[ordered]@{OBSERVATION_BUILD=$(if($structural){'PASS'}else{'FAIL'});
            DUPLICATE_INTEGRITY=$(if($out.confirmed_keys_unique){'PASS'}else{'FAIL'});
            COMPLETION=$(if($all.Count -ne $source.Count){'FAIL'}elseif($quarantine.Count){'PARTIAL'}else{'PASS'});
            TRACK_STATUS=Get-T81Coverage $laps @('sc_overlap_s','vsc_overlap_s','vsc_ending_overlap_s','red_flag_overlap_s');
            WEATHER=$(if(-not $usable.Count){'UNKNOWN'}elseif($usable.Count -eq $n){'PASS'}else{'PARTIAL'});
            TYRE_CONTEXT=Get-T81Coverage $laps @('compound','tyre_life_laps','stint_number');
            PIT_CONTEXT=Get-T81Coverage $laps @('is_inlap','is_outlap')}
        $out.quality_components=$components
        $out.data_quality_status=$(if(-not $structural){'FAIL'}elseif(@($components.Values | Where-Object { $_ -ne 'PASS' }).Count){'PARTIAL'}else{'PASS'})
        $out.full_season_eligible=$structural -and $Race.development_status -ceq 'UNSEEN_VALIDATION_CANDIDATE'
        $out.panel_eligible=$out.full_season_eligible
        $out.eligibility_reason=$(if(-not $structural){'STRUCTURAL_INTEGRITY_FAILED'}elseif($Race.development_status -eq 'DEVELOPMENT'){'DEVELOPMENT_EXCLUDED'}else{'STRUCTURAL_INTEGRITY_PASS_CONTEXT_MISSINGNESS_RETAINED'})
        $recoveryDir=Get-T81Field $Entry 'recovery_directory'
        if($recoveryDir -and (Test-Path -LiteralPath (Join-Path $recoveryDir 'validation.json'))) {
            $rv=Read-T81Json (Join-Path $recoveryDir 'validation.json')
            if($rv.recovery_policy_version -cne 'recovery-sensitivity/1.0.0' -or
                @($rv.checks.PSObject.Properties | Where-Object { $_.Value -ne $true }).Count) { throw 'Recovery contract/integrity failure' }
            $rm=Read-T81Json (Join-Path $recoveryDir 'manifest.json')
            if($rm.input_file_sha256.completed -cne $hashes['completed_laps.json'] -or
                $rm.input_file_sha256.snapshot -cne $hashes['source_snapshot.json']) { throw 'Recovery input hash mismatch' }
            $rc=[ordered]@{}
            foreach($r in @('R0','R1','R2','R3')) {
                $d=Get-T81Field $rv.definitions $r
                if($d.total -ne $n) { throw 'Recovery denominator mismatch' }
                $out["${r}_count"]=$d.counts.eligible; $rc[$r]=$d.counts
            }
            $out.recovery_status_counts=$rc
            $hashes['recovery_validation.json']=Get-T81Hash (Join-Path $recoveryDir 'validation.json')
            $hashes['recovery_manifest.json']=Get-T81Hash (Join-Path $recoveryDir 'manifest.json')
        }
        $out.new_state_flags=@(@('vsc_exposure_count','red_exposure_count','restart_lap_count') | Where-Object { $null -ne $out[$_] -and $out[$_] -gt 0 })
    } catch {
        $out.load_status='CHARACTERIZATION_FAILED'; $out.failure_reason=$_.Exception.Message
        $out.data_quality_status='FAIL'; $out.full_season_eligible=$false; $out.panel_eligible=$false
        $out.eligibility_reason='CHARACTERIZATION_OR_CONTRACT_FAILURE'
    }
    return [pscustomobject]$out
}
function Select-T81Panel($Rows) {
    $eligible=@($Rows | Where-Object panel_eligible -eq $true)
    $thresholds=[ordered]@{}
    foreach($field in @('sc_exposure_fraction','compound_count','source_stint_count','pit_context_fraction')) {
        $axisRows=@($eligible | Where-Object {
            if($field -eq 'sc_exposure_fraction'){$_.quality_components.TRACK_STATUS -eq 'PASS'}
            elseif($field -eq 'pit_context_fraction'){$_.quality_components.PIT_CONTEXT -eq 'PASS'}
            else{$true}
        })
        $v=@($axisRows | ForEach-Object { Get-T81Field $_ $field } | Where-Object { $null -ne $_ })
        $thresholds[$field]=[ordered]@{known_races=$v.Count;q1=Get-T81Quantile $v .25;q3=Get-T81Quantile $v .75}
    }
    $roles=@('LOW_CONTROL_NO_RAINFALL','SC_UPPER_QUARTILE','VSC_EXPOSED','RAINFALL_OBSERVED',
        'COMPOUND_STINT_DIVERSITY','PIT_UPPER_QUARTILE','PIT_LOWER_QUARTILE')
    $panel=@(); $assignments=@(); $allMemberships=@()
    foreach($role in $roles) {
        $pool=@($eligible | Where-Object {
            $r=$_
            switch($role) {
                'LOW_CONTROL_NO_RAINFALL' { $r.quality_components.TRACK_STATUS -eq 'PASS' -and $r.sc_exposure_count -eq 0 -and $r.vsc_exposure_count -eq 0 -and $r.red_exposure_count -eq 0 -and $r.weather_category -eq 'NO_RAINFALL_OBSERVED' }
                'SC_UPPER_QUARTILE' { $r.quality_components.TRACK_STATUS -eq 'PASS' -and $null -ne $r.sc_exposure_fraction -and $r.sc_exposure_fraction -gt 0 -and $r.sc_exposure_fraction -ge $thresholds.sc_exposure_fraction.q3 }
                'VSC_EXPOSED' { $r.quality_components.TRACK_STATUS -eq 'PASS' -and $null -ne $r.vsc_exposure_count -and $r.vsc_exposure_count -gt 0 }
                'RAINFALL_OBSERVED' { $r.weather_category -in @('RAINFALL_OBSERVED','MIXED_RAINFALL_OBSERVED') }
                'COMPOUND_STINT_DIVERSITY' { $null -ne $r.compound_count -and $null -ne $r.source_stint_count -and
                    $r.compound_count -ge $thresholds.compound_count.q3 -and $r.source_stint_count -ge $thresholds.source_stint_count.q3 }
                'PIT_UPPER_QUARTILE' { $r.quality_components.PIT_CONTEXT -eq 'PASS' -and $null -ne $r.pit_context_fraction -and $r.pit_context_fraction -ge $thresholds.pit_context_fraction.q3 }
                'PIT_LOWER_QUARTILE' { $r.quality_components.PIT_CONTEXT -eq 'PASS' -and $null -ne $r.pit_context_fraction -and $r.pit_context_fraction -le $thresholds.pit_context_fraction.q1 }
            }
        })
        $allMemberships += [ordered]@{role=$role;session_ids=@($pool | Sort-Object round | ForEach-Object session_id)}
        # Reuse an already selected race when it covers this role; no forced panel size.
        $overlap=@($pool | Where-Object { $_.session_id -cin @($panel.session_id) } | Sort-Object round,session_id)
        if($overlap.Count){$chosen=$overlap[0]}elseif($pool.Count){
            $chosen=@($pool | Sort-Object @{Expression={ $currentRace=$_; if($role -eq 'PIT_LOWER_QUARTILE'){$currentRace.pit_context_fraction}else{0} };Ascending=$true},
                @{Expression={ $currentRace=$_; switch($role){'SC_UPPER_QUARTILE'{$currentRace.sc_exposure_fraction};'VSC_EXPOSED'{$currentRace.vsc_exposure_fraction};'RAINFALL_OBSERVED'{$currentRace.usable_rainfall_true_fraction};'COMPOUND_STINT_DIVERSITY'{$currentRace.compound_count};'PIT_UPPER_QUARTILE'{$currentRace.pit_context_fraction};default{0}}};Descending=$true},
                @{Expression={ $currentRace=$_; if($role -eq 'COMPOUND_STINT_DIVERSITY'){$currentRace.source_stint_count}else{0} };Descending=$true},round,session_id)[0]
            $panel += $chosen
        }else{$chosen=$null}
        $assignments += [ordered]@{role=$role;session_id=$(if($chosen){$chosen.session_id}else{$null});status=$(if($chosen){'REPRESENTED'}else{'UNREPRESENTED'})}
    }
    $complete=@($Rows | Where-Object { $_.load_status -eq 'NOT_ATTEMPTED' }).Count -eq 0
    return [ordered]@{policy_version='multi-race-validation/1.0.0';selection_status=$(if($complete){'DESCRIPTOR_SELECTION_AWAITING_STATISTICAL_REVIEW'}else{'DEFERRED_UNIVERSE_AUDIT_INCOMPLETE'});
        thresholds=$thresholds;memberships=$allMemberships;role_assignments=$assignments;
        selected_session_ids=$(if($complete){@($panel | Sort-Object round | ForEach-Object session_id)}else{@()});
        provisional_session_ids=@($panel | Sort-Object round | ForEach-Object session_id);
        full_season_status=$(if($complete){'AVAILABILITY_AUDIT_AWAITING_REVIEW'}else{'DEFERRED_UNIVERSE_AUDIT_INCOMPLETE'});
        full_season_session_ids=@($eligible | Sort-Object round | ForEach-Object session_id);
        maximum_panel_size=7;forced_minimum_size=$false}
}
if($FunctionsOnly){return}
if(-not $OutputDirectory){throw 'A new OutputDirectory is required'}
if(Test-Path -LiteralPath $OutputDirectory){throw 'Output directory exists'}
if(-not $SchedulePath){$SchedulePath=Join-Path $CanonicalRoot 'reports/task8_1_schedule_source_2025.json'}
$universe=@(Get-T81Universe (Read-T81Json $SchedulePath))
$entries=@(); if($InputManifest){$entries=@(Read-T81Json $InputManifest)}
if(@($entries | Group-Object session_id | Where-Object Count -gt 1).Count){throw 'Duplicate input-manifest session'}
if(@($entries | Where-Object { $_.session_id -cnotin @($universe.session_id) }).Count){throw 'Unexpected input-manifest session'}
$rows=@(foreach($race in $universe){$entry=@($entries | Where-Object session_id -CEQ $race.session_id); Get-T81Descriptor $race $(if($entry.Count){$entry[0]}else{$null})})
$panel=Select-T81Panel $rows
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
Write-T81Json (Join-Path $OutputDirectory 'validation_universe_2025.json') $universe
Write-T81Json (Join-Path $OutputDirectory 'race_characterization_2025.json') $rows
Write-T81Json (Join-Path $OutputDirectory 'validation_panel_2025.json') $panel
$csv=@(foreach($row in $rows){$flat=[ordered]@{};foreach($p in $row.PSObject.Properties){$v=$p.Value;if($null -ne $v -and ($v -is [Collections.IDictionary] -or $v -is [array] -or $v -is [pscustomobject])){$v=ConvertTo-Json -InputObject $v -Depth 100 -Compress};$flat[$p.Name]=$v};[pscustomobject]$flat})
$csv | Export-Csv -LiteralPath (Join-Path $OutputDirectory 'race_characterization_2025.csv') -NoTypeInformation -Encoding UTF8
$manifest=[ordered]@{policy_version='multi-race-validation/1.0.0';schedule_sha256=Get-T81Hash $SchedulePath;
    powershell_version=$PSVersionTable.PSVersion.ToString();
    input_manifest_sha256=$(if($InputManifest){Get-T81Hash $InputManifest}else{$null});
    characterization_script_sha256=Get-T81Hash $PSCommandPath;
    candidate_forecast_functions_executed=$false;candidate_forecast_metrics_generated=$false;
    oracle_executed=$false;cross_season_holdout_inspected=$false;task8_2_status='NOT_STARTED';
    scripts_executed=@('scripts/characterize_task8_1.ps1');
    descriptor_table='race_characterization_2025.json';panel_selection_status=$panel.selection_status;
    selected_panel=$panel.selected_session_ids;input_provenance=@($rows | Select-Object session_id,input_file_sha256,load_status)}
Write-T81Json (Join-Path $OutputDirectory 'blindness_manifest.json') $manifest
Write-Output "Characterized $($rows.Count) schedule races. Selection: $($panel.selection_status). Manual review required."
