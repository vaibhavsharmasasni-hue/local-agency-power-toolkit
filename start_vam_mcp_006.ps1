# Restartable, localhost-only VAM launcher. Does not kill any process or start tunnels.
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$backend = Join-Path $root "backend"
$mcpPython = Join-Path $root ".mcp-venv\Scripts\python.exe"
$server = Join-Path $backend "app\mcp\server.py"
$verify = Join-Path $root "verify_vam_mcp_006.py"
$logs = Join-Path $root ".mcp-venv\vam_mcp_logs"
if (!(Test-Path -LiteralPath $mcpPython) -or !(Test-Path -LiteralPath $server)) {
    throw "MCP SDK environment or server.py missing. No automatic installation."
}
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$version = & $mcpPython -c "from importlib.metadata import version; print(version('mcp'))"
if ($LASTEXITCODE -ne 0 -or $version -ne "1.30.0") { throw "Expected MCP SDK 1.30.0; found $version. No dependencies changed." }
Write-Host "MCP SDK: $version"
function Get-Listener([int]$port) {
    @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
}
function Get-VamHealth {
    try {
        $r = Invoke-RestMethod -Uri "http://127.0.0.1:8001/health" -TimeoutSec 3
        if ($r.service -eq "ai-sales-agency-backend" -and $r.status -eq "ok") { return $r }
    } catch {}
    return $null
}
$health = Get-VamHealth
if (!$health) {
    if ((Get-Listener 8001).Count -gt 0) { throw "Port 8001 occupied but VAM health did not verify. No process stopped." }
    $python = (Get-Command python.exe -ErrorAction Stop).Source
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    Write-Host "Starting VAM backend using $python"
    $p = Start-Process -FilePath $python -ArgumentList @("-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8001") -WorkingDirectory $backend -RedirectStandardOutput (Join-Path $logs "backend_$stamp.out.log") -RedirectStandardError (Join-Path $logs "backend_$stamp.err.log") -PassThru
    for ($i=0; $i -lt 60; $i++) {
        Start-Sleep -Seconds 1
        $health = Get-VamHealth
        if ($health) { break }
        if ($p.HasExited) { break }
    }
    if (!$health) { throw "Backend startup failed. See backend_$stamp.err.log in $logs. Database was not changed by this launcher." }
}
Write-Host "VAM_BACKEND_HEALTH:" ($health | ConvertTo-Json -Compress)
$listener = @(Get-Listener 8001)
Write-Host "VAM_BACKEND_PID:" (($listener | Select-Object -ExpandProperty OwningProcess -Unique) -join ",")
if ((Get-Listener 8002).Count -gt 0) {
    Write-Host "Port 8002 is already occupied. Existing PID(s):" (((Get-Listener 8002) | Select-Object -ExpandProperty OwningProcess -Unique) -join ",")
    throw "For safety, no process was stopped. Close only your old VAM MCP server terminal with Ctrl+C, then run this launcher again."
}
if (!(Test-Path -LiteralPath (Join-Path $root ".mcp-venv\vam_owner_identity.json"))) {
    Write-Host "One-time owner enrollment. Enter your EXISTING active VAM admin credentials locally."
    & $mcpPython $server --enroll
    if ($LASTEXITCODE -ne 0) { throw "Owner enrollment failed. No new account/reset attempted." }
}
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$argsForServer = '"' + $server + '"'
$p = Start-Process -FilePath $mcpPython -ArgumentList $argsForServer -WorkingDirectory $backend -RedirectStandardOutput (Join-Path $logs "mcp_$stamp.out.log") -RedirectStandardError (Join-Path $logs "mcp_$stamp.err.log") -PassThru
$ready = $false
for ($i=0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    if ($p.HasExited) { break }
    try {
        $metadata = Invoke-RestMethod -Uri "http://127.0.0.1:8002/.well-known/oauth-protected-resource/mcp" -TimeoutSec 2
        if ($metadata.resource -eq "http://127.0.0.1:8002/mcp") { $ready = $true; break }
    } catch {}
}
if (!$ready) { throw "MCP startup failed. See mcp_$stamp.err.log in $logs." }
Write-Host "VAM_MCP_PID:" (((Get-Listener 8002) | Select-Object -ExpandProperty OwningProcess -Unique) -join ",")
Write-Host "VAM_MCP_URL: http://127.0.0.1:8002/mcp (LOCAL ONLY)"
Write-Host "Now verify the real backend through OAuth. No password/token will be printed."
& $mcpPython $verify
if ($LASTEXITCODE -ne 0) { throw "Live acceptance failed. No Git checkpoint. Inspect the actual error." }
Write-Host "LIVE_LOCAL_PROTOCOL_ACCEPTANCE: PASS"
Write-Host "Both processes left running. No public tunnel. Agent runtime remains unverified."
