$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
dotnet publish src/WindowsVision.csproj -c Release --no-self-contained -p:UseAppHost=true -p:UseSharedCompilation=false -o bin
if ($LASTEXITCODE) {throw "publish failed"}

