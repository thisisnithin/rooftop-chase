param($Name='perf',$Views='[]',$Cmd='',$W=2560,$H=1440,$Pct=60,[switch]$Gpu)
$u='C:\Users\nithi\Epic Games\UE_5.9'; $p='C:\Users\nithi\Documents\Unreal Projects\ClaudeGame'; $f='C:\Users\nithi\AppData\Local\Temp\claude\s\694855720433\scratchpad\bot'; $q=[char]34; $t0=Get-Date
$out="$f\$Name"; New-Item -ItemType Directory -Force $out | Out-Null; Remove-Item "$out\*.json","$out\done","$out\*.png" -ErrorAction SilentlyContinue
$env:BOT_OUT=$out.Replace('\','/'); $env:BOT_VIEWS=$Views; $env:BOT_GPU=if($Gpu){'1'}else{''}
$a="$q$p\ClaudeGame.uproject$q /Game/Krrish/Maps/L_Chase -game -windowed -ForceRes -ResX=$W -ResY=$H -nosound -unattended -abslog=$q$out\game.log$q -ExecCmds=$q"+"r.VSync 0,t.MaxFPS 0,r.ScreenPercentage $Pct,chase.Opening 0,$Cmd py $($f.Replace('\','/'))/land.py$q"
$pr=Start-Process "$u\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $a -PassThru
while(-not $pr.HasExited -and ((Get-Date)-$t0).TotalSeconds -lt 110){ Start-Sleep 1; if(Select-String "$out\game.log" -Pattern 'LogPython: Error' -Quiet -ErrorAction SilentlyContinue){ break } }; if(-not $pr.HasExited){ 'stopped a slow one'; Stop-Process -Id $pr.Id -Force }
"$Name took $([int]((Get-Date)-$t0).TotalSeconds) s $(Get-Content "$out\done" -Raw -ErrorAction SilentlyContinue)"; Get-Content "$out\log.json" -ErrorAction SilentlyContinue
Get-ChildItem "$p\Saved\Screenshots\WindowsEditor" -Filter *.png | Where-Object LastWriteTime -gt $t0 | Sort-Object LastWriteTime | ForEach-Object { Move-Item $_.FullName $out; "$out\$($_.Name)" }
Select-String "$out\game.log" -Pattern 'LogChase|Failed to compile|LogPython: Error|error:' | Select-Object -Last 12 | ForEach-Object { $_.Line.Substring(0,[math]::Min(230,$_.Line.Length)) }

$s=@(Get-ChildItem "$out\ScreenShot*.png" | Sort-Object Name); $n=$s.Count; if($n -gt 1){ $a=@(); $s | ForEach-Object { $a+='-i',$_.FullName }; $c=''; for($i=0;$i -lt $n;$i++){ $c+="[$i]scale=960:540[s$i];" }; $l=(0..($n-1) | ForEach-Object { "$(($_%2)*960)_$([math]::Floor($_/2)*540)" }) -join '|'; ffmpeg -v error -y @a -filter_complex "$c$((0..($n-1) | ForEach-Object { "[s$_]" }) -join '')xstack=inputs=$($n):layout=$($l):fill=black" "$out\sheet.png" }
