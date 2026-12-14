# Contrast of the warm colours (COLORS.md): WCAG relative luminance; writes ratios.json in the current folder.
import json,sys
def hx(c):
    c=c.lstrip('#'); return tuple(int(c[i:i+2],16)/255 for i in (0,2,4))
def lum(rgb):
    f=lambda v: v/12.92 if v<=0.03928 else ((v+0.055)/1.055)**2.4
    r,g,b=map(f,rgb); return 0.2126*r+0.7152*g+0.0722*b
def over(fg,a,bg): return tuple(fg[i]*a+bg[i]*(1-a) for i in range(3))
def cr(a,b):
    la,lb=lum(a),lum(b); return (max(la,lb)+0.05)/(min(la,lb)+0.05)
P={
 'light':dict(bg='#f4efe4',surface='#fffdf8',field='#f6f1e6',menu='#fffdf8',text='#22201b',text2='#4a4538',muted='#6f6858',
   accent='#7a10e0',accentText='#6a0dc4',onAccent='#ffffff',dangerBg='#fff1f0',dangerText='#7a1212',dangerIcon='#c81e1e',
   warn='#8a5205',userBg='#ebe1f6',newBg='#7a10e0',newText='#ffffff',dot='#15803d'),
 'd1':dict(bg='#1c1814',surface='#26211b',field='#2a241e',menu='#221d18',text='#f3ede4',text2='#d8cfc2',muted='#ab9f8f',
   accent='#7c12e6',accentText='#c9a8ff',onAccent='#ffffff',dangerBg='#3a1b17',dangerText='#ffd6d0',dangerIcon='#ff8a7a',
   warn='#f5bd4f',userBg='#33284a',newBg='#cdb0ff',newText='#1c1226',dot='#22c55e'),
 'd2':dict(bg='#211a14',surface='#2c231b',field='#30271f',menu='#271f18',text='#f5ece0',text2='#dbcfbf',muted='#b0a08b',
   accent='#7c12e6',accentText='#cdaeff',onAccent='#ffffff',dangerBg='#3e1c16',dangerText='#ffd6d0',dangerIcon='#ff8a7a',
   warn='#f7c25a',userBg='#382a48',newBg='#d0b4ff',newText='#1c1226',dot='#22c55e'),
 'd3':dict(bg='#261c12',surface='#33261a',field='#372a1e',menu='#2d2117',text='#f7ecdc',text2='#ded0bc',muted='#b6a389',
   accent='#7c12e6',accentText='#d2b4ff',onAccent='#ffffff',dangerBg='#431d14',dangerText='#ffd8cf',dangerIcon='#ff8f7a',
   warn='#f9c662',userBg='#3d2c45',newBg='#d4b8ff',newText='#1c1226',dot='#22c55e'),
}
checks=[('Body text on background','text','bg'),('Body text on card','text','surface'),('Second text on card','text2','surface'),
 ('Quiet labels on card','muted','surface'),('Quiet labels on background','muted','bg'),('Link / accent text on background','accentText','bg'),
 ('Link / accent text on card','accentText','surface'),('New chat button text','newText','newBg'),('Photograph button text','onAccent','accent'),('Scam warning and tag text','dangerText','dangerBg'),
('Amber deadline date on card','warn','surface'),('Source chip text','text2','field'),
 ('Question bubble text','text','userBg'),('Drawer text','text','menu')]
checks3=[('Scam icon and border on warning box','dangerIcon','dangerBg'),('New chat button against background','newBg','bg'),('Connection dot on card','dot','surface')]
out={}
for k,p in P.items():
    r={n:round(cr(hx(p[a]),hx(p[b])),2) for n,a,b in checks}
    r3={n:round(cr(hx(p[a]),hx(p[b])),2) for n,a,b in checks3}
    print(k,'3:1 checks',r3); r.update({'*'+n:v for n,v in r3.items()})
    out[k]=r
    bad=[n for n,v in r.items() if v<(3 if n.startswith('*') else 4.5)]
    print(k, 'min', min(r.values()), 'FAIL:' ,bad)
json.dump({'pal':P,'ratios':out,'checks':[c[0] for c in checks],'checks3':[c[0] for c in checks3]},open('ratios.json','w'),indent=1)
