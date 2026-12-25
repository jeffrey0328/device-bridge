$ErrorActionPreference='Stop'
& "$PSScriptRoot/WindowsVision.exe" --install-browser edge
if($LASTEXITCODE){throw 'Registration failed'}
