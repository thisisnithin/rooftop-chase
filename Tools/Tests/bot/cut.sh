# joins the frames and sound of the film, then makes the short version. Music is 150 beats a minute, so a bar is 1.6 s: every jump is a whole number of bars.
F="/c/Users/nithi/Documents/Unreal Projects/ClaudeGame/Saved"; O="/c/Users/nithi/Documents/Unreal Projects/ClaudeGame-Build/For Twitter"; mkdir -p "$O"; cd "$F/Screenshots/WindowsEditor"
LOUD="loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"; V="-c:v libx264 -preset slow -crf 17 -maxrate 24M -bufsize 40M -pix_fmt yuv420p -profile:v high -g 60 -bf 2 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart -c:a aac -b:a 256k -ar 48000"
ffmpeg -v error -y -framerate 60 -start_number 3 -i ScreenShot%05d.png -i "$F/BouncedWavFiles/film/chase.wav" -vf "scale=out_color_matrix=bt709" -af "$LOUD" $V -shortest "$O/Rooftop Chase - full.mp4"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,duration -show_entries format=size -of default=nw=1 "$O/Rooftop Chase - full.mp4"
P="6.8:10.0 14.2:20.6 38.2:43.0 52.6:57.4 68.6:73.4 87.8:92.6 108.6:126.2"; f=""; c=""; n=0
for s in $P; do a=${s%:*}; b=${s#*:}; f="$f[0:v]trim=$a:$b,setpts=PTS-STARTPTS[v$n];[1:a]atrim=$a:$b,asetpts=PTS-STARTPTS,afade=t=in:d=0.02,areverse,afade=t=in:d=0.02,areverse[a$n];"; c="$c[v$n][a$n]"; n=$((n+1)); done
ffmpeg -v error -y -framerate 60 -start_number 3 -i ScreenShot%05d.png -i "$F/BouncedWavFiles/film/chase.wav" -filter_complex "${f}${c}concat=n=$n:v=1:a=1[vv][aa];[vv]fade=t=in:d=0.4,fade=t=out:st=45.0:d=1.4,scale=out_color_matrix=bt709[v];[aa]afade=t=out:st=44.6:d=1.8,$LOUD[a]" -map "[v]" -map "[a]" $V "$O/Rooftop Chase - short.mp4"
ffprobe -v error -show_entries stream=codec_name,duration -show_entries format=size -of default=nw=1 "$O/Rooftop Chase - short.mp4"
