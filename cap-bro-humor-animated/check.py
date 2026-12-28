from build import *
from base64 import b64encode
acts='尷尬冰封，抖動瞇眼再睜開|稱讚，豎拇指眨眼笑|勸和，雙手下壓閉眼呼氣|讚嘆，比七抬手瞪眼|不爽，怒眉張嘴冒火|驚訝，歪頭張大嘴|離線，吹泡泡訊號消失|大笑，搖頭噴淚|逃跑，擺臂揚塵|耍帥，柴犬叼菸滑下墨鏡|疑惑，歪頭轉眼|拒絕，閉眼搖頭舉掌|自告奮勇，星星眼比讚|疲倦，垂頭打呵欠|求情，愛心眼合掌|回覆，舉手瞇眼笑'.split('|')
P('brief.md').write_text('# 鴨舌帽阿弟動動版\n台灣群聊用。沿用原包圓臉、黑帽灰帽 T、白襯衫與黑衣睡相，以漫畫眉眼、深色粗線、白邊及 Noto Sans TC 黑體搭配照片。第十張為橘白柴犬。每格 100 ms，第 1 格定調，2–5 格蓄勢，第 6 格表情高點，7–10 格回到起勢，每輪 1 秒共 3 輪。\n\n'+'\n'.join(f'{i:02}. {names[i]}　{v}' for i,v in enumerate(acts,1)))
keys=[f'{i:02}' for i in range(1,17)]+['main','tab']
out=[];html='''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>鴨舌帽阿弟</title><style>body{background:#e3eff7;font:16px system-ui;text-align:center}body.b{background:#292739;color:white}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(42vw,240px),1fr));max-width:1200px;margin:auto}img{width:100%;cursor:pointer}button{padding:10px;margin:10px}</style><h2>鴨舌帽阿弟　動動版</h2><button onclick="location.reload()">全部重播</button><button onclick="document.body.classList.toggle('b')">切換背景</button><main>'''
sheet=I.new('RGB',(900,16*77),'#a1afbe')
with zipfile.ZipFile('stickers.zip','w',8) as z:
 for i,k in enumerate(keys):
  f=P('export',k+'.png');size=f.stat().st_size;im=I.open(f);w,h=im.size
  assert size<1000000 and im.mode=='RGBA' and im.format=='PNG'
  assert (w,h)==(96,74) if k=='tab' else (w,h)==(240,240) if k=='main' else w<=320 and h<=270 and max(w,h)>=270
  assert im.n_frames==(1 if k=='tab' else 10)
  seen=set()
  for j in range(im.n_frames):
   im.seek(j);im.load();assert im.getchannel('A').getextrema()==(0,255)
   if k!='tab':
    assert im.info['duration']==100 and im.info['loop']==3
    assert im.tobytes()==I.open(f'source/frames/{k}/{j+1:03}.png').tobytes()
    seen.add(im.tobytes())
    if i<16:
     p=im.copy();p.thumbnail((90,77));sheet.paste(p,(j*90,i*77),p)
  assert k=='tab' or len(seen)>=5
  out.append(f'PASS {k}.png {w}×{h} {size} bytes '+('static' if k=='tab' else '10 × 100ms × 3 = 3s'))
  z.write(f,f.name)
  if i<16:html+=f'<div><img alt="{names[i+1]}" onclick="this.src=this.src" src="data:image/png;base64,{b64encode(f.read_bytes()).decode()}"><br>{k}　{names[i+1]}</div>'
with zipfile.ZipFile('stickers.zip') as z:
 assert z.testzip()==None and z.namelist()==[k+'.png' for k in keys] and P('stickers.zip').stat().st_size<60000000
 out.append('PASS ZIP CRC, 18 root files, '+str(P('stickers.zip').stat().st_size)+' bytes')
P('review/validation_report.txt').write_text('\n'.join(out));print(out[-1])
P('review/preview.html').write_text(html+'</main>');sheet.save('review/frames.jpg',quality=90)
