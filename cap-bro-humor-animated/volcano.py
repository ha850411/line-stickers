from PIL import Image
import io,resvg_py
from pathlib import Path
def volcano(j):
 power=[.42,.52,.69,.86,1,.95,.78,.56][j]
 parts=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 270" width="960" height="810">
 <defs><linearGradient id="fire" x2="0" y2="1"><stop stop-color="#ed1836"/><stop offset=".56" stop-color="#ff6016"/><stop offset="1" stop-color="#ffbf18"/></linearGradient></defs>
 <g stroke-linejoin="round" stroke-linecap="round">''']
 for x,y,flip in [(54,107,1),(269,123,-1)]:
  parts.append(f'<g transform="translate({x} {y}) scale({flip} 1)">')
  parts.append(f'<g transform="scale(1 {power})">')
  parts.append('''<path d="M-16 0 Q-14 -30 -39 -49 L-15 -41 -30 -85 Q-8 -72 1 -41 L10 -95 19 -48 45 -76 29 -24 46 -33 18 4Z" fill="url(#fire)" stroke="#67172a" stroke-width="3"/>
  <path d="M-8 2L-21 -34 -6 -22 -13 -57 4 -32 11 -61 13 -28 27 -37 12 3Z" fill="#ffdf27"/>
  <path d="M-3 2L-6 -24 2 -12 9 -34 7 4Z" fill="#fff9ac"/></g>
  <path d="M-43 60Q-26 32 -18 0 Q0 -8 18 0L67 76 11 101 -43 88Z" fill="#592638" stroke="#391d34" stroke-width="3"/>
  <path d="M-42 61L-17 5 -22 47 -6 29 -20 83 -41 87Z" fill="#883544"/>
  <path d="M3 8L33 65 15 57 16 85 -6 87Z" fill="#362130"/>''')
  length=26+power*38
  parts.append(f'''<path d="M-18 0Q0 -8 18 0L27 16 15 11 24 37 5 18 -2 {length} -7 32 -21 52 -10 11 -25 20Z" fill="#ff4214"/>
  <path d="M-17 1Q0 -4 18 0L8 5 12 15 2 10 -3 {length*.72} -5 8 -16 16 -11 6Z" fill="#ffc518"/>
  <ellipse rx="15" ry="3" fill="#fff588"/>''')
  for m in range(6):
   t=((j+3*m)%8)/8
   px=(-1 if m%2 else 1)*(12+25*t)
   py=-12-(48+m*5)*4*t*(1-t)
   parts.append(f'<path transform="translate({px} {py}) rotate({j*40+m*42})" d="M-3 -5L4 -2 3 4 -3 3Z" fill="#ffdf31" stroke="#f32a13" stroke-width="2"/>')
  parts.append('</g>')
 parts.append('</g></svg>')
 s=''.join(parts)
 path=Path('source/volcano');path.mkdir(exist_ok=True)
 (path/f'{j+1:03}.svg').write_text(s)
 return Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=s))).resize((320,270),Image.Resampling.LANCZOS)
