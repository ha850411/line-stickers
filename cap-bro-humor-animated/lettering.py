"""One woven cap surface. Each key has a seam/brim intersection (x,y),
front panel roll and local radius, measured on the unlettered art."""
from PIL import Image, ImageDraw, ImageFont,ImageFilter
from scipy.ndimage import map_coordinates,gaussian_filter
import numpy as np
anchors=[
[(71,25,-4,59),(70,25,-4,59),(69,31,-4,59),(73,44,-4,59),(76,87,5,59)],
[(72,29,-3,59),(72,28,-3,59),(73,27,-3,59),(73,27,-3,59),(67,34,-4,59)],
[(73,29,-3,59),(73,27,-3,59),(73,24,-3,59),(73,21,-3,59),(73,18,-3,59)],
[(65,38,-4,60),(64,39,-4,60),(64,34,-4,60),(69,34,-4,60),(69,35,-4,60)],
[(70,39,-3,71),(70,39,-3,71),(70,39,-3,71),(72,50,-3,71),(74,61,-4,71)],
[(72,36,-3,71),(71,31,-3,71),(71,27,-3,71),(71,23,-3,71),(71,34,-3,71)],
[(70,30,-3,71),(70,26,-3,71),(70,21,-3,71),(70,23,-3,71),(70,24,-3,71)],
[(72,36,-4,71),(72,34,-4,71),(72,30,-4,71),(72,17,-4,71),None],
[(67,26,-10,57),(65,26,-10,55),(73,21,-15,43),None,None],
[(69,26,-6,60),(68,36,-6,60),(67,50,-6,60),(71,38,-6,60),(73,30,-6,60)],
[(79,27,-4,59),(76,29,10,59),(75,36,30,59),(75,36,31,59),(75,39,27,59)],
[(78,27,-4,58),(77,31,-4,58),(76,30,-4,58),(76,28,-4,58),(76,28,-4,58)],
[(76,28,-4,59),(76,27,-4,59),(76,26,-4,59),(76,18,-4,59),(76,16,-4,59)],
[(76,25,-5,59),(76,24,-5,59),(76,27,-5,59),(75,29,-17,59),(74,32,-24,59)],
[(78,30,-4,60),(78,28,-4,60),(78,25,-4,60),(78,25,-4,60),(78,23,-4,60)],
[(78,42,-3,60),(78,41,-3,60),(78,41,-3,60),(78,40,-3,60),(78,40,-3,60)]]
# Shared material in cylindrical coordinates, including seam, stitch relief and canvas grain.
def weave():
 rng=np.random.default_rng(81)
 y,x=np.indices((384,768))
 grain=rng.normal(0,4,x.shape)+4*np.sin((x+y)*.87)+3*np.sin((x-y)*.74)
 seam=-19*np.exp(-((x-384)/5)**2)+8*np.exp(-((abs(x-384)-9)/4)**2)
 thread=(abs(abs(x-384)-14)<2)&(y%19<12)
 cloth=grain+seam+thread*12+6*np.cos((x-310)/125)
 font=ImageFont.truetype('source/font.ttf',105)
 font.set_variation_by_axes([815])
 m=Image.new('L',(720,160));ImageDraw.Draw(m).text((8,2),'balensega',font=font,fill=255)
 logo=m.crop(m.getbbox()).resize((406,88),Image.Resampling.LANCZOS)
 m=Image.new('L',(768,384));m.paste(logo,(181,222))
 z=np.asarray(m,dtype=float)/255
 emboss=gaussian_filter(z,2)
 light=174+grain+14*np.sin(x*1.9+y*.35)+np.gradient(emboss,axis=0)*240
 mat=cloth*(1-z)+z*light-26*gaussian_filter(np.roll(z,5,axis=0),4)
 Image.fromarray(np.clip(mat+49,0,255).astype('uint8')).save('source/cap-material.png')
 return gaussian_filter(mat,1.8)
material=weave()
def label(c,i,k):
 anchor=anchors[i-1][k]
 if anchor is None:return c
 a=np.array(c);xs=np.where(a[20,:,3]>128)[0]
 x,y,roll,r=anchor
 x+= (0 if i==11 or (i==1 and k==4) else 6)
 x+=(xs[0]+xs[-1])//2-90
 yy,xx=np.indices((100,c.width))
 theta=np.radians(roll)
 u=(xx-x)*np.cos(theta)-(yy-y)*np.sin(theta)
 v=(xx-x)*np.sin(theta)+(yy-y)*np.cos(theta)
 # Project adjoining cap panels from their shared central seam.
 depth=np.clip((y+8)/48,.48,1.02)
 yaw=.44 if i==9 else .18 if i!=11 else .06
 h=(-v+.34*u*u/r)/depth
 tangent=(u-h*yaw)/(r*np.clip(1-.002*h,.75,1.1))
 longitude=np.arcsin(np.clip(tangent,-1,1))
 longitude-=yaw*(1-np.cos(longitude))
 U=384+longitude*512
 V=384-h*512/r
 mat=map_coordinates(material,[V,U],order=1,mode='nearest')
 band=a[:100,:,:3].astype(float)
 shade=gaussian_filter(band.mean(axis=2),1.3)
 weight=np.clip((384-abs(U-384))/115,0,1)*np.clip((V-10)/120,0,1)*np.clip((384-V)/35,0,1)
 weight*=np.clip((a[:100,:,3].astype(float)-100)/155,0,1)*np.clip((120-band[:,:,0])/42,0,1)
 surface=mat[:,:,None]*[1,.98,.92]+np.clip(shade[:,:,None]*.43+25,32,55)+[4,1,0]
 a[:100,:,:3]=np.clip(band+(surface-band)*weight[:,:,None],0,255)
 return Image.fromarray(a)
