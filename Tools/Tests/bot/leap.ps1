param($Name,$Cmd='',$Cases,[switch]$Uneven,[switch]$Shots,$W=480,$H=270)
$u='C:\Users\nithi\Epic Games\UE_5.9'; $p='C:\Users\nithi\Documents\Unreal Projects\ClaudeGame'; $f='C:\Users\nithi\AppData\Local\Temp\claude\s\694855720433\scratchpad\bot'; $q=[char]34
$out="$f\$Name"; New-Item -ItemType Directory -Force $out | Out-Null; Remove-Item "$out\*.json","$out\done" -ErrorAction SilentlyContinue
$env:BOT_OUT=$out.Replace('\','/'); $env:BOT_CASES=$Cases; $env:BOT_UNEVEN=[string][int][bool]$Uneven; $env:BOT_SHOTS=[string][int][bool]$Shots
$bench=if($Uneven -or $Cmd){''}else{'-benchmark -fps=60'}; $t0=Get-Date
$a="$q$p\ClaudeGame.uproject$q /Game/Krrish/Maps/L_Chase -game -windowed -ForceRes -ResX=$W -ResY=$H $bench -nosound -unattended -abslog=$q$out\game.log$q -ExecCmds=$q"+"r.ScreenPercentage 60,$Cmd py $($f.Replace('\','/'))/leap.py$q"
$pr=Start-Process "$u\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $a -PassThru
while(-not $pr.HasExited -and ((Get-Date)-$t0).TotalSeconds -lt 150){ Start-Sleep 1 }; if(-not $pr.HasExited){ 'stopped a slow one'; Stop-Process -Id $pr.Id -Force }
"$Name took $([int]((Get-Date)-$t0).TotalSeconds) s $(Get-Content "$out\done" -Raw -ErrorAction SilentlyContinue)"