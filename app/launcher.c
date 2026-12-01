#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>
int WINAPI wWinMain(HINSTANCE h,HINSTANCE prev,LPWSTR arg,int show) {
    wchar_t base[32768], python[32768], script[32768], cmd[65536];
    if(!GetModuleFileNameW(NULL,base,32768)) return 1;
    wchar_t *slash=wcsrchr(base,L'\\'); if(!slash) return 1; *slash=0;
    _snwprintf(python,32768,L"%ls\\runtime\\pythonw.exe",base);
    _snwprintf(script,32768,L"%ls\\app\\desktop.py",base);
    _snwprintf(cmd,65536,L"\"%ls\" \"%ls\"",python,script);
    STARTUPINFOW si={0}; si.cb=sizeof(si); PROCESS_INFORMATION pi={0};
    if(!CreateProcessW(python,cmd,NULL,NULL,FALSE,CREATE_NO_WINDOW,NULL,base,&si,&pi)) {
        MessageBoxW(NULL,L"Unable to start Coupang PDF Studio. Please reinstall the application.",L"Coupang PDF Studio",MB_OK|MB_ICONERROR);return 1;
    }
    CloseHandle(pi.hThread);CloseHandle(pi.hProcess);return 0;
}
