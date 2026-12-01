# Restart already-approved remote-mode MCP listener, without changing Funnel config.
$ErrorActionPreference="Stop"
$root=$PSScriptRoot
$python=Join-Path $root ".mcp-venv\Scripts\python.exe"
$server=Join-Path $root "backend\app\mcp\server.py"
$health=Invoke-RestMethod "http://127.0.0.1:8001/health" -TimeoutSec 5
if($health.service -ne "ai-sales-agency-backend" -or $health.status -ne "ok"){throw "Start existing VAM backend on 8001 first."}
if(netstat -ano -p TCP | Select-String ':8002\s+.*LISTENING'){throw "Port 8002 occupied; no process stopped."}
$env:VAM_MCP_PUBLIC_BASE="https://desktop-mcrdme9.tail1de630.ts.net:8443"
& $python $server
