import os,sys,subprocess,time,urllib.request,json
from pathlib import Path
root=(Path(os.environ['LOCALAPPDATA']) if os.name=='nt' else Path.home()/'Library/Application Support')/'DICOM-Downloader'
root.mkdir(mode=0o700,parents=True,exist_ok=True)
def python():
    return Path(sys.executable).with_name('python.exe') if os.name=='nt' else Path(sys.executable)
flags={'creationflags':0x08000000} if os.name=='nt' else {}
address=root/'local-502.json'
def active():
    try:
        d=json.loads(address.read_text())
        port=int(d['port'])
        key=d['key']
        if not key or not key.replace('_','').replace('-','').isalnum() or not 1<=port<=65535:return
        url='http://127.0.0.1:%d/%s'%(port,key)
        client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with client.open(url,timeout=0.65) as r:
            if b'DICOM-5.0.2' in r.read(65536):return url
    except Exception:pass
def launch():
    with (root/'start-50.lock').open('a') as lock:
        if os.name=='nt':
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_LOCK,1)
        else:
            import fcntl
            fcntl.flock(lock,fcntl.LOCK_EX)
        url=active()
        if not url:
            with (root/'startup-50.log').open('w') as log:
                child=subprocess.Popen([python(),'-X','utf8','-I','-B',str(Path(__file__).with_name('server.py'))],
                       cwd=Path(__file__).resolve().parent,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=os.name!="nt",close_fds=True,**flags)
            for i in range(200):
                time.sleep(.05)
                url=active()
                if url:break
                if child.poll() is not None:break
            if not url:
                print('服务启动失败。', (root/'startup-50.log').read_text(errors='replace')[-900:])
                return 1
        try:
            if os.name=='nt':os.startfile(url)
            else:subprocess.run(['/usr/bin/open',url],timeout=4,check=True)
        except (OSError,subprocess.SubprocessError):
            print('无法打开浏览器，请检查默认浏览器设置。')
            pass
            return 1
        print('影像助手已启动，请切换到默认浏览器。')
        return 0
if __name__=='__main__':sys.exit(launch())
