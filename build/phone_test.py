"""Checks the phone page: the QR code, the upload, and what it refuses. It listens on this computer only.

    python build/phone_test.py [folder with the "qrcode" library, to compare every code with another program]"""
import sys;sys.path.insert(0,'app')
from drift import *
native.media=lambda *a:{}   # Never the real player, whatever state Windows is in.
import phone,tempfile,http.client,threading,random

# Exercise delivery of the notification on a desktop that can show it.
native.foreground=lambda notice:((0,0,0,0),'',False,0,False)
from PySide6.QtTest import QTest
bad=[]
def check(text,ok,more=''):print('ok  ' if ok else 'FAIL',text,(ascii(more) if not ok else ''));bad.append(text) if not ok else None
if len(sys.argv)>1:
    sys.path.append(sys.argv[1]);import qrcode
    same=0
    for n in (9,14,15,26,27,42,43,62,63,84,85,106):
        text=('http://192.168.1.23:49733/'+'aB3_x9'*20)[:n]
        for m in range(8):
            q=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,border=0,mask_pattern=m);q.add_data(text,optimize=0);q.make(fit=True)
            same+=q.get_matrix()==phone.qr(text,m)
    check(f'{same} of 96 codes match another QR program',same==96)
check('names stay inside the folder',[phone.clean(a) for a in ('../../x.txt','C:\\Windows\\a.dll','CON.txt','  .. ','a<b>|c?.png','ok photo.jpg')]==['x.txt','a.dll','File CON.txt','File ','a_b__c_.png','ok photo.jpg'])
app=QApplication([]);app.setQuitOnLastWindowClosed(False);d=tempfile.TemporaryDirectory();(Path(d.name)/'c.json').write_text(json.dumps(dict(season='Off',character='None',pet=False,hover=False,downloads=False)))
h=Hub(app,Path(d.name)/'c.json');p=h.handy.phone;box=Path(d.name)/'in'
check('starts',p.start('127.0.0.1'));p.server.folder=box;port=p.server.server_address[1];key=p.server.key;out={}
def ask(tag,method,path,body=None,headers={}):
    def go():
        c=http.client.HTTPConnection('127.0.0.1',port,timeout=20)
        try:c.request(method,path,body,headers);r=c.getresponse();out[tag]=(r.status,r.read(),dict(r.getheaders()))
        except Exception as ex:out[tag]=(0,repr(ex).encode(),{})
    t=threading.Thread(target=go);t.start();end=time.time()+25
    while t.is_alive() and time.time()<end:QTest.qWait(20)
    return out[tag]
page=ask('page','GET','/'+key);check('the page opens with the right key',page[0]==200 and b'Choose files' in page[1])
check('it is closed without the key',ask('no','GET','/')[0]==404 and ask('no2','GET','/'+key[:-1]+'!')[0]==404 and ask('no3','POST','/wrong/file?name=a.txt',b'x')[0]==404)
blob=random.Random(3).randbytes(9_000_000)
t=time.perf_counter();r=ask('up','POST',f'/{key}/file?name=Beach%20day.jpg',blob);took=time.perf_counter()-t
check(f'a 9 MB photo arrives whole ({took*1000:.0f} ms)',r[0]==200 and (box/'Beach day.jpg').read_bytes()==blob)
ask('up2','POST',f'/{key}/file?name=Beach%20day.jpg',b'second');check('the same name does not overwrite',(box/'Beach day.jpg').read_bytes()==blob and (box/'Beach day (2).jpg').read_bytes()==b'second')
ask('up3','POST',f'/{key}/file?name=..%2F..%2Fescape.txt',b'x');check('a path in the name is dropped',(box/'escape.txt').exists() and not (Path(d.name)/'escape.txt').exists())
check('no size is refused',ask('raw','POST',f'/{key}/file?name=a',None,{'Transfer-Encoding':'chunked'})[0]==411)
import socket
with socket.create_connection(('127.0.0.1',port)) as s:
    headers=f'POST /{key}/file?name=half.bin HTTP/1.1\r\nHost: a\r\nContent-Length: 100000\r\n\r\n'
    s.sendall(headers.encode()+b'z'*500)
    s.shutdown(socket.SHUT_WR)
    # Wait for the handler to detect the truncated body and notify the UI.
    deadline=time.monotonic()+8
    while p.status!='The phone stopped sending' and time.monotonic()<deadline:
        QTest.qWait(25)
check('a broken upload leaves nothing behind',
      p.status=='The phone stopped sending' and not list(box.glob('half*')))
QTest.qWait(1400);check('files are on the shelf and one card tells about them',len(h.files)==3 and [a.source for a in h.relay.items]==['Phone'] and h.relay.items[0].title=='3 files received')
# ---- the other way: files for the phone
h.relay.items.clear();give=Path(d.name)/'give';give.mkdir();song=give/"Größe & Ort' ☀.bin";song.write_bytes(blob);photo=give/'day.jpg';photo.write_bytes(b'\xff\xd8jpeg');odd=give/'page.html';odd.write_bytes(b'<script>1</script>');secret=give/'secret.txt';secret.write_text('no')
empty=ask('l0','GET',f'/{key}/list');check('nothing is offered by itself, not even what lies on the Shelf',empty[0]==200 and json.loads(empty[1])==[] and len(h.files)==3)
p.offer([str(song),str(photo),str(odd),str(give/'gone.txt'),str(song)]);rows=json.loads(ask('l1','GET',f'/{key}/list')[1])
check('picked files are offered once each, missing ones not',[a['name'] for a in rows]==[song.name,'day.jpg','page.html'] and rows[0]['size']==len(blob),rows);check('the phone never learns where they lie',str(give).lower() not in json.dumps(rows).lower() and 'give' not in json.dumps(rows))
url=lambda n:f"/{key}/get/{rows[n]['id']}";t=time.perf_counter();r=ask('g1','GET',url(0));took=time.perf_counter()-t
check(f'a 9 MB file arrives whole ({took*1000:.0f} ms)',r[0]==200 and r[1]==blob and r[2]['Content-Length']==str(len(blob)))
from urllib.parse import quote
head=r[2].get('Content-Disposition','');check('as a download with its real name',head.startswith('attachment') and "filename*=UTF-8''"+quote(song.name,safe='') in head and '\n' not in head,head)
QTest.qWait(100);check('the notch shows that it went over',p.files[0]['done'] and not p.files[1]['done'] and p.sending is None,(p.files,p.status))
r=ask('g2','GET',url(0),None,{'Range':'bytes=100-199'});check('a part can be asked for',r[0]==206 and r[1]==blob[100:200] and r[2]['Content-Range']==f'bytes 100-199/{len(blob)}',r[2])
r=ask('g3','GET',url(0),None,{'Range':f'bytes={len(blob)-5}-'});check('also the end',r[0]==206 and r[1]==blob[-5:]);r=ask('g4','GET',url(0),None,{'Range':'bytes=-7'});check('and the last bytes',r[0]==206 and r[1]==blob[-7:])
check('a part that does not exist is refused',ask('g5','GET',url(0),None,{'Range':f'bytes={len(blob)}-'})[0]==416);check('nonsense is read as the whole',ask('g6','GET',url(0),None,{'Range':'bytes=z-9,4-'})[1]==blob)
r=ask('v1','GET',url(1)+'?view');check('a picture can be looked at',r[0]==200 and r[2]['Content-Type']=='image/jpeg' and not r[2].get('Content-Disposition','').startswith('attachment'),r[2])
r=ask('v2','GET',url(2)+'?view');check('a web page never opens, it is only saved',r[2].get('Content-Disposition','').startswith('attachment') and r[2]['Content-Type']=='application/octet-stream',r[2])
check('only offered files can be had',[ask(f'n{n}','GET',a)[0] for n,a in enumerate((f'/{key}/get/','/x'+url(0),f'/{key}/get/../secret.txt',f'/{key}/get/{quote(str(secret),safe="")}',f'/{key}/get/%2e%2e%2fsecret.txt','/get/'+rows[0]['id']))]==[404]*6)
check('and not without the key',ask('k1','GET',f"/{key[:-1]}!/get/{rows[0]['id']}")[0]==404 and ask('k2','GET','/list')[0]==404)
song.unlink();check('a file deleted meanwhile says so',ask('d1','GET',url(0))[0]==410)
# A folder comes as a ZIP that is made while it is sent, so nothing is written to the disk.
import zipfile,io
box2=give/'Holiday';(box2/'sub').mkdir(parents=True);(box2/'a.txt').write_text('one');(box2/'sub'/'b.bin').write_bytes(blob[:300_000]);(box2/'empty').mkdir();before=sorted(str(a) for a in Path(d.name).rglob('*'))
p.offer([str(box2)]);rows=json.loads(ask('l2','GET',f'/{key}/list')[1]);check('a folder is offered as a ZIP',rows[-1]['name']=='Holiday.zip',rows)
r=ask('z1','GET',url(-1));z=zipfile.ZipFile(io.BytesIO(r[1]));check('with everything in it',r[0]==200 and z.testzip() is None and z.read('Holiday/a.txt')==b'one' and z.read('Holiday/sub/b.bin')==blob[:300_000] and 'Holiday/empty/' in z.namelist(),z.namelist())
check('and nothing was written to the disk',sorted(str(a) for a in Path(d.name).rglob('*'))==before);QTest.qWait(100);check('it counts as sent',p.files[-1]['done'],p.files[-1])
twin=give/'sub2';twin.mkdir();(twin/'day.jpg').write_bytes(b'other');p.offer([str(twin/'day.jpg')]);rows=json.loads(ask('l5','GET',f'/{key}/list')[1]);check('two files of one name can be told apart',rows[-1]['name']=='day (2).jpg',rows)
r=ask('z2','GET',f'/{key}/get/all');z=zipfile.ZipFile(io.BytesIO(r[1]));check('many files can come as one ZIP',r[0]==200 and z.testzip() is None and z.read('day.jpg')==photo.read_bytes() and z.read('day (2).jpg')==b'other' and z.read('Holiday/a.txt')==b'one',z.namelist())
QTest.qWait(100);check('what it could not read is told, and not marked as sent','1 file' in p.status and not any(a['done'] for a in p.files if a['name']==song.name and a.get('lost')) and p.files[-1]['done'],(p.status,p.files))
# The phone goes away in the middle.
big=give/'big.bin'
with big.open('wb') as f:f.truncate(300_000_000)
p.offer([str(big)]);rows=json.loads(ask('l3','GET',f'/{key}/list')[1]);s=socket.create_connection(('127.0.0.1',port));s.sendall(f'GET {url(-1)} HTTP/1.1\r\nHost: a\r\n\r\n'.encode());s.recv(4000);end=time.monotonic()+8
while p.sending is None and time.monotonic()<end:QTest.qWait(20)
busy=p.sending;p.seen=0;p.watch();still=bool(p.server);s.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,__import__('struct').pack('hh',1,0));s.close();end=time.monotonic()+8
while p.sending is not None and time.monotonic()<end:QTest.qWait(20)
check('the quiet minutes never cut a download off',busy is not None and still,(busy,still));check('a phone that leaves is noticed, and the file stays on offer',p.sending is None and not p.files[-1]['done'] and p.server and p.status=='The phone stopped the download',(p.sending,p.status));big.unlink()
# What the page says.
page=ask('page2','GET','/'+key)[1].decode();check('the page has both ways',all(a in page for a in ('Choose files','/list','/get/')) and '@' not in page.replace('@media','').split('<script>')[0],[a for a in ('Choose files','/list','/get/') if a not in page])
p.clock.stop();asked=p.seen=5.;ask('l4','GET',f'/{key}/list');QTest.qWait(50);check('a page left open on the phone does not keep the door open for ever',p.seen==asked,p.seen);p.seen=time.time();p.clock.start()   # Or it counts as left alone for long, and the door closes.
# In the notch.
i=next(iter(h.windows.values()));p.offer([str(photo)]);i.showpanel('Phone');i.leaveAt=0;QTest.qWait(300);i.repaint();keys=[k for _,k in i.items];check('the page of the notch can add files, copy the link and stop',{'phone:add','phone:link','phone:stop'}<=set(keys),keys)
import handy,studio,front
handy.pick=lambda *a,**k:([str(odd)],'');i.activate('phone:add');check('picking a file offers it',p.files[0]['name']=='page.html' or any(a['name']=='page.html' for a in p.files));had=len(p.files)
p.stop();check('stopping takes every offer back',p.files==[] and had>0);h.o['phoneOk']=False;h.files[:]=[str(photo)]
i.showpanel('Shelf');i.leaveAt=0;QTest.qWait(200);i.repaint();check('the Shelf has a button for it','To phone' in [k for _,k in i.items],[k for _,k in i.items]);i.activate('To phone');check('the first time it asks before the door opens',i.panel=='Phone' and not p.server and [a['name'] for a in p.files]==['day.jpg'],(i.panel,p.files))
local=phone.address;phone.address=lambda:'127.0.0.1';i.activate('phone:start');check('then it starts, with the files that were picked',bool(p.server) and [a['name'] for a in p.files]==['day.jpg']);menu=[];h.studio.popup=lambda title,rows:menu.extend(rows)
h.handy.context(i,'file:'+str(photo));check('a right click on one file has it too','Send to phone' in [a for a,_ in menu],[a for a,_ in menu])
from PySide6.QtGui import QDropEvent;from PySide6.QtCore import QMimeData,QPointF
def drop(path):
    m=QMimeData();m.setUrls([QUrl.fromLocalFile(str(path))]);i.dropEvent(QDropEvent(QPointF(5,5),Qt.CopyAction,m,Qt.LeftButton,Qt.NoModifier))
i.showpanel('Phone');shelf=list(h.files);drop(odd);check('files dropped on this page go to the phone, not to the Shelf',h.files==shelf and p.files[-1]['name']=='page.html',(h.files,p.files));i.showpanel('Tasks');drop(odd);check('anywhere else they go to the Shelf',str(odd).replace(chr(92),'/') in [a.replace(chr(92),'/') for a in h.files],h.files)
port=p.server.server_address[1];key=p.server.key;phone.address=local
# What the fresh review found.
def rows_():return json.loads(ask('rr','GET',f'/{key}/list')[1])
def at(name):return f"/{key}/get/{next(a['id'] for a in rows_() if a['name']==name)}"
if WIN:
    import _winapi,msvcrt,ctypes
    away=Path(d.name)/'private';away.mkdir();(away/'bank.txt').write_text('no');trip=give/'Trip';trip.mkdir();(trip/'x.txt').write_text('x');_winapi.CreateJunction(str(away),str(trip/'link'));_winapi.CreateJunction(str(trip),str(trip/'loop'))
    p.offer([str(trip)]);names=zipfile.ZipFile(io.BytesIO(ask('j1','GET',at('Trip.zip'))[1])).namelist();check('a folder does not take along what its links lead to',[a for a in names if not a.endswith('/')]==['Trip/x.txt'],names[:6]);os.rmdir(trip/'link');os.rmdir(trip/'loop')
    half=give/'Half';half.mkdir();(half/'whole.txt').write_text('fine');(half/'cut.bin').write_bytes(blob[:1_000_000]);held=open(half/'cut.bin','r+b');held.seek(600_000);msvcrt.locking(held.fileno(),msvcrt.LK_NBLCK,1000)
    p.offer([str(half)]);z=zipfile.ZipFile(io.BytesIO(ask('j2','GET',at('Half.zip'))[1]));note=next((z.read(a).decode() for a in z.namelist() if a=='Not complete.txt'),'');check('a file that could not be read to its end is named inside the ZIP','cut.bin' in note and 'whole.txt' not in note,(z.namelist(),note));held.seek(600_000);msvcrt.locking(held.fileno(),msvcrt.LK_UNLCK,1000);held.close()
    lone=give/('odd \ud83d.txt');lone.write_text('odd');p.offer([str(lone)]);r=ask('j3','GET',f"/{key}/get/{p.files[-1]['id']}");check('a name with half an emoji is sent',r[:2]==(200,b'odd'),r[:2])
    (half/('in \ud83d.txt')).write_text('odd');r=ask('j4','GET',at('Half.zip'));QTest.qWait(100);check('also in a folder',r[0]==200 and zipfile.ZipFile(io.BytesIO(r[1])).testzip() is None and p.sending is None,(r[0],p.sending))
    used=give/'used.txt';used.write_text('open');p.offer([str(used)]);spot_=at('used.txt');make=ctypes.windll.kernel32.CreateFileW;make.restype=ctypes.c_void_p;lock=make(str(used),0x80000000,0,None,3,0,None);r=ask('j5','GET',spot_);QTest.qWait(80);ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(lock))
    check('a file another program holds is not called gone',b'in use' in r[1] and r[0]>=400,r[:2]);check('and the notch says it too','could not be read' in p.status,p.status)
# A page that is still open on a phone when somebody presses Stop.
c=http.client.HTTPConnection('127.0.0.1',port,timeout=8);c.request('GET',f'/{key}/list');r=c.getresponse();r.read();check('the page is open',r.status==200);p.stop();QTest.qWait(50)
def still(path):
    try:c.request('GET',path);r=c.getresponse();return r.status,r.read()
    except (OSError,http.client.HTTPException):return 0,b''
r=still(f'/{key}/list');check('Stop closes the page for a phone that has it open',r[0]!=200,r);p.start('127.0.0.1');p.offer([str(photo)]);r=still(f'/{key}/list');check('and it never sees what the next one gets',b'day.jpg' not in r[1],r);c.close()
# Files that were picked can be taken back before the page is open.
p.stop();p.offer([str(photo)]);i.showpanel('Phone');i.leaveAt=0;QTest.qWait(200);i.repaint();check('picked files can be taken back before the code is shown','phone:clear' in [k for _,k in i.items],[k for _,k in i.items]);i.activate('phone:clear');check('with one press',p.files==[]);i.repaint();check('without files there is no such button','phone:clear' not in [k for _,k in i.items])
# The network goes away under the open page.
p.start('127.0.0.1');p.offer([str(photo)]);p.watch();p.watch();check('a network that is there is fine',bool(p.server));was,phone.present=phone.present,lambda host:False;p.watch();check('a short gap does no harm',bool(p.server));p.watch();check('a code nobody can use any more goes, in words',not p.server and 'network' in p.error and len(p.files)==1,(p.error,p.files));phone.present=was
p.files=[];p.start('127.0.0.1');port=p.server.server_address[1]
p.stop();QTest.qWait(900)
try:socket.create_connection(('127.0.0.1',port),1).close();shut=False
except OSError:shut=True
check('switching it off closes the door',shut)
h.cleanup();print('FAILED' if bad else 'All phone checks passed');sys.exit(bool(bad))
