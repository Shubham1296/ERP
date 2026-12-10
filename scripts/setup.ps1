<#
.SYNOPSIS
  One-command setup for Windows 10/11: installs Docker Desktop + Compose ONLY if missing,
  then builds and starts this project's stack and the sibling ERP project if found next to it.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -OnlyThis
  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -InstallOnly
#>
[CmdletBinding()]
param(
  [switch]$OnlyThis,      # start just this project
  [switch]$InstallOnly,   # install Docker, don't start any stack
  [switch]$Elevated       # internal: set when the script relaunched itself as Administrator
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

function Log($m)  { Write-Host "==> $m" -ForegroundColor Magenta }
function Ok($m)   { Write-Host " ok $m" -ForegroundColor Green }
function Warn($m) { Write-Host "warn $m" -ForegroundColor Yellow }
function Test-Cmd($n) { [bool](Get-Command $n -ErrorAction SilentlyContinue) }
function Test-Admin {
  ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Add-DockerToPath {
  $p = Join-Path $env:ProgramFiles 'Docker\Docker\resources\bin'
  if ((Test-Path $p) -and ($env:Path -notlike "*$p*")) { $env:Path = "$p;$env:Path" }
}
function Test-DockerDaemon { try { $null = & docker info 2>$null; return ($LASTEXITCODE -eq 0) } catch { return $false } }
function Test-Compose      { try { $null = & docker compose version 2>$null; return ($LASTEXITCODE -eq 0) } catch { return $false } }
function Pause-IfElevated  { if ($Elevated) { Read-Host 'Press Enter to close this window' | Out-Null } }

try {
  Add-DockerToPath
  if ((Test-Cmd docker) -and (Test-Compose)) {
    Ok "Docker $((& docker --version) -replace 'Docker version ','' -replace ',.*','') and Compose $((& docker compose version --short)) already installed - skipping install"
  } else {
    Log 'Docker Desktop not found - installing'
    if (-not (Test-Admin)) {
      Log 'Administrator rights are needed to install; relaunching elevated (accept the UAC prompt)'
      $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", '-Elevated')
      if ($OnlyThis) { $argList += '-OnlyThis' }
      if ($InstallOnly) { $argList += '-InstallOnly' }
      Start-Process -FilePath 'powershell.exe' -ArgumentList $argList -Verb RunAs -Wait
      exit $LASTEXITCODE
    }

    # Docker Desktop's default backend needs WSL 2.
    $wslOk = $false
    try { $null = & wsl --status 2>$null; $wslOk = ($LASTEXITCODE -eq 0) } catch { }
    if (-not $wslOk) {
      Log 'Enabling WSL 2 (required by Docker Desktop)'
      & wsl --install --no-distribution
      Warn 'WSL was just enabled. Restart Windows, then run this script again to finish the Docker install.'
      Pause-IfElevated
      exit 3
    }

    if (Test-Cmd winget) {
      Log 'Installing Docker Desktop with winget'
      & winget install -e --id Docker.DockerDesktop --accept-package-agreements --accept-source-agreements --silent
      if ($LASTEXITCODE -ne 0) { throw "winget failed with exit code $LASTEXITCODE" }
    } else {
      Log 'winget not available - downloading the Docker Desktop installer'
      $installer = Join-Path $env:TEMP 'DockerDesktopInstaller.exe'
      Invoke-WebRequest -Uri 'https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe' -OutFile $installer -UseBasicParsing
      $proc = Start-Process -FilePath $installer -ArgumentList 'install', '--quiet', '--accept-license' -Wait -PassThru
      if ($proc.ExitCode -ne 0) { throw "Docker installer failed with exit code $($proc.ExitCode)" }
      Remove-Item $installer -ErrorAction SilentlyContinue
    }
    Add-DockerToPath
    if (-not (Test-Cmd docker)) { throw "Docker installed but 'docker' is not on PATH yet. Open a new terminal and re-run." }
    Ok 'Docker Desktop installed'
  }

  if ($InstallOnly) { if (-not (Test-Compose)) { throw 'docker compose is still unavailable' }; Ok 'Install-only requested - done'; Pause-IfElevated; exit 0 }

  if (-not (Test-DockerDaemon)) {
    $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    if (Test-Path $exe) { Log 'Starting Docker Desktop (first launch can take a minute)'; Start-Process $exe }
    else { throw 'Docker Desktop is installed but could not be located. Start it manually and re-run.' }
  }
  Log 'Waiting for the Docker daemon'
  $ready = $false
  for ($i = 0; $i -lt 150; $i++) { if (Test-DockerDaemon) { $ready = $true; break }; Start-Sleep -Seconds 2 }
  if (-not $ready) { throw 'Docker daemon did not become ready. Open Docker Desktop, accept any prompts, then re-run.' }
  Ok 'Docker daemon is running'

  # Projects: this one, plus sibling "erp" / "erp2" folders when present.
  $projects = @($Root)
  if (-not $OnlyThis) {
    $parent = Split-Path $Root -Parent
    foreach ($n in 'erp', 'erp2') {
      $d = Join-Path $parent $n
      if ((Test-Path (Join-Path $d 'docker-compose.yml')) -and ((Resolve-Path $d).Path -ne $Root)) { $projects += (Resolve-Path $d).Path }
    }
  }

  $summary = @()
  foreach ($dir in $projects) {
    $name = Split-Path $dir -Leaf
    Log "Building and starting '$name' (first run downloads images; a few minutes)"
    Push-Location $dir
    try {
      & docker compose up -d --build
      if ($LASTEXITCODE -ne 0) { throw "docker compose up failed for $name" }
      $portLine = (& docker compose port frontend 80 2>$null | Select-Object -First 1)
      if ($portLine -match ':(\d+)$') {
        $url = "http://localhost:$($Matches[1])"
        Write-Host "    waiting for $url " -NoNewline
        $up = $false
        for ($i = 0; $i -lt 90; $i++) {
          try { $null = Invoke-WebRequest -Uri "$url/api/health" -UseBasicParsing -TimeoutSec 3; $up = $true; break } catch { Write-Host '.' -NoNewline; Start-Sleep -Seconds 2 }
        }
        Write-Host ''
        if ($up) { Ok "$name is up: $url"; $summary += "  $name  ->  $url   (API docs: $url/docs)" }
        else { Warn "$name did not answer in time; check: docker compose logs (in $dir)" }
      }
    } finally { Pop-Location }
  }

  Write-Host "`nReady." -ForegroundColor Green
  $summary | ForEach-Object { Write-Host $_ }
  Write-Host "`n  Demo login (password for all demo accounts: Demo@Pass123!)"
  Write-Host '    admin@example.com  |  manager.us.ar@example.com  |  user.eu.pri@example.com'
  Pause-IfElevated
} catch {
  Write-Host "error $($_.Exception.Message)" -ForegroundColor Red
  Pause-IfElevated
  exit 1
}
