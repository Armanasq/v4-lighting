"""Starts the simulated lights and the service as the window checks do, and prints what the service says."""
import subprocess, sys, time
sys.path[:0] = ["tests"]
import smoke_test as smoke
import window_check as wc


def diag():
    lights = wc.Bytes()
    wc.display(1440, 900)
    r = subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], capture_output=True, text=True)
    print("select", r.returncode, r.stdout[-500:], r.stderr[-1500:])
    for i in range(6):
        time.sleep(2)
        print(2 * i + 2, "s: keyboard lit", lights.all("keyboard", wc.ICE), flush=True)
    if not lights.all("keyboard", wc.ICE):
        r = subprocess.run(["timeout", "-s", "INT", "12", sys.executable, "-X", "faulthandler", "-X", "dev", smoke.APP / "v4lighting.py", "--service"], capture_output=True, text=True)
        print("again", r.returncode, r.stdout[-3000:], r.stderr[-5000:])
    for path in sorted(smoke.TMP.rglob("*.log*")):
        print("=====", path, path.stat().st_size, "\n" + path.read_text(errors="replace")[-6000:])
    print(subprocess.run("ps -eo pid,etimes,stat,args | grep v4lighting | grep -v grep; dmesg 2>/dev/null | tail -5", shell=True, capture_output=True, text=True).stdout)


smoke.diag = diag
smoke.section("diag")
