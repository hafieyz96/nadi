# Packs dist\Nadi for the Microsoft Store as dist\Nadi.msix. Run build.ps1 first. Needs the Windows SDK.
# The package is not signed: the Store signs it. identity.json must hold the values that Partner Center shows under Product identity.
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$sdk=Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\makeappx.exe"|Sort-Object {[version]$_.Directory.Parent.Name}|Select-Object -Last 1
if(!$sdk){throw 'The Windows SDK is not installed'}
$sdk=$sdk.DirectoryName
$to='build\msix'
if(Test-Path $to){Remove-Item -Recurse -Force $to}
Copy-Item -Recurse dist\Nadi $to
& build\venv\Scripts\python.exe store\images.py "$to\Assets"
if($LASTEXITCODE){throw 'The pictures were not made'}
# The Store keeps the fourth number of the version for itself.
$version=[Reflection.AssemblyName]::GetAssemblyName("$PWD\dist\Nadi\Nadi.exe").Version.ToString(3)+'.0'
$manifest=(Get-Content -Raw -Encoding UTF8 store\AppxManifest.xml).Replace('@Version@',$version)
foreach($p in (Get-Content -Raw -Encoding UTF8 store\identity.json|ConvertFrom-Json).PSObject.Properties){
  $manifest=$manifest.Replace("@$($p.Name)@",[Security.SecurityElement]::Escape($p.Value))}
[IO.File]::WriteAllText("$PWD\$to\AppxManifest.xml",$manifest)
& "$sdk\makepri.exe" createconfig /cf build\priconfig.xml /dq en-US /o | Out-Null
if($LASTEXITCODE){throw 'makepri createconfig failed'}
& "$sdk\makepri.exe" new /pr $to /cf build\priconfig.xml /mn "$to\AppxManifest.xml" /of "$to\resources.pri" /o | Out-Null
if($LASTEXITCODE){throw 'makepri new failed'}
& "$sdk\makeappx.exe" pack /o /d $to /p dist\Nadi.msix | Select-Object -Last 3
if($LASTEXITCODE){throw 'Nadi.msix was not made'}
