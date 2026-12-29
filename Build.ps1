# Release | x64. Build or optionally package without deploying it.
[CmdletBinding()]
param([ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Name,
      [ValidateSet('100')][string]$Revision='100',[switch]$TestsOnly,
      [switch]$Package, [string]$SevenZip, [string]$GameRoot,
      [string]$OutputRoot=$env:SLT_OUTPUT_ROOT)
$major=[int]$Revision.Substring(0,1)
$minor=[int]$Revision.Substring(1,1)
$patch=[int]$Revision.Substring(2)
$task=if($Revision -eq '100'){'SCW-013'}else{'SCW-{0:D3}' -f (9+$patch)}
$version="$major.$minor.$patch"
$numeric=($major -shl 24) -bor ($minor -shl 16) -bor ($patch -shl 4)
if(!$Name){$Name=$task.Replace('-','')+'-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')}
$ErrorActionPreference='Stop'
if($PSVersionTable.PSEdition -eq 'Desktop'){
    Import-Module -Name "$PSHOME\Modules\Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1" -ErrorAction Stop
}
function Assert-ClockTool {
    if($LASTEXITCODE -ne 0){throw "Clock tool failed $LASTEXITCODE"}
}
$root=$PSScriptRoot
if($TestsOnly -and $Package){throw 'TestsOnly and Package are mutually exclusive'}
if(!$OutputRoot){$OutputRoot=Join-Path $root 'build'}
$OutputRoot=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if($GameRoot){$GameRoot=(Resolve-Path -LiteralPath $GameRoot).Path}
if($SevenZip){$SevenZip=(Resolve-Path -LiteralPath $SevenZip).Path}
$work=Join-Path $OutputRoot $Name
if(Test-Path -LiteralPath $work){throw 'Choose a fresh build label to preserve earlier evidence'}
New-Item -ItemType Directory -Path $work | Out-Null
Set-Location -LiteralPath $work
$env:TEMP=$env:TMP=$work
# NMake may start outside a developer prompt.
if($env:VSCMD_ARG_TGT_ARCH -ne 'x64' -or !(Get-Command cl.exe -ErrorAction SilentlyContinue)){
    $finder=Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'
    $vs=& $finder -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if(!$vs){throw 'Install Visual Studio 2026 C++ x64 tools or use an x64 developer prompt'}
    $setup=Join-Path $vs 'Common7\Tools\VsDevCmd.bat'
    $lines=& $env:ComSpec /d /s /c "call ""$setup"" -no_logo -arch=x64 -host_arch=x64 >nul && set"
    Assert-ClockTool
    foreach($line in $lines){
        if($line -match '^([^=]+)=(.*)$'){[Environment]::SetEnvironmentVariable($Matches[1],$Matches[2],'Process')}
    }
}
if($env:VSCMD_ARG_TGT_ARCH -ne 'x64'){throw 'Requires x64 development environment'}
python.exe -B -X utf8 "$root\tests\verify_portability.py"
Assert-ClockTool
Write-Host "$task build $Name ($version)"
$db='-'
if($GameRoot){
    $game=$GameRoot
    $target=[ordered]@{
        'Starfield.exe'='7E9ADB1414A8E1B325E5E1F097B9B17B78DEB7EEBEDA37A333351A43A60F9D28'
        'sfse_loader.exe'='16916C2EC47E31774E3D550609A1844FCB368B03060C03511891564B7F5F7526'
        'sfse_1_16_244.dll'='28C5BDA41D9959C885EFCB6E889DE69E92767C80A1A66842D711D215F722F82B'
        'Data\SFSE\Plugins\versionlib-1-16-244-0.bin'='299EA1B4DA35B42E9BF1B8ED94FA980694A4DCBEBFC7693201619C4C08FA49D8'
    }
    foreach($member in $target.Keys){
        if((Get-FileHash -LiteralPath (Join-Path $game $member)).Hash -ne $target[$member]){
            throw "Review changed target $member before packaging"
        }
    }
    $db=Join-Path $game 'Data\SFSE\Plugins\versionlib-1-16-244-0.bin'
    Write-Host 'PASS installed game, SFSE and Address Library hashes'
}else{
    Write-Host 'Offline mode. Installed files and positive Address Library checks require -GameRoot.'
}
$stage=Join-Path $work 'stage'
$plug=Join-Path $stage 'Data\SFSE\Plugins'
$interface=Join-Path $stage 'Data\Interface'
New-Item -ItemType Directory -Path $plug,$interface | Out-Null
$ini=Join-Path $plug 'ShowLocalTime.ini'
$dll=Join-Path $plug 'ShowLocalTime.dll'
$swf=Join-Path $interface "ShowLocalTime$Revision.swf"
$pdb=Join-Path $work 'ShowLocalTime.pdb'
$template='ShowLocalTime100.ini'
Copy-Item -LiteralPath "$root\src\v020\$template" -Destination $ini
# 1.0.0 reuses the exact movie that passed Henry's SCW-012 test.
$renderer=if($Revision -eq '100'){'023'}else{$Revision}
python.exe -B -X utf8 "$root\src\v020\widget.py" $swf $renderer
Assert-ClockTool
$hex=(Get-FileHash -LiteralPath $swf).Hash
if($Revision -eq '100' -and $hex -ne 'C55774F9781EF7AE6745C6BD9E4851AB0F205E80E15137AFB5E7FEDC10BD990F'){
    throw 'ShowLocalTime 1.0.0 movie differs from the reviewed identity build'
}
$words=foreach($i in 0..31){'0x'+$hex.Substring(2*$i,2)}
[IO.File]::WriteAllText((Join-Path $work 'widget_hash.inc'),($words -join ',')+[char]10,[Text.Encoding]::ASCII)
$flags=@('/nologo','/std:c++20','/EHsc','/W4','/WX','/MT','/O2','/GS','/guard:cf',"/I$work")
$flags+="/DSCW_$Revision"
$libs=@('bcrypt.lib','shell32.lib','ole32.lib','uuid.lib')
cl.exe @flags /Z7 /LD "$root\src\v020\Clock.cpp" /link /INCREMENTAL:NO /DEBUG:FULL /OPT:REF /OPT:ICF /DYNAMICBASE /NXCOMPAT /guard:cf /Brepro "/OUT:$dll" "/PDB:$pdb" /PDBALTPATH:ShowLocalTime.pdb /IMPLIB:ShowLocalTime.lib @libs
Assert-ClockTool
python.exe -B -X utf8 "$root\tests\verify.py" $dll $pdb $Revision
Assert-ClockTool

$suffix=if($Revision -eq '022'){'-Size36'}else{''}
function Test-Payload {
New-Item -ItemType Directory -Path audit | Out-Null
Push-Location -LiteralPath audit
try {
    cl.exe @flags "$root\tests\extra.cpp" /Feextra.exe /link /guard:cf @libs
    Assert-ClockTool
    .\extra.exe $extracted $db
    Assert-ClockTool
    cl.exe @flags "$root\tests\v020\native.cpp" /Fenative.exe /link /guard:cf @libs
    Assert-ClockTool
    python.exe -B -X utf8 "$root\tests\v020\handoff.py" "$payload\Interface\ShowLocalTime$Revision.swf" "$payload\SFSE\Plugins\ShowLocalTime.ini" .\native.exe $db
    Assert-ClockTool
} finally {Pop-Location}
}
if(!$Package){
    if(!$TestsOnly -and !$GameRoot){
        Write-Host "PASS release staging at $stage"
        return
    }
    $payload=Join-Path $stage 'Data'
    $extracted=$dll
    Test-Payload
    Write-Host "PASS tests at $work"
    return
}
$zip=if($SevenZip){$SevenZip}else{(Get-Command 7z.exe -CommandType Application -ErrorAction Stop).Source}
$archive=Join-Path $work "ShowLocalTime-$version$suffix-Steam-1.16.244.7z"
Push-Location -LiteralPath $stage
try {
    & $zip a -t7z -mx=9 -mtc=off -mta=off -mtm=off $archive Data
    Assert-ClockTool
} finally {Pop-Location}
& $zip t $archive
Assert-ClockTool
& $zip x $archive '-oroundtrip'
Assert-ClockTool
$expected=@('Data\SFSE\Plugins\ShowLocalTime.ini','Data\SFSE\Plugins\ShowLocalTime.dll',"Data\Interface\ShowLocalTime$Revision.swf")
foreach($d in 'stage','roundtrip'){
    $dir=Join-Path $work $d
    $files=@(Get-ChildItem -LiteralPath $dir -Recurse -File -Force)
    if($files.Count -ne $expected.Count){throw 'Unexpected package members'}
    foreach($member in $expected){
        if((Get-FileHash -LiteralPath (Join-Path $dir $member)).Hash -ne (Get-FileHash -LiteralPath (Join-Path $stage $member)).Hash){
            throw "Roundtrip mismatch $member"
        }
    }
}
$payload=Join-Path $work 'roundtrip\Data'
$extracted=Join-Path $payload 'SFSE\Plugins\ShowLocalTime.dll'
python.exe -B -X utf8 "$root\tests\verify.py" $extracted $pdb $Revision | Out-File -FilePath .\verified.txt -Encoding utf8
Assert-ClockTool
if(!((Get-Content -LiteralPath .\verified.txt) -match 'PASS DLL and PDB')){throw 'Missing symbol verification'}
Test-Payload
"ShowLocalTime $version ($numeric) Steam 1.16.244.0 / SFSE 0.2.21 / interface 1 / menu 2 / Address Library for 1.16.244.0" | Out-File -FilePath .\manifest.txt -Encoding utf8
"Toolset $env:VCToolsVersion SDK $env:WindowsSDKVersion static MT x64 release" | Add-Content -LiteralPath .\manifest.txt -Encoding utf8
$files=@($archive,$dll,$pdb,$ini,$swf,$zip,$PSCommandPath,(Get-Command cl.exe).Source,(Get-Command link.exe).Source,(Get-Command python.exe).Source)
$files+=@(Get-ChildItem "$root\src\v020","$root\tests" -File -Recurse | Where-Object {$_.Extension -in '.py','.ini','.h','.cpp'} | ForEach-Object FullName)
$files+=@("$work\widget_hash.inc","$work\verified.txt","$work\audit\handoff.json")
if($GameRoot){$files+=@($target.Keys | ForEach-Object {Join-Path $game $_})}
foreach($file in $files){
    $hash=Get-FileHash -LiteralPath $file
    "$($hash.Hash)  $($hash.Path)" | Add-Content -LiteralPath .\manifest.txt -Encoding utf8
}
"PASS $task offline candidate at $archive"
