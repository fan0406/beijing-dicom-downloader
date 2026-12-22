import zipfile,plistlib,shutil,os,sys
from pathlib import Path as P
pkg=next(P('.').glob('ct-dicom-exporter-*'))
def addapp(dest,site,arch):
    shutil.copytree('app',dest,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(pkg/'src/ct_dicom_exporter',site/'ct_dicom_exporter',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copy(pkg/'LICENSE',dest/'ct-dicom-exporter-LICENSE.txt')
    for wh in P(arch).glob('*.whl'):
        with zipfile.ZipFile(wh) as z:
            for f in z.namelist():
                if 'pydicom/data/test_files/' not in f and 'pydicom/data/charset_files/' not in f and not f.lower().endswith(('.dcm','.dicom')):z.extract(f,site)
def mac(folder,arch):
    bundle=folder/'DICOM-Downloader.app/Contents'
    exe=bundle/'MacOS/start'
    exe.parent.mkdir(parents=True,exist_ok=True)
    dest=bundle/'Resources'
    rt=dest/'runtime'
    base=next(P('pbs').glob('cpython-3.12.16-macos-'+arch+'-none'))
    (rt/'bin').mkdir(parents=True,exist_ok=True)
    shutil.copy2(base/'bin/python3.12',rt/'bin')
    shutil.copytree(base/'lib',rt/'lib',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','pip','pip-*.dist-info','pkgconfig','ensurepip'))
    addapp(dest,rt/'lib/python3.12/site-packages','macosx_11_0_'+('arm64' if arch=='aarch64' else arch))
    pl=plistlib.loads(P('Info.plist').read_bytes())
    pl.update(CFBundleIdentifier='local.dicom.downloader.v5',CFBundleName='DICOM Downloader',CFBundleVersion='502',CFBundleShortVersionString='5.0.2',LSMinimumSystemVersion='11.0',NSDesktopFolderUsageDescription='将影像保存到您选择的文件夹。',NSDownloadsFolderUsageDescription='将影像保存到您选择的文件夹。',NSDocumentsFolderUsageDescription='将影像保存到您选择的文件夹。')
    (bundle/'Info.plist').write_bytes(plistlib.dumps(pl))
    exe.write_text('''#!/bin/sh
umask 077
cd "$(dirname "$0")/../Resources" || exit 1
./runtime/bin/python3.12 -I -B -X utf8 launch.py || /usr/bin/osascript -e 'display alert "影像助手未启动" message "请检查芯片版本和解压目录，或双击同目录的备用启动查看提示。"'
''')
    exe.chmod(0o755)
    alt=folder/'备用启动.command'
    alt.write_text('''#!/bin/sh
umask 077
cd "$(dirname "$0")/DICOM-Downloader.app/Contents/Resources" || exit 1
./runtime/bin/python3.12 -I -B -X utf8 launch.py || { echo "请检查系统版本、芯片及解压位置，按回车退出"; read -r key; }
''')
    alt.chmod(0o755)
def windows(folder):
    rt=folder/'runtime'
    with zipfile.ZipFile('python-3.12.10-embed-amd64.zip') as z:z.extractall(rt)
    (rt/'python312._pth').write_text('python312.zip\n.\nLib/site-packages\nimport site\n')
    addapp(folder/'app',rt/'Lib/site-packages','win_amd64')
    shutil.copy2('DICOM-Downloader.exe',folder)
    (folder/'Start-Diagnostic.cmd').write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\nchcp 65001 >nul\r\nruntime\\python.exe -I -B -X utf8 app\\launch.py\r\nif errorlevel 1 pause\r\n')
for tag,arch in [('Mac-AppleSilicon','aarch64'),('Mac-Intel','x86_64'),('Windows-x64','win')]:
    folder=P('v502')/tag/'DICOM-Downloader-5'
    folder.mkdir(exist_ok=True,parents=True)
    win=arch=='win'
    if win:windows(folder)
    else:mac(folder,arch)
    head=('Windows 10/11 x64，适用 Intel 或 AMD 64 位电脑。先选「全部解压」至本地较短路径，保留 runtime 和 app 文件夹，双击 DICOM-Downloader.exe。备用入口为 Start-Diagnostic.cmd。' if win else ('Apple 芯片（M 系列）' if arch=='aarch64' else 'Intel')+' Mac，macOS 11 或以上。解压后双击 DICOM-Downloader.app，备用启动.command 需要和应用放在同一文件夹。')
    note=P('usage.txt').read_text()
    (folder/'使用说明.txt').write_text('DICOM 影像助手 5.0.2 便携测试版\n'+head+'''
无需安装 Python、Git 或下载组件。打开后请在默认浏览器操作。请先退出旧版。应用未使用开发者证书签名或公证，系统可能拦截，勿关闭系统安全防护。只使用可信来源的原包。
仅供本人或已获授权的检查备份。生成的 DICOM 来自平台可导出数据，不能替代医院原始档案和诊断。适用于北京市电子胶片系统。
1. 选择、'''+note+'''5. 用完请点网页「退出助手」。本地界面仅监听 127.0.0.1，下载需连接医院网络。软件不预置患者资料。分享给他人请转发原始 ZIP，避免误传下载目录和诊断日志。

'''+P('viewing.txt').read_text()+'''
组件来源
https://github.com/acshameless/ct-dicom-exporter 0.1.3 (2d60455) MIT
https://github.com/cozmo/jsQR Apache-2.0
Python 3.12，aiohttp、pydicom 等依赖已内置。许可证随包提供。
''',encoding='utf-8-sig')
    out=P('../downloads')/('DICOM-Downloader-5.0.2-'+tag+'.zip')
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for f in sorted(folder.rglob('*')):
            if f.is_file():
                assert not f.is_symlink() and f.suffix.lower() not in ['.dcm','.log','.webp']
                z.write(f,f.relative_to(P('v502')/tag))
    print(out,out.stat().st_size,flush=True)
