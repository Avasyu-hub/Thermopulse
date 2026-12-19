# Run from anywhere:  powershell -ExecutionPolicy Bypass -File .\infra\prepare-build.ps1
# Copies Avasyu's engine, Sejal's explainer and the mock Decision into backend\ so `sam build` packages them.
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$backend = Join-Path $root "backend"

foreach ($d in "thermopulse_engine", "explainer", "data_mock") {
    $p = Join-Path $backend $d
    if (Test-Path $p) { Remove-Item -Recurse -Force $p }
}

$engine = Join-Path $root "engine\thermopulse_engine"
if (Test-Path $engine) {
    Copy-Item -Recurse $engine (Join-Path $backend "thermopulse_engine")
    Write-Host "OK   engine copied"
} else {
    Write-Warning "engine\thermopulse_engine not found - the STUB engine will be used (mock data)"
}

$explainer = Join-Path $root "explainer"
if (Test-Path $explainer) {
    Copy-Item -Recurse $explainer (Join-Path $backend "explainer")
    Write-Host "OK   explainer copied"
} else {
    Write-Warning "explainer\ not found - the built-in template message will be used"
}

$mockDir = Join-Path $root "data-mock"
if (Test-Path $mockDir) {
    $dst = Join-Path $backend "data_mock"
    New-Item -ItemType Directory -Force $dst | Out-Null
    $reqs = Get-ChildItem $mockDir -Filter "request_*.json"
    $reqs | Copy-Item -Destination $dst
    $decision = Join-Path $mockDir "decision_home_demo_real.json"
    if (Test-Path $decision) { Copy-Item $decision $dst }
    Write-Host "OK   demo fixtures copied: $($reqs.Count) request files"
} else {
    Write-Warning "data-mock\ not found - demo homes will run live"
}

Get-ChildItem $backend -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "Done. Now: cd infra; sam build"
