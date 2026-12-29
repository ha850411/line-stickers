from PIL import Image
s=Image.new('RGB',(800,16*110),'#8891a1')
for i in range(1,17):
 for j in range(5):
  c=Image.open(f'source/frames/{i:02}/{j+1:03}.png').crop((60,0,260,138)).resize((160,110))
  s.paste(c,(160*j,110*(i-1)),c)
s.save('review/check.png')
