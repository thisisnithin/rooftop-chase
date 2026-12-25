import sys,glob,os,subprocess
d=sys.argv[1]; f=sorted(glob.glob(d+'/*.png'),key=os.path.getmtime); f=[x for x in f if 'sheet' not in x and 'diff' not in x]
for k in range(0,len(f)-2,3):
    a,b,c=f[k:k+3]; n=k//3
    subprocess.run(['ffmpeg','-v','error','-y','-i',a,'-i',b,'-i',c,'-filter_complex','[0]scale=960:-1,format=gbrp,split=3[a][a2][a3];[1]scale=960:-1,format=gbrp,split=3[b][b2][b3];[2]scale=960:-1,format=gbrp,split=2[c][c2];[a2][b2]blend=all_mode=difference,eq=brightness=0:contrast=1,lutrgb=r=val*4:g=val*4:b=val*4[ab];[b3][c2]blend=all_mode=difference,lutrgb=r=val*4:g=val*4:b=val*4[bc];[a][b][ab][bc]xstack=inputs=4:layout=0_0|960_0|0_540|960_540;[c]nullsink;[a3]nullsink','-frames:v','1',d+'/diff%d.png'%n])
