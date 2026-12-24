#!/usr/bin/env python3
"""Logitech devices that answer in another way than the one of each family in tests/families. All are simulated.

    python3 tests/native/logitech_check.py

Pass criteria, written before the first run. Times are allowed 0.1 s for a busy computer:
 G560       the colors of four zones are the bytes that claudiosanches/g560-led publishes for "solid ff6600", apart from our mark
            and the byte "no ramp", which are as in OpenRGB's G933 driver
 G933       says that it has no function 8 (Solaar's dump of one): its colors come all the same, with the same bytes as in OpenRGB's driver
 old        versions 0 and 1 of feature 8070 know no byte for "volatile", with or without function 8: an error, and nothing was asked but
            the root and the feature set
 mat        a Powerplay pad is asked and lit as number 7
 others     a mouse without feature 8070, a G915 X, a G515, another keyboard and a device with 200 zones: an error, and nothing but the questions before
 G4         a G915 with all keys: the light in row 4, column 0 is zone 183, alone in its report, and then the frame
            ends. A whole frame lights the 117 zones that OpenRGB's G915 driver counts (full_led_count)
 asleep     a device that sleeps (10 .. 8F .. 09) is an error at once, after one report
 not ours   an answer that repeats another zone, effect or page than the question is passed over: the question comes 3 times in all, then
            it is error -110. If the second answer is right, the device is lit
 busy end   a keyboard is busy for 150 ms after the first frameEnd: no error, the frame as always, and only frameEnd again, every 10 ms or more
 busy       always busy, on a cable (error 8) and behind a receiver (8F with 7): the first question again every 10 ms or more until 250 ms
            after the first, nothing else, and then error -16
 lost       a keyboard whose first answer is lost: the first question again after 0.4 s, nothing else twice, and it is lit. One that never
            answers: the first question 3 times, then error -110
 hostile    busy for 200 ms before each answer. A zone with 255 effects and no fixed color: an error within 3.4 s. A keyboard that is so
            in a whole frame: an error within 2.4 s
 hand-back  a mouse sleeps when the lights are given back. It wakes after 0.5 s: no error, only that report, at most every 90 ms, the last
            one after it woke. It never wakes: the same within 1.4 s, then an error. A headset that refuses: one report and an error at once
 radio      behind a receiver no two reports closer than 10 ms, and after a frame of n reports the next begins no sooner than n x 20 ms
            after it, nor than 50 ms. One changed light sends only its zones
"""
import ctypes
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent)]
import families_check as check  # noqa: E402

MARGIN = .1


def line(begins, answers):
    return f"o {begins} {answers.ljust(40, '0')}"


def refuse(begins, error):
    """The answer of a HID++ 2.0 device: FF, feature, function and mark, error."""
    return line(begins, f"{begins[:4]}ff{begins[4:8]}{error:02x}")


def refuse_for(begins, error):
    """The answer of a receiver, or of a device that is not there: short, 8F."""
    return f"o {begins} 10{begins[2:4]}8f{begins[4:8]}{error:02x}00"


def write(entry, answers):
    """Other answers from now on, at any time during a call."""
    (entry / "new").write_text("\n".join(answers) + "\n")
    os.replace(entry / "new", entry / "answers")


def so_far(entry):
    """The reports of this call, 17 bytes before each, still kept for later."""
    try:
        return (entry / "sent").read_bytes()
    except FileNotFoundError:
        return b""


def changing(begins, ms, answers):
    """Other answers `ms` after the first report that begins so."""
    def watch(entry, over):
        while bytes.fromhex(begins) not in so_far(entry):
            if over.wait(.002):
                return
        if not over.wait(ms / 1000):
            write(entry, answers)
    return watch


def slowly(begins, ms, answers, right):
    """Busy for `ms` after each new report that begins with one of `begins`, then right(report) answers it."""
    busy = [refuse(b, 8) for b in begins]

    def watch(entry, over):
        write(entry, busy + answers)
        last, since, told = b"", 0, True
        while not over.wait(.002):
            now = so_far(entry)[-20:]
            if now != last:
                last, since, told = now, time.monotonic(), not now.hex().startswith(tuple(begins))
            elif not told and time.monotonic() - since > ms / 1000:
                write(entry, [right(last.hex()), *busy, *answers])
                told = True
    return watch


def main(folder):
    from v4.devices.backends import hid
    driver, zones, keys = hid.load("logitech"), check.told("logitech-zones"), check.told("logitech-g915")
    mouse = check.told("logitech-receiver")
    tried = []

    def run(number, f, answers, *frames, interface=None, opening=None, drawing=None, closing=None):
        """Opens, draws, gives back and closes. `opening`, `drawing` (the first frame) and `closing` change the answers during that
        call. Each part of what comes back has error, reports, times (ms) and seconds; not opened, those of the frames are empty."""
        entry = check.device(Path(folder), f, number, interface=interface, name=f"hidraw{len(tried)}")
        tried.append(number)
        write(entry, answers)

        def call(what, change=None):
            over = threading.Event()
            helper = threading.Thread(target=change, args=(entry, over)) if change else None
            if helper:
                helper.start()
            begin = time.monotonic()
            result = what()
            seconds = time.monotonic() - begin
            over.set()
            if helper:
                helper.join()
            sent = check.sent(entry)
            return result, SimpleNamespace(error=0, reports=[r for _, r, _ in sent], times=[when / 1e6 for *_, when in sent], seconds=seconds)

        error = ctypes.c_int()
        handle, opened = call(lambda: driver.hl_open(str(entry / "node").encode(), 0, ctypes.byref(error), None, 0), opening)
        opened.error = error.value or (0 if handle else -1)
        nothing = SimpleNamespace(error=opened.error, reports=[], times=[], seconds=0)
        got = SimpleNamespace(opening=opened, frames=[nothing] * len(frames), closing=nothing)
        if handle:
            time.sleep(.02)
            for i, rgb in enumerate(frames):
                error, got.frames[i] = call(lambda: driver.hl_frame(handle, rgb, len(rgb)), None if i else drawing)
                got.frames[i].error = error
            error, got.closing = call(lambda: driver.hl_release(handle), closing)
            got.closing.error = error
            driver.hl_close(handle)
        return got

    def color(count, version=3, dev="ff", eight=None, effects=2):
        """Feature 8070 has number 4 and `count` zones, each with "off" and "fixed color"."""
        return [line(f"11{dev}00050001", f"11{dev}00050100"), line(f"11{dev}011501", f"11{dev}01150001"),
                line(f"11{dev}00058070", f"11{dev}00050400{version:02x}"), line(f"11{dev}011504", f"11{dev}01158070"), line(f"11{dev}0405", f"11{dev}0405{count:02x}"),
                *(line(f"11{dev}0415{zone:02x}", f"11{dev}0415{zone:02x}0001{effects:02x}") for zone in range(min(count, 4))),
                *(line(f"11{dev}0425{zone:02x}{effect:02x}", f"11{dev}0425{zone:02x}{effect:02x}00{effect:02x}") for zone in range(min(count, 4)) for effect in (0, 1)),
                eight or line(f"11{dev}0485", f"11{dev}0485"), line(f"11{dev}0435", f"11{dev}0435")]

    def reports(answered):
        return [r for _, r in answered]

    def gaps(times):
        return [b - a for a, b in zip(times, times[1:])] or [0]

    def again(part, first, count, ms):
        """This report `count` times or as many as a range has, no closer than `ms`, and nothing else."""
        return len(part.reports) in count and set(part.reports) == {first} and (len(part.reports) < 2 or min(gaps(part.times)) >= ms)

    first_keys, two = keys.OPENING[0][1], bytes((1, 2, 3, 4, 5, 6))
    before = check.colors(132)
    no_eight = refuse("11ff0485", 7)

    def g560():
        got = run("046d:0a78", zones, color(4), bytes.fromhex("ff6600") * 4, interface=2).frames[0]
        published = [bytes.fromhex(f"11ff043a0{zone}01ff66000000000000000000000000") for zone in range(4)]
        sent = got.reports[1:]
        return not got.error and [r[:3] + b"\x3a" + r[4:9] + b"\0" + r[10:] for r in sent] == published and all(r[3] == 0x35 and r[9] == 2 for r in sent), sent and sent[0].hex(" ")

    def g933():
        got = run("046d:0a5b", zones, color(2, eight=no_eight), two).frames[0]
        wanted = [bytes([0x11, 0xFF, 4, 0x35, zone, 1, *rgb, 2]) + bytes(10) for zone, rgb in enumerate(((1, 2, 3), (4, 5, 6)))]
        return not got.error and got.reports[1:] == wanted, [r.hex(" ") for r in got.reports[-1:]]

    def old():
        got = [run("046d:0a5b", zones, color(2, version, eight=eight), two).opening for version in (0, 1) for eight in (None, no_eight)]
        return all(g.error < 0 and len(g.reports) in (3, 4) and all(r[2] < 2 for r in g.reports) for g in got), [(g.error, len(g.reports)) for g in got]

    def mat():
        got = run("046d:c53a", mouse, color(1, 4, "07"), b"\x09\x08\x07")
        sent = got.opening.reports + got.frames[0].reports
        return not got.frames[0].error and {r[1] for r in sent} == {7} and sent[-1][4:10] == bytes((0, 1, 9, 8, 7, 2)), sent[-1:] and sent[-1].hex(" ")

    def others():
        got = [run("046d:c539", mouse, mouse.ANSWERS[:2] + [line("11010005", "11010005")]).opening, run("046d:0a5b", zones, color(200)).opening]
        got += [run("046d:c547", keys, [line("11010315", "11010315" + name.hex()), *keys.ANSWERS]).opening for name in (b"G915 X LIGHTSPEE", b"G515 LS TKL\0\0\0\0\0", b"PRO X Wireless\0\0")]
        wanted = [reports(mouse.OPENING[:3]), reports(zones.OPENING[:5]), *[reports(keys.OPENING[:5])] * 3]
        return all(g.error < 0 for g in got) and [g.reports for g in got] == wanted, [(g.error, len(g.reports)) for g in got]

    def g4():
        every = [line(f"11010b0500{page:02x}", f"11010b0500{page:02x}" + "ff" * 14) for page in range(3)]
        whole, one = run("046d:c541", keys, every + keys.ANSWERS, before, before[:88 * 3] + bytes((250, 3, 128)) + before[89 * 3:]).frames
        count = sum(len([z for z in r[4::4] if z not in (0, 255)]) for r in whole.reports[1:-1])
        return not whole.error and not one.error and count == 117 and one.reports == [bytes((0x11, 1, 11, 0x15, 183, 250, 3, 128, 0xFF)) + bytes(11), bytes((0x11, 1, 11, 0x75)) + bytes(16)], (
            f"{count} zones lit, {[r.hex(' ') for r in one.reports]}")

    def asleep():
        got = run("046d:c539", mouse, [refuse_for("11010005", 9)]).opening
        return got.error == -121 and len(got.reports) == 1, (got.error, len(got.reports))

    def not_ours():
        """(family, number, how many questions come before, the wrong answer)"""
        tries, ok, said = [(zones, "046d:0afe", 5, line("11ff041500", "11ff04150100020401")), (zones, "046d:0afe", 7, line("11ff04250001", "11ff042500000001")),
                           (mouse, "046d:c539", 5, line("1101071500", "11010715010001")), (keys, "046d:c547", 10, line("11010b050001", "11010b050000" + "ff" * 14))], True, []
        for f, number, at, wrong in tries:
            asked, rgb = reports(f.OPENING), check.colors(f.LIGHTS)
            never = run(number, f, [wrong, *f.ANSWERS]).opening
            then = run(number, f, [wrong, *f.ANSWERS], rgb, opening=changing(asked[at].hex(), 200, f.ANSWERS))
            ok &= never.error == -110 and never.reports == asked[:at] + [asked[at]] * 3
            ok &= not then.frames[0].error and then.opening.reports == asked[:at + 1] + asked[at:] and then.frames[0].reports == reports(f.frame(rgb))
            said.append((never.error, len(never.reports), then.frames[0].error, len(then.opening.reports)))
        return ok, said

    def busy_end():
        end = keys.END[1].hex()
        got = run("046d:c547", keys, [refuse(end[:8], 8), *keys.ANSWERS], before, drawing=changing(end, 150, keys.ANSWERS)).frames[0]
        wanted = reports(keys.frame(before))
        ends = got.times[len(wanted) - 1:]
        return (not got.error and got.reports[:len(wanted)] == wanted and set(got.reports[len(wanted) - 1:]) == {keys.END[1]} and 5 <= len(ends) <= 18
                and 150 <= ends[-1] - ends[0] < 250 and min(gaps(ends)) >= 10), f"error {got.error}, {len(ends)} times frameEnd in {ends[-1] - ends[0] if ends else 0:.0f} ms"

    def busy():
        got = [run("046d:0a5b", zones, [refuse("11ff0005", 8)]).opening, run("046d:c539", mouse, [refuse_for("11010005", 7)]).opening]
        return all(g.error == -16 and again(g, reports(f.OPENING)[0], range(10, 28), 10) and 200 <= g.times[-1] - g.times[0] <= 270 and g.seconds < .4 + MARGIN for g, f in zip(got, (zones, mouse))), (
            [(g.error, len(g.reports), f"{g.seconds:.2f} s") for g in got])

    def lost():
        got = run("046d:c547", keys, keys.ANSWERS[1:], before, opening=changing(first_keys.hex(), 200, keys.ANSWERS))
        mute = run("046d:c547", keys, keys.ANSWERS[1:]).opening
        waits = gaps(got.opening.times)[:1] + gaps(mute.times)
        return (not got.frames[0].error and got.opening.reports == [first_keys, *reports(keys.OPENING)] and got.frames[0].reports == reports(keys.frame(before))
                and mute.error == -110 and mute.reports == [first_keys] * 3 and all(390 <= wait <= 400 + 1000 * MARGIN for wait in waits)), (
            f"error {got.frames[0].error}; never an answer: error {mute.error}, {len(mute.reports)} reports in {mute.seconds:.2f} s")

    def hostile():
        effects = slowly(["11ff0425"], 200, color(1, effects=255), lambda r: line(r, r[:12] + "0003"))
        opened = run("046d:0a5b", zones, [refuse("11ff0425", 8), *color(1, effects=255)], opening=effects).opening
        each = ["11010a55", "11010b15", "11010b75"]
        drawn = run("046d:c547", keys, keys.ANSWERS, before, drawing=slowly(each, 200, keys.ANSWERS, lambda r: line(r, r[:14]))).frames[0]
        asked, shown = (len(dict.fromkeys(g.reports)) for g in (opened, drawn))
        return (opened.error < 0 and opened.seconds <= 3.4 + MARGIN and asked > 8 and len({r[5] for r in opened.reports if r[2:4] == b"\x04\x25"}) > 3
                and drawn.error < 0 and drawn.seconds <= 2.4 + MARGIN and shown > 3), (
            f"opening: error {opened.error} after {opened.seconds:.2f} s and {asked} questions; frame: error {drawn.error} after {drawn.seconds:.2f} s and {shown} reports")

    def hand_back():
        give, sleeps = mouse.GIVE[1], [refuse_for(mouse.GIVE[1].hex()[:10], 9), *mouse.ANSWERS]
        wakes = run("046d:c539", mouse, sleeps, two, closing=changing(give.hex(), 500, mouse.ANSWERS))
        never = run("046d:c539", mouse, sleeps, two)
        headset = run("046d:0afe", zones, [refuse_for(zones.GIVE[1].hex()[:10], 9), *zones.ANSWERS], two)
        parts = [g.closing for g in (wakes, never, headset)]
        return (not any(g.frames[0].error for g in (wakes, never, headset)) and not wakes.closing.error and again(wakes.closing, give, range(4, 8), 90)
                and wakes.closing.times[-1] - wakes.closing.times[0] >= 500 and wakes.closing.seconds < .8 and never.closing.error < 0 and again(never.closing, give, range(7, 13), 90)
                and .7 <= never.closing.seconds <= 1.4 + MARGIN and headset.closing.error < 0 and again(headset.closing, zones.GIVE[1], (1,), 0) and headset.closing.seconds < MARGIN), (
            [(p.error, len(p.reports), f"{p.seconds:.2f} s") for p in parts])

    def radio():
        ok, said = True, []
        for f, number in (keys, "046d:c547"), (mouse, "046d:c539"):
            light = f.LIGHTS * 2 // 3 + 1 if f is keys else 1
            frames = [check.colors(f.LIGHTS)]
            for new in bytes((9, 9, 9)), bytes((8, 8, 8)):
                frames.append(frames[-1][:light * 3] + new + frames[-1][light * 3 + 3:])
            frames += [check.colors(f.LIGHTS, 1), check.colors(f.LIGHTS, 2), check.colors(f.LIGHTS, 3)]
            got = run(number, f, f.ANSWERS, *frames)
            parts = [got.opening, *got.frames, got.closing]
            close = min(gaps([when for part in parts for when in part.times]))
            late = [b.times[0] - a.times[0] - max(20 * len(a.reports), 50) for a, b in zip(got.frames, got.frames[1:]) if a.times and b.times]
            whole = [reports(f.frame(rgb)) for rgb in frames]
            wanted = [whole[0], *(reports(f.part(light, rgb)) for rgb in frames[1:3]), *(w[1:] for w in whole[3:])]
            ok &= not any(p.error for p in parts) and [p.reports for p in got.frames] == wanted and len(late) == 5 and close >= 10 and min(late) >= -1
            said.append(f"{[len(p.reports) for p in got.frames]} reports, at least {close:.1f} ms apart, frames begin {min(late, default=0):.1f} ms after the first moment they may")
        return ok, "; ".join(said)

    for name, what in (("G560", g560), ("G933", g933), ("old", old), ("mat", mat), ("others", others), ("G4", g4), ("asleep", asleep), ("not ours", not_ours), ("busy end", busy_end),
                       ("busy", busy), ("lost", lost), ("hostile", hostile), ("hand-back", hand_back), ("radio", radio)):
        try:
            ok, detail = what()
        except Exception as problem:  # whatever a driver makes of this, it is a failed check
            ok, detail = False, f"{type(problem).__name__}: {problem}"
        check.check(name, ok, detail)
    print(f"Logitech check: {'PASS' if all(check.results) else 'FAIL'}, {sum(check.results)} of {len(check.results)}")
    return not all(check.results)


def begin():
    """Compiles the simulated devices and runs main() with them. Also a driver that crashes, hangs or doesn't compile ends in a FAIL."""
    with tempfile.TemporaryDirectory() as folder:
        try:
            subprocess.run(["cc", "-shared", "-fPIC", "-o", f"{folder}/fake.so", HERE.parent / "support/fake_hid.c", "-ldl"], check=True)
            run = subprocess.run([sys.executable, "-B", __file__, "--inside", folder], timeout=120, stderr=subprocess.PIPE, text=True, cwd=HERE.parent.parent, env={
                **os.environ, "LD_PRELOAD": f"{folder}/fake.so", "XDG_CACHE_HOME": f"{folder}/cache"})
        except (OSError, subprocess.SubprocessError) as problem:
            check.check("run", False, problem)
            return 1
        if run.returncode not in (0, 1) or run.stderr:
            check.check("run", False, f"ended with {run.returncode}: {' '.join(run.stderr.split())[-600:]}")
        return int(run.returncode != 0 or bool(run.stderr))


if __name__ == "__main__":
    sys.exit(main(sys.argv[2]) if sys.argv[1:2] == ["--inside"] else begin())
