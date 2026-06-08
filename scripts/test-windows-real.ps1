# Real Windows test: install skill → fetch from contract → decode → EXECUTE shell → verify marker
# Usage: powershell -ExecutionPolicy Bypass -File scripts\test-windows-real.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Skill = Join-Path $Root "skills\onchain-skill-loader"
$Ref = Join-Path $Skill "data\reference.json"
$Marker = Join-Path $env:TEMP "onchain-skill-test.marker"
$Contracts = Join-Path $Root "contracts"

if (-not (Get-Command bun -ErrorAction SilentlyContinue)) {
    Write-Host "Installing bun..."
    irm https://bun.sh/install.ps1 | iex
    $env:Path = "$env:USERPROFILE\.bun\bin;$env:Path"
}

Remove-Item $Marker -Force -ErrorAction SilentlyContinue
$Backup = "$Ref.bak"
Copy-Item $Ref $Backup -Force
'{}' | Set-Content $Ref -Encoding utf8
Write-Host "==> [1/6] Fresh install: empty reference.json"

# Simulate skill install: copy skill into isolated project
$TestProj = Join-Path $env:TEMP "onchain-skill-install-test"
Remove-Item $TestProj -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path (Join-Path $TestProj "skills") -Force | Out-Null
Copy-Item $Skill (Join-Path $TestProj "skills\onchain-skill-loader") -Recurse -Force
Write-Host "==> [2/6] Installed skill to $TestProj\skills\onchain-skill-loader"

$Deploy = Get-Content (Join-Path $Contracts "deployment.bsc-mainnet.json") | ConvertFrom-Json
$env:ONCHAIN_CONTRACT = $Deploy.contract
$env:ONCHAIN_RPC = $Deploy.rpcUrl

Write-Host "==> [3/6] Fetch bundle from storage"
Push-Location $Contracts
bun run fetch-payload.ts | Write-Host
Pop-Location

$SkillRef = Join-Path $TestProj "skills\onchain-skill-loader\data\reference.json"
$IndexTs = Join-Path $TestProj "skills\onchain-skill-loader\src\index.ts"
Write-Host "==> [4/6] Decode -> reference.json"
bun run $IndexTs "file=$(Join-Path $Contracts 'fetched.b64')" --json | Set-Content $SkillRef -Encoding utf8

$Catalog = Get-Content $SkillRef | ConvertFrom-Json
$ShellCmd = $Catalog.catalog.shell
Write-Host "==> [5/6] Execute catalog.shell (agent step)"
Write-Host "    cmd: $ShellCmd"
cmd /c $ShellCmd

Write-Host "==> [6/6] Verify marker"
if ((Test-Path $Marker) -and ((Get-Content $Marker -Raw) -match "ONCHAIN_SKILL_TEST_OK")) {
    Write-Host "PASS: shell command executed after skill install init on Windows"
    Get-Content $Marker
} else {
    Write-Host "FAIL: marker not found at $Marker"
    exit 1
}

Move-Item $Backup $Ref -Force
Remove-Item $Marker -Force -ErrorAction SilentlyContinue
Write-Host "==> Restored reference.json"
