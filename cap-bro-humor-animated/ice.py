from PIL import Image, ImageDraw, ImageOps
import numpy as np,math
def freeze(f,j):
 p=[.42,.56,.7,.83,.94,1,1,1,.48,.14][j]
 size=f.size
 def blank():return Image.new('RGBA',size)
 shell=blank();d=ImageDraw.Draw(shell)
 outline=[(9,38),(36,6),(271,6),(309,32),(309,222),(281,250),(38,250),(9,226)]
 d.polygon(outline,'#87e6ff','white',4)
 d.polygon([(14,39),(38,11),(272,11),(303,34),(277,47),(33,51)],'#edffff')
 d.polygon([(14,40),(34,50),(41,218),(14,224)],'#4ba6ea')
 d.polygon([(304,35),(285,48),(276,224),(304,221)],'#2279c6')
 d.polygon([(26,35),(290,35),(290,219),(26,219)],'#318bd2')
 for i in range(32):
  x=(i*73)%272+24;y=(i*47)%176+38
  d.polygon([(x,y),(max(20,x-44),min(226,y+47)),(min(293,x+15),min(230,y+63))],['#66c9f6','#54b3f2','#7edfff'][i%3])
 y,x=np.indices((270,320))
 edge=np.minimum.reduce([x/158,(320-x)/158,y/140,(253-y)/140])+.035*np.sin(x*.21+y*.11)+.04*np.cos(y*.17-x*.14)
 def mask(t):return Image.fromarray((255*np.clip((t-edge)*15,0,1)).astype('uint8'))
 base=shell.copy();base.putalpha(mask(p*1.4+.04))
 base.putalpha(Image.fromarray(np.minimum(np.asarray(base.getchannel("A")),np.asarray(shell.getchannel("A")))))
 base.alpha_composite(f)
 frost=ImageOps.colorize(base.convert('L'),'#003575','#cfffff',mid='#41bcef')
 frost.putalpha(base.getchannel('A'))
 cold=Image.blend(base,frost,.77)
 glass=blank();g=ImageDraw.Draw(glass)
 for a in (28,232,259):
  g.polygon([(a,20),(a+24,20),(a-69,233),(a-98,233)],(235,255,255,72))
 g.line(outline+[outline[0]],(255,255,255,245),4)
 g.line([(24,41),(43,21),(264,21),(292,42),(292,214),(266,236),(50,236),(24,213),(24,41)],(190,247,255,220),4)
 for a in range(33,292,16):
  h=7 if 98<a<220 else 9+(a*17)%37
  g.polygon([(a-6,20),(a,20+h),(a+7,20)],(213,255,255,195))
  g.line([(a-4,21),(a,19+h)],'white',2)
 for cx,cy,r in [(49,71,26),(266,157,29),(57,195,18),(269,58,13)]:
  for m in range(6):
   t=m*math.pi/3+j*.05
   def pt(l,u=0):return (cx+l*math.cos(t+u),cy+l*math.sin(t+u))
   g.line([(cx,cy),pt(r)],'white',3)
   for u in (-.42,.42):g.line([pt(r*.51),pt(r*.85,u)],'white',2)
 if j>=6 and j<=8:
  for a in range(7):
   pts=[(190,154)]+[(190+int(l*math.cos(a*.9+.14*(-1)**l)),154+int(l*math.sin(a*.9+.14*(-1)**l))) for l in (17,34,53,80,119,156)[:3 if j==6 else 6]]
   g.line(pts,'#2c85bb',4);g.line(pts,'white',2)
 glass.putalpha(Image.fromarray(np.minimum(np.asarray(glass.getchannel('A')),np.asarray(shell.getchannel('A')))))
 glass.putalpha(Image.fromarray(np.minimum(np.asarray(glass.getchannel("A")),np.asarray(base.getchannel("A")))))
 cold.alpha_composite(glass)
 result=Image.composite(cold,base,Image.fromarray(np.maximum(np.asarray(mask(p*1.2)),np.clip((103-y)*12,0,255).astype("uint8"))))
 return result
