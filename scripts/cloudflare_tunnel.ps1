[CmdletBinding()]
param(
    [ValidateSet("check", "quick")]
    [string]$Mode = "check",

    [ValidatePattern("^https?://")]
    [string]$OriginUrl = "http://127.0.0.1:8000"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Resolve-Cloudflared {
    $command = Get-Command cloudflared -ErrorAction SilentlyContinue

    if ($null -ne $command) {
        return $command.Source
    }

    $candidates = @(
        "C:\Program Files\cloudflared\cloudflared.exe",
        "C:\Program Files (x86)\cloudflared\cloudflared.exe",
        (Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "cloudflared\cloudflared.exe"),
        "C:\Cloudflared\bin\cloudflared.exe",
        (Join-Path $env:USERPROFILE "cloudflared.exe"),
        (Join-Path $env:USERPROFILE "Downloads\cloudflared.exe"),
        (Join-Path $env:USERPROFILE "Downloads\cloudflared-windows-amd64.exe")
    )

    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) {
            return $candidate
        }
    }

    throw @"
Chưa tìm thấy cloudflared.
Tải bản Windows chính thức tại:
https://developers.cloudflare.com/tunnel/downloads/
Sau đó đặt cloudflared.exe trong PATH hoặc D:\Project\cloudflared.
"@
}

$cloudflaredPath = Resolve-Cloudflared
$origin = $OriginUrl.TrimEnd("/")
$healthUrl = "$origin/health"

Write-Host "Đang kiểm tra cloudflared..."
& $cloudflaredPath --version

Write-Host "Đang kiểm tra backend tại $healthUrl..."

try {
    $response = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec 8
}
catch {
    throw "Backend chưa sẵn sàng tại $healthUrl. Hãy chạy scripts\start_public_backend.ps1 trước. Chi tiết: $($_.Exception.Message)"
}

if ($response.StatusCode -ne 200) {
    throw "Backend trả về HTTP $($response.StatusCode) tại $healthUrl."
}

Write-Host "Backend và cloudflared đều sẵn sàng." -ForegroundColor Green

if ($Mode -eq "check") {
    Write-Host "Kiểm tra hoàn tất. Dùng -Mode quick để tạo URL thử nghiệm ngẫu nhiên."
    exit 0
}

Write-Warning "Quick Tunnel chỉ dùng để kiểm thử, URL sẽ thay đổi sau mỗi lần chạy."
Write-Warning "Google/Phone Firebase chỉ hoạt động khi hostname hiện tại đã được thêm vào Authorized domains."

& $cloudflaredPath tunnel --url $origin
exit $LASTEXITCODE
