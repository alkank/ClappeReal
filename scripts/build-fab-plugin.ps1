# Builds the Fab upload: dist\fab\ClappeReal (the plugin, its C++ module and the stage-1 kit), checks that it
# compiles the way Fab will (RunUAT BuildPlugin, Win64) and zips the source plugin as dist\ClappeReal-<version>-fab.zip.
#   powershell -ExecutionPolicy Bypass -File scripts\build-fab-plugin.ps1 [-NoBuild]
param(
    [string]$Engine = $(if ($env:UE_5_9_ROOT) { $env:UE_5_9_ROOT } else { Join-Path $HOME "Epic Games\UE_5.9" }),
    [switch]$NoBuild  # zip without the compile check (Fab still compiles it on upload)
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$source = Join-Path $repo "unreal\ClappeReal\Plugins\ClappeReal"
$dist = Join-Path $repo "dist"
$plugin = Join-Path $dist "fab\ClappeReal"
$build = Join-Path $dist "fab-build"

function Copy-Tree([string]$From, [string]$To, [string[]]$SkipDirs) {
    # robocopy exit codes below 8 mean success
    robocopy $From $To /E /NFL /NDL /NJH /NJS /NP /XD @SkipDirs /XF *.pyc | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Copying $From failed (robocopy $LASTEXITCODE)" }
}

foreach ($old in @((Join-Path $dist "fab"), $build)) {
    if (Test-Path -LiteralPath $old) { Remove-Item -LiteralPath $old -Recurse -Force }
}
Get-ChildItem -LiteralPath $dist -Filter "ClappeReal-*-fab.zip" -ErrorAction SilentlyContinue | Remove-Item -Force

# The plugin as in the repo, without build output, caches and its tests
Copy-Tree $source $plugin @("Binaries", "Intermediate", "__pycache__", (Join-Path $source "Content\Python\tests"))

# The C++ module (unreal\fab) and its .uplugin entry: only the Fab copy is a code plugin
Copy-Tree (Join-Path $repo "unreal\fab\Source") (Join-Path $plugin "Source") @()
$upluginPath = Join-Path $plugin "ClappeReal.uplugin"
$uplugin = Get-Content -LiteralPath $upluginPath -Raw | ConvertFrom-Json
$modules = (Get-Content -LiteralPath (Join-Path $repo "unreal\fab\modules.json") -Raw | ConvertFrom-Json).Modules
$uplugin | Add-Member -NotePropertyName Modules -NotePropertyValue @($modules) -Force
[IO.File]::WriteAllText($upluginPath, ($uplugin | ConvertTo-Json -Depth 8), (New-Object Text.UTF8Encoding $false))
$version = $uplugin.VersionName

# The stage-1 kit that Set up stage 1 installs into %LOCALAPPDATA%\ClappeReal\stage1-<version>
$kit = Join-Path $plugin "Content\Stage1"
New-Item -ItemType Directory -Force (Join-Path $kit "scene"), (Join-Path $kit "scripts") | Out-Null
foreach ($f in @("pyproject.toml", "uv.lock", "README.md")) { Copy-Item (Join-Path $repo "scene\$f") (Join-Path $kit "scene") }
Copy-Tree (Join-Path $repo "scene\clappereal_scene") (Join-Path $kit "scene\clappereal_scene") @("__pycache__")
Get-ChildItem (Join-Path $repo "scripts") -Filter *.ps1 | Where-Object Name -ne "build-fab-plugin.ps1" |
    Copy-Item -Destination (Join-Path $kit "scripts")

# The plugin's own tests, from the repo
& python -m unittest discover -s (Join-Path $source "Content\Python\tests")
if ($LASTEXITCODE -ne 0) { throw "Plugin tests failed" }

if (-not $NoBuild) {
    & (Join-Path $Engine "Engine\Build\BatchFiles\RunUAT.bat") BuildPlugin "-Plugin=$upluginPath" "-Package=$build" `
        -TargetPlatforms=Win64 -Rocket
    if ($LASTEXITCODE -ne 0) { throw "RunUAT BuildPlugin failed ($LASTEXITCODE)" }
}

# Zip the source plugin with forward-slash entries under ClappeReal/
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$zipPath = Join-Path $dist "ClappeReal-$version-fab.zip"
$zip = [IO.Compression.ZipFile]::Open($zipPath, [IO.Compression.ZipArchiveMode]::Create)
try {
    $root = (Resolve-Path -LiteralPath (Split-Path $plugin)).Path.TrimEnd("\") + "\"
    Get-ChildItem -LiteralPath $plugin -Recurse -File | ForEach-Object {
        $entry = $_.FullName.Substring($root.Length).Replace("\", "/")
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $_.FullName, $entry, "Optimal") | Out-Null
    }
} finally { $zip.Dispose() }
"{0} ({1:N1} MB)" -f $zipPath, ((Get-Item $zipPath).Length / 1MB)
