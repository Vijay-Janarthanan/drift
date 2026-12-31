import json, time, os, sys, zipfile, threading, datetime as dt
from pathlib import Path
import psutil

WIN=sys.platform=='win32'
defaults=dict(mode="All displays",selected=[],positions={},theme="Dark",scale=100,opacity=100,style="Docked",
              motion=True,hover=True,pinned='',last='',popouts=[],popoutSpots={},companionWas=[],lastCharacter='',visitorsWas=[],delay=700,fullscreen=True,pet=True,xp=0,hat="None",
              calm=False,scene="Plain",notice=False,react=True,media=True,power=True,system=True,
              characterScreen='',suitBehaviour='Playful',displayActions='On events',portalFights='Sometimes',battleFoes={},screenPlay='Sometimes',suitMemory={},castMemories={},
              clipboard=False,ai=False,aiPeriod=1,alerts=False,limit=10,water=0,goal=8,date="",drink=0,rest=0,eyes=0,
              start=8,end=22,minutes=25,breaklen=5,born=time.time(),meals=0,smart=True,
              pause=0,clock24=True,quiet=False,sensors=True,hotkey=True,look=2,
              seconds=False,boxKey='Enter',ampm=True,datefmt='Mon 14',weekstart='Monday',unit='Celsius',
              left='Time',center='Companion',right='Date',idlew=196,idleh=36,corner=30,shoulders=True,shadow=True,glow=True,
              speed='Normal',bounce='Subtle',grow=True,accentc='#85e6ca',yearTab=1,tabs=['Year','Timer','Tasks','Notes','Shelf','Clipboard','Tools'],
              covers=False,musicPill=True,timerPill=True,claude=True,limitsLine=False,codex=False,signalSecs=10,signalPlace='Beside',signalFold='Show, then fold',
              version='',askedStart=False,updates='Ask me',checkEvery='Every day',checkedAt=0,themeSync=True,character='moko',looks={},castVisits=False,sceneDialogue=True,themeEffects=True,adventure='Normal',season='Automatic',guests=True,outfit='With the theme',region='Automatic',chill='Automatic',rainlook=True,nightlook=True,seasonSkip='',seasonSeen='',moment='')
dates={'Mon 14':'%a %d','14 Dec':'%d %b','Dec 14':'%b %d','14/12':'%d/%m','12/14':'%m/%d','2026-12-14':'%Y-%m-%d','Monday':'%A'}
def clocktext(o,now=None,seconds=None):
    """The time the way the user set it."""
    now=now or dt.datetime.now()
    tail=':%S' if (o['seconds'] if seconds is None else seconds) else ''
    if o['clock24']:return now.strftime('%H:%M'+tail)
    return now.strftime('%I:%M'+tail).lstrip('0')+(now.strftime(' %p') if o['ampm'] else '')
def tabname(k):
    """The name of a widget as people read it. The key of the year tab stays the same, its name changes on 1 January."""
    return str(dt.date.today().year) if k=='Year' else 'Music' if k=='Home' else k
def screen_id(s):
    # Identical external displays can share a model name on macOS.
    from PySide6.QtGui import QGuiApplication
    peers=[a for a in QGuiApplication.screens() if a.name()==s.name()]
    if len(peers)<2:return s.name()
    return s.name()+' · '+str(peers.index(s)+1)

def displays(mode, names, selected, primary, mouse, active):
    if mode=='All displays': return names
    if mode=='Custom': return [n for n in names if n in selected] or [primary]
    follow={'Follow pointer':mouse,'Follow active window':active}.get(mode)
    return [follow if follow in names else primary]

class Timer:
    def __init__(self):
        self.stop()
    def stop(self):
        self.total=self.left=self.until=0
        self.label='Focus'
    def start(self,seconds,label='Focus'):
        self.label=label
        self.total=self.left=seconds
        self.until=time.time()+seconds
    def remaining(self):
        return max(0,self.until-time.time()) if self.until else self.left
    def pause(self):
        if self.until:
            self.left=self.remaining()
            self.until=0
        elif self.left:
            self.until=time.time()+self.left
    def extend(self):
        self.total+=60
        if self.until:self.until+=60
        else:self.left+=60

class Processor:
    """How busy the processor is, in percent, as the Task Manager of Windows says it.

    psutil adds up the time that programs were given. Windows can count far too little of that: on one computer it said
    15 percent when the processor worked at 80. So Windows is asked for the work done instead. Opening that counter can
    take half a second, so read this in the background."""
    COUNTER=r'\Processor Information(_Total)\% Processor Utility'
    def __init__(self):
        self.lock=threading.Lock();self.query=self.counter=self.last=None;self.at=None;self.value=0.;self.fails=0;self.simple=not WIN
    def open(self):
        import ctypes as c
        self.pdh=d=c.WinDLL('pdh');q,n=c.c_void_p(),c.c_void_p()
        d.PdhOpenQueryW.argtypes=[c.c_wchar_p,c.c_void_p,c.c_void_p];d.PdhAddEnglishCounterW.argtypes=[c.c_void_p,c.c_wchar_p,c.c_void_p,c.c_void_p]
        d.PdhCollectQueryData.argtypes=[c.c_void_p];d.PdhGetFormattedCounterValue.argtypes=[c.c_void_p,c.c_ulong,c.c_void_p,c.c_void_p]
        if d.PdhOpenQueryW(None,None,c.byref(q)) or d.PdhAddEnglishCounterW(q,self.COUNTER,None,c.byref(n)) or d.PdhCollectQueryData(q):raise OSError('No such counter')
        self.query,self.counter=q,n
    def utility(self):
        """The work since the last reading. More than 100 when the processor runs faster than its basic speed."""
        import ctypes as c
        class Value(c.Structure):_fields_=[('status',c.c_ulong),('number',c.c_double)]
        v=Value()
        if self.pdh.PdhCollectQueryData(self.query) or self.pdh.PdhGetFormattedCounterValue(self.counter,0x200,None,c.byref(v)) or v.status>1:raise OSError('No data')
        return v.number
    def times(self):
        t=psutil.cpu_times();return sum(t),t.idle
    def read(self):
        with self.lock:
            now=time.monotonic()
            if self.at is not None and now-self.at<1:return self.value   # Two places ask. Neither shortens the measurement of the other.
            if not self.simple:
                try:
                    if self.at is None:self.open();time.sleep(.5)
                    self.value=min(100.,max(0.,self.utility()));self.fails=0
                except (OSError,AttributeError):
                    self.fails+=1;self.simple=self.at is None or self.fails>3   # Once can happen, for example after a sleep.
            if self.simple:
                if self.last is None:self.last=self.times();time.sleep(.3)
                total,idle=self.times();gone=total-self.last[0]
                if gone>0:self.value=min(100.,max(0.,100*(1-(idle-self.last[1])/gone)));self.last=total,idle
            self.at=time.monotonic();return self.value
processor=Processor()

def stats():
    rows={}
    if WIN:
        import ctypes as c
        size=c.c_ulong()
        query=c.windll.ntdll.NtQuerySystemInformation
        query(5,None,0,c.byref(size))
        for _ in range(3):
            data=c.create_string_buffer(size.value+65536)
            if query(5,data,len(data),c.byref(size))==0:
                offset=0
                # SYSTEM_PROCESS_INFORMATION, 64-bit Windows
                while offset+152<=size.value:
                    count=c.c_ushort.from_buffer(data,offset+56).value
                    ptr=c.c_void_p.from_buffer(data,offset+64).value
                    if ptr and c.addressof(data)<=ptr<=c.addressof(data)+size.value-count:
                        name=c.wstring_at(ptr,count//2)
                        rows[name]=rows.get(name,0)+c.c_uint64.from_buffer(data,offset+144).value
                    delta=c.c_uint32.from_buffer(data,offset).value
                    if not delta:break
                    offset+=delta
                return psutil.virtual_memory().percent,processor.read(),sorted(rows.items(),key=lambda x:-x[1])[:5]
    for p in psutil.process_iter(['name','memory_info']):
        m=p.info['memory_info']
        if p.pid and m:
            name=p.info['name'] or 'System'
            rows[name]=rows.get(name,0)+m.rss
    return psutil.virtual_memory().percent,processor.read(),sorted(rows.items(),key=lambda x:-x[1])[:5]

def usage(root=None):
    """Today's tokens from the logs on this computer: Claude Code, then Codex."""
    import ledger
    return ledger.Ledger(root,1).update().today()

def archive(paths,target):
    target=Path(target).resolve()
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for index,p in enumerate(map(Path,paths),1):
            if p.is_symlink():continue
            for f in p.rglob('*') if p.is_dir() else [p]:
                if f.is_file() and not f.is_symlink() and f.resolve()!=target:
                    z.write(f,str(index)+'/'+f.relative_to(p.parent).as_posix())
    return target.name
