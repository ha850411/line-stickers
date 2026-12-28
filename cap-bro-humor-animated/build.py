from PIL import Image as I,ImageDraw as D,ImageFont,ImageFilter,ImageOps
from math import *
from pathlib import Path as P
import os,zipfile,shutil
os.chdir(P(__file__).resolve().parent)
names=['','冷住','欸 漂亮','冷靜','7'*22,'完全法克','扯','已斷線','笑死','烙幹','帥帥帥','蛤？','先不要','我可以','好累喔','拜託啦','收到！']
colors='84e2ff ffd136 84f6da ffea45 ff6854 ff9744 aac6ff ffe156 ffa448 ffd878 99eaff ff848e b1ff68 cbb5ff ff9ac1 64f3d2'.split()
K='#261b23'; W='white'; Y='#ffdc38'; R='#ff5051'; B='#58dbff'; S='#ffc296'
def blank(w=320,h=270):return I.new('RGBA',(w*2,h*2))
def pts(v):return [round(x*2) for x in v]
def el(x,y,r,h,c,o=K,w=3):d.ellipse(pts([x-r,y-h,x+r,y+h]),c,o,w*2)
def line(v,c=K,w=4):d.line(pts(v),c,2*w,joint='curve')
def poly(v,c,o=K,w=3):d.polygon(pts(v),c);line(v+v[:2],o,w)
def star(x,y,r,c=Y):
 v=[]
 for j in range(8):
  a=j*pi/4;t=r*(.32 if j%2 else 1);v.extend([x+t*cos(a),y+t*sin(a)])
 poly(v,c,K,2)
def heart(x,y,r):
 poly([x,y+r,x-r,y,x-r*.92,y-r*.55,x-r*.45,y-r*.8,x,y-r*.45,x+r*.45,y-r*.8,x+r*.92,y-r*.55,x+r,y], '#ff5578')
def pill(x,y,X,H,r,c=S):
 for col,z in [(K,r+3),(c,r)]:
  line([x,y,X,H],col,z*2)
  for u,v in [(x,y),(X,H)]:el(u,v,z,z,col,None)
def border(im,r=3):
 a=im.getchannel(3).point(lambda p:255 if p>100 else 0).filter(ImageFilter.MaxFilter(4*r+1))
 b=I.new('RGBA',im.size,W);b.putalpha(a);b.alpha_composite(im);return b
def put(im,p,x,y,size,angle=0):
 p=p.resize((round(size*2),round(size*2)),I.Resampling.LANCZOS)
 if angle:p=p.rotate(angle,I.Resampling.BICUBIC,expand=True)
 im.alpha_composite(p,(round(x*2-p.width/2),round(y*2-p.height/2)))
def label(im,s,x,y,size,col,angle=0):
 f=ImageFont.truetype('source/font.ttf',size*2);f.set_variation_by_axes([900])
 a=blank(400,110);g=D.Draw(a);l,t,r,b=g.textbbox((0,0),s,font=f)
 for off,fill,sw,out in [(5,K,16,W),(0,K,16,W),(4,K,10,K),(0,col,9,K)]:
  g.text((400-(l+r)/2,110-(t+b)/2+off),s,font=f,fill=fill,stroke_width=sw,stroke_fill=out)
 a=a.rotate(angle,I.Resampling.BICUBIC);a=a.crop(a.getbbox());im.alpha_composite(a,(round(x*2-a.width/2),round(y*2-a.height/2)))
photos={}
for n,box in [(2,(300,0,900,600)),(3,(40,0,280,240)),(4,(60,0,960,900)),(1,(0,0,320,320))]:
 p=I.open(next(P('source').glob(('ref_0'+str(n) if n!=1 else '10')+'*'))).convert('RGBA').crop(box).resize((480,480))
 if n in [2,4]:
  x,y=(135,22) if n==2 else (105,20)
  patch=p.crop(pts([x-33,y-8,x+33,y+8])).filter(ImageFilter.GaussianBlur(10))
  p.paste(patch,pts([x-33,y-8]))
 photos[n]=p
def render(n,j):
 global d
 a=j*pi/5;u=(1-cos(a))/2;v=sin(a);q=sin(2*a);col='#'+colors[n-1]
 im=blank();d=D.Draw(im)
 m=1 if n==1 else 4 if n in [7,14] else 3 if n in [2,8,11,16] else 2
 p=photos[m].copy();d=D.Draw(p)
 if n==1:
  if u>.25:
   for x in [94,138]:line([x-9,94,x,91-5*u,x+10,93], '#192745',4)
   line([101,142,107,138,113,144,119,139,125,143],'#372846',3)
  put(im,p,160+6*q,135+3*v,260-6*u,2*q)
  d=D.Draw(im)
  for x,y in [(42,137),(264,73),(244,185),(71,50)]:
   for k in range(3):
    b=k*pi/3+a/3;r=6+7*u;dx=r*cos(b);dy=r*sin(b)
    for c,w in [('#238dea',5),(W,2)]:line([x-dx,y-dy,x+dx,y+dy],c,w)
  return im
 if n==10:
  p=blank(240,240);d=D.Draw(p)
  for x,t in [(51,-1),(189,1)]:
   poly([x-30,101,x+15*t,15+12*u,x+34,75],'#ed9136',K,6)
   poly([x-18,84,x+12*t,35+12*u,x+18,74],'#ff9b87',K,2)
  el(120,133,105,91,'#f19b42',K,5)
  for x in [82,158]:el(x,166,51,40,'#fff2d8',None)
  el(120,147,18,12,K);line([120,155,120,165,144,172,157,160],K,5);line([120,165,103,172,89,167],K,5)
  for x in [74,166]:
   el(x,108,10,9,K);el(x-12,79,12,6,'#fff2d8',None)
  h=29*u
  line([19,92+h,222,92+h],K,8)
  for x in [73,167]:
   d.rounded_rectangle(pts([x-42,87+h,x+42,138+h]),32,'#171722',K,6)
   for dx in [-20,-6]:line([x+dx,123+h,x+dx+19,96+h],'#83889f',5)
  pill(151,168,218,181+6*v,6,W);line([305/2,168,173,172],'#c98a42',11);el(218,181+6*v,5,6,R,None)
 else:
  X,Z,H,L,M,T={2:(94,156,106,122,175,1),3:(128,181,120,158,171,1),4:(65,132,75,95,124,1)}[m]
  if n in [2,8,13,15,16]:
   for x in [X,Z]:
    if n==15:heart(x,H,13+6*u)
    elif n==13:star(x,H,12+7*u)
    elif n==8 or u>.35 and (x==Z or n==16):line([x-16,H+5,x,H-8-5*u,x+16,H+4],K,7)
   if n!=15:
    r=7+u*(21 if n==8 else 10)
    el(L,M,24,r,'#511c2b');el(L,M+r*.45,14,r*.45,'#ff7982',None)
    line([L-15,M-r*.45,L+15,M-r*.45],W,4)
  elif n in [3,7,14]:
   for x in [X,Z]:
    if m==4 or u>.25:line([x-15,H-3,x,H+2,x+15,H-3],K,5)
   el(L,M,10+u*6,4+u*10,'#512939')
   if n==7:el(L-13,M+6,11+12*u,10+16*u,'#ccf4ff',K,2);el(L-18,M,4,5,W,None)
  else:
   for x,t in [(X,-1),(Z,1)]:
    if n==5:
     line([x-19,H-10-10*u if t==-1 else H,x+19,H if t==-1 else H-10-10*u],K,7)
    if n==12:line([x+13*t,H-10,x-11*t,H,x+13*t,H+9],K,6)
    elif n!=4 or u>.25:
     r=10+(10 if n in [6,11] else 5)*u
     el(x,H,r+3,r,W);el(x+(6*v if n==11 else 0),H,5,6,K)
     if n==5:line([x-16*t,H-r+7,x+17*t,H-r-6],K,7)
     if n!=5:line([x-13,H-r-5,x+11,H-r-8-5*t*v],K,4)
   if n in [5,6,9,11,12]:
    r=6+u*(24 if n==6 else 13);el(L,M,19,r,'#4b1928');el(L,M+r*.5,11,r*.4,'#fc6e79',None)
    if n==5:line([L-13,M-r*.4,L+13,M-r*.4],W,5)
  if n==7:
   for y in [60,107,160]:
    if u>.55:p.paste(p.crop((0,y*2,480,y*2+13)),(round(q*33),y*2))
 d=D.Draw(im)
 if n in [2,4,5,6,8,13,16]:
  for k in range(16):
   b=k*pi/8+.06*v;x=158;y=121
   def pt(t,r):return [x+cos(t)*r,y+sin(t)*r*.68]
   poly(pt(b-.09,78)+pt(b,132+12*sin(a+k))+pt(b+.09,78),col,K,2)
 if n==9:
  for k in range(6):pill(26+10*sin(a+k),58+k*24,136,58+k*24,3,Y)
 cx=160+{2:-30,4:23,9:27+22*v,16:-25,13:18,11:-18}.get(n,0)
 angle={2:-6+5*v,3:3*v,4:-5*v,5:6*q,6:-9*v,7:5*v,8:10*q,9:-16+5*q,10:-6+6*v,11:-16*u,12:10*q,13:-7*u,14:12*u,15:7*v,16:7*u}.get(n,0)
 put(im,p,cx,(126 if n in [5,6] else 116)+(9*q if n in [8,9] else 5*v),197+u*(19 if n in [5,6] else 7),angle)
 d=D.Draw(im)
 if n in [4,2,13]:
  x=68 if n!=2 else 251;y=(142 if n==4 else 164)-19*u
  pill(x,y,x,y+44,19)
  pill(x-4,y,x-10 if n==4 else x+(-24 if n==2 else 24),y-66,11)
  if n==4:pill(x+3,y,x+66,y-6-10*u,11)
  el(x,y,29,29,S)
  for k in range(3 if n==4 else 4):pill(x-23 if n!=2 else x+23,y-(14 if n==4 else 23)+k*15,x+4 if n!=2 else x-4,y-(14 if n==4 else 23)+k*15,8)
  star(x-27,y-68,9+6*u)
 if n in [3,12,16]:
  for x in ([252] if n==16 else [57,263]):
   y=168+14*v if n==3 else 142-16*u
   s=1 if x>160 else -1
   pill(x,y,x+5*s,y+47,15)
   pill(x,y+33,x-32*s,213,16,"#dadcea")
   for k in range(4):pill(x+(k-1.5)*12,y,x+(k-1.5)*(13+4*u),y-40-[0,13,8,1][k],6)
   pill(x,y,x-31*s,y-21,8);el(x,y,25,26,S,None)
   line([x-12*s,y-9,x+3*s,y-2,x+6*s,y+9],'#cc7252',2)
   if n==3:line([x-12,y-81,x,y-72,x+12,y-81],B,6)
 if n==5:
  for x,y in [(52,75),(258,109)]:
   for k in range(4):
    b=k*pi/2+.3;q1=12+9*u
    line([x+q1*cos(b),y+q1*sin(b),x+6*cos(b+.75),y+6*sin(b+.75),x+q1*cos(b+1.54),y+q1*sin(b+1.54)],R,7)
 if n==6:
  for x in [43,273]:
   poly([x-12,44,x+12,44,x+5,111+12*u,x-5,111+12*u],Y);el(x,131+12*u,8,9,Y)
 if n in [7,14]:
  for k in range(3):label(im,'Z',238+k*23,85-k*23+9*sin(a+k),22+k*4,col,-10)
  if n==7:
   for k in range(4):line([32+12*k,154,32+12*k,142-k*10],R if k<4*(1-u) else '#777688',8)
   line([25,108,80,164],R,6)
 if n==8:
  for s in [-1,1]:
   x=160+s*79
   for k in range(2):
    t=(j/10+k*.5)%1;el(x+s*t*55,96+68*t*t,8,11,B)
 if n==9:
  for k in range(4):el(43+k*19,189-17*abs(sin(a+k)),12+k*2,12+k*2,W)
  for s in [-1,1]:
   x=cx+s*(74+12*v);y=161+s*q*25
   pill(cx+s*50,187,x,y,13,'#dbdce7');el(x,y,18,17,S)
 if n==10:
  for k in range(3):
   t=(j/10+k/3)%1;el(267+10*sin(a+k),153-109*t,6+t*8,7+t*9,'#d9e1ec','#677283',2)
 if n==11:label(im,'?',263,67+11*v,68,col,-12)
 if n==15:
  for x,y in [(52,79),(260,120),(233,41)]:heart(x,y+9*v,12+8*u)
  for s in [-1,1]:pill(160+s*27,202,160+s*10,167-15*u,10)
 if n in [2,10,13,16]:
  for x,y in [(52,61),(81,31),(252,47)]:star(x,y,10+4*sin(a+x))
 im=border(im)
 if n==4:
  for k in range(2):label(im,'7'*11,160,201+38*k,43,col if not k else '#ffac40',0)
 else:label(im,names[n],160,222,60 if len(names[n])>=4 else 66,col,(-3 if n%2 else 3))
 return im
def save(n,frames):
 key=f'{n:02}' if type(n)==int else n
 folder=P('source/frames')/key;folder.mkdir(exist_ok=True)
 for j,f in enumerate(frames):f.save(folder/f'{j+1:03}.png')
 frames[0].save('export/'+key+'.png',save_all=True,append_images=frames[1:],duration=100,loop=3,disposal=0,blend=0)
if __name__=='__main__':
 import sys
 for n in map(int,sys.argv[1:] or range(1,17)):
  fs=[render(n,j) for j in range(10)]
  boxes=[f.getbbox() for f in fs];l,t,r,b=[fn(v) for fn,v in zip([min,min,max,max],zip(*boxes))]
  f2=[]
  for f in fs:
   z=f.crop((l,t,r,b));z.thumbnail((248,242) if n==1 else (306,258),I.Resampling.LANCZOS)
   h=I.new('RGBA',(max(270,z.width+12),270));h.alpha_composite(z,((h.width-z.width)//2,(270-z.height)//2));f2.append(h)
  print(n,l,t,r,b,flush=True);save(n,f2)
  if n==2:save('main',[ImageOps.pad(f,(240,240)) for f in f2])
 p=photos[2].crop((65,0,460,453));p.thumbnail((86,66));h=I.new('RGBA',(96,74));h.alpha_composite(p,((96-p.width)//2,4));border(h,1).save('export/tab.png')
