import sys, json
from PIL import Image
D=sys.argv[1]; item=sys.argv[2]; out=sys.argv[3]; zoom=int(sys.argv[4]) if len(sys.argv)>4 else 2
m=json.load(open(D+'/meta.json')); c=m['cell']
b=Image.open(D+'/strider_walk.png').convert('RGBA'); w=Image.open(D+'/strider_back_%s.png'%item).convert('RGBA')
sheet=Image.new('RGBA',b.size,(70,72,78,255))
for r,d in enumerate('NESW'):
    for f in range(8):
        box=(f*c,r*c,f*c+c,r*c+c); cell=Image.new('RGBA',(c,c),(70,72,78,255))
        bb=b.crop(box); ww=w.crop(box)
        if m['back_under'][d]: cell.alpha_composite(ww); cell.alpha_composite(bb)
        else: cell.alpha_composite(bb); cell.alpha_composite(ww)
        sheet.paste(cell,(f*c,r*c))
sheet=sheet.resize((sheet.width*zoom//2, sheet.height*zoom//2),Image.NEAREST); sheet.convert('RGB').save(out)
