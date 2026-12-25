$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
./build.ps1
dotnet publish src/WindowsVision.csproj -c Release -r win-x64 --self-contained true -p:UseSharedCompilation=false -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -p:EnableCompressionInSingleFile=true -p:DebugType=none -o dist/runtime
if($LASTEXITCODE){throw 'Portable build failed'}
# Freefall launches its RTC peer from the same on-disk directory.
New-Item -ItemType Directory -Force -Path 'dist\runtime\freefall' | Out-Null
Copy-Item -Path 'freefall\*' -Destination 'dist\runtime\freefall' -Force
