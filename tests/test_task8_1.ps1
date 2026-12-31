param([string]$CanonicalRoot='C:\Projects\green-means-go',[Parameter(Mandatory=$true)][string]$ResultPath,[string]$CharacterizationScript)
$ErrorActionPreference='Stop'
if(-not $CharacterizationScript){$CharacterizationScript=Join-Path $CanonicalRoot 'scripts/characterize_task8_1.ps1'}
. $CharacterizationScript -CanonicalRoot $CanonicalRoot -FunctionsOnly
$checks=New-Object Collections.Generic.List[object]
function Assert-T81([string]$Name,[bool]$Condition) {
    $checks.Add([ordered]@{name=$Name;passed=$Condition})
    if(-not $Condition){throw "Task8.1 check failed: $Name"}
}
try {
    Assert-T81 'zero denominator remains null' ($null -eq (Get-T81Fraction 0 0))
    Assert-T81 'unknown numerator remains null' ($null -eq (Get-T81Fraction $null 10))
    Assert-T81 'known absence is zero' ((Get-T81Fraction 0 10) -eq 0)
    Assert-T81 'empty quantile undefined' ($null -eq (Get-T81Quantile @() .5))
    Assert-T81 'linear quartile convention' ((Get-T81Quantile @(0,1,2,3) .25) -eq .75)
    Assert-T81 'null omitted from quantile' ((Get-T81Quantile @($null,1,3) .5) -eq 2)
    Assert-T81 'coverage empty unknown' ((Get-T81Coverage @() @('x')) -ceq 'UNKNOWN')
    Assert-T81 'coverage false is known' ((Get-T81Coverage @([pscustomobject]@{x=$false}) @('x')) -ceq 'PASS')
    Assert-T81 'partial null coverage' ((Get-T81Coverage @([pscustomobject]@{x=$null},[pscustomobject]@{x=1}) @('x')) -ceq 'PARTIAL')
    Assert-T81 'missing timeline unknown' ($null -eq (Get-T81Episodes ([pscustomobject]@{}) @('4')))
    Assert-T81 'untimed timeline unknown' ($null -eq (Get-T81Episodes ([pscustomobject]@{track_status=[pscustomobject]@{rows=@([pscustomobject]@{Time=$null;Status='4'})}}) @('4')))
    $timeline=[pscustomobject]@{track_status=[pscustomobject]@{rows=@(
        [pscustomobject]@{Time=0;Status='1'},[pscustomobject]@{Time=1;Status='6'},
        [pscustomobject]@{Time=2;Status='7'},[pscustomobject]@{Time=3;Status='1'},
        [pscustomobject]@{Time=4;Status='6'})}}
    Assert-T81 'VSC ending same episode' ((Get-T81Episodes $timeline @('6','7')) -eq 2)
    Assert-T81 'known SC absence zero' ((Get-T81Episodes $timeline @('4')) -eq 0)
    $universe=@(Get-T81Universe (Read-T81Json (Join-Path $CanonicalRoot 'reports/task8_1_schedule_source_2025.json')))
    Assert-T81 'provider universe 24 unique GP rounds' ($universe.Count -eq 24 -and @($universe.session_id | Select-Object -Unique).Count -eq 24)
    Assert-T81 'Australia only development' (@($universe | Where-Object development_status -eq 'DEVELOPMENT').Count -eq 1 -and $universe[0].session_id -ceq '2025-01-R')
    $pending=Get-T81Descriptor $universe[1] $null
    Assert-T81 'unloaded source count remains null' ($null -eq $pending.source_laps -and $pending.load_status -ceq 'NOT_ATTEMPTED')
    Assert-T81 'unloaded candidate cannot enter panel' (-not $pending.panel_eligible)
    Assert-T81 'unassessed eligibility remains null not false' ($null -eq $pending.panel_eligible -and $null -eq $pending.full_season_eligible)
    $entry=[pscustomobject]@{load_status='REUSED_SNAPSHOT';failure_reason=$null;
        dataset_directory=(Join-Path $CanonicalRoot 'outputs/runs/20260927T181654726439Z/original');
        recovery_directory=(Join-Path $CanonicalRoot 'outputs/runs/task3_4_20260929T192458769773Z/original')}
    $a=Get-T81Descriptor $universe[0] $entry
    Assert-T81 'reference characterization succeeded' ($a.load_status -ceq 'REUSED_SNAPSHOT')
    Assert-T81 'reference accounting' ($a.source_laps -eq 927 -and $a.confirmed_laps -eq 858 -and $a.quarantine_laps -eq 69)
    Assert-T81 'source and confirmed drivers distinguished' ($a.source_driver_count -eq 20 -and $a.driver_count -eq 17)
    Assert-T81 'quarantine-only stints remain in source geometry' ($a.source_stint_count -eq 102 -and $a.zero_confirmed_source_stint_count -gt 0)
    Assert-T81 'confirmed keys unique' ($a.confirmed_keys_unique -eq $true)
    Assert-T81 'reference special laps retained' ($a.pit_context_count -eq 77 -and $a.sc_exposure_count -eq 271)
    Assert-T81 'reference measured VSC/red/restart absence' ($a.vsc_exposure_count -eq 0 -and $a.red_exposure_count -eq 0 -and $a.restart_lap_count -eq 0)
    Assert-T81 'reference recovery reproduced' ($a.R0_count -eq 547 -and $a.R1_count -eq 500 -and $a.R2_count -eq 453 -and $a.R3_count -eq 413)
    Assert-T81 'reference excluded from both validation layers' (-not $a.panel_eligible -and -not $a.full_season_eligible)
    $all=@($a)+@($universe | Select-Object -Skip 1 | ForEach-Object { Get-T81Descriptor $_ $null })
    $p=Select-T81Panel $all
    Assert-T81 'incomplete season has no selected panel' ($p.selection_status -ceq 'DEFERRED_UNIVERSE_AUDIT_INCOMPLETE' -and @($p.selected_session_ids).Count -eq 0)
    Assert-T81 'Australia does not set external thresholds' ($null -eq $p.thresholds.sc_exposure_fraction.q3)
    $b=[pscustomobject]@{session_id='2025-02-R';round=2;load_status='LOADED';panel_eligible=$true;
        quality_components=[pscustomobject]@{TRACK_STATUS='PASS';PIT_CONTEXT='PASS'};
        sc_exposure_count=0;vsc_exposure_count=0;red_exposure_count=0;sc_exposure_fraction=0;vsc_exposure_fraction=0;
        weather_category='NO_RAINFALL_OBSERVED';rainfall_true_fraction_known=0;compound_count=3;source_stint_count=40;pit_context_fraction=.1}
    $c=$b.PSObject.Copy();$c.session_id='2025-03-R';$c.round=3
    $panel=Select-T81Panel @($c,$b)
    Assert-T81 'deterministic round tie break' ($panel.role_assignments[0].session_id -ceq '2025-02-R')
    Assert-T81 'overlapping roles reuse representative' (@($panel.selected_session_ids).Count -eq 1)
    $reverse=Select-T81Panel @($b,$c)
    Assert-T81 'panel input ordering invariant' ((ConvertTo-Json $panel -Depth 100 -Compress) -ceq (ConvertTo-Json $reverse -Depth 100 -Compress))
    $bad=$b.PSObject.Copy();$bad.panel_eligible=$false
    Assert-T81 'integrity excluded race not selected' (@((Select-T81Panel @($bad)).selected_session_ids).Count -eq 0)
    Assert-T81 'unknown axes do not become zero strata' (@((Select-T81Panel @($pending)).selected_session_ids).Count -eq 0)
    # Fixtures have no low-control/rainfall role unless explicitly enabled.
    function New-PanelRace([int]$Round,[string]$Suffix='R') {
        [pscustomobject]@{session_id=('2025-{0:00}-{1}' -f $Round,$Suffix);round=$Round;load_status='LOADED';panel_eligible=$true;
            quality_components=[pscustomobject]@{TRACK_STATUS='PASS';PIT_CONTEXT='PASS'};
            sc_exposure_count=0;vsc_exposure_count=0;red_exposure_count=0;sc_exposure_fraction=0.0;vsc_exposure_fraction=0.0;
            weather_category='WEATHER_INSUFFICIENT';usable_rainfall_true_fraction=$null;compound_count=1;source_stint_count=1;pit_context_fraction=.5}
    }
    function Get-PanelChoice($Rows,[string]$Role){@((Select-T81Panel $Rows).role_assignments|Where-Object role -CEQ $Role)[0].session_id}
    $fillers=@(20..25|ForEach-Object {New-PanelRace $_})
    $emilia=New-PanelRace 7;$emilia.sc_exposure_count=155;$emilia.sc_exposure_fraction=155.0/1205
    $netherlands=New-PanelRace 15;$netherlands.sc_exposure_count=237;$netherlands.sc_exposure_fraction=237.0/1362
    $scRows=@($emilia,$netherlands)+$fillers
    Assert-T81 'SC regression descriptor values differ in registered direction' ($netherlands.sc_exposure_fraction -gt $emilia.sc_exposure_fraction)
    $scPanel=Select-T81Panel $scRows
    Assert-T81 'SC regression both unequal candidates eligible' (@($scPanel.memberships|Where-Object role -CEQ 'SC_UPPER_QUARTILE')[0].session_ids.Count -eq 2)
    Assert-T81 'SC descriptor maximum precedes earlier round' ((Get-PanelChoice $scRows 'SC_UPPER_QUARTILE') -ceq $netherlands.session_id)
    Assert-T81 'SC regression input permutation invariant' ((Get-PanelChoice (@($netherlands,$emilia)+$fillers) 'SC_UPPER_QUARTILE') -ceq $netherlands.session_id)
    $scTie=$netherlands.PSObject.Copy();$scTie.sc_exposure_fraction=$emilia.sc_exposure_fraction
    Assert-T81 'SC descriptor tie uses earlier round' ((Get-PanelChoice (@($scTie,$emilia)+$fillers) 'SC_UPPER_QUARTILE') -ceq $emilia.session_id)
    $sidA=$emilia.PSObject.Copy();$sidA.session_id='2025-07-A'
    $sidZ=$emilia.PSObject.Copy();$sidZ.session_id='2025-07-Z'
    Assert-T81 'SC descriptor and round tie uses session ID' ((Get-PanelChoice (@($sidZ,$sidA)+$fillers) 'SC_UPPER_QUARTILE') -ceq $sidA.session_id)
    $vEarly=New-PanelRace 6;$vEarly.vsc_exposure_count=10;$vEarly.vsc_exposure_fraction=.1
    $vLate=New-PanelRace 12;$vLate.vsc_exposure_count=50;$vLate.vsc_exposure_fraction=.5
    Assert-T81 'VSC maximum fraction precedes round' ((Get-PanelChoice (@($vEarly,$vLate)+$fillers) 'VSC_EXPOSED') -ceq $vLate.session_id)
    $rainEarly=New-PanelRace 6;$rainEarly.weather_category='MIXED_RAINFALL_OBSERVED';$rainEarly.usable_rainfall_true_fraction=.2
    $rainLate=New-PanelRace 12;$rainLate.weather_category='RAINFALL_OBSERVED';$rainLate.usable_rainfall_true_fraction=.8
    Assert-T81 'rainfall maximum usable fraction precedes round' ((Get-PanelChoice (@($rainEarly,$rainLate)+$fillers) 'RAINFALL_OBSERVED') -ceq $rainLate.session_id)
    $divEarly=New-PanelRace 4;$divEarly.compound_count=3;$divEarly.source_stint_count=100
    $divLate=New-PanelRace 10;$divLate.compound_count=4;$divLate.source_stint_count=60
    Assert-T81 'diversity compound maximum before stint maximum' ((Get-PanelChoice (@($divEarly,$divLate)+$fillers) 'COMPOUND_STINT_DIVERSITY') -ceq $divLate.session_id)
    $divLate.compound_count=3
    Assert-T81 'diversity equal compounds use larger stint count' ((Get-PanelChoice (@($divLate,$divEarly)+$fillers) 'COMPOUND_STINT_DIVERSITY') -ceq $divEarly.session_id)
    $divLate.source_stint_count=100
    Assert-T81 'diversity both descriptors tied use earlier round' ((Get-PanelChoice (@($divLate,$divEarly)+$fillers) 'COMPOUND_STINT_DIVERSITY') -ceq $divEarly.session_id)
    $pitFill=@(20..25|ForEach-Object {$r=New-PanelRace $_;$r.pit_context_fraction=.01;$r.compound_count=2;$r.source_stint_count=2;$r})
    $pitEarly=New-PanelRace 4;$pitEarly.pit_context_fraction=.1
    $pitLate=New-PanelRace 10;$pitLate.pit_context_fraction=.2
    Assert-T81 'pit upper maximum precedes round' ((Get-PanelChoice (@($pitEarly,$pitLate)+$pitFill) 'PIT_UPPER_QUARTILE') -ceq $pitLate.session_id)
    $pitEarly.pit_context_fraction=.1;$pitLate.pit_context_fraction=.02
    $lowerFill=@($fillers|ForEach-Object {$r=$_.PSObject.Copy();$r.compound_count=2;$r.source_stint_count=2;$r})
    Assert-T81 'pit lower minimum precedes round' ((Get-PanelChoice (@($pitEarly,$pitLate)+$lowerFill) 'PIT_LOWER_QUARTILE') -ceq $pitLate.session_id)
    $lowEarly=New-PanelRace 3;$lowEarly.weather_category='NO_RAINFALL_OBSERVED';$lowEarly.compound_count=3;$lowEarly.source_stint_count=60
    $lowLate=New-PanelRace 8;$lowLate.weather_category='NO_RAINFALL_OBSERVED';$lowLate.compound_count=4;$lowLate.source_stint_count=100
    $reusePanel=Select-T81Panel (@($lowLate,$lowEarly)+$fillers)
    Assert-T81 'low-control no-rainfall uses earliest round' (@($reusePanel.role_assignments|Where-Object role -CEQ 'LOW_CONTROL_NO_RAINFALL')[0].session_id -ceq $lowEarly.session_id)
    Assert-T81 'reuse qualifying selected race precedes descriptor extremity' (@($reusePanel.role_assignments|Where-Object role -CEQ 'COMPOUND_STINT_DIVERSITY')[0].session_id -ceq $lowEarly.session_id)
    $nonqualifying=New-PanelRace 2;$nonqualifying.weather_category='NO_RAINFALL_OBSERVED'
    Assert-T81 'reuse requires role qualification' ((Get-PanelChoice (@($nonqualifying,$emilia,$netherlands)+$fillers) 'SC_UPPER_QUARTILE') -ceq $netherlands.session_id)
    $reuseA=$emilia.PSObject.Copy();$reuseA.vsc_exposure_count=5;$reuseA.vsc_exposure_fraction=.05
    $reuseB=$netherlands.PSObject.Copy();$reuseB.weather_category='MIXED_RAINFALL_OBSERVED';$reuseB.usable_rainfall_true_fraction=.1
    $reuseC=$rainLate.PSObject.Copy();$reuseC.vsc_exposure_count=80;$reuseC.vsc_exposure_fraction=.8
    $multipleReuse=Select-T81Panel (@($reuseA,$reuseB,$reuseC)+$fillers)
    Assert-T81 'multiple selected qualifiers reuse earliest selected round' (@($multipleReuse.role_assignments|Where-Object role -CEQ 'RAINFALL_OBSERVED')[0].session_id -ceq $reuseC.session_id)
    $partial=$netherlands.PSObject.Copy();$partial.quality_components=[pscustomobject]@{TRACK_STATUS='PARTIAL';PIT_CONTEXT='PASS'}
    Assert-T81 'SC extremity cannot bypass context eligibility' ((Get-PanelChoice (@($emilia,$partial)+$fillers) 'SC_UPPER_QUARTILE') -ceq $emilia.session_id)
} finally {
    Write-T81Json $ResultPath ([ordered]@{checks=@($checks.ToArray());executed_checks=$checks.Count;
        failures=@($checks | Where-Object passed -eq $false).Count;python_executed=$false;forecast_models_executed=$false})
}
Write-Output "Task8.1 characterization tests: $($checks.Count) PASS."
