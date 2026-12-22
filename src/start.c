#define UNICODE
#include <windows.h>
int WINAPI wWinMain(HINSTANCE h,HINSTANCE old, LPWSTR args,int show){
 WCHAR dir[2048],app[2304],cmd[4096];
 DWORD n=GetModuleFileNameW(NULL,dir,2048);
 if(n==0||n>=2048)return 1;
 while(n&&dir[n-1]!=L'\\')--n;
 dir[n]=0;
 lstrcpyW(app,dir);lstrcatW(app,L"runtime\\pythonw.exe");
 lstrcpyW(cmd,L"\"");lstrcatW(cmd,app);lstrcatW(cmd,L"\" -I -B -X utf8 \"app\\launch.py\"");
 STARTUPINFOW si={0}; si.cb=sizeof(si);PROCESS_INFORMATION pi={0};
 if(CreateProcessW(app,cmd,NULL,NULL,FALSE,CREATE_NO_WINDOW,NULL,dir,&si,&pi)){
   WaitForSingleObject(pi.hProcess,INFINITE);DWORD result=1;GetExitCodeProcess(pi.hProcess,&result);
   CloseHandle(pi.hProcess);CloseHandle(pi.hThread);if(result==0)return 0;
 }
 MessageBoxW(NULL,L"请完整解压 ZIP 后再打开。若仍失败，请查看本地诊断文件或运行备用启动。",L"DICOM 影像助手",MB_ICONERROR);
 return 1;
}
