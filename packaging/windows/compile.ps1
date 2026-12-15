param([Parameter(Mandatory)][string]$Stage)
$ErrorActionPreference = "Stop"
$b = (Resolve-Path $Stage).Path
Set-Location "$PSScriptRoot\..\.."
if ((Get-ChildItem "$b/src/content" -Recurse -Filter *.mp3).Count -ne 34) {throw "Check audio assets"}
if ((Get-AuthenticodeSignature "$b/vc_redist.x64.exe").Status -ne 'Valid') {throw "Invalid VC runtime signature"}
$compiler = "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$speech = Get-ChildItem "$env:windir/Microsoft.NET/assembly/GAC_MSIL/System.Speech" -Recurse -Filter System.Speech.dll | Select-Object -First 1
& $compiler /nologo /target:exe "/out:$b\Speak.exe" "/reference:$($speech.FullName)" "$PSScriptRoot\Speak.cs"
if ($LASTEXITCODE) { throw 'SAPI build failed' }
Add-Type -AssemblyName System.Drawing
$bitmap = [Drawing.Bitmap]::new(64,64)
$canvas = [Drawing.Graphics]::FromImage($bitmap)
$canvas.Clear([Drawing.Color]::FromArgb(31,87,209))
$canvas.FillRectangle([Drawing.Brushes]::White,17,11,10,42)
foreach ($y in @(11,28,45)) { $canvas.FillRectangle([Drawing.Brushes]::White,25,$y,23,8) }
$icon = [Drawing.Icon]::FromHandle($bitmap.GetHicon())
$stream = [IO.File]::Create("$b\EnglishStudy.ico")
$icon.Save($stream)
$stream.Dispose()
$canvas.Dispose()
$bitmap.Dispose()
New-Item -Type Directory -Force "$b/notices" | Out-Null
foreach ($lib in @('vue','harper.js','entities','estree-walker','magic-string')) {
    Copy-Item "$b/src/frontend/node_modules/$lib/LICENSE" "$b/notices/$lib.txt"
}
Copy-Item "$PSScriptRoot/runtime.txt","$PSScriptRoot/NOTICE.txt" "$b/notices"
"python312.zip",".","..\packages","..\backend","..\scripts",".." | Set-Content "$b/runtime/python312._pth" -Encoding ascii
& "$b/inno/ISCC.exe" /Q "/DStage=$b" "$PSScriptRoot\setup.iss"
if ($LASTEXITCODE) {throw 'Setup compilation failed'}
