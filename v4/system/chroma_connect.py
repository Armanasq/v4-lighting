"""The switches of Razer Chroma > Connect, which say whether Chroma shows what V4 Lighting sends."""
import sys

APPS_KEY = r"SOFTWARE\Razer Chroma SDK\Apps"
APP_KEY = APPS_KEY + r"\V4Lighting.exe"


def control_problem(*, reclaim=False):
    """Check Chroma Connect's switches. REST still accepts frames when a switch is off."""
    if sys.platform != "win32":
        return ""
    import winreg

    try:
        read = winreg.KEY_QUERY_VALUE | winreg.KEY_WOW64_32KEY
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, APPS_KEY, access=read) as key:
            if winreg.QueryValueEx(key, "Enable")[0] == 0:
                return "Chroma Apps are disabled. Turn them on in Razer Chroma > Connect."
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, APP_KEY, access=read) as key:
            disabled = winreg.QueryValueEx(key, "Enable")[0] == 0
    except OSError:
        return ""  # Chroma may not be installed yet or may use a different installation layout.
    if not disabled:
        return ""
    if reclaim:
        try:
            access = winreg.KEY_SET_VALUE | winreg.KEY_WOW64_32KEY
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, APP_KEY, access=access) as key:
                winreg.SetValueEx(key, "Enable", 0, winreg.REG_DWORD, 1)
        except OSError:
            pass
        else:
            return ""
    return "V4 Lighting is disabled in Razer Chroma > Connect. Enable its entry or select V4 Lighting here to retry."
