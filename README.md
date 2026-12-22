# 北京云影像下载助手

在电脑上备份北京市电子胶片系统分享的 CT 和核磁影像，保存为 DICOM 文件。独立开发的本地工具，非医院或平台官方产品。仅用于本人或已获授权的检查。

## 下载便携版 5.0.2

| 电脑 | 下载 ZIP | 解压后双击 |
| --- | --- | --- |
| Mac · Apple 芯片（M 系列） | [下载 Mac Apple 芯片版](https://github.com/fan0406/beijing-dicom-downloader/raw/main/downloads/DICOM-Downloader-5.0.2-Mac-AppleSilicon.zip) | DICOM-Downloader.app |
| Mac · Intel | [下载 Mac Intel 版](https://github.com/fan0406/beijing-dicom-downloader/raw/main/downloads/DICOM-Downloader-5.0.2-Mac-Intel.zip) | DICOM-Downloader.app |
| Windows 10 / 11 · x64 | [下载 Windows 版](https://github.com/fan0406/beijing-dicom-downloader/raw/main/downloads/DICOM-Downloader-5.0.2-Windows-x64.zip) | DICOM-Downloader.exe |

只需下载上表中对应的一份 ZIP，完整解压，保留文件夹结构。无需安装 Python 或 Git。Mac 可在「关于本机」查看芯片。若链接未直接下载，请打开 [downloads](downloads) 选择对应 ZIP，再点 Download raw file。

便携测试版未做开发者签名和公证，系统可能拦截。请勿关闭安全防护。[SHA-256 校验值](downloads/SHA256SUMS.txt) 可用于核对下载是否完整。

## 如何备份

1. 双击启动，默认浏览器会打开本机页面。拖入分享二维码截图，或粘贴分享链接。
2. 输入六位访问密码，选择非共享的本地保存位置，点「开始下载」。每次新任务自动创建一个独立目录。
3. 暂停后可在当前页继续。停止会保留已写入文件并返回首页。当次失败且已有文件时，可点「继续下载剩余部分」。退出后不能恢复任务。
4. 看到「下载成功」后点「立即查看」，在访达或资源管理器中找到整个检查文件夹。用完请点「退出助手」。

二维码在本机识别。下载时电脑直接连接影像平台，需有效授权和网络。仅支持已适配的北京市电子胶片系统分享链接，无法处理需微信验证的页面。导出范围为可获取的影像序列，不含 SR 结构化报告。任务完成不保证与医院归档完全一致，不能代替正式诊断。

## 下载后怎么看

CT 和核磁均可选用以下任一软件。导入整个检查目录，保留所有序列子目录。

### [Weasis](https://weasis.org/en/getting-started/download-dicom-viewer/) · 快速翻片

1. 把检查文件夹拖到 Weasis 空白主窗口中央。也可打开 **Import DICOM → Local Device**，选择文件夹，包含子目录并点击 **Import**。
2. 在左侧按日期找到检查，双击序列缩略图，把鼠标移到图像上滚动翻层。

[Weasis 官方导入说明](https://weasis.org/en/tutorials/dicom-import/)

### [3D Slicer](https://download.slicer.org/) · 多平面查看与三维重建

1. 点击左上角 **DCM → Import DICOM files**，选择检查文件夹。
2. 进入 **Show DICOM database**，依次选择患者、检查、序列，点 **Load**。导入完成后还需加载才会显示图像。
3. CT 可先选薄层序列，跳过 Scout 定位片。核磁可分别选择 TRA（横断）、COR（冠状）、SAG（矢状）查看原始采集方向。
4. 右上角三维窗口可能默认空白。查看 CT 骨骼可进入 **Volume Rendering**，选择 CT 序列，打开眼睛图标并选择 **CT-Bone**。

[3D Slicer 官方导入说明](https://slicer.readthedocs.io/en/latest/user_guide/modules/dicom.html)

## 隐私及反馈

DICOM 可能包含姓名、检查编号等个人信息。请勿在 Issues 或公开仓库上传影像、二维码、分享链接、密码及含个人资料的截图。反馈时只需提供系统、软件版本和脱敏后的报错。

## 项目与依赖

[界面及本地服务](src/app) · [Windows 启动器](src/start.c) · [打包脚本](src/pack.py)

下载组件基于 [ct-dicom-exporter](https://github.com/acshameless/ct-dicom-exporter/tree/2d604552b3a4d538c44a86c37fd6d9f76418a198)（MIT），二维码识别使用 [jsQR](https://github.com/cozmo/jsQR)（Apache-2.0）。第三方组件许可证随便携包提供。打包脚本依赖预先准备的运行环境、各平台 wheel 及编译好的启动器，普通用户直接使用上方 ZIP 即可。
