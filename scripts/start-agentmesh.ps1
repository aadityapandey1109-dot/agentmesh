param([int]$Port = 8000, [string]$PythonExecutable)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
if ($Port -lt 1 -or $Port -gt 65535) { throw 'Port must be between 1 and 65535.' }
try {
    $Existing = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2
} catch {
    $Existing = $null
}
if ($Existing -and $Existing.status -eq 'ok') {
    if ($Existing.api_version -ne '2.6' -or $Existing.scheduler -ne 'running') {
        throw "An older or incompatible AgentMesh server is running on port $Port. Stop its PowerShell window with Ctrl+C, then run this script again."
    }
    Write-Host "AgentMesh is already running at http://127.0.0.1:$Port"
    return
}
$Python = if ($PythonExecutable) { $PythonExecutable } else { Join-Path $ProjectRoot '.venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw 'Create the project virtual environment and install the package first. See INSTALLATION.md.'
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw 'Git was not found on PATH. Install Git for Windows and open a new PowerShell session.'
}
& $Python -c "import fastapi, uvicorn, sys; from importlib.util import find_spec; from pathlib import Path; assert sys.version_info >= (3, 11); assert (Path(find_spec('agentmesh').origin).parent / 'static' / 'index.html').is_file()"
if ($LASTEXITCODE -ne 0) {
    throw "The virtual environment needs Python 3.11+ and AgentMesh dependencies. Run .\.venv\Scripts\python.exe -m pip install -e '.[test]'."
}
if (-not $env:AGENTMESH_TOKEN) {
    $env:AGENTMESH_TOKEN = [Guid]::NewGuid().ToString('N')
    Write-Host "Temporary dashboard token: $env:AGENTMESH_TOKEN"
} else {
    Write-Host 'Using the token from the current environment.'
}
$env:AGENTMESH_HOST = '127.0.0.1'
$env:AGENTMESH_PORT = "$Port"
Write-Host "Dashboard http://127.0.0.1:$Port"
Write-Host 'Press Ctrl+C to stop the coordinator.'
Push-Location $ProjectRoot
try {
    & $Python -m agentmesh
    if ($LASTEXITCODE -ne 0) { throw "AgentMesh exited with code $LASTEXITCODE." }
} finally {
    Pop-Location
}
