"""Place intact key drawings at one scale per animation, anchored at the torso."""
from PIL import Image
from lettering import label

def draw_key(row,i,k,main=False):
    w,h=(240,240) if main else (320,270)
    height=204 if i==4 else 218 if i==1 else 225 if i in (3,9,12,13,14) else 237
    if main: height=218
    scale=min(height/max(c.height for c in row),(w-22)/max(c.width for c in row))
    source=label(row[k],i,k)
    # A single similarity transform: no separate head/neck layers or local resampling.
    bottom=height+(23 if i==1 else 11)
    offset=([ -12,-6,0,6,12 ][k] if i==9 else 0)
    left=round(w/2+offset-source.width*scale/2)
    top=round(bottom-source.height*scale)
    assert left>=6 and top>=6 and left+source.width*scale<=w-6
    # Transparent padding keeps the antialiased edges of the source drawing.
    padded=Image.new('RGBA',(source.width+8,source.height+8))
    padded.paste(source,(4,4))
    matrix=(1/scale,0,4-left/scale,0,1/scale,4-top/scale)
    return padded.transform((w,h),Image.Transform.AFFINE,matrix,Image.Resampling.BICUBIC)
