# Shared by run-*.ps1 for -KeepOpen: the plugin's "Restart editor" runs. The user's editor is closing for stage 1;
# whatever happens next, their editor is started again on their project, with an error request if the run failed.

function Wait-EditorClosed([int]$Seconds = 120) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while (Get-Process UnrealEditor -ErrorAction SilentlyContinue) {
        if ((Get-Date) -gt $deadline) { return $false }
        Start-Sleep -Seconds 1
    }
    return $true
}

function Write-ErrorRequest([string]$Message, [string]$Request) {
    New-Item -ItemType Directory -Force (Split-Path $Request) | Out-Null
    @{ error = $Message; keep_open = $true } | ConvertTo-Json | Set-Content -LiteralPath $Request -Encoding UTF8
}

# Report the failure in the user's editor and end the script.
function Stop-KeepOpen([string]$Message, [string]$Editor, [string]$Project, [string]$Request) {
    Write-Warning $Message
    Write-ErrorRequest $Message $Request
    Start-Process $Editor -ArgumentList "`"$Project`""
    exit 1
}

# If this script ends without starting the editor (its console was closed, or it crashed), a hidden watcher does.
function Start-EditorWatchdog([string]$Editor, [string]$Project, [string]$Request) {
    $q = { param($s) "'" + ($s -replace "'", "''") + "'" }
    $message = "ClappeReal stopped before it finished (was its console window closed?)"
    $cmd = "Wait-Process -Id $PID -ErrorAction SilentlyContinue; " +
        "if (-not (Get-Process UnrealEditor -ErrorAction SilentlyContinue)) { " +
        "if (-not (Test-Path -LiteralPath $(& $q $Request))) { " +
        "@{ error = $(& $q $message); keep_open = `$true } | ConvertTo-Json | Set-Content -LiteralPath $(& $q $Request) -Encoding UTF8 }; " +
        "Start-Process $(& $q $Editor) -ArgumentList $(& $q "`"$Project`"") }"
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cmd))
    Start-Process powershell -WindowStyle Hidden -ArgumentList "-NoProfile -EncodedCommand $encoded" | Out-Null
}
