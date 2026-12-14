# ClappeReal V1: videodan gövde animasyonu. Editörü açar, akışı çalıştırır, bitince kapatır.
# Kullanım: .\scripts\run-v1.ps1 -Video C:\klipler\sahne.mp4
param(
    [Parameter(Mandatory = $true)][string]$Video,
    [string]$Target = "",
    [string]$Engine = $(if ($env:UE_5_9_ROOT) { $env:UE_5_9_ROOT } else { Join-Path $HOME "Epic Games\UE_5.9" })
)
$ErrorActionPreference = "Stop"
$project = Join-Path $PSScriptRoot "..\unreal\ClappeRealV1\ClappeRealV1.uproject" | Resolve-Path
$editor = Join-Path $Engine "Engine\Binaries\Win64\UnrealEditor.exe"
$result = Join-Path (Split-Path $project) "Saved\ClappeReal\last_run.json"

if (-not (Test-Path $editor)) { Write-Error "Unreal Editor bulunamadı: $editor (-Engine ile yolu ver)"; exit 1 }
if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) {
    Write-Error "Unreal Editor zaten açık. Kapatıp tekrar dene ya da editörde: py clappereal_v1.py --video `"$Video`""; exit 1
}
$videoPath = (Resolve-Path $Video).Path.Replace("\", "/")
Remove-Item $result -ErrorAction SilentlyContinue
# Editör önceki oturumda zorla kapandıysa "Paketleri Geri Yükle" penceresi açılır ve akış bekler; bunu atla.
Remove-Item (Join-Path (Split-Path $project) "Saved\Autosaves\PackageRestoreData.json") -ErrorAction SilentlyContinue

# İsteği bırak; projenin init_unreal.py'si editör açılınca okur, akışı başlatır, bitince editörü kapatır.
# (-ExecutePythonScript olmaz: UE 5.9 betik döner dönmez editörü kapatıyor.)
$request = Join-Path (Split-Path $project) "Saved\ClappeReal\request.json"
New-Item -ItemType Directory -Force (Split-Path $request) | Out-Null
@{ video = $videoPath; target = $Target } | ConvertTo-Json | Set-Content $request -Encoding UTF8

Write-Host "ClappeReal: $videoPath işleniyor (gövde çözümü birkaç dakika sürebilir)..."
Start-Process $editor -ArgumentList "`"$project`"" -Wait
Remove-Item $request -ErrorAction SilentlyContinue

if (-not (Test-Path $result)) { Write-Error "Sonuç dosyası oluşmadı; editör günlüğüne bak: Saved\Logs\ClappeRealV1.log"; exit 1 }
$r = Get-Content $result -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $r.ok) { Write-Error "ClappeReal: $($r.error)"; exit 1 }
foreach ($w in $r.warnings) { Write-Warning $w }
Write-Host "Bitti. Animasyon: $($r.animation)"
Write-Host "Karşılaştırma: $($r.level) level'ını aç, $($r.sequence) sequence'ını oynat."
exit 0
