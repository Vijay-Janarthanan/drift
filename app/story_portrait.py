"""The notch shares an activity clock with the selected companion."""
from math import pi,sin,cos
import json
from pathlib import Path
from functools import lru_cache
from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QPainter,QColor,QPen
from motion import clamp
from kinds import wear
import acts
from suit_fx import line,tile,ring,flare
from stories import profile,module


@lru_cache(None)
def hats():
    return {d['id']:d['outfit']['hat'] for d in json.loads(
        Path(__file__).with_name('wardrobe.json').read_text('utf8')) if 'hat' in d.get('outfit',{})}


def costume(outfit,kinds,options):
    if (outfit or {}).get('hat'):return outfit
    choice={'Crown':'crown','Wizard':'wizard','Beanie':'knit-scarf'}.get(options.get('hat'))
    if 'holiday' in kinds or options.get('scene')=='Christmas':choice='knit-scarf'
    if choice and choice in hats():return {**(outfit or {}),'hat':hats()[choice]}
    return outfit


# Where the eyes are in the picture of a head: right of its middle and below it, and how wide the face is there,
# all in parts of the picture. A head may look to the side, and hair, a hat or shoulders make its picture wider.
SIGHT = {
    'batman':(.12,.11,.50), 'doctor-doom':(.02,-.045,.46), 'spider-man-stark':(.03,.06,.92),
    'thanos':(.09,-.045,.80), 'lupe':(.27,.11,.50), 'brook':(0.,.125,.44), 'chopper':(.015,.18,.46),
    'franky':(-.06,.08,.70), 'jinbe':(.01,.03,.54), 'luffy':(.035,.19,.52), 'nami':(.03,0.,.62),
    'robin':(.025,.02,.58), 'sanji':(.07,.115,.58), 'usopp':(.01,0.,.50), 'zoro':(.05,.16,.58)}
# These heads look like photographs of people. An outfit puts nothing on their faces.
REAL = ('thor','superman','doctor-strange','scarlet-witch')


def sight(who,w,h,eye):
    """The middle of the eyes and the width of the face, for a head of this size."""
    x,y,k=SIGHT.get(who,(0.,eye,1.))
    return x*w,y*h,k*w


def dress(p,outfit,who,w,h,eyes):
    """Put an outfit on the picture of a head. Its pieces are drawn for a face 16 wide with the middle at 0."""
    x,y,wide=eyes
    for k,piece in (outfit or {}).items():
        only={k:piece}
        p.save()
        if k=='hat' and piece['y']+len(piece['rows'])<=5:
            # A hat sits on the crown, over the middle of the head.
            width=max(map(len,piece['rows']))
            p.scale(clamp((w+1.2)/width,.5,1),1)
            p.translate(10-width/2-piece['x'],5-len(piece['rows'])-piece['y'])
            wear(p,only,acts.Face(-8,8,-h/2,0,0,0,0),soft=True)
        elif k=='hat':
            # Earmuffs and headbands: the cups go beside the eyes, outside the face, and the band as far up as it reaches.
            z=min(1.35*wide,1.14*w)/16
            p.translate(x,y)
            p.scale(z,clamp((y+h/2)/5,z,1.6*z))
            wear(p,only,acts.Face(-8,8,-5,0,0,3,5),soft=True)
        elif k=='face':
            if who not in REAL:
                p.translate(x,y)
                p.scale(wide/16,wide/16)
                wear(p,only,acts.Face(-8,8,-5,0,0,3,5),soft=True)
        else:
            p.translate(x,h/2)
            z=min(1.,max(1.1*wide,.6*w)/16)
            p.scale(z,z)
            wear(p,only,acts.Face(-8,8,-10,-5,0,-2,0),soft=True)
        p.restore()


def shades(p,eyes,t,weld=False):
    """Round sunglasses that fit the face."""
    from suit_views import _lenses
    x,y,wide=eyes
    z=clamp(wide/14,.36,1.)
    p.save()
    p.translate(x,y)
    p.scale(z,z)
    _lenses(p,acts.Face(-8,8,-5,0,0,3,5),t,weld)
    p.restore()


def expression(turn,phase,t,kinds,options):
    if not phase:return 0,0,0
    pitch=clamp(options.get('suit_pitch',0),-1,1)
    gaze=clamp(turn,-1,1)
    tilt=gaze*5
    if 'peek' in kinds:pitch=.93
    if 'throw' in kinds:tilt+=sin(22*t)*12
    if 'pull' in kinds:tilt+=sin(29*t)*6
    if 'nap' in kinds:pitch=.5+.24*sin(t*2.6)
    return gaze,pitch,tilt


def badge(p,look,kinds,t,side):
    if not set(kinds).intersection(('craft','encounter','festival','playtime','token')):return
    p.save()
    p.translate(8*side,-3+sin(t*5))
    p.rotate(13*sin(t*3.4))
    p.scale(.32,.32)
    module(look.id).icon(p,look.id,t)
    p.restore()


def imported(p,parts,x,base,unit,phase,turn,kinds,t,side,outfit,options,who=''):
    """A supplied open/blinking pair shares its anchor across both frames."""
    options=options or {}
    outfit=costume(outfit,kinds,options)
    hat=(outfit or {}).get('hat')
    box=parts.box['head']
    fit=min(15/box.width(),(10.4 if hat else 12.8)/box.height())
    w,h=box.width()*fit,box.height()*fit
    if not phase:t=1.4
    gaze,pitch,tilt=expression(turn,phase,t,kinds,options)
    dx,dy,bob=acts.bob(kinds,t) if phase else (0,0,0)
    if 'nap' in kinds:
        gaze=tilt=0
    elif phase:
        dy+=.19*sin(2.6*t)
    closed='nap' in kinds or (phase and acts.closed(kinds,t))
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(x+unit*(dx+.85*gaze),base+unit*(dy+.64*pitch-h/2))
    p.rotate(tilt+bob)
    p.scale(unit,unit)
    p.save()
    p.scale(fit,fit)
    p.translate(-box.center().x(),-box.center().y())
    parts.draw(p,'head-shut' if closed else 'head')
    p.restore()
    if phase and parts.clips.get('clip-karate',{}).get('effect')=='karate' and 'nap' not in kinds:
        # A short, occasional breath. Use the face's transform, including gaze.
        for i in range(3):
            u=(t-.21*i)%5.2/1.47
            if u>=1:continue
            k=sin(u*pi)
            x=w*(.13+.42*u)+.69*sin(7*u+1.1*i)*k
            y=h*(.29-.75*u)
            r=(.76+.23*i)*k**.52
            if r>.08:
                ring(p,x,y,r,'#be93e4ff',.43)
                ring(p,x,y,r*.8,'#f3feff',.29,90,63)
    eyes=sight(who,w,h,.15)
    face=acts.Face(-w/2,w/2,-h/2,eyes[1],clamp(eyes[0],-1.4,1.4),.33*h,h/2,*eyes[::2])
    dress(p,outfit,who,w,h,eyes)
    props=acts.Props(p,face,t,side=side,bare=True)
    if 'sun' in kinds and 'nap' not in kinds:shades(p,eyes,t)
    props.draw(k for k in kinds if k not in ('music','calls'))
    if 'nap' not in kinds and ('music' in kinds or 'calls' in kinds):
        # The shared band has ear cups at ±7.8 units and emits rising notes.
        from suit_views import headphones
        p.scale(clamp(w/16,.42,1.),1.)
        headphones(p,face,t,'calls' in kinds)
    p.restore()


def miniature(p,look,x,base,unit,phase,turn,kinds,t,side,outfit,options):
    """Centre authored cutouts by their actual bounds. Heads are not top-left anchored."""
    parts=look.parts
    box=parts.box['head']
    colour=profile(look.id)[1]
    options=options or {}
    outfit=costume(outfit,kinds,options)
    t=t if phase else 1.4
    gaze,pitch,tilt=expression(turn,phase,t,kinds,options)
    dx,dy,bob=acts.bob(kinds,t) if phase and kinds else (0,0,0)
    shut=bool(phase and acts.closed(kinds,t)) or 'nap' in kinds
    hat=(outfit or {}).get('hat')
    scale=min(14.5/box.width(),(10.5 if hat else 12.8)/box.height())
    w,h=box.width()*scale,box.height()*scale
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(x+unit*(dx+.85*gaze),base+unit*(dy+.68*pitch-h/2))
    p.rotate(tilt+bob)
    p.scale(unit,unit)
    p.save()
    p.scale(scale,scale)
    p.translate(-box.center().x(),-box.center().y())
    parts.draw(p,'head-shut' if shut else 'head')
    p.restore()
    eye={'thor':.03,'superman':.03,'doctor-strange':.03,'scarlet-witch':.06}.get(look.id,.075)
    eyes=sight(look.id,w,h,eye)
    ex,ey,wide=eyes
    f=acts.Face(-w/2,w/2,-h/2,ey,clamp(ex,-1.4,1.4),h*.30,h/2,ex,wide)
    dress(p,outfit,look.id,w,h,eyes)
    props=acts.Props(p,f,t,side=side,bare=True)
    props.draw(k for k in kinds if k not in ('music','calls'))
    if 'nap' in kinds:
        # Several supplied sheets use the same art for head and head-shut.
        # Rest a sleep mask on the eye line while keeping the breath visible.
        p.save()
        p.translate(ex,ey)
        p.rotate(-3)
        span=wide*.48
        tile(p,-span,-1.66,span*2,3.5,1.42,'#273556',colour)
        for dx in (-span*.46,span*.46):
            line(p,dx-.75,-.06,dx,.29,'#deefff',.34)
            line(p,dx,.29,dx+.75,-.06,'#deefff',.34)
        p.restore()
    elif 'music' in kinds or 'calls' in kinds:
        from suit_views import headphones
        p.save()
        p.scale(clamp(w/15.6,.6,1.),1.)
        headphones(p,f,t,'calls' in kinds)
        p.restore()
    elif 'shades' in kinds or 'weld' in kinds or 'sun' in kinds:
        shades(p,eyes,t,'weld' in kinds)
    elif 'focus' in kinds or 'scan' in kinds or acts.glasses(kinds):
        if 'focus' in kinds or 'scan' in kinds:
            tile(p,ex-wide*.47,ey-1.5,wide*.94,3.1,1.1,'#255584','#96ddff')
            flare(p,ex+sin(3*t)*wide*.31,ey,1.7,'#95efff',.96)
        else:
            for j in (-1,1):
                tile(p,ex+j*wide*.22-wide*.17,ey-1.4,wide*.34,2.9,.67,'#664497c2','#121824')
            line(p,ex-wide*.05,ey,ex+wide*.05,ey,'#121824',.45)
    if 'throw' in kinds or 'pull' in kinds:
        if 'pull' in kinds:props.sweat()
        else:
            for j in (-1,1):props.g('star',j*7,-4+sin(4*t+j),'#ffe67a',.6,1,(t*180)%360)
    badge(p,look,kinds,t,side)
    if phase and options.get('suit_mask',0)>.2:
        ring(p,0,0,max(w,h)*.55,colour,.58,(t*90)%360,81)
    p.restore()
