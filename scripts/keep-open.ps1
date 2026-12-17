# Shared by run-*.ps1 for -KeepOpen: the plugin's "Restart editor" runs. The user's editor is closing for stage 1;
# whatever happens next, their editor is started again on their project, with an error request if the run failed.

# Wait for the plugin's editor (its process id) to exit; without an id, for every Unreal Editor.
function Wait-EditorClosed([int]$EditorPid, [int]$Seconds = 120) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ($(if ($EditorPid) { Get-Process -Id $EditorPid -ErrorAction SilentlyContinue }
             else { Get-Process UnrealEditor -ErrorAction SilentlyContinue })) {
        if ((Get-Date) -gt $deadline) { return $false }
        Start-Sleep -Seconds 1
    }
    return $true
}

function Write-ErrorRequest([string]$Message, [string]$Request) {
    New-Item -ItemType Directory -Force (Split-Path $Request) | Out-Null
    @{ error = $Message; keep_open = $true } | ConvertTo-Json | Set-Content -LiteralPath $Request -Encoding UTF8
}

# Tells the watchdog the editor was started.
function Get-StartedMarker([string]$Request) { Join-Path (Split-Path $Request) "editor_started" }

function Start-UserEditor([string]$Editor, [string]$Project, [string]$Request) {
    New-Item -ItemType Directory -Force (Split-Path $Request) | Out-Null
    Set-Content -LiteralPath (Get-StartedMarker $Request) -Value $PID
    Start-Process $Editor -ArgumentList "`"$Project`""
}

# Report the failure in the user's editor and end the script.
function Stop-KeepOpen([string]$Message, [string]$Editor, [string]$Project, [string]$Request) {
    Write-Warning $Message
    Write-ErrorRequest $Message $Request
    Start-UserEditor $Editor $Project $Request
    exit 1
}

# A failure before the editor can be started again: keep this console open so the message is read.
function Stop-KeepOpenConsole([string]$Message) {
    Write-Warning "ClappeReal: $Message"
    Read-Host "Start Unreal Editor again yourself. Press Enter to close this window" | Out-Null
    exit 1
}

# If this script ends without starting the editor (its console was closed, or it crashed), a hidden watcher does.
function Start-EditorWatchdog([string]$Editor, [string]$Project, [string]$Request) {
    $q = { param($s) "'" + ($s -replace "'", "''") + "'" }
    $marker = Get-StartedMarker $Request
    Remove-Item -LiteralPath $marker -ErrorAction SilentlyContinue
    $markerArg = & $q $marker
    $requestArg = & $q $Request
    $messageArg = & $q "ClappeReal stopped before it finished (was its console window closed?)"
    $editorArg = & $q $Editor
    $projectArg = & $q "`"$Project`""
    $cmd = "Wait-Process -Id $PID -ErrorAction SilentlyContinue; " +
        "if (Test-Path -LiteralPath $markerArg) { Remove-Item -LiteralPath $markerArg } else { " +
        "if (-not (Test-Path -LiteralPath $requestArg)) { New-Item -ItemType Directory -Force (Split-Path $requestArg) | Out-Null; " +
        "@{ error = $messageArg; keep_open = `$true } | ConvertTo-Json | Set-Content -LiteralPath $requestArg -Encoding UTF8 }; " +
        "Start-Process $editorArg -ArgumentList $projectArg }"
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cmd))
    Start-Process powershell -WindowStyle Hidden -ArgumentList "-NoProfile -EncodedCommand $encoded" | Out-Null
}
