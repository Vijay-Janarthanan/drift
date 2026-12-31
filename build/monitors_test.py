"""Drag the character from one display to another: it follows the pointer across, lives where it is dropped, and is still there after a restart."""
import os,sys,json,tempfile;from pathlib import Path
room=tempfile.TemporaryDirectory();layout=Path(room.name)/'two.json'
# A second display to the left of the main one, and not as tall.
layout.write_text(json.dumps({'screens':[dict(name=n,x=x,y=y,width=w,height=h,logicalDpi=96,logicalBaseDpi=96,dpr=1) for n,x,y,w,h in (('LEFT',-1600,120,1600,900),('MAIN',0,0,1920,1080))]}))
os.environ['QT_QPA_PLATFORM']='offscreen:configfile=two.json';sys.path[:0]=['app','build']
import native;native.foreground=lambda notice=False:((0,0,0,0),'',False,0,False);native.keypress=lambda:[];native.volume=lambda delta:(42,False)
native.media=lambda *a:{}   # Never the real player, whatever state Windows is in.
from drift import *
import cast
from PySide6.QtCore import QEvent,QPointF
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
bad=[]
def check(text,ok,more=''):print('ok  ' if ok else 'FAIL',text,more if not ok else '',flush=True);bad.append(text) if not ok else None
def until(done,seconds=8):
    for _ in range(seconds*25):
        if done():break
        QTest.qWait(40)
    return bool(done())
# Qt splits this option at colons, so a full Windows path does not work.
here=os.getcwd();os.chdir(room.name);app=QApplication([]);os.chdir(here)
MAIN=next(a for a in app.screens() if a.name()=='MAIN');app.primaryScreen=lambda:MAIN  # The virtual desktop always calls the leftmost display the main one.
app.setQuitOnLastWindowClosed(False);spot=Path(room.name)/'c.json'
base=dict(season='Off',character='moko',hover=False,updates='Off',themeSync=False,claude=False,media=False,sensors=False,hotkey=False,downloads=False,askedStart=True)
def hub(**o):
    spot.write_text(json.dumps({**base,**o}));h=Hub(app,spot);until(lambda:h.cast.stage);return h
def close(h):h.cast.stop();[i.hide() for i in h.windows.values()];h.save();[t.stop() for t in h.findChildren(QTimer)]
def shown():return [s for s in app.topLevelWidgets() if isinstance(s,cast.Stage) and s.isVisible() and not s.hero.hidden]
def body(s):return QPointF(s.mapToGlobal(QPointF(s.hero.x,s.hero.y)))
def send(s,kind,at):
    button=Qt.NoButton if kind==QEvent.MouseMove else Qt.LeftButton;held=Qt.NoButton if kind==QEvent.MouseButtonRelease else Qt.LeftButton
    QCursor.setPos(at.toPoint());app.sendEvent(s,QMouseEvent(kind,QPointF(s.mapFromGlobal(at)),at,button,held,Qt.NoModifier))
def carry(s,at,steps=14):
    """Take the character by the body and pull it to a place, without letting go."""
    a=body(s);send(s,QEvent.MouseButtonPress,a)
    for j in range(1,steps+1):send(s,QEvent.MouseMove,a+(at-a)*j/steps);QTest.qWait(12)
def near(a,b,far=60):return abs(a.x()-b.x())<far and abs(a.y()-b.y())<far

h=hub();main,left=h.windows['MAIN'],h.windows['LEFT'];QTest.qWait(1500);s=h.cast.stage
check('it starts on the main display',s.i is main)
there=QPointF(-700,600);carry(s,there);now=shown()
check('while it is held it shows on the other display, under the pointer',len(now)==1 and now[0].i is left and near(body(now[0]),there),[(a.i.name,body(a)) for a in now])
back=QPointF(900,500)
for at in (QPointF(-200,560),QPointF(300,520),back):send(s,QEvent.MouseMove,at);QTest.qWait(30)
now=shown();check('pulled back it is on the main display again, and only there',len(now)==1 and now[0].i is main and near(body(now[0]),back),[(a.i.name,body(a)) for a in now])
for at in (QPointF(100,560),QPointF(-300,560),there):send(s,QEvent.MouseMove,at);QTest.qWait(30)
send(s,QEvent.MouseButtonRelease,there);QTest.qWait(200)
check('dropped there, it lives there',h.cast.stage.i is left and len(shown())==1,h.cast.stage.i.name)
check('the choice is saved',json.loads(spot.read_text())['characterScreen']=='LEFT')
h.refresh();h.sync();QTest.qWait(1500);check('it does not go home by itself',h.cast.stage.i is left)
check('it climbs back to the notch of that display',until(lambda:h.cast.stage.hero.mode=='rope',25) and h.cast.stage.i is left,h.cast.stage.hero.mode)
check('it can be grabbed there and brought home',(carry(h.cast.stage,back),send(h.cast.stage,QEvent.MouseButtonRelease,back),QTest.qWait(200)) and h.cast.stage.i is main)
h.cast.stage.i.h.suit_home='LEFT';h.suit_actor='moko'
s=h.cast.stage;h.cast.sync();h.cast.move(main);check('a place chosen by hand wins over an earlier flight',h.cast.place() is main)
names=[];q=QMenu();h.populate(q,left);names=[a.text() for a in q.actions()];bring=next((a for a in q.actions() if a.text()=='Bring Moko here'),None)
check('the menu of another notch can call it over',bool(bring),names)
if bring:bring.trigger();QTest.qWait(200);check('and it comes',h.cast.stage.i is left and len(shown())==1)
q.clear();h.populate(q,left);check('the menu of its own notch does not offer that','Bring Moko here' not in [a.text() for a in q.actions()])
close(h)

h=hub(characterScreen='LEFT');check('after a restart it is where it was left',h.cast.stage.i.name=='LEFT')
real=h.app;h.app=type('One',(),dict(screens=lambda s:[MAIN],primaryScreen=lambda s:MAIN,screenAt=lambda s,at:MAIN,__getattr__=lambda s,k:getattr(app,k)))()
h.sync();QTest.qWait(300);check('without that display it comes to the main one',bool(h.cast.stage) and h.cast.stage.i.name=='MAIN')
h.app=real;h.sync();QTest.qWait(300);check('and goes back when the display returns',h.cast.stage.i.name=='LEFT' and h.o['characterScreen']=='LEFT');close(h)

# Questions open where the pointer is.
import front;from PySide6.QtWidgets import QDialog
for name,at in (('LEFT',QPointF(-800,600)),('MAIN',QPointF(900,500)),('LEFT',QPointF(-700,500))):
    QCursor.setPos(at.toPoint());d=QDialog();d.resize(300,200);front.front(d).show();QTest.qWait(60);check(f'a question opens on {name}, where the pointer is',app.screenAt(d.geometry().center()) and app.screenAt(d.geometry().center()).name()==name,d.geometry());d.close()
# A character that visits other displays starts from the one it lives on now.
from sprite_crossing import Crossing
h=hub();QTest.qWait(1200);s=h.cast.stage;s.crossing=Crossing(s.i,stage=s);carry(s,QPointF(-700,600));send(s,QEvent.MouseButtonRelease,QPointF(-700,600));QTest.qWait(200);c=h.cast.stage.crossing
check('its visits start from its new display',c is None or c.window is h.cast.stage.i and h.cast.stage.i.name=='LEFT',c and c.window.name);close(h)

h=hub(mode='Primary only');QTest.qWait(1200);s=h.cast.stage;carry(s,there)
check('a display without a notch cannot take it',len(shown())==1 and shown()[0].i.name=='MAIN')
send(s,QEvent.MouseButtonRelease,there);QTest.qWait(150)
check('and Drift says why',h.windows['MAIN'].text=='No notch on that display' and h.cast.stage.i.name=='MAIN',h.windows['MAIN'].text)
x=h.cast.stage.hero.x;check('it stays inside the display it is on',0<=x<=1920,x)
carry(h.cast.stage,QPointF(900,400));h.cast.stop_host();check('closing while it is held leaves nothing behind',not shown());close(h)

h=hub();h.place(h.windows['LEFT'],'Right',0,.5);QTest.qWait(1200);s=h.cast.stage;carry(s,there);send(s,QEvent.MouseButtonRelease,there);QTest.qWait(150);check('a notch at the side is not called missing',h.windows['MAIN'].text=='The notch there is not at the top',h.windows['MAIN'].text);import symbols;check('its picture exists',h.windows['MAIN'].symbol in symbols.paths,h.windows['MAIN'].symbol);close(h);h=hub();h.full={'LEFT'};h.visibility();QTest.qWait(1200);h.full={'LEFT'};h.visibility();s=h.cast.stage;carry(s,there);send(s,QEvent.MouseButtonRelease,there);QTest.qWait(150);check('a hidden notch is not called missing',h.windows['MAIN'].text=='A full-screen app is on that display',h.windows['MAIN'].text);close(h)

# The ball rolls onto the other display and he runs after it. There he is in a second window, and that is where he can be caught.
class Hand:
    """The mouse as the system hands it on: the window that got the press gets the rest. A window that is gone by then hears of nothing."""
    window=None
    def press(self,s,at):
        self.window=next((w for w in (*s.wings,s) if w.isVisible() and w.geometry().contains(at.toPoint())),None)
        self.tell(QEvent.MouseButtonPress,at)
    def tell(self,kind,at):
        QCursor.setPos(at.toPoint());w=self.window
        if not w or not isValid(w) or not w.isVisible():return False
        button=Qt.NoButton if kind==QEvent.MouseMove else Qt.LeftButton
        app.sendEvent(w,QMouseEvent(kind,QPointF(w.mapFromGlobal(at)),at,button,Qt.NoButton if kind==QEvent.MouseButtonRelease else Qt.LeftButton,Qt.NoModifier));return True
from shiboken6 import isValid
def game(name='moko'):
    """He is in the middle of the ball game, on the display he does not live on."""
    h=hub(character=name);s=h.cast.stage;until(lambda:s.hero.mode=='rope',20);s.clear();s.begin(s.life());s.perform('fetch');until(lambda:s.wings);QTest.qWait(200)
    if s.hero.mode=='rope':s.release()
    s.hero.mode='air';s.hero.x,s.hero.y=-700.,500.;s.hero.vx=s.hero.vy=0.;return h,s,Hand()
fields=lambda:[w for w in app.topLevelWidgets() if w.windowTitle()=='Drift display action' and w.isVisible()]
for name in ('moko','spider-man-stark'):
    h,s,hand=game(name);check(f'{name}: the game is on both displays',len(s.wings)==1 and s.performing);at=body(s);hand.press(s,at);QTest.qWait(150)
    now=shown();check(f'{name}: caught over there, he shows in the hand at once',s.grab is s.hero and len(now)==1 and now[0].i.name=='LEFT' and near(body(now[0]),at,90),[(a.i.name,body(a)) for a in now])
    to=QPointF(-500,520)
    for j in range(8):hand.tell(QEvent.MouseMove,at+(to-at)*(j+1)/8);QTest.qWait(20)
    now=shown();check(f'{name}: he follows the hand',len(now)==1 and near(body(now[0]),to,90),[(a.i.name,body(a)) for a in now])
    hand.tell(QEvent.MouseMove,QPointF(700,480));QTest.qWait(60);now=shown();check(f'{name}: also back to the first display',len(now)==1 and now[0].i.name=='MAIN' and near(body(now[0]),QPointF(700,480),90),[(a.i.name,body(a)) for a in now])
    hand.tell(QEvent.MouseMove,to);QTest.qWait(60);hand.tell(QEvent.MouseButtonRelease,to);QTest.qWait(200);s=h.cast.stage
    check(f'{name}: let go, he is free and lives there',s.grab is None and s.i.name=='LEFT',(s.grab,s.i.name));check(f'{name}: the window of the game is gone',not fields(),len(fields()))
    check(f'{name}: he climbs back to the notch',until(lambda:h.cast.stage.hero.mode=='rope',25) and len(shown())==1);close(h)
# The ball is in the hand when the game ends.
h,s,hand=game();ball=next(a for a in s.things if a.grab);ball.x,ball.y=-400.,400.;hand.press(s,QPointF(-400,400));check('the ball can be held over there',s.grab is ball)
s.clear();s.begin(s.life());QTest.qWait(100);hand.tell(QEvent.MouseButtonRelease,QPointF(-400,400));QTest.qWait(150);check('the game ends with the ball in the hand, and the hand is empty afterwards',s.grab is None and not fields(),(s.grab,len(fields())));close(h)
# Nobody says that the button went up: a lock screen, a question of the system, a display that is unplugged.
kept=native.__dict__.get('holding');down=[True];native.holding=lambda:down[0]
h=hub();QTest.qWait(1200);s=h.cast.stage;carry(s,QPointF(900,600));QTest.qWait(900);check('held still, he stays in the hand',s.grab is s.hero)
s.hero.x=3107.;down[0]=False;QTest.qWait(900);s=h.cast.stage;check('without a word about the button he is let go',s.grab is None,s.grab)
check('and inside the display',0<=s.hero.x<=1920,s.hero.x);check('and climbs back',until(lambda:h.cast.stage.hero.mode=='rope',25));close(h)
down[0]=False;h=hub();QTest.qWait(1200);s=h.cast.stage;carry(s,QPointF(900,600));QTest.qWait(900);check('a finger or a pen, which the system does not count as the button, keeps him',s.grab is s.hero);h.cast.stop_host();close(h)
native.holding=kept
# With three displays there are two such windows, and either can have the button.
import suit_display
for held in (0,1):
    class Three(QWidget):holder=theatre=None
    three=Three();three.wings=[]
    for i_ in range(2):
        f=suit_display.Field.__new__(suit_display.Field);QWidget.__init__(f);f.stage=three;f.show();three.wings.append(f)
    both=list(three.wings);both[held].down=True;suit_display.close_window(three)
    check(f'of two windows the one with the button stays, number {held+1}',three.holder is both[held] and both[held].isVisible() and both[held].spent,(three.holder,[isValid(f) and f.isVisible() for f in both]))
    check('and the other one closes',not both[1-held].isVisible());both[held].done(True);check('until the button goes up',three.holder is None and not both[held].isVisible())

print(f'{len(bad)} failed' if bad else 'The character moves between displays',flush=True);os._exit(bool(bad))
