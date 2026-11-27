$ErrorActionPreference = "Stop"
# mica-voice-gateway 启动脚本：mvn 打包后用可执行 jar 启动（端口 18080，仅供后端内部调用）
$root = $PSScriptRoot
$projectRoot = Split-Path (Split-Path $root -Parent) -Parent

$env:MICA_VOICE_MODELS_DIR = if ($env:MICA_VOICE_MODELS_DIR) { $env:MICA_VOICE_MODELS_DIR } else { (Join-Path $projectRoot "third_party/mica-voice/models").Replace("\", "/") }
# 从项目根 .env 读取 ASR_GATEWAY_TOKEN（与 interview-server / Flask 共用同一令牌）
$envFile = Join-Path $projectRoot ".env"
if ((Test-Path $envFile) -and -not $env:ASR_GATEWAY_TOKEN) {
    Get-Content $envFile -Encoding UTF8 | ForEach-Object {
        if ($_ -match '^\s*ASR_GATEWAY_TOKEN=(.*)$') { $env:ASR_GATEWAY_TOKEN = $matches[1].Trim().Trim('"').Trim("'") }
    }
}

Push-Location $root
try {
    mvn -q -DskipTests package
    $jar = Get-ChildItem "$root\target\mica-voice-gateway-*.jar" | Where-Object { $_.Name -notlike "*original*" } | Select-Object -First 1
    & java "-Dfile.encoding=UTF-8" -jar $jar.FullName
} finally {
    Pop-Location
}
