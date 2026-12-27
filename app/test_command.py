"""What the command box understands. No windows here."""
import datetime as dt,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import command,year
from core import defaults
NOW=dt.datetime(2026,12,26,21,53)
APPS=[('Spotify','spotify'),('Google Chrome','chrome'),('Visual Studio Code','code'),('Visual Studio Installer','vsi'),('Calculator','calc'),('Calendar','cal'),('Notepad','notepad'),('Notepad++','npp'),
    ('7-Zip File Manager','7z'),('Timer Plus','tp'),('Python 3.12 (64-bit)','py'),('PostgreSQL documentation','pgdoc'),('Uninstall PuTTY','un'),('PuTTY','putty'),('Word','word'),('WordPad','wordpad')]
def ask(text,**more):return command.read(text,**{**dict(apps=APPS,now=NOW,o=dict(defaults,weather=1),playing=None,timer=None),**more})
def first(text,**more):rows=ask(text,**more);return rows[0].do if rows else None
def titles(text,**more):return [a.title for a in ask(text,**more)]
class Timers(unittest.TestCase):
    def test_lengths(self):
        for text,secs in {'timer 10 minutes':600,'timer 10':600,'10 min timer':600,'10 minute timer':600,'timer for 10 min':600,'set a timer for 10 minutes':600,'start timer 1h 30m':5400,'timer 1 hour 30 minutes':5400,'timer 1 hour and 30 minutes':5400,
                '10 minutes':600,'90 s':90,'90s':90,'1h':3600,'timer half an hour':1800,'timer an hour':3600,'timer ten minutes':600,'timer 1.5 hours':5400,'timer 1,5 h':5400,'timer 1:30':90,'countdown 20 sec':20,'TIMER 10 MINUTES':600,'  timer   5 ':300}.items():
            with self.subTest(text):self.assertEqual(first(text),('timer',secs,'Timer'))
    def test_focus_and_break(self):
        self.assertEqual(first('focus'),('timer',defaults['minutes']*60,'Focus'));self.assertEqual(first('focus 50'),('timer',3000,'Focus'));self.assertEqual(first('focus for 50 minutes'),('timer',3000,'Focus'))
        self.assertEqual(first('break'),('timer',defaults['breaklen']*60,'Break'));self.assertEqual(first('break 10 min'),('timer',600,'Break'));self.assertEqual(first('take a break'),('timer',300,'Break'))
    def test_out_of_range(self):
        for text in ('timer 0','timer 25 hours','timer 99999999999'):
            with self.subTest(text):self.assertIsNone(first(text));self.assertTrue(ask(text)[0].title)
    def test_running(self):
        self.assertIsNone(first('stop timer'));run=dict(timer=('running',252))
        self.assertEqual(first('stop timer',**run),('timer.stop',));self.assertEqual(first('cancel the timer',**run),('timer.stop',));self.assertEqual(first('pause timer',**run),('timer.pause',))
        self.assertEqual(first('resume timer',timer=('paused',252)),('timer.pause',));self.assertEqual(first('reset timer',**run),('timer.stop',));self.assertEqual(first('stop focus session',**run),('timer.stop',));self.assertIn('4:12',ask('timer 10',**run)[0].note)
    def test_words_stay_words(self):
        for text in ('timer plus','break bad','focusrite'):
            with self.subTest(text):self.assertFalse(any(a.do and a.do[0]=='timer' for a in ask(text)))
class Levels(unittest.TestCase):
    def test_volume(self):
        for text,do in {'volume 40':('volume',40),'vol 40':('volume',40),'volume 40%':('volume',40),'set volume to 40':('volume',40),'set the volume to 40 percent':('volume',40),'sound 40':('volume',40),'volume 0':('volume',0),'volume max':('volume',100),'volume up':('volume.by',10),
                'louder':('volume.by',10),'quieter':('volume.by',-10),'volume down':('volume.by',-10),'mute':('mute',True),'unmute':('mute',False),'turn volume down':('volume.by',-10)}.items():
            with self.subTest(text):self.assertEqual(first(text),do)
    def test_brightness(self):
        for text,do in {'brightness 60':('light',60),'set brightness to 60%':('light',60),'brighter':('light.by',10),'dimmer':('light.by',-10),'brightness down':('light.by',-10)}.items():
            with self.subTest(text):self.assertEqual(first(text),do)
    def test_other_words(self):
        for text,do in {'volume +10':('volume.by',10),'volume -20':('volume.by',-20),'volume up 20':('volume.by',20),'volume down 5':('volume.by',-5),'max volume':('volume',100),'full volume':('volume',100),'lower the volume':('volume.by',-10),'raise volume':('volume.by',10),'increase the volume by 20':('volume.by',20),
                'decrease volume':('volume.by',-10),'brightness up 20':('light.by',20),'lower brightness':('light.by',-10),'max brightness':('light',100),'turn the volume down by 15%':('volume.by',-15)}.items():
            with self.subTest(text):self.assertEqual(first(text),do)
        self.assertEqual(ask('volume up 20')[0].note,'20% more');self.assertEqual(ask('volume -20')[0].note,'20% less')
    def test_too_much(self):self.assertEqual(first('volume 400'),('volume',100));self.assertEqual(first('brightness 101'),('light',100))
class Sums(unittest.TestCase):
    def test_sums(self):
        for text,out in {'2+2':'4','12*45':'540','12 x 45':'540','12 × 45':'540','100/8':'12.5','100 ÷ 8':'12.5','0.1+0.2':'0.3','15% of 240':'36','240 + 15%':'276','240 - 15%':'204','2^10':'1024','2**10':'1024','(3+4)*5':'35','-5+3':'-2','sqrt(81)':'9','sqrt 81':'9','√81':'9',
                '1,200*3':'3600','1,00,000+1':'100001','1,5+2':'3.5','10/3':'3.3333333333','=5*5':'25','5*5=':'25','12*45+':'540','2(3+4)':'14','pi*2':'6.2831853072','7-3':'4','1e3+1':'1001','20 percent of 50':'10','1.50*2':'3'}.items():
            with self.subTest(text):self.assertEqual(first(text),('copy',out))
    def test_shown_with_groups(self):self.assertEqual(ask('1500*2000')[0].title,'= 3,000,000')
    def test_not_a_sum(self):
        for text in ('5','15%','7-zip','hello','12 apples + 3','+','()','-','2 2'):
            with self.subTest(text):self.assertFalse(any(a.do and a.do[0]=='copy' for a in ask(text)))
    def test_nothing_hangs_or_breaks(self):
        import time;t=time.time()
        for text in ('9^9^9','9**9**9**9','2^100000000','1/0','0^-1','sqrt(-1)','('*400+'1','1+'*3000+'1','9'*5000+'+1','1e999999+1','(-8)^0.5','%'*50,'1'+'%'*500+'+1','((((','2^^2'):
            with self.subTest(text[:20]):self.assertFalse(any(a.do and a.do[0]=='copy' and len(a.do[1])>60 for a in ask(text)))
        self.assertLess(time.time()-t,2)
    def test_large_ones(self):
        for text,out in {'2^200':'1.6069380443e60','10^40':'1e40','1e30*1e12':'1e42','10^21':'1e21','2^64':'18446744073709551616','1e20+1':'100000000000000000001','3*10^45':'3e45','10^-30*5':'0.000000000000000000000000000005'}.items():
            with self.subTest(text):self.assertEqual(first(text),('copy',out))
    def test_as_people_type_them(self):
        for text,out in {'5+5?':'10','$20+5':'25','₹1,00,000 + 18%':'118000','€10*3':'30','what is 5+5':'10','5+5 =':'10'}.items():
            with self.subTest(text):self.assertEqual(first(text),('copy',out))
    def test_no_answer(self):a=ask('1/0')[0];self.assertIsNone(a.do);self.assertIn('0',a.title)
class Opening(unittest.TestCase):
    def test_apps(self):
        for text,id in {'open spotify':'spotify','spotify':'spotify','launch Spotify':'spotify','start spotify':'spotify','run spotify':'spotify','spo':'spotify','chrome':'chrome','open code':'code','visual studio code':'code','studio code':'code','vsc':'code','notepad':'notepad','notepad++':'npp',
                '7-zip':'7z','word':'word','open calc':'calc','spotfy':'spotify','open the calculator':'calc','python':'py','putty':'putty'}.items():
            with self.subTest(text):self.assertEqual(first(text),('open',id))
    def test_leftovers_wait_until_asked(self):
        self.assertNotIn(('open','un'),[a.do for a in ask('putty')]);self.assertIn(('open','un'),[a.do for a in ask('uninstall putty')]);self.assertIn(('open','pgdoc'),[a.do for a in ask('postgresql documentation')])
    def test_folders_and_addresses(self):
        self.assertEqual(first('open downloads'),('folder','Downloads'));self.assertEqual(first('open youtube.com'),('web','https://youtube.com'));self.assertEqual(first('https://example.org/a?b=1'),('web','https://example.org/a?b=1'));self.assertEqual(first('www.example.org'),('web','https://www.example.org'))
        for text in ('open file:///c:/windows','open javascript:alert(1)','open ms-settings:x','report.docx','open \\\\server\\share'):
            with self.subTest(text):self.assertFalse(any(a.do and a.do[0]=='web' for a in ask(text)))
    def test_own_pages(self):
        self.assertEqual(first('weather'),('page','Weather'));self.assertEqual(first('show clipboard'),('page','Clipboard'));self.assertEqual(first('open tasks'),('page','Tasks'));self.assertEqual(first('music'),('page','Home'));self.assertEqual(first('planner'),('planner',))
        self.assertIn(('open','cal'),[a.do for a in ask('calendar')]);self.assertIn(('page','Calendar'),[a.do for a in ask('calendar')])
    def test_an_app_by_its_whole_name_comes_first(self):
        own=[*APPS,('Photos','photos'),('Claude','claude'),('Codex','codex'),('Task Manager','taskmgr'),('Phone Link','phone')]
        for text,id in {'photos':'photos','claude':'claude','codex':'codex','task manager':'taskmgr','note pad':'notepad','open photos':'photos','word pad':'wordpad'}.items():
            with self.subTest(text):self.assertEqual(first(text,apps=own),('open',id))
        self.assertEqual(first('claude'),('page','AI usage'))
    def test_what_may_change_when_the_apps_are_known(self):
        """Before the list of programs is there, only words that no program can take over count as certain."""
        for text in ('task manager','note pad','claude','photos','task buy milk'):
            with self.subTest(text):self.assertFalse(any(a.sure and a.score>command.FIRM for a in ask(text,apps=())))
        for text in ('timer 10','volume 40','2+2','weather','remind me to call Mum tomorrow at 5','open youtube.com','settings'):
            with self.subTest(text):self.assertGreater(ask(text,apps=())[0].score,command.FIRM)
    def test_plain_addresses(self):
        self.assertEqual(first('youtube.com'),('web','https://youtube.com'));self.assertEqual(first('bbc.co.uk/news'),('web','https://bbc.co.uk/news'))
        for text in ('main.rs','notes.txt','e.g','setup.py','3.5'):
            with self.subTest(text):self.assertFalse(any(a.do and a.do[0]=='web' for a in ask(text)))
    def test_every_line_has_an_icon(self):
        import symbols
        for text in ('spotify','timer 10','stop timer','volume 40','mute','unmute','brightness 60','2+2','1/0','open downloads','open youtube.com','settings','copy text','planner','next','play','pause','previous','keep awake','task a','note a',*command.PAGES,'companion','year','photos','lyrics'):
            for a in ask(text,playing=True,timer=('running',60)):
                with self.subTest(text+': '+a.title):self.assertTrue(isinstance(a.icon,tuple) or a.icon in symbols.paths,a.icon)
    def test_settings(self):self.assertEqual(first('settings'),('settings',''));self.assertIn(('settings','theme'),[a.do for a in ask('theme')]);self.assertEqual(first('settings theme'),('settings','theme'));self.assertIn('Drift',titles('sound settings')[0])
class Everyday(unittest.TestCase):
    def test_tasks(self):
        a=ask('remind me to call Mum tomorrow at 5')[0];self.assertEqual(a.do,('task','call Mum tomorrow at 5'));self.assertIn('Call Mum',a.title);self.assertIn('omorrow',a.note);self.assertFalse(a.note.endswith('.'))
        self.assertEqual(first('task buy milk'),('task','buy milk'));self.assertEqual(first('add task buy milk'),('task','buy milk'));self.assertEqual(first('gym every monday at 7am'),('task','gym every monday at 7am'));self.assertEqual(first('note the blue door'),('note','the blue door'))
    def test_reminders_ring(self):
        """However it is said, the time is a time and the name is what to do."""
        for text,title in {'remind me in 10 minutes':'Reminder','remind me tomorrow':'Reminder','remind me at 7pm':'Reminder','remind me at 5 to call mum':'Call mum','remind me in 10 minutes to check the oven':'Check the oven','remind me tomorrow at 9 to pay rent':'Pay rent',
                'remind me every monday to water plants':'Water plants','remind me tomorrow to go to the bank':'Go to the bank','remind me to go to the bank tomorrow':'Go to the bank','remind me to check the oven in 10 minutes':'Check the oven','remind me about the oven in 10 minutes':'The oven'}.items():
            with self.subTest(text):
                a=ask(text)[0];made=year.made(a.do[1],NOW);self.assertEqual(a.title,'Add a task: '+title);self.assertTrue(a.note);self.assertEqual(made[0],title);self.assertGreater(made[1],NOW.timestamp())
    def test_music(self):
        self.assertIsNone(first('pause'));self.assertEqual(first('pause',playing=True),('music','play'));self.assertEqual(first('play',playing=False),('music','play'));self.assertEqual(first('next song',playing=True),('music','next'));self.assertEqual(first('previous',playing=True),('music','previous'))
    def test_start_music(self):self.assertEqual(first('start music',playing=False),('music','play'));self.assertEqual(first('play the song',playing=False),('music','play'));self.assertNotEqual(first('start',playing=False),('music','play'))
    def test_awake(self):self.assertEqual(first('keep awake'),('awake',-1));self.assertEqual(first('keep awake for 2 hours'),('awake',120));self.assertEqual(first('stop keeping awake'),('awake',0));self.assertEqual(first('copy text'),('snip',))
    def test_nothing_fits(self):
        rows=ask('qwertyuiop');self.assertEqual([a.do for a in rows],[('task','qwertyuiop')]);self.assertFalse(rows[0].sure);self.assertTrue(rows[0].note);self.assertTrue(all(a.sure for a in ask('spotify')))
    def test_empty(self):self.assertEqual(ask(''),[]);self.assertEqual(ask('   '),[])
    def test_never_too_many(self):
        for text in ('a','s','o','open','open ','e','t','1','no'):
            with self.subTest(text):self.assertLessEqual(len(ask(text)),command.MOST)
    def test_any_text_is_safe(self):
        import random;r=random.Random(7);words='open timer volume 40 % + - * ( ) spotify every monday at 7am \u2066 \U0001f600 \u00df \u0130 \x00 , . : / \\ remind me to note task ^ sqrt = 1e9 half an hour'.split(' ')
        for _ in range(1500):
            text=' '.join(r.choice(words) for _ in range(r.randint(1,9)));rows=ask(text)
            self.assertLessEqual(len(rows),command.MOST);self.assertTrue(all(isinstance(a.title,str) and a.title for a in rows),text)
    def test_examples_work(self):
        for text,_,_ in command.examples(APPS):
            with self.subTest(text):self.assertTrue(ask(text) and ask(text)[0].do and ask(text)[0].sure)
if __name__=='__main__':unittest.main()
