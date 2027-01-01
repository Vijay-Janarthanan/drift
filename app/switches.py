"""The quick switches over the tools: Wi-Fi, Bluetooth, dark mode and the microphone.

`read`, `put`, `mic` and `mute_mic` are for the threads of the background work. A part this computer does not have is None, and gets no switch."""
from core import *
import bridge,subprocess,re,threading
from PySide6.QtCore import QObject
NAMES=dict(wifi='Wi-Fi',bluetooth='Bluetooth',dark='Dark mode',mic='Microphone')
bars=[False,True]   # Whether the taskbar is dark while apps are light, and while apps are dark. Windows lets people mix them.
ours=[]   # The microphones Drift muted. Only these open again.
turn=threading.Lock()   # For the dark mode, which is two settings.
if WIN:
    import ctypes as c,winreg
    LOOK=r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
    def radios():
        """What Windows can switch: Wi-Fi and Bluetooth, each with its entry."""
        all_=bridge.factory('Windows.Devices.Radios.Radio','5fb6a12e-67cb-46ae-aae9-65919f86eff4');rows=bridge.wait(all_.get(6),limit=8);out=[]
        for j in range(rows.get(7,kind=c.c_uint32)):
            r=rows.get(6,c.c_uint32(j)).ask('252118df-b33e-416a-875f-1cf38ae2d83e');k={1:'wifi',3:'bluetooth'}.get(r.get(11,kind=c.c_int))
            if k:out.append((k,r))
        return all_,out
    def light():
        """Whether apps are light, and whether the taskbar is."""
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,LOOK) as at:
                def ask(k):
                    try:return bool(winreg.QueryValueEx(at,k)[0])
                    except OSError:return True
                return ask('AppsUseLightTheme'),ask('SystemUsesLightTheme')
        except OSError:return True,True
    def paint(apps,bar):
        """Make apps and the taskbar light or dark, and tell every window. One that hangs is not waited for."""
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,LOOK,0,winreg.KEY_SET_VALUE) as at:
            for name,v in (('AppsUseLightTheme',apps),('SystemUsesLightTheme',bar)):winreg.SetValueEx(at,name,0,winreg.REG_DWORD,int(v))
        c.windll.user32.SendMessageTimeoutW(c.c_void_p(0xffff),0x1a,None,c.c_wchar_p('ImmersiveColorSet'),2,100,None)
    def read():
        with turn:apps,bar=light();bars[not apps]=not bar
        out=dict(wifi=None,bluetooth=None,dark=not apps)
        try:
            for k,r in radios()[1]:out[k]=bool(out[k]) or r.get(9,kind=c.c_int)==1
        except (OSError,TimeoutError):pass   # A Windows without this service.
        return out
    def put(k,on):
        if k=='dark':
            with turn:
                apps,bar=light();bars[not apps]=not bar
                if apps==on:paint(not on,not bars[on])   # Otherwise it is so already.
            return
        refused=bridge.Missing('Windows did not allow it. Look under Privacy & security, Radios.');all_,rows=radios()
        if any(one==k and r.get(9,kind=c.c_int)==3 for one,r in rows):raise bridge.Missing('It is off by a key or switch on this computer, or by its settings at start.')
        op=all_.get(9);bridge.wait(op,None,20)
        if op.get(8,kind=c.c_int)!=1:raise refused
        for one,r in rows:
            if one==k:
                op=r.get(6,c.c_int(1 if on else 2));bridge.wait(op,None,20)
                if op.get(8,kind=c.c_int)!=1:raise refused
    def mics():
        """Every microphone that is connected. A call may use another one than Windows does."""
        import comtypes
        from pycaw.pycaw import AudioUtilities,IAudioEndpointVolume
        out={};rows=AudioUtilities.GetDeviceEnumerator().EnumAudioEndpoints(1,1)
        for j in range(rows.GetCount()):
            try:d=rows.Item(j);out[d.GetId()]=d.Activate(IAudioEndpointVolume._iid_,comtypes.CLSCTX_ALL,None).QueryInterface(IAudioEndpointVolume)
            except (OSError,comtypes.COMError):continue   # It was unplugged just now.
        return out
    def usual():
        """The microphone of Windows. Calls can have one of their own, so there may be two."""
        import comtypes
        from pycaw.pycaw import AudioUtilities
        out=[];all_=AudioUtilities.GetDeviceEnumerator()
        for role in (1,2):
            try:out.append(all_.GetDefaultAudioEndpoint(1,role).GetId())
            except (OSError,comtypes.COMError):continue   # There is none.
        return out
    def mic():
        """Whether anybody could hear this computer. None without a microphone."""
        rows=mics();return any(not a.GetMute() for a in rows.values()) if rows else None
    def mute_mic(off):
        """Silence all of them, or open those again that were open before."""
        rows=mics();wrong=None
        for id in [k for k,a in rows.items() if not a.GetMute()] if off else [k for k in ours if k in rows] or [k for k in usual() if k in rows]:
            try:
                rows[id].SetMute(bool(off),None)
                if off and id not in ours:ours.append(id)
                elif not off and id in ours:ours.remove(id)
            except Exception as ex:wrong=ex   # The others still get their turn.
        if wrong:raise wrong
else:
    port=None;loud=75
    def run(*a,limit=10):
        r=subprocess.run(a,capture_output=True,text=True,timeout=limit);return r.stdout.strip() if not r.returncode else None
    def read():
        """macOS lets no app switch Bluetooth, so that one is never there."""
        global port
        if port is None:m=re.search(r'Hardware Port: (?:Wi-Fi|AirPort)\s+Device: (\w+)',run('/usr/sbin/networksetup','-listallhardwareports') or '');port=m[1] if m else ''
        said=run('/usr/sbin/networksetup','-getairportpower',port) if port else None
        return dict(wifi=said.endswith(': On') if said and ': O' in said else None,bluetooth=None,dark=run('/usr/bin/defaults','read','-g','AppleInterfaceStyle')=='Dark')
    def put(k,on):
        if k=='wifi':
            said=run('/usr/sbin/networksetup','-setairportpower',port,'on' if on else 'off')
            if said is None or said:raise bridge.Missing('macOS did not allow it. It may ask for an administrator.')
        elif k=='dark' and run('/usr/bin/osascript','-e',f'tell application "System Events" to tell appearance preferences to set dark mode to {str(on).lower()}',limit=90) is None:
            raise bridge.Missing('Allow Drift under Privacy & Security, Automation.')
    def mic():
        said=run('/usr/bin/osascript','-e','input volume of (get volume settings)');return int(said)>0 if said and said.isdigit() else None
    def mute_mic(off):
        global loud
        now=run('/usr/bin/osascript','-e','input volume of (get volume settings)') or ''
        if off and now.isdigit() and int(now):loud=int(now)
        if run('/usr/bin/osascript','-e',f'set volume input volume {0 if off else loud}') is None:raise OSError('no microphone')

class Switches(QObject):
    def __init__(self,hub):
        super().__init__(hub);self.h=hub;self.on={};self.want={};self.held={};self.known=False;o=hub.o
        if len(o['darkBars'])==2:bars[:]=map(bool,o['darkBars'])
        ours[:]=[a for a in o['ourMics'] if isinstance(a,str)]
    def shown(self):return [k for k in NAMES if self.on.get(k) is not None]
    def tick(self):
        """Once at the start, so the page has its size when it opens. Then only while somebody sees them."""
        h=self.h
        if self.known and not h.handy.panel('Tools'):return
        self.known=True
        if h.ready('switches',3 if WIN else 6):h.job('switches',read)
        if h.ready('mic',3 if WIN else 6):h.job('mic',mic)
    def got(self,rows):
        for k,v in rows.items():
            if v is None or time.monotonic()>self.held.get(k,0) or self.on.get(k) is None:self.on[k]=v   # None: it was unplugged.
        self.keep()
    def keep(self):
        """What to give back is known after a restart too."""
        o=self.h.o
        if o['darkBars']!=bars or o['ourMics']!=ours:o['darkBars'],o['ourMics']=bars[:],ours[:];self.h.save()
    def press(self,k):self.ask(k,not self.on.get(k))
    def ask(self,k,on):
        name=NAMES[k]
        if self.on.get(k) is None:
            self.known=False;self.h.next['mic' if k=='mic' else 'switches']=0   # Right after the start Windows may not have been ready. Look again.
            self.h.handy.card(f'No {name} to switch',f'This computer has no {name}' if WIN or k!='bluetooth' else 'macOS lets no app switch it',symbol='Info');return
        needs=self.needs() if k=='bluetooth' and not on else ''
        if needs:self.h.studio.popup('Turn Bluetooth off?',[(f'Turn it off. {needs} stops working',lambda:self.set(k,on)),('Keep it on',None)])
        else:self.set(k,on)
    def needs(self):
        """A mouse or keyboard that would stop working. Without it nobody could switch Bluetooth on again."""
        try:return next((a['name'] for a in bridge.gear() if a.get('input') or a['kind'] in ('Mouse','Keyboard')),'')
        except Exception:return ''
    def set(self,k,on):
        self.on[k]=on;self.held[k]=time.monotonic()+30;self.want[k]=on;self.send();self.h.refresh()
    def send(self):
        """One order at a time for each switch. Of many quick presses only the last one counts."""
        for k in [k for k in self.want if 'switch:'+k not in self.h.queued]:
            on=self.want.pop(k);self.h.job('switch:'+k,lambda k=k,on=on:mute_mic(not on) if k=='mic' else put(k,on))
    def sent(self,k,err):
        h=self.h;self.keep()
        if k not in self.want:
            self.held[k]=time.monotonic()+(0 if err else 1.5)   # It takes a moment until Windows says so itself.
            if err:
                if self.on.get(k) is not None:self.on[k]=not self.on[k]
                h.next['mic' if k=='mic' else 'switches']=0
                h.handy.card(f'{NAMES[k]} did not change',str(err) if isinstance(err,bridge.Missing) else 'Try it in the settings of '+('Windows' if WIN else 'your Mac'),5)
        self.send()
