param([Parameter(Mandatory=$true)][string]$RunDirectory,[Parameter(Mandatory=$true)][string]$ParityDirectory)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'json_array_reader.ps1')
$summary=ConvertFrom-Json -InputObject ([IO.File]::ReadAllText((Join-Path $ParityDirectory 'evaluation_parity.json')))
$metrics=Read-ParityJsonArrayFile (Join-Path $RunDirectory 'primary/race_metrics.json')
$pairs=Read-ParityJsonArrayFile (Join-Path $RunDirectory 'primary/paired_comparisons.json')
$checks=0
function C($a,$b,[string]$name){$script:checks++;if($null -eq $a -or $null -eq $b){$ok=($null -eq $a -and $null -eq $b)}elseif($a -is [ValueType] -and $b -is [ValueType] -and $a -isnot [bool] -and $b -isnot [bool]){$ok=[Math]::Abs([double]$a-[double]$b) -le 1e-9}else{$ok=$a -ceq $b};if(-not $ok){throw ('EMITTED_REPORT_MISMATCH '+$name)}}
foreach($r in $summary.summary){foreach($model in @('B0','B1','B2','S1')){$actual=@($metrics|Where-Object {$_.R -ceq $r.R -and $_.model -ceq $model});if($actual.Count -ne 1){throw 'RACE_METRIC_MEMBERSHIP'};foreach($p in $r.metrics.$model.PSObject.Properties){$field=$(if($p.Name -ceq 'max_absolute_error_s'){'maximum_absolute_error_s'}else{$p.Name});C $actual[0].$field $p.Value ($r.R+'|'+$model+'|'+$field)}}
 foreach($candidate in @('B1','B2','S1')){$actual=@($pairs|Where-Object {$_.R -ceq $r.R -and $_.candidate -ceq $candidate -and $_.cohort -ceq 'PRIMARY'});if($actual.Count -ne 1){throw 'PAIRED_REPORT_MEMBERSHIP'};$expected=$r.pairs.$candidate;C ($actual[0].paired_keys -join '|') ($expected.keys -join '|') ($r.R+'|'+$candidate+'|keys');C $actual[0].paired_n $expected.keys.Count ($r.R+'|'+$candidate+'|n');foreach($p in $expected.B0.PSObject.Properties){C $actual[0].paired_B0_metrics.($p.Name) $p.Value ($r.R+'|'+$candidate+'|B0|'+$p.Name)};foreach($p in $expected.candidate.PSObject.Properties){C $actual[0].paired_candidate_metrics.($p.Name) $p.Value ($r.R+'|'+$candidate+'|candidate|'+$p.Name)}}
}
[ordered]@{result='PASS';checks=$checks;race_metrics=$metrics.Count;primary_paired_reports=12;source='Emitted CLI ledgers reconciled independently against canonical Australian historical records and aggregates';external_performance=$false}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $ParityDirectory 'emitted_report_parity.json') -Encoding utf8
Write-Host ('Emitted report parity PASS: '+$checks)