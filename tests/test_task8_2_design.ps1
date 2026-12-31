param([Parameter(Mandatory=$true)][string]$OutputDirectory,[string]$DesignDirectory)
$ErrorActionPreference='Stop'
if(-not $DesignDirectory){$DesignDirectory=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../reports/task8_2_design'))}
if(Test-Path -LiteralPath $OutputDirectory){throw 'Test output already exists'}
New-Item -ItemType Directory -Path $OutputDirectory|Out-Null
. (Join-Path $DesignDirectory 'evaluation_contract_core.ps1')
. 'C:\Projects\green-means-go\reports\task7_shrinkage\loss_core.ps1'
$checks=New-Object Collections.Generic.List[object]
function Check([string]$Name,[bool]$Pass){$checks.Add([ordered]@{name=$Name;passed=$Pass});if(-not $Pass){throw $Name}}
function Reject([string]$Name,[scriptblock]$Action){$rejected=$false;try{& $Action|Out-Null}catch{$rejected=$true};Check $Name $rejected}
function New-Row([string]$Session,[int]$Lap,[string]$Model,[double]$Prediction){[pscustomobject]@{scope='SYNTHETIC';session_id=$Session;driver_number='1';origin_lap=$Lap;target_lap=$Lap+1;R='R0';model=$Model;prediction=$Prediction;target=100.;origin_eligible=$true;forecastable=$true;issued=$true;target_status='CONFIRMED';scenario_status='SUPPORTED';pipeline_status='SUCCESS';support_status='UNSUPPORTED'}}
try{
 $ids=@(2..24|ForEach-Object {'2025-{0:00}-R' -f $_});$panel=@('2025-02-R','2025-06-R','2025-12-R','2025-15-R')
 Assert-DesignUniverse $ids $panel;Check 'frozen 23-race universe and four-race panel accepted' $true
 Reject 'Australia excluded from external universe' {Assert-DesignUniverse (@('2025-01-R')+$ids[1..22]) $panel}
 Reject 'duplicate/missing external race rejected' {Assert-DesignUniverse (@($ids[0])+$ids[0..21]) $panel}
 Reject 'panel change rejected' {Assert-DesignUniverse $ids @('2025-02-R','2025-06-R','2025-07-R','2025-15-R')}
 $external=New-Row '2025-02-R' 1 'B0' 101
 Reject 'synthetic harness cannot evaluate external race' {Get-DesignPairedRows @($external) 'B1' 'R0'}
 $a=New-Row 'SYNTHETIC-A' 1 'B0' 101;$b=New-Row 'SYNTHETIC-A' 1 'B1' 100
 $pair=@(Get-DesignPairedRows @($a,$b) 'B1' 'R0')
 Check 'B0 paired reference and candidate absolute-error delta' ($pair.Count -eq 1 -and $pair[0].reference -ceq 'B0' -and $pair[0].delta -eq -1)
 Check 'signed-error alias preserves canonical opposite sign' ($pair[0].baseline_error_forecast_minus_target -eq 1 -and $pair[0].baseline_error_target_minus_forecast -eq -1)
 $unmatched=New-Row 'SYNTHETIC-A' 2 'B1' 95
 Check 'unmatched observation excluded from paired metric' (@(Get-DesignPairedRows @($a,$b,$unmatched) 'B1' 'R0').Count -eq 1)
 $wrong=$b.PSObject.Copy();$wrong.target=99
 Reject 'paired target mismatch rejected' {Get-DesignPairedRows @($a,$wrong) 'B1' 'R0'}
 Reject 'duplicate paired model key rejected' {Get-DesignPairedRows @($a,$b,$b) 'B1' 'R0'}
 $skip=$b.PSObject.Copy();$skip.target_lap=3
 Reject 'missing n+1 cannot be skipped' {Get-DesignPairedRows @($a,$skip) 'B1' 'R0'}
 $abstain=$b.PSObject.Copy();$abstain.issued=$false;$abstain.prediction=$null;$abstain.forecastable=$false
 Check 'abstention is not zero error' (@(Get-DesignPairedRows @($a,$abstain) 'B1' 'R0').Count -eq 0)
 $missing=$b.PSObject.Copy();$missing.target_status='ABSENT';$missing.target=$null
 Check 'target-unobserved forecast not scored' (@(Get-DesignPairedRows @($a,$missing) 'B1' 'R0').Count -eq 0)
 $nonconforming=$b.PSObject.Copy();$nonconforming.scenario_status='UNSUPPORTED'
 Check 'scenario-nonconforming target not scored' (@(Get-DesignPairedRows @($a,$nonconforming) 'B1' 'R0').Count -eq 0)
 $unknown=$b.PSObject.Copy();$unknown.scenario_status='UNKNOWN'
 Check 'unknown context does not become scenario absence or conformance' (@(Get-DesignPairedRows @($a,$unknown) 'B1' 'R0').Count -eq 0 -and $unknown.scenario_status -ceq 'UNKNOWN')
 $rows=@($a,$b)
 foreach($lap in 1..3){$rows+=New-Row 'SYNTHETIC-B' $lap 'B0' 100;$rows+=New-Row 'SYNTHETIC-B' $lap 'B1' 103}
 $paired=@(Get-DesignPairedRows $rows 'B1' 'R0')
 $summary=Get-DesignSeasonSummary $paired @('SYNTHETIC-A','SYNTHETIC-B','SYNTHETIC-ZERO') 'B1' 'R0'
 Check 'MacroDelta equal race weight' ($summary.macro_delta -eq 1)
 Check 'MicroDelta equal observation weight' ($summary.micro_delta -eq 2)
 Check 'macro and micro differ for deliberately unbalanced counts' ($summary.macro_delta -ne $summary.micro_delta)
 Check 'N=0 remains NOT_ESTIMABLE/null' ($summary.race_metrics[2].paired_n -eq 0 -and $summary.race_metrics[2].status -ceq 'NOT_ESTIMABLE' -and $null -eq $summary.race_metrics[2].mean_delta)
 Check 'macro contributing race count and identities explicit' ($summary.contributing_races -eq 2 -and $summary.undefined_session_ids[0] -ceq 'SYNTHETIC-ZERO')
 $empty=Get-DesignSeasonSummary @() @('SYNTHETIC-ZERO') 'B1' 'R0'
 Check 'empty season macro/micro null, not zero' ($empty.status -ceq 'NOT_ESTIMABLE' -and $null -eq $empty.macro_delta -and $null -eq $empty.micro_delta)
 Reject 'Australia cannot enter primary synthetic metrics' {Get-DesignSeasonSummary $paired @('SYNTHETIC-A','2025-01-R') 'B1' 'R0'}
 Reject 'R definitions cannot be pooled' {Get-DesignSeasonSummary $paired @('SYNTHETIC-A','SYNTHETIC-B') 'B1' 'R1'}
 Check 'R-specific pairing does not reuse other R rows' (@(Get-DesignPairedRows $rows 'B1' 'R1').Count -eq 0)
 Check 'small N retained without invented threshold' ($summary.race_metrics[0].paired_n -eq 1 -and $summary.race_metrics[0].status -ceq 'ESTIMABLE')
 $denom=Get-DesignDenominators @($b,$abstain) 'B1' 'R0'
 Check 'denominators keep eligibility forecastability issuance and abstention separate' ($denom.eligible_origins -eq 2 -and $denom.model_forecastable -eq 1 -and $denom.issued -eq 1 -and $denom.point_abstentions -eq 1 -and $denom.scored -eq 1)
 $changedSupport=$b.PSObject.Copy();$changedSupport.support_status='UNKNOWN'
 $sameScore=@(Get-DesignPairedRows @($a,$changedSupport) 'B1' 'R0')
 Check 'support status separate from forecast accuracy' ($sameScore[0].delta -eq $pair[0].delta -and $sameScore[0].support_status -ceq 'UNKNOWN')
 Check 'literal nan compound remains unknown' ($null -eq (Get-DesignKnownCompound 'nan'))
 Check 'literal None compound remains unknown' ($null -eq (Get-DesignKnownCompound 'None'))
 Check 'null compound not imputed' ($null -eq (Get-DesignKnownCompound $null))
 Check 'valid source compound unchanged' ((Get-DesignKnownCompound 'MEDIUM') -ceq 'MEDIUM')
 $q=[pscustomobject]@{scope='SYNTHETIC';session_id='SYNTHETIC-A';driver_number='1';stint_number=2;compound='MEDIUM';episode='NONE';rainfall=$false;origin_lap=5;origin_time=500;R='R0';history_keys=@('k1','k2','k3','k4','k5')}
 $training=[pscustomobject]@{scope='SYNTHETIC';session_id='SYNTHETIC-A';driver_number='1';stint_number=2;compound='MEDIUM';episode='NONE';rainfall=$false;origin_lap=2;target_lap=3;target_end=300;R='R0';origin_key='k2';target_key='k3';key='pair2';B0_issued=$true;B2_issued=$true;realized_status='SUPPORTED';origin_eligible=$true;historical_forecast_keys=@('k1','k2');T=2.;actual_change=1.}
 $allowed=@(Select-DesignS1Training $q @($training));$fit=Get-LambdaFit $allowed
 Check 'S1 prior-pair constrained MAE lambda preserved' ($allowed.Count -eq 1 -and $fit.lambda -eq .5)
 $cold=Get-LambdaFit @();Check 'S1 cold start lambda zero' (-not $cold.identified -and $cold.lambda -eq 0)
 $flat=Get-LambdaFit @([pscustomobject]@{T=1.;actual_change=0.},[pscustomobject]@{T=1.;actual_change=1.})
 Check 'S1 MAE tie selects smallest lambda' ($flat.lambda -eq 0 -and $flat.minimizer_high -eq 1)
 foreach($case in @('current_target','future_target','other_driver','other_stint','other_session','other_R','other_episode','other_rain','outside_suffix','not_issued')){
  $x=$training.PSObject.Copy()
  switch($case){'current_target'{$x.origin_lap=5;$x.target_lap=6};'future_target'{$x.target_end=501};'other_driver'{$x.driver_number='2'};'other_stint'{$x.stint_number=3};'other_session'{$x.session_id='SYNTHETIC-B'};'other_R'{$x.R='R1'};'other_episode'{$x.episode='sc:1'};'other_rain'{$x.rainfall=$true};'outside_suffix'{$x.historical_forecast_keys=@('other')};'not_issued'{$x.B2_issued=$false}}
  Check ('S1 excludes '+$case) (@(Select-DesignS1Training $q @($x)).Count -eq 0)
 }
 $equal=$training.PSObject.Copy();$equal.target_end=500
 Check 'target completed exactly at origin admitted' (@(Select-DesignS1Training $q @($equal)).Count -eq 1)
 $qMissing=$q.PSObject.Copy();$qMissing.rainfall=$null
 Check 'Spain-style unknown origin context stays unknown' (@(Select-DesignS1Training $qMissing @($training)).Count -eq 0 -and $null -eq $qMissing.rainfall)
 $primaryRoot=Join-Path $OutputDirectory 'synthetic_primary';$oracleRoot=Join-Path $OutputDirectory 'synthetic_oracle'
 New-Item -ItemType Directory -Path $primaryRoot|Out-Null
 $primaryPath=Join-Path $primaryRoot 'primary.json';[IO.File]::WriteAllText($primaryPath,'{"scope":"SYNTHETIC","frozen":true}')
 $hash=(Get-FileHash -LiteralPath $primaryPath -Algorithm SHA256).Hash.ToLowerInvariant()
 $frozen=[pscustomobject]@{scope='SYNTHETIC';stage='PRIMARY_FROZEN';primary_validation='PASS';files=[pscustomobject]@{'primary.json'=$hash}}
 Assert-DesignOracleBarrier $frozen $primaryRoot;Check 'oracle barrier accepts verified synthetic primary freeze' $true
 $premature=$frozen.PSObject.Copy();$premature.stage='EVALUATION_STARTED'
 Reject 'oracle cannot start before primary freeze' {Assert-DesignOracleBarrier $premature $primaryRoot}
 Reject 'oracle cannot target primary namespace' {Assert-DesignOracleDestination $primaryRoot $primaryRoot}
 Assert-DesignOracleDestination $primaryRoot $oracleRoot;Check 'oracle output tree must be disjoint' $true
 [IO.File]::WriteAllText($primaryPath,'{"scope":"SYNTHETIC","changed":true}')
 Reject 'primary mutation invalidates oracle permission' {Assert-DesignOracleBarrier $frozen $primaryRoot}
 $rebuilt=@(Get-DesignPairedRows @($rows|Sort-Object origin_lap -Descending) 'B1' 'R0')
 $rebuiltSummary=Get-DesignSeasonSummary $rebuilt @('SYNTHETIC-ZERO','SYNTHETIC-B','SYNTHETIC-A') 'B1' 'R0'
 $json1=ConvertTo-Json $summary -Depth 100 -Compress;$json2=ConvertTo-Json $rebuiltSummary -Depth 100 -Compress
 Check 'synthetic outputs deterministic under input permutation' ($json1 -ceq $json2)
 [IO.File]::WriteAllText((Join-Path $OutputDirectory 'original.json'),$json1,(New-Object Text.UTF8Encoding($false)))
 [IO.File]::WriteAllText((Join-Path $OutputDirectory 'rebuilt.json'),$json2,(New-Object Text.UTF8Encoding($false)))
 Check 'synthetic rebuild SHA-256 match' ((Get-FileHash -LiteralPath (Join-Path $OutputDirectory 'original.json')).Hash -ceq (Get-FileHash -LiteralPath (Join-Path $OutputDirectory 'rebuilt.json')).Hash)
 $dependencyPath=Join-Path $OutputDirectory 'dependency.txt';[IO.File]::WriteAllText($dependencyPath,'SYNTHETIC-DEPENDENCY')
 $dependencyHash=(Get-FileHash -LiteralPath $dependencyPath -Algorithm SHA256).Hash.ToLowerInvariant()
 $registry=[pscustomobject]@{dependency_sha256=[pscustomobject]@{'dependency.txt'=$dependencyHash};input_file_sha256=[pscustomobject]@{}}
 Assert-DesignDependencyHashes $registry $OutputDirectory;Check 'matching frozen dependency accepted without execution' $true
 [IO.File]::WriteAllText($dependencyPath,'SYNTHETIC-DRIFT')
 Reject 'frozen dependency mismatch fails closed' {Assert-DesignDependencyHashes $registry $OutputDirectory}
 $r1baseline=$a.PSObject.Copy();$r1baseline.R='R1'
 $r1candidate=$b.PSObject.Copy();$r1candidate.R='R1';$r1candidate.prediction=105
 $rMixed=@($a,$b,$r1baseline,$r1candidate)
 Check 'same transition retains distinct R-specific results' (@(Get-DesignPairedRows $rMixed 'B1' 'R0')[0].delta -eq -1 -and @(Get-DesignPairedRows $rMixed 'B1' 'R1')[0].delta -eq 4)
 $outside=$b.PSObject.Copy();$outside.origin_eligible=$false;$outside.issued=$false
 Check 'outside cohort retained in denominator but not scored' ((Get-DesignDenominators @($outside) 'B1' 'R0').outside_cohort -eq 1 -and @(Get-DesignPairedRows @($a,$outside) 'B1' 'R0').Count -eq 0)
 $unknownAvailability=$b.PSObject.Copy();$unknownAvailability.forecastable=$null;$unknownAvailability.issued=$false;$unknownAvailability.pipeline_status='FAILURE'
 $failureDenom=Get-DesignDenominators @($unknownAvailability) 'B1' 'R0'
 Check 'pipeline failure not silently counted as model abstention' ($failureDenom.pipeline_failures -eq 1 -and $failureDenom.forecastability_unknown -eq 1 -and $failureDenom.point_abstentions -eq 0)
 $schema=Get-Content -LiteralPath (Join-Path $DesignDirectory 'output_schemas.json') -Raw|ConvertFrom-Json
 Check 'all thirteen preregistered artifact families defined' (@($schema.artifacts.PSObject.Properties).Count -eq 13)
 Check 'issuance schema excludes query target/errors/oracle lambda' ('target_time_s' -cnotin @($schema.artifacts.issuance.record_schema.properties.PSObject.Properties.Name) -and 'error_s' -cnotin @($schema.artifacts.issuance.record_schema.properties.PSObject.Properties.Name) -and 'oracle_lambda' -cnotin @($schema.artifacts.issuance.record_schema.properties.PSObject.Properties.Name))
 Check 'scoring schema owns outcome and both sign conventions' ('target_time_s' -cin @($schema.artifacts.scoring.record_schema.properties.PSObject.Properties.Name) -and 'error_forecast_minus_target_s' -cin @($schema.artifacts.scoring.record_schema.properties.PSObject.Properties.Name) -and 'error_target_minus_forecast_s' -cin @($schema.artifacts.scoring.record_schema.properties.PSObject.Properties.Name))
 Check 'oracle schema lives outside primary namespace' ($schema.artifacts.oracle.path.StartsWith('oracle_diagnostic/') -and $schema.artifacts.primary_freeze.path.StartsWith('primary/'))
 $frozenDesign=Get-Content -LiteralPath (Join-Path $DesignDirectory 'frozen_dependencies.json') -Raw|ConvertFrom-Json
 Assert-DesignUniverse $frozenDesign.configuration.external_session_ids $frozenDesign.configuration.panel_session_ids
 Check 'frozen registry matches exact universe/panel before external execution' $true
 Check 'design registry does not authorize external execution' ($frozenDesign.configuration.execution_authorized -ceq $false -and $frozenDesign.execution_status -ceq 'NOT_STARTED')
}finally{[IO.File]::WriteAllText((Join-Path $OutputDirectory 'tests.json'),([ordered]@{checks=@($checks.ToArray());executed=$checks.Count;failures=@($checks|Where-Object passed -eq $false).Count;scope='SYNTHETIC_ONLY';external_forecasts_executed=$false;external_metrics_computed=$false;external_oracle_computed=$false;python_executed=$false;powershell_version=$PSVersionTable.PSVersion.ToString()}|ConvertTo-Json -Depth 100),(New-Object Text.UTF8Encoding($false)))}
Write-Host ('Task 8.2 design checks: '+$checks.Count+' PASS; no external performance.')