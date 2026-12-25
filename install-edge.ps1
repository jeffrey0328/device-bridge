$ErrorActionPreference='Stop'
& "$PSScriptRoot/dist/runtime/WindowsVision.exe" --install-browser edge
if($LASTEXITCODE){throw 'Registration failed'}
