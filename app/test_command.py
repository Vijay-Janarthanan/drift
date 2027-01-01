"""What the command box understands. No windows here."""
import datetime as dt,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import command,year
from core import defaults
NOW=dt.datetime(2026,12,26,21,53)
APPS=[('Spotify','spotify'),('Google Chrome','chrome'),('Visual Studio Code','code'),('Visual Studio Installer','vsi'),('Calculator','calc'),('Calendar','cal'),('Notepad','notepad'),('Notepad++','npp'),
    ('7-Zip File Manager','7z'),('Timer Plus','tp'),('Python 3.12 (64-bit)','py'),('PostgreSQL documentation','pgdoc'),('Uninstall PuTTY','un'),('PuTTY','putty'),('Word','word'),('WordPad','wordpad')]
def ask(text,**more):return command.read(text,**{**dict(apps=APPS,now=NOW,home=None,o=dict(defaults,weather=1),playing=None,timer=None),**more})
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
class Units(unittest.TestCase):
    def test_everyday(self):
        for text,title in {'5 miles in km':'≈ 8.047 km','5 miles to km':'≈ 8.047 km','convert 5 miles to kilometres':'≈ 8.047 km','5mi in km':'≈ 8.047 km','30 C in F':'= 86 °F','30c to f':'= 86 °F','30 °C in °F':'= 86 °F','30 degrees celsius in fahrenheit':'= 86 °F','-40 f in c':'= -40 °C',
                '100 f in c':'≈ 37.78 °C','0 c in k':'= 273.15 K','70 kg in pounds':'≈ 154.32 lb','180 lbs in kg':'≈ 81.65 kg','10 inches in cm':'= 25.4 cm','10 in in cm':'= 25.4 cm','10 in to cm':'= 25.4 cm','25.4 cm in in':'= 10 in','how many km in 5 miles':'≈ 8.047 km','how many kilometers are in a mile':'≈ 1.609 km',
                'a mile in km':'≈ 1.609 km','what is 5 miles in km?':'≈ 8.047 km','how much is 2 cups in ml':'≈ 473.18 ml','1,500 m in km':'= 1.5 km','1,5 km in m':'= 1500 m','1/2 mile in m':'≈ 804.67 m','1 1/2 miles in m':'≈ 2414.02 m','100 km/h in mph':'≈ 62.14 mph','60 mph in kmh':'≈ 96.56 km/h',
                '1200 sq ft in m2':'≈ 111.48 m²','2 acres in square feet':'= 87,120 ft²','1 gb in mb':'= 1000 MB','1 gib in mib':'= 1024 MiB','100 mbps in MB/s':'= 12.5 MB/s','2 kwh in kj':'= 7200 kJ','90 minutes in hours':'= 1.5 h','3 days in hours':'= 72 h','32 psi in bar':'≈ 2.206 bar','150 hp in kw':'≈ 111.85 kW',
                '5 feet 11 inches in cm':'= 180.34 cm',"5'11 in cm":'= 180.34 cm','5\'11" in cm':'= 180.34 cm','5 ft 11 in m':'≈ 1.803 m','5 foot 11 in cm':'= 180.34 cm','11 stone 4 lb in kg':'≈ 71.67 kg','5 miles in miles':'= 5 mi','5k in miles':'≈ 3.107 mi','300 k in c':'= 26.85 °C'}.items():
            with self.subTest(text):a=ask(text)[0];self.assertEqual(a.title,title);self.assertEqual(a.do,('copy',title[2:].replace(',','')));self.assertTrue(a.sure)
    def test_what_a_review_found(self):
        for text,title in {'0,500 l in ml':'= 500 ml','0,250 kg in g':'= 250 g','0,125 km in m':'= 125 m','8 mbps in MB/s':'= 1 MB/s','1000 mbps in gbps':'= 1 Gbps','1 ft/s in ft/s':'= 1 ft/s','24 h in days':'= 1 day','7 days in weeks':'= 1 week','16 cups in gallons':'= 1 US gallon','1 knot in knots':'= 1 knot',
                '6ft2':'≈ 1.88 m','5ft3 in cm':'= 160.02 cm','6ft2 in cm':'= 187.96 cm','6 ft2 in m2':'≈ 0.5574 m²','100 ft2':'≈ 9.29 m²','36 km/h in m/s':'= 10 m/s','20 m/s in km/h':'= 72 km/h','1 knot in km/h':'= 1.852 km/h','1 h 5 in min':'= 65 min',
                '8 Mb in MB':'= 1 MB','8 MB in Mb':'= 64 Mbit','8 mb in kb':'= 8000 KB','8 oz in ml':'≈ 236.59 ml','100 ml in oz':'≈ 3.381 fl oz','8 oz':'≈ 226.8 g'}.items():
            with self.subTest(text):self.assertEqual(ask(text)[0].title,title)
        self.assertEqual(ask('0,500*2')[0].title,'= 1')
        apps=[('4K Video Downloader','4k'),('1C:Enterprise','1c')]
        self.assertEqual(first('4k',apps=apps),('open','4k'));self.assertEqual(first('1c',apps=apps),('open','1c'))
        for text in ('21st','1st','4k'):
            with self.subTest(text):self.assertFalse(any(a.icon=='Sum' for a in ask(text)),titles(text))
    def test_in_two_parts(self):
        """Nobody says 5.906 feet."""
        for text,more in {'180 cm in feet':'5 ft 10.9 in','80 kg in stone':'12 st 8.4 lb','100 minutes in hours':'1 h 40 min','1000 s in minutes':'16 min 40 s'}.items():
            with self.subTest(text):self.assertEqual(ask(text)[1].title,'= '+more if '.' not in more else '≈ '+more);self.assertEqual(ask(text)[1].do,('copy',more))
        for text in ('6 inches in feet','2 yards in feet','183 cm in inches','5279.99 ft in feet'):
            with self.subTest(text):self.assertFalse(any('60 min' in a or '12 in' in a for a in titles(text)),titles(text))
        self.assertEqual(titles('71.9999 inches in feet'),['≈ 6 ft'])
    def test_without_a_target(self):
        for text,title in {'5 miles':'≈ 8.047 km','30 c':'= 86 °F','72 f':'≈ 22.22 °C','180 cm':'≈ 5.906 ft','70 kg':'≈ 154.32 lb','5 miles in':'≈ 8.047 km','30 C to':'= 86 °F'}.items():
            with self.subTest(text):self.assertEqual(ask(text)[0].title,title)
        for text in ('10 m','10 min','10 s','2 h'):
            with self.subTest(text):self.assertEqual(first(text)[0],'timer')
    def test_what_does_not_fit(self):
        a=ask('5 kg in km')[0];self.assertIsNone(a.do);self.assertIn('kg',a.title);self.assertIn('km',a.title);self.assertIsNone(ask('-500 c in f')[0].do)
        for text in ('5 kg in','5 miles in k'):   # Somebody still types.
            with self.subTest(text):self.assertFalse(any('cannot' in a for a in titles(text)),titles(text))
    def test_words_stay_words(self):
        for text in ('meet in k','open c','call mum in 5 minutes','remind me in 10 minutes to stretch','c','f','in','to','miles','feet','5','7 zip','timer 5 in','notes in word','a c','buy 2 cups in town','3 g phone'):
            with self.subTest(text):self.assertFalse(any(a.icon=='Sum' for a in ask(text)),titles(text))
    def test_extremes(self):
        for text in ('1 mm in light years','999999999999999999999999 km in mm','0 miles in km','0.000001 g in kg','1/0 miles in km','1e300 km in mm','9'*300+' km in m','5 '*100+'miles in km',"5'"*40+' in cm'):
            with self.subTest(text[:30]):
                for a in ask(text):self.assertTrue(a.icon!='Sum' or len(a.title)<90,a.title)
        self.assertEqual(ask('0 miles in km')[0].title,'= 0 km')
class Places(unittest.TestCase):
    """What time it is elsewhere. NOW is read as the time of a computer in Berlin."""
    def at(self,text,**more):return ask(text,**{**dict(home='Europe/Berlin',o=dict(defaults,clock24=False,ampm=True)),**more})
    def test_cities(self):
        for text,title in {'time in London':'8:53 PM in London','what time is it in new york?':'3:53 PM in New York','time in tokyo':'5:53 AM in Tokyo','tokyo time':'5:53 AM in Tokyo','current time in Chennai':'2:23 AM in Chennai','time in india':'2:23 AM in India','time in san francisco':'12:53 PM in San Francisco',
                'what is the time in dubai':'12:53 AM in Dubai','time in UK':'8:53 PM in the United Kingdom','time in germany':'9:53 PM in Germany','time in são paulo':'5:53 PM in São Paulo','time in sao paulo':'5:53 PM in São Paulo','time in utc':'8:53 PM in UTC','time in kathmandu':'2:38 AM in Kathmandu',"what's the time in Paris":'9:53 PM in Paris','time london':'8:53 PM in London','time in ny':'3:53 PM in New York','time in burma':'3:23 AM in Myanmar'}.items():
            with self.subTest(text):a=self.at(text)[0];self.assertEqual(a.title,title);self.assertEqual(a.icon,'Clock');self.assertEqual(a.do,('copy',title))
    def test_the_day_and_the_difference(self):
        for text,note in {'time in tokyo':'Tomorrow, Sunday  ·  8 hours ahead of you','time in london':'Today, Saturday  ·  1 hour behind you','time in paris':'Today, Saturday  ·  The same time as here','time in india':'Tomorrow, Sunday  ·  4 hours 30 minutes ahead of you'}.items():
            with self.subTest(text):self.assertEqual(self.at(text)[0].note,note)
        self.assertTrue(ask('time in honolulu',home='Pacific/Auckland')[0].note.startswith('Yesterday, Friday'))
    def test_the_way_the_clock_is_set(self):self.assertEqual(self.at('time in london',o=dict(defaults,clock24=True))[0].title,'20:53 in London');self.assertEqual(self.at('time in london',o=dict(defaults,clock24=False,ampm=False))[0].title,'8:53 PM in London')   # Elsewhere nobody can guess whether it is morning.
    def test_summer(self):self.assertTrue(self.at('time in new york',now=dt.datetime(2027,3,20,12))[0].title.startswith('7:00 AM'));self.assertTrue(self.at('time in new york',now=dt.datetime(2027,7,1,12))[0].title.startswith('6:00 AM'))
    def test_large_countries(self):
        rows=self.at('time in usa');self.assertGreaterEqual(len(rows),3);self.assertIn('New York',rows[0].title);self.assertTrue(any('Los Angeles' in a.title for a in rows));self.assertTrue(all(a.icon=='Clock' for a in rows[:4]))
        for a in ('australia','canada','russia','brazil','indonesia','mexico'):
            with self.subTest(a):self.assertGreater(len({b.title[:8] for b in self.at('time in '+a)}),1)
    def test_still_typing(self):self.assertTrue(any('London' in a for a in [b.title for b in self.at('time in lond')]));self.assertIn('London',self.at('time in londn')[0].title)
    def test_unknown(self):
        rows=self.at('time in xyzzyville');self.assertIsNone(rows[0].do);self.assertEqual(rows[0].icon,'Clock');self.assertFalse(rows[0].sure);self.assertEqual(rows[1].do[0],'task')
        for text in ('time in court','time at work'):
            with self.subTest(text):self.assertTrue(any(a.do and a.do[0]=='task' for a in self.at(text)))
        for text in ('time in l','time in lo'):
            with self.subTest(text):self.assertFalse(any('knows no' in a.title for a in self.at(text)))
    def test_a_guess_says_so(self):
        for text,name in {'time in londn':'London','time in lond':'London','time in tokio':'Tokyo'}.items():
            with self.subTest(text):a=next(a for a in self.at(text) if name in a.title);self.assertFalse(a.sure);self.assertTrue(a.note.startswith(f'Did you mean {name}?'),a.note)
        self.assertTrue(self.at('time in london')[0].sure)
        self.assertEqual(sum('New York' in a.title for a in self.at('time in new y')),1)
    def test_two_part_names(self):
        for text,title in {'time in portland, maine':'3:53 PM in Maine','time in portland, oregon':'12:53 PM in Portland','time in paris, texas':'2:53 PM in Texas','time in london, ontario':'3:53 PM in Ontario','time in san jose, costa rica':'2:53 PM in Costa Rica','time in hyderabad, pakistan':'1:53 AM in Pakistan','time in hyderabad india':'2:23 AM in Hyderabad',
                'time in washington state':'12:53 PM in Washington State','time in washington dc':'3:53 PM in Washington DC','time in porto alegre':'5:53 PM in Porto Alegre','time in georgia, usa':'3:53 PM in New York','time in new south wales':'7:53 AM in New South Wales','time in new england':'3:53 PM in Boston','time in new jersey':'3:53 PM in New Jersey',
                'time in london, england':'8:53 PM in London','time in toronto canada':'3:53 PM in Toronto','time in central europe':'9:53 PM in Berlin','time in utc+5':'1:53 AM in UTC+5','time in gmt-8':'12:53 PM in GMT-8','time in utc +5:30':'2:23 AM in UTC+5:30'}.items():
            with self.subTest(text):self.assertEqual(self.at(text)[0].title,title)
        for text in ('time in birmingham, al','time in london tomorrow','time in utc+99'):
            with self.subTest(text):self.assertFalse(any(a.sure and a.icon=='Clock' for a in self.at(text)),[a.title for a in self.at(text)])
    def test_cities_that_look_like_others(self):
        for name,time_ in {'Oakland':'12:53 PM','Haifa':'10:53 PM','Sochi':'11:53 PM','Ajman':'12:53 AM','Granada':'9:53 PM','Palma':'9:53 PM','Saint Louis':'2:53 PM','St. Louis':'2:53 PM','Nice':'9:53 PM','Bergen':'9:53 PM','Roma':'9:53 PM','Cali':'3:53 PM','Kano':'9:53 PM','Cambridge':'8:53 PM','Salvador':'5:53 PM','San Juan':'4:53 PM',
                'Papua New Guinea':'6:53 AM','Kiribati':'8:53 AM','French Polynesia':'10:53 AM','Sapporo':'5:53 AM','Wuhan':'4:53 AM','Guadalajara':'2:53 PM','Arizona':'1:53 PM'}.items():
            with self.subTest(name):a=self.at('time in '+name)[0];self.assertTrue(a.sure);self.assertTrue(a.title.startswith(time_+' in '),a.title);self.assertEqual(a.title.split(' in ')[1].replace('.',''),name.replace('.',''))
    def test_two_days_away(self):
        for home,there in (('Pacific/Kiritimati','pago pago'),('Pacific/Pago_Pago','kiritimati'),('Pacific/Midway','chatham')):
            notes=[ask('time in '+there,home=home,now=dt.datetime(2026,12,26,h,30))[0].note for h in range(24)];self.assertTrue(all(notes));self.assertTrue(any('day after' in a or 'day before' in a for a in notes) or there=='chatham',notes)
        for text in ('add time','nap time','time','timer 5','story time','party time tomorrow at 5','time in','screen time','what time is it'):
            with self.subTest(text):self.assertFalse(any(a.icon=='Clock' for a in self.at(text)),[a.title for a in self.at(text)])
    def test_every_name_has_a_zone(self):
        import zones
        for name,where in {**zones.CITIES,**zones.STATES,**zones.WIDE}.items():
            for z in ([where] if isinstance(where,str) else [b for _,b in where]):
                with self.subTest(name):self.assertTrue(zones.zone(z).isValid(),z)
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
    def test_lock_sleep_and_the_bin(self):
        for do,texts in {('lock',):('lock','lock the computer','lock my pc','lock screen','lock the screen','Lock','lock it'),('sleep',):('sleep','go to sleep','sleep now','put the computer to sleep','put my pc to sleep','computer sleep','sleep computer'),
                ('bin',):('empty the bin','empty bin','empty recycle bin','empty the recycle bin','empty trash','empty the trash','clear the bin')}.items():
            for text in texts:
                with self.subTest(text):a=ask(text)[0];self.assertEqual(a.do,do);self.assertTrue(a.sure and a.title)
        for text in ('let the computer sleep','sleep 8 hours','unlock','lockdown','block','lock the door','asleep','empty','bin','buy a bin','empty the dishwasher','lock the computer room','time to sleep'):
            with self.subTest(text):self.assertFalse(any(a.do and a.do[0] in ('lock','sleep','bin') for a in ask(text)),titles(text))
        self.assertEqual(first('lock',apps=[('Lock','x')]),('lock',))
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
