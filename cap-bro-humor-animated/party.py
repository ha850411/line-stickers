from PIL import Image,ImageDraw,ImageFont
import numpy as np
from build_animated import add_white_sticker_border
sheet=Image.open('source/dab.png').convert('RGB')
font=ImageFont.truetype('source/font.ttf',100)
font.set_variation_by_axes([800])
mark=Image.new('RGBA',(650,180))
ImageDraw.Draw(mark).text((8,5),'balensega',font=font,fill='#fff9e9',stroke_width=1,stroke_fill='#fff9e9')
mark=mark.crop(mark.getbbox())
def party(j):
 k=[5,4,3,2,1,2,3,4][j]
 x=k%3*512;y=k//3*512
 a=np.array(sheet.crop((x,y,x+512,y+512)),int)
 r,g,b=a.transpose(2,0,1)
 alpha=np.clip((190-g+np.maximum(r,b))*4,0,255)
 a[:,:,1]=np.minimum(g,(r+b)//2+3)
 c=Image.fromarray(a.astype('uint8'));c.putalpha(Image.fromarray(alpha.astype('uint8')))
 mx,my,ang=[(186,128,16),(149,156,22),(138,171,23),(141,177,26),(95,197,29),(68,217,32)][k]
 m=mark.resize((79,16)).rotate(ang,expand=True,resample=Image.Resampling.BICUBIC)
 c.alpha_composite(m,(mx-m.width//2,my-m.height//2))
 f=Image.new('RGBA',(640,540))
 d=ImageDraw.Draw(f)
 for t in range(6):
  u=(t*47+j*32)%130
  v=100+t*48
  for xx in (18,478):
   d.polygon([(xx,v),(xx+88+u/6,v-26),(xx+130,v-18),(xx+8,v+8)],'#ff577a' if t%2 else '#ffd637','#361635',3)
 layer=Image.new('RGBA',f.size)
 layer.alpha_composite(c.resize((588,588)),(26,-29))
 f.alpha_composite(add_white_sticker_border(layer,8))
 font=ImageFont.truetype('source/font.ttf',134)
 font.set_variation_by_axes([900])
 title=Image.new('RGBA',(640,260));d=ImageDraw.Draw(title)
 for w,color in [(23,'white'),(15,'#32132e'),(0,'#fff04b')]:
  d.text((320,111),'skrrrr',anchor='mm',font=font,fill=color,stroke_width=w,stroke_fill=color)
 title=title.transform(title.size,Image.Transform.AFFINE,(1,.26,-34,0,1,0),Image.Resampling.BICUBIC).rotate(6,Image.Resampling.BICUBIC)
 f.alpha_composite(title,(0,303))
 return f.resize((320,270),Image.Resampling.LANCZOS)
fruit=Image.open('source/melon.png').convert('RGB')
def melon(k):
 x=k%3*512;y=k//3*512
 a=np.array(fruit.crop((x,y,x+512,y+512)),int)
 r,g,b=a.transpose(2,0,1)
 alpha=np.clip((100-g+np.maximum(r,b))*4,0,255)
 a[:,:,1]=np.minimum(g,np.maximum(r,b)+4)
 c=Image.fromarray(a.astype('uint8'));c.putalpha(Image.fromarray(alpha.astype('uint8')))
 mx,my,ang=([(334,59,-9)]*3+[(268,70,-11),(306,47,-3),(309,41,4)])[k]
 w=53 if k<4 else 76
 m=mark.resize((w,15)).rotate(ang,expand=True,resample=Image.Resampling.BICUBIC)
 c.alpha_composite(m,(mx-m.width//2,my-m.height//2))
 f=Image.new('RGBA',(640,540));f.alpha_composite(c.resize((476,476)),(74,4))
 if k in (1,3):
  d=ImageDraw.Draw(f)
  for x1,y1,x2,y2 in [(117,141,78,112),(113,163,54,158),(119,183,79,208)]:
   d.line((x1,y1,x2,y2),'#602417',16);d.line((x1,y1,x2,y2),'#ffd337',9)
 f=add_white_sticker_border(f,7)
 font=ImageFont.truetype('source/font.ttf',72);font.set_variation_by_axes([900])
 d=ImageDraw.Draw(f)
 for w,color in [(16,'white'),(10,'#173d28'),(0,'#fff5bc')]:
  for n,ch in enumerate('你要不要吃哈密瓜'):
   d.text((68+n*72,462),ch,anchor='mm',font=font,fill=color if w or n<5 else '#b6ff66',stroke_width=w,stroke_fill=color)
 return f.resize((320,270),Image.Resampling.LANCZOS)
