"""What a character wears in the notch sits where it belongs: glasses on the eyes, a scarf under the chin, earmuffs at the ears."""
import json,os,re,sys,tempfile,zipfile
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');sys.path.insert(0,'app')
from PySide6.QtGui import QImage,QPainter
from PySide6.QtWidgets import QApplication
import acts,cloth,packs
from cast import Character,portrait
app=QApplication([]);bad=[]
def check(what,fine,note=''):
    print(('ok    ' if fine else 'FAIL  ')+what,'' if fine else note,flush=True)
    if not fine:bad.append(what)
U=8.;X,Y=120,170
def shot(c,outfit=None,kinds=()):
    im=QImage(240,240,QImage.Format_ARGB32_Premultiplied);im.fill(0);p=QPainter(im);portrait(p,c,X,Y,U,0.,0,kinds,1.4,outfit=outfit,options={});p.end();return im
def pixels(im):b=bytes(im.constBits());return [b[i:i+4] for i in range(0,len(b),4)]
def spots(a,b=None):
    """The points of a picture that are painted, or that differ from another one."""
    a=pixels(a);b=pixels(b) if b else None;return {(i%240,i//240) for i,v in enumerate(a) if (max(abs(x-y) for x,y in zip(v,b[i]))>12 if b else v[3]>40)}
def box(s):xs=[x for x,_ in s];ys=[y for _,y in s];return min(xs),min(ys),max(xs)+1,max(ys)+1
outfits={k:packs.clothes(json.loads(Path(f'themes/{k}/theme.json').read_text('utf8'))['outfit']) for k in ('countdown','books','first-snow')}
glasses={'face':outfits['countdown']['face']};scarf={'neck':outfits['first-snow']['neck']};muffs={'hat':outfits['first-snow']['hat']};unseen={'hat':{**outfits['first-snow']['hat'],'colors':{},'store':{}}}
with tempfile.TemporaryDirectory() as tmp:
    people={f.parent.name:f.parent for f in sorted(Path('characters').glob('*/character.json'))}
    for z in sorted(Path('characters/library').glob('*.zip')):
        m=re.fullmatch(r'(.+)-(\d+)-[0-9a-f]{12}',z.stem)
        if not m or m[1].endswith('-pixel') or (Path('characters')/m[1]).exists():continue
        with zipfile.ZipFile(z) as q:q.extractall(Path(tmp)/m[1]/m[2])
        people[m[1]]=next(iter((Path(tmp)/m[1]/m[2]).rglob('character.json'))).parent
    cast={k:Character(f) for k,f in people.items()};check('everybody is here',len(cast)>=29,len(cast))
    import story_portrait;REAL=getattr(story_portrait,'REAL',())
    off,wide,low,high={},{},{},{}
    for k,c in cast.items():
        plain=shot(c);l,t,r,b=box(spots(plain))
        if k in REAL:check(f'the face of {k} is left as it is',pixels(shot(c,glasses))==pixels(plain));continue
        g=box(spots(shot(c,glasses),plain));s=box(spots(shot(c,scarf),plain));e=box(spots(shot(c,muffs),shot(c,unseen)))   # a hat makes room for itself, so compare with an invisible one
        if g[0]<l-1.5*U or g[2]>r+1.5*U:off[k]=(g,(l,t,r,b))
        if s[0]<l-1.5*U or s[2]>r+1.5*U:wide[k]=(s,(l,t,r,b))
        if s[1]<t+(b-t)*.5 and not spots(shot(c,{'neck':{**scarf['neck'],'colors':{},'store':{}}}),plain):high[k]=(s,(l,t,r,b))   # jelly and cloth never hold still, so their pictures always differ
        if e[3]<t+(b-t)*.33:low[k]=(e,(l,t,r,b))   # over the head instead of at the ears
    check('glasses stay on the head',not off,off);check('a scarf stays under the head',not wide and not high,(wide,high));check('earmuffs reach the ears',not low,low)
    # The white eyes of these two can be found in the picture itself.
    for k in ('spider-man-stark','batman'):
        plain=shot(cast[k]);px=pixels(plain);l,t,r,b=box(spots(plain));eyes={(i%240,i//240) for i,v in enumerate(px) if v[3]>200 and min(v[:3])>165 and i//240>t+(b-t)*.3 and i//240<t+(b-t)*.78}
        g=box(spots(shot(cast[k],{'face':outfits['books']['face']}),plain));e=box(eyes);mid=abs((g[0]+g[2])/2-(e[0]+e[2])/2),abs((g[1]+g[3])/2-(e[1]+e[3])/2);check(f'the glasses of {k} are on the eyes',mid[0]<U and mid[1]<U and g[0]<=e[0]+U and g[2]>=e[2]-U,(g,e))
        for kind in ('scan','shades'):
            n=box({q for q in spots(shot(cast[k],None,(kind,)),plain) if e[1]-U<q[1]<e[3]+U and l-U<q[0]<r+U} or {(0,0)});m=(n[0]+n[2])/2-(e[0]+e[2])/2;check(f'and so are the ones for {kind}',abs(m)<U,(n,e))
    # On a living body they go where they are while he hangs: the eyes of the painted picture, not of the pixel drawing.
    for k in ('snowman','pinch','moko'):
        c=cast[k];seen=[];lay=cloth.lay;cloth.lay=lambda p,a,x,y,face=False:(seen.append(round(y,3)),lay(p,a,x,y,face))
        try:
            shot(c,glasses);im=QImage(240,240,QImage.Format_ARGB32_Premultiplied);im.fill(0);p=QPainter(im);p.translate(120,120);c.clothed(p,glasses,True);p.end()
        finally:cloth.lay=lay
        check(f'{k} wears them in the notch as on the rope',len(seen)==2 and seen[0]==seen[1],seen)
    # Sewing takes a while, so it is done once.
    n=[];sew=cloth.sew;cloth.sew=lambda *a:(n.append(1),sew(*a))[1]
    try:
        new=packs.clothes(json.loads(Path('themes/countdown/theme.json').read_text('utf8'))['outfit'])
        for _ in range(12):shot(cast['spider-man-stark'],new)
    finally:cloth.sew=sew
    check('nothing is sewn twice',len(n)<=len(new),(len(n),len(new)))
class Pen:
    """Notes the boxes that are filled."""
    def __init__(self):self.row=[]
    def fillRect(self,r,c):self.row.append((r.left(),r.right(),r.height(),r.top()))
    def __getattr__(self,k):return lambda *a:1.
for kind in ('sun','video'):
    fn=getattr(acts.Props,'do_'+kind)
    for w in (16,11,8):
        q=Pen();fn(acts.Props(q,acts.Face(-w/2,w/2,-6,0,0,3,6),1.4));lens=sorted(a for a in q.row if a[3]==-1 and a[2]>1.2)[:2];check(f'two glasses for {kind} on a face {w} wide, no bar',lens[0][2]<=1.05*(lens[0][1]-lens[0][0]) and len(lens)==2 and lens[1][0]-lens[0][1]>.3 and lens[0][0]>=-w/2-.01 and lens[1][1]<=w/2+.01,lens)
print(f'{len(bad)} failed' if bad else 'all fine',flush=True);sys.stdout.flush();os._exit(bool(bad))
