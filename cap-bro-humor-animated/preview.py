from build import *
for j,c,name in [(0,'#eef3fa','light'),(0,'#292739','dark'),(5,'#626e85','peak')]:
 a=I.new('RGB',(960,840),c)
 for n in range(16):
  p=I.open(f'export/{n+1:02}.png');p.seek(j);p=p.convert('RGBA');p.thumbnail((240,210));a.paste(p,(240*(n%4)+(240-p.width)//2,210*(n//4)),p)
 a.save(f'review/{name}.png')
