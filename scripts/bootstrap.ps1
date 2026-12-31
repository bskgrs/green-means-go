param(
    [Parameter(Mandatory = $true)]
    [string]$PythonPath
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$environmentRoot = Join-Path $projectRoot '.venv'
$environmentPython = Join-Path $environmentRoot 'Scripts\python.exe'

# Test the supplied runtime before creating or changing the project environment.
& $PythonPath -B -c "import sys; print(sys.version); assert sys.version_info[:2] == (3, 11), 'CPython 3.11 required'"
if ($LASTEXITCODE -ne 0) { throw 'Base Python check failed. No environment was created.' }

if (-not (Test-Path -LiteralPath $environmentRoot)) {
    & $PythonPath -B -m venv $environmentRoot
    if ($LASTEXITCODE -ne 0) { throw 'Project virtual environment creation failed.' }
}
if (-not (Test-Path -LiteralPath $environmentPython)) {
    throw 'Existing .venv has no Python executable. Inspect it; this script will not delete it.'
}

& $environmentPython -B -m pip install 'pip==25.0.1' 'setuptools==78.1.0' 'wheel==0.45.1'
if ($LASTEXITCODE -ne 0) { throw 'Packaging dependency installation failed.' }
& $environmentPython -B -m pip install --no-build-isolation --editable $projectRoot
if ($LASTEXITCODE -ne 0) { throw 'Project dependency installation failed.' }
& $environmentPython -B -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Installed dependency compatibility check failed.' }

# Capture the resolved environment only after a successful installation.
$resolved = & $environmentPython -B -m pip freeze --exclude-editable
if ($LASTEXITCODE -ne 0) { throw 'Dependency capture failed.' }
$utf8 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllLines((Join-Path $projectRoot 'requirements.resolved.txt'), [string[]]$resolved, $utf8)
Write-Output "Project environment ready: $environmentPython"
