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
  "-r:$meta\Windows.Foundation.winmd" "-r:$meta\Windows.ApplicationModel.winmd" "-r:$meta\Windows.Media.winmd" "-r:$meta\Windows.Storage.winmd" host\Nadi.cs
if($LASTEXITCODE){throw 'Nadi.exe was not built'}
& "$net\csc.exe" -nologo -optimize -platform:x64 "-out:$out\Spectrum.exe" host\Spectrum.cs host\Band.cs
if($LASTEXITCODE){throw 'Spectrum.exe was not built'}
if($HostOnly){return}
# The model that recognises sung words: 50 MB of download, once.
if(!(Test-Path build\ear\words.onnx)){& build\venv\Scripts\python.exe words\make.py build\ear build\whisper.tar.bz2;if($LASTEXITCODE){throw 'The model for words was not made'}}
& build\venv\Scripts\pyinstaller.exe --noconfirm --clean --log-level ERROR --console --name engine --distpath $out --workpath build\work --specpath build `
  --add-data "$PSScriptRoot\web;web" --add-data "$PSScriptRoot\engine\Styles.txt;." --add-data "$PSScriptRoot\build\ear;ear" --paths engine `
  --exclude-module tkinter --exclude-module onnx --exclude-module onnxruntime.transformers --exclude-module onnxruntime.tools --exclude-module onnxruntime.quantization engine\engine.py
if($LASTEXITCODE){throw 'The engine was not built'}
# The licences of everything inside.
New-Item -ItemType Directory -Force "$out\licenses" | Out-Null
$site='build\venv\Lib\site-packages'
Move-Item -Force "$out\WebView2-LICENSE.txt" "$out\licenses\WebView2.txt"
Copy-Item LICENSE "$out\licenses\Nadi.txt"
Copy-Item (Resolve-Path "$site\pillow-*.dist-info\licenses\LICENSE") "$out\licenses\Pillow.txt"
Copy-Item (Resolve-Path "$site\pyyaml-*.dist-info\licenses\LICENSE") "$out\licenses\PyYAML.txt"
Copy-Item (Resolve-Path "$site\pyinstaller-*.dist-info\licenses\COPYING.txt") "$out\licenses\PyInstaller.txt"
$base=& build\venv\Scripts\python.exe -c "import sys;print(sys.base_prefix)"
Copy-Item "$base\LICENSE.txt" "$out\licenses\Python.txt"
Copy-Item (Resolve-Path "$site\numpy-*.dist-info\licenses\LICENSE.txt") "$out\licenses\NumPy.txt"
Copy-Item "$site\onnxruntime\LICENSE" "$out\licenses\ONNX Runtime.txt"
Copy-Item "$site\onnxruntime\ThirdPartyNotices.txt" "$out\licenses\ONNX Runtime third parties.txt"
Copy-Item web\fonts\LICENSES.txt "$out\licenses\Fonts.txt"
Copy-Item words\LICENSES.txt "$out\licenses\Whisper.txt"
# One file for other PCs: the setup program with everything inside.
$zip='build\app.zip'
if(Test-Path $zip){Remove-Item $zip}
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory("$PSScriptRoot\$out","$PSScriptRoot\$zip")
& "$net\csc.exe" -nologo -optimize -target:winexe -platform:anycpu "-out:dist\NadiSetup.exe" -win32icon:host\nadi.ico -win32manifest:host\app.manifest `
  "-resource:$zip,app.zip" -r:System.IO.Compression.dll -r:System.IO.Compression.FileSystem.dll -r:Microsoft.CSharp.dll host\Setup.cs
if($LASTEXITCODE){throw 'NadiSetup.exe was not built'}
