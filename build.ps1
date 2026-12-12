$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = if (Test-Path '.venv\Scripts\python.exe') {'.venv\Scripts\python.exe'} else {'python'}
& $python -m unittest discover -v
if ($LASTEXITCODE) { throw 'Tests failed' }
$version = (Get-Content -LiteralPath version.txt -Raw).Trim()
$base = "Book Podcasts $version"
$folder = Join-Path 'dist' $base
if (Test-Path -LiteralPath $folder) { throw "Preserve the existing build. Move $folder before rebuilding." }
New-Item -ItemType Directory -Force build | Out-Null
& $python -m PyInstaller --log-level WARN --windowed --onedir --noupx --name $base --specpath build --workpath build\work --distpath dist --add-data "$PSScriptRoot\voice.ps1;." --add-data "$PSScriptRoot\speak.ps1;." --add-data "$PSScriptRoot\version.txt;." "$PSScriptRoot\app.py"
if ($LASTEXITCODE) {throw 'Packaging failed'}
Copy-Item -LiteralPath README.md,NOTICE.txt -Destination $folder
$exe = Join-Path $folder "$base.exe"
$p = Start-Process -FilePath $exe -ArgumentList '--smoke-test' -WindowStyle Hidden -PassThru
if (!$p.WaitForExit(60000) -or $p.ExitCode -ne 0) { throw 'Packaged app check failed' }
$zip = Join-Path (Resolve-Path 'dist').Path "$base.zip"
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory((Resolve-Path $folder).Path,$zip,[IO.Compression.CompressionLevel]::Optimal,$true)
Write-Output $zip
