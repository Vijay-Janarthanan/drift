from core import *
import ctypes as c, subprocess, os, re, math
from ctypes import wintypes as w

def top_area(free,whole,camera):
    """The part of a display a notch at the top may use: up to the real edge, or below the camera of a MacBook, which would hide it."""
    top=max(free.top(),whole.top()+camera) if camera else whole.top()
    return free.adjusted(0,top-free.top(),0,0)

def exposed_tops(rectangles):
    """Split window ledges wherever a window nearer the viewer obscures the path."""
    out=[]
    for i,(left,top,right,_) in enumerate(rectangles):
        spans=[(left,right)]
        for x,y,r,b in rectangles[:i]:
            if y>top or b<=top-105:continue
            spans=[(a,z) for l,h in spans for a,z in ((l,min(x,h)),(max(r,l),h)) if z-a>=168]
        out.extend((l,top,r) for l,r in spans)
    return out

def owner_of(app,name,procs):
    """Which process shows the app behind a notification, from (pid, program path) pairs of processes with a window.
    A Store app runs from its own package folder; a desktop app is found by its program, or by a word of its id or name."""
    app=(app or '').lower();family=app.split('!')[0] if '!' in app else ''
    words={t for t in re.split(r'[^a-z0-9]+',app+' '+(name or '').lower()) if len(t)>2}
    def score(path):
        parts=[q.lower() for q in re.split(r'[\\/]',path)];exe=parts[-1];stem=exe.removesuffix('.exe')
        if stem=='explorer':return 0
        if '_' in family:
            pkg,pub=family.rsplit('_',1)
            return 3 if any(q.startswith(pkg+'_') and q.endswith('_'+pub) for q in parts[:-1]) else 0
        if exe.endswith('.exe') and exe in app:return 2
        return 1 if stem in words else 0
    best=max(procs,key=lambda q:score(q[1]),default=None)
    return best[0] if best and score(best[1]) else None
def start(target):
    """Open a shell target such as shell:AppsFolder\\<app id>. Explorer is run directly, so no shell reads it."""
    if WIN:subprocess.Popen(['explorer.exe',target],close_fds=True)
if WIN:
    u=c.windll.user32
    u.GetForegroundWindow.restype=w.HWND
    class Idle(c.Structure):
        _fields_=[('size',w.UINT),('tick',w.DWORD)]
    def foreground(notice=False):
        hwnd=u.GetForegroundWindow()
        r=w.RECT()
        u.GetWindowRect(w.HWND(hwnd),c.byref(r))
        pid=w.DWORD()
        u.GetWindowThreadProcessId(w.HWND(hwnd),c.byref(pid))
        idle=Idle(8,0)
        u.GetLastInputInfo(c.byref(idle))
        name=''
        if notice and pid.value:
            try:name=psutil.Process(pid.value).name().lower()
            except psutil.Error:pass
        buf=c.create_unicode_buffer(128)
        u.GetClassNameW(w.HWND(hwnd),buf,128)
        normal=buf.value not in ('Progman','WorkerW','Shell_TrayWnd','Windows.UI.Core.CoreWindow')
        state=c.c_int()
        c.windll.shell32.SHQueryUserNotificationState(c.byref(state))
        return (r.left,r.top,r.right,r.bottom),name,normal,((c.windll.kernel32.GetTickCount()-idle.tick)&0xffffffff)/1000,state.value in (2,3,4,6)
    def tops():
        """Upper edges of the open windows, front to back, as left, top, right in native pixels. Nothing inside them is read."""
        seen=[]
        @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
        def visit(hwnd,_):
            h=w.HWND(hwnd)
            if len(seen)<12 and u.IsWindowVisible(h) and not u.IsIconic(h) and u.GetWindowTextLengthW(h):
                pid=w.DWORD();u.GetWindowThreadProcessId(h,c.byref(pid));hid=w.DWORD();c.windll.dwmapi.DwmGetWindowAttribute(h,14,c.byref(hid),4);r=w.RECT();c.windll.dwmapi.DwmGetWindowAttribute(h,9,c.byref(r),c.sizeof(r))
                if pid.value!=os.getpid() and not hid.value and r.right-r.left>200 and r.bottom-r.top>120:
                    seen.append((r.left,r.top,r.right,r.bottom))
            return True
        u.EnumWindows(visit,0);return exposed_tops(seen)
    u.GetClipboardOwner.restype=w.HWND;u.GetClipboardData.restype=w.HANDLE
    k32=c.windll.kernel32;k32.GlobalLock.argtypes=k32.GlobalUnlock.argtypes=k32.GlobalSize.argtypes=[w.HANDLE]
    k32.GlobalLock.restype=c.c_void_p;k32.GlobalSize.restype=c.c_size_t
    def has_format(name):return bool(u.IsClipboardFormatAvailable(u.RegisterClipboardFormatW(name)))
    def clip_marker(name):
        """The number an app stored under a clipboard marker, or None when it cannot be read."""
        for _ in range(3):
            if u.OpenClipboard(None):break
            time.sleep(.01)
        else:return None
        try:
            h=u.GetClipboardData(u.RegisterClipboardFormatW(name));p=k32.GlobalLock(h) if h else None
            try:return c.c_uint32.from_address(p).value if p and k32.GlobalSize(h)>=4 else None
            finally:
                if p:k32.GlobalUnlock(h)
        finally:u.CloseClipboard()
    def private_clip():
        if any(map(has_format,('ExcludeClipboardContentFromMonitorProcessing','Clipboard Viewer Ignore','Password'))):return True
        # Apps answer 1 (keep it in the history) or 0 (leave it out) here. Only a 0, or an answer that cannot be read, keeps the copy out.
        if has_format('CanIncludeInClipboardHistory') and clip_marker('CanIncludeInClipboardHistory')!=1:return True
        return any(x in clip_source().lower() for x in ('keepass','bitwarden','1password','dashlane','lastpass'))
    def clip_source():
        """Name of the program that put the current item on the clipboard, or nothing."""
        pid=w.DWORD();u.GetWindowThreadProcessId(w.HWND(u.GetClipboardOwner()),c.byref(pid))
        try:return psutil.Process(pid.value).name() if pid.value else ''
        except psutil.Error:return ''
    def clip_seq():
        """A number that changes whenever anything is copied."""
        return u.GetClipboardSequenceNumber()
    def volume(delta):
        from pycaw.pycaw import AudioUtilities
        endpoint=AudioUtilities.GetSpeakers().EndpointVolume
        if delta=='mute':endpoint.SetMute(not endpoint.GetMute(),None)
        elif delta:
            endpoint.SetMute(False,None)
            endpoint.SetMasterVolumeLevelScalar(min(1,max(0,endpoint.GetMasterVolumeLevelScalar()+delta/100)),None)
        return round(endpoint.GetMasterVolumeLevelScalar()*100),bool(endpoint.GetMute())
    def brightness(delta,index):
        import screen_brightness_control as sbc
        n=max(0,min(100,sbc.get_brightness(display=index)[0]+delta))
        sbc.set_brightness(n,display=index)
        return n
    def volume_to(level):
        from pycaw.pycaw import AudioUtilities
        endpoint=AudioUtilities.GetSpeakers().EndpointVolume;endpoint.SetMute(False,None);endpoint.SetMasterVolumeLevelScalar(min(1,max(0,level/100)),None)
        return round(endpoint.GetMasterVolumeLevelScalar()*100),False
    def mute(on):
        from pycaw.pycaw import AudioUtilities
        endpoint=AudioUtilities.GetSpeakers().EndpointVolume;endpoint.SetMute(bool(on),None)
        return round(endpoint.GetMasterVolumeLevelScalar()*100),bool(endpoint.GetMute())
    def brightness_to(n,index):
        import screen_brightness_control as sbc
        n=max(0,min(100,n));sbc.set_brightness(n,display=index)
        return n
    # ---- programs, as the Start menu lists them
    def apps():
        """Name and id of everything in the Start menu. For a thread of the pool: it takes about half a second."""
        import comtypes.client
        items=comtypes.client.CreateObject('Shell.Application',dynamic=True).NameSpace('shell:AppsFolder').Items();out=[]
        for j in range(items.Count):
            a=items.Item(j);name,id=a.Name,a.Path
            if name and id:out.append((name,id))
        return out
    def launch(id):os.startfile('shell:AppsFolder\\'+id)
    def pixels(data,wide,tall,line):
        """A picture from the bytes of Windows. Where a color is stronger than its pixel is visible, the colors are the full ones. Read the other way they leave specks along the edge."""
        from PySide6.QtGui import QImage
        full=any(max(data[a],data[a+1],data[a+2])>data[a+3] for y in range(tall) for a in range(y*line,y*line+wide*4,4))
        im=QImage(data,wide,tall,line,QImage.Format_ARGB32 if full else QImage.Format_ARGB32_Premultiplied);return im.convertToFormat(QImage.Format_ARGB32_Premultiplied) if full else im.copy()
    def app_picture(id):
        """The icon of a program as a picture, or None. It takes a few hundredths of a second, so not in the main thread."""
        import comtypes
        from PySide6.QtCore import Qt
        class Size(c.Structure):_fields_=[('cx',c.c_long),('cy',c.c_long)]
        class Factory(comtypes.IUnknown):
            _iid_=comtypes.GUID('{bcc18b79-ba16-442f-80c4-8a59c30c463b}');_methods_=[comtypes.COMMETHOD([],comtypes.HRESULT,'GetImage',(['in'],Size),(['in'],c.c_int),(['out'],c.POINTER(w.HBITMAP)))]
        item=c.POINTER(Factory)();c.oledll.shell32.SHCreateItemFromParsingName(c.c_wchar_p('shell:AppsFolder\\'+id),None,c.byref(Factory._iid_),c.byref(item))
        made=w.HBITMAP(item.GetImage(Size(64,64),0))
        try:
            # Qt's own conversion loses what is see-through, and icons would get black corners. A positive height counts from the bottom.
            class Dib(c.Structure):_fields_=[('type',c.c_long),('wide',c.c_long),('tall',c.c_long),('line',c.c_long),('planes',w.WORD),('bits',w.WORD),('at',c.c_void_p),
                ('size',w.DWORD),('wide2',c.c_long),('tall2',c.c_long),('rest',w.DWORD*16)]
            d=Dib();c.windll.gdi32.GetObjectW(made,c.sizeof(d),c.byref(d))
            if not d.at or d.bits!=32:return None
            im=pixels(c.string_at(d.at,d.line*abs(d.tall)),d.wide,abs(d.tall),d.line)
            return im.flipped(Qt.Vertical) if d.tall2>0 else im
        finally:c.windll.gdi32.DeleteObject(made)
    # ---- the program in front, which gets the keyboard back
    def before():return u.GetForegroundWindow()
    def give_back(window):
        if window and u.IsWindow(w.HWND(window)):u.SetForegroundWindow(w.HWND(window))
    def let_forward():u.AllowSetForegroundWindow(w.DWORD(0xFFFFFFFF))   # What is started next may come to the front.
    def power_settings():os.startfile('ms-settings:powersleep')
    manager=None
    artkey=None
    artwork=None
    def worth(s):
        """Whether a player has anything to show: it is playing, or holds a track. Apps left open with nothing loaded still sign up an empty one."""
        try:
            if int(s.get_playback_info().playback_status)==4:return True
            p=s.try_get_media_properties_async().get();return bool(p.title or p.artist)
        except Exception:return False
    def playing(s):
        try:return int(s.get_playback_info().playback_status)==4
        except Exception:return False
    browsers={'308046B0AF4A39CB':'Firefox','MSEdge':'Edge'}
    known={}
    def store_name(aumid):
        """Windows' own name for a Store app, such as Media Player."""
        try:
            from winrt.windows.applicationmodel import AppInfo
            return AppInfo.get_from_app_user_model_id(aumid).display_info.display_name or None
        except Exception:return None
    def app_name(aumid):
        """A readable name for the app behind a player: Spotify for Spotify.exe, Media Player for the Store app."""
        aumid=aumid or ''
        if aumid in browsers:return browsers[aumid]
        if '!' in aumid:
            if aumid not in known:known[aumid]=store_name(aumid)
            if known[aumid]:return known[aumid]
            return aumid.split('!')[0].rsplit('_',1)[0].split('.')[-1]
        n=aumid.split('\\')[-1]
        if n.lower().endswith('.exe'):n=n[:-4]
        return n.split('.')[-1]
    def mend_media():
        """End the service of Windows that knows what plays, when it no longer answers. Windows starts it anew after a few seconds. True when that was done.
        Only its own program is ended, and only when it belongs to whoever is signed in and no other service lives in it."""
        rows=[]
        for a in psutil.win_service_iter():
            try:rows.append((a.name(),a.pid()))
            except Exception:pass
        for pid in {p for n,p in rows if n.startswith('NPSMSvc') and p}:
            try:
                p=psutil.Process(pid)
                if sum(q==pid for _,q in rows)==1 and p.name().lower()=='svchost.exe' and p.cmdline()[-2:]==['-s','NPSMSvc'] and p.username()==psutil.Process().username():p.terminate();return True
            except psutil.Error:pass
        return False
    from playhead import Playhead
    heads={}   # Player to how far its song is.
    def media(action=None,value=0):
        global manager,artkey,artwork,sources,preferred,last,switched
        import winrt.windows.media, winrt.windows.foundation, winrt.windows.storage.streams
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
        ids=lambda a:a.source_app_user_model_id
        def on(a):
            """Playing, as far as Drift knows: for a moment after a switch, players have not yet said they started or paused."""
            if switched and time.monotonic()-switched[1]<2.5:
                if ids(a)==switched[0]:return True
                if ids(a) in switched[2]:return False
            return playing(a)
        pool=[]
        try:
            if manager is None:manager=Manager.request_async().get()
            session=manager.get_current_session()
            if hasattr(manager,'get_sessions'):
                # Only players with something in them. The playing ones first, and of those Windows' current one.
                current=ids(session) if session is not None else None
                pool=sorted((a for a in manager.get_sessions() if worth(a)),key=lambda a:(not on(a),ids(a)!=current))
                sources=list(dict.fromkeys(ids(a) for a in pool))
                # A pick wins among the playing ones. Otherwise the one playing is shown. With nothing playing: the pick,
                # then the one shown last (a pause must not flip to another app), then Windows' current one.
                pick=next((a for a in pool if ids(a)==preferred),None) if preferred else None
                before=next((a for a in pool if ids(a)==last),None) if last else None
                if not pool:session=None
                elif pick is not None and (on(pick) or not on(pool[0])):session=pick
                elif on(pool[0]):session=pool[0]
                else:session=before or pool[0]
            elif session is not None and not worth(session):session=None
            elif session is not None:pool=[session]
        except Exception:
            manager=None
            if not action:raise
            session=None
        if action=='switch':
            # Show the chosen player and play it; whichever was playing pauses.
            target=next((a for a in pool if ids(a)==value),None)
            if target is None:raise RuntimeError('Player closed')
            if not on(target):
                # Play first: if the chosen player refuses, the music already playing keeps going.
                if not target.try_play_async().get():raise RuntimeError('Control unavailable')
                others={ids(a) for a in pool if ids(a)!=value and on(a)}
                for a in pool:
                    if ids(a) in others:
                        try:a.try_pause_async().get()
                        except Exception:pass
                switched=(value,time.monotonic(),others)
                pool.sort(key=lambda a:not on(a))
            preferred=value;session=target;action=None
        if session is not None:last=ids(session)
        if not session:
            if action in ('play','next','previous'):
                k={'play':179,'next':176,'previous':177}[action]
                u.keybd_event(k,0,0,0)
                u.keybd_event(k,0,2,0)
            return {}
        if action:
            op=session.try_change_playback_position_async(int(value*10000000)) if action=='seek' else getattr(session,'try_'+('toggle_play_pause' if action=='play' else 'skip_'+action)+'_async')()
            if not op.get():raise RuntimeError('Control unavailable')
            if action=='seek' and ids(session) in heads:heads[ids(session)].jump(value)
        p=session.try_get_media_properties_async().get()
        tl=session.get_timeline_properties()
        state=session.get_playback_info()
        key=(p.title,p.artist,session.source_app_user_model_id)
        if artkey!=key:artkey,artwork=key,None
        if artwork is None:  # players often publish the picture a moment after the title
            if p.thumbnail:
                try:
                    from winrt.windows.storage.streams import DataReader
                    stream=p.thumbnail.open_read_async().get()
                    if 0<stream.size<=8000000:
                        reader=DataReader(stream)
                        b=bytearray(reader.load_async(stream.size).get())
                        reader.read_bytes(b)
                        artwork=bytes(b)
                        reader.close()
                    stream.close()
                except Exception:pass
        shown=ids(session);players=[]
        row=list({ids(a):a for a in reversed(pool)}.values())[::-1]   # One per app, in order.
        if shown not in [ids(a) for a in row[:3]]:row=row[:2]+[session]   # The one shown is always in the row.
        for a in row[:3]:
            try:q=a.try_get_media_properties_async().get()
            except Exception:continue
            players.append(dict(id=ids(a),app=app_name(ids(a)),title=q.title or '',artist=q.artist or '',playing=on(a),shown=ids(a)==shown))
        end=tl.end_time.total_seconds();going=on(session)
        pos=heads.setdefault(shown,Playhead()).read(key,tl.position.total_seconds(),getattr(tl,'last_updated_time',None),going,end,getattr(state,'playback_rate',None) or 1.)
        return dict(title=p.title,artist=p.artist,art=artwork,playing=going,app=app_name(session.source_app_user_model_id),
                    pos=pos,duration=end,seek=state.controls.is_playback_position_enabled,players=players)
    def listen():
        from winrt.windows.ui.notifications.management import UserNotificationListener
        return UserNotificationListener.current
    def notifications():
        import winrt.windows.applicationmodel, winrt.windows.foundation.collections
        from winrt.windows.ui.notifications import NotificationKinds
        listener=listen()
        if int(listener.get_access_status())!=1:raise PermissionError()
        items=listener.get_notifications_async(NotificationKinds.TOAST).get()
        if items:
            n=max(items,key=lambda i:i.creation_time)
            binding=n.notification.visual.get_binding('ToastGeneric')
            if binding:
                lines=[t.text for t in binding.get_text_elements()]
                return (n.creation_time.timestamp(),n.app_info.display_info.display_name,'  '.join(lines),(lines or [''])[0],'  '.join(lines[1:]),n.app_info.app_user_model_id)
    def sensors():
        """Apps using the microphone and camera right now, from the same record Windows Settings shows."""
        import winreg as r
        root=r'Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\\'
        def active(path):
            try:key=r.OpenKey(r.HKEY_CURRENT_USER,path)
            except OSError:return ''
            with key:
                for j in range(r.QueryInfoKey(key)[0]):
                    name=r.EnumKey(key,j)
                    if name=='NonPackaged':
                        found=active(path+'\\NonPackaged')
                        if found:return found
                        continue
                    try:
                        with r.OpenKey(key,name) as app:
                            if r.QueryValueEx(app,'LastUsedTimeStart')[0] and r.QueryValueEx(app,'LastUsedTimeStop')[0]==0:
                                return name.split('#')[-1].removesuffix('.exe') if '#' in name else name.split('_')[0].split('.')[-1]
                    except OSError:continue
            return ''
        return active(root+'microphone'),active(root+'webcam')
    from PySide6.QtCore import QAbstractNativeEventFilter
    class Hotkey(QAbstractNativeEventFilter):
        """Ctrl+Alt and one key, from any app. The key is D unless another one is given."""
        def __init__(self,fn,key=0x44,id=0xD1F7):super().__init__();self.fn=fn;self.key=key;self.id=id;self.on=False
        def set(self,on):
            if on and not self.on:self.on=bool(u.RegisterHotKey(None,self.id,0x4003,self.key))
            elif self.on and not on:u.UnregisterHotKey(None,self.id);self.on=False
            return self.on
        def nativeEventFilter(self,kind,message):
            if self.on:
                msg=w.MSG.from_address(int(message))
                if msg.message==0x312 and msg.wParam==self.id:self.fn();return True,0
            return False,0
    def windows():
        """The first visible, titled, unowned window of each process."""
        wins={}
        @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
        def visit(hwnd,_):
            if u.IsWindowVisible(w.HWND(hwnd)) and u.GetWindowTextLengthW(w.HWND(hwnd)) and not u.GetWindow(w.HWND(hwnd),4):
                owner=w.DWORD();u.GetWindowThreadProcessId(w.HWND(hwnd),c.byref(owner));wins.setdefault(owner.value,hwnd)
            return True
        u.GetWindow.restype=w.HWND;u.EnumWindows(visit,0)
        return wins
    def show_app(name,app=''):
        """Bring the app behind a notification forward, or start it from its Start menu entry when none of its windows is open."""
        app=app or ''
        if len(app)>300 or any(ord(ch)<32 for ch in app):return False
        wins=windows();procs=[]
        for pid in wins:
            if pid==os.getpid():continue
            try:procs.append((pid,psutil.Process(pid).exe()))
            except psutil.Error:pass
        pid=owner_of(app,name,procs)
        if pid:
            h=w.HWND(wins[pid])
            if u.IsIconic(h):u.ShowWindow(h,9)
            if u.SetForegroundWindow(h):return True
        if not app:return False
        start('shell:AppsFolder\\'+app);return True
    def focus(pid,source=''):
        """Bring the window that owns this process to the front, walking up from the hook's parent."""
        wins=windows()
        chain=[]
        try:
            p=psutil.Process(pid) if pid else None
            while p and len(chain)<14:chain.append(p.pid);p=p.parent()
        except psutil.Error:pass
        want={'Claude Code':('claude.exe',),'Codex':('codex.exe','chatgpt.exe')}.get(source,())
        for q in wins:
            try:
                if psutil.Process(q).name().lower() in want:chain.append(q)
            except psutil.Error:pass
        for q in chain:
            if q in wins and q!=os.getpid():
                try:
                    if psutil.Process(q).name().lower()=='explorer.exe':continue
                except psutil.Error:continue
                h=w.HWND(wins[q])
                if u.IsIconic(h):u.ShowWindow(h,9)
                u.SetForegroundWindow(h);return True
        return False
    def overlay(window):pass
    def lift(window):window.raise_()
    def area(screen):return screen.availableGeometry()
    def misplaced(window):return window.geometry()!=window.area
    def dark_title(window):
        h=w.HWND(int(window.winId()));c.windll.dwmapi.DwmSetWindowAttribute(h,20,c.byref(c.c_int(1)),4)
        c.windll.dwmapi.DwmSetWindowAttribute(h,35,c.byref(c.c_int(0x0f0d0d)),4)
    def autostart(on=None):
        """Read, or change, the sign-in entry for this user."""
        if Path(__file__).with_name('store-managed').is_file():return None
        import winreg
        spot=r'Software\Microsoft\Windows\CurrentVersion\Run';here=Path(__file__).resolve().parent;exe=here.parent/'Drift.exe'
        line=f'"{exe}"' if exe.exists() else f'"{Path(sys.executable).with_name("pythonw.exe")}" -B "{here/"drift.py"}"'
        access=winreg.KEY_READ|(winreg.KEY_WRITE if on is not None else 0)
        try:
            opener=winreg.CreateKeyEx if on else winreg.OpenKey
            key=opener(winreg.HKEY_CURRENT_USER,spot,0,access)
        except FileNotFoundError:
            return False
        except PermissionError:
            return None
        with key:
            if on:winreg.SetValueEx(key,'Drift',0,winreg.REG_SZ,line)
            elif on is False:
                try:winreg.DeleteValue(key,'Drift')
                except FileNotFoundError:pass
            try:return winreg.QueryValueEx(key,'Drift')[0]==line
            except FileNotFoundError:return False
    def keypress():
        return [i for i in (0x1b,1) if u.GetAsyncKeyState(i)&32768]
    def holding():
        """Whether the main mouse button is down, also when no window of Drift was told that it went up."""
        from PySide6.QtGui import QGuiApplication
        if QGuiApplication.platformName()!='windows':return True
        return bool(u.GetAsyncKeyState(2 if u.GetSystemMetrics(23) else 1)&32768)   # The keys do not know that the buttons were swapped.
else:
    import Quartz as Q, AppKit
    other=None   # The program that was last in front, apart from Drift.
    def foreground(notice=False):
        before();app=AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
        name=app.localizedName().lower() if notice else ''
        idle=Q.CGEventSourceSecondsSinceLastEventType(Q.kCGEventSourceStateCombinedSessionState,Q.kCGAnyInputEventType)
        windows=Q.CGWindowListCopyWindowInfo(Q.kCGWindowListOptionOnScreenOnly|Q.kCGWindowListExcludeDesktopElements,0)
        for win in windows:
            if win['kCGWindowOwnerPID']==app.processIdentifier() and win['kCGWindowLayer']==0:
                b=win['kCGWindowBounds']
                x,y=b['X'],b['Y']
                return (x,y,x+b['Width'],y+b['Height']),name,True,idle,False
        return (0,0,0,0),name,False,idle,False
    def tops():
        """Upper edges of the open windows, front to back. Bounds only, so no screen permission is needed."""
        out=[];me=os.getpid()
        for win in Q.CGWindowListCopyWindowInfo(Q.kCGWindowListOptionOnScreenOnly|Q.kCGWindowListExcludeDesktopElements,0) or []:
            b=win['kCGWindowBounds']
            if win['kCGWindowLayer']==0 and win['kCGWindowOwnerPID']!=me and b['Width']>200 and b['Height']>120:
                out.append((b['X'],b['Y'],b['X']+b['Width'],b['Y']+b['Height']))
                if len(out)>=12:break
        return exposed_tops(out)[:8]
    def private_clip():
        items=AppKit.NSPasteboard.generalPasteboard().types()
        return any('concealed' in t or 'transient' in t or 'AutoGenerated' in t for t in items)
    def clip_source():
        app=AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
        return str(app.localizedName() or '') if app else ''
    def clip_seq():return AppKit.NSPasteboard.generalPasteboard().changeCount()
    def osa(code):
        return subprocess.check_output(['/usr/bin/osascript','-e',code],timeout=5,stderr=subprocess.DEVNULL,encoding='utf8').strip()
    def volume(delta):
        code='set v to output volume of (get volume settings)'+'\n'
        if delta=='mute':code+='set volume output muted (not (output muted of (get volume settings)))\n'
        elif delta:code+=f'set volume output volume (v + ({int(delta)})) without output muted\n'
        level,muted=osa(code+'set s to get volume settings\nreturn (output volume of s as string) & linefeed & (output muted of s as string)').splitlines()
        return int(level),muted=='true'
    def brightness(delta,index,to=None):
        ds=c.CDLL('/System/Library/PrivateFrameworks/DisplayServices.framework/DisplayServices')
        screen=AppKit.NSScreen.screens()[index]
        display=int(screen.deviceDescription()['NSScreenNumber'])
        v=c.c_float()
        if ds.DisplayServicesGetBrightness(display,c.byref(v)):raise RuntimeError()
        n=max(0,min(100,round(v.value*100)+delta if to is None else to))
        if ds.DisplayServicesSetBrightness(display,c.c_float(n/100)):raise RuntimeError()
        return n
    def volume_to(level):
        osa(f'set volume output volume {int(max(0,min(100,level)))} without output muted');return volume(0)
    def mute(on):
        osa('set volume output muted '+('true' if on else 'false'));return volume(0)
    def brightness_to(n,index):return brightness(0,index,n)
    def apps():
        """Name and path of the programs in the usual folders."""
        out={'Finder':'/System/Library/CoreServices/Finder.app'}
        for folder in ('/Applications','/System/Applications',str(Path.home()/'Applications')):
            for pattern in ('*.app','*/*.app'):
                for a in Path(folder).glob(pattern):
                    if not a.name.startswith('.') and '.app' not in a.parent.name:out.setdefault(a.stem,str(a))
        return sorted(out.items())
    def launch(id):subprocess.run(['open',id],check=True,timeout=20)
    def app_picture(id):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage
        shown=AppKit.NSWorkspace.sharedWorkspace().iconForFile_(os.path.realpath(id));shown.setSize_((64,64));rep=AppKit.NSBitmapImageRep.imageRepWithData_(shown.TIFFRepresentation())
        im=QImage.fromData(bytes(rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG,None)));return None if im.isNull() else im.scaled(128,128,Qt.KeepAspectRatio,Qt.SmoothTransformation)   # It comes with 1024 pixels.
    def before():
        """The program to give the keyboard back to. A click on the notch may have brought Drift to the front already."""
        global other
        app=AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
        if app and app.processIdentifier()!=os.getpid():other=app
        return other
    def give_back(app):
        if app and not app.isTerminated():app.activateWithOptions_(AppKit.NSApplicationActivateIgnoringOtherApps)
    def let_forward():pass
    def power_settings():subprocess.Popen(['open','x-apple.systempreferences:com.apple.preference.battery'])
    from mac_media import now_playing,remote_command,seconds
    script_players={'com.spotify.client':('Spotify',1000),'com.apple.Music':('Music',1)}
    def player_command(player,action,value=0):
        if player.get('bundle'):
            return remote_command(player['bundle'],action,value)
        # Only the two fixed names in script_players ever go into AppleScript.
        command={'play':'playpause','resume':'play','pause':'pause','next':'next track','previous':'previous track',
                 'seek':f'set player position to {seconds(value)}'}[action]
        osa('tell application "'+player['source']+'" to '+command)
    covered=None,None
    def music_cover(song):
        """The cover inside a song of Apple Music, without a network lookup. Asked once for each song."""
        global covered
        if covered[0]==song:return covered[1]
        try:data=re.search('«data .{4}([0-9A-F]+)»',osa('tell application "Music" to get raw data of artwork 1 of current track'))
        except (ValueError,OSError,subprocess.SubprocessError):data=None   # No cover, not allowed, or macOS still waits for an answer.
        covered=song,bytes.fromhex(data[1]) if data else None
        return covered[1]
    def media(action=None,value=0):
        global sources,preferred,last
        running={a.bundleIdentifier() for a in AppKit.NSWorkspace.sharedWorkspace().runningApplications()}
        system=now_playing(bool(action))
        found=[]
        if system:
            # Keep Music and Spotify's source IDs stable if the system player changes.
            if system['bundle'] in script_players:
                system['source']=script_players[system['bundle']][0]
            found.append(system)
        for bid,(name,factor) in script_players.items():
            if bid not in running or system and system['bundle']==bid:continue
            try:
                lines=osa(f'''tell application "{name}"
if player state is stopped then return ""
set t to current track
return (player state as string) & linefeed & (player position as string) & linefeed & (duration of t as string) & linefeed & name of t & linefeed & artist of t
end tell''').splitlines()
                if len(lines)<4:continue
                duration=seconds(lines[2])/factor
                found.append(dict(title=lines[3],artist=lines[4] if len(lines)>4 else name,playing=lines[0]=='playing',
                                  pos=seconds(lines[1]),duration=duration,seek=bool(duration),source=name,app=name))
            except (ValueError,subprocess.SubprocessError):continue
        # A pick wins among the playing ones or when none plays. A pause keeps the last player.
        found.sort(key=lambda d:not d['playing'])
        sources=[d['source'] for d in found]
        players={d['source']:d for d in found}
        pick=players.get(preferred)
        if action=='switch':
            result=players.get(value)
            if not result:raise RuntimeError('Player closed')
            if not result['playing']:
                # The system's player takes commands only until another one starts, so it pauses first.
                first=next((d for d in found if d['playing'] and d.get('bundle')),None)
                if first:player_command(first,'pause');first['playing']=False
                try:player_command(result,'resume')
                except (RuntimeError,OSError,subprocess.SubprocessError):
                    if first:player_command(first,'resume')
                    raise
                result['playing']=True
                for d in found:
                    if d is result or not d['playing']:continue
                    try:player_command(d,'pause')
                    except (RuntimeError,subprocess.SubprocessError):continue
                    d['playing']=False
                found.sort(key=lambda d:not d['playing'])
            preferred=value
        else:
            if not found:
                if action:raise RuntimeError('Player closed')
                return {}
            if pick and (pick['playing'] or not found[0]['playing']):result=pick
            elif found[0]['playing']:result=found[0]
            else:result=players.get(last,found[0])
            # A control was pressed on the player shown at the last poll.
            # If another app took over, refresh the display and leave it alone.
            if action and (not last or last==result['source']):
                player_command(result,action,value)
                if action in ('pause','resume'):result['playing']=action=='resume'
                elif action=='seek':result['pos']=seconds(value)
        last=result['source']
        result['players']=[dict(id=d['source'],app=d['app'],title=d['title'],artist=d['artist'],playing=d['playing'],shown=d is result) for d in found]
        if result['source']=='Music' and not result.get('art') and (art:=music_cover((result['title'],result['artist']))):result['art']=art
        return result
    def sensors():return '',''
    Hotkey=None
    def overlay(window):
        """Keep a window of the notch in sight in every app and on every Space. Call it before setGeometry.

        macOS hides tool windows while another app is active, which for Drift is nearly always. Creating the window
        here also matters: Qt makes a new one 20 points smaller than asked when it would fill the screen."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication
        window.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
        if QGuiApplication.platformName()!='cocoa':return
        import objc
        frame=objc.objc_object(c_void_p=int(window.winId())).window()
        if not frame:return
        # Above the menu bar, below the menus that open from it.
        frame.setLevel_(AppKit.NSStatusWindowLevel)
        frame.setCollectionBehavior_(AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces|AppKit.NSWindowCollectionBehaviorStationary|
            AppKit.NSWindowCollectionBehaviorIgnoresCycle|AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary)
    cameras={}
    def camera(screen):
        """How far the camera housing of a MacBook reaches into this display, 0 on displays without one."""
        g=screen.geometry();spot=(g.x(),g.y(),g.width(),g.height())
        if spot not in cameras:
            screens=AppKit.NSScreen.screens();high=screens[0].frame().size.height if screens else 0
            for a in screens:
                f=a.frame()
                # AppKit counts upwards from the bottom of the first display.
                if spot==tuple(map(round,(f.origin.x,high-f.origin.y-f.size.height,f.size.width,f.size.height))):
                    cameras[spot]=math.ceil(a.safeAreaInsets().top) if hasattr(a,'safeAreaInsets') else 0
        return cameras.get(spot,0)
    def lift(window):
        """Put a window of the notch above the others. Qt's raise_ would also take the keyboard from the app in use."""
        from PySide6.QtGui import QGuiApplication
        if QGuiApplication.platformName()!='cocoa':return window.raise_()
        import objc
        frame=objc.objc_object(c_void_p=int(window.winId())).window()
        if frame:frame.orderFrontRegardless()
    def area(screen):
        """Over the menu bar, but not over the Dock."""
        return top_area(screen.availableGeometry(),screen.geometry(),camera(screen))
    def misplaced(window):
        # macOS may adjust a window by itself. Building it again for that would never end.
        return False
    def dark_title(window):pass
    def autostart(on=None):return None
    def focus(pid,source=''):
        names={'Claude Code':'com.anthropic.claudefordesktop','Codex':'com.openai.codex'}
        chain=[]
        try:
            p=psutil.Process(pid) if pid else None
            while p and len(chain)<14:chain.append(p.pid);p=p.parent()
        except psutil.Error:pass
        for a in AppKit.NSWorkspace.sharedWorkspace().runningApplications():
            if a.processIdentifier() in chain or a.bundleIdentifier()==names.get(source):
                a.activateWithOptions_(2);return True
        return False
    def show_app(name,app=''):
        """Bring the app behind a notification forward, or open it."""
        space=AppKit.NSWorkspace.sharedWorkspace()
        for a in space.runningApplications():
            if name and a.localizedName()==name:a.activateWithOptions_(2);return True
        return bool(name) and bool(space.launchApplication_(name))
    def keypress():
        return ([27] if Q.CGEventSourceKeyState(0,53) else [])+([1] if Q.CGEventSourceButtonState(0,0) else [])
    def holding():
        from PySide6.QtGui import QGuiApplication
        return QGuiApplication.platformName()!='cocoa' or bool(Q.CGEventSourceButtonState(0,0))
    def notifications():
        import ApplicationServices as AX
        if not AX.AXIsProcessTrusted():raise PermissionError()
        processes=AppKit.NSRunningApplication.runningApplicationsWithBundleIdentifier_('com.apple.notificationcenterui')
        if not processes:return
        def attr(el,k):return AX.AXUIElementCopyAttributeValue(el,k,None)[1]
        def strings(el,depth=0):
            if depth>12:return
            if attr(el,'AXRole')=='AXStaticText':
                t=attr(el,'AXValue')
                if t:yield str(t)
            for child in attr(el,'AXChildren') or []:yield from strings(child,depth+1)
        app=AX.AXUIElementCreateApplication(processes[0].processIdentifier())
        for window in attr(app,'AXWindows') or []:
            content=list(strings(window))
            if content:return (hash(tuple(content)),content[0],'  '.join(content[1:]),content[1] if len(content)>1 else '','  '.join(content[2:]))

sources=[]
preferred=''
last=''          # The player shown last, so a pause does not flip to another app.
switched=None    # (player, when, the ones paused for it) right after a switch
