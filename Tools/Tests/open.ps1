$r_='C:\Users\nithi\Documents\Unreal Projects\ClaudeGame\Saved\Autosaves\PackageRestoreData.json'; if(Test-Path $r_){ Move-Item $r_ 'C:\Users\nithi\AppData\Local\Temp\claude\s\694855720433\scratchpad\PackageRestoreData.json' -Force }
$p='C:\Users\nithi\Documents\Unreal Projects\ClaudeGame'; $u='C:\Users\nithi\Epic Games\UE_5.9'; $q=[char]34; $t0=Get-Date
if(Get-Process UnrealEditor -ErrorAction SilentlyContinue){ throw 'an Unreal is already open' }
$r=Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine="$q$u\Engine\Binaries\Win64\UnrealEditor.exe$q $q$p\ClaudeGame.uproject$q /Game/Krrish/Maps/L_Chase"} -ErrorAction Stop
if(-not $r.ProcessId){ throw "not started: $($r.ReturnValue)" }; "editor PID $($r.ProcessId)"
while(-not (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)){ Start-Sleep -Milliseconds 500; if(-not (Get-Process -Id $r.ProcessId -ErrorAction SilentlyContinue)){ throw 'Unreal closed while starting' }; if(((Get-Date)-$t0).TotalSeconds -gt 90){ throw 'too slow to start' } }
"up $([int]((Get-Date)-$t0).TotalSeconds) s"