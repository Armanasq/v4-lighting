"""Folders like those in /sys/class/leds, as the Linux kernel makes them, and what its drivers do with a color.

    folders = make(root)                  # {name of the light: its folder root/class/leds/NAME}
    folders = make(root, newest=False)    # the same without multi_max_intensity, as in kernels before 7.2
    shown(folder)                         # (r, g, b) from 0 to 1 that the light has now, from what is in the files
    DRIVERS                               # each driver in the kernel that registers a light with several colors
    BOARDS                                # those of single chips on boards with a device tree, not in normal PCs

Everything is read in torvalds/linux a79543c1 (master, December 2026). Paths are from there, "leds/" is drivers/leds/.
Only layouts, names and numbers are taken.

The files (leds/led-class.c 29-75, leds/led-class-multicolor.c 48-160, leds/led-triggers.c 131-157):
  brightness, max_brightness   "%u\\n". A brightness above the maximum is cut to it. Writing 0 also ends any trigger.
                               While the hardware itself runs the light (a trigger like chromeos-auto), READING FAILS with ENODATA.
                               Here that file is then empty, the nearest that a plain file has. Writing more than 0 ends such a trigger.
  multi_index                  names of the colors, "red green blue\\n", in any order, also white, amber, yellow
  multi_intensity              as many numbers in that order. Written with fewer, with more, or with text: EINVAL.
                               A write shows at once with the brightness that is set, so a dark light stays dark.
  multi_max_intensity          the largest of each, since 7.2. From then on more is cut to it; before, nothing was checked and the
                               number went on to the driver, so 255 with max_brightness 1 asks for 255 times too much.
  trigger                      "[none] ..." or "none ... [the one that is on] ...". " default" is the second word if the light has a trigger
                               of its own: writing "default" gives the light back (Documentation/ABI/testing/sysfs-class-led 77-81).
  uevent, power/, device, subsystem    as each device has them. "device" leads to the parent, whose "driver" names the driver.
                               The lights of an input device lie directly in its folder and that one has no driver link.
A second light with a name that exists gets "_1" at its end (led-class.c 455-474).

The color (led-class-multicolor.c 33-46): each part is brightness * intensity / max_brightness, rounded to the nearest.

DANGER, from reading: joystick rings (hid-msi, hid-oxp, hid-lenovo-go, hid-lenovo-go-s) have max_brightness 100 and no maximum of
their own for the colors, though the hardware takes 0..255 (0x99 = 153 is the default blue of three of them). So since 7.2 a color is cut to 100
of 255, 153 included as soon as anything is written. It cannot be brought back to what it was: only that driver's default can.
"""
import os
from pathlib import Path

KERNEL = "a79543c10b2022bbe6bc557a4c2f945f3b959e9e"
RINGS = ("hid-msi", "hid-oxp", "hid-lenovo-go", "hid-lenovo-go-s")  # their hardware takes 0..255 for a color
RGB = "red green blue"


def driver(name, file, pattern, colors, zones, stored, why):
    return {"driver": name, "file": file, "commit": KERNEL, "name": pattern, "colors": colors, "zones": zones, "stored": stored, "why": why}


# "driver" is what the link device/driver is called. "stored": is a change of the color written into permanent memory?
DRIVERS = [
    driver("playstation", "drivers/hid/hid-playstation.c", "input*:rgb:indicator", RGB, 1, "no",
           "DualSense and Edge. 1704-1711: starts with its own color each time, the driver sets blue 0 0 128 (1895). A color is part of the "
           "normal output report. The files say 0 0 0 at brightness 255 until somebody writes (904-917), so writing back what was read "
           "makes it dark. The DualShock 4 has four plain lights instead: input*:red, :green, :blue, :global (2753-2762)."),
    driver("lg-g15", "drivers/hid/hid-lg-g15.c", "g13:rgb:kbd_backlight", RGB, 1, "no",
           "Logitech G13. 124-126: keeps nothing over a power cycle, starts with 5a ff 6e. Name 1543."),
    driver("lg-g15", "drivers/hid/hid-lg-g15.c", "g15::kbd_backlight", RGB, 1, "no",
           "Logitech G510 (1301-1308, name 1380). The color at power on is a separate light, the next entry. On a G15 the same name is a "
           "plain light with a maximum of 2 (1285-1287)."),
    driver("lg-g15", "drivers/hid/hid-lg-g15.c", "g15::power_on_backlight_val", RGB, 1, "yes",
           "Logitech G510. 1297-1301: the \"power-on (reset) value\". Never write it: it is not a light but the stored color."),
    driver("steelseries", "drivers/hid/hid-steelseries.c", "steelseries::kbd_backlight", RGB, 1, "unknown",
           "MSI Raider A18 HX (1038:1122), name 567. One color for all keys, 524 bytes for each change; nothing is said about memory."),
    driver("steelseries", "drivers/hid/hid-steelseries.c", "steelseries::lightbar", RGB, 1, "unknown",
           "The same laptop's bar (1038:1161), name 569. One color for its zones."),
    driver("hid-msi", "drivers/hid/hid-msi.c", "msi_claw:rgb:joystick_rings", RGB, 1, "yes",
           "MSI Claw. 1300: SYNC_TO_ROM (0x22, 59) follows each change of color or brightness, 50 ms after the last write (1658-1671). "
           "An animation would wear out the memory. Name 1849."),
    driver("hid-oxp", "drivers/hid/hid-oxp.c", "oxp:rgb:joystick_rings", RGB, 1, "unknown",
           "OneXPlayer. 1077-1100 sends a color, 1325-1345 sends it only while the file effect says monocolor; no word about memory. Name 1389."),
    driver("hid-lenovo-go", "drivers/hid/hid-lenovo-go.c", "go:rgb:joystick_rings", RGB, 1, "unknown",
           "Legion Go. 1764-1772 writes the color into USR_LIGHT_PROFILE_1..3 (299-301), a profile of the user in the device: "
           "it probably stays, the source does not say so. Treat it as yes. Name 2265."),
    driver("hid-lenovo-go-s", "drivers/hid/hid-lenovo-go-s.c", "go_s:rgb:joystick_rings", RGB, 1, "unknown",
           "Legion Go S. 1276-1284 writes the same kind of profile (212-214). Treat it as yes. Name 1638."),
    driver("amd_halo_led", "drivers/platform/x86/amd/amd_halo_led.c", "amd_halo:multicolor:status", RGB, 1, "unknown",
           "Light bar of AMD's Halo box. The BIOS gets the color by WMI (229); what it keeps is not said. The driver leaves the light on at "
           "shutdown and reads the color at its start (275, 279). Name 249-250."),
    driver("uniwill", "drivers/platform/x86/uniwill/uniwill-acpi.c", "uniwill:rgb:status", RGB, 1, "unknown",
           "Light bar of Uniwill and Tuxedo laptops. Registers of the embedded controller, read back at the start (1640-1662). "
           "max_brightness 1, colors up to 36 or 200 (1662, 2838-2876). Name 1577-1581."),
    driver("uniwill", "drivers/platform/x86/uniwill/uniwill-acpi.c", "uniwill:rgb:kbd_backlight", RGB, 1, "unknown",
           "Keyboard of the same laptops, one color, up to 50 (355). Registers as above (1786-1795). 0 0 0 would call the maker's default, "
           "so the driver writes 1 1 1 (1776-1784). Name 1832-1836."),
    driver("cros-ec-led", "drivers/leds/leds-cros_ec.c", "chromeos:multicolor:*", "those of the board, from red green blue yellow white amber", 1, "unknown",
           "Chromebooks and Framework: charging, power, adapter, left, right (16-24, name 224-226). Not decoration: it shows the battery. "
           "Linux does not say; the EC's own source keeps the choice in RAM (coreboot/chrome-ec ad41bf94, common/led_common.c 17). "
           "Give it back with the trigger chromeos-auto (95-100, 221)."),
    driver("silicom-platform", "drivers/platform/x86/silicom-platform.c", "platled::*", "white yellow red; white amber red; red green blue yellow; red green blue amber",
           "5 or 3", "unknown", "Network boxes of Silicom: wan, sys, stat1..3 (407-451) or fp_left, fp_center, fp_right (579-601). Status lights, on or off."),
    driver("rtw89_*", "drivers/net/wireless/realtek/rtw89/led_mc.c", "rtw89-phy*-multicolor", "white red green blue", 1, "no",
           "Wi-Fi stick (rtw8852cu.c). 24-38 sets GPIO pins. On or off; shows the connection by its trigger (62-69)."),
]
# Names come from the device tree of the board, mostly "rgb:status". None of these sources says that a color is stored or that it is not.
BOARDS = [driver(name, "drivers/leds/" + file, pattern, colors, "device tree", "unknown", f"registered in line {line}; no memory is mentioned")
          for name, file, pattern, colors, line in (
    ("blinkm", "leds-blinkm.c", "blinkm-*:rgb:indicator", RGB, 713), ("lp50xx", "leds-lp50xx.c", "*", RGB, 537),
    ("lp55xx chips", "leds-lp55xx-common.c", "*", "device tree", 521), ("max77705-led", "leds-max77705.c", "*", "device tree", 206),
    ("leds-pca963x", "leds-pca963x.c", "*", "device tree", 415), ("sun50i-a100-ledc", "leds-sun50i-a100.c", "*", RGB, 521),
    ("leds-turris-omnia", "leds-turris-omnia.c", "*", RGB, 278), ("mt6360-led", "flash/leds-mt6360.c", "*", "device tree", 558),
    ("leds_group_multicolor", "rgb/leds-group-multicolor.c", "*", "device tree", 127), ("leds-ktd202x", "rgb/leds-ktd202x.c", "*", RGB, 436),
    ("lp5812", "rgb/leds-lp5812.c", "*", "device tree", 370), ("lp5860-spi", "rgb/leds-lp5860-core.c", "*", "device tree", 181),
    ("mt6370-indicator", "rgb/leds-mt6370-rgb.c", "*", "device tree", 845), ("ncp5623", "rgb/leds-ncp5623.c", "*", "device tree", 208),
    ("leds_pwm_multicolor", "rgb/leds-pwm-multicolor.c", "*", "device tree", 156), ("s2m-rgb", "rgb/leds-s2m-rgb.c", "*", "blue green red", 396),
    ("qcom-spmi-lpg", "rgb/leds-qcom-lpg.c", "rgb:status", "device tree", 1466))]


def make(root, newest=True):
    """One light of each kind. Numbers like 1-2 and input25 are examples; the rest is what the driver sets when it starts."""
    root, folders = Path(root), {}

    def device(bus, path, driver=None):
        folder = root / "devices" / path
        folder.mkdir(parents=True, exist_ok=True)
        if driver and not (folder / "driver").is_symlink():
            target = root / "bus" / bus / "drivers" / driver
            target.mkdir(parents=True, exist_ok=True)
            (folder / "driver").symlink_to(os.path.relpath(target, folder))
            (folder / "uevent").write_text(f"DRIVER={driver}\n")
        return folder

    def light(parent, name, brightness, maximum, trigger="[none] kbd-capslock disk-activity phy0radio", index=None, intensity=None,
              limit=None, own=False, **more):
        # A light on an input device has no folder "leds" between them: both belong to a class.
        folder = parent / name if parent.name.startswith("input") else parent / "leds" / name
        (folder / "power").mkdir(parents=True)  # ponytail: empty, the real one has the files of power management
        files = {"brightness": brightness, "max_brightness": maximum, "trigger": trigger, "uevent": None, **more}
        if own:  # LED_BRIGHT_HW_CHANGED: keys on the device change it too. Reading fails until that happens, so it is empty here
            files["brightness_hw_changed"] = None
        if index:
            files |= {"multi_index": index, "multi_intensity": intensity}
            if newest:
                files["multi_max_intensity"] = " ".join([str(limit or maximum)] * len(index.split()))
        for file, text in files.items():
            (folder / file).write_text("" if text is None else f"{text}\n")
        leds = root / "class" / "leds"
        leds.mkdir(parents=True, exist_ok=True)
        (folder / "device").symlink_to(os.path.join(os.path.relpath(parent.parent, folder), parent.name))
        (folder / "subsystem").symlink_to(os.path.relpath(leds, folder))
        (leds / name).symlink_to(os.path.relpath(folder, leds))
        folders[name] = leds / name

    def hid(port, ids, number, driver):
        return device("hid", f"pci0000:00/0000:00:14.0/usb1/{port}/{port}:1.0/0003:{ids}.{number:04X}", driver)

    pad = hid("1-1", "054C:0CE6", 1, "playstation")
    light(pad, "input25:rgb:indicator", 255, 255, index=RGB, intensity="0 0 0")  # and yet it is blue: the driver does not say so here
    old = hid("1-2", "054C:09CC", 2, "playstation")
    for color, brightness, maximum in (("red", 0, 255), ("green", 0, 255), ("blue", 64, 255), ("global", 1, 1)):
        light(old, f"input26:{color}", brightness, maximum)
    keys = hid("1-3", "046D:C22D", 3, "lg-g15")
    light(keys, "g15::kbd_backlight", 255, 255, index=RGB, intensity="0 255 0", own=True)
    light(keys, "g15::power_on_backlight_val", 255, 255, index=RGB, intensity="255 128 0")
    light(hid("1-4", "046D:C21C", 4, "lg-g15"), "g13:rgb:kbd_backlight", 255, 255, index=RGB, intensity="90 255 110", own=True)
    light(hid("1-5", "1038:1122", 5, "steelseries"), "steelseries::kbd_backlight", 0, 255, index=RGB, intensity="0 0 0")
    light(hid("1-6", "0DB0:1901", 6, "hid-msi"), "msi_claw:rgb:joystick_rings", 80, 100, index=RGB, intensity="36 34 90",
          effect="monocolor", effect_index="monocolor breathe chroma rainbow frostfire", enabled="true", enabled_index="true false",
          speed=10, speed_range="0-20")
    laptop = device("platform", "platform/INOU0000:00", "uniwill")
    if newest:  # without multi_max_intensity nothing would tell that 50 is all this one takes
        light(laptop, "uniwill:rgb:kbd_backlight", 2, 4, index=RGB, intensity="50 25 0", limit=50, own=True)
    # The hardware runs the next one: the battery light of a Chromebook. Reading its brightness fails.
    light(device("platform", "platform/cros-ec-led.1.auto", "cros-ec-led"), "chromeos:multicolor:charging", None, 100,
          "none default [chromeos-auto] kbd-capslock disk-activity phy0radio", index="red green amber", intensity="100 0 0",
          **({"trigger_may_offload_to_hw": "[chromeos-auto]"} if newest else {}))
    light(device("platform", "platform/silicom-platform.0", "silicom-platform"), "platled::wan", 0, 1, index="white yellow red", intensity="0 0 0")
    light(device("platform", "platform/soc/pwm", "qcom-spmi-lpg"), "rgb:status", 511, 511, index=RGB, intensity="511 256 0")
    # The example in Documentation/leds/leds-class-multicolor.rst; another order of the colors.
    light(device("platform", "platform/multi-led", "leds_pwm_multicolor"), "multicolor:status", 128, 255, index="green blue red",
          intensity="43 226 138")
    # No light for colors: white keys, caps lock, Wi-Fi.
    white = device("platform", "platform/INOU0000:01", "uniwill")  # another laptop; one has either white keys or colored ones
    light(white, "uniwill:white:kbd_backlight", 2, 4, own=True)
    device("serio", "platform/i8042/serio0", "atkbd")
    light(device(None, "platform/i8042/serio0/input/input3"), "input3::capslock", 0, 1, "none default [kbd-capslock] disk-activity phy0radio")
    light(device("pci", "pci0000:00/0000:00:14.3", "iwlwifi"), "phy0-led", 1, 1, "none default kbd-capslock disk-activity [phy0radio]")
    return folders


# What the names of the colors mean on a screen. The kernel does not say: yellow and amber are a choice made here.
MEANS = {"red": (1, 0, 0), "green": (0, 1, 0), "blue": (0, 0, 1), "white": (1, 1, 1), "yellow": (1, 1, 0), "amber": (1, .5, 0)}


def shown(folder):
    """The color (r, g, b) from 0 to 1 that the hardware shows, or None while it chooses for itself.

    ValueError: text that the kernel refuses, or a number that it hands to the hardware though it is too big for it.
    A plain light gives its color if the name has one (input26:red), else gray. A trigger of the kernel (phy0radio) may
    change the light at any time; what is here is the last brightness.
    ponytail: only looks at the files, so a program that breaks off between two writes is seen only if shown() is called there."""
    folder = Path(folder)
    text = {file: (folder / file).read_text() for file in ("brightness", "max_brightness", "trigger")}
    if not text["brightness"] and "[none]" not in text["trigger"]:
        return None
    link = folder / "device" / "driver"
    name, driver = folder.name, link.resolve().name if link.exists() else ""
    maximum = int(text["max_brightness"])
    brightness = min(number(text["brightness"].removesuffix("\n")), maximum)
    if not (folder / "multi_index").exists():
        color = next((MEANS[part] for part in name.split(":") if part in MEANS), (1, 1, 1))
        return tuple(part * brightness / maximum for part in color)
    colors = (folder / "multi_index").read_text().split()
    values = [number(value) for value in (folder / "multi_intensity").read_text().split()]
    if len(values) != len(colors):
        raise ValueError(f"{name}: {len(values)} numbers for {len(colors)} colors")
    try:
        limits = [int(limit) for limit in (folder / "multi_max_intensity").read_text().split()]
        values = list(map(min, values, limits))
    except FileNotFoundError:
        limits = [maximum] * len(colors)
    if driver in RINGS:
        limits = [255] * len(colors)
    if any(map(int.__gt__, values, limits)):
        raise ValueError(f"{name}: {values} is more than {limits}, and this kernel does not cut it")
    if name == "uniwill:rgb:kbd_backlight" and not any(values):
        values = [1, 1, 1]
    # Rings and that keyboard get the color and the brightness apart; for all others the kernel multiplies and rounds.
    apart = driver in RINGS or name == "uniwill:rgb:kbd_backlight"
    parts = [brightness * value / maximum if apart else (2 * brightness * value + maximum) // (2 * maximum) for value in values]
    return tuple(min(1, sum(part / limit * MEANS[color][i] for part, limit, color in zip(parts, limits, colors))) for i in range(3))


def number(text):
    if not (text.isascii() and text.isdigit()):
        raise ValueError(f"not a number: {text!r}")
    return int(text)


if __name__ == "__main__":
    import tempfile
    from fnmatch import fnmatch

    def refused(folder):
        try:
            return shown(folder) and False
        except ValueError:
            return True

    for newest in (True, False):
        with tempfile.TemporaryDirectory() as root:
            folders = make(root, newest)
            assert sorted(path.name for path in (Path(root) / "class/leds").iterdir()) == sorted(folders)
            for name, folder in folders.items():
                assert folder.is_symlink() and (folder / "subsystem").resolve() == Path(root).resolve() / "class/leds", name
                assert (folder / "multi_max_intensity").exists() == (newest and (folder / "multi_index").exists()), name
                driver = os.path.basename(os.path.realpath(folder / "device/driver")) if (folder / "device/driver").exists() else None
                assert (driver is None) == (name == "input3::capslock"), name
                if (folder / "multi_index").exists():  # each colored one is in the tables, under its driver and name
                    assert any(row["driver"] == driver and fnmatch(name, row["name"]) for row in DRIVERS + BOARDS), name
            assert os.readlink(folders["input25:rgb:indicator"] / "device") == "../../../0003:054C:0CE6.0001"
            assert os.readlink(folders["input3::capslock"] / "device") == "../../input3"

            # The kernel's own example, by hand: 128 * 138 / 255 = 69.3, 128 * 43 / 255 = 21.6, 128 * 226 / 255 = 113.4.
            # Its text says 69, 21, 113; its code rounds, so green is 22.
            example = folders["multicolor:status"]
            assert (example / "multi_index").read_bytes() == b"green blue red\n"
            assert shown(example) == (69 / 255, 22 / 255, 113 / 255), shown(example)
            assert shown(folders["rgb:status"]) == (1, 256 / 511, 0)
            assert shown(folders["input25:rgb:indicator"]) == (0, 0, 0)
            assert shown(folders["input26:blue"]) == (0, 0, 64 / 255)
            assert shown(folders["uniwill:white:kbd_backlight"]) == (.5, .5, .5)
            ring = folders["msi_claw:rgb:joystick_rings"]
            assert [round(255 * part, 6) for part in shown(ring)] == [28.8, 27.2, 72]  # 80 of 100
            (ring / "multi_intensity").write_text("255 0 0")
            (ring / "brightness").write_text("100")
            assert shown(ring) == ((100 if newest else 255) / 255, 0, 0), shown(ring)

            auto = folders["chromeos:multicolor:charging"]
            assert shown(auto) is None
            (auto / "brightness").write_text("100")
            assert shown(auto) == (1, 0, 0)
            wan = folders["platled::wan"]
            (wan / "brightness").write_text("1\n")
            (wan / "multi_intensity").write_text("0 0 1\n")
            assert shown(wan) == (1, 0, 0)
            (wan / "multi_intensity").write_text("0 0 255\n")
            assert refused(wan) if not newest else shown(wan) == (1, 0, 0)
            for wrong in ("1 2\n", "1 2 3 4\n", "1 -2 3\n", "1.5 2 3\n", ""):
                (example / "multi_intensity").write_text(wrong)
                assert refused(example), wrong
            if newest:
                keyboard = folders["uniwill:rgb:kbd_backlight"]
                assert shown(keyboard) == (.5, .25, 0)
                (keyboard / "multi_intensity").write_text("0 0 0\n")
                assert shown(keyboard) == (.01, .01, .01)
    assert {row["stored"] for row in DRIVERS + BOARDS} == {"no", "yes", "unknown"}
    print("kernel_leds.py: all as in the kernel's own example and by hand")
    for row in DRIVERS:
        print(f'{row["driver"]:18}{row["name"]:32}{row["stored"]}')
