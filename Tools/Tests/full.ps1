param([string[]]$Do=@('make_city_materials','build_city'),[switch]$NoCompile)
$p='C:\Users\nithi\Documents\Unreal Projects\ClaudeGame'; $sp="C:\Users\nithi\AppData\Local\Temp\claude\s\694855720433\scratchpad"; $u='C:\Users\nithi\Epic Games\UE_5.9'
$ed=Get-Process UnrealEditor -ErrorAction SilentlyContinue
if($ed){ . "$sp\ue.ps1"; $d="$(Run-Py "$sp\dirty.py")"; if($d -notmatch 'dirty\\": \[\]'){ throw "unsaved work: $d" }; $ed | Stop-Process -Force; Start-Sleep 2 }
if(-not $NoCompile){ $b=& "$u\Engine\Build\BatchFiles\Build.bat" ClaudeGameEditor Win64 Development "-Project=$p\ClaudeGame.uproject" -WaitMutex -NoHotReload | Select-String 'error |Result' | Select-Object -Unique | ForEach-Object Line; $b; if("$b" -notmatch 'Succeeded'){ exit 1 } }
& "$sp\open.ps1"; if($Do.Count -and $Do[0] -ne "none"){ & "$sp\rebuild.ps1" -Do $Do }
