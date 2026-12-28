from PIL import Image,ImageSequence
import zipfile,io
z=zipfile.ZipFile('stickers.zip')
assert not z.testzip() and sorted(z.namelist())==[f'{i:02}.png' for i in range(1,17)]+['main.png','tab.png']
s=Image.new('RGB',(980,16*118),'#495666')
for p in sorted(z.namelist()):
 b=z.read(p); im=Image.open(io.BytesIO(b));assert len(b)<1000000 and im.mode=='RGBA'
 t=[];h=set()
 for j,f in enumerate(ImageSequence.Iterator(im)):
  assert f.getchannel('A').getextrema()==(0,255)
  h.add(f.tobytes());t.append(f.info.get('duration',0))
  if p[0].isdigit():
   a=f.resize((140,118));s.paste(a,(140*j,(int(p[:2])-1)*118),a)
 assert len(h)==im.n_frames and (p=='tab.png' or sum(t)==1000 and im.info['loop']==3)
 print(p,t)
s.save('review/sequence.jpg',quality=92)
