"""Make site/fonts/icons.woff2: the signs of web/app.html for computers without the icon font of Windows. Needs fonttools and brotli."""
from math import cos,pi,sin
from pathlib import Path
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
def line(a,b,w=1.6):
    """A straight stroke as four corners."""
    (x,y),(u,v)=a,b;d=((u-x)**2+(v-y)**2)**.5;p,q=(v-y)/d*w/2,(u-x)/d*w/2
    return [(x+p,y-q),(u+p,v-q),(u-p,v+q),(x-p,y+q)]
def path(*points,w=1.6):return [line(a,b,w) for a,b in zip(points,points[1:])]+[dot(p,w/2) for p in points]
def dot(at,r):return [(at[0]+r*cos(i*pi/8),at[1]+r*sin(i*pi/8)) for i in range(16)]
# In a square of 24, y goes down.
SIGNS={
    0xE768:[[(7,4),(20,12),(7,20)]],
    0xE769:[[(6,4),(10,4),(10,20),(6,20)],[(14,4),(18,4),(18,20),(14,20)]],
    0xE892:[[(20,4),(20,20),(8,12)],[(4,4),(6.4,4),(6.4,20),(4,20)]],
    0xE893:[[(4,4),(16,12),(4,20)],[(17.6,4),(20,4),(20,20),(17.6,20)]],
    0xE76B:path((15,4),(7,12),(15,20)),0xE76C:path((9,4),(17,12),(9,20)),
    0xE8B1:path((3,7),(7,7),(16,17),(21,17))+path((3,17),(7,17),(10,13.7))+path((13,10.3),(16,7),(21,7))+path((18,4),(21,7),(18,10))+path((18,14),(21,17),(18,20)),
    0xE9E9:path((6,3),(6,21))+path((12,3),(12,21))+path((18,3),(18,21))+[dot((6,15),3),dot((12,8),3),dot((18,14),3)],
    0xE740:path((14,3.5),(20.5,3.5),(20.5,10))+path((10,20.5),(3.5,20.5),(3.5,14))+path((20.5,3.5),(14,10))+path((3.5,20.5),(10,14)),
    0xE73F:path((13.5,4),(13.5,10.5),(20,10.5))+path((4,13.5),(10.5,13.5),(10.5,20))+path((13.5,10.5),(20.5,3.5))+path((10.5,13.5),(3.5,20.5)),
}
def glyph(shapes):
    pen=TTGlyphPen(None)
    for s in shapes:
        s=[(round(x*1000/24),round((22-y)*1000/24)) for x,y in s]
        # All in one direction, or shapes that overlap would cut holes in each other.
        if sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(s,s[1:]+s[:1]))>0:s=s[::-1]
        pen.moveTo(s[0]);[pen.lineTo(p) for p in s[1:]];pen.closePath()
    return pen.glyph()
names={code:'u%X'%code for code in SIGNS};order=['.notdef',*names.values()]
font=FontBuilder(1000,isTTF=True);font.setupGlyphOrder(order);font.setupCharacterMap(names)
font.setupGlyf({'.notdef':glyph([]),**{names[c]:glyph(s) for c,s in SIGNS.items()}})
font.setupHorizontalMetrics({n:(1000,0) for n in order});font.setupHorizontalHeader(ascent=917,descent=-83)
font.setupNameTable(dict(familyName='Nadi Icons',styleName='Regular'));font.setupOS2(sTypoAscender=917,sTypoDescender=-83,usWinAscent=917,usWinDescent=83);font.setupPost()
font.font.flavor='woff2';font.save(Path(__file__).parent.parent/'site/fonts/icons.woff2')
