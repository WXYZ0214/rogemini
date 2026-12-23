Add-Type -TypeDefinition @'
using System;using System.Runtime.InteropServices;
public static class CC{[DllImport("kernel32.dll")]public static extern bool FreeConsole();[DllImport("kernel32.dll")]public static extern bool AttachConsole(uint p);[DllImport("kernel32.dll")]public static extern bool SetConsoleCtrlHandler(IntPtr h,bool a);[DllImport("kernel32.dll")]public static extern bool GenerateConsoleCtrlEvent(uint e,uint g);
public static string Send(uint pid){FreeConsole();if(!AttachConsole(pid))return "attachfail "+Marshal.GetLastWin32Error();SetConsoleCtrlHandler(IntPtr.Zero,true);bool r=GenerateConsoleCtrlEvent(0,0);System.Threading.Thread.Sleep(500);FreeConsole();return "sent "+r;}}
'@; [CC]::Send([uint32]$args[0])