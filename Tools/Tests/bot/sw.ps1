param($Name='cine1',$W=1280,$H=720,$Pct=75,$Only='',$Exp='2.0')
$u='C:\Users\nithi\Epic Games\UE_5.9'; $p='C:\Users\nithi\Documents\Unreal Projects\ClaudeGame'; $f='C:\Users\nithi\AppData\Local\Temp\claude\s\694855720433\scratchpad\bot'; $q=[char]34; $t0=Get-Date
$out="$f\$Name"; New-Item -ItemType Directory -Force "$out\f" | Out-Null; $env:BOT_OUT=$out.Replace('\','/'); $env:BOT_STYLE='good'; $env:BOT_SHOTS='0'; $env:BOT_ONLY=$Only; $env:BOT_EXP=$Exp
$a="$q$p\ClaudeGame.uproject$q /Game/Krrish/Maps/L_Chase -game -windowed -ForceRes -ResX=$W -ResY=$H -benchmark -fps=60 -nosound -unattended -abslog=$q$out\game.log$q -ExecCmds=$q"+"r.ScreenPercentage $Pct,py $($f.Replace('\','/'))/sw.py$q"
$pr=Start-Process "$u\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $a -PassThru; if(-not $pr.WaitForExit(1500000)){ Stop-Process -Id $pr.Id -Force; 'stopped a slow one' }
"$Name took $([int]((Get-Date)-$t0).TotalSeconds) s $(Get-Content "$out\done" -Raw -ErrorAction SilentlyContinue)"; $s=@(Get-ChildItem "$p\Saved\Screenshots\WindowsEditor\ScreenShot*.png" | Where-Object LastWriteTime -gt $t0 | Sort-Object Name); $k=0; $s | ForEach-Object { Move-Item $_.FullName "$out\f\$('{0:d4}' -f $k).png" -Force; $k++ }; "$k frames"
$j=Get-Content "$out\log.json" -Raw | ConvertFrom-Json; ($j.shots | Group-Object | ForEach-Object { "$($_.Name)=$($_.Count)" }) -join ' '; $j.caught | ConvertTo-Json -Compress; "roofs reached $($j.roofs.Count)  fails $($j.fails.Count)"

