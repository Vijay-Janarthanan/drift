"""The Volume page: one slider for the computer and one for each app. Nothing here touches the real sound."""
import os,sys,json,tempfile,time;from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen';sys.path[:0]=['app']
import native,bridge;native.foreground=lambda notice=False:((0,0,0,0),'',False,0,False);native.keypress=lambda:[];native.media=lambda *a:{};native.sensors=lambda:('','');bridge.gear=lambda:[]
pc=dict(vol=42,muted=False);native.volume=lambda d:(pc['vol'],pc['muted'])
import mixer
real_read,real_put=mixer.read,mixer.put
def volume_to(n):pc.update(vol=round(n),muted=False);return pc['vol'],False
def mute(on):pc['muted']=on;return pc['vol'],on
native.volume_to=volume_to;native.mute=mute
SPOT=os.sys.executable;apps={}
def reset():
    apps.clear();apps.update({'C:\\b\\browser.exe':dict(name='Browser',level=80,muted=False,live=False),'C:\\m\\music.exe':dict(name='Music player',level=100,muted=False,live=True),'system':dict(name='System sounds',level=100,muted=False,live=False)})
reset();asked=[];slow=[0]
def read():return [dict(id=k,path='' if k=='system' else k,**v) for k,v in apps.items()]
def put(id,level=None,muted=None):
    time.sleep(slow[0]);asked.append((id,level,muted))
    if id not in apps:return False
    if level is not None:apps[id].update(level=level,muted=False)
    if muted is not None:apps[id]['muted']=muted
    return True
mixer.read,mixer.put=read,put
outs=[dict(id='{1}.sp',name='Speakers',more='Realtek Audio',kind='Sound',on=True),dict(id='{1}.hp',name='Headphones',more='USB Audio Device',kind='Music',on=False),dict(id='{1}.tv',name='LG TV',more='NVIDIA High Definition Audio',kind='Screen',on=False)];used=[];refuse=[]
real_outs=getattr(mixer,'outputs',None)
def use(id):
    time.sleep(slow[0]);used.append(id)
    if refuse:raise OSError('Windows error 0x80070005')
    for a in outs:a['on']=a['id']==id
    pc['vol']=dict(zip(('{1}.sp','{1}.hp','{1}.tv'),(42,18,77)))[id]
mixer.outputs=lambda:[dict(a) for a in outs];mixer.use=use
from drift import *
import island,panels,command
from PySide6.QtCore import QEvent,QPointF,QPoint
from PySide6.QtGui import QMouseEvent,QWheelEvent
from PySide6.QtTest import QTest
bad=[]
def check(text,ok,more=''):print('ok  ' if ok else 'FAIL',text,(ascii(more) if not ok else ''),flush=True);bad.append(text) if not ok else None
app=QApplication([]);app.setQuitOnLastWindowClosed(False);room=tempfile.TemporaryDirectory();spot=Path(room.name)/'c.json'
spot.write_text(json.dumps(dict(season='Off',character='None',pet=False,hover=False,updates='Off',themeSync=False,claude=False,media=False,sensors=False,hotkey=False,downloads=False,askedStart=True,clipboard=False,motion=False,delay=9000000)))
h=Hub(app,spot);QTest.qWait(300);i=next(iter(h.windows.values()));m=h.handy.mixer
def calm(ms):
    """Wait, and on a busy computer until everything is done that was asked for."""
    QTest.qWait(ms);end=time.time()+15
    while (m.want or h.queued&{'mix','out'}) and time.time()<end:QTest.qWait(20)
def box(k):
    i.repaint();return next((r for r,a in i.items if a==k),None)
def at(k,f=.5):
    r=box(k);z=i.zoom;g=i.island();return QPoint(round(g.x()+(r.left()+r.width()*f)*z),round(g.y()+r.center().y()*z))
def mouse(kind,p):
    held=Qt.NoButton if kind==QEvent.MouseButtonRelease else Qt.LeftButton
    app.sendEvent(i,QMouseEvent(kind,QPointF(i.mapFromGlobal(p)),QPointF(p),Qt.NoButton if kind==QEvent.MouseMove else Qt.LeftButton,held,Qt.NoModifier))
def words(v):
    """What a page says."""
    import art;out=[];was=island.label,panels.label;spy=lambda p,x,y,a,b,t,*r:(out.append(str(t)),was[0](p,x,y,a,b,t,*r))[1]
    island.label=panels.label=spy;plain=QPainter.drawText;QPainter.drawText=lambda p,*a:(out.append(str(a[-1])),plain(p,*a))[1]
    try:i.repaint()
    finally:island.label,panels.label=was;QPainter.drawText=plain
    return out
def show():
    i.showpanel('Volume');i.leaveAt=0;h.next['mixer']=0;end=time.time()+5
    while not m.rows and time.time()<end:QTest.qWait(40)
    QTest.qWait(200)
# The way in.
i.showpanel('Tools');i.leaveAt=0;QTest.qWait(200);check('Tools has a tile for it',bool(box('Volume')),[k for _,k in i.items]);check('and the old one that only opened Windows settings is gone from there',not box('Output'))
i.activate('Volume');i.leaveAt=0;check('a click opens the page',i.panel=='Volume',i.panel);show()
ids=[a['id'] for a in m.rows];check('every app with sound is there, the ones playing first',ids==['C:\\m\\music.exe','C:\\b\\browser.exe','system'],ids)
text=words('Volume');check('by its name',{'Music player','Browser','System sounds'}<=set(text),text)
check('each has a slider and a mute button',all(box('level:'+k) and box('quiet:'+k) for k in [*ids,'main']))
tall=i.size_of('Volume')[1] if hasattr(i,'size_of') else i.wide('Volume')[1];check('and all of it fits on the page',max(r.bottom() for r,_ in i.items)<=tall<=590,(tall,max(r.bottom() for r,_ in i.items)))
# Sliding.
k='level:C:\\b\\browser.exe';asked.clear();mouse(QEvent.MouseButtonPress,at(k,.5));calm(60);check('pressing the slider sets that app',apps['C:\\b\\browser.exe']['level'] in range(44,57),apps);check('and only that one',{a[0] for a in asked}=={'C:\\b\\browser.exe'} and apps['C:\\m\\music.exe']['level']==100 and pc['vol']==42,asked)
slow[0]=.05;asked.clear();a=at(k,.5);b=at(k,.99)
for n in range(1,41):mouse(QEvent.MouseMove,a+(b-a)*n/40);QTest.qWait(4)
mouse(QEvent.MouseButtonRelease,b);check('the page follows at once',m.row('C:\\b\\browser.exe')['level']>=97,m.row('C:\\b\\browser.exe'));calm(400);slow[0]=0
check('a fast slide ends where the finger let go',apps['C:\\b\\browser.exe']['level']>=97,apps);check('without asking Windows for every step',0<len(asked)<20,len(asked));check('the notch stays where it is, and open',i.panel=='Volume' and not i.dragging)
mouse(QEvent.MouseButtonPress,at(k,.5));mouse(QEvent.MouseMove,at(k,.5)-QPoint(900,0));mouse(QEvent.MouseButtonRelease,at(k,.5)-QPoint(900,0));calm(150);check('far to the left is silent, not below',apps['C:\\b\\browser.exe']['level']==0,apps)
slow[0]=.3;h.next['mixer']=0;mouse(QEvent.MouseButtonPress,at(k,.8));mouse(QEvent.MouseButtonRelease,at(k,.8));late=m.row('C:\\b\\browser.exe')['level'];m.got([dict(a) for a in read()]);check('an older answer of Windows does not pull the slider back',m.row('C:\\b\\browser.exe')['level']==late>70,m.row('C:\\b\\browser.exe'));calm(700);slow[0]=0
# Mute.
i.activate('quiet:C:\\m\\music.exe');calm(150);check('mute silences one app',apps['C:\\m\\music.exe']['muted'] and not pc['muted'] and apps['C:\\m\\music.exe']['level']==100);h.next['mixer']=0;calm(1300);check('the page shows it',m.row('C:\\m\\music.exe')['muted'] and 'Muted' in words('Volume'),words('Volume'))
i.activate('quiet:C:\\m\\music.exe');calm(150);check('and again brings it back',not apps['C:\\m\\music.exe']['muted'])
apps['C:\\m\\music.exe']['muted']=True;m.got(read());mouse(QEvent.MouseButtonPress,at('level:C:\\m\\music.exe',.6));mouse(QEvent.MouseButtonRelease,at('level:C:\\m\\music.exe',.6));calm(150);check('moving the slider of a silent app makes it sound again',not apps['C:\\m\\music.exe']['muted'] and not m.row('C:\\m\\music.exe')['muted'])
# The whole computer.
mouse(QEvent.MouseButtonPress,at('level:main',.9));mouse(QEvent.MouseButtonRelease,at('level:main',.9));calm(200);check('the first slider is the whole computer',pc['vol'] in range(85,96) and h.vol==pc['vol'],(pc,h.vol));check('without the volume bar covering the page',not i.hud,i.hud)
i.activate('quiet:main');calm(150);check('with its own mute',pc['muted'] and h.muted);i.activate('quiet:main');calm(150)
def wheel(k,up):
    p=at(k);app.sendEvent(i,QWheelEvent(QPointF(i.mapFromGlobal(p)),QPointF(p),QPoint(),QPoint(0,120 if up else -120),Qt.NoButton,Qt.NoModifier,Qt.NoScrollPhase,False));calm(120)
apps['C:\\b\\browser.exe']['level']=50;m.got(read());was=pc['vol'];wheel(k,True);check('the wheel over an app changes that app',50<apps['C:\\b\\browser.exe']['level']<=60 and pc['vol']==was,(apps,pc));wheel(k,False);check('both ways',apps['C:\\b\\browser.exe']['level']==50)
# Quick hands: first louder, then silent, before Windows has answered.
B='C:\\b\\browser.exe';slow[0]=.15
m.step(B,4);m.step(B,4);m.quiet(B);calm(700);check('silent right after louder stays silent',apps[B]['muted'] and m.row(B)['muted'],(apps[B],m.row(B)));m.step(B,4);calm(400);check('and louder brings it back',not apps[B]['muted'])
m.step(B,4);m.step('main',4);m.step('main',4);m.quiet('main');calm(700);check('the same for the whole computer',pc['muted'] and h.muted,(pc,h.muted));m.quiet('main');calm(400)
m.ask('main',level=70);h.receive('volume',(20,False),None);check('a reading from before the slide does not pull the main slider back',h.vol==70,h.vol);check('and no bar pops up for it',not i.hud,i.hud);calm(300);slow[0]=0
# Apps come and go.
order=[a['id'] for a in m.rows];apps['C:\\m\\music.exe']['live']=False;apps['C:\\b\\browser.exe']['live']=True;apps['C:\\g\\game.exe']=dict(name='A game',level=70,muted=False,live=True);m.got(read());check('rows keep their place while the page is open, new ones come after them',[a['id'] for a in m.rows]==order+['C:\\g\\game.exe'],[a['id'] for a in m.rows])
del apps['C:\\g\\game.exe'];i.activate('quiet:C:\\g\\game.exe');calm(200);check('an app that closed meanwhile does no harm','C:\\g\\game.exe' not in [a['id'] for a in m.rows],m.rows)
for n in range(14):apps[f'C:\\x\\{n}.exe']=dict(name=f'App {n}',level=50,muted=False,live=n==13)
i.showpanel('');m.got(read());i.showpanel('Volume');i.leaveAt=0;h.next['mixer']=0;QTest.qWait(1300);check('with many apps the page still fits the screen, and the playing ones are on it',i.wide('Volume')[1]<=590 and box('level:C:\\x\\13.exe') and max(r.bottom() for r,_ in i.items)<=i.wide('Volume')[1],i.wide('Volume'))
apps.clear();m.got([]);check('nothing with sound is said in words',any('Apps show here' in a for a in words('Volume')),words('Volume'));reset()
def broken():raise OSError('no sound service')
mixer.read=broken;h.next['mixer']=0;QTest.qWait(1300);check('and a Windows without sound does no harm',i.panel=='Volume');mixer.read=read
i.showpanel('');asked.clear();h.next['mixer']=0;n=[0];mixer.read=lambda:(n.__setitem__(0,n[0]+1),read())[1];QTest.qWait(1500);check('nothing is read while the page is closed',n[0]==0,n);mixer.read=read
# Where the sound comes out.
def until(fn,secs=4):
    end=time.time()+secs
    while not fn() and time.time()<end:QTest.qWait(25)
    return bool(fn())
show();until(lambda:m.outs);text=words('Volume');check('the page says where the sound comes out','Speakers' in text,text);check('and that can be changed',bool(box('out:choose')),[k for _,k in i.items]);check('the settings of Windows are still there',bool(box('Sound settings')))
i.activate('out:choose');i.leaveAt=0;QTest.qWait(250);keys=[k for _,k in i.items];text=words('Volume');check('a press shows every output, by its name and its maker',{'out:{1}.sp','out:{1}.hp','out:{1}.tv'}<=set(keys) and {'Headphones','USB Audio Device','LG TV'}<=set(text),(keys,text))
tall=i.wide('Volume')[1];check('and they all fit',max(r.bottom() for r,_ in i.items)<=tall<=590 and not any(k.startswith('level:') for k in keys),(tall,keys));check('nothing is switched by looking',used==[])
i.activate('out:{1}.hp');i.leaveAt=0;check('a press on one switches to it',until(lambda:used==['{1}.hp']),used);check('the sliders are back',not m.choosing and until(lambda:box('level:main')));check('with the new name and its own volume',until(lambda:'Headphones' in words('Volume') and h.vol==18),(words('Volume'),h.vol));check('and no volume bar over it',not i.hud,i.hud)
used.clear();i.activate('out:choose');i.activate('out:{1}.hp');QTest.qWait(200);check('the one in use is not switched again',used==[] and not m.choosing,used)
i.activate('out:choose');QTest.qWait(100);i.activate('out:back');check('one can go back without a choice',not m.choosing and used==[])
slow[0]=.3;i.activate('out:choose');i.activate('out:{1}.tv');m.heard([dict(a) for a in outs]);check('an older answer does not show the old one again',next(a['id'] for a in m.outs if a['on'])=='{1}.tv',m.outs);until(lambda:h.vol==77);slow[0]=0
refuse.append(1);cards=[];card=island.Island.card;island.Island.card=lambda self,title,sub='',*a,**k:(cards.append((title,sub)),card(self,title,sub,*a,**k))[1]
i.activate('out:choose');i.activate('out:{1}.sp');check('a Windows that refuses is told in plain words',until(lambda:cards) and 'Speakers' in cards[0][0] and '0x' not in ''.join(cards[0]),cards);check('and the page shows what is true',until(lambda:next(a['id'] for a in m.outs if a['on'])=='{1}.tv'),m.outs);refuse.clear();island.Island.card=card
i.activate('out:choose');i.showpanel('');i.showpanel('Volume');i.leaveAt=0;check('the page opens with the sliders',not m.choosing);outs[1:]=[];h.next['outs']=0;until(lambda:len(m.outs)==1);i.repaint();check('with one output there is nothing to choose, only its name',not box('out:choose') and 'LG TV' not in words('Volume'),[k for _,k in i.items])
outs[0]['on']=True
for n in range(20):outs.append(dict(id=f'{{2}}.{n}',name=f'Output {n}',more='',kind='Sound',on=False))
h.next['outs']=0;until(lambda:len(m.outs)>9);i.activate('out:choose');QTest.qWait(200);i.repaint();check('very many still fit the screen',max(r.bottom() for r,_ in i.items)<=i.wide('Volume')[1]<=590 and box('out:{1}.sp'),i.wide('Volume'));i.activate('out:back')
twin=[dict(id='b',name='Studio FHD',more='NVIDIA',kind='Screen',on=False),dict(id='s',name='Speakers',more='2- USB Audio Device',kind='Sound',on=True),dict(id='a',name='Studio FHD',more='NVIDIA',kind='Screen',on=False)]
m.target='';m.heard(twin);was={a['id']:a['name'] for a in m.outs};check('two screens of the same name can be told apart',was=={'a':'Studio FHD 1','b':'Studio FHD 2','s':'Speakers'},was);m.heard([{**a,'on':a['id']=='b'} for a in twin]);check('and keep their number when one is chosen',{a['id']:a['name'] for a in m.outs}==was and m.out['id']=='b',m.outs)
check('the count Windows puts before a maker is left out',next(a['more'] for a in m.outs if a['id']=='s')=='USB Audio Device',m.outs)
pair=[dict(id='a',name='Headset',more='Jabra Evolve 20',kind='Music',on=True),dict(id='b',name='Headset',more='2- Jabra Evolve 20',kind='Music',on=False)];m.heard(pair);check('two headsets of one make as well',[a['name'] for a in m.outs]==['Headset 1','Headset 2'] and {a['more'] for a in m.outs}=={'Jabra Evolve 20'},m.outs)
outs[:]=[dict(id='{1}.sp',name='Speakers',more='',kind='Sound',on=True),dict(id='{1}.hp',name='Headphones',more='',kind='Music',on=False)];h.next['outs']=0;until(lambda:len(m.outs)==2 and m.out['id']=='{1}.sp');cards=[];island.Island.card=lambda self,title,sub='',*a,**k:cards.append((title,sub));fine=native.volume
def mute_screen(d):raise ValueError('missing value')
native.volume=mute_screen;used.clear();i.activate('out:choose');i.activate('out:{1}.hp');until(lambda:used and not m.target);calm(200);check('an output without a volume of its own is no failure',used==['{1}.hp'] and not cards and m.out['id']=='{1}.hp',(used,cards,m.outs));native.volume=fine;island.Island.card=card
i.activate('out:choose');calm(150);level=h.vol;i.repaint();p=at('out:{1}.sp');app.sendEvent(i,QWheelEvent(QPointF(i.mapFromGlobal(p)),QPointF(p),QPoint(),QPoint(0,120),Qt.NoButton,Qt.NoModifier,Qt.NoScrollPhase,False));calm(120);check('the wheel over the list changes no volume',h.vol==level and 'mix' not in h.queued,(level,h.vol));i.activate('out:back')
n=[0];i.showpanel('');h.next['outs']=0;mixer.outputs=lambda:(n.__setitem__(0,n[0]+1),[])[1];QTest.qWait(1200);check('nobody asks while the page is closed',n[0]==0,n)
# The other ways in.
rows=command.read('mixer',(),None,h.o);check('the command box finds it',any(a.do==('page','Volume') for a in rows),[a.do for a in rows]);rows=command.read('sound',(),None,h.o);check('also as sound',any(a.do==('page','Volume') for a in rows),[a.do for a in rows])
i.activate('Output');i.leaveAt=0;check('the speaker on the music page opens it too',i.panel=='Volume',i.panel);opened=[];import studio;studio.QDesktopServices.openUrl=lambda u:opened.append(u.toString());show();i.activate('Sound settings');check('the settings of the computer are one click further',len(opened)==1,opened)
was=panels.WIN;panels.WIN=mixer.WIN=False;m.got([]);text=words('Volume');check('a Mac has the one slider and says why',box('level:main') and any('macOS' in a for a in text),text);panels.WIN=mixer.WIN=was
# The real reader, looking only.
if WIN:
    worker_init()
    try:rows=real_read();fine=all(a['id'] and a['name'] and 0<=a['level']<=100 and type(a['muted']) is bool and type(a['live']) is bool for a in rows) and len({a['id'] for a in rows})==len(rows);check(f'Windows answers with the real apps ({len(rows)})',fine,rows)
    except OSError as ex:print('skip: no sound on this computer',ascii(ex))
    try:rows=real_outs();check(f'and with the real outputs ({len(rows)})',sum(a['on'] for a in rows)<=1 and all(a['id'] and a['name'] and a['kind'] in ('Sound','Music','Screen') for a in rows) and len({a['id'] for a in rows})==len(rows),rows)
    except OSError as ex:print('skip: no outputs',ascii(ex))
    check('a program has a proper name',mixer.title(os.environ['WINDIR']+'\\explorer.exe') not in ('','explorer') and mixer.title('C:\\nowhere\\some_tool.exe')=='Some tool',(mixer.title(os.environ['WINDIR']+'\\explorer.exe'),mixer.title('C:\\nowhere\\some_tool.exe')))
h.cleanup();print(f'{len(bad)} failed' if bad else 'All volume checks passed');vanish(bool(bad))
