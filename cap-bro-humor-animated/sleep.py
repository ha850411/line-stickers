from PIL import Image
from pathlib import Path
import resvg_py,io
def build_sleep():
 base=Image.open('source/sleep.png').convert('RGBA')
 frames=[]
 for j,(r,angle) in enumerate([(23,-6),(29,-8),(35,-9),(39,-10),(41,-11),(40,-10),(36,-8),(30,-5),(22,-3),(15,-1),(12,0),(16,-3)],1):
  svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="1080" viewBox="0 0 320 270">
  <defs><radialGradient id="film" cx=".43" cy=".36" r=".64">
  <stop stop-color="#e9fcff" stop-opacity=".17"/><stop offset=".72" stop-color="#86d8ff" stop-opacity=".46"/><stop offset=".92" stop-color="#bcfaff" stop-opacity=".85"/><stop offset="1" stop-color="#82bced"/></radialGradient></defs>
  <g transform="translate(143 132) rotate({angle}) scale({r/40})">
  <path d="M0 -3 C-15 -4 -21 -29 -53 -29 A40 40 0 1 0 -27 41 Q-17 31 -13 15 Q-11 7 0 3 Z" fill="url(#film)" stroke="#316597" stroke-width="3.5" stroke-opacity=".68"/>
  <path d="M0 -3 C-15 -4 -21 -29 -53 -29 A40 40 0 1 0 -27 41 Q-17 31 -13 15 Q-11 7 0 3" fill="none" stroke="white" stroke-width="1.9"/>
  <path d="M-82 1 Q-77 -15 -60 -19" stroke="white" stroke-width="6" stroke-linecap="round" fill="none"/>
  <circle cx="-83" cy="11" r="3.8" fill="white"/>
  <path d="M-55 43 Q-39 44 -29 30" stroke="#fbebff" stroke-width="4" opacity=".88" stroke-linecap="round" fill="none"/>
  </g></svg>'''
  path=Path('source/frames/07')/f'{j:03}'
  path.with_suffix('.svg').write_text(svg)
  bubble=Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=svg))).resize(base.size,Image.Resampling.LANCZOS)
  f=Image.alpha_composite(base,bubble)
  f.save(path.with_suffix('.png'));frames.append(f)
 frames[0].save('export/07.png',save_all=True,append_images=frames[1:],duration=[150,150,150,160,230,160,150,150,150,160,230,160],loop=2)
if __name__=='__main__':build_sleep()
