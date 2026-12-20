"""Advance the local welcome and map information panels on a new TF2 process only."""
import ctypes, time, subprocess
from ctypes import wintypes as w

def tf_window(proc):
    user=ctypes.windll.user32
    result=[]
    @ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def inspect(hwnd,_):
        p=w.DWORD()
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(p))
        if p.value==proc.pid:
            name=ctypes.create_unicode_buffer(80)
            user.GetClassNameW(hwnd,name,len(name))
            if name.value=='Valve001':result.append(hwnd)
        return True
    user.EnumWindows(inspect,0)
    return w.HWND(result[0]) if len(result)==1 else None
def proceed(proc,hwnd):
    # Window messages target only the TF2 window that was just launched.
    # This never changes focus or posts a keystroke to the desktop.
    user=ctypes.windll.user32
    pid=w.DWORD()
    user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
    if proc.poll() is not None or pid.value!=proc.pid:return False
    key=13
    bits=1 | (user.MapVirtualKeyW(key,0)<<16)
    if not user.PostMessageW(hwnd,0x100,key,bits):return False
    time.sleep(.075)
    user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
    if proc.poll() is not None or pid.value!=proc.pid:return False
    return bool(user.PostMessageW(hwnd,0x101,key,bits|0xc0000000))
def launch(args,tf,dst,**popen_options):
    # Do not automate regular TF2, online servers or demo windows.
    if not ('-noip' in args and '-insecure' in args and args[-2:]==['+map','cp_process_f12'] and
            args[0]==str(tf/'tf_win64.exe') and args[args.index('-game')+1]==str(dst)):
        raise ValueError('This action is only available in a Greenline local session.')
    log=dst/'console.log'
    pos=log.stat().st_size if log.is_file() else 0
    proc=subprocess.Popen(args,cwd=tf,**popen_options)
    until=time.monotonic()+120
    tail=b''
    while proc.poll() is None and time.monotonic()<until:
        try:
            if log.stat().st_size<pos:pos=0
            with log.open('rb') as f:
                f.seek(pos)
                tail=(tail+f.read())[-32768:]
                pos=f.tell()
        except OSError:pass
        if b'GL_CHARACTER team=' in tail and b'GREENLINE_IN_GAME' in tail:
            hwnd=tf_window(proc)
            if hwnd:
                time.sleep(.22)
                if proceed(proc,hwnd):
                    time.sleep(.72)
                    proceed(proc,hwnd)
            break
        time.sleep(.10)
    return proc

