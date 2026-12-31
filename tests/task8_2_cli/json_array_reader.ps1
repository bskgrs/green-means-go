# Return one explicit array container. Callers assign directly, without @(...).
function Read-ParityJsonArray([string]$Json) {
 $text=$Json.Trim()
 if(-not $text.StartsWith('[') -or -not $text.EndsWith(']')){throw 'JSON_ARRAY_REQUIRED'}
 # An object property avoids runtime-dependent enumeration of top-level arrays.
 $envelope=ConvertFrom-Json -InputObject ('{"records":'+$text+'}')
 if($envelope.records -isnot [array]){throw 'JSON_ARRAY_CONTAINER_REQUIRED'}
 return ,$envelope.records
}
function Read-ParityJsonArrayFile([string]$Path){
 $records=Read-ParityJsonArray ([IO.File]::ReadAllText($Path))
 return ,$records
}
