$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$projectRoot = Split-Path (Split-Path $root -Parent) -Parent

# 默认端口避开 Java interview-server(18081)
$env:SERVER_PORT = if ($env:SERVER_PORT) { $env:SERVER_PORT } else { "18082" }
$env:SERVER_HOST = if ($env:SERVER_HOST) { $env:SERVER_HOST } else { "127.0.0.1" }
$env:WEB_DIST_DIR = if ($env:WEB_DIST_DIR) { $env:WEB_DIST_DIR } else { (Join-Path $projectRoot "frontend/dist").Replace("\", "/") }
$env:AI_INTERVIEW_DATABASE_URL = if ($env:AI_INTERVIEW_DATABASE_URL) { $env:AI_INTERVIEW_DATABASE_URL } else { (Join-Path $projectRoot "instance/ai_interview_local.db").Replace("\", "/") }

$envFile = Join-Path $projectRoot ".env"
if (Test-Path $envFile) {
    Get-Content $envFile -Encoding UTF8 | ForEach-Object {
        if ($_ -match '^\s*(LLM_[A-Z_]+|ASR_[A-Z_]+|MICA_VOICE_[A-Z_]+|SHERPA_[A-Z_]+|APP_SECRET_KEY|CONFIG_ENCRYPTION_KEY|CORS_ORIGINS)=(.*)$') {
            $key = $matches[1]; $value = $matches[2].Trim().Trim('"').Trim("'")
            if (-not [Environment]::GetEnvironmentVariable($key)) { Set-Item -Path "env:$key" -Value $value }
        }
    }
}

$venvPython = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "创建虚拟环境 .venv ..."
    py -3.12 -m venv (Join-Path $root ".venv")
    $proxy = "http://127.0.0.1:10808"
    & $venvPython -m pip install --proxy $proxy -U pip
    & $venvPython -m pip install --proxy $proxy -r (Join-Path $root "requirements.txt")
}

Push-Location $root
try {
    $env:PYTHONPATH = $root
    & $venvPython -m uvicorn app.main:app --host $env:SERVER_HOST --port $env:SERVER_PORT --reload
} finally {
    Pop-Location
}
