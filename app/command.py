"""What somebody means by a few words in the command box. No windows here, and nothing happens here either: read() only says
what could be done. do is what that is, or None for a line that only explains. sure: Enter may do it at once."""
from core import *
import re,difflib,math,tasks,measures,zones
from decimal import Decimal,localcontext,DecimalException
from types import SimpleNamespace
MOST=6
FIRM=100   # Above this no program can come first, whatever is installed.
def row(score,title,do,icon,note='',sure=True):return SimpleNamespace(score=score,title=title,do=do,icon=icon,note=note,sure=sure)
# ---- lengths of time
UNITS={**dict.fromkeys(('h','hr','hrs','hour','hours'),3600),**dict.fromkeys(('m','min','mins','minute','minutes'),60),**dict.fromkeys(('s','sec','secs','second','seconds'),1)}
NUMBERS=dict(zip('one two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty fifty sixty ninety'.split(),(1,2,3,4,5,6,7,8,9,10,11,12,15,20,30,40,50,60,90)),a=1,an=1)
def length(text,bare=None):
    """Seconds, or None when it is no length of time. bare: what a number without a word counts in."""
    if bare and (m:=re.fullmatch(r'(\d{1,4}):([0-5]\d)',text)):return int(m[1])*60+int(m[2])
    for a,b in (('(?:an|one|1) hour and a half','90 min'),('(?:a )?quarter of an hour','15 min'),('half an? hour','30 min')):text=re.sub(rf'\b{a}\b',b,text)
    text=re.sub(r'\b[a-z]+\b',lambda m:str(NUMBERS.get(m[0],m[0])),text);text=re.sub(r'\band\b',' ',text).strip()
    at=0;out=0.;last=None
    while at<len(text):
        m=re.compile(r'\s*(\d{1,15}(?:[.,]\d{1,4})?)\s*([a-z]+)?').match(text,at)
        if not m:return None
        # After hours come minutes, also without a word: 1h 30.
        unit=UNITS.get(m[2]) if m[2] else (bare if last is None else last//60 if last>1 else None)
        if not unit or last is not None and unit>=last:return None
        out+=float(m[1].replace(',','.'))*unit;last=unit;at=m.end()
    return round(out) if last else None
def many(n,word):return f"{n} {word}{'s'*(n!=1)}"
def span(secs):return ' '.join(many(n,w) for n,w in ((secs//3600,'hour'),(secs//60%60,'minute'),(secs%60,'second')) if n)
def left(secs):return f'{int(secs)//60}:{int(secs)%60:02}'
CLOCKS={'timer':'Timer','countdown':'Timer','focus':'Focus','pomodoro':'Focus','break':'Break'};clocks='|'.join(CLOCKS);lead=r'(?:(?:start|set|make|new|take|begin|have) )?(?:up )?(?:an? |the |my )?'
def timers(s,o,now,timer):
    if m:=re.fullmatch(rf'(stop|cancel|end|clear|reset|pause|resume|continue)(?: the| my)? (?:{clocks})(?: session)?',s):
        if not timer:return row(120,'No timer is running',None,'Timer')
        if m[1] in ('pause','resume','continue'):
            on=timer[0]=='running';stop=m[1]=='pause'
            return row(120,'Pause the timer' if stop else 'Go on with the timer',('timer.pause',),'Pause' if stop else 'Timer',left(timer[1])+' left') if on==stop else row(120,'The timer is paused already' if stop else 'The timer is running already',None,'Timer',left(timer[1])+' left')
        return row(120,'Stop the timer',('timer.stop',),'Stop',left(timer[1])+' left')
    kind=secs=None
    if m:=re.fullmatch(rf'{lead}({clocks})(?: session| time)?(?:(?: for| of| to)? (.+))?',s):kind=CLOCKS[m[1]];secs=length(m[2],60) if m[2] else {'Break':o['breaklen']}.get(kind,o['minutes'])*60
    if secs is None and (m:=re.fullmatch(rf'{lead}(.+?)(?: of)? ({clocks})(?: session)?',s)):kind=CLOCKS[m[2]];secs=length(m[1],60)
    if secs is None:kind='Timer';secs=length(s)
    if secs is None:return
    if not 1<=secs<=86400:return row(120,'A timer runs from 1 second to 24 hours',None,'Timer')
    return row(120,{'Timer':'Start a timer for ','Focus':'Focus for ','Break':'Take a break of '}[kind]+span(secs),('timer',secs,kind),'Timer',f'Instead of the one with {left(timer[1])} left' if timer else 'Until '+clocktext(o,now+dt.timedelta(seconds=secs),secs<60 or None and o['seconds']))
# ---- sound and light
def levels(s):
    """The volume and the brightness: a number, a step, or silence."""
    if s in ('mute','mute sound','mute the sound','sound off','volume off'):return [row(120,'Mute the sound',('mute',True),'Mute')]
    if s in ('unmute','unmute sound','unmute the sound','sound on'):return [row(120,'Sound on again',('mute',False),'Sound')]
    share=r'(\d{1,9}) ?(?:%|percent)?'
    for word,do,name,icon,more,less,up,down in ((r'(?:volume|vol|sound)','volume','Volume','Sound','Louder','Quieter','louder|turn it up','quieter|softer|turn it down'),(r'(?:screen )?brightness','light','Brightness','Light','Brighter','Dimmer','brighter','dimmer|darker')):
        def step(on,by=None):by=min(100,int(by or 10));return row(120,more if on else less,(do+'.by',by if on else -by),icon,f"{by}% {'more' if on else 'less'}")
        if m:=re.fullmatch(rf'(?:(?:set|turn|put) )?(?:the )?{word}(?: level)?(?: to| at)? (?:{share}|(max|maximum|full)|(min|minimum))',s) or re.fullmatch(rf'()(?:(max|maximum|full)|(min|minimum)) {word}',s):
            n=min(100,int(m[1])) if m[1] else 100 if m[2] else 0;return [row(120,f'{name} to {n}%',(do,n),icon)]
        if m:=re.fullmatch(rf'(?:turn )?(?:the )?{word} ?(?:(up|\+)|down|-)(?: by)? ?(?:{share})?',s) or re.fullmatch(rf'(?:(turn up|raise|increase)|turn down|lower|decrease|reduce) (?:the )?{word}(?: by {share})?',s) or re.fullmatch(rf'(?:({up})|{down})(?: by {share})?',s):return [step(m[1],m[2])]
        if re.fullmatch(word,s):return [step(True),step(False)]
    return []
# ---- sums
class Wrong(Exception):pass   # It is no sum.
class Never(Exception):pass   # It is one, without an answer. The text says why.
PI=Decimal('3.14159265358979323846264338327950288419716939937511')
part=re.compile(r'\s*(?:([1-9]\d{0,2}(?:,\d{2,3})*,\d{3}(?:\.\d+)?(?![\d,])|\d+(?:[.,]\d+)?(?:e[+-]?\d{1,3})?(?!\d)|[.,]\d+)|(sqrt|√)|(pi|π)(?![a-z])|(\*\*|\^)|(divided by|times|plus|minus|of|percent|[-+*/()%x])(?![a-z](?<=[a-z]{2})))')
same={'times':'*','x':'*','of':'*','plus':'+','minus':'-','divided by':'/','percent':'%'}
class Sum:
    """A small calculator. a + 15% adds 15 percent of a, as pocket calculators do."""
    def __init__(self,text):
        self.row=[];at=0;self.n=self.steps=self.deep=0
        while at<len(text):
            m=part.match(text,at)
            if not m:raise Wrong
            at=m.end()
            if m[1]:v=m[1];self.row.append(Decimal(v.replace(',','') if re.fullmatch(r'[1-9]\d{0,2}(,\d{2,3})*,\d{3}(\.\d+)?',v) else v.replace(',','.')))
            else:self.row.append('sqrt' if m[2] else PI if m[3] else '^' if m[4] else same.get(m[5],m[5]))
        while self.row and self.row[-1] in ('+','-','*','/','^','sqrt'):self.row.pop()   # Somebody is still typing.
    def next(self):return self.row[self.n] if self.n<len(self.row) else None
    def take(self):self.n+=1;return self.row[self.n-1]
    def all(self):
        v,_=self.plus()
        if self.next() is not None or not self.steps:raise Wrong
        return v
    def plus(self):
        v,share=self.times()
        while self.next() in ('+','-'):
            sign=self.take();b,of=self.times();self.steps+=1;b=v*b if of and not share else b;v,share=v+b if sign=='+' else v-b,share and of
        return v,share
    def times(self):
        v,share=self.sign()
        while True:
            a=self.next()
            if a in ('*','/'):
                self.take();b,_=self.sign()
                if a=='/' and not b:raise Never('Nothing can be divided by 0')
                v=v*b if a=='*' else v/b
            elif a in ('(','sqrt') or a is PI:v*=self.power()[0]   # 2(3+4)
            else:return v,share
            self.steps+=1;share=False
    def sign(self):
        minus=False
        while self.next() in ('+','-'):minus^=self.take()=='-'
        v,share=self.power();return -v if minus else v,share
    def power(self):
        self.deep+=1
        if self.deep>60:raise Wrong
        try:
            v,share=self.value()
            if self.next()=='^':
                self.take();self.steps+=1;b,_=self.sign();whole=b==b.to_integral_value()
                if not v and b<0:raise Never('Nothing can be divided by 0')
                if v<0 and not whole:raise Never('There is no answer to that')
                if v and abs(b*abs(v).log10())>200:raise Never('That number is too large to show')
                v,share=(v**b if v or b else Decimal(1)),False
            while self.next()=='%':self.take();v/=100;share=True
            return v,share
        finally:self.deep-=1
    def value(self):
        a=self.next()
        if isinstance(a,Decimal):return self.take(),False
        if a=='(':
            self.take();v,_=self.plus()
            if self.next()==')':self.take()
            elif self.next() is not None:raise Wrong
            return v,False
        if a=='sqrt':
            self.take();self.steps+=1;v,_=self.power()
            if v<0:raise Never('There is no answer to that')
            return v.sqrt(),False
        raise Wrong
def total(text):
    """The answer of a sum as text, or None when it is none."""
    text=re.sub(r'^(?:what is|what.s|calculate) |[$€£₹]','',text.casefold().strip()).strip('=? ')
    if not text or len(text)>200 or not re.search(r'\d|pi|π',text):return
    for a,b in (('×','*'),('·','*'),('÷','/'),('−','-'),('–','-'),('²','^2'),('³','^3')):text=text.replace(a,b)
    try:
        with localcontext() as c:
            c.prec=50;v=Sum(text).all();size=v.adjusted() if v else 0
            if abs(size)>=100:raise Never('That number is too large to show')
            if size>=21:big,tens=f'{v:.10E}'.split('E');return big.rstrip('0').rstrip('.')+f'e{int(tens)}'
            return f'{round(v,10 if size>-7 else 10-size).normalize():f}'
    except Wrong:return
    except (DecimalException,OverflowError,ValueError):raise Never('There is no answer to that')
def grouped(text):
    m=re.fullmatch(r'(-?)(\d{5,})(\.\d+)?',text);return m[1]+f'{int(m[2]):,}'+(m[3] or '') if m else text
# ---- apps, folders, addresses, pages
leftover=re.compile(r'\b(uninstall|readme|read me|help|manuals?|documentation|release notes|licen[cs]e|website|faqs?|install additional)\b')
def near(name,want):
    """How well a name answers, from 0 to 100."""
    n=name.casefold()
    if n==want:return 100
    if len(want)>3 and ' ' in want and re.sub(r'\W','',n)==re.sub(r'\W','',want):return 98   # note pad
    if n.startswith(want):return 90
    if len(want)<2:return 0
    a,b=re.findall(r'\w+',n),re.findall(r'\w+',want)
    if not b:return 0
    k=0
    for w in a:
        if k<len(b) and w.startswith(b[k]):k+=1
    if k==len(b):return 75
    if len(a)>1 and ''.join(w[0] for w in a).startswith(want):return 60
    return 50 if len(want)>2 and all(any(w.startswith(q) for w in a) for q in b) else 30 if len(want)>2 and want in n else 0
def programs(want,apps):
    rows=[(near(a,want),a,id) for a,id in apps if not leftover.search(a.casefold()) or leftover.search(want)];rows=sorted((r for r in rows if r[0]),key=lambda r:(-r[0],len(r[1]),r[1].casefold()))
    if not rows and len(want)>3:
        names={a.casefold():(a,id) for a,id in apps};rows=[(45,*names[a]) for a in difflib.get_close_matches(want,names,1,.8)]
    return [row(s,'Open '+a,('open',id),('app',id)) for s,a,id in rows]
FOLDERS='Downloads','Documents','Desktop','Pictures','Music','Videos'
PAGES={'Home':('Music','music player song now playing'),'Timer':('Timer','timer stopwatch'),'Tasks':('Tasks','tasks task to-do todo reminders'),'Notes':('Notes','notes'),'Shelf':('Shelf','shelf files'),'Clipboard':('Clipboard','clipboard copied copies'),'Tools':('Tools','tools'),
    'Year':(str(dt.date.today().year),'year habits'),'Lyrics':('Lyrics','lyrics words'),'Companion':('Companion','companion character pet'),'Weather':('Weather','weather forecast'),'Calendar':('Calendar','calendar meetings month'),'System':('System','system cpu memory processor'),'AI usage':('AI usage','ai usage tokens claude codex limits'),
    'Alerts':('Alerts','alerts notifications'),'Battery':('Battery','battery'),'Volume':('Volume','volume sound mixer apps speakers output'),'Devices':('Devices','devices headphones bluetooth'),'Phone':('Phone','phone'),'Prompter':('Teleprompter','teleprompter prompter')}
def pages(want,shown):
    out=[]
    for k,(name,more) in PAGES.items():
        s=(110 if shown else 95) if want==name.casefold() else 94 if want in more.split() else 72 if len(want)>2 and any(w.startswith(want) for w in (name.casefold(),*more.split())) else 0
        if s:out.append(row(s,'Show '+name,('page',k),{'Companion':'Paw','Volume':'Sound'}.get(k,k),'In the notch'))
    return out
files={*'exe msi bat cmd ps1 lnk txt pdf doc docx xls xlsx ppt pptx csv png jpg jpeg gif webp mp3 mp4 mov zip rar py js json html htm md log ini'.split()}
known={*'com org net edu gov io dev app ai co in uk de fr es it nl eu us ca au jp br info tv me'.split()}   # Endings that mean an address, also without "open".
def address(raw,asked):
    m=re.fullmatch(r'(https?://)?((?:[a-z0-9][a-z0-9-]{0,62}\.)+([a-z]{2,24}))(:\d{1,5})?([/?#]\S*)?',raw,re.I)
    if m and (m[1] or m[2].lower().startswith('www.') or m[3].lower() in known or asked and m[3].lower() not in files):return row(115,'Open '+m[2],('web',(raw if m[1] else 'https://'+raw)),'Link','In your browser')
index=None
def knows(want):
    """Whether the settings have something by that name."""
    global index
    import finder
    if index is None:
        cut=lambda t:{finder.stem(w) for w in finder.tokens(t)};index=[(cut(k),cut(v)) for k,v in finder.words.items()];index=index,set().union(*(a|b for a,b in index))
    asked=[finder.stem(w) for w in finder.meant(want)];return bool(asked) and any(finder.fit(asked,a,b,(),index[1])>1 for a,b in index[0])
def settings(s,want):
    find=lambda t,score:row(score,f'Find “{t}” in the settings of Drift',('settings',t),'Settings')
    if want in ('settings','setting','preferences','options','drift settings'):return [row(112,'Open the settings of Drift',('settings',''),'Settings')]
    if m:=re.fullmatch(r'(?:settings?|preferences|options)(?: for| of)? (.+)|(.+) (?:settings?|preferences|options)',s):return [find(m[1] or m[2],96)]
    return [find(want,40)] if 2<len(want)<40 and knows(want) else []
# ---- tasks, notes, music and the rest
def lists(raw,o,now):
    if m:=re.fullmatch(r'(?:(?:new|add|make|write)(?: an?)? )?note[: ]+(.+)',raw,re.I):return row(97,'Write a note: '+m[1],('note',m[1]),'Notes')
    m=re.fullmatch(r'(?:please )?(remind me(?: to| about| of)?|add (?:an? )?(?:task|reminder|to-?do)(?: to)?|(?:new )?(?:task|to-?do|reminder))[: ]+(.+)',raw,re.I);text=m[2] if m else raw
    if not m and not tasks.read(raw,now,True):return
    if m and m[1].lower().startswith('remind'):text=named(text,now)
    return task(text,o,now,120 if m and m[1].lower().startswith(('remind','add')) else 97 if m else 65)
def named(text,now):
    """After "remind me" the time may come first: at 5 to call Mum. Or alone: in 10 minutes."""
    import year
    made=year.made(text,now)
    if not made[1] and (a:=year.made('Reminder '+text,now))[1] and a[0]=='Reminder':return 'Reminder '+text
    if made[0][:3].casefold()=='to ':
        for m in re.finditer(r'\bto\s+',text,re.I):
            less=text[:m.start()]+text[m.end():];a=year.made(less,now)
            if a[0].casefold()==made[0][3:].casefold() and a[1]==made[1]:return less
    return text
def task(text,o,now,score,sure=True):
    import year
    made=year.made(text,now);say=tasks.say(made,now,lambda t:clocktext(o,t,False)) if made[1] or tasks.info(made)['repeat'] else ''
    return row(score,('Add a task: ' if sure else 'Add it as a task: ')+made[0],('task',text),'Tasks',say.rstrip('.') if sure else 'Nothing else fits these words',sure)
def player(s,playing):
    if s in ('start music','start the music','start a song'):s='play'
    s=re.sub(r' (?:the )?(?:music|song|track)$','',s)
    if s in ('next','skip'):do,title,icon='next','Next song','Next'
    elif s in ('previous','last','go back'):do,title,icon='previous','Previous song','Prev'
    elif s in ('play','pause','resume','stop'):
        go=s in ('play','resume');do,title,icon='play','Play the music' if go else 'Pause the music','Media' if go else 'Pause'
        if playing is not None and go==playing:return row(120,'The music is playing already' if go else 'The music is paused already',None,icon)
    else:return
    return row(120,title,('music',do),icon) if playing is not None else row(120,'No music is playing',None,'Music')
def awake(s):
    if re.fullmatch(r'(?:stop keeping|do not keep|don.t keep)(?: it| me| the computer)? awake|let (?:it|the computer) sleep',s):return row(120,'Let the computer sleep again',('awake',0),'Awake')
    if m:=re.fullmatch(r'(?:keep|stay)(?: it| me| the computer)? awake(?: for)?(?: (.+))?',s):
        secs=length(m[1],60) if m[1] else -1
        if secs and secs<=86400:return row(120,'Keep the computer awake'+(f' for {span(secs)}' if secs>0 else ''),('awake',math.ceil(secs/60) if secs>0 else -1),'Awake','' if secs>0 else 'Until you switch it off')
def switch(s,now):
    """Wi-Fi, Bluetooth, dark mode and the microphone. now: how they stand, as far as that is known."""
    def one(k,on,score=120):return row(score,dict(wifi='Turn Wi-Fi ',bluetooth='Turn Bluetooth ',dark='Turn dark mode ')[k]+('on' if on else 'off') if k!='mic' else 'Turn the microphone on' if on else 'Mute the microphone',('switch',k,on),dict(wifi='Wifi',bluetooth='Bluetooth',dark='Dark',mic='Mic' if on else 'Mic off')[k])
    if m:=re.fullmatch(r'(un)?mute (?:the |my )?(?:mic|microphone)',s):return [one('mic',bool(m[1]))]
    if m:=re.fullmatch(r'(?:turn on |switch to )?(?:the )?(light|dark) (?:mode|theme)(?: on)?',s):return [one('dark',m[1]=='dark')]
    m=re.fullmatch(r'(?:(?:turn|switch) )?(?:(on|off) )?(?:the |my )?(?:(wi-?fi|wlan)|(bluetooth)|(dark (?:mode|theme))|(mic|microphone))(?: (on|off))?',s)
    if not m or m[1] and m[6]:return []
    k='wifi' if m[2] else 'bluetooth' if m[3] else 'dark' if m[4] else 'mic';how=m[1] or m[6]
    # The word alone may only ask for the page about it, so that comes first.
    return [one(k,how=='on')] if how else [one(k,on,90) for on in (False,True) if now.get(k) is not on]
BIN='Recycle Bin' if WIN else 'Trash'
def errand(s):
    """Lock, sleep, and the bin. Emptying it asks again."""
    it=r'(?:(?:the |my |this )?(?:computer|pc|laptop|mac|machine|windows))'
    if re.fullmatch(rf'lock(?: (?:it|(?:the |my )?screen|{it}))?(?: now)?',s):return row(120,'Lock the computer',('lock',),'Screen')
    if re.fullmatch(rf'(?:go to )?sleep(?: now)?|put (?:it|{it}) to sleep|sleep {it}|{it} sleep',s):return row(120,'Put the computer to sleep',('sleep',),'Moon','What is open stays open')
    if re.fullmatch(r'(?:empty|clear|clean)(?: out)?(?: the| my)? (?:(?:recycle |recycling |rubbish )?bin|trash(?: can)?)',s):return row(120,f'Empty the {BIN}',('bin',),'Delete','Asks before anything is deleted')
verbs=re.compile(r'(open|launch|start|run|go to|switch to|show)(?: up| me)?(?: the| my)? (.+)',re.I)
def amounts(raw):
    """Units. An amount alone only hints at the question, so a program of that name comes first: 4K Video Downloader."""
    try:found,asked=measures.units(raw)
    except measures.Cannot as ex:return [row(120,str(ex),None,'Sum')]
    return [row((120 if asked else 89)-n/10,f"{'=' if good else '≈'} {grouped(t)} {name}",('copy',f'{t} {name}'),'Sum','Copy the result') for n,(t,name,good) in enumerate(found)]
def read(text,apps=(),now=None,o=None,playing=None,timer=None,on=None,home=None):
    """What could be meant, the likeliest first. apps: (name, id) of the programs. playing: whether a song plays, None without a player. timer: ('running' or 'paused', seconds left). on: how the quick switches stand. home: the time zone of this computer, None asks for it."""
    now=now or dt.datetime.now();o=o or defaults;raw=' '.join(''.join(c if c.isprintable() else ' ' for c in text).split())[:300]
    if not raw:return []
    s=raw.casefold().rstrip('.!?') or raw;out=[]
    try:
        if v:=total(raw):out.append(row(120,'= '+grouped(v),('copy',v),'Sum','Copy the result'))
    except Never as ex:out.append(row(120,str(ex),None,'Sum'))
    m=verbs.fullmatch(s);verb,want=(m[1],m[2]) if m else ('',s)
    if want!=s and want.rstrip()!=raw[-len(want):].casefold():want=want.strip()
    amount=amounts(raw);out+=[*amount,*zones.rows(s,now,o,home),None if amount else timers(s,o,now,timer),*switch(s,on or {}),*levels(s),player(s,playing),awake(s),errand(s),address(verbs.fullmatch(raw)[2] if verbs.fullmatch(raw) else raw,bool(verb)),lists(raw,o,now)]
    if s in ('copy text','copy text from the screen','read the screen'):out.append(row(120,'Copy text from the screen',('snip',),'Scan text'))
    if want in ('planner','the planner','day'):out.append(row(111,'Open the planner',('planner',),'Year'))
    if verb!='show':out+=programs(want,apps)[:4 if verb else 3]
    if verb!='launch':out+=pages(want,verb in ('','show'))
    out+=[row(94,f'Open {f}',('folder',f),'Folder','Your folder') for f in FOLDERS if want in (f.casefold(),f.casefold()+' folder')]+settings(s,want)
    seen=set();rows=[a for a in sorted((a for a in out if a),key=lambda a:-a.score) if not (a.do and a.do in seen or seen.add(a.do))][:MOST]
    if all(a.icon=='Clock' and not a.do for a in rows) and len(raw)>2:rows+=[task(raw,o,now,1,False)]   # Nothing fits, or only a place nobody knows.
    return rows
def examples(apps):
    """What to try: the words, their icon and what they do."""
    names={a:id for a,id in apps};app=next((a for a in ('Spotify','Google Chrome','Microsoft Edge','Safari','Calculator') if a in names),next(iter(names),''))
    return ([('open '+app.lower(),('app',names[app]),'Opens an app')] if app else [])+[('timer 10 minutes','Timer','Sets a timer'),('volume 40','Sound','Changes the sound'),('15% of 240','Sum','Does a sum'),('30 C in F','Sum','Changes units'),('time in London','Clock','The time elsewhere'),('remind me to call Mum tomorrow at 5','Tasks','Adds a task')]
