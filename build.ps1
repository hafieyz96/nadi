# Builds Nadi into dist\Nadi. Needs Windows 11, Python in build\venv and the WebView2 package in build\nuget (see README.md).
param([switch]$HostOnly)
$ErrorActionPreference='Stop'
# Setup: python -m venv build\venv; build\venv\Scripts\pip install -r requirements.txt
Set-Location $PSScriptRoot
$net="$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319"
$wv='build\nuget\wv2'
$out='dist\Nadi'
New-Item -ItemType Directory -Force $out | Out-Null
Copy-Item "$wv\lib\net462\Microsoft.Web.WebView2.Core.dll","$wv\lib\net462\Microsoft.Web.WebView2.WinForms.dll","$wv\runtimes\win-x64\native\WebView2Loader.dll" $out
Copy-Item "$wv\LICENSE.txt" "$out\WebView2-LICENSE.txt"
$meta="$env:WINDIR\System32\WinMetadata"
& "$net\csc.exe" -nologo -optimize -target:winexe -platform:x64 "-out:$out\Nadi.exe" -win32icon:host\nadi.ico -win32manifest:host\app.manifest `
  "-r:$out\Microsoft.Web.WebView2.Core.dll" "-r:$out\Microsoft.Web.WebView2.WinForms.dll" -r:System.Web.Extensions.dll `
  "-r:$net\System.Runtime.dll" "-r:$net\System.Runtime.WindowsRuntime.dll" "-r:$net\System.Runtime.InteropServices.WindowsRuntime.dll" `
  "-r:$meta\Windows.Foundation.winmd" "-r:$meta\Windows.Media.winmd" "-r:$meta\Windows.Storage.winmd" host\Nadi.cs
if($LASTEXITCODE){throw 'Nadi.exe was not built'}
& "$net\csc.exe" -nologo -optimize -platform:x64 "-out:$out\Spectrum.exe" host\Spectrum.cs
if($LASTEXITCODE){throw 'Spectrum.exe was not built'}
if($HostOnly){return}
& build\venv\Scripts\pyinstaller.exe --noconfirm --clean --log-level ERROR --console --name engine --distpath $out --workpath build\work --specpath build `
  --add-data "$PSScriptRoot\web;web" --add-data "$PSScriptRoot\engine\Styles.txt;." --paths engine --exclude-module tkinter --exclude-module numpy engine\engine.py
if($LASTEXITCODE){throw 'The engine was not built'}
# One file for other PCs: the setup program with everything inside.
$zip='build\app.zip'
if(Test-Path $zip){Remove-Item $zip}
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory("$PSScriptRoot\$out","$PSScriptRoot\$zip")
& "$net\csc.exe" -nologo -optimize -target:winexe -platform:anycpu "-out:dist\NadiSetup.exe" -win32icon:host\nadi.ico -win32manifest:host\app.manifest `
  "-resource:$zip,app.zip" -r:System.IO.Compression.dll -r:System.IO.Compression.FileSystem.dll -r:Microsoft.CSharp.dll host\Setup.cs
if($LASTEXITCODE){throw 'NadiSetup.exe was not built'}
