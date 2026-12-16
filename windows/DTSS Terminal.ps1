param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ExtraArgs
)

$Root = Split-Path -Parent $PSScriptRoot
$AppScript = Join-Path $Root "dtss_app.py"

if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 $AppScript @ExtraArgs
    exit $LASTEXITCODE
}

foreach ($cand in @("python", "python3")) {
    $cmd = Get-Command $cand -ErrorAction SilentlyContinue
    if ($cmd) {
        & $cmd.Source $AppScript @ExtraArgs
        exit $LASTEXITCODE
    }
}

Write-Error "Python 3 was not found in PATH. Install Python 3 from https://www.python.org/downloads/."
exit 1
