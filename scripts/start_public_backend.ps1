[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8000,

    [ValidateSet("127.0.0.1", "0.0.0.0")]
    [string]$ListenAddress = "127.0.0.1"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot ".venv\Scripts\python.exe"
$aiPath = Join-Path $projectRoot "ai"

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw "Không tìm thấy Python tại $pythonPath. Hãy tạo .venv và cài requirements trước."
}

$env:APP_ENV = "production"
$env:AUTH_COOKIE_SECURE = "true"
$env:TRUST_PROXY_HEADERS = "true"
$env:AUTH_PUBLIC_REGISTRATION = "false"

Write-Host "Security AI đang nghe tại http://${ListenAddress}:$Port"

if ($ListenAddress -eq "0.0.0.0") {
    Write-Host "Chế độ này cho phép cloudflared trong Docker truy cập qua host.docker.internal."
}
else {
    Write-Host "Cloudflare Tunnel native sẽ là cổng truy cập công khai duy nhất."
}

$exitCode = 1
Push-Location $aiPath

try {
    & $pythonPath -m uvicorn api.main:app --host $ListenAddress --port $Port
    $exitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}

exit $exitCode
