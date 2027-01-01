"""Lyrics: reading them, following the song, the question inside the notch and the lyrics in their own notch. No network, no real player."""
import os,sys,time;from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path[:0]=['app','build']
from film import Film,Clock,finish,app
import lyrics,studio,native,datetime
from playhead import Playhead
from PySide6.QtCore import QPointF,QEvent,Qt,QPoint,QRect
from PySide6.QtGui import QMouseEvent
bad=[]
def check(text,ok,more=''):print('ok  ' if ok else 'FAIL',text,more if not ok else '',flush=True);bad.append(text) if not ok else None

# Reading. A long pause stays in as an empty line, a short one and the end mark do not.
raw='[ar: A singer]\n[00:12.50] First line\n[00:15.00]\n[00:16.00] Second line\n[00:20.0] <00:20.10> Third <00:20.90> line\n[00:24.00]\n[00:31.00][01:10.00] Chorus\n[01:14.00]'
rows=lyrics.parse(raw)
check('timed lines are read in order',rows==[(0.,''),(12.5,'First line'),(16.,'Second line'),(20.,'Third line'),(24.,''),(31.,'Chorus'),(70.,'Chorus')],rows)
check('nothing to read gives no lines',lyrics.parse('')==[] and lyrics.parse('Plain words\nwithout times')==[])
check('the line being sung is found',[lyrics.spot(rows,t) for t in (0,12.4,12.5,19.9,500)]==[0,0,1,2,6])
check('a line fills while it is sung',lyrics.sung(rows,1,12.5,200)==0 and 0<lyrics.sung(rows,1,13.3,200)<1 and lyrics.sung(rows,1,15.9,200)==1)

# Asking the site. What it knows: title, artist, length and perhaps the album, and what it is told to answer first.
from urllib.error import HTTPError
def library(*known,broken=()):
    """A stand-in for the site. broken: the paths that fail this time."""
    asked=[];row=lambda t,a,d:dict(trackName=t,artistName=a,duration=d,syncedLyrics=f'[00:01.00] {t} by {a}, {d}')
    def lookup(host,path,ask):
        asked.append((path,ask))
        if path in broken:raise OSError('no answer')
        if path=='/api/get':
            # Like the real one: it refuses a question without a title or an artist, or with a length outside of 1 to 3600 seconds.
            if not ask['track_name'] or not ask['artist_name'] or not 1<=ask['duration']<=3600:raise HTTPError(host+path,400,'Bad Request',None,None)
            for t,a,d,*_ in known:
                if (t,a)==(ask['track_name'],ask['artist_name']) and abs(d-ask['duration'])<=2:return row(t,a,d)
            raise HTTPError(host+path,404,'Not Found',None,None)
        return [row(t,a,d) for t,a,d,*album in known if set(studio.words(ask['track_name']))<=set(studio.words(t)) and ask.get('artist_name','').casefold() in a.casefold()
            and ask.get('album_name','').casefold() in ''.join(album).casefold()]
    lookup.asked=asked;return lookup
def find(title,artist,length,*known,site=None,**k):
    """The words found, or the name of the error."""
    global seen
    keep,studio.lookup=studio.lookup,site or library(*known,**k);seen=getattr(studio.lookup,'asked',[])
    try:return ' / '.join(r[1] for r in studio.lyrics(dict(title=title,artist=artist,duration=length)) if r[1])
    except Exception as e:return type(e).__name__
    finally:studio.lookup=keep
closer=('Closer','The Pair',245);got=find('Closer (feat. A Friend)','The Pair',245.4,closer);check('another spelling is found by its length',got=='Closer by The Pair, 245',got)
got=find('Closer','The Pair',212,closer);check('a version of another length would run out of step',got=='',got)
path=('Kurukku Paathaiyile','The Composer',303);got=find('Kurukku Paathaiyile','The Singer',303.2,path);check('a player that names the singer, a site that names the composer',got=='Kurukku Paathaiyile by The Composer, 303',got)
got=find('Kurukku Paathaiyile','The Singer',310,path);check('but only with the same length',got=='',got)
got=find('Faded','Someone Else',212,('Faded','A Walker',212));check('a short title alone is not enough, many songs have it',got=='',got)
got=find('Kurukku Paathaiyile','The Singer',303,('Kurukku Paathaiyile Remix Night','The Composer',303));check('nor is a title that only contains it',got=='',got)
got=find('The Pair - Closer (Lyric) ft. A Friend','PairVEVO',245,closer);check('a video that has the artist in its title',got=='Closer by The Pair, 245',got)
got=find('Closer','The Pair',245,broken=('/api/get',));check('nothing found while the site fails is a failure, so it is asked again',got=='OSError',got)
got=find('Closer','The Pair',245,closer,broken=('/api/get',));check('found the other way is found',got=='Closer by The Pair, 245',got)
# Songs from films. Players name the composer, every singer and the poet, the site names two of them, and the title may be very short.
crew='The Composer, First Singer, Second Singer & A. Poet';tik=('Tik Tik','Second Singer, Ranjan',283,'Night Bus')
got=find('Tik Tik (From "Night Bus")',crew,283.4,tik);check('a short film song with a list of names is found',got=='Tik Tik by Second Singer, Ranjan, 283',got)
got=find('Tik Tik',crew,283.4,tik);check('by one of its singers alone, when the title does not name the film',got=='Tik Tik by Second Singer, Ranjan, 283',got)
got=find('Tik Tik (From "Night Bus")','Somebody Else',283,tik);check('by its film alone, when the site names other people',got=='Tik Tik by Second Singer, Ranjan, 283',got)
got=find('Tik Tik - From “Night Bus”','Somebody Else',283,tik);check('the film may also stand behind a dash',got=='Tik Tik by Second Singer, Ranjan, 283',got)
got=find('Tik Tik','Second Singer, Ranjan',283,('Tik Tik - From "Night Bus"','Ranjan',283));check('on the site as well',got=='Tik Tik - From "Night Bus" by Ranjan, 283',got)
got=find('Tik Tik (From "Night Bus")',crew,283,('Tik Tik','Another Singer',283,'Day Train'));check('the same title from another film is another song',got=='',got)
got=find('Tik Tik (From "Night Bus")',crew,290,tik);check('and another length is another version',got=='',got)
got=find('Tik Tik',crew,283,('Tik Tik Remix Night','First Singer',283));check('one singer alone is not enough for a title that only contains it',got=='',got)
got=find('One Two','Simon, The Maker',200,('One Two','Simon, The Maker',200),broken=('/api/get',));check('a comma may belong to the name',got=='One Two by Simon, The Maker, 200',got)
got=find('Tik Tik (From "Night Bus")','One Name, Two Name, Three Name, Four Name, Five Name & Six Name',283);check('a song nobody knows costs a few questions, not one for every name',got=='' and len(seen)<=6,(got,len(seen)))
got=find('Back','AC/DC',200,('Back','ACTOR',200));check('scraps of a name are no singers',got=='',got)
# What the site refuses is no connection that failed: asking the same again would be refused again.
got=find('Closer','The Pair',0,closer);check('without a length nothing is sent',got=='' and not seen,(got,seen))
got=find('Closer','The Pair',None,closer);check('also when the player says none',got=='' and not seen,(got,seen))
got=find('Six hours of rain','Somebody',21600.,closer);check('nor for a mix of more than an hour',got=='' and not seen,(got,seen))
got=find('An hour of it','Somebody',3600,('An hour of it','Somebody',3600));check('an hour is still asked for',got=='An hour of it by Somebody, 3600',got)
got=find('Kurukku Paathaiyile','',303,path);check('a song without an artist is found by its title',got=='Kurukku Paathaiyile by The Composer, 303' and all(a[0]!='/api/get' for a in seen),(got,seen))
got=find('The Pair - Closer','',245,closer);check('or by the artist in its title',got=='Closer by The Pair, 245',got)
got=find('Closer','',245,closer);check('and a short title without an artist is a no, not a failure',got=='',got)
def says(code):
    def site(host,path,ask):
        if path=='/api/get':raise HTTPError(host+path,code,'',None,None)
        return []
    return site
got=[find('Closer','The Pair',245,site=says(c)) for c in (400,404,429,503)];check('refused or unknown is a no, a busy site is asked again',got==['','','HTTPError','HTTPError'],got)

film=Film(size=(1180,420),music=False,season='Off',character='None');h=film.h;i=film.i;s=h.studio;o=h.o;o['media']=True;sent=[]
# Where the song is, for a player that tells its position only when a song starts.
def heard(*rows):
    """What the clock says after these readings: the second, the title, the position and the second when that was told."""
    keep,start,a=Clock.at,time.time(),Playhead()
    for t,title,pos,told in rows:Clock.at=keep+t;out=a.read(title,pos,datetime.datetime.fromtimestamp(start+told),True,200)
    Clock.at=keep;return out
def off(lag,phase):
    """How wrong it is 20 seconds into the new song, read every second and a half. lag: how long its title comes after its position."""
    rows=[(t,'B' if t>=100+lag else 'A',0.,100 if t>=100 else 0) for n in range(82) if (t:=phase+1.5*n)<121];return abs(heard(*rows)-(rows[-1][0]-100))
got={lag:max(off(lag,p*.05) for p in range(30)) for lag in (0,.3,.8,1.4,-.3,-1.)};check('a new song is where it is, whether its title or its position comes first',max(got.values())<.05,got)
def skip(then,lag,phase):
    """The same when somebody goes on to one song more, so many seconds after the first."""
    rows=[(t,'C' if t>=100+then+lag else 'B' if t>=100+lag else 'A',0.,100+then if t>=100+then else 100 if t>=100 else 0) for n in range(82) if (t:=phase+1.5*n)<121];return abs(heard(*rows)-(rows[-1][0]-100-then))
got={(then,lag):max(skip(then,lag,p*.05) for p in range(30)) for then in (.9,1.2,2,3) for lag in (.3,.8)};check('also when somebody goes on to one more right away',max(got.values())<.05,got)
check('or when the player tells its position twice before the title',abs(heard((99,'A',0.,0),(100.4,'A',0.,100),(101.9,'A',1.6,101.6),(103.1,'B',1.6,101.6))-3.1)<.05)
check('the end of the song before is no place in the new one',heard((96,'A',95.,95),(97.5,'A',95.,95),(99,'B',95.,95))==0.);check('nor is a place somebody went back to in it a while ago',heard((50,'A',50.,50),(51.5,'A',10.,51.5),*((53+1.5*n,'A',10.,51.5) for n in range(4)),(59,'B',10.,51.5))==0.)
studio.lyrics=lambda song:(sent.append((song['artist'],song['title'],song['duration'])),lyrics.parse(raw))[1]
job=h.job;h.job=lambda k,fn:h.receive(k,fn(),None) if k=='lyrics' else None
lengths={}   # Every song has its own length, as in life.
def song(title='A tune',pos=0.,playing=True,**k):
    h.track=dict(title=title,artist='A singer',playing=playing,pos=pos,duration=lengths.setdefault(title,200+7*len(lengths)),app='Cosmotune',seek=True,players=[],received=time.monotonic(),**k);s.forced=False;h.refresh()
def roll(seconds=1.):
    for _ in range(round(seconds*30)):Clock.at+=1/30;n.frame()
def keys(w=None):return [k for r,k in (w or i).items]
song();film.open('Home');film.run(.4,False);film.tap('Lyrics',keep=False);film.run(.5,False)
check('the first time it asks inside the notch, and sends nothing',i.panel=='Lyrics' and 'Show lyrics' in keys() and not sent and not o['lyrics'],(i.panel,keys(),sent))
film.tap('Show lyrics',keep=False);film.run(.3,False)
check('a yes shows them, with only artist, title and length sent',o['lyrics'] and sent==[('A singer','A tune',200)] and s.lines==rows,(sent,s.lines))
check('and turns on their own notch',o['lyricsNotch'])
i.showpanel('');film.run(.4,False)
check('opening the notch again brings the lyrics back',i.default()=='Lyrics',i.default())
i.showpanel('Lyrics');i.leaveAt=0;film.run(.3,False)
asked=[];h.media=lambda k,v=0:asked.append((k,v));song(pos=17);film.run(1.2,False)
line=next((k for k in keys() if k.startswith('Line:')),'');check('lines can be tapped',bool(line),keys())
i.activate('Line:3');check('a tap jumps to that line',asked==[('seek',20.)],asked);asked.clear()
def bar(share,to=None):
    # On the bar itself, wherever it is drawn.
    g=i.pos();z=i.zoom;y=(118+i.off.y())*z
    for kind,part in ((QEvent.MouseButtonPress,share),(QEvent.MouseMove,share if to is None else to),(QEvent.MouseButtonRelease,share if to is None else to)):
        q=QPointF((66+368*part+i.off.x())*z,y);app.sendEvent(i,QMouseEvent(kind,q,QPointF(g)+q,Qt.LeftButton if kind!=QEvent.MouseMove else Qt.NoButton,Qt.NoButton if kind==QEvent.MouseButtonRelease else Qt.LeftButton,Qt.NoModifier))
for part in (.25,.5,1.):
    asked.clear();bar(part);check(f'the bar goes where it is clicked, at {part}',len(asked)==1 and asked[0][0]=='seek' and abs(asked[0][1]-200*part)<2,asked)
asked.clear();bar(.2,.75);check('and where it is dragged to',len(asked)==1 and abs(asked[0][1]-150)<2,asked);asked.clear()
i.activate('Home');check('the music button leaves the lyrics, also for next time',i.panel=='Home' and i.default()!='Lyrics' and not o['lyricsView'])
i.showpanel('')

# Their own notch.
w=h.words;song(pos=17);h.loop();film.run(.6,False);n=w.on.get(i.name)
check('the line being sung has its own notch under the main one',n is not None and n.isVisible() and n.now()==('Second line','Third line'),n and n.now())
if n:
    check('it is below the notch, not over it',n.body().top()>i.island().bottom(),(n.body(),i.island()))
    Clock.at+=4;n.frame();check('it moves on by itself',n.now()[0]=='Third line',n.now())
    i.showpanel('Lyrics');i.leaveAt=0;film.run(.6,False);w.sync();check('it steps aside while the big lyrics are open',not n.wanted())
    i.showpanel('Timer');i.leaveAt=0;film.run(.8,False);w.sync();roll();check('and makes room for an open panel',n.wanted() and n.body().top()>i.island().bottom(),(n.body(),i.island()));i.showpanel('');film.run(.8,False);roll()
    def send(kind,at,down=True):
        q=QPointF(at);app.sendEvent(n,QMouseEvent(kind,q-QPointF(n.pos()),q,Qt.LeftButton if kind!=QEvent.MouseMove else Qt.NoButton,Qt.LeftButton if down else Qt.NoButton,Qt.NoModifier))
    n.frame();a=n.body().center();send(QEvent.MouseButtonPress,a);send(QEvent.MouseMove,a+QPoint(40,60));send(QEvent.MouseMove,a+QPoint(120,240));send(QEvent.MouseButtonRelease,a+QPoint(120,240),False)
    there=n.body().center();check('it can be dragged anywhere and stays there',len(o['lyricsSpot'])==3 and abs(there.y()-a.y()-240)<6,(a,there,o['lyricsSpot']))
    h.loop();film.run(.3,False);n.frame();check('also after the next song line',abs(n.body().center().y()-there.y())<3)
    send(QEvent.MouseButtonPress,there);send(QEvent.MouseMove,there-QPoint(60,120));send(QEvent.MouseMove,a+QPoint(6,8));send(QEvent.MouseButtonRelease,a+QPoint(6,8),False)
    check('dropped near the notch it hangs there again',o['lyricsSpot']==[],o['lyricsSpot'])
    # The song ends while the notch is held: nothing may stick to the pointer.
    a=n.body().center();send(QEvent.MouseButtonPress,a);send(QEvent.MouseMove,a+QPoint(40,60));h.track['title']='';w.sync();film.run(.2,False);n.frame();n.timer.stop();n.hide();song(pos=17);w.sync();n.frame()
    before=n.pos();send(QEvent.MouseMove,a+QPoint(300,300),False);check('a song that ends while it is dragged lets go of it',n.grip is None and n.free is None and n.pos()==before,(n.grip,n.free));o['lyricsSpot']=[];w.sync();n.frame()
    # A notch near the foot of the display.
    room=native.area(i.scr);whole=lambda:room.contains(n.body()) and not n.body().intersects(i.island());low=[]
    def rest():
        """The notch and the lyrics have found their places."""
        i.leaveAt=0;film.run(.8,False);song(pos=17);w.sync();roll()
    for b in (.85,.9,.95,1.):h.place(i,'Free',.5,b);rest();low.append((b,whole(),n.body(),i.island()))
    check('there is room for it wherever the notch stands',all(a[1] for a in low),low);check('it hangs above when there is none below',low[-1][2].bottom()<low[-1][3].top(),low[-1]);n.out.snap(.3);n.out.to=1.;n.frame();check('and comes out of the notch there too',n.body().top()>low[-1][2].top(),(n.body(),low[-1][2]))
    i.activate('Tasks');rest();check('also over an open panel',i.panel=='Tasks' and whole(),(n.body(),i.island()));i.showpanel('');h.idle=0;h.relay.push(h.Signal('note','Tasks','Send the invoice','Now',seconds=60));rest();z=i.zoom;r=i.sigrect();card=QRect(round(i.island().x()+r.x()*z),round(i.island().y()+r.y()*z),round(r.width()*z),round(r.height()*z))
    check('and over a card that is there',i.sig and i.flipped() and whole() and not n.body().intersects(card),(i.sig,n.body(),card));[h.relay.drop(a) for a in list(h.relay.items)];h.place(i,'Top',.5,0);rest();check('at the top it hangs below as before',whole() and n.body().top()>i.island().bottom(),(n.body(),i.island()))
    h.place(i,'Top',.2,0);h.relay.push(h.Signal('note','Tasks','Send the invoice','Now',seconds=60));rest();z=i.zoom;r=i.sigrect();card=QRect(round(i.island().x()+r.x()*z),round(i.island().y()+r.y()*z),round(r.width()*z),round(r.height()*z));check('and no card beside the notch lies over it',i.beside() and whole() and not n.body().intersects(card),(i.beside(),n.body(),card));[h.relay.drop(a) for a in list(h.relay.items)];h.place(i,'Top',.5,0);rest()
    song(pos=18,playing=False);w.sync();check('a short pause keeps it',n.wanted());Clock.at+=9;w.sync();check('a long pause puts it away',not n.wanted())
    song(title='No words',pos=5);studio.lyrics=lambda song:[];s.lyric_key=None;w.sync();check('a song without lyrics shows none',not n.wanted())
    studio.lyrics=lambda song:rows;s.lyric_key=None;song(pos=17);w.sync();film.run(.4,False);n.press('close');check('it can be closed, which is remembered',not o['lyricsNotch'] and not n.wanted())
before=len(sent);studio.lyrics=lambda song:(sent.append(1),rows)[1];song(title='Another',pos=1);w.sync();h.loop();check('closed, nothing is looked up for the next song',len(sent)==before)
o['lyricsNotch']=True;w.sync();check('open, the next song is looked up by itself',len(sent)==before+1)
# Songs that change faster than the site answers, and a length that comes late.
wait=[];ask=h.job
def slowly(k,fn):
    if k=='lyrics' and k not in h.queued:h.queued.add(k);wait.append(fn)
def answer():fn=wait.pop(0);h.receive('lyrics',fn(),None)
h.job=slowly;studio.lyrics=lambda song:[(0.,''),(1.,'Words of '+song['title'])];song(title='Song A',pos=2);w.sync();song(title='Song B',pos=2);w.sync();w.sync();check('one question at a time',len(wait)==1,len(wait))
answer();check('the words of the song before do not show',not s.lines,s.lines);w.sync();check('and the new song is asked for',len(wait)==1,len(wait))
if wait:answer()
check('so it gets its own words',s.lines and s.lines[1][1]=='Words of Song B',s.lines)
asked=[];studio.lyrics=lambda song:(asked.append(song['duration']),[] if not song['duration'] else [(0.,''),(1.,'Found')])[1];song(title='Song C',pos=2);h.track['duration']=0;w.sync();check('without a length it waits for one',not wait and s.status=='Finding lyrics…',(len(wait),s.status));h.track['duration']=215;w.sync()
while wait:answer()
check('and asks as soon as it is there',asked==[215] and bool(s.lines),(asked,s.lines))
asked.clear();song(title='Song C2',pos=2);h.track['duration']=0;w.sync();Clock.at+=13;w.sync()
while wait:answer()
check('a player that never tells it gets an answer too',asked==[0] and s.status=='Lyrics unavailable',(asked,s.status));h.track['duration']=222;w.sync()
while wait:answer()
check('a length that comes later is a new chance',asked==[0,222] and bool(s.lines),(asked,s.lines));w.sync();check('but only one',not wait and asked==[0,222],asked)
# Players say the new title first and the new length a moment later. Until then the length is that of the song before.
wait.clear();h.queued.discard('lyrics');asked=[];right={'Song D':212.5,'Song E':261.8}
studio.lyrics=lambda song:(asked.append((song['title'],song['duration'])),[(0.,''),(1.,'Words of '+song['title'])] if abs(song['duration']-right[song['title']])<3 else [])[1]
def length(d):
    h.track['duration']=d;w.sync()
    while wait:answer();w.sync()
song(title='Song D',pos=2);length(212.5);song(title='Song E',pos=2);length(212.5);check('with the length of the song before it is not asked for yet, and no wrong words show',not s.lines and s.status=='Finding lyrics…' and asked[-1]==('Song D',212.5),(asked,s.status))
Clock.at+=9;length(212.5);check('also seconds later',asked[-1]==('Song D',212.5),asked)
length(261.8);check('with its own length it is found',bool(s.lines) and s.lines[1][1]=='Words of Song E',(asked,s.lines));n_=len(asked);length(261.9);length(261.8);check('and then it is not asked again',len(asked)==n_,asked)
studio.lyrics=lambda song:(asked.append((song['title'],song['duration'])),[(0.,''),(1.,f"Version of {song['duration']}")])[1]
song(title='Song F',pos=2);length(210);length(262);check('words of a version with another length are replaced',s.lines[1][1]=='Version of 262',s.lines)
song(title='Song G',pos=2);length(262);n_=len(asked);Clock.at+=13;length(262);check('two songs can be equally long, so after a while it is asked for',len(asked)==n_+1 and s.lines[1][1]=='Version of 262',(asked[n_:],s.lines))
# On to the next song and straight back, before the next one told its length.
song(title='Song H',pos=2);length(210);song(title='Song I',pos=2);length(210);song(title='Song H',pos=2);length(210);check('on to the next song and straight back, the words are there again',bool(s.lines) and s.lines[1][1]=='Version of 210',(s.lines,s.status,asked[-3:]))
song(title='Song J',pos=2);h.track['duration']=231;w.sync();song(title='Song K',pos=2);h.track['duration']=231;w.sync();answer();w.sync();song(title='Song J',pos=2);length(231);check('also when they came in while the next song was on',bool(s.lines) and s.lines[1][1]=='Version of 231',(s.lines,s.status,asked[-3:]))
song(title='Song L',pos=2);length(0);Clock.at+=13;length(0);song(title='Song M',pos=2);h.track['duration']=240;w.sync();song(title='Song L',pos=2);w.sync();n_=len(asked);Clock.at+=13;length(0);check('also for a song without a length',bool(s.lines) and s.lines[1][1]=='Version of 0',(s.lines,s.status,asked[-3:]))
n_=len(asked)
for _ in range(20):length(0)
check('without asking over and over',len(asked)==n_,asked[n_:])
wait.clear();h.queued.discard('lyrics')
n_=len(asked);song(title='Radio',pos=2)
for d in range(100,400,10):length(d)
check('a stream that only grows longer is not asked about for ever',len(asked)-n_<=4,len(asked)-n_)
wait.clear();h.queued.discard('lyrics')
# The connection is gone for a moment.
asked=[];up=[False]
def site(song):
    asked.append(song['title'])
    if not up[0]:raise OSError('no connection')
    return rows
def now_(k,fn):
    if k!='lyrics':return
    try:v,ex=fn(),None
    except OSError as e:v,ex=None,e
    h.receive(k,v,ex)
def later(seconds):
    for _ in range(seconds):Clock.at+=1;song(title=s.song()['title'],pos=17);w.sync()
studio.lyrics=site;h.job=now_;song(title='Song D',pos=17);w.sync();check('without a connection there are no lyrics',len(asked)==1 and not s.lines and s.status=='Lyrics unavailable',(asked,s.status));later(12);check('and the site is not asked all the time',len(asked)==1,asked)
up[0]=True;later(12);check('after a while it asks once more, and the lines are there',len(asked)==2 and s.lines==rows and not s.status,(asked,s.status));later(300);check('then it is done',len(asked)==2,asked)
up[0]=False;asked.clear();song(title='Song E',pos=17);w.sync();later(600);check('the longer it takes the less it asks',4<=len(asked)<=8,len(asked));asked.clear();up[0]=True;i.showpanel('Lyrics');i.leaveAt=0;film.run(.3,False);check('opening the lyrics asks at once',len(asked)==1 and s.lines==rows,(asked,s.lines))
i.showpanel('');up[0]=False;asked.clear();song(title='Song F',pos=17);w.sync();i.showpanel('Lyrics');i.leaveAt=0;film.run(1.,False);check('but only once, however often it is painted',len(asked)==2,asked);i.showpanel('');film.run(.4,False)
h.pops.open('Home');c=h.pops.on['Home'];asked.clear();c.activate('Lyrics');w.sync();check('the same in a player that stands by itself',c.kind=='Lyrics' and len(asked)==1,(c.kind,asked));h.pops.close('Lyrics')
asked.clear();song(title='Song G',pos=17);w.sync();check('the next song does not wait for the one before',asked==['Song G'],asked);up[0]=True;studio.lyrics=lambda song:(asked.append(1),[])[1];song(title='Song H',pos=17);w.sync();n_=len(asked);later(400);check('a song without lyrics is asked for once',len(asked)==n_ and s.status=='Lyrics unavailable',(asked,s.status))
h.job=ask;studio.lyrics=lambda song:rows
h.change('lyrics',False);w.sync();check('lyrics off means off',not any(a.wanted() for a in w.on.values()) and not s.lines)
print(f'{len(bad)} failed' if bad else 'All lyrics checks passed',flush=True);finish(bool(bad))
