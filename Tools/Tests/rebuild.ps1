param([string[]]$Do=@('make_city_materials','build_city'),[string[]]$Files=@())
$p='C:\Users\nithi\Documents\Unreal Projects\ClaudeGame'; $sp="C:\Users\nithi\AppData\Local\Temp\claude\s\694855720433\scratchpad"
function Wait-Ue { for($i=0;$i -lt 100;$i++){ try { . "$sp\ue.ps1"; $o="$(Run-Py "$sp\dirty.py")"; if($o -match 'returnValue'){ return } } catch {}; Start-Sleep 1 }; throw 'Unreal does not answer' }
$ErrorActionPreference='Stop'; Wait-Ue; . "$sp\ue.ps1"
foreach($f in @($Do | Where-Object { $_ } | ForEach-Object { "$p\Tools\$_.py" })+$Files+"$sp\save_mats.py","$sp\dirty.py"){ $a=Get-Date
 try { $o="$(Run-Py $f)" } catch { $o="still running after 45 s"; Wait-Ue; . "$sp\ue.ps1"; $o+=', then done' }
 "$(Split-Path $f -Leaf) $([int]((Get-Date)-$a).TotalSeconds) s: $($o.Substring(0,[math]::Min(260,$o.Length))) $([regex]::Match($o,'imported\W+\d+'))"; if($o -match 'Traceback'){ break } }
Get-Content "$p\Saved\Logs\ClaudeGame.log" | Select-String 'LogPython: Error|error X\d|\[SM6\]' | Select-Object -Last 8 | ForEach-Object { $_.Line.Substring(0,[math]::Min(300,$_.Line.Length)) }
try { Run-Py "C:\Users\nithi\AppData\Local\Temp\claude\s\694855720433\scratchpad\quiet.py" | Out-Null } catch {}
