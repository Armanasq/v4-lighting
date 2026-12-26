/* Test only: takes the place of the calls to Windows under native/hid_windows.c (built in with -DHW_FAKE), as tests/support/fake_hid.c does
 * under hidraw, with the same files. A "device" is a folder in the folder that V4_HIDRAW names:
 *     identity     "vendor product place", the place ends in /input<number of the interface>
 *     descriptor   the bytes of the report descriptor, from which this says what Windows would: one path for each top-level collection
 *     release, serial, bus   bcdDevice in hex, the serial text, and what the instance id begins with, USB if there is no file
 *     answers, later, awake, gone, mute, then, noise, board   as in fake_hid.c
 *     sent         every report the driver sent, as in fake_hid.c, but with the bytes that Windows would get, in their full length
 *     opened       a line for every handle: the number of the collection and the access asked for
 *     named        other numbers, "vendor product", for the instance id than those that the device tells
 *     stuck, deaf  if there: an output report never ends by itself; with deaf, not even when it is taken back
 * The instance id of a device is USB\VID_vvvv&PID_pppp&MI_nn\<HW_FAKE_TAG>\<folder>.
 *
 * As Windows: it refuses a report of another length than declared or with a number of another collection, keeps mice and keyboards to
 * itself, and gives a heard report in full length with its number, or 0, in front.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { FAKE_DEVICES = 128, FAKE_TOPS = 16, FAKE_CAPS = 256, FAKE_WAITING = 32, FAKE_MOST = 8192, FAKE_HANDLES = 512 };
struct fake_cap { uint8_t kind, id; uint16_t bits, count, page, link; };
struct fake_top {
    uint16_t page, usage;
    uint32_t bits[3][256];
    uint8_t has[3][256];
    struct fake_cap value[FAKE_CAPS], button[FAKE_CAPS];
    int values, buttons, links;
    struct { uint16_t page, usage; } link[64];
};
struct fake_parsed { int tops, numbered; struct fake_top top[FAKE_TOPS]; };
struct fake_dev {
    wchar_t folder[MAX_PATH], name[64];
    unsigned char waiting[FAKE_WAITING][FAKE_MOST], next[FAKE_MOST], noise[FAKE_MOST];
    size_t size[FAKE_WAITING], next_size, noise_size;
    int count, noises, open;
};
struct fake_handle {
    int used, top;
    DWORD access, flags;
    struct fake_dev *dev;
    struct fake_parsed *parsed;
    OVERLAPPED *reading, *writing;
    unsigned char *into;
    DWORD room;
};
static struct fake_dev *FAKE_DEV[FAKE_DEVICES];
static struct fake_handle FAKE_HANDLE[FAKE_HANDLES];
static SRWLOCK FAKE_LOCK = SRWLOCK_INIT;
static _Thread_local wchar_t FAKE_LAST[MAX_PATH]; /* the folder of the device that this thread opened last */

static FILE *fake_file(const wchar_t *folder, const char *name, const wchar_t *mode)
{
    wchar_t path[MAX_PATH + 32];
    _snwprintf(path, MAX_PATH + 32, L"%ls\\%hs", folder, name);
    return _wfopen(path, mode);
}

static int fake_is(const wchar_t *folder, const char *name)
{
    wchar_t path[MAX_PATH + 32];
    _snwprintf(path, MAX_PATH + 32, L"%ls\\%hs", folder, name);
    return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES;
}

static size_t fake_text(const wchar_t *folder, const char *name, char *out, size_t size)
{
    FILE *f = fake_file(folder, name, L"rb");
    size_t got = f ? fread(out, 1, size - 1, f) : 0;
    if (f)
        fclose(f);
    out[got] = 0;
    return got;
}

/* What Windows keeps of a description. */
static struct fake_parsed *fake_parse(const wchar_t *folder)
{
    unsigned char d[4096];
    FILE *f = fake_file(folder, "descriptor", L"rb");
    size_t length = f ? fread(d, 1, sizeof d, f) : 0;
    if (f)
        fclose(f);
    struct fake_parsed *p = calloc(1, sizeof *p);
    uint32_t page = 0, size = 0, count = 0, id = 0, usage[256], low = 0;
    int usages = 0, depth = 0, range = 0;
    struct fake_top *top = NULL;
    for (size_t at = 0; at < length;) {
        unsigned char head = d[at++];
        size_t n = head == 0xFE ? (at < length ? (size_t)d[at] + 2 : 0) : (size_t[]){0, 1, 2, 4}[head & 3];
        uint32_t value = 0;
        if (at + n > length)
            break;
        for (size_t i = 0; i < n && i < 4; i++)
            value |= (uint32_t)d[at + i] << 8 * i;
        at += n;
        int kind = head & 0xFC;
        if (kind == 0x04) page = value;
        else if (kind == 0x74) size = value;
        else if (kind == 0x94) count = value;
        else if (kind == 0x84) { id = value; p->numbered |= value != 0; }
        else if (kind == 0x08 || kind == 0x18 || kind == 0x28) {
            uint32_t whole = n == 4 ? value : page << 16 | value;
            if (kind == 0x18) low = whole;
            else if (kind == 0x28) { range = 1; if (usages < 256) usage[usages++] = low; }
            else if (usages < 256) usage[usages++] = whole;
        } else if (kind == 0xA0 || kind == 0xC0 || kind == 0x80 || kind == 0x90 || kind == 0xB0) {
            if (kind == 0xA0) {
                uint32_t its = usages ? usage[usages - 1] : 0;
                if (!depth++ && p->tops < FAKE_TOPS) {
                    top = &p->top[p->tops++];
                    top->page = (uint16_t)(its >> 16);
                    top->usage = (uint16_t)its;
                }
                if (top && top->links < 64) {
                    top->link[top->links].page = (uint16_t)(its >> 16);
                    top->link[top->links++].usage = (uint16_t)its;
                }
            } else if (kind == 0xC0) {
                depth -= depth > 0;
            } else if (top && depth) {
                int k = kind == 0x80 ? 0 : kind == 0x90 ? 1 : 2;
                top->has[k][id & 255] = 1;
                top->bits[k][id & 255] += size * count;
                /* a field without a usage is padding, which Windows does not tell */
                for (int u = 0; usages && u < (value & 2 ? usages : 1); u++) {
                    int button = !(value & 2) || size == 1;
                    struct fake_cap cap = {(uint8_t)k, (uint8_t)id, (uint16_t)size, 1, (uint16_t)(usage[u] >> 16), top->page};
                    cap.count = (uint16_t)(range || !(value & 2) ? count : u == usages - 1 && count > (uint32_t)u ? count - (uint32_t)u : 1);
                    if (button && top->buttons < FAKE_CAPS)
                        top->button[top->buttons++] = cap;
                    else if (!button && top->values < FAKE_CAPS)
                        top->value[top->values++] = cap;
                    if (range)
                        break;
                }
            }
            usages = 0;
            range = 0;
        }
    }
    return p;
}

static USHORT fake_length(const struct fake_top *top, int kind)
{
    uint32_t most = 0;
    for (int id = 0; id < 256; id++)
        if (top->has[kind][id] && (top->bits[kind][id] + 7) / 8 > most)
            most = (top->bits[kind][id] + 7) / 8;
    return most ? (USHORT)(most + 1) : 0;
}

static struct fake_dev *fake_device(const wchar_t *folder)
{
    int i = 0;
    for (; i < FAKE_DEVICES && FAKE_DEV[i]; i++)
        if (!_wcsicmp(FAKE_DEV[i]->folder, folder))
            return FAKE_DEV[i];
    if (i == FAKE_DEVICES)
        return NULL;
    FAKE_DEV[i] = calloc(1, sizeof **FAKE_DEV);
    wcsncpy(FAKE_DEV[i]->folder, folder, MAX_PATH - 1);
    return FAKE_DEV[i];
}

/* ---- finding ---- */

struct fake_found { wchar_t folder[MAX_PATH], name[64]; int top; };
static struct fake_found FAKE_FOUND[512];
static int FAKE_FOUNDS;

static HDEVINFO fake_class(const GUID *guid, PCWSTR enumerator, HWND window, DWORD flags)
{
    (void)guid, (void)enumerator, (void)window, (void)flags;
    wchar_t root[MAX_PATH] = {0}, pattern[MAX_PATH + 4];
    AcquireSRWLockExclusive(&FAKE_LOCK); /* until fake_done() */
    FAKE_FOUNDS = 0;
    if (!GetEnvironmentVariableW(L"V4_HIDRAW", root, MAX_PATH))
        return (HDEVINFO)1;
    _snwprintf(pattern, MAX_PATH + 4, L"%ls\\*", root);
    WIN32_FIND_DATAW data;
    HANDLE search = FindFirstFileW(pattern, &data);
    for (int more = search != INVALID_HANDLE_VALUE; more; more = FindNextFileW(search, &data)) {
        wchar_t folder[MAX_PATH];
        _snwprintf(folder, MAX_PATH, L"%ls\\%ls", root, data.cFileName);
        if (!(data.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || data.cFileName[0] == L'.' || !fake_is(folder, "identity"))
            continue;
        struct fake_parsed *p = fake_parse(folder);
        for (int top = 0; top < p->tops && FAKE_FOUNDS < 512; top++) {
            struct fake_found *found = &FAKE_FOUND[FAKE_FOUNDS++];
            wcsncpy(found->folder, folder, MAX_PATH - 1);
            wcsncpy(found->name, data.cFileName, 63);
            found->top = top;
        }
        free(p);
    }
    if (search != INVALID_HANDLE_VALUE)
        FindClose(search);
    return (HDEVINFO)1;
}

static BOOL fake_done(HDEVINFO set)
{
    (void)set;
    ReleaseSRWLockExclusive(&FAKE_LOCK);
    return TRUE;
}

static BOOL fake_interfaces(HDEVINFO set, PSP_DEVINFO_DATA device, const GUID *guid, DWORD index, PSP_DEVICE_INTERFACE_DATA out)
{
    (void)set, (void)device, (void)guid;
    out->Reserved = index;
    return index < (DWORD)FAKE_FOUNDS;
}

static BOOL fake_detail(HDEVINFO set, PSP_DEVICE_INTERFACE_DATA interface, PSP_DEVICE_INTERFACE_DETAIL_DATA_W detail, DWORD size, PDWORD needed, PSP_DEVINFO_DATA device)
{
    (void)set, (void)size, (void)needed;
    const struct fake_found *found = &FAKE_FOUND[interface->Reserved];
    _snwprintf(detail->DevicePath, 500, L"\\\\?\\FAKE#%d#%ls", found->top, found->folder);
    device->DevInst = (DWORD)interface->Reserved;
    return TRUE;
}

static CONFIGRET fake_parent(PDEVINST parent, DEVINST child, ULONG flags)
{
    (void)flags;
    *parent = child;
    return CR_SUCCESS;
}

static CONFIGRET fake_id(DEVINST device, PWSTR out, ULONG size, ULONG flags)
{
    (void)flags;
    const struct fake_found *found = &FAKE_FOUND[device];
    char identity[200], bus[32];
    unsigned vendor = 0, product = 0, number = 0;
    wchar_t tag[64] = L"";
    fake_text(found->folder, "identity", identity, sizeof identity);
    sscanf(identity, "%x %x", &vendor, &product);
    char named[64];
    if (fake_text(found->folder, "named", named, sizeof named))
        sscanf(named, "%x %x", &vendor, &product);
    const char *input = strstr(identity, "/input");
    if (input)
        number = (unsigned)atoi(input + 6);
    if (!fake_text(found->folder, "bus", bus, sizeof bus))
        strcpy(bus, "USB");
    GetEnvironmentVariableW(L"HW_FAKE_TAG", tag, 64);
    _snwprintf(out, size, L"%hs\\VID_%04X&PID_%04X&MI_%02u\\%ls\\%ls", bus, vendor, product, number, tag, found->name);
    return CR_SUCCESS;
}

/* ---- handles ---- */

static struct fake_handle *fake_of(HANDLE handle)
{
    struct fake_handle *h = handle;
    return h >= FAKE_HANDLE && h < FAKE_HANDLE + FAKE_HANDLES && h->used ? h : NULL;
}

static HANDLE fake_create(LPCWSTR path, DWORD access, DWORD share, LPSECURITY_ATTRIBUTES security, DWORD disposition, DWORD flags, HANDLE template)
{
    if (wcsncmp(path, L"\\\\?\\FAKE#", 9))
        return CreateFileW(path, access, share, security, disposition, flags, template);
    wchar_t *folder;
    int top = (int)wcstol(path + 9, &folder, 10);
    folder++;
    struct fake_parsed *p = fake_parse(folder);
    FILE *f = fake_file(folder, "opened", L"ab");
    if (f) {
        fprintf(f, "%d %lu\n", top, (unsigned long)access);
        fclose(f);
    }
    if (top >= p->tops || (access && p->top[top].page == 1 && (p->top[top].usage == 2 || p->top[top].usage == 6 || p->top[top].usage == 7))) {
        free(p);
        SetLastError(ERROR_ACCESS_DENIED);
        return INVALID_HANDLE_VALUE;
    }
    AcquireSRWLockExclusive(&FAKE_LOCK);
    struct fake_handle *h = NULL;
    for (int i = 0; i < FAKE_HANDLES && !h; i++)
        if (!FAKE_HANDLE[i].used)
            h = &FAKE_HANDLE[i];
    *h = (struct fake_handle){.used = 1, .top = top, .access = access, .flags = flags, .dev = fake_device(folder), .parsed = p};
    if (flags & FILE_FLAG_OVERLAPPED && !h->dev->open++) /* what another device on this number had left to say is gone */
        h->dev->count = h->dev->noises = 0, h->dev->next_size = 0;
    ReleaseSRWLockExclusive(&FAKE_LOCK);
    wcsncpy(FAKE_LAST, folder, MAX_PATH - 1);
    return h;
}

static BOOL fake_close(HANDLE handle)
{
    struct fake_handle *h = fake_of(handle);
    if (!h)
        return CloseHandle(handle);
    AcquireSRWLockExclusive(&FAKE_LOCK);
    if (h->flags & FILE_FLAG_OVERLAPPED)
        h->dev->open--;
    free(h->parsed);
    h->used = 0;
    ReleaseSRWLockExclusive(&FAKE_LOCK);
    return TRUE;
}

static BOOLEAN fake_attributes(HANDLE handle, PHIDD_ATTRIBUTES out)
{
    struct fake_handle *h = fake_of(handle);
    char identity[200], release[16];
    unsigned vendor = 0, product = 0;
    fake_text(h->dev->folder, "identity", identity, sizeof identity);
    fake_text(h->dev->folder, "release", release, sizeof release);
    sscanf(identity, "%x %x", &vendor, &product);
    out->VendorID = (USHORT)vendor;
    out->ProductID = (USHORT)product;
    out->VersionNumber = (USHORT)strtoul(release, NULL, 16);
    return TRUE;
}

static BOOLEAN fake_serial(HANDLE handle, PVOID out, ULONG size)
{
    char text[200];
    size_t got = fake_text(fake_of(handle)->dev->folder, "serial", text, sizeof text);
    wchar_t *wide = out;
    for (size_t i = 0; i <= got && (i + 1) * sizeof *wide <= size; i++)
        wide[i] = (unsigned char)text[i];
    return TRUE;
}

static BOOLEAN fake_product(HANDLE handle, PVOID out, ULONG size)
{
    (void)handle;
    wcsncpy(out, L"Test", size / sizeof(wchar_t));
    return TRUE;
}

static BOOLEAN fake_preparsed(HANDLE handle, PHIDP_PREPARSED_DATA *data)
{
    struct fake_handle *h = fake_of(handle);
    struct fake_top *copy = malloc(sizeof *copy);
    *copy = h->parsed->top[h->top];
    *data = (PHIDP_PREPARSED_DATA)copy;
    return TRUE;
}

static BOOLEAN fake_free(PHIDP_PREPARSED_DATA data)
{
    free(data);
    return TRUE;
}

static int fake_count(const struct fake_cap *caps, int count, int kind)
{
    int found = 0;
    for (int i = 0; i < count; i++)
        found += caps[i].kind == kind;
    return found;
}

static NTSTATUS fake_caps(PHIDP_PREPARSED_DATA data, PHIDP_CAPS out)
{
    const struct fake_top *top = (const void *)data;
    memset(out, 0, sizeof *out);
    out->UsagePage = top->page;
    out->Usage = top->usage;
    out->InputReportByteLength = fake_length(top, 0);
    out->OutputReportByteLength = fake_length(top, 1);
    out->FeatureReportByteLength = fake_length(top, 2);
    out->NumberLinkCollectionNodes = (USHORT)top->links;
    out->NumberInputValueCaps = (USHORT)fake_count(top->value, top->values, 0);
    out->NumberOutputValueCaps = (USHORT)fake_count(top->value, top->values, 1);
    out->NumberFeatureValueCaps = (USHORT)fake_count(top->value, top->values, 2);
    out->NumberInputButtonCaps = (USHORT)fake_count(top->button, top->buttons, 0);
    out->NumberOutputButtonCaps = (USHORT)fake_count(top->button, top->buttons, 1);
    out->NumberFeatureButtonCaps = (USHORT)fake_count(top->button, top->buttons, 2);
    return HIDP_STATUS_SUCCESS;
}

static NTSTATUS fake_links(PHIDP_LINK_COLLECTION_NODE out, PULONG count, PHIDP_PREPARSED_DATA data)
{
    const struct fake_top *top = (const void *)data;
    for (ULONG i = 0; i < *count && i < (ULONG)top->links; i++) {
        memset(&out[i], 0, sizeof out[i]);
        out[i].LinkUsagePage = top->link[i].page;
        out[i].LinkUsage = top->link[i].usage;
    }
    return HIDP_STATUS_SUCCESS;
}

static NTSTATUS fake_values(HIDP_REPORT_TYPE type, PHIDP_VALUE_CAPS out, PUSHORT count, PHIDP_PREPARSED_DATA data)
{
    const struct fake_top *top = (const void *)data;
    USHORT n = 0;
    for (int i = 0; i < top->values && n < *count; i++)
        if (top->value[i].kind == type) {
            memset(&out[n], 0, sizeof out[n]);
            out[n].ReportID = top->value[i].id;
            out[n].BitSize = top->value[i].bits;
            out[n].ReportCount = top->value[i].count;
            out[n].UsagePage = top->value[i].page;
            out[n++].LinkUsagePage = top->value[i].link;
        }
    *count = n;
    return HIDP_STATUS_SUCCESS;
}

static NTSTATUS fake_buttons(HIDP_REPORT_TYPE type, PHIDP_BUTTON_CAPS out, PUSHORT count, PHIDP_PREPARSED_DATA data)
{
    const struct fake_top *top = (const void *)data;
    USHORT n = 0;
    for (int i = 0; i < top->buttons && n < *count; i++)
        if (top->button[i].kind == type) {
            memset(&out[n], 0, sizeof out[n]);
            out[n].ReportID = top->button[i].id;
            out[n].UsagePage = top->button[i].page;
            out[n++].LinkUsagePage = top->button[i].link;
        }
    *count = n;
    return HIDP_STATUS_SUCCESS;
}

/* ---- reports ---- */

static size_t fake_bytes(const char *hex, unsigned char *out)
{
    size_t size = 0;
    unsigned value;
    while (size < FAKE_MOST && sscanf(hex + size * 2, "%2x", &value) == 1)
        out[size++] = (unsigned char)value;
    return size;
}

/* The reply to a report, or 0. nth: 0 for the first line that fits */
static size_t fake_reply(const struct fake_dev *dev, char way, const unsigned char *report, size_t size, unsigned char *out, int nth)
{
    static _Thread_local char line[4 * FAKE_MOST + 16], starts[2 * FAKE_MOST + 2], text[2 * FAKE_MOST + 2];
    static _Thread_local unsigned char begin[FAKE_MOST];
    char kind;
    size_t found = 0;
    FILE *f = fake_is(dev->folder, "mute") ? NULL : fake_file(dev->folder, fake_is(dev->folder, "awake") ? "later" : "answers", L"r");
    while (f && !found && fgets(line, sizeof line, f))
        if (sscanf(line, "%c %16384s %16384s", &kind, starts, text) == 3 && kind == way) {
            size_t length = *starts == '-' ? 0 : fake_bytes(starts, begin);
            if (length <= size && !memcmp(begin, report, length) && !nth--)
                found = *text == '-' ? 0 : fake_bytes(text, out);
        }
    if (f)
        fclose(f);
    return found;
}

static void fake_complete(OVERLAPPED *over, DWORD error, DWORD bytes)
{
    over->Internal = error;
    over->InternalHigh = bytes;
    SetEvent(over->hEvent);
}

/* Whether this collection is the one that hears this report. */
static int fake_hears(const struct fake_handle *h, const unsigned char *report)
{
    const struct fake_top *top = &h->parsed->top[h->top];
    return fake_length(top, 0) && (!h->parsed->numbered || top->has[0][report[0]]);
}

/* As Windows gives it: in full length, with the number in front, 0 if the device has none. */
static DWORD fake_give(const struct fake_handle *h, const unsigned char *report, size_t size, unsigned char *into, DWORD room)
{
    DWORD length = fake_length(&h->parsed->top[h->top], 0), start = h->parsed->numbered ? 0 : 1;
    length = length < room ? length : room;
    memset(into, 0, length);
    size = size > length - start ? length - start : size;
    memcpy(into + start, report, size);
    return length;
}

/* Whether no collection declares this report. Windows would drop it; here it reaches the driver, which must not mind. */
static int fake_stray(const struct fake_handle *h, const unsigned char *report)
{
    for (int top = 0; h->parsed->numbered && top < h->parsed->tops; top++)
        if (h->parsed->top[top].has[0][report[0]])
            return 0;
    return h->parsed->numbered;
}

/* Hand what waits to whoever is reading it. With the lock held. */
static void fake_deliver(struct fake_dev *dev)
{
    for (int i = 0; i < FAKE_HANDLES; i++) {
        struct fake_handle *h = &FAKE_HANDLE[i];
        if (!h->used || h->dev != dev || !h->reading)
            continue;
        if (fake_is(dev->folder, "gone")) {
            fake_complete(h->reading, ERROR_DEVICE_NOT_CONNECTED, 0);
        } else if (dev->noises && (fake_hears(h, dev->noise) || fake_stray(h, dev->noise))) {
            dev->noises -= dev->noises > 0;
            fake_complete(h->reading, 0, fake_give(h, dev->noise, dev->noise_size, h->into, h->room));
        } else if (!dev->noises && dev->count && fake_hears(h, dev->waiting[0])) {
            fake_complete(h->reading, 0, fake_give(h, dev->waiting[0], dev->size[0], h->into, h->room));
            dev->count--;
            memmove(dev->waiting, dev->waiting + 1, sizeof dev->waiting[0] * (FAKE_WAITING - 1));
            memmove(dev->size, dev->size + 1, sizeof dev->size[0] * (FAKE_WAITING - 1));
        } else {
            continue;
        }
        h->reading = NULL;
    }
}

static void fake_keep(struct fake_dev *dev, char way, const void *report, size_t size)
{
    LARGE_INTEGER rate, count;
    QueryPerformanceFrequency(&rate);
    QueryPerformanceCounter(&count);
    int64_t head[2] = {(int64_t)((double)count.QuadPart * 1e9 / (double)rate.QuadPart), (int64_t)size};
    FILE *f = fake_file(dev->folder, "sent", L"ab");
    if (!f)
        return;
    fputc(way, f);
    fwrite(head, 1, sizeof head, f);
    fwrite(report, 1, size, f);
    fclose(f);
    int left;
    char state[16];
    if (!(f = fake_file(dev->folder, "then", L"r")))
        return;
    int read = fscanf(f, "after %d %15s", &left, state);
    fclose(f);
    if (read == 2 && --left >= 0) {
        f = fake_file(dev->folder, "then", L"w");
        fprintf(f, "after %d %s\n", left, state);
        fclose(f);
        if (!left)
            fclose(fake_file(dev->folder, state, L"w"));
    }
}

/* Is the report one of this collection, in the length that Windows wants? */
static int fake_whole(const struct fake_handle *h, int kind, const unsigned char *report, DWORD size)
{
    const struct fake_top *top = &h->parsed->top[h->top];
    return size == fake_length(top, kind) && top->has[kind][report[0]];
}

static BOOL fake_fail(DWORD error)
{
    SetLastError(error);
    return FALSE;
}

static BOOL fake_write(HANDLE handle, LPCVOID data, DWORD size, LPDWORD done, LPOVERLAPPED over)
{
    struct fake_handle *h = fake_of(handle);
    if (!h)
        return WriteFile(handle, data, size, done, over);
    if (fake_is(h->dev->folder, "gone"))
        return fake_fail(ERROR_DEVICE_NOT_CONNECTED);
    if (!(h->access & GENERIC_WRITE))
        return fake_fail(ERROR_ACCESS_DENIED);
    if (!fake_whole(h, 1, data, size))
        return fake_fail(ERROR_INVALID_PARAMETER);
    if (fake_is(h->dev->folder, "stuck")) {
        ResetEvent(over->hEvent);
        over->Internal = STATUS_PENDING;
        h->writing = over;
        return fake_fail(ERROR_IO_PENDING);
    }
    AcquireSRWLockExclusive(&FAKE_LOCK);
    struct fake_dev *dev = h->dev;
    fake_keep(dev, 'o', data, size);
    static _Thread_local char noise[2 * FAKE_MOST + 2];
    FILE *f = fake_file(dev->folder, "noise", L"r");
    if (f && fscanf(f, "%d %16384s", &dev->noises, noise) == 2)
        dev->noise_size = fake_bytes(noise, dev->noise);
    if (f)
        fclose(f);
    if (dev->count < FAKE_WAITING) {
        size_t got = fake_reply(dev, 'o', data, size, dev->waiting[dev->count], 0);
        const unsigned char *bytes = data; /* the lines name a report as the driver wrote it: without the 0 that was put before another byte */
        if (!got && !h->parsed->numbered && size > 1 && !bytes[0] && bytes[1])
            got = fake_reply(dev, 'o', bytes + 1, size - 1, dev->waiting[dev->count], 0);
        if (got)
            dev->size[dev->count++] = got;
    }
    fake_complete(over, 0, size);
    fake_deliver(dev);
    ReleaseSRWLockExclusive(&FAKE_LOCK);
    return TRUE;
}

static BOOL fake_read(HANDLE handle, LPVOID data, DWORD size, LPDWORD done, LPOVERLAPPED over)
{
    struct fake_handle *h = fake_of(handle);
    if (!h)
        return ReadFile(handle, data, size, done, over);
    if (fake_is(h->dev->folder, "gone"))
        return fake_fail(ERROR_DEVICE_NOT_CONNECTED);
    if (!(h->access & GENERIC_READ) || size != fake_length(&h->parsed->top[h->top], 0))
        return fake_fail(ERROR_ACCESS_DENIED);
    AcquireSRWLockExclusive(&FAKE_LOCK);
    ResetEvent(over->hEvent);
    over->Internal = STATUS_PENDING;
    h->reading = over;
    h->into = data;
    h->room = size;
    fake_deliver(h->dev);
    ReleaseSRWLockExclusive(&FAKE_LOCK);
    return over->Internal == 0 ? TRUE : fake_fail(ERROR_IO_PENDING);
}

static BOOL fake_ioctl(HANDLE handle, DWORD code, LPVOID in, DWORD in_size, LPVOID out, DWORD out_size, LPDWORD done, LPOVERLAPPED over)
{
    struct fake_handle *h = fake_of(handle);
    if (!h)
        return DeviceIoControl(handle, code, in, in_size, out, out_size, done, over);
    if (fake_is(h->dev->folder, "gone"))
        return fake_fail(ERROR_DEVICE_NOT_CONNECTED);
    struct fake_dev *dev = h->dev;
    DWORD result = 0, bytes = 0;
    AcquireSRWLockExclusive(&FAKE_LOCK);
    if (code == 0x000B0191 && in && !out && fake_whole(h, 2, in, in_size)) { /* set a feature */
        fake_keep(dev, 'f', in, in_size);
        dev->next_size = fake_reply(dev, 'f', in, in_size, dev->next, 0);
        for (size_t got, i = 0; dev->count < FAKE_WAITING && (got = fake_reply(dev, 'r', in, in_size, dev->waiting[dev->count], (int)i)); i++)
            dev->size[dev->count++] = got;
        fake_deliver(dev);
    } else if (code == 0x000B0192 && !in && out && fake_whole(h, 2, out, out_size)) { /* get one */
        static _Thread_local unsigned char answer[FAKE_MOST];
        unsigned char number = *(unsigned char *)out;
        fake_keep(dev, 'a', out, out_size);
        size_t got = dev->next_size;
        if (got)
            memcpy(answer, dev->next, got);
        else
            got = fake_reply(dev, 'a', out, out_size, answer, 0);
        dev->next_size = 0;
        got = got > out_size ? out_size : got;
        memcpy(out, answer, got);
        if (!got)
            result = ERROR_SEM_TIMEOUT;
        else
            bytes = (DWORD)got - (number ? 0 : 1);
    } else {
        result = ERROR_INVALID_PARAMETER;
    }
    ReleaseSRWLockExclusive(&FAKE_LOCK);
    if (result)
        return fake_fail(result);
    fake_complete(over, 0, bytes);
    return TRUE;
}

static BOOL fake_overlapped(HANDLE handle, LPOVERLAPPED over, LPDWORD done, BOOL wait)
{
    if (!fake_of(handle))
        return GetOverlappedResult(handle, over, done, wait);
    if (over->Internal == STATUS_PENDING)
        return fake_fail(ERROR_IO_INCOMPLETE);
    *done = (DWORD)over->InternalHigh;
    return over->Internal ? fake_fail((DWORD)over->Internal) : TRUE;
}

static BOOL fake_cancel(HANDLE handle, LPOVERLAPPED over)
{
    struct fake_handle *h = fake_of(handle);
    if (!h)
        return CancelIoEx(handle, over);
    AcquireSRWLockExclusive(&FAKE_LOCK);
    if (h->reading == over) {
        h->reading = NULL;
        fake_complete(over, ERROR_OPERATION_ABORTED, 0);
    } else if (h->writing == over && !fake_is(h->dev->folder, "deaf")) {
        h->writing = NULL;
        fake_complete(over, ERROR_OPERATION_ABORTED, 0);
    }
    ReleaseSRWLockExclusive(&FAKE_LOCK);
    return TRUE;
}

static LSTATUS fake_registry(HKEY key, LPCWSTR sub, LPCWSTR value, DWORD flags, LPDWORD type, PVOID data, LPDWORD size)
{
    (void)key, (void)sub, (void)value, (void)flags, (void)type;
    char name[128];
    size_t got = *FAKE_LAST ? fake_text(FAKE_LAST, "board", name, sizeof name) : 0;
    if (!got)
        return ERROR_FILE_NOT_FOUND;
    while (got && (name[got - 1] == '\n' || name[got - 1] == '\r'))
        name[--got] = 0;
    wchar_t *wide = data;
    for (size_t i = 0; i <= got && (i + 1) * sizeof *wide <= *size; i++)
        wide[i] = (unsigned char)name[i];
    return ERROR_SUCCESS;
}

/* For tests/hid_windows_check.py, which asks the layer itself */
__declspec(dllexport) int t_open(const char *path) { int got = hw_open(path, O_RDWR); return got < 0 ? -errno : got; }
__declspec(dllexport) int t_flock(int fd) { return hw_flock(fd, LOCK_EX | LOCK_NB) ? -errno : 0; }
__declspec(dllexport) int t_close(int fd) { return hw_close(fd); }
__declspec(dllexport) int t_write(int fd, const void *data, size_t size) { int got = hw_write(fd, data, size); return got < 0 ? -errno : got; }
__declspec(dllexport) int t_ioctl(int fd, uint32_t request, void *argument) { int got = hw_ioctl(fd, request, argument); return got < 0 ? -errno : got; }
__declspec(dllexport) int t_poll(int fd, int ms) { struct pollfd ready = {.fd = fd, .events = POLLIN}; return hw_poll(&ready, 1, ms) ? ready.revents : 0; }
__declspec(dllexport) int t_read(int fd, void *data, size_t size) { int got = hw_read(fd, data, size); return got < 0 ? -errno : got; }

#define SetupDiGetClassDevsW fake_class
#define SetupDiDestroyDeviceInfoList fake_done
#define SetupDiEnumDeviceInterfaces fake_interfaces
#define SetupDiGetDeviceInterfaceDetailW fake_detail
#define CM_Get_Parent fake_parent
#define CM_Get_Device_IDW fake_id
#define CreateFileW fake_create
#define CloseHandle fake_close
#define HidD_GetAttributes fake_attributes
#define HidD_GetSerialNumberString fake_serial
#define HidD_GetProductString fake_product
#define HidD_GetPreparsedData fake_preparsed
#define HidD_FreePreparsedData fake_free
#define HidP_GetCaps fake_caps
#define HidP_GetLinkCollectionNodes fake_links
#define HidP_GetValueCaps fake_values
#define HidP_GetButtonCaps fake_buttons
#define WriteFile fake_write
#define ReadFile fake_read
#define DeviceIoControl fake_ioctl
#define GetOverlappedResult fake_overlapped
#define CancelIoEx fake_cancel
#define RegGetValueW fake_registry
