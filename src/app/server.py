import sys,os,subprocess as sp,re,json,time,threading,tempfile,secrets
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
root=(Path(os.environ['LOCALAPPDATA']) if os.name=='nt' else Path.home()/'Library/Application Support')/'DICOM-Downloader'
root.mkdir(mode=0o700,parents=True,exist_ok=True)
def python():
    return Path(sys.executable).with_name('python.exe') if os.name=='nt' else Path(sys.executable)
flags={'creationflags':0x08000000} if os.name=='nt' else {}
import certifi
os.environ['SSL_CERT_FILE']=certifi.where()
def pick():
    if os.name!='nt':
        r=sp.run(['/usr/bin/osascript','-e','activate','-e','POSIX path of (choose folder with prompt "选择保存位置，可在此新建文件夹")'],capture_output=True,text=True,timeout=180)
        return r.stdout.rstrip('\n') if not r.returncode else ''
    import ctypes as c
    from ctypes import wintypes as w
    shell=c.windll.shell32
    ole=c.windll.ole32
    class Browse(c.Structure):
        _fields_=[('owner',w.HWND),('root',c.c_void_p),('display',w.LPWSTR),('title',w.LPCWSTR),('flags',w.UINT),('cb',c.c_void_p),('data',w.LPARAM),('image',c.c_int)]
    ole.OleInitialize(None)
    shell.SHBrowseForFolderW.restype=c.c_void_p
    shell.SHGetPathFromIDListW.argtypes=[c.c_void_p,w.LPWSTR]
    name=c.create_unicode_buffer(260)
    info=Browse(None,None,c.cast(name,w.LPWSTR),'选择影像保存位置',0x51,None,0,0)
    pidl=shell.SHBrowseForFolderW(c.byref(info))
    try:
        buf=c.create_unicode_buffer(260)
        if pidl and shell.SHGetPathFromIDListW(pidl,buf):return buf.value
        return ''
    finally:
        if pidl:ole.CoTaskMemFree(c.c_void_p(pidl))
        ole.OleUninitialize()
token=secrets.token_urlsafe()
lock=threading.Lock()
state=dict(busy=False,msg='准备就绪',folder='',out='',count=0)
last=time.monotonic()
import urllib.request as req
from urllib.parse import urlsplit,urljoin
import html
origins={'bjsyxpt.medicalimagecloud.com':10808,'cyemis.bjcyh.mobi':8082}
idpat=r'[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}'
def link(value):
    if len(value)>1500 or re.search(r'[\s\\\x00-\x1f]',value):raise ValueError()
    u=urlsplit(value)
    if u.scheme!='https' or u.hostname not in origins or u.netloc.lower() not in (u.hostname,u.hostname+':443',u.hostname+':'+str(origins[u.hostname])):raise ValueError()
    path=re.sub('/+','/',u.path).rstrip('/')
    short=bool(re.fullmatch('/t/[a-z0-9_-]{6,128}',path,re.I))
    if not short and not re.fullmatch('/ExamShare/ViewImage/'+idpat,path,re.I):raise ValueError()
    return u._replace(fragment='').geturl(),short

class NoRedirect(req.HTTPRedirectHandler):
    def redirect_request(self,*args):return None
def expand(url):
    url,short=link(url)
    if not short:return url
    client=req.build_opener(NoRedirect)
    for _ in range(4):
        try:
            with client.open(req.Request(url,headers={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15'}),timeout=15) as r:
                page=html.unescape(r.read(524288).decode(errors='replace')).replace('\\/','/')
                m=re.search(r'(?:https://[a-z0-9.:-]+)?/+ExamShare/ViewImage/'+idpat+r'(?:\?v=\d+)?',page,re.I)
                if not m:raise ValueError()
                target=m.group()
        except req.HTTPError as e:
            if e.code not in (301,302,303,307,308):raise ValueError()
            target=e.headers.get('Location','')
        dest,short=link(urljoin(url,target))
        if urlsplit(dest).hostname!=urlsplit(url).hostname:raise ValueError()
        if not short:return dest
        url=dest
    raise ValueError()
def inventory(out):
    groups={}
    if out:
        for f in Path(out).glob('series_*/*.dcm'):
            try:
                if not f.name.startswith('.') and not f.is_symlink() and not f.parent.is_symlink() and f.is_file() and f.stat().st_size>132:
                    groups[f.parent.name]=groups.get(f.parent.name,0)+1
            except FileNotFoundError:pass
    return groups
def count(out):return sum(inventory(out).values())
import signal
class Stopped(Exception):pass
control=threading.Condition()
def command(a,key):
    with control:
        if not key or key!=state.get('job'):return
        phase=state['phase']
        if a=='stop' and phase in ('running','paused','pausing'):
            state.update(phase='stopping',msg='正在停止…')
        elif a=='pause' and phase=='running':
            state.update(phase='pausing',msg='正在保存进度…')
        elif a=='resume' and phase=='paused':
            state.update(phase='running',msg='正在继续下载…')
        control.notify_all()

def checkpoint():
    with control:
        if state['phase']=='pausing':
            state.update(phase='paused',msg='已暂停')
        while state['phase']=='paused':
            control.wait(timeout=10)
            if time.monotonic()-last>300:
                state.update(phase='stopping')
        if state['phase']=='stopping':raise Stopped()

def run_job(cmd,payload,timeout):
    while True:
        checkpoint()
        deadline=time.monotonic()+timeout
        with sp.Popen(cmd,**flags,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,cwd=root) as child:
            buf=payload
            try:
                while True:
                    try:
                        output,err=child.communicate(input=buf,timeout=.15)
                        return sp.CompletedProcess(cmd,child.returncode,output,err)
                    except sp.TimeoutExpired:
                        buf=None
                    if state['phase'] in ('pausing','stopping'):
                        if os.name=='nt':
                            if '--expand' in cmd:child.terminate()
                            else:(root/('cancel-'+str(child.pid))).touch()
                        else:child.send_signal(signal.SIGINT)
                        try:child.communicate(timeout=8)
                        except sp.TimeoutExpired:
                            child.kill()
                            child.communicate()
                        break
                    if time.monotonic()>deadline:
                        if os.name=='nt':(root/('cancel-'+str(child.pid))).touch()
                        else:child.send_signal(signal.SIGINT)
                        try:child.communicate(timeout=8)
                        except sp.TimeoutExpired:pass
                        raise RuntimeError('下载超时')
            finally:
                if child.poll() is None:
                    child.kill()
                    child.communicate()
                if os.name=='nt':(root/('cancel-'+str(child.pid))).unlink(missing_ok=True)
        # A resumed process rechecks the exporter's manifest in the same directory.

def resolve_task(url):
    if not link(url)[1]:return url
    r=run_job([python(),'-X','utf8','-B','-I',str(Path(__file__).resolve()),'--expand'],url.encode(),70)
    if r.returncode:raise ValueError('短链接无法展开，请检查网络或粘贴完整分享链接')
    return link(r.stdout.decode().strip())[0]
def attempt(url,pw,out,level):
    r=run_job([python(),'-X','utf8','-B','-I',Path(__file__).resolve().with_name('fetch.py')],
        json.dumps([url,pw,out,level]).encode(),timeout=3600)
    if r.returncode:
        txt=r.stderr.decode(errors='replace').lower()
        for terms,msg in [
            (('permission denied','no space left'),'请检查保存权限和可用空间'),
            (('timeout','connection','network'),'网络连接中断或超时'),
            (('authentication','password','unauthorized','403'),'请核对密码、分享有效期及医院访问权限'),
            (('importerror','attributeerror','modulenotfounderror'),'下载组件不兼容，请检查组件版本')]:
            if any(i in txt for i in terms):raise RuntimeError(msg)
        raise RuntimeError('下载组件未能完成，请检查分享页和网络')
    return json.loads(r.stdout.decode().strip().splitlines()[-1])
def create(parent):
    name=time.strftime('DICOM-%Y%m%d-%H%M%S')
    base=Path(parent)
    if not base.is_dir() or base.resolve()!=base:raise ValueError('请重新选择保存位置')
    for i in range(1000):
        dest=base/(name if not i else name+' (%d)'%(i+1))
        try:dest.mkdir(mode=0o700)
        except FileExistsError:continue
        return str(dest)
    raise ValueError('重名文件夹过多，请更换名称')
def reset():
    state.update(phase='new',job='',msg='准备就绪',out='',source='',resolved='',count=0,excluded=0,total=0,notice='')
reset()
def work(act,data):
    global last
    try:
        state['notice']=''
        
        if act=='reset':return reset()
        if act=='open' and state['phase']=='success':
            if os.name=='nt':os.startfile(state['out'])
            elif sp.run(['/usr/bin/open',state['out']]).returncode:state['notice']='无法打开，请在访达中查看下方路径'
            return
        if act=='pick' and state['phase'] in ('new','retry'):
            folder=pick()
            if folder:
                reset()
                state.update(folder=str(Path(folder).resolve()),msg='准备就绪')
            return
        if act!='download' or not python() or not state['folder']:return
        resume=state['phase']=='failed'
        retry=state['phase']=='retry'
        if not resume and not retry and state['phase']!='new':return
        if data.get('target')!=(state['out'] or state['folder']):return
        url=state['source'] if resume and not data.get('url') else data['url'].strip()
        pw=data['pw'].strip()
        try:link(url)
        except ValueError:raise ValueError('请使用北京市电子胶片系统的有效分享链接')
        if not re.fullmatch('[0-9]{6}',pw):raise ValueError('请输入六位数字密码')
        reuse=retry and url==state['source'] and Path(state['out']).is_dir()
        if retry and not reuse:reset()
        if resume or reuse:
            if url!=state['source']:raise ValueError('链接已变更，请新建下载')
            base=Path(state['out'])
            if not base.is_dir() or base.resolve()!=base or any(f.is_symlink() for f in base.rglob('*')):
                raise ValueError('原文件夹已经变化，请新建下载')
        state.update(phase='running',job=secrets.token_hex(10),msg='正在核对分享链接…')
        resolved=state['resolved'] if resume else resolve_task(url)
        checkpoint()
        out=state['out'] if resume or reuse else create(state['folder'])
        state.update(out=out,source=url,resolved=resolved,msg='正在下载全部影像…')
        stats=attempt(resolved,pw,out,1 if resume else 3)
        checkpoint()
        n=count(out)
        state.update(count=n,total=stats['expected'],excluded=stats['excluded'])
        if stats['failed'] or not n or n!=stats['done'] or n!=stats['total'] or n!=stats['expected']:
            raise RuntimeError('有 %d 项影像下载失败'%stats['failed'] if stats['failed'] else '下载数量与影像清单不一致')
        with control:
            checkpoint()
            state.update(phase='success',msg='下载成功',source='',resolved='')
    except Stopped:
        reset()
    except Exception as e:
        reason=str(e) if type(e) in (RuntimeError,ValueError) and not isinstance(e,json.JSONDecodeError) else '请检查网络、组件和文件夹权限'
        if state['phase']=='stopping':return reset()
        if state['phase'] in ('running','pausing') and state['out']:
            try:n=count(state['out'])
            except OSError:n=state['count']
            state.update(phase='failed' if n else 'retry',msg='下载未完成，'+reason,count=n)
        else:
            if not state['out']:reset()
            state.update(notice=reason,msg='下载未完成' if state['phase']=='failed' else '准备就绪')
    finally:
        last=time.monotonic()
        state['busy']=False
        lock.release()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,data,kind='application/json'):
        self.send_response(200)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self' 'unsafe-inline'; img-src blob:; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'")
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.headers.get('Host')!=host:return self.send_error(404)
        if self.path=='/'+token+'/jsQR.js':
            return self.reply(Path(__file__).with_name('jsQR.js').read_bytes(),'application/javascript')
        if self.path!='/'+token:return self.send_error(404)
        self.reply(Path(__file__).with_name('index.html').read_bytes().replace(b'__QR_PATH__',('/'+token+'/jsQR.js').encode()),'text/html')
    def do_POST(self):
        global last
        if self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host or self.path!='/'+token or self.headers.get('Content-Type')!='application/json':return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<4096:raise ValueError()
            d=json.loads(self.rfile.read(n))
            a=d['act']
        except Exception:return self.send_error(400)
        last=time.monotonic()
        if a in ('pause','resume','stop'):command(a,d.get('job'))
        elif a=='quit' and not state['busy']:threading.Thread(target=httpd.shutdown).start()
        elif a in ('download','pick','reset','open') and lock.acquire(False):
            state['busy']=True
            threading.Thread(target=work,args=(a,d),daemon=True).start()
        snapshot=state.copy()
        for key in ('source','resolved'):snapshot.pop(key,None)
        if snapshot['phase'] in ('running','paused','pausing'):
            try:snapshot['count']=count(snapshot['out'])
            except OSError:pass
        self.reply(json.dumps(dict(snapshot,ready=bool(python()))).encode())
if __name__=='__main__':
    if sys.argv[1:]==['--expand']:
        print(expand(sys.stdin.read()))
        sys.exit(0)
    httpd=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    host='127.0.0.1:'+str(httpd.server_port)
    def idle():
        while True:
            time.sleep(20)
            if not state['busy'] and time.monotonic()-last>300:
                httpd.shutdown()
                return
    threading.Thread(target=idle,daemon=True).start()
    address=root/'local-502.json'
    label=json.dumps(dict(port=httpd.server_port,key=token))
    tmp=root/('address-'+secrets.token_hex(12))
    tmp.write_text(label)
    tmp.replace(address)
    try:
        httpd.serve_forever()
    finally:
        httpd.server_close()
        if address.exists() and address.read_text()==label:address.unlink()
