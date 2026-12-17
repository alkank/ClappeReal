# ClappeReal Sequence 3: body animation from video. Opens the editor, runs the pipeline, closes it when done.
# Usage: .\scripts\run-sequence3.ps1 -Video C:\clips\scene.mp4
param(
    [Parameter(Mandatory = $true)][string]$Video,
    [string]$Target = "",
    [string]$Engine = $(if ($env:UE_5_9_ROOT) { $env:UE_5_9_ROOT } else { Join-Path $HOME "Epic Games\UE_5.9" }),
    [string]$Project,  # default: the sample project unreal\ClappeReal
    [int]$EditorPid,  # with -KeepOpen: the plugin's editor, waited on until it closes
    [switch]$KeepOpen  # the plugin's restart path: wait for the editor to close, then reopen it on -Project
)
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "keep-open.ps1")
$project = if ($Project) { (Resolve-Path -LiteralPath $Project).Path } else {
    (Join-Path $PSScriptRoot "..\unreal\ClappeReal\ClappeReal.uproject" | Resolve-Path).Path }
$editor = Join-Path $Engine "Engine\Binaries\Win64\UnrealEditor.exe"
$result = Join-Path (Split-Path $project) "Saved\ClappeReal\last_run.json"
$request = Join-Path (Split-Path $project) "Saved\ClappeReal\request.json"

if ($KeepOpen) {  # the user's editor is closing: from here on every failure must reach them
    if (-not (Test-Path $editor)) { Stop-KeepOpenConsole "Unreal Editor not found: $editor" }
    if (-not (Wait-EditorClosed $EditorPid)) { Stop-KeepOpenConsole "Unreal Editor did not close; nothing was run." }
    Start-EditorWatchdog $editor $project $request
} else {
    if (-not (Test-Path $editor)) { Write-Error "Unreal Editor not found: $editor (pass its path with -Engine)"; exit 1 }
    if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) {
        Write-Error "Unreal Editor is already running. Close it and retry, or run in the editor: py clappereal_sequence3.py --video `"$Video`""; exit 1
    }
}
if ($KeepOpen -and -not (Test-Path -LiteralPath $Video)) { Stop-KeepOpen "ClappeReal: video not found: $Video" $editor $project $request }
$videoPath = (Resolve-Path -LiteralPath $Video).Path.Replace("\", "/")
Remove-Item $result -ErrorAction SilentlyContinue
# If the editor was killed last time, a "Restore Packages" dialog would block the unattended run; skip it.
if (-not $KeepOpen) {  # never touch the recovery data of a user's own editor session
    Remove-Item (Join-Path (Split-Path $project) "Saved\Autosaves\PackageRestoreData.json") -ErrorAction SilentlyContinue
}

# Leave a request; the project's init_unreal.py reads it on startup, runs the pipeline and closes the editor.
# (-ExecutePythonScript won't do: UE 5.9 closes the editor as soon as the script returns.)
New-Item -ItemType Directory -Force (Split-Path $request) | Out-Null
@{ video = $videoPath; target = $Target; keep_open = [bool]$KeepOpen } | ConvertTo-Json | Set-Content -LiteralPath $request -Encoding UTF8

Write-Host "ClappeReal: processing $videoPath (the body solve may take a few minutes)..."
if ($KeepOpen) {  # the editor builds the level, composes the cover and shows the summary itself
    Start-UserEditor $editor $project $request
    Write-Host "Unreal Editor is starting; it opens the finished level when it is built."
    exit 0
}
Start-Process $editor -ArgumentList "`"$project`"" -Wait
Remove-Item $request -ErrorAction SilentlyContinue

if (-not (Test-Path $result)) { Write-Error "No result file was written; see the editor log: Saved\Logs\ClappeReal.log"; exit 1 }
$r = Get-Content $result -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $r.ok) { Write-Error "ClappeReal: $($r.error)"; exit 1 }
foreach ($w in $r.warnings) { Write-Warning $w }
Write-Host "Done. Animation: $($r.animation)"
if ($r.timings_s) {
    $steps = ($r.timings_s.PSObject.Properties | ForEach-Object { "$($_.Name) $($_.Value) s" }) -join ", "
    Write-Host "Took $($r.total_s) s ($steps). History: Saved\ClappeReal\runs.jsonl"
}
Write-Host "To compare: open the $($r.level) level and play the $($r.sequence) sequence."
exit 0
