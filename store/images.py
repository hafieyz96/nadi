"""Makes the pictures of the Store package from host/nadi.png: python store/images.py <folder>"""
import sys
from pathlib import Path
from PIL import Image
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
icon=Image.open(Path(__file__).parent.parent/'host/nadi.png').convert('RGBA')
def save(name,size,part=1):
    """The icon fills this part of a square picture."""
    n=round(size*part);picture=Image.new('RGBA',(size,size))
    picture.paste(icon.resize((n,n),Image.LANCZOS),((size-n)//2,)*2);picture.save(out/(name+'.png'))
for scale in (100,200):
    save('StoreLogo.scale-%d'%scale,50*scale//100)
    save('Square44x44Logo.scale-%d'%scale,44*scale//100)
    save('Square150x150Logo.scale-%d'%scale,150*scale//100,.66)
for size in (16,24,32,48,256):
    for kind in ('','_altform-unplated','_altform-lightunplated'):save('Square44x44Logo.targetsize-%d%s'%(size,kind),size)
