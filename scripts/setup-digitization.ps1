<#
.SYNOPSIS
  Sets up the isolated Windows environment for the exam digitization tool.

.DESCRIPTION
  Works in Windows PowerShell 5.1 and later. Needs no administrator rights.
  It does not change the execution policy or the persistent PATH, and it
  downloads no fonts. Environment variables are set for this process only.

  Steps: find Python 3.13 or 3.12, create a virtual environment outside the
  repository, install the pinned requirements and Playwright Chromium, look for
  Tesseract and its trained data, create the private font directory and list
  the required font files, then run the doctor.

.PARAMETER Root
  Private working root. The venv goes to <Root>\venv and fonts to <Root>\fonts.
  Default: $HOME\ExamReview

.PARAMETER Python
  Optional explicit path to a Python 3.13 or 3.12 interpreter.

.PARAMETER Bilingual
  Also require the Malayalam trained data (mal) and run the doctor with
  --question-languages en,ml.

.PARAMETER Check
  Dry run. Reports what would happen and the status of Tesseract and fonts.
  Creates no directory and installs nothing.

.EXAMPLE
  powershell -NoProfile -File scripts\setup-digitization.ps1 -Check
  powershell -NoProfile -File scripts\setup-digitization.ps1
#>
[CmdletBinding()]
param(
    [string]$Root = (Join-Path $HOME 'ExamReview'),
    [string]$Python = '',
    [switch]$Bilingual,
    [switch]$Check
)

$ErrorActionPreference = 'Stop'
$script:Problems = 0

function Write-Step([string]$Text) { Write-Host ''; Write-Host "== $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "   [ok]   $Text" -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host "   [warn] $Text" -ForegroundColor Yellow; $script:Problems++ }

# Runs a native command; returns its exit code. Output streams to the console.
function Invoke-Native([string]$Exe, [string[]]$Arguments) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $Exe @Arguments 2>&1 | ForEach-Object { Write-Host "   $_" }
        return $LASTEXITCODE
    }
    finally { $ErrorActionPreference = $previous }
}

# Runs a native command and returns its stdout text, or $null on failure.
function Get-NativeText([string]$Exe, [string[]]$Arguments) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $Exe @Arguments 2>$null
        if ($LASTEXITCODE -ne 0) { return $null }
        return (($out | ForEach-Object { "$_" }) -join "`n")
    }
    catch { return $null }
    finally { $ErrorActionPreference = $previous }
}

function Test-Supported([string]$Exe, [string[]]$Prefix) {
    # No embedded double quotes: Windows PowerShell 5.1 strips them for native commands.
    $code = 'import sys; print(sys.version_info[0], sys.version_info[1])'
    $text = Get-NativeText $Exe ($Prefix + @('-c', $code))
    if ($text) {
        $v = ($text.Trim() -replace '\s+', '.')
        if ($v -in @('3.13', '3.12')) { return $v }
    }
    return $null
}

function Find-Python {
    if ($Python) {
        if (-not (Test-Path -LiteralPath $Python)) { throw "Python not found at '$Python'." }
        $v = Test-Supported $Python @()
        if (-not $v) { throw "'$Python' is not Python 3.13 or 3.12." }
        return @{ Exe = $Python; Prefix = @(); Version = $v }
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($tag in '-3.13', '-3.12') {
            $v = Test-Supported 'py' @($tag)
            if ($v) { return @{ Exe = 'py'; Prefix = @($tag); Version = $v } }
        }
    }
    foreach ($name in 'python', 'python3') {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue
        if ($cmd) {
            $v = Test-Supported $cmd.Source @()
            if ($v) { return @{ Exe = $cmd.Source; Prefix = @(); Version = $v } }
        }
    }
    return $null
}

function Test-Inside([string]$Path, [string]$Parent) {
    $p = [System.IO.Path]::GetFullPath($Path).TrimEnd('\') + '\'
    $q = [System.IO.Path]::GetFullPath($Parent).TrimEnd('\') + '\'
    return $p.StartsWith($q, [System.StringComparison]::OrdinalIgnoreCase)
}

$RepoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$Root = [System.IO.Path]::GetFullPath($Root)
$VenvDir = Join-Path $Root 'venv'
$FontDir = Join-Path $Root 'fonts'
$Mode = 'en'
if ($Bilingual) { $Mode = 'en,ml' }

if ($Check) { Write-Host 'Check mode: nothing will be created or installed.' -ForegroundColor Yellow }

# 1. Paths
Write-Step 'Locations'
if (Test-Inside $VenvDir $RepoRoot) {
    throw "The venv path '$VenvDir' is inside the repository. Choose a -Root outside '$RepoRoot'."
}
if ((Split-Path $VenvDir -Leaf) -eq '.venv') {
    throw 'The venv must not be named .venv (reserved for the M4 environment).'
}
Write-Ok "Repository: $RepoRoot"
Write-Ok "Venv:       $VenvDir"
Write-Ok "Fonts:      $FontDir"

# 2. Python
Write-Step 'Python 3.13 or 3.12'
$py = Find-Python
if (-not $py) {
    Write-Warn 'Python 3.13 or 3.12 not found. Install it from https://www.python.org/downloads/ (per-user install, no admin) or pass -Python.'
    if (-not $Check) { throw 'Cannot continue without a supported Python.' }
}
else {
    Write-Ok "Python $($py.Version) via $($py.Exe) $($py.Prefix -join ' ')"
}

# 3. Venv, packages, Chromium
$VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
Write-Step 'Virtual environment and packages'
if ($Check) {
    if (Test-Path -LiteralPath $VenvPython) { Write-Ok 'Venv exists; it would be reused.' }
    else { Write-Ok "Would create the venv at $VenvDir." }
    Write-Ok 'Would run: pip install -r digitize_tool\requirements.txt and content_tool\qa.txt, then playwright install chromium.'
}
else {
    if (-not (Test-Path -LiteralPath $VenvPython)) {
        New-Item -ItemType Directory -Force -Path $Root | Out-Null
        $code = Invoke-Native $py.Exe ($py.Prefix + @('-m', 'venv', $VenvDir))
        if ($code -ne 0) { throw 'Creating the virtual environment failed.' }
        Write-Ok 'Venv created.'
    }
    else {
        $existing = Test-Supported $VenvPython @()
        if (-not $existing) { throw "The existing venv at '$VenvDir' is not Python 3.13 or 3.12. Remove it or choose another -Root." }
        Write-Ok "Venv reused (Python $existing)."
    }
    Push-Location $RepoRoot
    try {
        foreach ($req in 'digitize_tool\requirements.txt', 'content_tool\qa.txt') {
            if (-not (Test-Path -LiteralPath $req)) { throw "Missing $req in the repository." }
            $code = Invoke-Native $VenvPython @('-m', 'pip', 'install', '--disable-pip-version-check', '-r', $req)
            if ($code -ne 0) { throw "pip install -r $req failed." }
            Write-Ok "Installed $req"
        }
        $code = Invoke-Native $VenvPython @('-m', 'playwright', 'install', 'chromium')
        if ($code -ne 0) { throw 'playwright install chromium failed.' }
        Write-Ok 'Playwright Chromium installed.'
    }
    finally { Pop-Location }
}

# 4. Tesseract
Write-Step 'Tesseract OCR'
$tess = $null
$cmd = Get-Command tesseract -ErrorAction SilentlyContinue
if ($cmd) { $tess = $cmd.Source }
else {
    $candidates = @()
    foreach ($base in $env:ProgramFiles, ${env:ProgramFiles(x86)}, (Join-Path $env:LOCALAPPDATA 'Programs')) {
        if ($base) { $candidates += (Join-Path $base 'Tesseract-OCR\tesseract.exe') }
    }
    foreach ($c in $candidates) { if (Test-Path -LiteralPath $c) { $tess = $c; break } }
}
if (-not $tess) {
    Write-Warn 'Tesseract not found in PATH or the default install directory.'
    Write-Host '          Install it (for example the UB Mannheim build), then rerun this script.'
}
else {
    Write-Ok "Tesseract: $tess"
    $dir = Split-Path $tess -Parent
    if (-not ($env:Path -split ';' | Where-Object { $_ -eq $dir })) {
        $env:Path = "$dir;$env:Path"   # this process only; persistent PATH is untouched
        Write-Ok 'Added its folder to PATH for this session only.'
    }
    $listing = Get-NativeText $tess @('--list-langs')
    $have = @()
    if ($listing) {
        $have = @($listing -split "`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ -and $_ -notmatch 'List of' })
    }
    $need = @('eng', 'osd')
    if ($Bilingual) { $need += 'mal' }
    $missing = @($need | Where-Object { $have -notcontains $_ })
    if ($missing.Count -eq 0) { Write-Ok "Trained data present: $($need -join ', ')" }
    else {
        Write-Warn "Missing trained data: $($missing -join ', '). Copy <lang>.traineddata into the tessdata folder next to tesseract.exe."
    }
}

# 5. Fonts (private directory, no downloads)
Write-Step 'Fonts (not downloaded; place the files yourself)'
$fonts = @(
    @('LiberationSerif-Regular.ttf', 'SIL OFL 1.1 (Liberation Fonts)'),
    @('LiberationSerif-Bold.ttf', 'SIL OFL 1.1 (Liberation Fonts)'),
    @('LiberationSerif-Italic.ttf', 'SIL OFL 1.1 (Liberation Fonts)'),
    @('LiberationSerif-BoldItalic.ttf', 'SIL OFL 1.1 (Liberation Fonts)'),
    @('NotoSerifMalayalam-Regular.ttf', 'SIL OFL 1.1 (Noto Serif Malayalam)'),
    @('NotoSerifMalayalam-Bold.ttf', 'SIL OFL 1.1 (Noto Serif Malayalam)'),
    @('DejaVuSans.ttf', 'Bitstream Vera license (DejaVu Fonts)'),
    @('DejaVuMathTeXGyre.ttf', 'GUST Font License (DejaVu Math TeX Gyre)')
)
if (-not $Check) { New-Item -ItemType Directory -Force -Path $FontDir | Out-Null }
if (Test-Path -LiteralPath $FontDir) { Write-Ok "Directory: $FontDir" }
else { Write-Ok "Would create: $FontDir" }
foreach ($f in $fonts) {
    $present = Test-Path -LiteralPath (Join-Path $FontDir $f[0])
    if ($present) { Write-Ok ('{0}  [{1}]' -f $f[0], $f[1]) }
    else { Write-Warn ('missing {0}  [{1}]' -f $f[0], $f[1]) }
}
Write-Host '   Fonts are not committed or downloaded by this script. Do not substitute proprietary fonts.'

# 6. Process-scoped variables
$env:DIGITIZE_FONTS = $FontDir

# 7. Doctor
Write-Step 'Doctor'
if ($Check) {
    Write-Ok "Would run: $VenvPython -m digitize_tool doctor --question-languages $Mode"
}
else {
    Push-Location $RepoRoot
    try {
        $code = Invoke-Native $VenvPython @('-m', 'digitize_tool', 'doctor', '--question-languages', $Mode)
    }
    finally { Pop-Location }
    if ($code -eq 0) { Write-Ok 'Doctor passed.' }
    else { Write-Warn "Doctor reported failures (exit $code). Fix the items above and rerun." }
}

# 8. Next steps
Write-Step 'Next steps'
Write-Host '   Set these for each new PowerShell session (this script changed nothing permanently):'
Write-Host "     `$env:DIGITIZE_FONTS = '$FontDir'"
if ($tess) { Write-Host "     `$env:Path = '$(Split-Path $tess -Parent);' + `$env:Path" }
Write-Host "     & '$VenvPython' -m digitize_tool doctor --question-languages $Mode"
Write-Host "     & '$VenvPython' -m digitize_tool --help"
if ($script:Problems -gt 0) {
    Write-Host ''
    Write-Host "$($script:Problems) item(s) need attention (see [warn] above)." -ForegroundColor Yellow
}
if ($Check) { exit 0 }
if ($script:Problems -gt 0) { exit 2 }
exit 0
