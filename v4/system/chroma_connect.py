"""The switches of Razer Chroma > Connect, which say whether Chroma shows what V4 Lighting sends."""
import sys

APPS_KEY = r"SOFTWARE\Razer Chroma SDK\Apps"
APP_KEY = APPS_KEY + r"\V4Lighting.exe"


def control_problem():
    """Check Chroma Connect's switches. REST still accepts frames when a switch is off.

    Only Razer's own Connect page can turn one on: Razer writes these values with administrator rights, which this app does not have."""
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
    return "V4 Lighting is switched off in Razer Chroma. Open the Razer Chroma app, go to Connect and switch V4 Lighting on." if disabled else ""
