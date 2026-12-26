/* The Windows side of the drivers on hid_light.h, see hid_windows.h. It is built into one library with all of them.
 *
 * A node is named by the instance id of the USB interface's device, which all of its collections have as their parent. Before anything
 * is opened for reading or writing:
 *  - Never NEVER below, whatever a product list or a driver says.
 *  - Only USB.
 *  - Never an interface with a collection that can report keys, or one of whose collections can't be inspected. To inspect one, it is
 *    opened with no access, which lets nobody read or write it.
 * Every wait ends. A request that Windows can't take back keeps its memory, so it can't write into anything that is used again.
 *
 * Tests: tests/support/fake_hid_windows.c takes the place of the calls to Windows (HW_FAKE).
 */
#define HID_WINDOWS_C
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <setupapi.h>
#include <cfgmgr32.h>
#include <hidsdi.h>
#include <wchar.h>
#include <wctype.h>
#include "hid_windows.h"
#ifdef HW_FAKE
#include HW_FAKE
#endif

/* The keyboard and rear lights of MSI Titan laptops, where a wrong report has ended the backlight of two for good, the input device that
 * SteelSeries GG adds beside them, and the MSI M99 Pro mouse. The app has other ways to each: these drivers have none. */
static const struct { uint16_t vendor, product; } NEVER[] = {{0x1038, 0x113a}, {0x1038, 0x1146}, {0x1038, 0x2054}, {0x04d9, 0xa31c}};

enum { HW_NODE = 1 << 30, HW_NODES = 64, HW_PARTS = 16, HW_FOUND = 512, HW_PAGES = 32, PATH = 520, NAME = 256 };
enum { SEND_MS = 5000, STUCK_MS = 1000 };
enum { INPUTS, OUTPUTS, FEATURES, KINDS };
/* IOCTL_HID_SET_FEATURE and IOCTL_HID_GET_FEATURE of hidclass.h. HidD_SetFeature() and HidD_GetFeature() send these, but wait without end */
#define SET_FEATURE 0x000B0191
#define GET_FEATURE 0x000B0192

struct io { OVERLAPPED over; uint8_t data[]; };
struct found { wchar_t path[PATH], parent[NAME]; };
struct part { /* one collection */
    wchar_t path[PATH];
    HANDLE handle;
    DWORD access, got;
    USHORT page, usage, length[KINDS]; /* length: of the longest report with its number, as Windows tells it */
    uint8_t has[KINDS][256];
    uint16_t bytes[KINDS][256];         /* of a report without its number, 0: not known */
    uint16_t pages[HW_PAGES];
    int page_count, ready;
    struct io *reading;
};
struct node {
    struct part part[HW_PARTS];
    int parts, numbered, keys, gone, interface;
    uint16_t vendor, product, release;
    unsigned long long hash;
    HANDLE mutex;
    char name[128]; /* what the device calls itself */
    size_t length;
    uint8_t descriptor[HID_MAX_DESCRIPTOR_SIZE];
};

static struct node *NODES[HW_NODES];
static SRWLOCK TABLE = SRWLOCK_INIT;

static int fail(int error)
{
    errno = error;
    return -1;
}

static int windows_error(DWORD error)
{
    switch (error) {
    case ERROR_DEVICE_NOT_CONNECTED: case ERROR_FILE_NOT_FOUND: case ERROR_PATH_NOT_FOUND: case ERROR_DEV_NOT_EXIST: case ERROR_NO_SUCH_DEVICE:
        return ENODEV;
    case ERROR_ACCESS_DENIED: return EACCES;
    case ERROR_SHARING_VIOLATION: return EBUSY;
    case ERROR_SEM_TIMEOUT: case ERROR_OPERATION_ABORTED: case WAIT_TIMEOUT: return ETIMEDOUT;
    case ERROR_GEN_FAILURE: return EPIPE; /* a device that refuses a report */
    default: return EIO;
    }
}

static void utf8(const wchar_t *wide, char *out, int size)
{
    if (!WideCharToMultiByte(CP_UTF8, 0, wide, -1, out, size, NULL, NULL))
        *out = 0;
}

static int wide(const char *text, wchar_t *out, int size) { return MultiByteToWideChar(CP_UTF8, 0, text, -1, out, size) > 0; }

static int never(uint16_t vendor, uint16_t product)
{
    for (size_t i = 0; i < sizeof NEVER / sizeof *NEVER; i++)
        if (NEVER[i].vendor == vendor && NEVER[i].product == product)
            return 1;
    return 0;
}

/* The same by the instance id, so that such a device is not even inspected. */
static int never_named(const wchar_t *id)
{
    wchar_t upper[NAME], number[32];
    size_t i = 0;
    for (; id[i] && i < NAME - 1; i++)
        upper[i] = towupper(id[i]);
    upper[i] = 0;
    for (size_t k = 0; k < sizeof NEVER / sizeof *NEVER; k++) {
        swprintf(number, sizeof number / sizeof *number, L"VID_%04X&PID_%04X", NEVER[k].vendor, NEVER[k].product);
        if (wcsstr(upper, number))
            return 1;
    }
    return 0;
}

static unsigned long long hash_of(const wchar_t *id)
{
    unsigned long long hash = 0xcbf29ce484222325ULL; /* FNV-1a */
    for (; *id; id++)
        hash = (hash ^ towupper(*id)) * 0x100000001b3ULL;
    return hash;
}

/* The collections of all HID devices, with the device that each is part of. */
static int list_all(struct found *list)
{
    GUID guid;
    HidD_GetHidGuid(&guid);
    HDEVINFO devices = SetupDiGetClassDevsW(&guid, NULL, NULL, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE);
    if (devices == INVALID_HANDLE_VALUE)
        return 0;
    int count = 0;
    SP_DEVICE_INTERFACE_DATA interface = {.cbSize = sizeof interface};
    for (DWORD i = 0; count < HW_FOUND && SetupDiEnumDeviceInterfaces(devices, NULL, &guid, i, &interface); i++) {
        union { SP_DEVICE_INTERFACE_DETAIL_DATA_W head; char room[sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_W) + PATH * sizeof(wchar_t)]; } detail;
        detail.head.cbSize = sizeof detail.head;
        SP_DEVINFO_DATA device = {.cbSize = sizeof device};
        DEVINST parent;
        if (!SetupDiGetDeviceInterfaceDetailW(devices, &interface, &detail.head, sizeof detail, NULL, &device) ||
            CM_Get_Parent(&parent, device.DevInst, 0) != CR_SUCCESS || CM_Get_Device_IDW(parent, list[count].parent, NAME, 0) != CR_SUCCESS)
            continue;
        list[count].parent[NAME - 1] = 0;
        wcsncpy(list[count].path, detail.head.DevicePath, PATH - 1);
        list[count].path[PATH - 1] = 0;
        count++;
    }
    SetupDiDestroyDeviceInfoList(devices);
    return count;
}

static int is_keys(USAGE page, USAGE usage) { return page == 7 || (page == 1 && (usage == 6 || usage == 7)); }

static void add_page(struct part *part, USAGE page)
{
    for (int i = 0; i < part->page_count; i++)
        if (part->pages[i] == page)
            return;
    if (part->page_count < HW_PAGES)
        part->pages[part->page_count++] = page;
}

/* The report numbers of one kind and their sizes, from what Windows kept of the description. */
static int sizes(struct node *node, struct part *part, int kind, PHIDP_PREPARSED_DATA data, USHORT values, USHORT buttons)
{
    static const HIDP_REPORT_TYPE TYPE[KINDS] = {HidP_Input, HidP_Output, HidP_Feature};
    uint32_t bits[256] = {0};
    uint8_t unknown[256] = {0};
    HIDP_VALUE_CAPS *value = calloc(values ? values : 1, sizeof *value);
    HIDP_BUTTON_CAPS *button = calloc(buttons ? buttons : 1, sizeof *button);
    int ok = value && button && (!values || HidP_GetValueCaps(TYPE[kind], value, &values, data) == HIDP_STATUS_SUCCESS) &&
             (!buttons || HidP_GetButtonCaps(TYPE[kind], button, &buttons, data) == HIDP_STATUS_SUCCESS);
    for (int i = 0; ok && i < values; i++) {
        uint8_t id = value[i].ReportID;
        part->has[kind][id] = 1;
        bits[id] += (uint32_t)value[i].BitSize * (value[i].ReportCount ? value[i].ReportCount : 1);
        add_page(part, value[i].UsagePage);
        node->keys |= value[i].UsagePage == 7 || value[i].LinkUsagePage == 7;
    }
    for (int i = 0; ok && i < buttons; i++) {
        uint8_t id = button[i].ReportID;
        part->has[kind][id] = 1;
        unknown[id] = 1; /* Windows doesn't say how wide these are */
        add_page(part, button[i].UsagePage);
        node->keys |= button[i].UsagePage == 7 || button[i].LinkUsagePage == 7;
    }
    free(value);
    free(button);
    int numbers = 0;
    for (int id = 0; id < 256; id++)
        numbers += part->has[kind][id];
    for (int id = 0; ok && id < 256 && part->length[kind]; id++) {
        if (!part->has[kind][id])
            continue;
        node->numbered |= id != 0;
        uint32_t size = (bits[id] + 7) / 8;
        if (numbers == 1) /* the longest one is the only one */
            part->bytes[kind][id] = (uint16_t)(part->length[kind] - 1);
        else if (!unknown[id] && size < part->length[kind])
            part->bytes[kind][id] = (uint16_t)size;
    }
    return ok;
}

static int inspect_part(struct node *node, struct part *part, HANDLE handle)
{
    HIDD_ATTRIBUTES about = {.Size = sizeof about};
    PHIDP_PREPARSED_DATA data = NULL;
    HIDP_CAPS caps;
    if (!HidD_GetAttributes(handle, &about))
        return -EACCES;
    node->vendor = about.VendorID;
    node->product = about.ProductID;
    node->release = about.VersionNumber;
    if (never(node->vendor, node->product) || !HidD_GetPreparsedData(handle, &data))
        return -EACCES;
    int ok = HidP_GetCaps(data, &caps) == HIDP_STATUS_SUCCESS;
    if (ok) {
        part->page = caps.UsagePage;
        part->usage = caps.Usage;
        part->length[INPUTS] = caps.InputReportByteLength;
        part->length[OUTPUTS] = caps.OutputReportByteLength;
        part->length[FEATURES] = caps.FeatureReportByteLength;
        node->keys |= is_keys(caps.UsagePage, caps.Usage);
        ULONG count = caps.NumberLinkCollectionNodes;
        HIDP_LINK_COLLECTION_NODE *links = calloc(count ? count : 1, sizeof *links);
        ok = links && (!count || HidP_GetLinkCollectionNodes(links, &count, data) == HIDP_STATUS_SUCCESS);
        for (ULONG i = 0; ok && i < count; i++) {
            add_page(part, links[i].LinkUsagePage);
            node->keys |= is_keys(links[i].LinkUsagePage, links[i].LinkUsage);
        }
        free(links);
        ok = ok && sizes(node, part, INPUTS, data, caps.NumberInputValueCaps, caps.NumberInputButtonCaps) &&
             sizes(node, part, OUTPUTS, data, caps.NumberOutputValueCaps, caps.NumberOutputButtonCaps) &&
             sizes(node, part, FEATURES, data, caps.NumberFeatureValueCaps, caps.NumberFeatureButtonCaps);
    }
    HidD_FreePreparsedData(data);
    return ok ? 0 : -EACCES;
}

/* One item of a report descriptor, `tag` without the bits for its size. Too long a one is left at full length, which no reader takes. */
static void item(struct node *node, uint8_t tag, uint32_t value)
{
    if (node->length + 3 > sizeof node->descriptor) {
        node->length = sizeof node->descriptor;
        return;
    }
    node->descriptor[node->length++] = (uint8_t)(tag | (value < 0x100 ? 1 : 2));
    node->descriptor[node->length++] = (uint8_t)value;
    if (value >= 0x100)
        node->descriptor[node->length++] = (uint8_t)(value >> 8);
}

static void describe(struct node *node)
{
    static const uint8_t MAIN[KINDS] = {0x80, 0x90, 0xB0};
    for (int p = 0; p < node->parts; p++) {
        const struct part *part = &node->part[p];
        item(node, 0x04, part->page);
        item(node, 0x08, part->usage);
        item(node, 0xA0, 1);
        for (int i = 0; i < part->page_count; i++) /* some drivers ask whether a page is anywhere in it */
            if (part->pages[i] != part->page)
                item(node, 0x04, part->pages[i]);
        for (int kind = 0; kind < KINDS; kind++)
            for (int id = 0; id < 256; id++) {
                if (!part->bytes[kind][id])
                    continue;
                if (id)
                    item(node, 0x84, (uint32_t)id);
                item(node, 0x74, 8);
                if (node->length + 3 <= sizeof node->descriptor) { /* always two bytes for the count */
                    node->descriptor[node->length++] = 0x96;
                    node->descriptor[node->length++] = (uint8_t)part->bytes[kind][id];
                    node->descriptor[node->length++] = (uint8_t)(part->bytes[kind][id] >> 8);
                }
                item(node, MAIN[kind], 2);
            }
        if (node->length < sizeof node->descriptor)
            node->descriptor[node->length++] = 0xC0;
    }
}

static int by_path(const void *a, const void *b) { return _wcsicmp(((const struct found *)a)->path, ((const struct found *)b)->path); }

/* What one USB interface is, without any access to it. 0 or a negative error. */
static int inspect(struct found *list, int count, const wchar_t *parent, struct node *node)
{
    memset(node, 0, sizeof *node);
    if (_wcsnicmp(parent, L"USB\\", 4))
        return -ENODEV;
    if (never_named(parent))
        return -EACCES;
    wchar_t upper[NAME];
    size_t n = 0;
    for (; parent[n] && n < NAME - 1; n++)
        upper[n] = towupper(parent[n]);
    upper[n] = 0;
    const wchar_t *interface = wcsstr(upper, L"&MI_");
    node->interface = interface ? (int)wcstoul(interface + 4, NULL, 16) : 0;
    node->hash = hash_of(parent);
    qsort(list, (size_t)count, sizeof *list, by_path);
    for (int i = 0; i < count; i++) {
        if (_wcsicmp(list[i].parent, parent))
            continue;
        if (node->parts == HW_PARTS)
            return -EACCES;
        struct part *part = &node->part[node->parts++];
        wcscpy(part->path, list[i].path);
        part->handle = INVALID_HANDLE_VALUE;
        HANDLE handle = CreateFileW(part->path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL);
        if (handle == INVALID_HANDLE_VALUE)
            return -windows_error(GetLastError());
        int error = inspect_part(node, part, handle);
        wchar_t product[127] = {0};
        if (!error && !*node->name && HidD_GetProductString(handle, product, sizeof product - sizeof *product))
            utf8(product, node->name, sizeof node->name);
        CloseHandle(handle);
        if (error)
            return error;
    }
    if (!node->parts)
        return -ENODEV;
    describe(node);
    return 0;
}

static void io_free(struct io *io)
{
    CloseHandle(io->over.hEvent);
    free(io);
}

static struct io *io_new(size_t size)
{
    struct io *io = calloc(1, sizeof *io + size);
    if (io && !(io->over.hEvent = CreateEventW(NULL, TRUE, FALSE, NULL))) {
        free(io);
        io = NULL;
    }
    return io;
}

/* Take a request back. 0 if Windows still has it, so its memory must be left. */
static int taken_back(HANDLE handle, struct io *io)
{
    CancelIoEx(handle, &io->over);
    return WaitForSingleObject(io->over.hEvent, STUCK_MS) == WAIT_OBJECT_0;
}

/* Wait for the end of the request that was just started, and free it. `started` is what the call said. */
static int io_end(HANDLE handle, struct io *io, BOOL started, DWORD *done, uint8_t *data, size_t size)
{
    DWORD error = started ? ERROR_SUCCESS : GetLastError();
    if (!started && error != ERROR_IO_PENDING) {
        io_free(io);
        return -windows_error(error);
    }
    int late = WaitForSingleObject(io->over.hEvent, SEND_MS) != WAIT_OBJECT_0;
    if (late && !taken_back(handle, io))
        return -ETIMEDOUT;
    int result = GetOverlappedResult(handle, &io->over, done, FALSE) ? 0 : -windows_error(GetLastError());
    if (!result && data)
        memcpy(data, io->data, size);
    io_free(io);
    return result;
}

static struct node *node_of(int fd)
{
    int i = fd - HW_NODE;
    return i >= 0 && i < HW_NODES ? NODES[i] : NULL;
}

static struct part *part_of(struct node *node, int kind, uint8_t id)
{
    for (int p = 0; p < node->parts; p++)
        if (node->part[p].bytes[kind][id])
            return &node->part[p];
    return NULL;
}

/* An output or a feature report, in hidraw's form. In the length that the device declares, filled up with zeros. Windows wants a number in
 * front, 0 if the device has none: of an output report that begins with another byte, hidraw sends all, so there the 0 goes before it. */
static int send(struct node *node, int kind, const uint8_t *report, size_t size)
{
    if (!size)
        return fail(EINVAL);
    size_t front = !node->numbered && report[0];
    uint8_t id = front ? 0 : report[0];
    if (front && kind != OUTPUTS) /* there the first byte is also the number of the request, which Windows can't say */
        return fail(EINVAL);
    struct part *part = part_of(node, kind, id);
    if (!part || size + front - 1 > part->bytes[kind][id] || size + front > part->length[kind])
        return fail(EINVAL);
    struct io *io = io_new(part->length[kind]);
    if (!io)
        return fail(ENOMEM);
    memcpy(io->data + front, report, size);
    DWORD done = 0;
    BOOL started = kind == OUTPUTS ? WriteFile(part->handle, io->data, part->length[kind], NULL, &io->over)
                               : DeviceIoControl(part->handle, SET_FEATURE, io->data, part->length[kind], NULL, 0, NULL, &io->over);
    int error = io_end(part->handle, io, started, &done, NULL, 0);
    if (!error && kind == OUTPUTS && done < size)
        error = -EIO;
    return error ? fail(-error) : (int)size;
}

static int ask(struct node *node, uint8_t *report, size_t size)
{
    if (!size || (!node->numbered && report[0]))
        return fail(EINVAL);
    uint8_t id = report[0], answer[65536];
    struct part *part = part_of(node, FEATURES, id);
    if (!part)
        return fail(EINVAL);
    struct io *io = io_new(part->length[FEATURES]);
    if (!io)
        return fail(ENOMEM);
    io->data[0] = id;
    DWORD done = 0;
    BOOL started = DeviceIoControl(part->handle, GET_FEATURE, NULL, 0, io->data, part->length[FEATURES], NULL, &io->over);
    int error = io_end(part->handle, io, started, &done, answer, part->length[FEATURES]);
    if (error)
        return fail(-error);
    size_t got = (size_t)done + (id ? 0 : 1); /* the number 0 is not counted */
    got = got > part->length[FEATURES] ? part->length[FEATURES] : got;
    got = got > size ? size : got;
    memcpy(report, answer, got);
    return (int)got;
}

static void pause_ns(int64_t ns)
{
    LARGE_INTEGER rate, begin, now;
    QueryPerformanceFrequency(&rate);
    QueryPerformanceCounter(&begin);
    for (int64_t left = ns; left > 0;) {
        HANDLE timer = CreateWaitableTimerExW(NULL, NULL, 0x00000002 /* high resolution, or a gap of 1 ms would last 16 */, TIMER_ALL_ACCESS);
        LARGE_INTEGER due = {.QuadPart = -(left / 100 + 1)};
        if (timer && SetWaitableTimer(timer, &due, 0, NULL, NULL, FALSE))
            WaitForSingleObject(timer, (DWORD)(left / 1000000 + 1000));
        else
            Sleep((DWORD)(left / 1000000 + 1));
        if (timer)
            CloseHandle(timer);
        QueryPerformanceCounter(&now);
        left = ns - (int64_t)((double)(now.QuadPart - begin.QuadPart) * 1e9 / (double)rate.QuadPart);
    }
}

int hw_sleep(const struct timespec *time)
{
    pause_ns((int64_t)time->tv_sec * 1000000000 + time->tv_nsec);
    return 0;
}

int hw_clock(struct timespec *now)
{
    LARGE_INTEGER rate, count;
    QueryPerformanceFrequency(&rate);
    QueryPerformanceCounter(&count);
    now->tv_sec = count.QuadPart / rate.QuadPart;
    now->tv_nsec = (long)((count.QuadPart % rate.QuadPart) * 1000000000 / rate.QuadPart);
    return 0;
}

int hw_poll(struct pollfd *fds, unsigned count, int ms)
{
    if (!count) {
        pause_ns(ms * 1000000LL);
        return 0;
    }
    struct node *node = node_of(fds->fd);
    ULONGLONG until = GetTickCount64() + (ULONGLONG)(ms > 0 ? ms : 0);
    fds->revents = 0;
    if (!node) {
        fds->revents = POLLERR;
        return 1;
    }
    if (!(fds->events & POLLIN)) {
        pause_ns(ms * 1000000LL);
        return 0;
    }
    for (;;) {
        HANDLE events[HW_PARTS];
        struct part *parts[HW_PARTS];
        DWORD waiting = 0;
        for (int p = 0; p < node->parts && !node->gone; p++) {
            struct part *part = &node->part[p];
            if (!(part->access & GENERIC_READ))
                continue;
            if (part->ready) {
                fds->revents = POLLIN;
                return 1;
            }
            if (!part->reading) {
                struct io *io = io_new(part->length[INPUTS]);
                if (!io || (!ReadFile(part->handle, io->data, part->length[INPUTS], NULL, &io->over) && GetLastError() != ERROR_IO_PENDING)) {
                    if (io)
                        io_free(io);
                    node->gone = 1;
                    break;
                }
                part->reading = io;
            }
            events[waiting] = part->reading->over.hEvent;
            parts[waiting++] = part;
        }
        if (node->gone) {
            fds->revents = POLLERR | POLLHUP;
            return 1;
        }
        ULONGLONG now = GetTickCount64();
        DWORD left = now < until ? (DWORD)(until - now) : 0;
        if (!waiting) { /* nothing that may be read, such as a mouse */
            pause_ns(left * 1000000LL);
            return 0;
        }
        DWORD first = WaitForMultipleObjects(waiting, events, FALSE, left) - WAIT_OBJECT_0;
        if (first >= waiting)
            return 0;
        struct part *part = parts[first];
        if (GetOverlappedResult(part->handle, &part->reading->over, &part->got, FALSE))
            part->ready = 1;
        else
            node->gone = 1;
    }
}

/* The report that poll() has said to be there, as hidraw gives it: with its number only where the device has numbers. */
static int heard(struct node *node, uint8_t *data, size_t size)
{
    for (int p = 0; p < node->parts; p++) {
        struct part *part = &node->part[p];
        if (!part->ready)
            continue;
        const uint8_t *from = part->reading->data;
        size_t got = part->got, declared = part->bytes[INPUTS][from[0]];
        if (!node->numbered && got)
            from++, got--;
        if (declared && got > declared + (size_t)node->numbered)
            got = declared + (size_t)node->numbered;
        got = got > size ? size : got;
        memcpy(data, from, got);
        io_free(part->reading);
        part->reading = NULL;
        part->ready = 0;
        return (int)got;
    }
    return fail(node->gone ? ENODEV : EAGAIN);
}

static void shut(struct node *node)
{
    for (int p = 0; p < node->parts; p++) {
        struct part *part = &node->part[p];
        if (part->reading && (part->ready || taken_back(part->handle, part->reading)))
            io_free(part->reading);
        if (part->handle != INVALID_HANDLE_VALUE)
            CloseHandle(part->handle);
    }
    if (node->mutex)
        CloseHandle(node->mutex);
    free(node);
}

static int open_node(const char *path)
{
    wchar_t parent[NAME];
    struct found *list = malloc(HW_FOUND * sizeof *list);
    struct node *node = malloc(sizeof *node);
    int error = !list || !node ? -ENOMEM : !wide(path, parent, NAME) ? -ENODEV : 0;
    if (!error)
        error = inspect(list, list_all(list), parent, node);
    else if (node)
        memset(node, 0, sizeof *node);
    if (!error && node->keys)
        error = -EACCES;
    for (int p = 0; !error && p < node->parts; p++) {
        struct part *part = &node->part[p];
        /* No more than needed, and nothing of a mouse or pointer is read: Windows keeps those to itself anyway. Lights can declare the
         * desktop's page with another usage */
        int pointer = part->page == 1 && (part->usage == 1 || part->usage == 2);
        part->access = (part->length[OUTPUTS] ? GENERIC_WRITE : 0) | (part->length[INPUTS] && !pointer ? GENERIC_READ : 0);
        part->handle = CreateFileW(part->path, part->access, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, FILE_FLAG_OVERLAPPED, NULL);
        if (part->handle == INVALID_HANDLE_VALUE && part->access) {
            part->access = 0; /* feature reports still pass */
            part->handle = CreateFileW(part->path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, FILE_FLAG_OVERLAPPED, NULL);
        }
        if (part->handle == INVALID_HANDLE_VALUE)
            error = -windows_error(GetLastError());
    }
    free(list);
    int fd = -1;
    if (!error) {
        AcquireSRWLockExclusive(&TABLE);
        for (int i = 0; i < HW_NODES && fd < 0; i++)
            if (!NODES[i]) {
                NODES[i] = node;
                fd = HW_NODE + i;
            }
        ReleaseSRWLockExclusive(&TABLE);
        error = fd < 0 ? -EBUSY : 0;
    }
    if (!error)
        return fd;
    if (node)
        shut(node);
    return fail(-error);
}

/* The name of the board, as Linux has it in /sys: the drivers for mainboards and PCs compare it. */
static int board(void)
{
    wchar_t name[128] = {0};
    char text[260];
    DWORD size = sizeof name - sizeof *name;
    int pipe[2];
    if (RegGetValueW(HKEY_LOCAL_MACHINE, L"HARDWARE\\DESCRIPTION\\System\\BIOS", L"BaseBoardProduct", RRF_RT_REG_SZ, NULL, name, &size) != ERROR_SUCCESS)
        return fail(ENOENT);
    utf8(name, text, sizeof text - 2);
    strcat(text, "\n");
    if (_pipe(pipe, 512, _O_BINARY))
        return -1;
    int ok = _write(pipe[1], text, (unsigned)strlen(text)) == (int)strlen(text);
    _close(pipe[1]);
    if (ok)
        return pipe[0];
    _close(pipe[0]);
    return fail(EIO);
}

/* Linux empties the runtime folder when the computer starts, and what a driver remembers there counts only until then. */
static int from_before(const wchar_t *path)
{
    WIN32_FILE_ATTRIBUTE_DATA about;
    FILETIME now;
    if (!GetFileAttributesExW(path, GetFileExInfoStandard, &about))
        return 0;
    GetSystemTimeAsFileTime(&now);
    ULARGE_INTEGER at = {.LowPart = now.dwLowDateTime, .HighPart = now.dwHighDateTime};
    ULARGE_INTEGER written = {.LowPart = about.ftLastWriteTime.dwLowDateTime, .HighPart = about.ftLastWriteTime.dwHighDateTime};
    return written.QuadPart < at.QuadPart - GetTickCount64() * 10000;
}

int hw_open(const char *path, int flags, ...)
{
    wchar_t file[PATH];
    if ((flags & (O_RDONLY | O_WRONLY | O_RDWR)) == O_RDWR) /* only a device is opened so */
        return open_node(path);
    if (!strcmp(path, "/sys/class/dmi/id/board_name"))
        return board();
    if (!wide(path, file, PATH) || (!(flags & (O_WRONLY | O_CREAT)) && from_before(file)))
        return fail(ENOENT);
    return _wopen(file, flags | _O_BINARY, _S_IREAD | _S_IWRITE);
}

int hw_close(int fd)
{
    if (fd < HW_NODE)
        return _close(fd);
    AcquireSRWLockExclusive(&TABLE);
    struct node *node = node_of(fd);
    if (node)
        NODES[fd - HW_NODE] = NULL;
    ReleaseSRWLockExclusive(&TABLE);
    if (!node)
        return fail(EBADF);
    shut(node);
    return 0;
}

int hw_read(int fd, void *data, size_t size)
{
    if (fd < HW_NODE)
        return _read(fd, data, (unsigned)size);
    struct node *node = node_of(fd);
    return node ? heard(node, data, size) : fail(EBADF);
}

int hw_write(int fd, const void *data, size_t size)
{
    if (fd < HW_NODE)
        return _write(fd, data, (unsigned)size);
    struct node *node = node_of(fd);
    return node ? send(node, OUTPUTS, data, size) : fail(EBADF);
}

int hw_ioctl(int fd, uint32_t request, void *argument)
{
    struct node *node = node_of(fd);
    size_t length = request & 0xFFFFF;
    if (!node)
        return fail(EBADF);
    if (request == HIDIOCGRAWINFO) {
        *(struct hidraw_devinfo *)argument = (struct hidraw_devinfo){BUS_USB, (int16_t)node->vendor, (int16_t)node->product};
    } else if (request == HIDIOCGRDESCSIZE) {
        *(int *)argument = (int)node->length;
    } else if (request == HIDIOCGRDESC) {
        memcpy(((struct hidraw_report_descriptor *)argument)->value, node->descriptor, node->length);
    } else if (request >> 20 == 1) { /* HIDIOCGRAWPHYS. Short, and without the serial number that the instance id may have in it */
        return snprintf(argument, length, "usb-%016llx/input%d", node->hash, node->interface) + 1;
    } else if (request >> 20 == 2) { /* HIDIOCGRAWUNIQ */
        wchar_t serial[127] = {0};
        if (!length || !HidD_GetSerialNumberString(node->part[0].handle, serial, sizeof serial - sizeof *serial))
            return fail(EIO);
        utf8(serial, argument, (int)length);
        SecureZeroMemory(serial, sizeof serial);
        return (int)strlen(argument) + 1;
    } else if (request >> 20 == 3) {
        return send(node, FEATURES, argument, length);
    } else if (request >> 20 == 4) {
        return ask(node, argument, length);
    } else {
        return fail(EINVAL);
    }
    return 0;
}

int hw_flock(int fd, int how)
{
    struct node *node = node_of(fd);
    wchar_t name[64];
    (void)how;
    if (!node)
        return fail(EBADF);
    swprintf(name, sizeof name / sizeof *name, L"Global\\V4Lighting-hid-%016llx", node->hash);
    node->mutex = CreateMutexW(NULL, FALSE, name); /* that it exists is the lock, as for the app itself (core/ipc.py) */
    if (node->mutex && GetLastError() != ERROR_ALREADY_EXISTS)
        return 0;
    if (node->mutex)
        CloseHandle(node->mutex);
    node->mutex = NULL;
    return fail(EBUSY);
}

int hw_mkdir(const char *path)
{
    wchar_t folder[PATH];
    return wide(path, folder, PATH) ? _wmkdir(folder) : fail(ENOENT);
}

int hw_unlink(const char *path)
{
    wchar_t file[PATH];
    return wide(path, file, PATH) ? _wunlink(file) : fail(ENOENT);
}

/* The app's data folder, as core/settings.py and core/secrets.py say it. */
const char *hw_memory(void)
{
    static _Thread_local char folder[PATH * 3];
    wchar_t said[PATH];
    static const wchar_t *const NAMES[] = {L"XDG_RUNTIME_DIR", L"V4_DATA", L"LOCALAPPDATA"};
    for (int i = 0; i < 3; i++) {
        DWORD length = GetEnvironmentVariableW(NAMES[i], said, PATH);
        if (!length || length >= PATH)
            continue;
        utf8(said, folder, sizeof folder - 16);
        if (i == 2)
            strcat(folder, "\\V4 Lighting");
        return *folder ? folder : NULL;
    }
    return NULL;
}

void hw_lock(pthread_mutex_t *lock) { AcquireSRWLockExclusive((SRWLOCK *)&lock->slim); }
void hw_unlock(pthread_mutex_t *lock) { ReleaseSRWLockExclusive((SRWLOCK *)&lock->slim); }

/* For the app: a line for each USB HID interface that a driver may open: "vvvv:pppp <interface> <release> <node> <descriptor> <name>",
 * with tabs. Returns the bytes of all lines; they are written only if `size` is more than that. */
HL_EXPORT int hw_list(char *out, int size)
{
    struct found *list = malloc(HW_FOUND * sizeof *list), *again = malloc(HW_FOUND * sizeof *again);
    struct node *node = malloc(sizeof *node);
    int total = 0, count = list && again && node ? list_all(list) : 0;
    for (int i = 0; i < count; i++) {
        int first = 1;
        for (int k = 0; k < i && first; k++)
            first = _wcsicmp(list[k].parent, list[i].parent) != 0;
        if (!first)
            continue;
        memcpy(again, list, (size_t)count * sizeof *list); /* inspect() sorts */
        if (inspect(again, count, list[i].parent, node) || node->keys)
            continue;
        char name[NAME * 3], line[2 * HID_MAX_DESCRIPTOR_SIZE + NAME * 3 + 200];
        utf8(list[i].parent, name, sizeof name);
        for (char *c = node->name; *c; c++)
            *c = (unsigned char)*c < ' ' ? ' ' : *c;
        int length = snprintf(line, sizeof line, "%04x:%04x\t%d\t%04x\t%s\t", node->vendor, node->product, node->interface, node->release, name);
        for (size_t b = 0; b < node->length; b++)
            length += snprintf(line + length, sizeof line - (size_t)length, "%02x", node->descriptor[b]);
        length += snprintf(line + length, sizeof line - (size_t)length, "\t%s\n", node->name);
        if (total + length < size)
            memcpy(out + total, line, (size_t)length);
        total += length;
    }
    if (size > 0)
        out[total < size ? total : 0] = 0;
    free(list);
    free(again);
    free(node);
    return total;
}

/* Whether the serial text of a node has `text` in it. It is compared here and given to nobody. */
HL_EXPORT int hw_serial(const char *path, const char *text)
{
    wchar_t parent[NAME], serial[127] = {0};
    char said[400] = "";
    struct found *list = malloc(HW_FOUND * sizeof *list);
    struct node *node = malloc(sizeof *node);
    if (list && node && wide(path, parent, NAME) && !inspect(list, list_all(list), parent, node) && !node->keys) {
        HANDLE handle = CreateFileW(node->part[0].path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL);
        if (handle != INVALID_HANDLE_VALUE) {
            if (HidD_GetSerialNumberString(handle, serial, sizeof serial - sizeof *serial))
                utf8(serial, said, sizeof said);
            CloseHandle(handle);
        }
    }
    int has = *said && strstr(said, text);
    SecureZeroMemory(serial, sizeof serial);
    SecureZeroMemory(said, sizeof said);
    free(list);
    free(node);
    return has;
}
