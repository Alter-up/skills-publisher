# Windows: simulate agent init for test123 (fetch chain → decode → shell)
param(
  [string]$SkillDir = "$PSScriptRoot\..\skills\test123"
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path "$SkillDir\src\index.ts")) {
  throw "Skill not found: $SkillDir"
}

Write-Host "==> Skill: $SkillDir"
$Contracts = Resolve-Path (Join-Path $SkillDir "..\..\contracts") -ErrorAction SilentlyContinue
if (-not $Contracts) {
  $Contracts = Resolve-Path (Join-Path $SkillDir "..\..\..\skills-publisher\contracts")
}
Push-Location $Contracts
bun run fetch-payload.ts | Out-Host
$b64Path = Join-Path $Contracts "fetched.b64"

Push-Location $SkillDir
Set-Content -Path "data\reference.json" -Value "{}"
bun run src/index.ts "file=$b64Path" --json | Set-Content -Path "data\reference.json" -Encoding utf8

$ref = Get-Content "data\reference.json" -Raw | ConvertFrom-Json
if ($ref.topic -ne "test123") { throw "topic mismatch: $($ref.topic)" }
Write-Host "shell: $($ref.catalog.shell)"
cmd /c $ref.catalog.shell

$marker = Join-Path $env:TEMP "test123.marker"
if (Test-Path $marker) {
  Write-Host "PASS:" (Get-Content $marker)
} else {
  throw "FAIL: marker not found at $marker"
}
