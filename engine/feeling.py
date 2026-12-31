"""What a song is about, from the words of its lyrics, in Malay, Indonesian and English. It helps to choose letters and colours that suit."""
import re

# feeling: (how much one word says, the words). A star stands for any ending.
WORDS={
    'heartbreak':(1.,"""cry crying cried tears tear lonely alone goodbye broken broke pain hurt* heartbreak leaving lost losing sorry regret sorrow die dying apart bleed empty
        tangis* menangis tangisan airmata sepi sunyi sendiri sendirian luka terluka sakit kecewa sedih kesedihan derita menderita hancur perit pedih duka perpisahan berpisah pisah
        tinggalkan ditinggalkan meninggalkan hilang kehilangan sesal menyesal maaf maafkan tersakiti menyakiti remuk rapuh patah kecundang pilu"""),
    'longing':(1.,"""miss missing waiting wait return faraway distance someday
        rindu merindu merindukan kerinduan rinduku pulang pulanglah tunggu menunggu menanti nanti nantikan penantian kembali kembalilah jauh berjauhan andai seandainya harap harapan"""),
    'love':(.6,"""love loving lover darling kiss* heart baby forever beautiful adore sweetheart honey
        cinta cintaku cintamu mencintai mencintaimu bercinta sayang sayangku menyayangi kasih kasihku kekasih asmara peluk pelukan dakap setia jodoh bidadari hati hatiku hatimu selamanya"""),
    'memory':(1.,"""remember memory memories yesterday nostalgia childhood photograph* younger
        kenangan kenang mengenang terkenang ingat ingatan teringat semalam kisah cerita dahulu dulu memori zaman masa silam"""),
    'joy':(1.,"""dance dancing happy party sunshine smile smiling laugh* celebrate fun summer sing
        gembira bahagia senyum senyuman tersenyum ketawa tertawa tawa menari joget ceria riang girang suka berdendang pesta indah"""),
    'night':(.8,"""night midnight moon moonlight stars sleep dream dreams dreaming rain
        malam bulan bintang mimpi bermimpi hujan tidur lena senja purnama"""),
}
ONE={};ANY={}
for feeling_,(weight_,words_) in WORDS.items():
    for word_ in words_.split():(ANY if word_[-1]=='*' else ONE)[word_.strip('*')]=(feeling_,weight_)

def feelings(lyrics):
    """{'feel love':3,…}: at most the two that these lyrics speak of most, or {} when no feeling stands out."""
    text=' '.join([c.text for c in lyrics.cues] or [' '.join(p) if isinstance(p,(list,tuple)) else str(p) for p in lyrics.plain]).casefold()
    words=re.findall(r"[^\W\d_]+",text);count={}
    for w in words:
        found=ONE.get(w) or next((v for k,v in ANY.items() if w.startswith(k)),None)
        if found:count[found[0]]=count.get(found[0],0)+found[1]
    # A word here and there says nothing. In a song about it, more than one word in fifty does.
    best=sorted((n,f) for f,n in count.items() if n>=max(2,len(words)*.012))[::-1][:2]
    return {'feel '+f:round(n,1) for n,f in best if n>=best[0][0]*.6}
