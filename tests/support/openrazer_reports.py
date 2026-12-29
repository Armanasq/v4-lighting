"""What OpenRazer's own kernel drivers send, made by compiling their functions outside the kernel. Used by tests/razer_check.py.

    reports(source, folder, {product: (rows, columns, colors, ways)}) -> {product: [(interface, microseconds, 90 bytes), ...]}

For each product: the version query, one frame with these colors, and the effect that hands the lights back, one per name in
`ways` ("" for the device as a whole). Three things are not theirs: the kernel around them, the device that answers "done" to
everything, and VARSTORE, which is 0 here because V4 Lighting never stores a color.

    settings(source, folder)(product, file, "write", what a program writes to it) -> ([90 bytes, ...], None)
    settings(source, folder)(product, file, "read", the arguments that the device answers with) -> ([90 bytes, ...], what a program reads)

One use of a file of OpenRazer's, such as "dpi" or "matrix_effect_wave", with VARSTORE as it is. None if its driver has nothing for this model.
"""
import re
import subprocess

STUBS = r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16, __be16; typedef uint32_t u32; typedef int32_t __s32; typedef unsigned long ulong; typedef unsigned uint;
struct usb_device { struct { u16 idProduct; } descriptor; };
struct device { void *data; struct device *parent; }; struct device_attribute; struct input_dev; struct mutex { int x; }; struct hrtimer { int x; };
struct hid_device { struct device dev; };
static struct usb_device usb;
#define __must_check
#define fallthrough ((void)0)
#define __packed __attribute__((packed))
#define KERN_ALERT
#define KERN_WARNING
#define ENOTSUPP 524
#define ARRAY_SIZE(a) (sizeof(a) / sizeof *(a))
#define DECLARE_BITMAP(name, bits) unsigned long name[1]
#define printk(...) 0
#define dev_warn(...) die("dev_warn")
#define dev_err(...) die("dev_err")
#define hid_warn(...) die("hid_warn")
#define hid_dbg(...) ((void)0)
#define WARN_ON(x) ((x) ? die("WARN_ON"), 1 : 0)
#define WARN_ONCE(x, ...) ((x) ? die("WARN_ONCE"), 1 : 0)
#define mutex_lock(m) ((void)0)
#define mutex_unlock(m) ((void)0)
#define clamp(v, lo, hi) ((v) < (lo) ? (lo) : (v) > (hi) ? (hi) : (v))
#define clamp_u8(v, lo, hi) clamp(v, lo, hi)
#define to_usb_device(device) ((void)(device), &usb)
#define dev_get_drvdata(d) ((d)->data)
#define sysfs_emit(buf, ...) sprintf(buf, __VA_ARGS__)
enum { HID_REQ_SET_REPORT = 9, HID_REQ_GET_REPORT = 1, USB_TYPE_CLASS = 0x20, USB_RECIP_INTERFACE = 1, USB_DIR_OUT = 0, USB_DIR_IN = 0x80, USB_CTRL_SET_TIMEOUT = 5000, GFP_KERNEL };
static void die(const char *what) { fprintf(stderr, "OpenRazer: %s\n", what); exit(3); }
static uint8_t answer[80]; static int answering;
static uint8_t last[90]; static unsigned index_; static int fresh;
static int usb_control_msg_send(struct usb_device *u, int endpoint, int request, int type, int value, unsigned index, const void *data, int size, int timeout, int flags)
{
    if (request != 9 || type != 0x21 || value != 0x300 || size != 90) die("another kind of message");
    memcpy(last, data, 90), index_ = index, fresh = 1;
    return 0;
}
static void fsleep(unsigned long us)
{
    if (!fresh) die("a pause that is not after a report");
    printf("%u %lu ", index_, us);
    for (int i = 0; i < 90; i++) printf("%02x", last[i]);
    puts(""), fresh = 0;
}
static int usb_control_msg_recv(struct usb_device *u, int endpoint, int request, int type, int value, unsigned index, void *data, int size, int timeout, int flags)
{
    memcpy(data, last, 90), *(uint8_t *)data = 2;
    if (answering) memcpy((uint8_t *)data + 8, answer, 80);
    return 0;
}
"""
MAIN = r"""
void print_erroneous_report(struct hid_device *hdev, struct razer_report *report, const char *message) { die(message); }
int main(int argc, char **argv)
{
    static struct DEVICE device; static struct device interface; static struct hid_device hid; static unsigned char buffer[4096]; static char text[256];
    hid.dev.data = &device, hid.dev.parent = &interface, device.hdev = &hid;
    ACCESSORY
    device.usb_pid = usb.descriptor.idProduct = (u16)strtol(argv[1], NULL, 16);
    size_t size = 0;
    for (char *c = argv[2]; *c; c += 2) { unsigned byte; sscanf(c, "%2x", &byte); buffer[size++] = (unsigned char)byte; }
    if (razer_attr_read_firmware_version(&hid.dev, NULL, text) <= 0 || strcmp(text, "v0.0\n")) die("version");
    if (razer_attr_write_matrix_custom_frame(&hid.dev, NULL, (char *)buffer, size) != (ssize_t)size) die("frame");
    if (razer_attr_write_matrix_effect_custom(&hid.dev, NULL, "1", 1) != 1) die("show");
    for (int i = 3; i < argc; i++) {
        WAYS
        die("no such way");
    }
}
"""
LIGHTS = tuple("matrix_effect_" + name for name in ("none", "static", "spectrum", "breath", "wave", "wheel", "reactive", "starlight"))
FILES = ("dpi", "dpi_stages", "poll_rate", "device_idle_time", "charge_low_threshold", "charge_level", "charge_status", "scroll_mode", "scroll_acceleration", "scroll_smart_reel", "firmware_version")
MAIN_SETTINGS = r"""
void print_erroneous_report(struct hid_device *hdev, struct razer_report *report, const char *message) { die(message); }
int main(int argc, char **argv)
{
    static struct DEVICE device; static struct device interface; static struct hid_device hid; static unsigned char buffer[4096]; static char text[256];
    hid.dev.data = &device, hid.dev.parent = &interface, device.hdev = &hid;
    ACCESSORY
    device.usb_pid = usb.descriptor.idProduct = (u16)strtol(argv[1], NULL, 16);
    size_t size = 0;
    for (char *c = argv[3]; *c; c += 2) { unsigned byte; sscanf(c, "%2x", &byte); buffer[size++] = (unsigned char)byte; }
    ssize_t got = -1;
    if (argv[2][0] == 'r') memcpy(answer, buffer, size), answering = (int)size;
    CALLS
    if (got <= 0) die("refused");
    printf("= ");
    for (int i = 0; i < got && argv[2][0] == 'r'; i++) printf("%02x", (unsigned char)text[i]);
}
"""
SAMPLES = {"dpi": bytes([3, 32, 3, 32]), "dpi_stages": bytes([1, *[3, 32] * 10]), "poll_rate": b"500", "device_idle_time": b"900", "charge_low_threshold": b"38", "scroll_mode": b"1",
           "scroll_acceleration": b"1", "scroll_smart_reel": b"1"}  # something to write to each
PARSERS = """
static int kstrtouint(const char *s, int base, unsigned *out) { *out = (unsigned)strtoul(s, NULL, 0); return 0; }
static int kstrtou16(const char *s, int base, u16 *out) { *out = (u16)strtoul(s, NULL, 0); return 0; }
static int kstrtou8(const char *s, int base, u8 *out) { *out = (u8)strtoul(s, NULL, 0); return 0; }
static int kstrtobool(const char *s, bool *out) { *out = *s == '1'; return 0; }
#define deathadder3_5g_set_dpi(...) die("another kind of message")
#define deathadder3_5g_set_poll_rate(...) die("another kind of message")
"""
COMMON = r"razer_send_control_msg", r"razer_send_control_msg_old_device", r"razer_get_usb_response", r"razer_calculate_crc", r"get_razer_report"
SEND = "razer_get_report_params", "razer_get_report", "razer_send_payload", "razer_send_payload_no_response"
WRITE = "razer_attr_write_matrix_"


def _function(text, name):
    found = re.search(rf"^[\w *]*\b{name}\([^;{{]*?\)\n\{{.*?^\}}", text, re.M | re.S)
    return found[0] + "\n" if found else ""


def _bare(text):
    return re.sub(r"^\s*#include.*$", "", text, flags=re.M)


def _program(source, folder, name, device):
    """The driver, compiled. Returns the path, or raises CalledProcessError."""
    read = {file: (source / "driver" / file).read_text() for file in ("razercommon.c", "razercommon.h", "razerchromacommon.c", "razerchromacommon.h", f"{name}_driver.c", f"{name}_driver.h")}
    text = read[f"{name}_driver.c"]
    common, stored = re.subn(r"#define VARSTORE\s+0x01", "#define VARSTORE 0x00", _bare(read["razercommon.h"]))
    assert stored == 1, "VARSTORE is written in another way now"
    zones = dict(re.findall(r"(razer_attr_write_\w+_matrix_effect_spectrum)\([^{]*\{\s*return (razer_attr_write_matrix_effect_spectrum_common)", text))
    ways = {"": WRITE + "effect_spectrum", **{function[17:-len("_matrix_effect_spectrum")]: function for function in zones}}
    calls = "\n".join(f'        if (!strcmp(argv[i], "{way or "-"}")) {{ if ({function}(&hid.dev, NULL, "1", 1) != 1) die("hand back"); continue; }}' for way, function in ways.items())
    code = [STUBS, common, *(_function(read["razercommon.c"], function) for function in COMMON), _bare(read["razerchromacommon.h"]), _bare(read["razerchromacommon.c"]),
            _bare(read[f"{name}_driver.h"]), "static int razer_get_active_varstore(void *device) { return VARSTORE; }",
            "static int razer_set_device_mode() { die(\"a change of the device mode\"); }\nint razer_send_argb_msg(struct hid_device *h, unsigned char c, size_t s, void const *d) { die(\"a long report\"); }", *(_function(text, function) for function in SEND),
            _function(text, "razer_attr_read_firmware_version"), _function(text, WRITE + "custom_frame"), _function(text, WRITE + "effect_custom"),
            _function(text, WRITE + "effect_spectrum"), _function(text, WRITE + "effect_spectrum_common"), *(_function(text, function) for function in zones),
            MAIN.replace("WAYS", calls).replace("DEVICE", device).replace("ACCESSORY", "device.usb_dev = &usb;" * (name == "razeraccessory"))]
    (folder / f"{name}.c").write_text("\n".join(code))
    subprocess.run(["cc", "-std=gnu11", "-w", "-o", folder / name, folder / f"{name}.c"], check=True)
    return folder / name


def reports(source, folder, wanted):
    programs = {name: _program(source, folder, name, device) for name, device in
                (("razerkbd", "razer_kbd_device"), ("razermouse", "razer_mouse_device"), ("razeraccessory", "razer_accessory_device"))}
    ids = {name: {int(number, 16): key for key, number in re.findall(r"#define\s+(USB_DEVICE_ID_RAZER_\w+)\s+(0x\w+)", (source / f"driver/{name}_driver.h").read_text())} for name in programs}
    tables = {name: (source / f"driver/{name}_driver.c").read_text().split("_devices[] = {")[1] for name in programs}
    found = {}
    for product, (rows, columns, colors, ways) in wanted.items():
        name, = [name for name in programs if product in ids[name] and re.search(rf"\b{ids[name][product]}\b", tables[name])]
        frame = b"".join(bytes((row, 0, columns - 1)) + colors[row * columns * 3:(row + 1) * columns * 3] for row in range(rows))
        run = subprocess.run([programs[name], f"{product:x}", frame.hex(), *(way or "-" for way in ways)], capture_output=True, text=True)
        assert run.returncode == 0, f"{product:04x}: {run.stderr}"
        found[product] = [(int(index), int(pause), bytes.fromhex(report)) for index, pause, report in map(str.split, run.stdout.splitlines())]
    return found


def settings(source, folder):
    """A function that says what OpenRazer sends for one use of a file, see above."""
    programs = {}
    for name, device in (("razerkbd", "razer_kbd_device"), ("razermouse", "razer_mouse_device"), ("razeraccessory", "razer_accessory_device")):
        read = {file: (source / "driver" / file).read_text() for file in ("razercommon.c", "razercommon.h", "razerchromacommon.c", "razerchromacommon.h", f"{name}_driver.c", f"{name}_driver.h")}
        text = read[f"{name}_driver.c"]
        functions = {way + file: function for file in (*FILES, *(LIGHTS if name != "razermouse" else ())) for way in ("read ", "write ") if (function := _function(text, f"razer_attr_{way.strip()}_{file}"))}
        calls = "\n".join(f'    if (!strcmp(argv[2], "{way}")) got = razer_attr_{way.replace(" ", "_")}(&hid.dev, NULL, {"text" if way[0] == "r" else "(char *)buffer, size"});' for way in functions)
        code = [STUBS, _bare(read["razercommon.h"]), *(_function(read["razercommon.c"], function) for function in COMMON), _bare(read["razerchromacommon.h"]), _bare(read["razerchromacommon.c"]),
                _bare(read[f"{name}_driver.h"]), PARSERS, "static int razer_set_device_mode() { die(\"a change of the device mode\"); }\nstatic int razer_get_active_varstore(void *device) { return VARSTORE; }", *(_function(text, function) for function in SEND), *functions.values(), MAIN_SETTINGS.replace("CALLS", calls).replace("DEVICE", device).replace("ACCESSORY", "device.usb_dev = &usb;" * (name == "razeraccessory"))]
        (folder / f"{name}-settings.c").write_text("\n".join(code))
        subprocess.run(["cc", "-std=gnu11", "-w", "-o", folder / f"{name}-settings", folder / f"{name}-settings.c"], check=True)
        listed = text.split("_devices[] = {")[1]
        for key, number in re.findall(r"#define\s+(USB_DEVICE_ID_RAZER_\w+)\s+(0x\w+)", read[f"{name}_driver.h"]):
            if re.search(rf"\b{key}\b", listed):
                programs[int(number, 16)] = folder / f"{name}-settings"

    def ask(product, file, way, data):
        if product not in programs:
            return None
        run = subprocess.run([programs[product], f"{product:x}", f"{way} {file}", bytes(data).hex()], capture_output=True, text=True)
        assert run.returncode in (0, 3), f"{product:04x} {way} {file}: {run.stderr}"
        *sent, said = run.stdout.split("\n") if run.returncode == 0 else [None]
        return said and ([bytes.fromhex(line.split()[2]) for line in sent], bytes.fromhex(said[2:]) if way == "read" else None)
    return ask


def owned(source, folder, coverage):
    """{product: [(number of the setting in v4hid.c, the largest resolution (0x10000 more if it is one byte each way) or the codes of the rates (0x100 more for the newer message), [report to read, *reports to write])]}
    of all mice and keyboards of which OpenRazer's service lists a setting, but for those that `coverage`, docs/research/coverage/razer.json, leaves without."""
    from make_catalog import hardware
    from make_razer import RATES, SETTINGS
    ask, found = settings(source, folder), {}
    left = {(id, name) for models in coverage["settings"]["without"].values() for id, names in models.items() for name in names}
    for *_, attribute in hardware(source):
        product = attribute("USB_PID")
        for number, (name, (file, get, _)) in enumerate(SETTINGS.items()):
            byte = name == "dpi" and "get_dpi_xy_byte" in attribute("METHODS")
            if get + "_byte" * byte not in attribute("METHODS") or (f"1532:{product:04x}", name) in left:
                continue
            sample = bytes([30, 30]) if byte else SAMPLES.get(file)
            read, write = ask(product, file, "read", bytes(80)), ask(product, file, "write", sample) if file in SAMPLES else ((), None)
            assert read and write and len(read[0]) == 1, f"{product:04x} {name}: OpenRazer's own code refuses it"
            most = attribute("DPI_MAX") + 0x10000 * byte if name in ("dpi", "stages") else 0
            if name == "rate":
                newer = write[0][0][7] == 0x40
                most = sum((8000 if newer else 1000) // rate for rate in attribute("POLL_RATES") or RATES) + 0x100 * newer
            found.setdefault(product, []).append((number, most, [*read[0], *write[0]]))
    return found
