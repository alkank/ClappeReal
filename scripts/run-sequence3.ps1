# ClappeReal Sequence 3: body animation from video. Opens the editor, runs the pipeline, closes it when done.
# Usage: .\scripts\run-sequence3.ps1 -Video C:\clips\scene.mp4
param(
    [Parameter(Mandatory = $true)][string]$Video,
    [string]$Target = "",
    [string]$Engine = $(if ($env:UE_5_9_ROOT) { $env:UE_5_9_ROOT } else { Join-Path $HOME "Epic Games\UE_5.9" })
)
$ErrorActionPreference = "Stop"
$project = Join-Path $PSScriptRoot "..\unreal\ClappeRealV1\ClappeRealV1.uproject" | Resolve-Path
$editor = Join-Path $Engine "Engine\Binaries\Win64\UnrealEditor.exe"
$result = Join-Path (Split-Path $project) "Saved\ClappeReal\last_run.json"

if (-not (Test-Path $editor)) { Write-Error "Unreal Editor not found: $editor (pass its path with -Engine)"; exit 1 }
if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) {
    Write-Error "Unreal Editor is already running. Close it and retry, or run in the editor: py clappereal_sequence3.py --video `"$Video`""; exit 1
}
$videoPath = (Resolve-Path $Video).Path.Replace("\", "/")
Remove-Item $result -ErrorAction SilentlyContinue
# If the editor was killed last time, a "Restore Packages" dialog would block the unattended run; skip it.
Remove-Item (Join-Path (Split-Path $project) "Saved\Autosaves\PackageRestoreData.json") -ErrorAction SilentlyContinue

# Leave a request; the project's init_unreal.py reads it on startup, runs the pipeline and closes the editor.
# (-ExecutePythonScript won't do: UE 5.9 closes the editor as soon as the script returns.)
$request = Join-Path (Split-Path $project) "Saved\ClappeReal\request.json"
New-Item -ItemType Directory -Force (Split-Path $request) | Out-Null
@{ video = $videoPath; target = $Target } | ConvertTo-Json | Set-Content $request -Encoding UTF8

Write-Host "ClappeReal: processing $videoPath (the body solve may take a few minutes)..."
Start-Process $editor -ArgumentList "`"$project`"" -Wait
Remove-Item $request -ErrorAction SilentlyContinue

if (-not (Test-Path $result)) { Write-Error "No result file was written; see the editor log: Saved\Logs\ClappeRealV1.log"; exit 1 }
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
