from volcano import volcano
from party import party,melon
from rig import draw_key
from ice import freeze
from lettering import label
from build_animated import *
from scipy import ndimage as nd
rows=[]
for i in range(1,5):
 rgb=np.array(Image.open(f'source/sheets/{i}.png'),int)
 r,g,b=rgb.transpose(2,0,1)
 diff=g-np.maximum(r,b)
 a,n=nd.label(diff<90)
 boxes=[s for s in nd.find_objects(a) if s[0].stop-s[0].start>140]
 rgb[:,:,1]=np.minimum(g,np.maximum(r,b)+2)
 sheet=Image.fromarray(rgb.astype('uint8'))
 sheet.putalpha(Image.fromarray(np.clip((92-diff)*4,0,255).astype('uint8')))
 for k in range(4):
  rows.append([sheet.crop((x.start,y.start,x.stop,y.stop)) for y,x in sorted(boxes[k*5:k*5+5],key=lambda s:s[1].start)])
names=[]
for i,txt,colors,out,style,_,_ in STICKERS+[STICKERS[13]]*2:
 name=f'{i:02}' if len(names)<16 else ['main','tab'][len(names)-16];names.append(name)
 path=FRAMES_DIR/name;path.mkdir(parents=True,exist_ok=True)
 seq=[0,1,2,3,4,3,2,1]
 shift={1:4,2:4,4:3,6:3,8:3,9:1,10:2,11:2,12:4,13:3,14:4,16:4}.get(i,0)
 seq=seq[shift:]+seq[:shift]
 if i==1:seq=[1,2,3,3,3,3,3,3,2,0]
 if i==13:seq=[5,0,1,2,3,4]
 frames=[]
 for j,k in enumerate(seq if name!='tab' else [2]):
  if i==7 or name=="tab":c=label(rows[i-1][3 if i==7 else k],i,3 if i==7 else k)
  if i==13:f=melon(k)
  elif i==16:f=party(j)
  elif name=="tab":
   c=label(rows[i-1][k],i,k).crop((50,0,207,174))
   f=Image.new('RGBA',(96,74));f.alpha_composite(c.resize((64,68)),(10,3));f=add_white_sticker_border(f,1)
  elif name=='main':
   f=add_white_sticker_border(draw_key(rows[i-1],i,k,True),4)
  else:
   if i==7:
    f=Image.new('RGBA',(320,270));w=round(c.width*244/c.height)
    f.alpha_composite(c.resize((w,244)),((320-w)//2,10))
   else:f=draw_key(rows[i-1],i,k)
   f=add_white_sticker_border(f,4)
   bg=draw_bg_effects(640,540,style,j%6)
   bg.alpha_composite(draw_fg_effects(640,540,style,j%6))
   canvas=Image.new('RGBA',f.size);canvas.alpha_composite(bg.resize((300,248)),(10,11));canvas.alpha_composite(f)
   if i==5:canvas=Image.alpha_composite(add_white_sticker_border(volcano(j),2),f)
   if i==1:canvas=freeze(f,j)
   canvas.alpha_composite(render_text_layer(txt,colors[0],out,640,540,0).resize(f.size))
   f=canvas
  if i==1:f=f.point([min(255,round(x/8)*8) for x in range(256)]*3+list(range(256)))
  f.save(path/f'{j+1:03}.png');frames.append(f)
 frames[0].save('export/'+name+'.png',**({} if name=='tab' else dict(save_all=True,append_images=frames[1:],duration=[290,130,110,130,120,220] if i==13 else [180,160,150,150,150,460,160,170,190,230] if i==1 else [190,105,105,100,190,105,105,100],loop=2 if i==1 else 3)))
shutil.copyfile("source/frames/07/004.png","source/sleep.png")
from sleep import build_sleep
build_sleep()
with zipfile.ZipFile('stickers.zip','w') as z:
 for n in names:z.write('export/'+n+'.png',n+'.png')
for theme,color in [('light','#eee'),('dark','#263243')]:
 sheet=Image.new('RGB',(800,680),color)
 for j,n in enumerate(names[:16]):
  f=Image.open('export/'+n+'.png').resize((200,169));sheet.paste(f,(j%4*200,j//4*170),f)
 sheet.save('review/'+theme+'.png')
Path('review/preview.html').write_text('<meta charset=utf-8><style>body{background:#516478;text-align:center}img{width:22%;vertical-align:middle}</style>'+''.join(f'<img onclick="this.src=this.src.split(\'?\')[0]+\'?\'+Date.now()" src="../export/{n}.png">' for n in names))
