"""Files between this computer and a phone: scan the code on the notch, then send files here or get the ones picked for the phone.

The phone needs no app. Drift serves one small page on your own network while this is switched on. The address holds a
random key, so only someone who scanned the code can use it, and the page switches itself off after a few quiet minutes.
The phone can get only what was offered, each file under a random name of its own. It never learns where the files lie."""
from core import *
import re,secrets,shutil,socket,threading,html,zipfile,json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs,quote
from PySide6.QtCore import QObject,QTimer,QStandardPaths,Signal as Event
QUIET=600

# ---- the QR code: versions 1 to 6, medium correction, which holds 106 characters
EXP=[1]*512;LOG=[0]*256
for _j in range(1,512):
    EXP[_j]=EXP[_j-1]*2
    if EXP[_j]>255:EXP[_j]^=0x11d
    if _j<255:LOG[EXP[_j]]=_j
BLOCKS={1:(10,1,16),2:(16,1,28),3:(26,1,44),4:(18,2,32),5:(24,2,43),6:(16,4,27)}
def remainder(data,n):
    """Reed-Solomon correction bytes."""
    gen=[1]
    for j in range(n):
        out=[0]*(len(gen)+1)
        for k,a in enumerate(gen):out[k]^=a;out[k+1]^=EXP[(LOG[a]+j)%255] if a else 0
        gen=out
    rest=list(data)+[0]*n
    for j in range(len(data)):
        a=rest[j]
        if a:
            for k,b in enumerate(gen):
                if b:rest[j+k]^=EXP[(LOG[a]+LOG[b])%255]
    return rest[len(data):]
MASKS=[lambda r,c:(r+c)%2==0,lambda r,c:r%2==0,lambda r,c:c%3==0,lambda r,c:(r+c)%3==0,lambda r,c:(r//2+c//3)%2==0,lambda r,c:r*c%2+r*c%3==0,lambda r,c:(r*c%2+r*c%3)%2==0,lambda r,c:((r+c)%2+r*c%3)%2==0]
def qr(text,mask=None):
    """The code as rows of True for dark squares."""
    raw=text.encode();v=next((v for v,(_,n,k) in BLOCKS.items() if len(raw)+2<=n*k),0)
    if not v:raise ValueError('Too long for a small code')
    fix,count,each=BLOCKS[v];room=count*each;n=17+4*v
    bits='0100'+f'{len(raw):08b}'+''.join(f'{b:08b}' for b in raw);bits+='0'*min(4,room*8-len(bits));bits+='0'*(-len(bits)%8)
    data=[int(bits[j:j+8],2) for j in range(0,len(bits),8)];data+=[(0xec,0x11)[j%2] for j in range(room-len(data))]
    parts=[data[j*each:(j+1)*each] for j in range(count)];ends=[remainder(a,fix) for a in parts]
    flow=[a[j] for j in range(each) for a in parts]+[a[j] for j in range(fix) for a in ends]
    stream=''.join(f'{b:08b}' for b in flow)+'0'*7
    grid=[[None]*n for _ in range(n)]
    def put(r,c,on):
        if 0<=r<n and 0<=c<n:grid[r][c]=on
    for r0,c0 in ((0,0),(0,n-7),(n-7,0)):
        for r in range(-1,8):
            for c in range(-1,8):
                d=max(abs(r-3),abs(c-3));put(r0+r,c0+c,d in (0,1,3) and 0<=r<7 and 0<=c<7)
    if v>1:
        for r in range(-2,3):
            for c in range(-2,3):put(n-7+r,n-7+c,max(abs(r),abs(c))!=1)
    for j in range(8,n-8):grid[6][j]=grid[j][6]=j%2==0
    spots=[(8,j) for j in (0,1,2,3,4,5,7,8)]+[(j,8) for j in (7,5,4,3,2,1,0)],[(n-1-j,8) for j in range(7)]+[(8,n-8+j) for j in range(8)]
    for row in spots:
        for r,c in row:grid[r][c]=False
    grid[n-8][8]=True
    free=[];up=True;c=n-1
    while c>0:
        if c==6:c-=1
        for r in (range(n-1,-1,-1) if up else range(n)):free+=[(r,k) for k in (c,c-1) if grid[r][k] is None]
        up=not up;c-=2
    def finish(m):
        out=[row[:] for row in grid]
        for (r,k),b in zip(free,stream):out[r][k]=(b=='1')!=MASKS[m](r,k)
        # 00 stands for medium correction.
        code=m;rest=code<<10
        for j in range(4,-1,-1):
            if rest>>(j+10)&1:rest^=0x537<<j
        code=((code<<10)|rest)^0x5412
        for row in spots:
            for j,(r,k) in enumerate(row):out[r][k]=bool(code>>(14-j)&1)
        out[n-8][8]=True;return out
    def price(out):
        """Codes with long runs or solid areas are harder to scan."""
        total=0
        for rows in (out,list(zip(*out))):
            for row in rows:
                for run in re.findall(r'0{5,}|1{5,}',''.join('01'[a] for a in row)):total+=len(run)-2
                line=''.join('01'[a] for a in row);total+=40*(line.count('10111010000')+line.count('00001011101'))
        total+=3*sum(out[r][c]==out[r][c+1]==out[r+1][c]==out[r+1][c+1] for r in range(n-1) for c in range(n-1))
        return total+10*int(abs(sum(map(sum,out))*100/n/n-50)/5)
    return finish(mask) if mask is not None else min((finish(m) for m in range(8)),key=price)

# ---- names and addresses
def whole(name):
    """Without half an emoji, which Windows allows in a name and nothing else can send."""
    return name.encode('utf8','replace').decode()
def clean(name):
    """A file name that cannot leave the folder or confuse Windows."""
    name=re.sub(r'[\x00-\x1f<>:"/\\|?*\x7f\u202a-\u202e]','_',whole(name).replace('\\','/').rsplit('/',1)[-1]).strip(' .')
    if not name or re.match(r'(con|prn|aux|nul|com\d|lpt\d)(\.|$)',name,re.I):name='File '+name
    stem,dot,tail=name.rpartition('.');return name if len(name)<=140 else (stem[:120]+'.'+tail[:16] if dot else name[:140])
def free(folder,name):
    to=Path(folder)/name;n=2
    while to.exists() or to.with_name(to.name+'.part').exists():to=Path(folder)/f'{Path(name).stem} ({n}){Path(name).suffix}';n+=1
    return to
VIEW={'.jpg':'jpeg','.jpeg':'jpeg','.png':'png','.gif':'gif','.webp':'webp','.heic':'heic','.heif':'heif'}   # Pictures a phone may open. Everything else is only saved.
def part(asked,size):
    """Which bytes are wanted, from and to. None when there are no such bytes. Anything unclear means all of them."""
    m=re.fullmatch(r'bytes=(\d{0,18})-(\d{0,18})',(asked or '').strip())
    if not m or not (m[1] or m[2]) or m[1] and m[2] and int(m[2])<int(m[1]):return 0,size
    a,b=(int(m[1]),min(size,int(m[2])+1 if m[2] else size)) if m[1] else (max(0,size-int(m[2])),size)
    return (a,b) if a<b else None
def inside(folder,top):
    """What goes into the ZIP of a folder: each file, and the folders that are empty. Links lead elsewhere and stay out."""
    for spot,folders,names in os.walk(folder):
        here=top/Path(spot).relative_to(folder);folders[:]=sorted(a for a in folders if not ((Path(spot)/a).is_symlink() or (Path(spot)/a).is_junction()))
        if not folders and not names:yield Path(spot),here
        for name in sorted(names):
            if not (Path(spot)/name).is_symlink():yield Path(spot)/name,here/name
def present(host):
    """Whether this computer still has that address."""
    state=psutil.net_if_stats();return any(a.address==host and state.get(name) and state[name].isup for name,rows in psutil.net_if_addrs().items() for a in rows)
def address():
    """This computer on the home or office network. Virtual adapters come last."""
    found=[];state=psutil.net_if_stats()
    try:
        # Nothing is sent. This only asks which adapter leads outside.
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:s.connect(('192.0.2.1',9));best=s.getsockname()[0]
    except OSError:best=''
    for name,rows in psutil.net_if_addrs().items():
        if not state.get(name) or not state[name].isup:continue
        for a in rows:
            if a.family!=socket.AF_INET or not re.match(r'(10|192\.168|172\.(1[6-9]|2\d|3[01]))\.',a.address):continue
            odd=bool(re.search(r'virtual|vethernet|vmware|vbox|docker|wsl|hyper-v|tailscale|zerotier|vpn|tun|tap|utun|bridge|loopback',name,re.I))
            found.append((odd,a.address!=best,a.address))
    return min(found)[2] if found else ''

PAGE='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark"><title>Files with @HOST@</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;min-height:100dvh;background:#0c0d0f;color:#f4f5f7;font:17px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;display:flex;flex-direction:column;padding:34px 22px calc(26px + env(safe-area-inset-bottom))}
h1{font-size:30px;line-height:1.12;letter-spacing:-.02em;margin:0 0 8px;overflow-wrap:anywhere}p{margin:0;color:#a3a6ad}
h2{font-size:17px;font-weight:650;margin:30px 0 2px}#have:not(.any){display:none}ul{list-style:none;margin:0;padding:0}main{flex:1;padding-bottom:26px}li{padding:14px 0;border-bottom:1px solid #212327;display:grid;grid-template-columns:1fr auto;gap:2px 14px}
li b{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}li span{color:#a3a6ad;font-variant-numeric:tabular-nums}li.bad span{color:#ff9c96}
i{grid-column:1/3;height:4px;border-radius:2px;background:#212327;margin-top:8px;overflow:hidden}i:after{content:"";display:block;height:100%;width:100%;border-radius:2px;background:#85e6ca;transform-origin:left;transform:scaleX(var(--k,0));transition:transform .2s}li.ok i{display:none}
.get{grid-row:1/3;grid-column:2;align-self:center;background:#212327;color:#85e6ca;font-weight:650;text-decoration:none;padding:10px 18px;border-radius:13px}.get.had{color:#a3a6ad;font-weight:500}#all{display:block;text-align:center;margin-top:14px;padding:13px;grid-row:auto}.get:active{transform:scale(.97)}.get:focus-visible{outline:3px solid #fff;outline-offset:2px}#tip{margin-top:12px;font-size:15px}[hidden]{display:none!important}
label{display:block;text-align:center;background:#85e6ca;color:#07130f;font-weight:650;font-size:18px;padding:18px;border-radius:18px}label:active{transform:scale(.985)}label:focus-within{outline:3px solid #fff;outline-offset:3px}
input{position:absolute;opacity:0;width:1px;height:1px}
</style>
<h1>@HOST@</h1><p id="note">Files you choose here land in the Shelf of Drift.</p>
<main><section id="have"><h2>For this phone</h2><ul id="gifts"></ul><a class="get" id="all" hidden>Get all as one ZIP</a><p id="tip" hidden>To keep a picture in Photos, open it, hold it and choose Save.</p></section>
<section><h2 id="went" hidden>To the computer</h2><ul id="list"></ul></section></main>
<label>Choose files to send<input id="pick" type="file" multiple></label>
<script>
const list=document.querySelector('#list'),note=document.querySelector('#note'),line=[];let busy=false,sent=0
function row(f){const li=document.createElement('li');li.innerHTML='<b></b><span>Waiting</span><i></i>';li.querySelector('b').textContent=f.name;list.append(li);document.querySelector('#went').hidden=false;return li}
document.querySelector('#pick').onchange=e=>{for(const f of e.target.files)line.push([f,row(f)]);e.target.value='';next()}
function next(){
 if(busy)return;const job=line.shift();if(!job){if(sent)note.textContent=sent+(sent>1?' files':' file')+' sent. You can pick more.';return}
 busy=true;const [f,li]=job,x=new XMLHttpRequest(),say=t=>li.querySelector('span').textContent=t
 x.open('POST',location.pathname.replace(/\\/$/,'')+'/file?name='+encodeURIComponent(f.name));x.setRequestHeader('Content-Type','application/octet-stream')
 x.upload.onprogress=e=>{if(e.lengthComputable){li.querySelector('i').style.setProperty('--k',e.loaded/e.total);say(Math.round(100*e.loaded/e.total)+'%')}}
 const end=(ok,t)=>{li.className=ok?'ok':'bad';say(t);if(ok)sent++;busy=false;next()}
 x.onload=()=>x.status===200?end(true,'Sent'):end(false,x.responseText.slice(0,80)||'Not sent');x.onerror=()=>end(false,'Connection lost');x.send(f)
}
// What the computer offers. It is asked every few seconds, so files picked later show up by themselves.
const base=location.pathname.replace(/\\/$/,''),gifts=document.querySelector('#gifts'),all=document.querySelector('#all'),apple=/iP(hone|ad|od)/.test(navigator.userAgent)||navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1
const big=n=>n==null?'Folder, as a ZIP':n<1e3?n+' bytes':n<1e6?Math.round(n/1e3)+' KB':n<1e9?(n/1e6).toFixed(n<1e7?1:0)+' MB':(n/1e9).toFixed(1)+' GB'
let last='',misses=0
function show(files){
 const now=JSON.stringify(files);if(now===last)return;last=now
 gifts.replaceChildren(...files.map(f=>{
  const li=document.createElement('li'),b=document.createElement('b'),s=document.createElement('span'),a=document.createElement('a'),look=apple&&f.view
  b.textContent=f.name;s.textContent=big(f.size);a.className=f.done?'get had':'get';a.textContent=look?'Open':f.done?'Again':'Get';a.href=base+'/get/'+f.id+(look?'?view':'');look?a.target='_blank':a.download=f.name
  a.setAttribute('aria-label',a.textContent+' '+f.name);li.append(b,a,s);return li}))
 document.querySelector('#have').classList.toggle('any',files.length>0);all.hidden=files.length<2;all.href=base+'/get/all';document.querySelector('#tip').hidden=!(apple&&files.some(f=>f.view))
}
async function look(){
 if(!document.hidden)try{const r=await fetch(base+'/list',{cache:'no-store'});if(!r.ok)throw 0;show(await r.json());misses=0}catch{if(++misses===3){show([]);note.textContent='The computer has closed this page. Scan the code again.'}}
 setTimeout(look,2500)
}
look()
</script></html>'''
class Handler(BaseHTTPRequestHandler):
    timeout=60;server_version='Drift';sys_version='';protocol_version='HTTP/1.1'
    def log_message(self,*_):pass
    def reply(self,code,body,kind='text/plain'):
        body=body.encode();self.send_response(code)
        for k,v in {'Content-Type':kind+'; charset=utf-8','Content-Length':len(body),'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY',
            'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:"}.items():self.send_header(k,str(v))
        if code>=400:self.send_header('Connection','close');self.close_connection=True
        self.end_headers();self.wfile.write(body)
    def path_ok(self,tail=''):
        spot=urlsplit(self.path);want='/'+self.server.key+tail;return secrets.compare_digest(spot.path.rstrip('/').encode('utf8','replace'),want.encode())
    def closed(self):
        """True after Stop. A phone that still has the page open keeps its connection, and must not see what the next one gets."""
        if self.server.shut:self.reply(404,'Scan the code on the computer again.')
        return self.server.shut
    def do_GET(self):
        s=self.server
        if self.closed():return
        if self.path_ok('/list'):return self.reply(200,json.dumps([dict(id=a['id'],name=a['name'],size=a['size'],done=a['done'],view=Path(a['name']).suffix.lower() in VIEW and not a['folder']) for a in s.owner.files]),'application/json')
        rows=list(s.owner.files);row=next((a for a in rows if self.path_ok('/get/'+a['id'])),None)
        if row and not row['folder']:return self.give(row)
        if row or rows and self.path_ok('/get/all'):return self.pack([row] if row else rows,row['name'] if row else 'From computer.zip','all' if not row else row['id'])
        if not self.path_ok():return self.reply(404,'Scan the code on the computer again.')
        s.owner.tell('open');self.reply(200,PAGE.replace('@HOST@',html.escape(self.server.host)),'text/html')
    def start(self,code,kind,name,**more):
        """The head of a file that is sent."""
        self.send_response(code);plain=re.sub(r'[^\w .()-]','_',name,flags=re.A)
        for k,v in {'Content-Type':kind,'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'",
            'Content-Disposition':f"{'inline' if kind.startswith('image/') else 'attachment'}; filename=\"{plain}\"; filename*=UTF-8''{quote(name,safe='')}",**{k.replace('_','-'):v for k,v in more.items()}}.items():self.send_header(k,str(v))
        self.end_headers()
    def put(self,data):
        if self.server.shut:raise ConnectionError()
        self.wfile.write(data)
    def give(self,row):
        """One file, or the part of it that was asked for. Phones go on with a broken download that way."""
        tell=self.server.owner.tell;id=row['id'];kind=VIEW.get(Path(row['name']).suffix.lower()) if 'view' in parse_qs(urlsplit(self.path).query,keep_blank_values=True) else None
        try:f=open(row['path'],'rb')
        except OSError as ex:tell('lost files','',1);return self.reply(423,'This file is in use on the computer.') if isinstance(ex,PermissionError) else self.reply(410,'This file is not there any more.')
        with f:
            size=os.fstat(f.fileno()).st_size;span=part(self.headers.get('Range'),size)
            if not span and size:self.send_response(416);self.send_header('Content-Range',f'bytes */{size}');self.send_header('Content-Length','0');return self.end_headers()
            a,b=span or (0,0);some=dict(Content_Range=f'bytes {a}-{b-1}/{size}') if b-a<size else {}
            try:
                self.start(206 if some else 200,'image/'+kind if kind else 'application/octet-stream',row['name'],Content_Length=b-a,Accept_Ranges='bytes',**some);f.seek(a);at=a;said=0.
                while at<b:
                    data=f.read(min(262144,b-at))
                    if not data:raise ConnectionError()   # It got shorter meanwhile.
                    self.put(data);at+=len(data);now=time.monotonic()
                    if now-said>.25:said=now;tell('give',id,at/size)
            except Exception:self.close_connection=True;return tell('cut',id)
        tell('gave' if b==size else 'some',id)
    def pack(self,rows,name,id):
        """Folders, or everything at once, as a ZIP. It is made while it is sent, so it needs no room on the disk."""
        tell=self.server.owner.tell;files=[];total=1;me=self;said=0.;lost={}
        for a in rows:
            for path,to in inside(Path(a['path']),Path(a['name'][:-4])) if a['folder'] else [(Path(a['path']),Path(a['name']))]:
                try:total+=path.stat().st_size if path.is_file() else 0
                except OSError:pass
                files.append((a['id'],path,to))
        class Gone(Exception):pass
        class Out:
            """The phone as a file. It gets pieces with their length, so a download that breaks off is known to be broken."""
            held=bytearray();done=0
            def write(self,data):
                self.held+=data
                if len(self.held)>=65536:self.flush()
                return len(data)
            def flush(self):
                nonlocal said
                if not self.held:return
                data,self.held=bytes(self.held),bytearray()
                try:me.put(b'%x\r\n%b\r\n'%(len(data),data))
                except OSError as ex:raise Gone from ex
                self.done+=len(data);now=time.monotonic()
                if now-said>.25:said=now;tell('give',id,min(1.,self.done/total))
        try:
            self.start(200,'application/zip',name,Transfer_Encoding='chunked');out=Out()
            # Packed a little, not only stored: many phones cannot open a ZIP that is made on the way otherwise.
            with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=1,strict_timestamps=False) as z:
                for a,path,to in files:
                    try:z.write(path,whole(str(to)))
                    except OSError:lost.setdefault(a,[]).append(whole(to.as_posix()))
                # It looks like a good ZIP to the phone, so it has to say what is wrong with it.
                if lost:z.writestr('Not complete.txt','The computer could not read these files. They are missing here, or cut short:\r\n\r\n'+'\r\n'.join(b for a in lost.values() for b in a)+'\r\n')
            out.flush();self.put(b'0\r\n\r\n')
        except Exception:self.close_connection=True;return tell('cut',id)
        for a in rows:tell('gave' if a['id'] not in lost else 'some',a['id'])
        tell('gave','all')
        if lost:tell('lost files','',sum(map(len,lost.values())))
    def do_POST(self):
        if self.closed():return
        if not self.path_ok('/file'):return self.reply(404,'Scan the code on the computer again.')
        try:left=int(self.headers.get('Content-Length',''))
        except ValueError:return self.reply(411,'The size is missing.')
        if left<0:return self.reply(400,'The size is wrong.')
        folder=self.server.folder;folder.mkdir(parents=True,exist_ok=True)
        if left+200_000_000>shutil.disk_usage(folder).free:return self.reply(507,'The computer has no room for this file.')
        name=clean(parse_qs(urlsplit(self.path).query).get('name',['File'])[0]);tell=self.server.owner.tell;total=left
        with self.server.door:to=free(folder,name);tmp=to.with_name(to.name+'.part');tmp.touch()
        try:
            with tmp.open('wb') as f:
                said=0.
                while left:
                    part=self.rfile.read(min(262144,left))
                    if not part or self.server.shut:raise ConnectionError()
                    f.write(part);left-=len(part);now=time.monotonic()
                    if now-said>.25:said=now;tell('part',name,1-left/total)
            tmp.replace(to)
        except (OSError,ConnectionError):tmp.unlink(missing_ok=True);tell('lost',name);self.close_connection=True;return
        tell('file',str(to));self.reply(200,'ok')
class Server(ThreadingHTTPServer):
    daemon_threads=True;allow_reuse_address=False;shut=False   # True as soon as somebody presses Stop, for what is still under way.
    def handle_error(self,*_):pass
class Phone(QObject):
    said=Event(str,str,float);changed=Event()
    def __init__(self,hub):
        super().__init__(hub);self.h=hub;self.server=None;self.url='';self.grid=[];self.status='';self.name='';self.part=-1.;self.got=[];self.seen=0.;self.error='';self.files=[];self.going={};self.gone=0
        self.said.connect(self.hear);self.clock=QTimer(self);self.clock.timeout.connect(self.watch);self.clock.setInterval(5000)
        self.bundle=QTimer(self,singleShot=True);self.bundle.timeout.connect(self.arrived)
    @property
    def sending(self):
        """What goes to the phone right now and how far it is, or None."""
        return next(iter(self.going.items()),None)
    def offer(self,paths):
        """Let the phone have these files and folders. True when there is anything new among them."""
        rows=list(self.files)
        for a in paths:
            path=Path(a);old=next((b for b in rows if b['path']==str(path)),None)
            if old:old['done']=False;continue
            try:
                folder=path.is_dir();size=None if folder else path.stat().st_size
                if not folder and not path.is_file():continue
            except OSError:continue
            name=first=clean(path.name or 'Drive')+('.zip' if folder else '');n=2;names={b['name'].casefold() for b in rows}
            while name.casefold() in names:name=f'{Path(first).stem} ({n}){Path(first).suffix}';n+=1
            rows.append(dict(id=secrets.token_hex(8),path=str(path),name=name,folder=folder,size=size,done=False))
        new=len(rows)>len(self.files);self.files=rows;self.seen=time.time();self.h.refresh();return new
    def tell(self,kind,text='',k=0.):self.said.emit(kind,text,k)
    def start(self,host=''):
        """Open the page on the network. Returns False when there is no network to use."""
        if self.server:self.seen=time.time();return True
        host=host or address();self.error=''
        if not host:self.error='Connect this computer to Wi-Fi or a network cable first.';return False
        for port in (49733,49743,0):
            try:self.server=Server((host,port),Handler);break
            except OSError:continue
        if not self.server:self.error='The network did not allow a connection.';return False
        s=self.server;s.key=secrets.token_urlsafe(9).replace('-','x').replace('_','y');s.owner=self;s.door=threading.Lock();s.host=socket.gethostname()
        s.folder=Path(QStandardPaths.writableLocation(QStandardPaths.DownloadLocation))/'From phone'
        self.url=f'http://{host}:{s.server_address[1]}/{s.key}';self.grid=qr(self.url);self.status='Waiting for your phone';self.seen=time.time()
        threading.Thread(target=s.serve_forever,args=(.4,),daemon=True).start();self.clock.start();return True
    def stop(self):
        s,self.server=self.server,None;self.files=[];self.going={};self.url=self.status='';self.grid=[];self.part=-1.;self.clock.stop()
        if s:s.shut=True;threading.Thread(target=lambda:(s.shutdown(),s.server_close()),daemon=True).start()
        self.h.refresh()
    def watch(self):
        self.gone=self.gone+1 if self.server and not present(self.server.server_address[0]) else 0
        if self.gone>1:   # The Wi-Fi was switched off or changed. Nobody can use this code any more.
            files=self.files;self.stop();self.files=files;self.error='The network has changed';self.h.refresh();return
        if self.part<0 and not self.going and time.time()-self.seen>QUIET:self.stop()
    def hear(self,kind,text,k):
        self.seen=time.time()
        if kind=='open':self.status='Phone connected'
        elif kind=='part':self.name,self.part=text,k;self.status=f'Receiving {round(100*k)}%'
        elif kind=='give':
            if self.server:self.going[text]=k
        elif kind in ('gave','some','cut'):
            self.going.pop(text,None);row=next((a for a in self.files if a['id']==text),None)
            if kind=='cut':self.status='The phone stopped the download'
            elif row and kind=='gave':row['done']=True;self.status=row['name']+' is on the phone'
        elif kind=='lost files':self.status=f"{k:.0f} file{'s' if k!=1 else ''} could not be read"
        elif kind=='lost':self.part=-1.;self.status='The phone stopped sending'
        elif kind=='file':
            self.part=-1.;self.status='Phone connected'
            if text not in self.h.files:self.h.files.insert(0,text)
            self.got.append(text);self.bundle.start(1200)
        self.changed.emit();self.h.refresh()
    def arrived(self):
        """One card for everything that came in together."""
        got,self.got=self.got,[]
        if not got:return
        names=[Path(a).name for a in got];s=self.h.Signal('done','Phone',names[0] if len(got)==1 else f'{len(got)} files received','Now in your Shelf.' if len(got)==1 else ', '.join(names[:3]),seconds=max(8,self.h.o['signalSecs']))
        s.buttons=(('shelf','Open Shelf'),('show','Show in folder'))
        def act(choice):
            from downloads import reveal
            if choice in ('show','open'):reveal(got[-1])
            else:
                i=self.h.current()
                if i:i.showpanel('Shelf')
            return False
        s.act=act;self.h.relay.push(s);self.h.act('files',2.5)
