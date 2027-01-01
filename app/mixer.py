"""The volume of each app that has sound. Only Windows keeps one for every app. On a Mac the page has the slider of the whole computer.
And where the sound comes out: speakers, headphones or a screen.

`read`, `put`, `outputs` and `use` are for the thread of the sound. `Mixer` holds what the page shows."""
from core import *
import ctypes as c,functools,native,re,weakref
from PySide6.QtCore import QObject
MOST=9   # Rows that fit under each other.

@functools.lru_cache(300)
def title(path):
    """What a program calls itself, or its file name."""
    try:
        v=c.WinDLL('version');n=v.GetFileVersionInfoSizeW(c.c_wchar_p(path),None);data=c.create_string_buffer(n)
        if n and v.GetFileVersionInfoW(c.c_wchar_p(path),0,n,data):
            at=c.c_void_p();size=c.c_uint()
            def ask(k):return v.VerQueryValueW(data,c.c_wchar_p(k),c.byref(at),c.byref(size)) and size.value
            if ask('\\VarFileInfo\\Translation'):
                lang,page=c.cast(at,c.POINTER(c.c_uint16))[:2]
                for a in (f'{lang:04x}{page:04x}',f'{lang:04x}04b0','040904b0'):
                    if ask(f'\\StringFileInfo\\{a}\\FileDescription') and (text:=c.wstring_at(at).strip()):return text
    except (OSError,AttributeError):pass
    name=Path(path.replace('\\','/')).stem.replace('_',' ').strip();return name[:1].upper()+name[1:]
def owner(s):
    """Id, name and file of the program a sound belongs to. Apps that are a web page inside borrow a helper of Edge, and the app above it is the one people know."""
    pid=s.ProcessId
    if not pid:return 'system','System sounds',''
    if pid==os.getpid():return 'drift','Drift',''
    p=psutil.Process(pid)
    for _ in range(6):
        if p.name().lower()!='msedgewebview2.exe' or not (up:=p.parent()):break
        p=up
    try:path=p.exe()
    except psutil.AccessDenied:path=''
    return path or p.name(),title(path or p.name()),path
def sounds():
    """Every sound an app has open, on all outputs that are in use."""
    from pycaw.pycaw import AudioUtilities,AudioSession,IAudioSessionControl2,IAudioSessionManager2
    import comtypes
    outputs=AudioUtilities.GetDeviceEnumerator().EnumAudioEndpoints(0,1)   # Not pycaw's own list: it reads every detail of each output, which takes twenty times as long.
    for d in range(outputs.GetCount()):
        try:found=outputs.Item(d).Activate(IAudioSessionManager2._iid_,comtypes.CLSCTX_ALL,None).QueryInterface(IAudioSessionManager2).GetSessionEnumerator();n=found.GetCount()
        except (OSError,comtypes.COMError):continue
        for j in range(n):
            try:
                s=AudioSession(found.GetSession(j).QueryInterface(IAudioSessionControl2))
                if s.State!=2:yield (*owner(s),s)   # 2: that app is gone.
            except (OSError,comtypes.COMError,psutil.Error):continue
def read():
    """One row for each app: id, name, file, level, muted, and whether it plays right now."""
    out={}
    if WIN:
        for id,name,path,s in sounds():
            v=s.SimpleAudioVolume;level,quiet,live=round(v.GetMasterVolume()*100),bool(v.GetMute()),s.State==1;a=out.get(id)
            # A browser has one sound for each page. The ones that play speak for the app.
            if not a or live and not a['live']:out[id]=dict(id=id,name=name,path=path,level=level,muted=quiet,live=live)
            elif live==a['live']:a['level']=max(a['level'],level);a['muted']=a['muted'] and quiet
    return list(out.values())
def put(id,level=None,muted=None):
    """Set all sounds of one app. False when it has none any more."""
    hit=False
    for one,_,_,s in sounds():
        if one!=id:continue
        v=s.SimpleAudioVolume;hit=True
        if level is not None:
            v.SetMasterVolume(min(1.,max(0.,level/100)),None);muted=False if muted is None else muted
        if muted is not None:v.SetMute(bool(muted),None)
    return hit

# ---- where the sound comes out
if WIN:
    def outputs():
        """Everything that can play the sound: id, name, maker, picture, and whether it is in use."""
        from pycaw.pycaw import AudioUtilities
        from pycaw.api.mmdeviceapi.depend import PROPERTYKEY
        import comtypes
        every=AudioUtilities.GetDeviceEnumerator();found=every.EnumAudioEndpoints(0,1);out=[]
        try:now=every.GetDefaultAudioEndpoint(0,1).GetId()
        except (OSError,comtypes.COMError):now=''
        def ask(store,group,n):
            k=PROPERTYKEY();k.fmtid=comtypes.GUID(group);k.pid=n
            try:v=store.GetValue(c.pointer(k));a=v.GetValue() if v.vt in (19,31) else None;v.clear();return a   # A number or a text. pycaw makes up a text for everything else.
            except (OSError,comtypes.COMError,NotImplementedError):return
        for j in range(found.GetCount()):
            try:
                d=found.Item(j);id=d.GetId();s=d.OpenPropertyStore(0);own='{a45c254e-df1c-4efd-8020-67d146a850e0}'
                name=ask(s,own,2) or ask(s,own,14) or 'Output';form=ask(s,'{1da5d803-d492-4edd-8c23-e0c0ffee7f0e}',0)   # 3 and 5: headphones, with and without a microphone. 9: a screen.
                out.append(dict(id=id,name=str(name),more=str(ask(s,'{026e516e-b814-414b-83cd-856d6fef4822}',2) or ''),kind={3:'Music',5:'Music',9:'Screen'}.get(form,'Sound'),on=id==now))
            except (OSError,comtypes.COMError):continue   # It was unplugged this moment.
        return out
    def use(id):
        """Play everything there. Windows has no official way, so this looks whether it worked. Calls move along, unless they have an output of their own."""
        from pycaw.pycaw import AudioUtilities
        from pycaw.constants import ERole
        import comtypes
        every=AudioUtilities.GetDeviceEnumerator()
        def now(role):
            try:return every.GetDefaultAudioEndpoint(0,role).GetId()
            except (OSError,comtypes.COMError):return ''
        AudioUtilities.SetDefaultDevice(id,[ERole(r) for r in ((0,1,2) if now(2)==now(1) else (0,1))])
        for _ in range(20):
            if now(1)==id:return
            time.sleep(.025)
        raise OSError('Windows kept the other output')
else:
    class Spot(c.Structure):
        """What to ask Core Audio for, by its four letters."""
        _fields_=[('what',c.c_uint32),('side',c.c_uint32),('part',c.c_uint32)]
        def __init__(self,what,side='glob'):super().__init__(*(int.from_bytes(a.encode(),'big') for a in (what,side)),0)
    @functools.lru_cache(None)
    def core():
        a=c.CDLL('/System/Library/Frameworks/CoreAudio.framework/CoreAudio');b=c.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation');at,n=c.POINTER(Spot),c.c_uint32
        a.AudioObjectGetPropertyDataSize.argtypes=[n,at,n,c.c_void_p,c.POINTER(n)];a.AudioObjectGetPropertyData.argtypes=[n,at,n,c.c_void_p,c.POINTER(n),c.c_void_p];a.AudioObjectSetPropertyData.argtypes=[n,at,n,c.c_void_p,n,c.c_void_p]
        b.CFStringGetCString.argtypes=[c.c_void_p,c.c_char_p,c.c_long,n];b.CFStringGetCString.restype=c.c_ubyte;b.CFRelease.argtypes=[c.c_void_p];b.CFRelease.restype=None;return a,b
    def size(thing,spot):
        n=c.c_uint32();return 0 if core()[0].AudioObjectGetPropertyDataSize(thing,c.byref(spot),0,None,c.byref(n)) else n.value
    def ask(thing,what,side='glob',kind=c.c_uint32):
        spot=Spot(what,side);v=kind();n=c.c_uint32(c.sizeof(v));return None if core()[0].AudioObjectGetPropertyData(thing,c.byref(spot),0,None,c.byref(n),c.byref(v)) else v.value
    def text(thing,what):
        """A name. Core Audio hands over the string, so it is given back here."""
        p=ask(thing,what,kind=c.c_void_p)
        if not p:return ''
        room=c.create_string_buffer(1024);good=core()[1].CFStringGetCString(p,room,1024,0x08000100);core()[1].CFRelease(p);return room.value.decode('utf8','replace') if good else ''
    def devices():
        """The numbers of everything that can play the sound. They change, so an output is known by its lasting name."""
        spot=Spot('dev#');n=size(1,spot)//4;room=(c.c_uint32*n)();full=c.c_uint32(4*n)
        if not n or core()[0].AudioObjectGetPropertyData(1,c.byref(spot),0,None,c.byref(full),room):return []
        return [a for a in room[:full.value//4] if size(a,Spot('stm#','outp')) and ask(a,'dflt','outp') and not ask(a,'hidn')]
    WAYS={'bltn':('Built in','Sound'),'usb ':('USB','Sound'),'blue':('Bluetooth','Sound'),'blea':('Bluetooth','Sound'),'hdmi':('HDMI','Screen'),'dprt':('DisplayPort','Screen'),'airp':('AirPlay','Sound'),'thun':('Thunderbolt','Sound')}
    def outputs():
        """Everything that can play the sound: id, name, how it is connected, picture, and whether it is in use."""
        import bridge
        now=ask(1,'dOut');out=[]
        for a in devices():
            way,kind=WAYS.get((ask(a,'tran') or 0).to_bytes(4,'big').decode('latin1'),('','Sound'));id,name=text(a,'uid '),text(a,'lnam')
            if id:out.append(dict(id=id,name=name or 'Output',more=way,kind=bridge.guess(name,kind),on=a==now))
        return out
    def use(id):
        """Play everything there. The small sounds of the Mac move along when they were on the same output."""
        new=next((a for a in devices() if text(a,'uid ')==id),None)
        if new is None:raise OSError('That output is gone')
        for what in (('dOut','sOut') if ask(1,'sOut')==ask(1,'dOut') else ('dOut',)):
            spot=Spot(what);n=c.c_uint32(new)
            if core()[0].AudioObjectSetPropertyData(1,c.byref(spot),0,None,4,c.byref(n)):raise OSError('macOS kept the other output')
        for _ in range(20):   # It answers before it is done.
            if ask(1,'dOut')==new:return
            time.sleep(.025)

class Mixer(QObject):
    def __init__(self,hub):super().__init__(hub);self.h=hub;self.rows=[];self.want={};self.held={};self.read=False;self.outs=[];self.choosing=weakref.WeakSet();self.target=''   # choosing: the notches that show the list of outputs.
    def row(self,id):
        if id=='main':return dict(id='main',name='Main volume',path='',level=self.h.vol,muted=self.h.muted,live=True)
        return next((a for a in self.rows if a['id']==id),None)
    def shown(self):return self.rows[:MOST]
    @property
    def busy(self):return 'mix' in self.h.queued or time.monotonic()<self.held.get('main',(0,))[0]
    def tick(self):
        h=self.h
        if not h.handy.panel('Volume'):self.read=False;return
        if h.ready('mixer',1):h.job('mixer',read)
        if h.ready('outs',2):h.job('outs',outputs)
    def got(self,rows):
        """What Windows says. Rows keep their place while somebody looks, or the slider under the pointer would be another one."""
        now=time.monotonic();new={a['id']:a for a in rows};order=[a['id'] for a in self.rows] if self.read else [];self.read=True
        for id,(until,a) in list(self.held.items()):
            if now>until:del self.held[id]
            elif id in new:new[id].update(a)   # Asked for a moment ago. This answer may be older.
        rest=sorted((a for a in rows if a['id'] not in order),key=lambda a:(not a['live'],a['id']=='system',a['name'].casefold()))
        self.rows=[new[id] for id in order if id in new]+rest
    # ---- where it comes out
    @property
    def out(self):return next((a for a in self.outs if a['on']),None)
    def heard(self,rows):
        """What can play the sound. The one in use comes first, the others by name."""
        if self.target and any(a['id']==self.target for a in rows):rows=[{**a,'on':a['id']==self.target} for a in rows]   # Chosen a moment ago. This answer is older.
        rows=[{**a,'more':re.sub(r'^\d+- ','',a['more'])} for a in rows];seen={}   # Windows counts the makers, as in: 2- USB Audio.
        for a in rows:seen.setdefault((a['name'],a['more']),[]).append(a['id'])
        same={id:n for ids in seen.values() if len(ids)>1 for n,id in enumerate(sorted(ids),1)}   # Two screens of one kind. The number stays with its screen.
        rows=[{**a,'name':f"{a['name']} {same[a['id']]}" if a['id'] in same else a['name']} for a in rows]
        self.outs=sorted(rows,key=lambda a:(not a['on'],a['name'].casefold(),a['more'].casefold()))
    def choose(self,id,i):
        """back, choose, or the id of an output. i: the notch where somebody pressed."""
        self.choosing.discard(i)
        if id=='choose' and len(self.outs)>1:self.choosing.add(i)
        row=next((a for a in self.outs if a['id']==id),None)
        if row and not row['on']:self.target=id;self.outs=[{**a,'on':a is row} for a in self.outs];self.turn()
    def turn(self):
        if not self.target or 'out' in self.h.queued:return
        id=self.target
        def work():
            def one(fn,*a):   # An error would put a name into the log that people send.
                try:return True,fn(*a)
                except Exception:return False,None
            return id,one(use,id)[0],one(outputs)[1],one(native.volume,0)[1]   # A screen may have no volume of its own.
        self.h.job('out',work)
    def turned(self,v,err):
        id,done,rows,level=v or (self.target,False,None,None)
        if id!=self.target:self.turn();return   # Somebody was quick and chose another one meanwhile.
        name=next((a['name'] for a in self.outs if a['id']==id),'That output');self.target='';self.h.next['outs']=self.h.next['mixer']=0
        if rows is not None:self.heard(rows)
        if level and 'main' not in self.want:self.held.pop('main',None);self.h.vol,self.h.muted=level
        if not done and (i:=self.h.current()):i.card(f'{name} could not be used','Choose it in the sound settings','Sound settings',7,'Sound')
    # ---- how loud
    def ask(self,id,**a):
        """Show it at once, and tell Windows one thing at a time."""
        row=self.row(id)
        if not row:return
        if 'level' in a:a['muted']=False
        if id=='main':
            self.h.vol=a.get('level',self.h.vol);self.h.muted=a['muted']
        else:row.update(a)
        self.held[id]=time.monotonic()+1.2,{**self.held.get(id,(0,{}))[1],**a};self.want[id]={**self.want.get(id,{}),**a};self.send()
    def send(self):
        if not self.want or 'mix' in self.h.queued:return
        want,self.want=self.want,{}
        def work():
            main=None;gone=[]
            for id,a in want.items():
                level=a.get('level');quiet=a.get('muted')   # Both, when somebody is quick. The level alone would switch the sound on again.
                if id!='main':put(id,level,quiet) or gone.append(id)
                elif level is not None:
                    main=native.volume_to(level)
                    if quiet:main=native.mute(True)
                else:main=native.mute(quiet)
            return main,gone
        self.h.job('mix',work)
    def sent(self,v,err):
        main,gone=v or (None,());self.rows=[a for a in self.rows if a['id'] not in gone]   # That app closed meanwhile.
        if main and 'main' not in self.want:self.h.vol,self.h.muted=main
        if err:self.held.clear();self.h.next['mixer']=0
        self.send()
    def slide(self,id,k):self.ask(id,level=round(100*min(1.,max(0.,k))))
    def step(self,id,by):
        if row:=self.row(id):self.ask(id,level=min(100,max(0,row['level']+by)))
    def quiet(self,id):
        if row:=self.row(id):self.ask(id,muted=not row['muted'])
