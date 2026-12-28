# Installs a test-signed copy of dist\Nadi.msix, starts it, and checks that all its parts run. For the build machine:
# it needs administrator rights and trusts a throwaway certificate, so do not run it on your own PC.
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$id=Get-Content -Raw store\identity.json|ConvertFrom-Json
$sdk=(Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\signtool.exe"|Sort-Object {[version]$_.Directory.Parent.Name}|Select-Object -Last 1).DirectoryName
$cert=New-SelfSignedCertificate -Type Custom -Subject $id.Publisher -KeyUsage DigitalSignature -CertStoreLocation Cert:\CurrentUser\My `
  -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3','2.5.29.19={text}')
Export-Certificate -Cert $cert -FilePath build\test.cer | Out-Null
Import-Certificate build\test.cer -CertStoreLocation Cert:\LocalMachine\TrustedPeople | Out-Null
Copy-Item dist\Nadi.msix build\test.msix -Force
& "$sdk\signtool.exe" sign /fd SHA256 /sha1 $cert.Thumbprint build\test.msix
if($LASTEXITCODE){throw 'The test copy was not signed'}
Add-AppxPackage build\test.msix
$package=Get-AppxPackage $id.Name
$data="$env:LOCALAPPDATA\Packages\$($package.PackageFamilyName)\LocalState"
Start-Process "shell:AppsFolder\$($package.PackageFamilyName)!Nadi"
Start-Sleep 30
$all=Get-Process Nadi,engine,Spectrum,msedgewebview2 -ErrorAction SilentlyContinue
$all|Format-Table Name,Id,MainWindowTitle,Path -AutoSize|Out-String -Width 200
Get-ChildItem $data -ErrorAction SilentlyContinue|Format-Table Name,Length|Out-String
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$b=[Windows.Forms.Screen]::PrimaryScreen.Bounds;$shot=New-Object Drawing.Bitmap $b.Width,$b.Height
[Drawing.Graphics]::FromImage($shot).CopyFromScreen(0,0,0,0,$shot.Size);$shot.Save("$PWD\build\screen.png")
if(Test-Path "$data\error.log"){Get-Content "$data\error.log";throw 'The engine wrote an error'}
foreach($name in 'Nadi','engine','msedgewebview2'){if($all.Name -notcontains $name){throw "$name does not run"}}
foreach($name in 'Library','WebView'){if(!(Test-Path "$data\$name")){throw "$name is not in the data folder of the package"}}
Stop-Process -Name Nadi
Remove-AppxPackage $package.PackageFullName
'The package installs, runs and goes away again.'
