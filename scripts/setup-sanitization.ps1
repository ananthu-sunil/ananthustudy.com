[CmdletBinding()]
param([string]$Base = (Join-Path $HOME 'AnanthuSanitization'))
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $root = (Get-Location).Path
    $full = [IO.Path]::GetFullPath($Base)
    if ($full.Equals($root,[StringComparison]::OrdinalIgnoreCase) -or $full.StartsWith("$root\",[StringComparison]::OrdinalIgnoreCase)) {
        throw 'Choose a private absolute -Base outside this checkout.'
    }
    for ($parent = [IO.DirectoryInfo]::new($full); $null -ne $parent; $parent = $parent.Parent) {
        if ($parent.Exists -and ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Choose a local directory without links or junctions.'
        }
    }
    $envDir = Join-Path $full 'sanitize-venv'
    $python = Join-Path $envDir 'Scripts\python.exe'
    if (!(Test-Path $python)) {
        if (Test-Path $envDir) { throw 'Choose a fresh -Base. Existing directory is incomplete.' }
        $exe = $null
        if (Get-Command py -ErrorAction SilentlyContinue) {
            foreach ($v in @('-3.13','-3.12')) {
                $candidate = & py $v -c "import sys;print(sys.executable)" 2>$null
                if (!$LASTEXITCODE) { $exe = $candidate; break }
            }
        }
        if (!$exe -and (Get-Command python -ErrorAction SilentlyContinue)) {
            $exe = & python -c "import sys;print(sys.executable)"
        }
        if (!$exe) { throw 'Install Python 3.13 or 3.12 with venv, then retry.' }
        & $exe -c "import sys;sys.exit(sys.version_info[:2] not in [(3,12),(3,13)])"
        if ($LASTEXITCODE) { throw 'Python 3.13 or 3.12 required.' }
        & $exe -m venv $envDir
        if ($LASTEXITCODE) { throw 'Could not create the private environment.' }
    }
    & $python -m pip install -r sanitize_tool/requirements.txt
    if ($LASTEXITCODE) { throw 'Check internet access during setup and Python version.' }
    & $python -m sanitize_tool doctor
    if ($LASTEXITCODE) { throw 'Check pinned packages and venv permissions.' }
    if (!(Get-Command tesseract -ErrorAction SilentlyContinue)) {
        Write-Host 'Optional OCR disabled. Install Tesseract 5 with English data for OCR hints.'
    }
    Write-Host "Use & '$python' -m sanitize_tool inspect --input PATH"
} finally { Pop-Location }
