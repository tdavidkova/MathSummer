# Starts the FastAPI backend (:8000) and the Vite frontend (:5173) together.
# Usage:  ./dev.ps1
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

$backendPy = Join-Path $root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $backendPy)) {
    Write-Error "Backend venv not found. Run: cd backend; python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}
if (-not (Test-Path (Join-Path $root "backend\.env"))) {
    Write-Warning "backend\.env is missing - copy .env.example and add your Azure OpenAI values."
}
if (-not (Test-Path (Join-Path $root "frontend\node_modules"))) {
    Write-Host "Installing frontend deps..." -ForegroundColor Cyan
    Push-Location (Join-Path $root "frontend"); npm install; Pop-Location
}

Write-Host "Starting backend  -> http://localhost:8000/docs" -ForegroundColor Green
Start-Process -FilePath $backendPy `
    -ArgumentList "-m","uvicorn","app.main:app","--reload","--port","8000" `
    -WorkingDirectory (Join-Path $root "backend")

Write-Host "Starting frontend -> http://localhost:5173" -ForegroundColor Green
Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run","dev" `
    -WorkingDirectory (Join-Path $root "frontend")

Write-Host "`nBoth servers launched in separate windows. Close those windows to stop them." -ForegroundColor Yellow
