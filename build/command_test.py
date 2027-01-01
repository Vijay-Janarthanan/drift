"""The command box: it opens in the notch, takes the keyboard, does what is typed and goes away again. Apps, sound, light, clipboard and shortcuts are stand-ins."""
import os,sys,json,tempfile,time;from pathlib import Path
room=tempfile.TemporaryDirectory();layout=Path(room.name)/'two.json'
layout.write_text(json.dumps({'screens':[dict(name=n,x=x,y=y,width=w,height=h,logicalDpi=96,logicalBaseDpi=96,dpr=1) for n,x,y,w,h in (('LEFT',-1600,120,1600,900),('MAIN',0,0,1920,1080))]}))
os.environ['QT_QPA_PLATFORM']='offscreen:configfile=two.json';sys.path[:0]=['app','build']
import native;keys=[];did=[];level=[42]
native.foreground=lambda notice=False:((0,0,0,0),'',False,0,False);native.keypress=lambda:list(keys);native.media=lambda *a:{}
def note(name,back=None):return lambda *a:did.append((name,*a)) or back
def louder(d):level[0]=max(0,min(100,level[0]+d)) if d!='mute' else level[0];did.append(('volume',d));return level[0],False
native.volume=louder;native.volume_to=lambda n:did.append(('volume_to',n)) or (n,False);native.mute=lambda on:did.append(('mute',on)) or (level[0],on)
native.brightness=lambda d,j:did.append(('brightness',d,j)) or 50;native.brightness_to=lambda n,j:did.append(('brightness_to',n,j)) or n
APPS=[('Spotify','spotify'),('Calculator','calc'),('Notepad','notepad'),('Broken','broken')]
def launch(id):
    did.append(('launch',id))
    if id=='broken':raise OSError('gone')
native.apps=lambda:list(APPS);native.launch=launch;native.app_picture=lambda id:None;native.before=note('before',77);native.give_back=note('give_back');native.let_forward=note('let_forward')
class Keys:
    """A stand-in for Windows' shortcuts. The one with K belongs to another program."""
    all=[]
    def __init__(self,fn,key=0x44,id=0):self.fn,self.key,self.id,self.on=fn,key,id,False;Keys.all.append(self)
    def set(self,on):self.on=bool(on) and self.key!=0x4B;return self.on
native.Hotkey=None
from drift import *
import island,command_box,panels,bridge
bin_=[12,356_000_000];stuck=set()   # The real bin, the lock and the sleep are never touched.
def errand(name):
    def do():
        did.append((name,))
        if name in stuck:raise OSError('Windows said no')
        if name=='empty':bin_[:]=0,0
        return tuple(bin_) if name=='bin' else True
    return do
for a in ('lock','sleep','bin','empty'):setattr(bridge,a,errand(a))
command_box.real=lambda:True
from PySide6.QtCore import QEvent,QPointF,QPoint
from PySide6.QtGui import QMouseEvent,QWheelEvent,QImage
from PySide6.QtTest import QTest
bad=[]
def check(text,ok,more=''):print('ok  ' if ok else 'FAIL',text,(ascii(more) if not ok else ''),flush=True);bad.append(text) if not ok else None
here=os.getcwd();os.chdir(room.name);app=QApplication([]);os.chdir(here);app.setQuitOnLastWindowClosed(False)
MAIN=next(a for a in app.screens() if a.name()=='MAIN');LEFT=next(a for a in app.screens() if a.name()=='LEFT');app.primaryScreen=lambda:MAIN
spot=Path(room.name)/'c.json';base=dict(season='Off',character='None',pet=False,hover=False,updates='Off',themeSync=False,claude=False,media=False,sensors=False,hotkey=False,downloads=False,askedStart=True,last='Tasks',tasks=[],notes=[])
def hub(**o):
    spot.write_text(json.dumps({**base,**o}));QCursor.setPos(900,700);h=Hub(app,spot)
    def job(k,fn):
        try:v,err=fn(),None
        except Exception as ex:v,err=None,ex
        h.receive(k,v,err)
    h.job=job;h.box.copy=note('copy');h.box.show_url=note('url');QTest.qWait(250);h.pulse.stop();return h
def close(h):h.cleanup();[i.hide() for i in h.windows.values()];[t.stop() for t in h.findChildren(QTimer)]
h=hub();i=h.windows['MAIN'];o=h.o;box=h.box;field=lambda:box.field;edit=lambda:box.field.edit
desk=QWidget();desk.setGeometry(1500,900,200,100)   # Another program, which has the keyboard. Without one the hidden screen never hands it over again.
def work():desk.show();desk.activateWindow();QTest.qWait(10)
def ask(text='',wait=420):
    did.clear();work();box.open(i);QTest.qWait(wait)
    if text:QTest.keyClicks(edit(),text);QTest.qWait(30)
def enter():QTest.keyClick(edit(),Qt.Key_Return);QTest.qWait(40)
def keysof(a):a.repaint();return [k for _,k in a.items]
def rect_(k):return next(r for r,b in i.items if b==k)
# Opening.
ask();check('it opens in the notch',i.panel=='Command' and i.view=='Command',(i.panel,i.view));check('and takes the keyboard',field().isVisible() and field().isActiveWindow() and edit().hasFocus())
z=i.zoom;g=i.island();f=field().geometry();check('the text field lies in the first row',g.contains(f) and f.top()-g.top()<30*z and f.width()>300*z,(g,f));check('the notch itself never takes it',bool(i.windowFlags()&Qt.WindowDoesNotAcceptFocus))
check('the widget used last stays the same',o['last']=='Tasks',o['last'])
# What to try.
k=keysof(i);n=sum(a.startswith('cmd:') and a[4:].isdigit() for a in k);check('an empty box shows what to try',n==7,k);i.activate('cmd:1');QTest.qWait(30);check('a click fills it in, and does nothing yet',edit().text()=='timer 10 minutes' and i.panel=='Command' and not h.timer.total,edit().text());check('and the keyboard stays there',edit().hasFocus())
enter();check('enter starts the timer',h.timer.total==600 and h.timer.until and h.timer.label=='Timer',(h.timer.total,h.timer.label));check('and the box is gone',not i.panel and not field().isVisible() and box.i is None,i.panel);check('the keyboard goes back to the program before',('give_back',77) in did,did);check('and it says so',i.hud=='Card' and 'Timer' in i.text,(i.hud,i.text));i.hud=''
ask('stop timer');enter();check('and stops it',not h.timer.total)
# Typing by hand.
ask('spo');check('the rows follow what is typed',box.rows and box.rows[0].do==('open','spotify'),box.rows);a=i.goal[1];edit().clear();QTest.keyClicks(edit(),'o');QTest.qWait(30);check('the notch is as tall as its rows',i.goal[1]==box.size()[1],(a,i.goal));edit().clear();QTest.keyClicks(edit(),'spotify');enter();check('an app is opened',('launch','spotify') in did,did);check('and may come to the front','let_forward' in [a[0] for a in did] and 'give_back' not in [a[0] for a in did],did)
ask('broken');enter();check('one that cannot be opened is told',i.hud=='Card' and 'Broken' in i.text,(i.hud,i.text));i.hud=''
ask('volume 40');enter();check('volume',('volume_to',40) in did and i.hud=='Sound',(did,i.hud));i.hud='';ask('louder');enter();check('louder',('volume',10) in did,did);i.hud='';ask('mute');enter();check('mute',('mute',True) in did,did);i.hud='';ask('brightness 60');enter();check('brightness, on this display',('brightness_to',60,app.screens().index(MAIN)) in did,did);i.hud=''
ask('15% of 240');check('a sum shows its answer while typing',box.rows[0].title=='= 36',box.rows);enter();check('and enter copies it',('copy','36') in did,did);i.hud=''
ask('remind me to call Mum tomorrow at 5');enter();check('a task is added',len(o['tasks'])==1 and o['tasks'][0][0]=='Call Mum' and o['tasks'][0][1]>time.time(),o['tasks']);i.hud='';ask('note the blue door');enter();check('a note is added',o['notes'] and o['notes'][0][0]=='the blue door',o['notes']);i.hud=''
ask('weather');enter();check('a widget opens',i.panel=='Weather',i.panel);check('without the box',not field().isVisible());i.showpanel('');ask('youtube.com');edit().clear();QTest.keyClicks(edit(),'open youtube.com');enter();check('an address opens in the browser',('url','https://youtube.com') in did,did)
ask('keep awake for 2 hours');bridge.awake=lambda on:True;enter();check('keep awake',h.handy.awake>time.time()+7000,h.handy.awake);h.handy.stay(0);i.hud=''
# Units and the time elsewhere.
ask('5 miles in km');check('units show their answer while typing',box.rows[0].title=='≈ 8.047 km',box.rows);enter();check('and enter copies it',('copy','8.047 km') in did,did);i.hud='';ask('time in tokyo');check('so does the time elsewhere','in Tokyo' in box.rows[0].title and 'you' in box.rows[0].note,box.rows);i.repaint();box.close()
# Lock, sleep, and the bin.
for text,do in (('lock','lock'),('sleep','sleep')):
    ask(text);check(f'{text}: nothing happens while typing',not any(a[0] in ('lock','sleep') for a in did),did);enter();check('enter does it, and the box is gone',(do,) in did and not i.panel,(did,i.panel));check('without a word',not i.hud,i.text)
    stuck.add(do);ask(text);enter();check('one that fails is told in plain words',i.hud=='Card' and 'computer' in (i.text+i.sub).lower() and 'Windows said no' not in i.text+i.sub,(i.hud,i.text,i.sub));stuck.clear();i.hud=''
ask('empty the bin');enter();rows=[a.title for a in box.rows];check('the bin asks first, and says how much would go',i.panel=='Command' and ('empty',) not in did and '12 items' in rows[1] and 'for good' in rows[1] and '340 MB' in box.rows[1].note,(rows,did));check('the safe answer lies where the pointer may still be',rows[0]=='Keep everything',rows);check('keeping it all is what enter does','Keep' in box.rows[box.at].title,(box.at,rows));i.repaint()
enter();check('so a second enter deletes nothing',('empty',) not in did and bin_[0]==12 and not i.panel,did)
ask('empty the bin');enter();box.receive('apps',list(APPS),None);check('the question stays when the list of apps comes',len(box.rows)==2 and 'Keep' in box.rows[box.at].title,box.rows);QTest.keyClick(edit(),Qt.Key_Down);enter();check('choosing it does it',('empty',) in did and bin_[0]==0 and not i.panel,did);check('and it is told',i.hud=='Card' and 'empty' in i.text.lower(),(i.hud,i.text));i.hud=''
ask('empty the bin');enter();check('an empty one is told at once',not i.panel and 'already' in i.text+i.sub and ('empty',) not in did,(i.text,i.sub));i.hud=''
bin_[:]=1,2_000;ask('empty the bin');enter();check('one is one','1 item ' in box.rows[1].title,box.rows[1].title);QTest.keyClicks(edit(),'s');QTest.qWait(30);check('typing on ends the question',not any('for good' in a.title for a in box.rows),box.rows);box.close()
ask('empty the bin');enter();stuck.add('empty');QTest.keyClick(edit(),Qt.Key_Down);enter();check('a bin that cannot be emptied is told',i.hud=='Card' and 'not' in i.text and bin_[0]==1,(i.hud,i.text));stuck.clear();i.hud=''
ask('empty the bin');quick=h.job;late=[];h.job=lambda k,fn:late.append((k,fn));enter();check('while it looks it says so',box.rows and not box.rows[0].do,box.rows);box.close();h.job=quick;[quick(*a) for a in late if a[0].startswith('bin')];check('an answer after the box is closed changes nothing',not i.panel and not i.hud and ('empty',) not in did,(i.panel,i.hud))
ask('empty the bin');stuck.add('bin');enter();check('a bin nobody can count can still be emptied','for good' in box.rows[1].title and 'Keep' in box.rows[box.at].title,box.rows);stuck.clear();box.close()
bin_[:]=12,356_000_000;ask('empty the bin');i.repaint();i.activate('cmd:0');i.repaint();[i.activate(f'cmd:{j}') for j in (0,1,0,1)];check('a double click answers nothing',('empty',) not in did and len(box.rows)==2 and i.panel=='Command',(did,box.rows));QTest.qWait(1100);i.activate('cmd:1');QTest.qWait(40);check('a click after a moment does',('empty',) in did,did);i.hud=''
# Nothing fits.
ask('qwertyuiop');check('what is not understood can become a task',[a.do[0] for a in box.rows]==['task'] and box.at==-1,(box.rows,box.at));enter();check('but not by enter alone',len(o['tasks'])==1 and i.panel=='Command',(o['tasks'],i.panel));QTest.keyClick(edit(),Qt.Key_Down);enter();check('only when it was chosen',len(o['tasks'])==2 and not i.panel,o['tasks']);i.hud=''
ask('1/0');enter();check('a line that only explains does nothing',i.panel=='Command' and not did[1:],did);QTest.keyClick(edit(),Qt.Key_Escape);QTest.qWait(30);check('escape closes it',not i.panel and not field().isVisible())
# Arrows and clicks.
ask('note');n=len(box.rows);check('several rows',n>1,box.rows);QTest.keyClick(edit(),Qt.Key_Down);check('down goes on',box.at==1,box.at);[QTest.keyClick(edit(),Qt.Key_Down) for _ in range(n-1)];check('and around',box.at==0,box.at);QTest.keyClick(edit(),Qt.Key_Up);check('up too',box.at==n-1,box.at);keysof(i);i.activate('cmd:0');QTest.qWait(30);check('a click does it at once',not i.panel,did)
# Things that must not come between.
ask('timer');v=level[0];p=QPointF(i.mapFromGlobal(i.island().center()));app.sendEvent(i,QWheelEvent(p,QPointF(i.island().center()),QPoint(),QPoint(0,120),Qt.NoButton,Qt.NoModifier,Qt.NoScrollPhase,False));check('the wheel leaves the sound alone',level[0]==v and not any(a[0]=='volume' for a in did),did)
i.card('Headphones','Connected');h.meter(i,'Sound');check('a message does not cover it',i.view=='Command' and i.hud=='',(i.view,i.hud));i.leave();i.leaveAt and QTest.qWait(10);i.inside=False;i.tick(time.time()+99);check('it stays when the pointer leaves',i.panel=='Command',i.panel)
QCursor.setPos(300,900);keys[:]=[1];i.tick(time.time());keys.clear();check('a click somewhere else closes it',not i.panel and not field().isVisible(),i.panel);QCursor.setPos(900,700)
ask();other=QWidget();other.show();other.activateWindow();QTest.qWait(260);check('another window in front closes it',not i.panel and 'give_back' not in [a[0] for a in did],(i.panel,did));other.close()
# Two displays, sizes, full screen.
QCursor.setPos(-800,600);box.open();QTest.qWait(300);j=h.windows['LEFT'];check('it opens where the pointer is',j.panel=='Command' and not i.panel and j.island().contains(field().geometry()),(j.panel,i.panel));box.open(i);QTest.qWait(300);check('there is only one',i.panel=='Command' and not j.panel);box.toggle();check('the shortcut closes it again',not i.panel);QCursor.setPos(900,700)
for scale in (75,150):o['scale']=scale;h.refresh();ask();f=field().geometry();check(f'the field fits at {scale}%',i.island().contains(f) and abs(edit().font().pixelSize()-17*i.zoom)<=1,(f,i.island(),edit().font().pixelSize()));box.close()
o['scale']=100;h.refresh()
for edge in (['Left',0,.5],['Right',0,.5],['Free',.3,.6]):h.place(i,*edge);ask();check(f'and with the notch at {edge[0]}',i.island().contains(field().geometry()),(field().geometry(),i.island()));box.close()
h.place(i,'Top',.5,0);h.full={'MAIN'};h.visibility();check('full screen hides the notch',not i.isVisible());box.toggle();QTest.qWait(300);check('but the box still comes when asked for',i.isVisible() and i.panel=='Command' and field().isVisible());box.toggle();QTest.qWait(500);check('and leaves again',not i.isVisible());h.full=set();h.visibility();h.hidden=time.time()+3600;h.visibility();box.toggle();QTest.qWait(200);check('also while Drift is hidden',i.isVisible() and i.panel=='Command');box.close();h.hidden=0;h.visibility()
# A notch never keeps the keyboard. When the one on the other display gets it for a moment, as it may while it appears, the box stays and takes the keyboard back.
ask('note');a=h.windows['LEFT'];a.hide();a.show();QTest.qWait(500);check('another notch that appears does not close the box',i.panel=='Command' and field().isActiveWindow() and edit().text()=='note',(i.panel,app.activeWindow()));box.close()
# Over a full screen app: the rest stays away, and what was asked for stays until it is done.
film=[((-1600,120,0,1020),'',True,0,False)];big=((0,0,1920,1080),'film',True,0,False);small=lambda:((*field().geometry().getCoords()[:2],field().geometry().right()+1,field().geometry().bottom()+1),'drift',True,0,False)
def turn(n=1):
    for _ in range(n):h.next['focus']=0;h.loop()
native.foreground=lambda notice=False:small() if box.i else big
turn();check('the film is noticed',h.full=={'MAIN'} and not i.isVisible(),h.full);box.open(i);QTest.qWait(300);turn(2);check('and still counts while somebody types',h.full=={'MAIN'} and h.quiet and i.isVisible() and i.panel=='Command',(h.full,h.quiet,i.isVisible()))
QTest.keyClicks(edit(),'weather');enter();QTest.qWait(400);turn(2);check('a widget asked for over the film stays',i.isVisible() and i.panel=='Weather',(i.isVisible(),i.panel));i.showpanel('');turn();check('until it is closed',not i.isVisible())
box.open(i);QTest.qWait(300);QTest.keyClicks(edit(),'timer 20 minutes');enter();QTest.qWait(400);turn(2);check('so does a message',i.isVisible() and i.hud=='Card' and 'Timer' in i.text,(i.isVisible(),i.hud,i.text));i.until=0;i.tick(time.time());turn();check('until its time is over',not i.isVisible() and not i.hud,(i.isVisible(),i.hud))
native.foreground=lambda notice=False:((0,0,0,0),'',False,0,False);turn();h.timer.stop();check('without the film all is as before',i.isVisible() and not h.full)
# Time to read, and nothing gets lost.
ask('weather');i.inside=False;enter();check('a widget opened by hand on the keyboard stays a while',i.leaveAt-time.time()>8,i.leaveAt-time.time());i.showpanel('')
ask('tim');h.studio.notice('Time is up','10 minutes');check('a message waits while somebody types',i.view=='Command',i.view);i.inside=False;box.close();QTest.qWait(700);check('and comes when the box is closed',i.hud=='Card' and i.text=='Time is up',(i.hud,i.text));i.hud=''
ask('timer 5');h.studio.notice('Time is up','10 minutes');enter();check('after the answer to what was typed',i.text=='Timer started',i.text);i.until=0;i.tick(time.time());QTest.qWait(1500);check('comes the other one',i.hud=='Card' and i.text=='Time is up',(i.hud,i.text));i.hud='';h.timer.stop();box.later.clear()
ask('note');do=box.rows[1].do;QTest.keyClick(edit(),Qt.Key_Down);box.receive('apps',[('Notebook','nb'),*APPS],None);check('the chosen line stays chosen when more apps come',box.rows[box.at].do==do,(do,box.rows[box.at].do));box.apps=list(APPS);box.close()
# Windows that go or come.
ask('abc');field().close();QTest.qWait(400);check('Alt F4 closes the box and not only its text',box.i is None and not i.panel,(box.i,i.panel));ask('spo');check('and it opens again',i.panel=='Command' and field().isVisible() and box.rows[0].do==('open','spotify'));box.close()
from PySide6.QtWidgets import QDialog
ask();box.close();d=QDialog();d.setModal(True);d.show();QTest.qWait(30);box.toggle();QTest.qWait(60);check('it does not open under a window that waits for an answer',box.i is None and not i.panel,i.panel);d.close();QTest.qWait(30)
o['mode']='Follow pointer';QCursor.setPos(900,700);h.visibility();ask('hello');QCursor.setPos(-800,600);h.visibility();check('it stays where somebody types when the pointer goes to another display',i.isVisible() and i.panel=='Command' and edit().text()=='hello',(i.isVisible(),i.panel));box.close();QCursor.setPos(900,700);o['mode']='All displays';h.visibility()
ask();c=edit().styleSheet();old=o['theme'];o['theme']='Light';h.refresh();QTest.qWait(30);check('new colors reach the letters',edit().styleSheet()!=c and island.themes[i.look][1] in edit().styleSheet(),edit().styleSheet());box.close();o['theme']=old;h.refresh()
import tempfile as _t;paper=Path(room.name)/'paper.txt';paper.write_text('x')
from PySide6.QtCore import QMimeData,QUrl
from PySide6.QtGui import QDropEvent,QDragEnterEvent
m=QMimeData();m.setUrls([QUrl.fromLocalFile(str(paper))]);ask('abc');i.dragEnterEvent(QDragEnterEvent(QPoint(200,20),Qt.CopyAction,m,Qt.LeftButton,Qt.NoModifier));i.dropEvent(QDropEvent(QPointF(200,20),Qt.CopyAction,m,Qt.LeftButton,Qt.NoModifier));QTest.qWait(40);check('a file dropped meanwhile leaves the box usable',i.hud=='' and i.view=='Command' and str(paper).replace(chr(92),'/') in [f.replace(chr(92),'/') for f in h.files],(i.hud,i.view,h.files));box.close();box.later.clear();h.files.clear()
QCursor.setPos(-800,600);box.open(h.windows['LEFT']);QTest.qWait(200);real_=h.app.screens;gone=h.windows['LEFT'];h.app.screens=lambda:[MAIN];h.sync();QTest.qWait(60);check('a display that goes takes the box with it',box.i is None and not field().isVisible() and 'LEFT' not in h.windows,(box.i,field().isVisible()));del h.app.screens;h.sync();QCursor.setPos(900,700);QTest.qWait(60);box.later.clear()
# Icons: Windows keeps see-through pixels in one of two ways, and does not say which.
if sys.platform=='win32':
    see=lambda *px:(lambda im:[im.pixelColor(x,0).getRgb() for x in range(im.width())])(native.pixels(b''.join(bytes(a) for a in px),len(px),1,4*len(px)))
    near=lambda a,b:all(abs(x-y)<=2 for m,n in zip(a,b) for x,y in zip(m,n))
    got=see((200,100,40,128),(0,0,0,0),(10,20,30,255));check('an icon with full colors at its edge',near(got,[(40,100,200,128),(0,0,0,0),(30,20,10,255)]),got)
    got=see((100,50,20,128),(0,0,0,0),(10,20,30,255));check('and one with colors already made weaker',near(got,[(40,100,200,128),(0,0,0,0),(30,20,10,255)]),got)
# A large icon with fine lines is made small with care. Picking single pixels out of it would leave jagged edges.
fine=QImage(256,256,QImage.Format_ARGB32_Premultiplied);[fine.setPixelColor(x,y,QColor('#ffffff' if (x//2+y//2)%2 else '#000000')) for x in range(256) for y in range(256)]
ask('calc');box.icons['calc']=QPixmap.fromImage(fine);box.changed();QTest.qWait(30);im=i.grab().toImage();x0=round(i.off.x()+(i.w-command_box.WIDE)/2+33);y0=round(i.off.y()+command_box.TOP+command_box.ROW/2)
light=[im.pixelColor(x0+x,y0+y).red() for x in range(-9,9) for y in range(-9,9)];check('a large icon stays smooth when it is made small',90<min(light) and max(light)-min(light)<40,(min(light),max(light)));box.close()
# Hidden from recordings.
veiled=[];keep=bridge.veil;bridge.veil=lambda a,on:veiled.append((a,on));o['hideShare']='Always';ask('secret');check('what is typed is kept out of recordings with the notch',(field(),True) in veiled,veiled);box.close();o['hideShare']='Off';h.handy.guard();bridge.veil=keep
# Ways in.
for v in island.tabs:i.showpanel(v);QTest.qWait(20);check(f'a button for it on {v}','Command' in keysof(i),keysof(i))
i.showpanel('Notes');check('and it says what it does','app' in i.tip('Command').lower() or 'command' in i.tip('Command').lower(),i.tip('Command'));work();i.activate('Command');QTest.qWait(300);check('which opens it',i.panel=='Command' and edit().hasFocus(),(i.panel,field().isVisible(),field().isActiveWindow(),edit().hasFocus()));box.close()
q=QMenu();h.populate(q,i);row=next((a for a in q.actions() if 'command box' in a.text().lower()),None);check('and a row in the menu',bool(row));row and row.trigger();QTest.qWait(200);check('which opens it too',i.panel=='Command',i.panel);box.close()
# The shortcut.
check('no shortcut without Windows',box.keys is None);native.Hotkey=Keys;h.app.installNativeEventFilter=lambda a:None;h.app.removeNativeEventFilter=lambda a:None;h.change('boxKey','Enter');check('Ctrl Alt Enter',box.keys and box.keys.on and box.keys.key==0x0D and not box.taken,Keys.all);box.keys.fn();QTest.qWait(200);check('opens the box',i.panel=='Command');box.keys.fn();check('and closes it',not i.panel)
one=box.keys;h.change('boxKey','K');check('another one, and the first is free again',not one.on and box.taken,(one.on,box.taken));h.change('boxKey','Off');check('or none',not any(a.on for a in Keys.all) and not box.taken);h.change('boxKey','Enter');two=box.keys;close(h);check('quitting frees it',not two.on);native.Hotkey=None
# Apps that take a while.
wait=[];h=hub();i=h.windows['MAIN'];box=h.box;o=h.o;quick=h.job;h.job=lambda k,fn:wait.append((k,fn)) if k=='apps' else quick(k,fn);ask('calculator');enter();check('enter before the apps are known waits for them',i.panel=='Command' and ('launch','calc') not in did,did);[quick(*a) for a in wait];QTest.qWait(40);check('and then opens it',('launch','calc') in did and not i.panel,did)
wait.clear();box.apps=None;box.asked=0.;APPS.append(('Task Manager','taskmgr'));ask('task manager');enter();check('a program is not mistaken for a task before the list is there',i.panel=='Command' and not o['tasks'],o['tasks']);[quick(*a) for a in wait];check('and opens when it is',('launch','taskmgr') in did and not o['tasks'],(did,o['tasks']));wait.clear();box.apps=None;box.asked=0.
ask('calculator');box.close();n=len(did);[quick(*a) for a in wait];check('not when the box was closed meanwhile',('launch','calc') not in did,did)
o['motion']=False;h.refresh();ask('calc',60);check('without animations as well',box.rows[0].do==('open','calc') and field().isVisible() and i.island().contains(field().geometry()));box.close();close(h)
print(f'{len(bad)} failed' if bad else 'The command box works');vanish(bool(bad))
