S=/c/Users/nithi/AppData/Local/Temp/claude/s/694855720433/scratchpad; cd "C:/Users/nithi/Documents/Unreal Projects/ClaudeGame"; rm -f $S/hero_?.png
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P Tools/people_models.py -- Hero "$(cygpath -w $S/hero.png)" > $S/hero.log 2>&1
grep -a "HERO\|DROP\|COAT\|BAKED\|MASK\|WROTE\|Error\|  File\|^Eye\|^Lash" $S/hero.log | grep -v "FBXElem\|find any file" | cut -c1-260
ffmpeg -v error -y -i $S/hero_0.png -i $S/hero_1.png -i $S/hero_2.png -i $S/hero_3.png -filter_complex "[2]scale=-2:1100[c];[3]scale=-2:1100[d];[0][1][c][d]hstack=4" $S/hero_all.png && echo sheet
