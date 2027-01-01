"""What time it is somewhere else, for the command box. Qt knows the zones and their summer time, so nothing is asked from the internet."""
import re,unicodedata,difflib,functools,datetime as dt
from types import SimpleNamespace
from PySide6.QtCore import QTimeZone,QDateTime,QDate,QTime,QLocale
# Large cities without a zone of their own name. The zones bring some 400 more.
def spread(text):return {n.strip():z for line in text.strip().splitlines() for z,_,names in [line.strip().partition(': ')] for n in names.split(',')}
CITIES=spread("""
Asia/Kolkata: Mumbai,Delhi,New Delhi,Bengaluru,Bangalore,Chennai,Hyderabad,Pune,Ahmedabad,Jaipur,Kochi,Coimbatore,Surat,Lucknow,Nagpur,Indore,Bhopal,Madurai,Mysuru,Mysore,Noida,Gurgaon,Gurugram,Chandigarh,Visakhapatnam,Thiruvananthapuram,Trivandrum,Patna
Asia/Karachi: Lahore,Islamabad,Rawalpindi,Faisalabad,Peshawar
Asia/Dhaka: Chittagong,Chattogram
Asia/Colombo: Kandy
Asia/Kathmandu: Kathmandu,Pokhara
Asia/Shanghai: Beijing,Shanghai,Shenzhen,Guangzhou,Chengdu,Wuhan,Hangzhou,Nanjing,Tianjin,Xian,Suzhou,Chongqing
Asia/Taipei: Kaohsiung,Taichung
Asia/Tokyo: Osaka,Kyoto,Nagoya,Sapporo,Fukuoka,Yokohama,Kobe,Hiroshima,Okinawa
Asia/Seoul: Busan,Incheon,Daegu,Jeju
Asia/Ho_Chi_Minh: Hanoi,Saigon,Da Nang
Asia/Bangkok: Phuket,Chiang Mai,Pattaya
Asia/Kuala_Lumpur: Penang,Johor Bahru
Asia/Jakarta: Surabaya,Bandung,Medan
Asia/Makassar: Bali,Denpasar
Asia/Manila: Cebu,Davao
Asia/Yangon: Yangon,Mandalay
Asia/Phnom_Penh: Siem Reap
Asia/Dubai: Abu Dhabi,Sharjah,Ajman
Asia/Riyadh: Mecca,Medina,Jeddah,Dammam
Asia/Qatar: Doha
Asia/Jerusalem: Tel Aviv,Haifa
Asia/Baghdad: Basra,Erbil
Asia/Tehran: Isfahan,Shiraz,Mashhad
America/New_York: New York,New York City,NYC,Washington,Washington DC,Boston,Miami,Atlanta,Philadelphia,Orlando,Charlotte,Pittsburgh,Tampa,Cleveland,Columbus,Cincinnati,Baltimore,Raleigh,Buffalo,Jacksonville,Brooklyn,Manhattan
America/Chicago: Chicago,Houston,Dallas,Austin,San Antonio,New Orleans,Nashville,Minneapolis,Saint Louis,St Louis,Kansas City,Milwaukee,Memphis,Oklahoma City
America/Denver: Salt Lake City,Albuquerque,El Paso
America/Phoenix: Tucson
America/Los_Angeles: Los Angeles,San Francisco,Seattle,San Diego,Las Vegas,San Jose,Silicon Valley,Portland,Oakland,Sacramento,Hollywood
America/Toronto: Montreal,Ottawa
America/Edmonton: Calgary
America/Puerto_Rico: San Juan
America/Port_of_Spain: Trinidad,Tobago
America/Mexico_City: Guadalajara,Puebla
America/Cancun: Cancún
America/Sao_Paulo: São Paulo,Rio de Janeiro,Brasilia,Porto Alegre,Belo Horizonte,Curitiba,Florianópolis
America/Bahia: Salvador
America/Argentina/Buenos_Aires: Buenos Aires,Rosario
America/Bogota: Medellin,Cali,Cartagena
America/Lima: Cusco,Arequipa
America/Santiago: Valparaiso
America/Guayaquil: Quito
America/Caracas: Maracaibo
Europe/London: London,Manchester,Birmingham,Liverpool,Edinburgh,Glasgow,Cardiff,Leeds,Bristol,Sheffield,Nottingham,Newcastle,Oxford,Cambridge,Aberdeen
Europe/Dublin: Cork,Galway
Europe/Berlin: Berlin,Munich,Hamburg,Frankfurt,Cologne,Stuttgart,Düsseldorf,Leipzig,Dresden,Nuremberg,Hanover,Bremen,Dortmund,Essen,Bonn
Europe/Paris: Paris,Lyon,Marseille,Nice,Toulouse,Bordeaux,Lille,Strasbourg,Nantes,Cannes
Europe/Madrid: Madrid,Barcelona,Valencia,Seville,Granada,Palma,Mallorca,Malaga,Bilbao,Ibiza,Zaragoza,Alicante
Atlantic/Canary: Canary Islands,Tenerife
Europe/Lisbon: Porto
Europe/Rome: Rome,Roma,Milan,Naples,Venice,Florence,Turin,Bologna,Palermo,Verona,Genoa,Pisa,Sicily,Sardinia
Europe/Zurich: Zürich,Geneva,Basel,Bern,Lausanne,Lucerne
Europe/Vienna: Salzburg,Graz,Innsbruck
Europe/Amsterdam: The Hague,Rotterdam,Utrecht,Eindhoven
Europe/Brussels: Antwerp,Ghent,Bruges
Europe/Stockholm: Gothenburg,Malmö
Europe/Oslo: Bergen,Trondheim,Stavanger
Europe/Copenhagen: Aarhus
Europe/Warsaw: Krakow,Gdansk,Wroclaw,Poznan
Europe/Prague: Brno
Europe/Kyiv: Kiev,Lviv,Odesa,Odessa,Kharkiv,Dnipro
Europe/Athens: Thessaloniki,Crete,Santorini
Europe/Moscow: St Petersburg,Saint Petersburg,Sochi,Kazan
Europe/Istanbul: Ankara,Izmir,Antalya,Bursa
Africa/Cairo: Alexandria,Giza,Luxor,Sharm el Sheikh
Africa/Johannesburg: Cape Town,Durban,Pretoria
Africa/Lagos: Abuja,Kano,Ibadan
Africa/Nairobi: Mombasa
Africa/Accra: Kumasi
Africa/Dar_es_Salaam: Zanzibar
Africa/Casablanca: Marrakesh,Marrakech,Rabat,Fez,Tangier
Australia/Sydney: Canberra
Australia/Brisbane: Gold Coast,Cairns
Pacific/Auckland: Wellington,Christchurch,Queenstown
UTC: UTC,GMT""")
# Parts of a country, and countries whose first zone is not where most people live.
STATES=spread("""
America/New_York: Florida,Maine,Ohio,New Jersey,Pennsylvania,Virginia,West Virginia,North Carolina,South Carolina,Massachusetts,Connecticut,Maryland,Vermont,New Hampshire,Rhode Island,Delaware
America/Detroit: Michigan
America/Indiana/Indianapolis: Indiana
America/Chicago: Texas,Illinois,Wisconsin,Minnesota,Iowa,Missouri,Arkansas,Louisiana,Mississippi,Alabama,Oklahoma
America/Denver: Colorado,Utah,New Mexico,Montana,Wyoming
America/Phoenix: Arizona
America/Los_Angeles: California,Nevada,Oregon,Washington State
Pacific/Honolulu: Hawaii
America/Anchorage: Alaska
America/Toronto: Ontario,Quebec
America/Vancouver: British Columbia
America/Edmonton: Alberta
America/Winnipeg: Manitoba
America/Halifax: Nova Scotia
Europe/London: England,Scotland,Wales,Northern Ireland
Asia/Kolkata: Goa,Kerala,Tamil Nadu,Karnataka,Maharashtra,Gujarat
Australia/Sydney: New South Wales
Australia/Melbourne: Victoria
Australia/Brisbane: Queensland
Australia/Perth: Western Australia
Australia/Adelaide: South Australia
Australia/Darwin: Northern Territory
Australia/Hobart: Tasmania
Europe/Madrid: Spain
Europe/Lisbon: Portugal
Europe/Kyiv: Ukraine
Europe/Istanbul: Turkey
Asia/Shanghai: China
Asia/Ulaanbaatar: Mongolia
America/Nuuk: Greenland
America/Santiago: Chile
America/Guayaquil: Ecuador
Pacific/Auckland: New Zealand
Pacific/Port_Moresby: Papua New Guinea
Pacific/Tarawa: Kiribati
Pacific/Tahiti: French Polynesia
Pacific/Pohnpei: Micronesia""")
# Countries with more than one time: where most of their people live.
WIDE={'United States':[('New York','America/New_York'),('Chicago','America/Chicago'),('Denver','America/Denver'),('Los Angeles','America/Los_Angeles')],'Canada':[('Toronto','America/Toronto'),('Vancouver','America/Vancouver'),('Winnipeg','America/Winnipeg'),('Halifax','America/Halifax')],
    'Australia':[('Sydney','Australia/Sydney'),('Brisbane','Australia/Brisbane'),('Adelaide','Australia/Adelaide'),('Perth','Australia/Perth')],'Russia':[('Moscow','Europe/Moscow'),('Yekaterinburg','Asia/Yekaterinburg'),('Novosibirsk','Asia/Novosibirsk'),('Vladivostok','Asia/Vladivostok')],
    'Brazil':[('São Paulo','America/Sao_Paulo'),('Manaus','America/Manaus')],'Indonesia':[('Jakarta','Asia/Jakarta'),('Bali','Asia/Makassar')],'Mexico':[('Mexico City','America/Mexico_City'),('Cancún','America/Cancun'),('Tijuana','America/Tijuana')]}
ALIASES={'new england':'Boston','new guinea':'Papua New Guinea','east timor':'Timor-Leste','central europe':'Berlin','central european':'Berlin','ny':'New York','burma':'Myanmar','usa':'United States','us':'United States','america':'United States','united states of america':'United States','uk':'United Kingdom','britain':'United Kingdom','great britain':'United Kingdom','uae':'United Arab Emirates','emirates':'United Arab Emirates','holland':'Netherlands','korea':'South Korea','czech republic':'Czechia',
    'est':'New York','edt':'New York','et':'New York','eastern':'New York','cst':'Chicago','cdt':'Chicago','ct':'Chicago','central':'Chicago','mst':'Denver','mdt':'Denver','mt':'Denver','mountain':'Denver','pst':'Los Angeles','pdt':'Los Angeles','pt':'Los Angeles','pacific':'Los Angeles','la':'Los Angeles','sf':'San Francisco','ist':'India','bst':'London','cet':'Berlin','cest':'Berlin','jst':'Tokyo','kst':'Seoul','sgt':'Singapore','aest':'Sydney','aedt':'Sydney'}
ARTICLE={'United States','United Kingdom','United Arab Emirates','Netherlands','Philippines','Maldives','Bahamas','Gambia','Dominican Republic','Seychelles','Solomon Islands','Marshall Islands','Cook Islands','Cayman Islands','Faroe Islands','Falkland Islands'}
def fold(t):return ' '.join(re.sub(r'[^\w ]+',' ',''.join(c for c in unicodedata.normalize('NFD',t.casefold().replace('.','')) if not unicodedata.combining(c)).replace('ø','o').replace('ł','l')).split()).removeprefix('the ')
def known(words):key=fold(words);return fold(ALIASES.get(key,key))
def zone(id):return QTimeZone(id) if isinstance(id,int) else QTimeZone(id.encode())
@functools.lru_cache(1)
def index():
    """Every name, as people may write it: how it is shown, and its zones. And for each country or part of one all the zones in it."""
    text=lambda a:bytes(a.data()).decode('ascii','ignore');lands={fold(a):{z} for a,z in STATES.items()}
    out={fold(a):(a,[(a,z)]) for a,z in {**CITIES,**STATES}.items()};out.update({fold(a):(a,b) for a,b in WIDE.items()})
    for id in map(text,QTimeZone.availableTimeZoneIds()):
        area,_,rest=id.partition('/');name=rest.split('/')[-1].replace('_',' ')
        if rest and area not in ('Etc','SystemV','US','Brazil','Mexico','Chile','Canada') and not rest.startswith(('Indiana/','Kentucky/','North_Dakota/')) and re.fullmatch(r'[^\d]{3,}',name):out.setdefault(fold(name),(name,[(name,id)]))
    for land in QLocale.Country:
        ids=[text(a) for a in QTimeZone.availableTimeZoneIds(land)] if land.name not in ('AnyCountry','AnyTerritory','World','Europe','LatinAmerica','LastCountry','LastTerritory','Antarctica','UnitedStatesOutlyingIslands','UnitedStatesMinorOutlyingIslands') else []
        if ids:name=QLocale.territoryToString(land).split(' (')[0];out.setdefault(fold(name),(name,[(name,ids[0])]));lands.setdefault(fold(name),set()).update(ids)
    return out,lands
def find(words,exact=False):
    """The places somebody means, as a list of (name, zone), and whether that is certain. exact: only a name that is fully there."""
    if m:=re.fullmatch(r'(utc|gmt) ?([+\-−–]) ?(\d{1,2})(?::?([0-5]\d))?',words.casefold().strip()):
        secs=int(m[3])*3600+int(m[4] or 0)*60;minus=m[2]!='+';return ([(f"{m[1].upper()}{'-' if minus else '+'}{int(m[3])}{':'+m[4] if m[4] else ''}",-secs if minus else secs)] if secs<=14*3600 else []),True
    every,lands=index();key=known(words)
    if key in every:return every[key][1],True
    if exact:return [],True
    w=fold(words).split();comma=',' in words
    for a,b in [(known(words.partition(',')[0]),known(words.partition(',')[2]))] if comma else [(known(' '.join(w[:n])),known(' '.join(w[n:]))) for n in range(1,len(w))]:
        if b in lands or b in map(fold,WIDE):   # Paris, France is in France. For Paris, Texas the time of Texas is the better answer.
            if a in every and {z for _,z in every[a][1]}&(lands.get(b) or set()):return every[a][1],True
            return every[b][1],comma or a in every
    if len(key)>2:
        seen=[];[seen.append(b) for a,(_,places) in every.items() if a.startswith(key) for b in places[:1] if not any(b[1]==z and b[0].startswith(n) for n,z in seen)]
        if seen:return seen[:4],False
        close=difflib.get_close_matches(key,every,1,.8)
        if close:return every[close[0]][1],False
    return [],False
def long(secs):
    h,m=divmod(round(secs/60),60);return ' '.join(f"{n} {w}{'s'*(n!=1)}" for n,w in ((h,'hour'),(m,'minute')) if n)
ask=re.compile(r"(?:(?:what(?:.s| is|s)? (?:the )?)?(?:current |local )?time(?: is it)?(?: right)?(?: now)?|what time is it(?: right)?(?: now)?) (?:in|at) (.+?)(?: right)?(?: now)?")
def rows(s,now,o,home=None):
    """The lines for a question like: time in London."""
    from core import clocktext
    o={**o,'ampm':True}   # Here one sees whether it is morning. Elsewhere nobody does.
    m=ask.fullmatch(s);named=m[1] if m else None
    if not m and not (m:=re.fullmatch(r'(?:current |local )?time (?:for )?(.+)|(.+?) time(?: now)?',s)):return []
    if named and not named[0].isalpha():return []
    places,certain=find(named or m[1] or m[2],not named)
    line=lambda score,title,do,note,sure:SimpleNamespace(score=score,title=title,do=do,icon='Clock',note=note,sure=sure)
    if not places:return [line(120,f'Drift knows no time for “{named[:40]}”',None,'Try the country or a larger city nearby',False)] if named and len(named)>2 else []
    here=zone(home) if home else QTimeZone.systemTimeZone();at=QDateTime(QDate(now.year,now.month,now.day),QTime(now.hour,now.minute,now.second),here);out=[]
    for n,(name,id) in enumerate(places):
        z=zone(id)
        if not z.isValid():continue
        there=at.toTimeZone(z);day=there.date().toPython();t=dt.datetime.combine(day,there.time().toPython());gap=there.offsetFromUtc()-at.offsetFromUtc();title=f"{clocktext(o,t,False)} in {'the '*(name in ARTICLE)}{name}"
        when={-2:'The day before yesterday',-1:'Yesterday',0:'Today',1:'Tomorrow',2:'The day after tomorrow'}.get((day-now.date()).days,'');what=f"{long(abs(gap))} {'ahead of' if gap>0 else 'behind'} you" if gap else 'The same time as here'
        out.append(line(120-n/10,title,('copy',title),f"{'' if certain else f'Did you mean {name}?  ·  '}{when+', ' if when else ''}{'Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split()[day.weekday()]}  ·  {what}",certain))
    return out
