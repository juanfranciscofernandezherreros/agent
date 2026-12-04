$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$Python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    & (Join-Path $PSScriptRoot "setup-windows.ps1")
    if ($LASTEXITCODE -ne 0) { throw "No se pudo preparar Python." }
}
if (-not (Test-Path -LiteralPath $Python)) { throw "Python virtual no disponible." }
$Hash = (Get-FileHash -LiteralPath "requirements.txt" -Algorithm SHA256).Hash
$Stamp = ".venv\requirements.sha256"
if (-not (Test-Path -LiteralPath $Stamp) -or (Get-Content -LiteralPath $Stamp -Raw).Trim() -ne $Hash) {
    & $Python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw "No se pudieron instalar las dependencias." }
    Set-Content -LiteralPath $Stamp -Value $Hash -Encoding ASCII
}
& $Python -m app.studio_launcher
exit $LASTEXITCODE
