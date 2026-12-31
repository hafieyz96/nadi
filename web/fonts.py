"""Makes web/fonts/ from the original files of Google Fonts, all under the SIL Open Font License or the Apache licence 2.0.
Run by hand, only to add a font: python web/fonts.py <folder with the originals>. Needs fonttools."""
import sys
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
# Family that the page uses, file here, original, weight in it. The fonts are changed (fewer letters), so they get names of their own.
FONTS=[(family,name,source,weight) for family,name,source,weight in (
    ('Nadi Hand','caveat.ttf','Caveat[wght].ttf',700),('Nadi Hand','caveat-thin.ttf','Caveat[wght].ttf',400),
    ('Nadi Note','gaegu.ttf','Gaegu-Bold.ttf',None),('Nadi Note','gaegu-thin.ttf','Gaegu-Regular.ttf',None),
    ('Nadi Diary','reenie.ttf','ReenieBeanie.ttf',None),
    ('Nadi Letter','dancing.ttf','DancingScript[wght].ttf',700),('Nadi Letter','dancing-thin.ttf','DancingScript[wght].ttf',400),
    ('Nadi Type','elite.ttf','SpecialElite-Regular.ttf',None),
    ('Nadi Chalk','chalk.ttf','CabinSketch-Bold.ttf',None),('Nadi Chalk','chalk-thin.ttf','CabinSketch-Regular.ttf',None),
    ('Nadi Tape','righteous.ttf','Righteous-Regular.ttf',None),('Nadi Marker','marker.ttf','PermanentMarker-Regular.ttf',None),
    ('Nadi Memoir','playfair.ttf','PlayfairDisplay-Italic[wght].ttf',700),('Nadi Memoir','playfair-thin.ttf','PlayfairDisplay-Italic[wght].ttf',400),
    ('Nadi Pixel','pixel.ttf','PixelifySans[wght].ttf',600),('Nadi Pixel','pixel-thin.ttf','PixelifySans[wght].ttf',400))]
LATIN=[*range(0x20,0x7f),*range(0xa0,0x180),*range(0x1e00,0x1f00),0x2013,0x2014,0x2018,0x2019,0x201c,0x201d,0x2026,0x2022,0x20ac]
if __name__=='__main__':
    here=Path(__file__).parent/'fonts';here.mkdir(exist_ok=True)
    for family,name,source,weight in FONTS:
        font=TTFont(Path(sys.argv[1])/source)
        if weight:font=instantiateVariableFont(font,{'wght':weight})
        o=subset.Options();o.layout_features=['kern','liga','calt','mark','mkmk'];o.name_IDs=[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14];o.notdef_outline=True;o.hinting=False
        s=subset.Subsetter(o);s.populate(unicodes=LATIN);s.subset(font)
        for id_,text in ((1,family),(3,'Nadi '+name),(4,family),(6,family.replace(' ','')+('-Thin' if 'thin' in name else ''))):font['name'].setName(text,id_,3,1,0x409)
        font.save(here/name);print(name,(here/name).stat().st_size,len(font.getBestCmap()))
