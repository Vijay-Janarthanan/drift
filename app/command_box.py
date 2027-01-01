"""The command box: a line to type in at the top of the notch, with what it would do below. What the words mean is in command.py.

The notch never takes the keyboard, so nobody loses what they are typing when it opens. Somebody who asks for this box wants to
type, so a small window of its own lies over the first row of the notch and holds the text. The notch draws everything else."""
from art import *
from core import *
import bridge,command,native
from motion import clamp
from PySide6.QtCore import QObject,QEvent,QTimer,QUrl,QStandardPaths
from PySide6.QtGui import QDesktopServices,QCursor,QPalette
from PySide6.QtWidgets import QWidget,QLineEdit,QApplication
KEYS={'Enter':(0x0D,'Ctrl + Alt + Enter'),'Space':(0x20,'Ctrl + Alt + Space'),'J':(0x4A,'Ctrl + Alt + J'),'K':(0x4B,'Ctrl + Alt + K')}
HINT='Open an app, set a timer, do a sum'
WIDE,TOP,ROW,TRY=500,62,44,35   # The notch while the box is open: its width, the line to type in, a row and an example.
LEFT,RIGHT=56,76   # Room for the magnifying glass and for the way out.
def real():return QApplication.platformName() in ('windows','cocoa')   # Not in tests and recordings.

class Field(QWidget):
    """The text itself. It is invisible but for the letters."""
    veiled=True   # Kept out of recordings together with the notch, see Handy.guard.
    def __init__(self,box):
        super().__init__(None,Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.Tool|Qt.NoDropShadowWindowHint)
        self.box=box;self.active=False;self.worn=None;self.setAttribute(Qt.WA_TranslucentBackground);self.setWindowTitle('Drift • Command box')
        self.edit=QLineEdit(self);self.edit.setFrame(False);self.edit.setMaxLength(300);self.edit.setPlaceholderText(HINT);self.edit.setAccessibleName('Command box')
        self.edit.textEdited.connect(box.typed);self.edit.installEventFilter(self);self.setFocusProxy(self.edit);native.overlay(self)
    def dress(self,look,zoom):
        self.worn=look,zoom;bg,fg,mut,acc=themes[look];f=font(max(9,round(17*zoom)));self.edit.setFont(f)
        self.edit.setStyleSheet(f'QLineEdit{{background:transparent;border:none;padding:0;color:{fg};selection-background-color:{acc};selection-color:{bg}}}')
        q=self.edit.palette();q.setColor(QPalette.PlaceholderText,col(mut));self.edit.setPalette(q)
    def resizeEvent(self,e):self.edit.setGeometry(self.rect())
    def paintEvent(self,e):
        p=QPainter(self);p.fillRect(self.rect(),QColor(0,0,0,1));p.end()   # Where nothing is drawn a click would go through.
    def event(self,e):
        if e.type()==QEvent.WindowActivate:self.active=True
        elif e.type()==QEvent.WindowDeactivate and self.active:QTimer.singleShot(120,self,self.gone)
        return super().event(e)
    def closeEvent(self,e):self.box.close();super().closeEvent(e)   # Alt and F4.
    def gone(self):
        """Somebody went on in another window."""
        if not self.isVisible() or self.isActiveWindow() or QApplication.activePopupWidget():return
        if QApplication.activeWindow() in self.box.h.windows.values():self.box.focus()   # Only the notch, which may get the keyboard while both appear.
        else:self.box.close(False)
    def eventFilter(self,a,e):
        if e.type()==QEvent.KeyPress:
            k=e.key()
            if k==Qt.Key_Escape:self.box.close();return True
            if k in (Qt.Key_Return,Qt.Key_Enter):
                if not e.isAutoRepeat():self.box.enter()
                return True
            if k in (Qt.Key_Down,Qt.Key_Up,Qt.Key_Tab,Qt.Key_Backtab):self.box.step(1 if k in (Qt.Key_Down,Qt.Key_Tab) else -1);return True
        return super().eventFilter(a,e)

class CommandBox(QObject):
    def __init__(self,h):
        super().__init__(h);self.h=h;self.i=None;self.field=None;self.keys=None;self.taken=False
        self.text='';self.rows=[];self.at=-1;self.asking=False;self.apps=None;self.asked=0.;self.icons={};self.sharp={};self.eager=False;self.front=None;self.n=0;self.names={};self.later=[]   # Messages that came while somebody was typing.
        self.copy=lambda t:QApplication.clipboard().setText(t);self.show_url=lambda u:QDesktopServices.openUrl(QUrl(u))
    # ---- the shortcut
    def listen(self):
        """Ctrl, Alt and the chosen key. taken: another program has it already."""
        k=self.h.o['boxKey'];code=KEYS.get(k,(0,))[0] if real() and native.Hotkey else 0
        if self.keys and self.keys.key!=code:self.keys.set(False);self.h.app.removeNativeEventFilter(self.keys);self.keys=None
        if code and not self.keys:self.keys=native.Hotkey(self.toggle,code,0xD1F9);self.h.app.installNativeEventFilter(self.keys)
        self.taken=bool(self.keys) and not self.keys.set(True)
    def stop(self):
        if self.keys:self.keys.set(False)
        self.close(False)
        if self.field:self.field.hide();self.field.deleteLater();self.field=None
    # ---- opening and closing
    def toggle(self):
        if self.i:self.close()
        else:self.open()
    def open(self,i=None):
        """In this notch, or in the one where the pointer is, also over a full screen app: somebody asked for it."""
        h=self.h
        if QApplication.activeModalWidget():return   # That window waits for an answer and would keep the keyboard.
        h.hidden=0
        if not i:
            s=h.app.screenAt(QCursor.pos());may=[a for k,a in h.windows.items() if k in h.allowed()];i=next((a for a in may if a.scr is s),None) or next((a for a in may if a.isVisible()),None) or next(iter(may),None)
        if i and self.i is not i:
            if self.i:self.i.showpanel('')
            i.showpanel('Command');h.visibility()
            if self.field:self.field.raise_()
        elif i:self.focus()
    def close(self,back=True):
        """back: the program that was used before gets the keyboard again."""
        i,self.i=self.i,None;self.eager=False
        if not i:return
        f=self.field;had=f.isActiveWindow();f.active=False;f.hide()
        if i.panel=='Command':i.showpanel('')
        if back and had and self.front:native.give_back(self.front)
        self.front=None;QTimer.singleShot(320,self,self.h.visibility)   # Over a full screen app the notch leaves again.
        if self.later:QTimer.singleShot(500,self,self.tell)
    def hold(self,*card):self.later=[*self.later,card][-3:]
    def tell(self):
        """The messages that waited, one after the other, and after the answer to what was typed."""
        if self.i or not self.later:return
        i=self.h.current()
        if i and not i.hud:i.card(*self.later.pop(0))
        if self.later:QTimer.singleShot(1000,self,self.tell)
    def sync(self,i):
        """The notch went to another page, or came to this one."""
        if self.i is i and i.panel!='Command':self.close()
        elif self.i is not i and i.panel=='Command':
            if self.i:self.close(False)
            self.begin(i)
    def begin(self,i):
        self.i=i;self.text='';self.rows=[];self.at=-1;self.eager=self.asking=False;self.since=0.;self.front=native.before() if real() else None
        if not self.field:self.field=Field(self)
        f=self.field;f.active=False;f.edit.clear();i.refresh();f.dress(i.look,i.zoom);f.winId();i.winId()
        if f.windowHandle() and i.windowHandle():f.windowHandle().setTransientParent(i.windowHandle())   # Always above its notch.
        self.place();f.show();self.focus();QTimer.singleShot(80,self,self.focus);self.h.handy.guard()
        if self.apps is None or time.time()-self.asked>300:QTimer.singleShot(240,self,self.look)   # Not while the notch is opening.
    def look(self):
        if self.i:self.asked=time.time();self.h.job('apps',native.apps)
    def focus(self):
        f=self.field
        if self.i and f and f.isVisible() and not (f.isActiveWindow() and f.edit.hasFocus()):f.raise_();f.activateWindow();f.edit.setFocus(Qt.OtherFocusReason)
        if self.i and f and f.isActiveWindow():f.active=True
    def place(self):
        """Over the first row of the notch, wherever that is now."""
        i,f=self.i,self.field
        if not i or not f:return
        z=i.zoom;wide=i.goal[0];x=i.x()+(i.off.x()+(i.w-wide)/2+LEFT)*z;y=i.y()+(i.off.y()+13)*z
        box=QRectF(x,y,(WIDE-LEFT-RIGHT)*z,36*z).toAlignedRect()
        if f.geometry()!=box:f.setGeometry(box)
        if f.worn!=(i.look,z):f.dress(i.look,z)
        seen=float(i.view=='Command' and i.w>=wide-16 and i.ht>=54)   # The letters wait until the notch has room for them. What is typed until then counts.
        if f.windowOpacity()!=seen:f.setWindowOpacity(seen)
    # ---- what is typed
    def typed(self,text):self.text=text;self.eager=False;self.think()
    def fill(self,text):self.field.edit.setText(text);self.text=text;self.think();self.focus()
    def think(self):
        self.asking=False;h=self.h;t=h.timer;song=h.studio.song();now=self.text.strip()
        self.rows=command.read(now,self.apps or (),o=h.o,playing=bool(song.get('playing')) if h.o['media'] else None,timer=('running' if t.until else 'paused',t.remaining()) if t.total else None,on=h.handy.switches.on)
        self.at=0 if self.rows and self.rows[0].sure else -1;self.pictures();self.changed()
    def changed(self):
        if self.i:self.i.refresh();self.i.repaint_area()
    def tries(self):return command.examples(self.apps or ())
    def waiting(self):return self.apps is None and not any(a.sure and a.score>command.FIRM for a in self.rows)   # A program may still fit better.
    def step(self,by):
        n=len(self.rows) if self.text.strip() else len(self.tries())
        if n:self.at=(self.at+by)%n if self.at>=0 else (0 if by>0 else n-1);self.changed()
    def enter(self):
        if not self.text.strip():
            if self.at>=0:self.pick(self.at)
        elif self.waiting():self.eager=True   # The list of programs is still on its way.
        elif 0<=self.at<len(self.rows):self.pick(self.at)
    def pick(self,j):
        if not self.text.strip():
            rows=self.tries()
            if j<len(rows):self.fill(rows[j][0])
        elif j<len(self.rows) and self.rows[j].do:self.act(self.rows[j])
    # ---- doing it
    def act(self,a):
        h=self.h;i=self.i;o=h.o;kind,*v=a.do;y=h.handy;away=kind in ('open','folder','web','planner','snip')
        if kind=='keep':self.close();return
        if kind=='bin':   # The box stays, and asks.
            self.asking=True;self.rows=[command.row(120,f'Looking into the {command.BIN}',None,'Delete')];self.at=-1;self.changed();h.job('bin',lambda:self.quietly(bridge.bin)[1]);return
        if kind=='settings':   # While Drift has the keyboard, its window may take it over.
            h.settings();v[0] and h.pref.find.edit.setText(v[0]);self.close(False);return
        if away:native.let_forward()
        self.close(not away);i.wanted=True;say=lambda title,sub='',symbol='Info':i.card(title,sub,seconds=2.4,symbol=symbol)
        if kind=='open':
            self.n+=1;self.names[self.n]=a.title.removeprefix('Open ');h.job(f'launch:{self.n}',lambda:self.quietly(native.launch,v[0]))
        elif kind=='folder':
            where=dict(Downloads='DownloadLocation',Documents='DocumentsLocation',Desktop='DesktopLocation',Pictures='PicturesLocation',Music='MusicLocation',Videos='MoviesLocation')[v[0]]
            self.show_url(QUrl.fromLocalFile(QStandardPaths.writableLocation(getattr(QStandardPaths,where))).toString())
        elif kind=='web':self.show_url(v[0])
        elif kind=='copy':self.copy(v[0]);say('Copied',v[0],'Copy')
        elif kind=='timer':
            i.sw=False;h.studio.focus_on(None);h.timer.start(*v);h.refresh();say({'Focus':'Focus started','Break':'Break started'}.get(v[1],'Timer started'),command.span(v[0]),'Timer')
        elif kind=='timer.stop':h.timer.stop();h.refresh();say('Timer stopped','','Timer')
        elif kind=='timer.pause':h.timer.pause();h.refresh();say('Timer running' if h.timer.until else 'Timer paused','','Timer')
        elif kind in ('volume','volume.by','mute'):h.job('vol:'+i.name+':'+str(time.time()),lambda:{'volume':native.volume_to,'volume.by':native.volume,'mute':native.mute}[kind](v[0]))
        elif kind in ('light','light.by'):
            index=h.app.screens().index(i.scr);h.job('bright:'+i.name,lambda:(native.brightness_to if kind=='light' else native.brightness)(v[0],index))
        elif kind in ('lock','sleep'):h.job('bin:'+kind,lambda:all(self.quietly(getattr(bridge,kind))))
        elif kind=='bin.empty':say(f'Emptying the {command.BIN}','','Delete');h.job('bin:empty',lambda:all(self.quietly(bridge.empty)))
        elif kind=='music':h.studio.media(v[0])
        elif kind=='page':
            i.activate(v[0]) if v[0] in ('Phone','Devices','Prompter','Volume') else i.showpanel(v[0])
            if i.leaveAt:i.leaveAt=time.time()+12   # The hand is on the keyboard and not on the notch, so it needs time to be read.
        elif kind=='planner':h.openday(i)
        elif kind=='switch':
            s=y.switches;s.ask(*v)
            if s.on.get(v[0]) is v[1]:say(a.title.replace('Turn ','',1)[:1].upper()+a.title.replace('Turn ','',1)[1:] if v[0]!='mic' else 'The microphone is on' if v[1] else 'The microphone is muted','',a.icon)
        elif kind=='snip':y.snip()
        elif kind=='awake':y.stay(v[0]);say('The computer stays awake' if y.awake else 'The computer can sleep again','Until you switch it off' if y.awake<0 else 'Until '+y.staying()[3:] if y.awake else '','Awake')
        elif kind=='task':
            if sum(not r[2] for r in o['tasks'])>=200:return say('This list is full','Remove a task first. It holds 200.','Tasks')
            if h.follow(dict(act='task.add',text=v[0]),i):say('Task added',o['tasks'][0][0]+('  ·  '+a.note if a.note else ''),'Tasks')
        elif kind=='note':
            if len(o['notes'])>=50:return say('This list is full','Remove a note first. It holds 50.','Notes')
            o['notes'].insert(0,[v[0],time.time(),False]);h.save();h.refresh();say('Note saved',v[0],'Notes')
    # ---- programs and their icons
    def pictures(self):
        for id in {a.icon[1] for a in self.rows if isinstance(a.icon,tuple)}|{a[1][1] for a in self.tries() if not self.text.strip() and isinstance(a[1],tuple)}:
            if id not in self.icons:
                while len(self.icons)>90:self.icons.pop(next(iter(self.icons)))
                self.icons[id]=None;self.h.job('appicon:'+id,lambda id=id:self.quietly(native.app_picture,id)[1])
    def fine(self,id,px):
        """The icon in the size it has on this display, or None. Drawn from the large one, Qt would skip most of its pixels and leave jagged edges."""
        pic=self.icons.get(id)
        if not pic:return
        px=math.ceil(px-.01);key=pic.cacheKey(),px
        if key not in self.sharp:
            if len(self.sharp)>200:self.sharp.clear()
            self.sharp[key]=pic.scaled(px,px,Qt.KeepAspectRatio,Qt.SmoothTransformation) if max(pic.width(),pic.height())>px else pic
        return self.sharp[key]
    def receive(self,k,v,err):
        """Results of background work. True when the result was one of these."""
        if k=='apps':
            if not err:self.apps=v
            elif self.apps is None:self.apps=[]
            if self.i and not self.asking:
                do=self.rows[self.at].do if 0<self.at<len(self.rows) else None;eager=self.eager
                if self.text.strip():
                    self.think()
                    if do:self.at=next((j for j,a in enumerate(self.rows) if a.do==do),self.at);self.changed()
                    if eager and self.at>=0:self.enter()
                else:self.pictures();self.changed()
        elif k=='bin':
            if not self.i or not self.asking:return True
            n,size=v or (None,None)
            if n==0:
                i=self.i;self.close();i.card(f'The {command.BIN} is empty already',seconds=2.4,symbol='Delete');return True
            size=f'{size/2**30:.1f} GB. ' if (size or 0)>=2**30 else f'{max(1,round(size/2**20))} MB. ' if size else ''
            self.rows=[command.row(120,'Keep everything',('keep',),'Back'),command.row(120,f"Delete {command.grouped(str(n))+(' item' if n==1 else ' items') if n else 'everything in it'} for good",('bin.empty',),'Delete',size+'This cannot be undone')]
            self.at=0;self.since=time.monotonic();self.changed()   # The safe answer lies where the pointer may still be.
        elif k.startswith('bin:'):
            i=self.h.current();what=k[4:]
            if not i or v and what!='empty':return True
            i.card(*{'lock':('The computer did not lock','Press the Windows key and L' if WIN else 'Press Control, Command and Q'),'sleep':('The computer did not go to sleep','Its settings or another program may not allow it'),'empty':(f'The {command.BIN} is empty','') if v else (f'The {command.BIN} could not be emptied','Something in it may still be in use' if WIN else 'It may need your OK under Privacy & Security, Automation')}[what],seconds=3,symbol={'lock':'Screen','sleep':'Moon','empty':'Delete'}[what])
        elif k.startswith('appicon:'):
            if v is not None and not err:self.icons[k[8:]]=QPixmap.fromImage(v)
            if self.i:self.changed()
        elif k.startswith('launch:'):
            i=self.h.current();name=self.names.pop(int(k[7:]),'The app')
            if not (v and v[0]) and i:i.card(name+' did not open','It may have been moved or removed',symbol='Launch')
        else:return False
        return True
    def quietly(self,fn,*a):
        """Whether it worked, and what came of it. An error would put the name of the program in the log people may send."""
        try:return True,fn(*a)
        except Exception:return False,None
    # ---- the page of the notch
    def size(self):
        if not self.text.strip():return WIDE,TOP+len(self.tries())*TRY+12
        return WIDE,TOP+max(1,len(self.rows))*ROW+10
    def action(self,i,k):
        """A click. True when it was in here."""
        if k=='Command':self.open(i)
        elif k=='cmd:close':self.close()
        elif k=='cmd:field':self.focus()
        elif k.startswith('cmd:'):
            if not self.asking or time.monotonic()-self.since>.8:self.pick(int(k[4:]))   # The second half of a double click is no answer.
            self.focus()
        else:return False
        return True
    def draw(self,i,p,w,ht,k):
        fg,mut,acc,bg=k.fg,k.mut,k.acc,k.bg;typed=self.text.strip()
        def cap(x,y,text,c):wide=k.wide(text,11,True)+16;rect(p,x-wide,y-10,wide,20,6,col(fg,.1));k.txt(x-wide,y-10,wide,20,text,11,c,True,True);return wide
        k.hit('cmd:field',0,0,w,TOP-6);icon(p,33,31,'Search',col(acc),20);k.hit('cmd:close',w-RIGHT+8,12,RIGHT-14,38);cap(w-22,31,'Esc',mix(mut,fg,k.warm('cmd:close')));rect(p,22,TOP-5,w-44,1,0,col(fg,.09))
        def back(j,y,tall):
            k.hit(f'cmd:{j}',10,y,w-20,tall);warm=k.warm(f'cmd:{j}')
            if j==self.at or warm:rect(p,12,y+1,w-24,tall-2,12,col(fg,.11 if j==self.at else .07*warm))
        def sign(ic,x,y,z):
            """The icon of the program itself, or one of Drift's own."""
            pic=self.fine(ic[1],z*i.zoom*i.devicePixelRatioF()) if isinstance(ic,tuple) else None
            if pic:p.setRenderHint(QPainter.SmoothPixmapTransform);p.drawPixmap(QRectF(x-z/2,y-z/2,z,z),pic,QRectF(pic.rect()))
            else:icon(p,x,y,'Launch' if isinstance(ic,tuple) else ic,col(acc),round(z*.72))
        if not typed:
            for j,(text,ic,what) in enumerate(self.tries()):
                y=TOP+2+j*TRY;back(j,y,TRY);sign(ic,33,y+TRY/2,22);k.txt(LEFT,y,290,TRY,text,13,fg,True);k.right(w-172,y,150,TRY,what,12,mut)
            return
        if not self.rows:
            k.txt(LEFT,TOP,w-LEFT-24,ROW,'Looking through your apps' if self.waiting() else 'Keep typing',13,mut);return
        for j,a in enumerate(self.rows):
            y=TOP+j*ROW;back(j,y,ROW);sign(a.icon,33,y+ROW/2,26);room=w-LEFT-24
            if j==self.at and a.do:room-=cap(w-22,y+ROW/2,'Enter',fg)+10
            c=fg if a.do else mut
            if a.icon=='Sum' and a.do:k.txt(LEFT,y,room-110,ROW,a.title,18,c,True);k.right(LEFT+room-110,y,104,ROW,a.note,12,mut)
            elif a.note:k.txt(LEFT,y+5,room,19,a.title,13,c,True);k.txt(LEFT,y+23,room,16,a.note,11,mut)
            else:k.txt(LEFT,y,room,ROW,a.title,13,c,True)
