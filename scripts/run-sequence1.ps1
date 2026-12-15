# ClappeReal Sequence 1: an editable Unreal blockout (floor, walls, openings, furniture) and the film camera from a video.
# Stage 1 (scene\, GPU models) writes scene.json; stage 2 opens the editor, builds the level and closes it.
# Usage: .\scripts\run-sequence1.ps1 -Video C:\clips\room.mp4
param(
    [Parameter(Mandatory = $true)][string]$Video,
    [int]$Frames = 12,
    [string]$Engine = $(if ($env:UE_5_9_ROOT) { $env:UE_5_9_ROOT } else { Join-Path $HOME "Epic Games\UE_5.9" }),
    [string]$Python  # default: scene\.venv next to this script
)
$ErrorActionPreference = "Stop"
# $PSScriptRoot is empty in param defaults when the script is started from another script
if (-not $Python) { $Python = Join-Path $PSScriptRoot "..\scene\.venv\Scripts\python.exe" }
$project = Join-Path $PSScriptRoot "..\unreal\ClappeReal\ClappeReal.uproject" | Resolve-Path
$editor = Join-Path $Engine "Engine\Binaries\Win64\UnrealEditor.exe"
$saved = Join-Path (Split-Path $project) "Saved\ClappeReal"
$result = Join-Path $saved "last_run.json"

if (-not (Test-Path $editor)) { Write-Error "Unreal Editor not found: $editor (pass its path with -Engine)"; exit 1 }
if (-not (Test-Path $Python)) { Write-Error "Scene Python not found: $Python (set it up as in scene\README.md, or pass -Python)"; exit 1 }
if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) {
    Write-Error "Unreal Editor is running. Close it and retry: stage 1 needs the whole GPU."; exit 1
}
# -LiteralPath: a name such as take[1].mp4 is a file name, not a wildcard.
$videoPath = (Resolve-Path -LiteralPath $Video).Path.Replace("\", "/")
$stem = ([IO.Path]::GetFileNameWithoutExtension($videoPath) -replace "[^A-Za-z0-9]+", "_").Trim("_")
if (-not $stem) { $stem = "video" }
$time = Get-Date -Format "yyyyMMdd_HHmmss"  # the Unreal run folder gets the same name: <stem>_<time>_scene
$out = Join-Path $saved "${stem}_${time}_scene"

Write-Host "ClappeReal Sequence 1: reading the room from $videoPath (about 2 minutes)..."
$ErrorActionPreference = "Continue"  # model loading writes warnings to stderr; the exit code decides
& $Python -m clappereal_scene $videoPath $out --frames $Frames
$code = $LASTEXITCODE
$ErrorActionPreference = "Stop"
$stage1 = Join-Path $out "result.json"
if ($code -ne 0) {
    if (Test-Path -LiteralPath $stage1) {
        $s1 = Get-Content -LiteralPath $stage1 -Raw -Encoding UTF8 | ConvertFrom-Json
        Write-Error "ClappeReal: $($s1.error)"
    } else { Write-Error "ClappeReal: stage 1 failed (exit $code)" }
    exit 1
}

Remove-Item $result -ErrorAction SilentlyContinue
# If the editor was killed last time, a "Restore Packages" dialog would block the unattended run; skip it.
Remove-Item (Join-Path (Split-Path $project) "Saved\Autosaves\PackageRestoreData.json") -ErrorAction SilentlyContinue
# Leave a request; the project's init_unreal.py reads it on startup, builds the level and closes the editor.
$request = Join-Path $saved "request.json"
@{ video = $videoPath; scene = (Join-Path $out "scene.json").Replace("\", "/"); result = $stage1.Replace("\", "/"); time = $time } |
    ConvertTo-Json | Set-Content $request -Encoding UTF8

Write-Host "ClappeReal Sequence 1: building the level in Unreal..."
Start-Process $editor -ArgumentList "`"$project`"" -Wait
Remove-Item $request -ErrorAction SilentlyContinue

if (-not (Test-Path $result)) { Write-Error "No result file was written; see the editor log: Saved\Logs\ClappeReal.log"; exit 1 }
$r = Get-Content $result -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $r.ok) { Write-Error "ClappeReal: $($r.error)"; exit 1 }
foreach ($w in $r.warnings) { Write-Warning $w }
$steps = ($r.timings_s.PSObject.Properties | ForEach-Object { "$($_.Name) $($_.Value) s" }) -join ", "
Write-Host "Done in $($r.total_s) s ($steps). History: Saved\ClappeReal\runs.jsonl"
Write-Host "Open the $($r.level) level and play the $($r.sequence) sequence. Stage 1 files: $out"
exit 0
