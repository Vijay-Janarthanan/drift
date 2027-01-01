"""The quick switches over the tools: Wi-Fi, Bluetooth, dark mode and the microphone. Nothing of this computer is switched here."""
import os,sys,json,tempfile,time;from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen';sys.path[:0]=['app']
import native,bridge;native.foreground=lambda notice=False:((0,0,0,0),'',False,0,False);native.keypress=lambda:[];native.media=lambda *a:{};native.sensors=lambda:('','');native.volume=lambda d:(42,False);bridge.gear=lambda:list(gear)
gear=[];import mixer;mixer.read=lambda:[];mixer.put=lambda *a,**k:True
import switches
real=dict(read=switches.read,put=switches.put,mic=switches.mic,mute_mic=switches.mute_mic)
pc=dict(wifi=True,bluetooth=True,dark=False);mic=[True];done=[];fail={};slow=[0]
def put(k,on):
    time.sleep(slow[0]);done.append((k,on))
    if k in fail:raise fail[k]
    pc[k]=on
def mute_mic(off):done.append(('mic',not off));mic[0]=not off
switches.read=lambda:dict(pc);switches.put=put;switches.mic=lambda:mic[0];switches.mute_mic=mute_mic
from drift import *
import island,panels,command
from PySide6.QtTest import QTest
bad=[]
def check(text,ok,more=''):print('ok  ' if ok else 'FAIL',text,(ascii(more) if not ok else ''),flush=True);bad.append(text) if not ok else None
app=QApplication([]);app.setQuitOnLastWindowClosed(False);room=tempfile.TemporaryDirectory();spot=Path(room.name)/'c.json'
spot.write_text(json.dumps(dict(season='Off',character='None',pet=False,hover=False,updates='Off',themeSync=False,claude=False,media=False,sensors=False,hotkey=False,downloads=False,askedStart=True,clipboard=False,motion=False,delay=9000000)))
h=Hub(app,spot);QTest.qWait(300);i=next(iter(h.windows.values()));s=h.handy.switches;cards=[];card=island.Island.card;island.Island.card=lambda self,title,sub='',*a,**k:(cards.append((title,sub)),card(self,title,sub,*a,**k))[1]
def keys():i.repaint();return [k for _,k in i.items]
def until(fn,secs=4):
    end=time.time()+secs
    while not fn() and time.time()<end:QTest.qWait(25)
    return bool(fn())
def tools():i.showpanel('Tools');i.leaveAt=0;h.next['switches']=h.next['mic']=0;until(lambda:s.on.get('mic') is not None);QTest.qWait(150)
def press(k):i.activate('switch:'+k);i.leaveAt=0
# What is there.
tools();mine=[k for k in keys() if k.startswith('switch:')];check('the four switches are over the tools',mine==['switch:wifi','switch:bluetooth','switch:dark','switch:mic'],mine)
tall=panels.size(h,'Tools')[1];spots={k:r for r,k in i.items};check('everything has its place',max(r.bottom() for r in spots.values())<=tall and spots['Command'].bottom()<spots['switch:wifi'].top() and spots['switch:wifi'].bottom()<spots['Weather'].top(),(tall,{k:(r.top(),r.bottom()) for k,r in spots.items() if k in ('Command','switch:wifi','Weather','Displays')}))
check('all tools are still there',{'Weather','Calendar','System','Battery','Keep awake','Copy text','Phone','Prompter','Live video','Inbox','Alerts','AI usage','Companion','Volume','Devices','Displays'}<=set(spots))
check('they know how things stand',s.on==dict(wifi=True,bluetooth=True,dark=False,mic=True),s.on)
# Switching.
press('dark');check('a press shows at once',s.on['dark'] is True);check('and reaches the computer',until(lambda:('dark',True) in done) and pc['dark']);press('dark');check('and back',until(lambda:pc['dark'] is False) and s.on['dark'] is False,done)
press('wifi');check('Wi-Fi goes off',until(lambda:pc['wifi'] is False),done);press('wifi');check('and on',until(lambda:pc['wifi'] is True),done)
press('mic');check('the microphone goes silent',until(lambda:mic[0] is False),done);press('mic');until(lambda:mic[0]);check('only on a press',mic[0] and i.panel=='Tools')
done.clear();slow[0]=.25
for _ in range(5):press('wifi');QTest.qWait(10)
QTest.qWait(900);slow[0]=0;check('many quick presses end where the last one said',pc['wifi'] is s.on['wifi'] is False and len(done)<5,(pc,s.on,done));press('wifi');until(lambda:pc['wifi'])
slow[0]=.4;press('dark');h.next['switches']=0;QTest.qWait(60);s.got(dict(pc,dark=False));check('an older answer does not turn it back meanwhile',s.on['dark'] is True);QTest.qWait(700);slow[0]=0;press('dark');until(lambda:not pc['dark'])
# What can go wrong.
fail['wifi']=OSError('Windows error 0x80070005');cards.clear();press('wifi');check('a refusal is told, and the switch goes back',until(lambda:cards and s.on['wifi'] is True),(cards,s.on));check('in plain words',cards and 'Wi-Fi' in cards[0][0] and '0x' not in ''.join(cards[0]),cards);fail.clear()
fail['dark']=bridge.Missing('Allow Drift under Privacy and Security, Automation.');cards.clear();tools();press('dark');check('with what helps, when that is known',until(lambda:cards) and 'Automation' in cards[0][1],cards);fail.clear()
gear[:]=[dict(name='MX Master 3S',level=60,kind='Mouse')];done.clear();cards.clear();tools();asked=[];h.studio.popup=lambda title,rows:asked.append((title,rows));press('bluetooth');QTest.qWait(300);check('Bluetooth does not go off under a mouse that needs it',not done and pc['bluetooth'] and s.on['bluetooth'] is True,done);check('it asks first and says why',len(asked)==1 and 'MX Master 3S' in asked[0][1][0][0] and asked[0][1][1][1] is None,asked)
asked[0][1][0][1]();check('a yes does it',until(lambda:pc['bluetooth'] is False),done);press('bluetooth');check('on needs no question',until(lambda:pc['bluetooth'] is True),done);gear[:]=[dict(name='Buds',level=60,kind='Music')];press('bluetooth');check('headphones are no reason to ask',until(lambda:pc['bluetooth'] is False) and len(asked)==1,done);press('bluetooth');until(lambda:pc['bluetooth']);gear.clear()
# Computers without the parts.
pc.update(wifi=None,bluetooth=None);h.next['switches']=0;tools();until(lambda:'switch:wifi' not in keys());mine=[k for k in keys() if k.startswith('switch:')];check('a computer without Wi-Fi and Bluetooth has no switch for them',mine==['switch:dark','switch:mic'],mine);a,b=[next(r for r,k in i.items if k==m) for m in mine];check('the others share the room',abs(a.width()-b.width())<1 and a.width()>200 and b.right()>470,(a,b))
done.clear();cards.clear();s.ask('wifi',False);check('asked for anyway, it says so',not done and cards and 'no Wi-Fi' in ''.join(cards[0]),cards)
before=dict(s.on);s.on.clear();i.showpanel('');i.showpanel('Tools');i.leaveAt=0;check('before anything is known the page is as it was',not [k for k in keys() if k.startswith('switch:')] and panels.size(h,'Tools')[1]<tall);s.on.update(before);pc.update(wifi=True,bluetooth=True)
# Nothing runs for nobody.
until(lambda:s.known);QTest.qWait(150);i.showpanel('');n=[0];switches.read=lambda:(n.__setitem__(0,n[0]+1),dict(pc))[1];h.next['switches']=0;QTest.qWait(1300);check('nothing is asked while the page is closed',n[0]==0,n)
# With words.
find=lambda t:[a.do for a in command.read(t,(),None,h.o)]
for t,k,on in (('wifi off','wifi',False),('turn off wi-fi','wifi',False),('turn the wifi on','wifi',True),('Bluetooth on','bluetooth',True),('switch bluetooth off','bluetooth',False),('dark mode','dark',True),('dark mode off','dark',False),('light mode','dark',False),('turn on dark mode','dark',True),('mute mic','mic',False),('mute my microphone','mic',False),('unmute the mic','mic',True),('mic off','mic',False)):
    got=find(t);check(f'"{t}"',got and got[0]==('switch',k,on),got)
check('the word alone offers both',{('switch','wifi',True),('switch','wifi',False)}<=set(find('wifi')),find('wifi'));check('plain mute is still the sound',find('mute')[0]==('mute',True),find('mute'));check('a task about Wi-Fi stays a task',find('call the wifi company tomorrow')[0][0]=='task',find('call the wifi company tomorrow'))
check('"switch to dark mode" is understood like "switch to light mode"',find('switch to dark mode')[:1]==[('switch','dark',True)] and find('switch to light mode')[:1]==[('switch','dark',False)],find('switch to dark mode'))
find2=lambda t,**on:[a.do for a in command.read(t,(),None,h.o,on=on)]
check('"bluetooth" and Enter shows the devices, it does not cut them off',find2('bluetooth',bluetooth=True)[0]==('page','Devices') and ('switch','bluetooth',False) in find2('bluetooth',bluetooth=True),find2('bluetooth',bluetooth=True))
check('the word alone offers what would change something',[a for a in find2('wifi',wifi=False) if a[0]=='switch']==[('switch','wifi',True)] and [a for a in find2('wifi',wifi=True) if a[0]=='switch']==[('switch','wifi',False)],find2('wifi',wifi=False))
import command_box;seen=[];was=command.read;command.read=lambda *a,**k:(seen.append(k.get('on')),was(*a,**k))[1];h.box.open(i);QTest.qWait(200);h.box.fill('wifi');QTest.qWait(100);h.box.close();command.read=was;check('the box knows how the switches stand',any(a and a.get('dark') is not None for a in seen),seen)
# A mouse whose name says nothing.
check('what steers the computer is known by what it does',[bridge.steers(a) for a in ('BTHENUM\\{00001124-0000-1000-8000-00805F9B34FB}_VID&0002046D\\7&1','BTHLEDEVICE\\{00001812-0000-1000-8000-00805f9b34fb}_DEV_VID&02\\9','BTHENUM\\{0000110B-0000-1000-8000-00805F9B34FB}_VID&1\\7','BTHENUM\\DEV_0011\\1')]==[True,True,False,False])
gear[:]=[dict(name='Logi M650',level=None,kind='Devices',input=True)];asked.clear();done.clear();tools();press('bluetooth');QTest.qWait(200);check('so it asks for that one too',len(asked)==1 and 'Logi M650' in asked[0][1][0][0] and not done,(asked,done));gear.clear()
# A reading that came too early.
s.on['wifi']=None;n[0]=0;i.showpanel('');QTest.qWait(100);s.ask('wifi',False);h.next['switches']=0;check('a part that was missing is looked for again',until(lambda:n[0]>0 and s.on['wifi'] is not None),(n,s.on))
if WIN:
    # The real orders, with made-up parts. Nothing of this computer is reached.
    theme=[True,False];painted=[];switches.light=lambda:tuple(theme);switches.paint=lambda apps,bar:(painted.append((apps,bar)),theme.__setitem__(slice(None),[apps,bar]))
    dark=lambda on:real['put']('dark',on)
    dark(False);check('light mode while it is light changes nothing, not even the taskbar',painted==[] and theme==[True,False],(painted,theme))
    dark(True);dark(False);check('a dark taskbar under light apps comes back',theme==[True,False],theme);theme[:]=[False,True];dark(False);dark(True);check('a light taskbar under dark apps too',theme==[False,True],theme)
    theme[:]=[True,True];switches.radios=lambda:(None,[]);real['read']();theme[:]=[False,False];dark(False);check('what somebody chose in Windows since then counts',theme==[True,True],theme)
    class Ear:
        def __init__(self,muted=False):self.m=muted
        def GetMute(self):return self.m
        def SetMute(self,on,_):self.m=bool(on)
    ears=dict(desk=Ear(),headset=Ear(),closed=Ear(True));switches.mics=lambda:ears;switches.usual=lambda:['desk'];switches.ours.clear();state=lambda:{k:a.m for k,a in ears.items()}
    real['mute_mic'](True);check('muted means every microphone, not only the usual one',all(a.m for a in ears.values()) and real['mic']() is False,state());real['mute_mic'](False);check('and only what Drift closed opens again',state()==dict(desk=False,headset=False,closed=True),state())
    ears['desk'].m=ears['headset'].m=True;real['mute_mic'](False);check('closed by somebody else, the usual one opens',state()==dict(desk=False,headset=True,closed=True),state())
    class Off:
        def get(self,n,*a,**k):return 3
    switches.radios=lambda:(Off(),[('wifi',Off())])
    try:real['put']('wifi',True);said=''
    except bridge.Missing as ex:said=str(ex)
    check('a radio that is off by a key says so, and does not blame the privacy settings','key' in said and 'Privacy' not in said,said)
# The real reader, looking only.
import importlib;importlib.reload(switches);real=dict(read=switches.read,mic=switches.mic)
on=real['read']();check(f'this computer answers ({on})',set(on)=={'wifi','bluetooth','dark'} and all(v in (True,False,None) for v in on.values()) and on['dark'] is not None)
def rest():
    worker_init() if WIN else None;return real['mic']()
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(1) as pool:m=pool.submit(rest).result(20)
check(f'and for the microphone ({m})',m in (True,False,None))
h.cleanup();print(f'{len(bad)} failed' if bad else 'All switch checks passed');vanish(bool(bad))
