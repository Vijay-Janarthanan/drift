"""Units for the command box: 5 miles in km, 30 C in F, 5'11 in cm. Nothing here needs the internet."""
import re
from decimal import Decimal as D,localcontext,DecimalException
class Cannot(Exception):pass   # The question is clear, and has no answer. The text says why.
def each(start,*ends):return [start+e for e in ends]
def met(p=''):return each(p,'metre','metres','meter','meters')
def lit(p=''):return each(p,'litre','litres','liter','liters')
def gram(p=''):return each(p,'gram','grams','gramme','grammes')
def deg(*names):return [p+n for n in names for p in ('','°','° ','degrees ','degree ','deg ')]
def square(*names):return [a for n in names for a in (n+'2',n+'²',n+'^2','sq '+n,'sq. '+n,'square '+n)]
def cubic(*names):return [a for n in names for a in (n+'3',n+'³',n+'^3','cu '+n,'cubic '+n)]
# What is shown, how many of the base it holds, and what people write.
KINDS={
'Length':[('nm','1e-9',['nm',*met('nano')]),('µm','1e-6',['um','μm','micron','microns',*met('micro')]),('mm','.001',['mm',*met('milli')]),('cm','.01',['cm','cms',*met('centi')]),('m','1',['m','mtr',*met()]),('km','1000',['km','kms','k',*met('kilo')]),
    ('in','.0254',['in','inch','inches','"','″','”',"''"]),('ft','.3048',['ft','foot','feet',"'",'′','’']),('yd','.9144',['yd','yds','yard','yards']),('mi','1609.344',['mi','mile','miles']),('nmi','1852',['nmi','nautical mile','nautical miles']),('light years','9460730472580800',['ly','light year','light years','light-year','light-years'])],
'Weight':[('mg','1e-6',['mg',*gram('milli')]),('g','.001',['g','gm','gms',*gram()]),('kg','1',['kg','kgs','kilo','kilos',*gram('kilo')]),('t','1000',['t','tonne','tonnes','metric ton','metric tons']),('oz','.028349523125',['oz','ounce','ounces']),('lb','.45359237',['lb','lbs','pound','pounds']),('st','6.35029318',['st','stone','stones']),('US tons','907.18474',['ton','tons','short ton','short tons'])],
'Temperature':[('°C',None,deg('c','celsius','centigrade')),('°F',None,deg('f','fahrenheit')),('K',None,['k','kelvin','kelvins'])],
'Volume':[('ml','.001',['ml',*lit('milli')]),('cl','.01',['cl',*lit('centi')]),('dl','.1',['dl',*lit('deci')]),('l','1',['l','ltr',*lit()]),('m³','1000',cubic('m',*met())),('ft³','28.316846592',cubic('ft','foot','feet')),('tsp','.00492892159375',['tsp','teaspoon','teaspoons']),('tbsp','.01478676478125',['tbsp','tablespoon','tablespoons']),
    ('fl oz','.0295735295625',['fl oz','floz','oz','ounce','ounces','fluid ounce','fluid ounces']),('cups','.2365882365',['cup','cups']),('US pints','.473176473',['pint','pints','us pint','us pints']),('US quarts','.946352946',['quart','quarts','qt']),('US gallons','3.785411784',['gal','gallon','gallons','us gallon','us gallons']),
    ('UK pints','.56826125',['uk pint','uk pints','imperial pint','imperial pints']),('UK gallons','4.54609',['uk gallon','uk gallons','imperial gallon','imperial gallons'])],
'Area':[('mm²','1e-6',square('mm',*met('milli'))),('cm²','.0001',square('cm',*met('centi'))),('m²','1',['sqm',*square('m',*met())]),('km²','1000000',['sqkm',*square('km',*met('kilo'))]),('ha','10000',['ha','hectare','hectares']),('in²','.00064516',square('in','inch','inches')),('ft²','.09290304',['sqft',*square('ft','foot','feet')]),
    ('yd²','.83612736',square('yd','yard','yards')),('acres','4046.8564224',['acre','acres']),('mi²','2589988.110336',square('mi','mile','miles'))],
'Speed':[('km/h',D(1)/D('3.6'),['km/h','kmh','kph','kmph',*[a+' per hour' for a in met('kilo')]]),('mph','.44704',['mph','mi/h','miles per hour']),('m/s','1',['m/s','mps',*[a+' per second' for a in met()]]),('knots',D(1852)/3600,['kn','kt','knot','knots']),('ft/s','.3048',['ft/s','fps','feet per second'])],
'Time':[('ms','.001',['ms','millisecond','milliseconds']),('s','1',['s','sec','secs','second','seconds']),('min','60',['m','min','mins','minute','minutes']),('h','3600',['h','hr','hrs','hour','hours']),('days','86400',['d','day','days']),('weeks','604800',['week','weeks']),('years','31536000',['year','years'])],
'Data':[('bits','.125',['bit','bits']),('bytes','1',['byte','bytes'])]+[(a+'bit',str(125*1000**n),[a.lower()+'bit',b+'bit',b+'bits']) for n,(a,b) in enumerate((('K','kilo'),('M','mega'),('G','giga'),('T','tera')))]+[(a+'B',str(1000**n),[a.lower()+'b',b+'byte',b+'bytes']) for n,(a,b) in enumerate((('K','kilo'),('M','mega'),('G','giga'),('T','tera'),('P','peta')),1)]+[(a+'iB',str(1024**n),[a.lower()+'ib']) for n,a in enumerate('KMGT',1)],
'Data speed':[(a+'bps',str(125*1000**n),[a.lower()+'bps',a.lower()+'bit/s',b+'bits per second']) for n,(a,b) in enumerate((('K','kilo'),('M','mega'),('G','giga')))]+[(a+'B/s',str(1000**n),[a.lower()+'b/s',b+'bytes per second']) for n,(a,b) in enumerate((('K','kilo'),('M','mega'),('G','giga')),1)],
'Energy':[('J','1',['j','joule','joules']),('kJ','1000',['kj','kilojoule','kilojoules']),('cal','4.184',['cal']),('kcal','4184',['kcal','kcals','kilocalorie','kilocalories']),('Wh','3600',['wh','watt hour','watt hours']),('kWh','3600000',['kwh','kilowatt hour','kilowatt hours'])],
'Pressure':[('hPa','100',['hpa','mbar','millibar','millibars']),('kPa','1000',['kpa']),('bar','100000',['bar','bars']),('psi','6894.757293168',['psi']),('atm','101325',['atm','atmosphere','atmospheres']),('mmHg','133.322387415',['mmhg'])],
'Power':[('W','1',['w','watt','watts']),('kW','1000',['kw','kilowatt','kilowatts']),('hp','745.69987158227022',['hp','horsepower'])]}
UNITS={}   # What people write, and all it may stand for: m is a metre, and in 90 m to hours a minute.
for kind,units in KINDS.items():
    for label,size,names in units:
        for n in names:UNITS.setdefault(n,[]).append((kind,label,None if size is None else D(size)))
SIZE={label:D(size) for units in KINDS.values() for label,size,_ in units if size is not None}
PARTS={'ft':('in',12),'st':('lb',14),'h':('min',60),'min':('s',60)}   # Nobody says 5.906 feet.
SECOND={**PARTS,'lb':('oz',16),'days':('h',24)}
OTHER=dict(km='mi',mi='km',m='ft',cm='ft',mm='in',ft='m',yd='m',kg='lb',lb='kg',g='oz',oz='g',st='kg',ml='fl oz',l='US gallons',cups='ml',tsp='ml',tbsp='ml',knots='km/h',mph='km/h',ha='acres',acres='ha',**{'in':'cm','°C':'°F','°F':'°C','km/h':'mph','m²':'ft²','ft²':'m²','US gallons':'l','fl oz':'ml'})
number=r'(?:\d{1,20} \d{1,4}/\d{1,4}|\d{1,20}/\d{1,20}|\d[\d.,]{0,40}|[.,]\d{1,30})'
unit='(?:'+'|'.join(re.escape(a) for a in sorted(UNITS,key=len,reverse=True))+r')(?![a-z²³])'
amount=re.compile(rf'(-|−|–|minus )?({number}|an?|one|half an?)\s*({unit}|degrees?|deg|°)(?:\s*(?:and )?({number})\s*({unit})?)?')
lead=re.compile(r'(?:please )?(?:convert|what is|what.s|whats|how much is|how many is|how long is|how far is|calculate)\s+')
asked=re.compile(r'how (?:many|much) (.+?) (?:are there |are |is |make )?(?:in|make) (.+)')
link=re.compile(r'\s+(?:in|to|into|as|=)(?=\s)')   # 10 in in cm
def count(t):
    """A number as people write it: 1,500 and 1,5 and 1 1/2."""
    if t in ('a','an','one'):return D(1)
    if t in ('half a','half an'):return D('.5')
    if ' ' in t:a,b=t.split();return count(a)+count(b)
    if '/' in t:a,b=t.split('/');return D(a)/D(b)
    return D(t.replace(',','') if re.fullmatch(r'[1-9]\d{0,2}(,\d{2,3})*,\d{3}(\.\d+)?',t) else t.replace(',','.'))
def read(t,loose=True):
    """Every way an amount can be meant: (kind, label, how many, the words). loose: a mile will do, without a digit."""
    out=[]
    if m:=re.fullmatch(r"(\d{1,2})( ?)(?:ft|foot)(\d{1,2})(?: ?(?:in|inch|inches))?",t):   # 6ft2 is a height. 100 ft2 is not.
        if int(m[3])<12:out.append(('Length','ft',int(m[1])+D(int(m[3]))/12))
    tall=out if out and not m[2] else [];rest=[] if tall else out;out=tall;m=amount.fullmatch(t)
    if not m or not loose and not m[2][0].isdigit():return out+rest
    n=count(m[2])*(-1 if m[1] else 1)
    for kind,label,size in UNITS.get(m[3]) or [('Temperature','°',None)]:
        v=n
        if m[4]:   # 5 feet 11
            if label not in SECOND:continue
            part,of=SECOND[label];extra=count(m[4])
            if m[5] and part not in [a[1] for a in UNITS[m[5]]] or extra>=of or v!=v.to_integral_value():continue
            v+=extra/of*(-1 if m[1] else 1)
        out.append((kind,label,v))
    return out+rest
def warm(v,a,b):
    """Temperatures have no common zero."""
    k=v+D('273.15') if a=='°C' else (v+D('459.67'))*5/9 if a=='°F' else v
    if k<0:raise Cannot('Nothing is colder than −273.15 °C')
    return k-D('273.15') if b=='°C' else k*9/5-D('459.67') if b=='°F' else k
def plain(v,places=None):
    """The number as text, and whether that is all of it. Small ones keep four digits that count."""
    v=v.normalize()
    if not v:return '0',True
    if not -7<v.adjusted()<15:
        a,b=f'{v:.3E}'.split('E');a=a.rstrip('0').rstrip('.');return f'{a}e{int(b)}',D(f'{a}e{b}')==v
    if places is None:places=3-v.adjusted() if v.adjusted()<1 and v.adjusted()<0 else 3 if v.adjusted()<1 else 2
    r=round(v,places).normalize();return f'{r:f}',abs(r-v)<=abs(v)*D('1e-20')   # 36 km/h is 10 m/s, and not nearly.
ONE={*'days weeks years cups knots acres bits bytes pints quarts gallons tons'.split(),'light years'}
def say(v,label,places=None):
    t,all_=plain(v,places);return t,(label[:-1] if t=='1' and (label in ONE or label.split()[-1] in ONE) else label),all_
def answer(v,label):
    """The answer, and a second one in two parts where people say it so."""
    t,name,good=say(v,label);out=[(t,name,good)]
    if label in PARTS and 1<v<100000 and v!=v.to_integral_value():
        part,of=PARTS[label];whole=int(v);left=(v-whole)*of;rest=round(left,1)
        if 0<rest<of:out.append((f'{whole} {label} {plain(rest,1)[0]}',part,abs(rest-left)<D('1e-20')))
    return out
def turn(kind,a,v,b):return warm(v,a,b) if kind=='Temperature' else v*SIZE[a]/SIZE[b]
def units(raw):
    """What an amount is in another unit, and whether a unit was asked for: a list of (number, unit, whether that is exact), and True. Without a target it is the one people mostly want. Empty when it is no such question."""
    t=re.sub(r'(?<![a-zA-Z])([KMG])b/s(?![a-z])',r'\1bps',raw);t=re.sub(r'(?<![a-zA-Z])([KMG])Bps\b',r'\1B/s',t);t=re.sub(r'(?<![a-zA-Z])([KMGT])b(?![a-zA-Z/])',r'\1bit',t).casefold().rstrip('.!?= ').strip()   # Mb/s are bits, MB/s are bytes.
    if len(t)>120:return [],False
    try:
        with localcontext() as c:
            c.prec=50
            if m:=lead.match(t):t=t[m.end():]
            elif m:=asked.fullmatch(t):t=m[2]+' in '+m[1]
            for m in reversed(list(link.finditer(t))):
                left,to=t[:m.start()].strip(),t[m.end():].strip();have=read(left)
                if not have:continue
                want=[(k,l) for k,l,_ in UNITS.get(to,[])]
                for kind,label,v in have:
                    for k,l in want:
                        if k==kind:return answer(turn(kind,{'°C':'°F','°F':'°C'}.get(l,'°C') if label=='°' else label,v,l),l),True
                if want and not any(n.startswith(to) for k,l,_ in have for _,_,names in KINDS[k] for n in names):raise Cannot(f'{left} cannot be turned into {to}')
            t=re.sub(r'\s+(?:in|to|into|as)$','',t) if re.search(r'\d.*[^\d\s].*\s(?:in|to|into|as)$',t) else t
            bare=read(t,False)
            for kind,label,v in [] if any(a[0]=='Time' for a in bare) or re.fullmatch(r'\d*1st|.*\dk',t) else bare:   # 10 m is a timer, 21st a day, and 4k a picture.
                if label in OTHER:return answer(turn(kind,label,v,OTHER[label]),OTHER[label]),False
    except (DecimalException,ZeroDivisionError,OverflowError):pass
    return [],False
