from PIL import Image,ImageSequence
import zipfile,io
z=zipfile.ZipFile('stickers.zip')
assert not z.testzip() and sorted(z.namelist())==[f'{i:02}.png' for i in range(1,17)]+['main.png','tab.png']
s=Image.new('RGB',(1680,16*118),'#495666')
for p in sorted(z.namelist()):
 b=z.read(p); im=Image.open(io.BytesIO(b));assert len(b)<1000000 and im.mode=='RGBA'
 t=[];h=set()
 for j,f in enumerate(ImageSequence.Iterator(im)):
  assert f.getchannel('A').getextrema()==(0,255)
  h.add(f.tobytes());t.append(f.info.get('duration',0))
  if p[0].isdigit():
   a=f.resize((140,118));s.paste(a,(140*j,(int(p[:2])-1)*118),a)
 assert len(h)>=min(5,im.n_frames) and (p=='tab.png' or (sum(t),im.info["loop"])==((2000,2) if p in ("01.png","07.png") else (1000,3)))
 print(p,t)
s.save('review/sequence.jpg',quality=92)
import os
assert os.stat('stickers.zip').st_size<60000000
for n in z.namelist():
 im=Image.open(io.BytesIO(z.read(n)))
 assert im.size==({'main.png':(240,240),'tab.png':(96,74)}.get(n,(320,270)))
 assert im.n_frames==(1 if n=='tab.png' else 12 if n=="07.png" else 10 if n=="01.png" else 6 if n=="13.png" else 8)
 for j in range(im.n_frames):
  im.seek(j)
  assert im.tobytes()==Image.open(f'source/frames/{n[:-4]}/{j+1:03}.png').tobytes()
 print(n,im.size,len(z.read(n)),'PASS')
from PIL import ImageChops
base=Image.open('source/sleep.png')
for f in ImageSequence.Iterator(Image.open(io.BytesIO(z.read('07.png')))):
 x,y,r,d=ImageChops.difference(base,f).getbbox(alpha_only=False)
 assert x>35 and y>90 and r<150 and d<205
print('07 氣泡外像素一致。ZIP 清單、CRC、容量、逐格原稿比對通過。未在 LINE 實機測試。')
