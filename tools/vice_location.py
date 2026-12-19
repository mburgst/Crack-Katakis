"""Locate a user-installed VICE without a workstation-specific path."""
from pathlib import Path
import ctypes
from ctypes import wintypes
import os
import shutil


def _candidates(value):
    path = Path(value).expanduser()
    if path.is_dir():
        for name in ('bin/x64sc.exe', 'x64sc.exe', 'bin/x64sc', 'x64sc'):
            yield path / name
    else:
        yield path


def _choose_windows():
    """Native file picker; works with embedded Python without Tkinter."""
    class OPENFILENAMEW(ctypes.Structure):
        _fields_ = [('lStructSize',wintypes.DWORD),('hwndOwner',wintypes.HWND),
            ('hInstance',wintypes.HINSTANCE),('lpstrFilter',wintypes.LPCWSTR),
            ('lpstrCustomFilter',wintypes.LPWSTR),('nMaxCustFilter',wintypes.DWORD),
            ('nFilterIndex',wintypes.DWORD),('lpstrFile',wintypes.LPWSTR),
            ('nMaxFile',wintypes.DWORD),('lpstrFileTitle',wintypes.LPWSTR),
            ('nMaxFileTitle',wintypes.DWORD),('lpstrInitialDir',wintypes.LPCWSTR),
            ('lpstrTitle',wintypes.LPCWSTR),('Flags',wintypes.DWORD),
            ('nFileOffset',wintypes.WORD),('nFileExtension',wintypes.WORD),
            ('lpstrDefExt',wintypes.LPCWSTR),('lCustData',wintypes.LPARAM),
            ('lpfnHook',ctypes.c_void_p),('lpTemplateName',wintypes.LPCWSTR),
            ('pvReserved',ctypes.c_void_p),('dwReserved',wintypes.DWORD),
            ('FlagsEx',wintypes.DWORD)]
    buffer = ctypes.create_unicode_buffer(32768)
    data = OPENFILENAMEW()
    data.lStructSize = ctypes.sizeof(data)
    data.lpstrFilter = 'VICE x64sc executable\0x64sc.exe\0All executables\0*.exe\0\0'
    data.lpstrFile = ctypes.cast(buffer,wintypes.LPWSTR)
    data.nMaxFile = len(buffer)
    data.lpstrTitle = 'Choose your installed VICE 3.10 bin\\x64sc.exe'
    data.Flags = 0x1000 | 0x0800 | 0x0008 | 0x80000  # file/path exist, keep cwd, Explorer
    dialog = ctypes.WinDLL('comdlg32',use_last_error=True)
    dialog.GetOpenFileNameW.argtypes = [ctypes.POINTER(OPENFILENAMEW)]
    dialog.GetOpenFileNameW.restype = wintypes.BOOL
    return Path(buffer.value) if dialog.GetOpenFileNameW(ctypes.byref(data)) else None


def locate_vice(explicit=None, pack_root=None, prompt=False, require_c1541=False):
    """Return x64sc Path: explicit, local optional runtime, VICE_HOME, PATH, picker.

    The final handoff does not include VICE. The optional local runtime lookup
    supports development validation directories only. Never searches whole
    drives or assumes the author's C64 Tools directory.
    """
    def acceptable(path):
        if not path.is_file() or path.name.lower() not in ('x64sc.exe','x64sc'):
            return False
        c1541 = path.with_name('c1541.exe' if path.suffix.lower()=='.exe' else 'c1541')
        return not require_c1541 or c1541.is_file()
    if explicit:
        for path in _candidates(explicit):
            if acceptable(path):return path.resolve()
        raise FileNotFoundError('VICE x64sc' + (' and sibling c1541' if require_c1541 else '') + ' not found at '+str(explicit))
    candidates=[]
    if pack_root:
        candidates.extend(_candidates(Path(pack_root)/'runtime/vice'))
    if os.environ.get('VICE_HOME'):
        candidates.extend(_candidates(os.environ['VICE_HOME']))
    for name in ('x64sc.exe','x64sc'):
        found=shutil.which(name)
        if found:candidates.append(Path(found))
    for path in candidates:
        if acceptable(path):return path.resolve()
    if prompt and os.name=='nt':
        selected=_choose_windows()
        if selected and acceptable(selected):return selected.resolve()
    raise FileNotFoundError('Install VICE 3.10 separately; select bin/x64sc.exe, set VICE_HOME to its folder, or pass --vice. '+
                            ('c1541 must be beside x64sc for this operation.' if require_c1541 else ''))
