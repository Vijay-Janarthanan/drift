"""Music on a real Mac: two small players of our own, read and controlled by Drift, first its code and then the notch.

    python build/mac_music_test.py        Needs a Mac with a screen and swiftc. A quiet tone plays for about a minute."""
import sys,os,json,math,plistlib,resource,struct,subprocess,tempfile,time,wave
from pathlib import Path
here=Path(__file__).resolve().parent;sys.path.insert(0,str(here.parent/'app'))
if sys.platform!='darwin':raise SystemExit('This test needs a Mac')
import mac_media,native
bad=[]
def check(text,ok,more=''):print('ok  ' if ok else 'FAIL',text,'' if ok else more,flush=True);bad.append(text) if not ok else None
def run(*a,t=20):
    try:r=subprocess.run(a,capture_output=True,text=True,timeout=t);return (r.stdout+r.stderr).strip()
    except subprocess.TimeoutExpired:return 'no answer in time'
version=run('sw_vers','-productVersion');print('macOS',version,run('uname','-m'),flush=True)
d=Path(tempfile.mkdtemp());tone=d/'tone.wav'
with wave.open(str(tone),'wb') as w:w.setparams((1,2,22050,0,'NONE',''));w.writeframes(b''.join(struct.pack('<h',int(3000*math.sin(n*.06))) for n in range(44100)))
built=run('swiftc','-O',str(here/'mac_player.swift'),'-o',str(d/'player'),t=200)
if not (d/'player').exists():raise SystemExit('The test player could not be built\n'+built)
pause=time.sleep
class Player:
    """An app that plays the tone and writes down every command it gets."""
    def __init__(self,name,bundle,title):
        self.name,self.bundle=name,bundle;a=d/f'{name}.app/Contents';(a/'MacOS').mkdir(parents=True)
        (a/'MacOS/player').write_bytes((d/'player').read_bytes());(a/'MacOS/player').chmod(0o755)
        (a/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier=bundle,CFBundleName=name,CFBundleDisplayName=name,CFBundleExecutable='player',CFBundlePackageType='APPL',LSMinimumSystemVersion='12.0')))
        run('codesign','-s','-','-f',str(a.parent));self.log=d/f'{name}.log';self.log.write_text('');run('open',str(a.parent),'--args',str(self.log),str(tone),title)
        self.heard('started',0);time.sleep(2)
    def heard(self,what,since):
        for _ in range(40):
            if what in self.log.read_text()[since:]:return True
            pause(.1)   # Drift goes on meanwhile.
        return False
    def mark(self):return len(self.log.read_text())
    def close(self):run('pkill','-f',self.name+'.app')
def until(good,seconds=8):
    end=time.time()+seconds
    while not good() and time.time()<end:pause(.1)
    return good()
check('nothing plays before the first player starts',not mac_media.now_playing(),mac_media.now_playing())   # Drift mostly starts before the music.
kite=Player('Kite Player','test.drift.kite','River');reed=None
try:
    song=mac_media.now_playing(True) or {};print('     Drift reads',{k:v for k,v in song.items() if k!='art'},'cover',len(song.get('art') or b''),flush=True)
    check('the song of another player is read',(song.get('title'),song.get('artist'),song.get('bundle'),song.get('app'))==('River','Band','test.drift.kite','Kite Player'),song)
    check('it plays, with its length, and can seek',(song.get('playing'),song.get('duration'),song.get('seek'))==(True,120.,True),song)
    a=(mac_media.now_playing() or {}).get('pos',0);time.sleep(3);b=(mac_media.now_playing() or {}).get('pos',0);check('the clock goes on',2.5<b-a<3.8,(a,b))
    used=lambda:sum(sum(resource.getrusage(w)[:2]) for w in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN))
    busy,began=used(),time.perf_counter()
    for _ in range(15):mac_media.now_playing()
    print(f'     one reading: {(time.perf_counter()-began)/15*1000:.0f} ms, {(used()-busy)/15*1000:.0f} ms of processor time. A sound now:',mac_media.sounding(),flush=True)
    for action,value,word in (('pause',0,'pause'),('resume',0,'play'),('next',0,'next'),('previous',0,'previous'),('seek',60.,'seek 60')):
        n=kite.mark();mac_media.now_playing(True);mac_media.remote_command(kite.bundle,action,value);check(f'{action} reaches the player',kite.heard(word,n),kite.log.read_text()[n:])
    # The notch itself.
    from drift import *
    from PySide6.QtCore import QEventLoop
    def pause(seconds):q=QEventLoop();QTimer.singleShot(int(seconds*1000),q.quit);q.exec()
    app=QApplication([]);app.setApplicationName('Drift');app.setQuitOnLastWindowClosed(False)
    spot=d/'preferences.json';spot.write_text(json.dumps(dict(look=2,claude=False,updates='Off',themeSync=False,askedStart=True,season='Off',character='moko',fullscreen=False,react=False,covers=False,hover=False)))
    h=Hub(app,spot);check('the notch finds the song by itself',until(lambda:h.track.get('title')=='River',12),h.track)
    i=h.windows[next(iter(h.windows))];i.showpanel('Media');i.leaveAt=0;pause(1.2);shots=Path('shots');shots.mkdir(exist_ok=True);i.grab().save(str(shots/'music-playing.png'))
    check('one player gives no row of players',len(h.track.get('players') or [])==1,h.track.get('players'))
    n=kite.mark();h.studio.media('play');check('Pause in the notch pauses it',kite.heard('pause',n),kite.log.read_text()[n:])
    pause(4);check('and it stays paused',h.track.get('playing') is False and 'play' not in kite.log.read_text()[n:].replace('previous','').split(),(h.track.get('playing'),kite.log.read_text()[n:]))
    held=h.studio.song()['pos'];pause(2.5);check('the clock stands still',abs(h.studio.song()['pos']-held)<.1,(held,h.studio.song()['pos']));i.grab().save(str(shots/'music-paused.png'))
    n=kite.mark();h.studio.media('play');check('Play in the notch goes on',kite.heard('play',n) and until(lambda:h.track.get('playing') is True),h.track.get('playing'))
    h.next['media']=time.time()+60;pause(1);reed=Player('Reed Player','test.drift.reed','Sky');n,k=kite.mark(),reed.mark();h.studio.media('next');pause(2)
    check('a press meant for the first player does not reach the second','next' not in reed.log.read_text()[k:],reed.log.read_text()[k:])
    h.next['media']=0;check('the notch follows to the second player',until(lambda:h.track.get('title')=='Sky'),h.track.get('title'))
    n,k=kite.mark(),reed.mark();h.studio.media('play');check('Pause reaches the second player',reed.heard('pause',k),reed.log.read_text()[k:])
    h.studio.media('seek',90.);check('and so does seeking',reed.heard('seek 90',k),reed.log.read_text()[k:]);check('the first player hears nothing of it',kite.mark()==n,kite.log.read_text()[n:])
    pause(1);h.studio.media('play');check('and it plays again',reed.heard('play',k),reed.log.read_text()[k:]);reed.close();check('the notch goes back to the first player',until(lambda:h.track.get('title')=='River',16),h.track.get('title'))
    n=kite.mark();h.studio.media('play');check('and its buttons work again',until(lambda:kite.mark()>n),kite.log.read_text()[n:])
    kite.close();check('closed players leave the notch',until(lambda:h.track.get('title') not in ('River','Sky'),16),h.track)
    h.cleanup()
finally:
    kite.close()
    if reed:reed.close()
print('FAILED' if bad else 'Music works on this Mac',flush=True);os._exit(bool(bad))
