function Compare-Parity($Actual,$Expected,[string]$Path){
 $script:comparisons++
 if($null -eq $Actual -or $null -eq $Expected){if(-not ($null -eq $Actual -and $null -eq $Expected)){$mismatches.Add([ordered]@{path=$Path;actual=$Actual;expected=$Expected})};return}
 if($Actual -is [array] -or $Expected -is [array]){
  $a=@($Actual);$b=@($Expected);if($a.Count -ne $b.Count){$mismatches.Add([ordered]@{path=$Path;actual_count=$a.Count;expected_count=$b.Count});return}
  for($i=0;$i -lt $a.Count;$i++){Compare-Parity $a[$i] $b[$i] ($Path+'/'+$i)};return
 }
 if($Actual -is [pscustomobject] -and $Expected -is [pscustomobject]){
  $names=@($Actual.PSObject.Properties.Name|Sort-Object);$expectedNames=@($Expected.PSObject.Properties.Name|Sort-Object)
  if(($names-join '|') -cne ($expectedNames-join '|')){$mismatches.Add([ordered]@{path=$Path;actual_fields=$names;expected_fields=$expectedNames});return}
  foreach($name in $names){Compare-Parity $Actual.$name $Expected.$name ($Path+'/'+$name)};return
 }
 if($Actual -is [bool] -or $Expected -is [bool]){if($Actual -cne $Expected){$mismatches.Add([ordered]@{path=$Path;actual=$Actual;expected=$Expected})};return}
 if($Actual -is [ValueType] -and $Expected -is [ValueType]){
  $diff=[Math]::Abs([double]$Actual-[double]$Expected);if($diff -gt $script:maxDifference){$script:maxDifference=$diff}
  $tolerance=$(if($Path -match 'lambda|slope'){1e-12}else{1e-9})
  if($diff -gt $tolerance){$mismatches.Add([ordered]@{path=$Path;actual=$Actual;expected=$Expected;difference=$diff})};return
 }
 if([string]$Actual -cne [string]$Expected){$mismatches.Add([ordered]@{path=$Path;actual=$Actual;expected=$Expected})}
}