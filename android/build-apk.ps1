# 构建并安装安卓 APK（一条命令）
#   .\build-apk.ps1              只构建，产物拷到 ..\dist\
#   .\build-apk.ps1 -Install     构建 + adb 安装到手机
#   .\build-apk.ps1 -Install -Device 100.64.0.4:5555
param(
    [switch]$Install,
    [string]$Device = ""
)

$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$repo = Split-Path -Parent $here

$jdk = 'C:\Program Files\Eclipse Adoptium\jdk-21.0.11.10-hotspot'
if (Test-Path $jdk) { $env:JAVA_HOME = $jdk }

Push-Location $here
try {
    gradle --no-daemon assembleDebug
    if ($LASTEXITCODE -ne 0) { throw "gradle 构建失败（退出码 $LASTEXITCODE）" }

    $apk = Join-Path $here 'app\build\outputs\apk\debug\app-debug.apk'
    if (-not (Test-Path $apk)) { throw "没有找到产物：$apk" }

    $dist = Join-Path $repo 'dist'
    New-Item -ItemType Directory -Force -Path $dist | Out-Null
    $out = Join-Path $dist 'pindou-1.2.0-debug.apk'
    Copy-Item $apk $out -Force
    $sizeKb = [math]::Round((Get-Item $out).Length / 1KB, 1)
    Write-Host "APK: $out ($sizeKb KB)"

    if ($Install) {
        $adbArgs = @()
        if ($Device) { $adbArgs += @('-s', $Device) }
        $adbArgs += @('install', '-r', $out)
        & adb @adbArgs
        if ($LASTEXITCODE -ne 0) { throw "adb 安装失败（退出码 $LASTEXITCODE）" }
        $startArgs = @()
        if ($Device) { $startArgs += @('-s', $Device) }
        $startArgs += @('shell', 'am', 'start', '-n', 'com.c6h5gp.pindou/.MainActivity')
        & adb @startArgs
        Write-Host "已安装并启动 com.c6h5gp.pindou"
    }
} finally {
    Pop-Location
}
