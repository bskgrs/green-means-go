param([Parameter(Mandatory=$true)][string]$ReportPath)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'json_array_reader.ps1')
$fixtures=@('[]','[null]','[1]','[1,2,3]','[[1,2],[3]]','[{"items":[1,2]}]','[{"key":"A"}]','[{"key":"A"},{"key":"B"}]')
$checks=@();$signatures=@()
foreach($json in $fixtures){
 $records=Read-ParityJsonArray $json
 if($records -isnot [array]){throw 'READER_LOST_CONTAINER'}
 $roundtrip=ConvertTo-Json -InputObject $records -Depth 30 -Compress
 if($roundtrip -cne $json){throw ('READER_CHANGED_NESTING '+$json+' => '+$roundtrip)}
 $checks+='shape:'+ $json;$signatures+=[string]$roundtrip
}
$json='[{"key":"A"},{"key":"B"}]';$old=@($json|ConvertFrom-Json);$oldKeys=@();foreach($row in $old){$oldKeys+=[string]$row.key}
$oldMembershipPass=($oldKeys -join '|') -ceq 'A|B'
if($PSVersionTable.PSVersion.Major -eq 5 -and $oldMembershipPass){throw 'OLD_READER_DEFECT_NOT_REPRODUCED'}
$records=Read-ParityJsonArray $json
if(($records.key -join '|') -cne 'A|B'){throw 'NEW_READER_MEMBERSHIP_FAILURE'};$checks+='new_reader_key_membership'
$native=New-Object Collections.Generic.List[object];$models=New-Object Collections.Generic.List[object];$expected=New-Object 'Collections.Generic.HashSet[string]'
foreach($n in 1..3432){$key='SYNTHETIC-READER|D|'+$n+'|'+($n+1)+'|R0';$points=[ordered]@{};foreach($m in @('B0','B1','B2','S1')){$points[$m]=[ordered]@{point_available=$true;history_keys=@($key)};$models.Add([pscustomobject]@{key=$key;model=$m;payload=$points[$m]});[void]$expected.Add($key+'|'+$m)};$native.Add([pscustomobject]@{key=$key;forecasts=$points})}
$packets=Read-ParityJsonArray (ConvertTo-Json -InputObject @($native.ToArray()) -Depth 30 -Compress)
$payloads=Read-ParityJsonArray (ConvertTo-Json -InputObject @($models.ToArray()) -Depth 30 -Compress)
$found=New-Object 'Collections.Generic.HashSet[string]';foreach($row in $packets){if($row.key -isnot [string]){throw 'NONSCALAR_RECORD_KEY'};foreach($m in @('B0','B1','B2','S1')){if(-not $found.Add($row.key+'|'+$m)){throw 'DUPLICATE_PACKET_KEY'};if($row.forecasts.$m.history_keys[0] -cne $row.key){throw 'NESTED_HISTORY_KEY_CHANGED'}}}
if($packets.Count -ne 3432 -or $payloads.Count -ne 13728 -or -not $found.SetEquals($expected)){throw 'LARGE_PACKET_MEMBERSHIP_FAILURE'};$checks+='large_packet_exact_membership'
$found.Clear();foreach($row in $payloads){if(-not $found.Add($row.key+'|'+$row.model)){throw 'DUPLICATE_PAYLOAD_KEY'}}
if(-not $found.SetEquals($expected)){throw 'LARGE_PAYLOAD_MEMBERSHIP_FAILURE'};$checks+='large_payload_exact_membership'
$rejected=$false;try{Read-ParityJsonArray '{"key":"A"}'|Out-Null}catch{$rejected=$true};if(-not $rejected){throw 'OBJECT_ACCEPTED_AS_ARRAY'};$checks+='object_top_level_rejected'
$report=[ordered]@{result='PASS';runtime=$PSVersionTable.PSVersion.ToString();checks=$checks.Count;names=$checks;logical_signatures=$signatures;old_reader_membership_pass=$oldMembershipPass;old_reader_expected_failure_under_PS5=($PSVersionTable.PSVersion.Major -eq 5 -and -not $oldMembershipPass);packets=$packets.Count;model_payloads=$payloads.Count;exact_key_membership=$true;external_performance=$false}
if(Test-Path -LiteralPath $ReportPath){throw 'Evidence exists'}
[IO.File]::WriteAllText($ReportPath,($report|ConvertTo-Json -Depth 40),(New-Object Text.UTF8Encoding($false)))
Write-Host ('JSON reader PASS: '+$checks.Count+'; runtime='+$report.runtime)
