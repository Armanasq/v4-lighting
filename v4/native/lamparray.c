/*
 * lamparray: lights of any maker that follow the HID LampArray standard, over Linux hidraw. Windows calls it Dynamic
 * Lighting. The standard is chapter 26 of the HID Usage Tables 1.5 (usb.org), "Lighting And Illumination Page (0x59)".
 *
 * The device describes its own reports, so nothing here depends on a model or on a report number. Safety rules:
 *
 *  1. Only an interface with one LampArray, read from the open file itself. One that can also report keys or a mouse is
 *     refused, and so is a LampArray this can't fully follow. Whatever else is there, such as volume keys or a maker's own
 *     channel, is only stepped over: it gets no report, and none of its feature reports may have a number of the LampArray.
 *  2. allowed() is the only way out. It passes three reports, and every byte that has no meaning must be zero:
 *       which lamp do you want to tell about?   needed to read where the lamps are; changes nothing
 *       new colors for some lamps               each lamp exists, once, with levels that it says it has
 *       autonomous mode on or off               off while the app draws, on when it lets go
 *  3. By the standard (26.10, 26.11) none of them is stored: without power the device forgets them.
 *  4. The device's shortest time between two updates is kept.
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

#define SECOND_NS 1000000000LL
#define INTERROGATION_NS (10 * SECOND_NS) /* for all lamps together */
#define REFRESH_NS SECOND_NS              /* take over and send everything again, in case sleep reset the device */
enum { MAX_LAMPS = 1024, MAX_SLOTS = 64, MAX_REPORT = 1024, MAX_USAGES = 512, FARTHEST = 5000000 /* 5 m in um; the desk ends at 10 m */ };
enum { MAX_INTERVAL = 2000000 /* us */, COMPLETE = 1 };
enum { LIGHTING = 0x59 };
/* The reports, by the usage of their collection. */
enum { ATTRIBUTES = 0x02, REQUEST = 0x20, RESPONSE = 0x22, UPDATE = 0x50, CONTROL = 0x70, KINDS = 0x71 };
/* The fields. */
enum { LAMP_COUNT = 0x03, WIDTH, HEIGHT, DEPTH, KIND, INTERVAL, LAMP_ID = 0x21, X = 0x23, Y, Z, PURPOSES, LATENCY,
       RED_LEVELS, GREEN_LEVELS, BLUE_LEVELS, GAIN_LEVELS, PROGRAMMABLE, BINDING, RED = 0x51, GAIN = 0x54, FLAGS,
       AUTONOMOUS = 0x71, FIELDS };
enum { CHANNELS = 4 };

struct field { uint16_t at, size; int32_t max; }; /* in bytes, from the report number on; size 0: not there */
struct report { uint8_t id; uint16_t size; struct field field[FIELDS]; };
struct slot { struct field lamp, channel[CHANNELS]; };
struct layout {
    struct report report[KINDS];
    struct slot slot[MAX_SLOTS];
    uint32_t slots; /* how many lamps one report can update */
};
struct lamp { uint32_t value[FIELDS]; uint16_t level[CHANNELS], shown[CHANNELS]; };
struct la_device {
    int fd, taken, resend;
    pthread_mutex_t lock;
    struct timespec last_update, last_refresh;
    struct layout layout;
    uint32_t info[FIELDS], count;
    struct lamp lamp[MAX_LAMPS];
    struct la_device *next;
};

/* As in v4hid.c: closed devices are kept, never freed, so a handle used after la_close is an error. */
static struct la_device *closed;
static pthread_mutex_t pool = PTHREAD_MUTEX_INITIALIZER;
#define RETURN_LOCKED(d, call) do { \
        if (!(d)) \
            return -EBADF; \
        pthread_mutex_lock(&(d)->lock); \
        int result_ = (d)->fd >= 0 ? (call) : -EBADF; \
        pthread_mutex_unlock(&(d)->lock); \
        return result_; \
    } while (0)

static int64_t since(const struct timespec *then)
{
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (int64_t)(now.tv_sec - then->tv_sec) * SECOND_NS + now.tv_nsec - then->tv_nsec;
}

static void keep_gap(const struct timespec *then, int64_t gap)
{
    int64_t early = gap - since(then);
    struct timespec left = {early / SECOND_NS, early % SECOND_NS};
    if (early > 0 && early <= gap)
        while (nanosleep(&left, &left) && errno == EINTR) {}
}

static uint32_t get(const uint8_t *report, struct field f)
{
    uint32_t value = 0;
    for (int i = f.size; i-- > 0;)
        value = value << 8 | report[f.at + i];
    return value;
}

static void put(uint8_t *report, struct field f, uint32_t value)
{
    for (int i = 0; i < f.size; i++, value >>= 8)
        report[f.at + i] = (uint8_t)value;
}

/* Reading the description */

static int is_report(uint32_t usage)
{
    return usage == ATTRIBUTES || usage == REQUEST || usage == RESPONSE || usage == UPDATE || usage == CONTROL;
}

/* Where the field `usage` of a report belongs, or NULL if this driver has no use for it. */
static struct field *place(struct layout *l, uint32_t kind, uint32_t usage, uint32_t *seen)
{
    int channel = usage >= RED && usage <= GAIN;
    if (usage >= FIELDS)
        return NULL;
    if (kind != UPDATE || !(channel || usage == LAMP_ID))
        return &l->report[kind].field[usage];
    uint32_t slot = seen[usage]++;
    return slot >= MAX_SLOTS ? NULL : channel ? &l->slot[slot].channel[usage - RED] : &l->slot[slot].lamp;
}

/* Follow the description. Strict: 0 only if every item is understood and every report has what it needs. */
static int parse(struct layout *l, const uint8_t *data, size_t length)
{
    static const uint8_t NEEDED[][8] = {{ATTRIBUTES, LAMP_COUNT, WIDTH, HEIGHT, INTERVAL}, {REQUEST, LAMP_ID},
        {RESPONSE, LAMP_ID, X, Y, RED_LEVELS, GREEN_LEVELS, BLUE_LEVELS}, {RESPONSE, PROGRAMMABLE},
        {UPDATE, LAMP_COUNT, FLAGS}};
    uint32_t usages[MAX_USAGES], used = 0, page = 0, size = 0, count = 0, id = 0, kind = 0, depth = 0, applications = 0;
    uint32_t bits[256] = {0}, seen[FIELDS] = {0};
    int32_t max = 0;
    memset(l, 0, sizeof *l);
    for (size_t at = 0; at < length;) {
        const uint8_t head = data[at++];
        const size_t bytes = (head & 3) == 3 ? 4 : head & 3;
        uint32_t value = 0;
        if (at + bytes > length)
            return -EPROTO;
        for (size_t i = 0; i < bytes; i++)
            value |= (uint32_t)data[at + i] << 8 * i;
        at += bytes;
        switch (head & 0xFC) {
        case 0x04: page = value; continue;
        case 0x14: continue; /* logical minimum: nothing here is below zero */
        case 0x24:
            max = bytes == 1 ? (int8_t)value : bytes == 2 ? (int16_t)value : (int32_t)value;
            continue;
        case 0x34: case 0x44: case 0x54: case 0x64: continue; /* physical range and unit: the standard fixes them */
        case 0x74: size = value; continue;
        case 0x84:
            if (!value || value > 255)
                return -EPROTO;
            id = value;
            continue;
        case 0x94: count = value; continue;
        case 0x08:
            if (used == MAX_USAGES)
                return -EPROTO;
            usages[used++] = bytes == 4 ? value : page << 16 | value;
            continue;
        case 0xA0:
            if (!used)
                return -EPROTO;
            if (value == 1) { /* an application: the first thing, and the only one */
                if (depth || applications++ || usages[used - 1] != (LIGHTING << 16 | 1))
                    return -EPROTO;
            } else if (!depth) {
                return -EPROTO;
            } else if (depth == 1) {
                kind = usages[used - 1] >> 16 == LIGHTING ? usages[used - 1] & 0xFFFF : 0;
                kind = is_report(kind) ? kind : 0;
            }
            depth++;
            break;
        case 0xC0:
            if (!depth)
                return -EPROTO;
            if (--depth == 1)
                kind = 0;
            break;
        case 0xB0: /* a feature, which is what all reports of a LampArray are */
            if (!depth || !id || size > 32 || count > 8 * MAX_REPORT || bits[id] + size * count > 8 * (MAX_REPORT - 1))
                return -EPROTO;
            for (uint32_t i = 0; i < count; i++, bits[id] += size) {
                const uint32_t usage = used ? usages[i < used ? i : used - 1] : 0;
                struct field *f = kind && usage >> 16 == LIGHTING ? place(l, kind, usage & 0xFFFF, seen) : NULL;
                if (!f)
                    continue;
                struct report *r = &l->report[kind];
                if (f->size || !(value & 2) || bits[id] % 8 || (size != 8 && size != 16 && size != 32) || (r->id && r->id != id))
                    return -EPROTO;
                *f = (struct field){(uint16_t)(1 + bits[id] / 8), (uint16_t)(size / 8), max};
                r->id = (uint8_t)id;
            }
            break;
        default: /* input, output, ranges of usages, push, pop: none belongs in a LampArray */
            return -EPROTO;
        }
        used = 0; /* the main items use up what was said about usages */
    }
    if (depth || applications != 1)
        return -EPROTO;
    for (size_t i = 0; i < sizeof NEEDED / sizeof *NEEDED; i++)
        for (size_t k = 1; k < sizeof *NEEDED && NEEDED[i][k]; k++)
            if (!l->report[NEEDED[i][0]].field[NEEDED[i][k]].size)
                return -EPROTO;
    for (int i = 0; i < KINDS; i++) {
        l->report[i].size = (uint16_t)((bits[l->report[i].id] + 7) / 8 + 1);
        for (int k = 0; k < i; k++)
            if (l->report[i].id && l->report[i].id == l->report[k].id)
                return -EPROTO;
    }
    /* The largest LampCount that an update may have is the number of slots (26.11.1). */
    max = l->report[UPDATE].field[LAMP_COUNT].max;
    l->slots = max < 1 ? 0 : max < MAX_SLOTS ? (uint32_t)max : MAX_SLOTS;
    /* Many Razer devices have no intensity, neither here nor among the levels. And some descriptions name the colors of the
     * first lamps only: then only those places are used, as an update may always be about fewer lamps. */
    const int gain = l->report[RESPONSE].field[GAIN_LEVELS].size != 0;
    for (uint32_t i = 0; i < l->slots; i++)
        for (int c = 0; c < CHANNELS; c++)
            if (!l->slot[i].lamp.size || !l->slot[i].channel[c].size == (c < GAIN - RED || gain))
                l->slots = i;
    return l->slots ? 0 : -EPROTO;
}

/* Take all but the LampArray out of a description, for parse(): items that don't belong to it become "physical minimum",
 * which says nothing about lamps. Marks the feature reports of others. Not 0 if something here can report keys or a mouse,
 * by the same test as the system rule (lamp_rule() in system/setup-root.sh). */
static int only_lamps(uint8_t *data, size_t length, uint8_t *others)
{
    uint32_t page = 0, of = 0, usage = 0, id = 0, depth = 0;
    int risky = 0, ours = 0;
    size_t first = 0; /* of the items since the last main one: what was said about usages belongs to the next */
    for (size_t at = 0; at < length;) {
        const size_t start = at;
        const uint8_t head = data[at++], kind = head & 0xFC;
        const size_t bytes = (head & 3) == 3 ? 4 : head & 3;
        uint32_t value = 0;
        if (at + bytes > length || kind == 0xA4 || kind == 0xB4 || kind == 0xFC || ((kind == 0x18 || kind == 0x28) && bytes == 4))
            return -EPROTO;
        for (size_t i = 0; i < bytes; i++)
            value |= (uint32_t)data[at + i] << 8 * i;
        at += bytes;
        if (kind == 0x04) {
            page = of = value & 0xFFFF;
        } else if (kind == 0x84) {
            id = value & 0xFF;
        } else if (kind == 0x08) {
            usage = value & 0xFFFF;
            of = bytes == 4 ? value >> 16 : page;
            risky |= usage == 1 || usage == 2 || usage == 6 || usage == 7 || usage == 0x30 || usage == 0x31; /* 0x30 and 0x31: X and Y */
        } else if (kind == 0x18 || kind == 0x28) {
            risky = 1;
            of = page;
        }
        if (of == 7 || of == 0x0D || (of == 1 && risky)) /* before a main item clears it, and after every other one */
            return -EPROTO;
        if ((head & 0x0C) != 0)
            continue;
        if (kind == 0xA0 && !depth++)
            ours = value == 1 && of == LIGHTING && usage == 1;
        const int keep = ours && kind != 0x80 && kind != 0x90;
        if (kind == 0xB0 && !ours)
            others[id] = 1;
        for (size_t i = first; !keep && i <= start; i += 1 + ((data[i] & 3) == 3 ? 4 : data[i] & 3))
            if ((data[i] & 0x0C) != 0x04)
                data[i] = 0x34 | (data[i] & 3);
        if (kind == 0xC0 && depth && !--depth)
            ours = 0;
        first = at;
        usage = 0;
        risky = 0;
    }
    return 0;
}

static int understand(struct layout *l, uint8_t *data, size_t length)
{
    uint8_t others[256] = {0};
    int error = only_lamps(data, length, others);
    if (!error)
        error = parse(l, data, length);
    for (int i = 0; i < KINDS && !error; i++)
        if (l->report[i].id && others[l->report[i].id])
            error = -EPROTO;
    return error;
}

/* Talking to the device */

/* Takes a field out of a report, so that what remains at the end must be zero. */
static uint32_t take(uint8_t *report, struct field f)
{
    uint32_t value = get(report, f);
    put(report, f, 0);
    return value;
}

static int allowed(const struct la_device *d, const uint8_t *report, size_t size)
{
    const struct layout *l = &d->layout;
    const struct report *request = &l->report[REQUEST], *update = &l->report[UPDATE], *control = &l->report[CONTROL];
    uint8_t rest[MAX_REPORT], told[MAX_LAMPS] = {0};
    if (!size || size > sizeof rest || !report[0])
        return 0;
    memcpy(rest, report, size);
    rest[0] = 0;
    if (report[0] == request->id && size == request->size) {
        if (take(rest, request->field[LAMP_ID]) >= d->count)
            return 0;
    } else if (report[0] == control->id && size == control->size) {
        if (take(rest, control->field[AUTONOMOUS]) > 1)
            return 0;
    } else if (report[0] == update->id && size == update->size) {
        uint32_t count = take(rest, update->field[LAMP_COUNT]);
        if (!count || count > l->slots || take(rest, update->field[FLAGS]) > COMPLETE)
            return 0;
        for (uint32_t i = 0; i < count; i++) {
            uint32_t lamp = take(rest, l->slot[i].lamp);
            if (lamp >= d->count || told[lamp]++)
                return 0;
            for (int c = 0; c < CHANNELS; c++)
                if (take(rest, l->slot[i].channel[c]) > d->lamp[lamp].level[c])
                    return 0;
        }
    } else {
        return 0;
    }
    for (size_t i = 0; i < size; i++)
        if (rest[i])
            return 0;
    return 1;
}

static int send_report(struct la_device *d, const uint8_t *out, size_t size)
{
    if (!allowed(d, out, size))
        return -EPERM;
    int sent = ioctl(d->fd, HIDIOCSFEATURE(size), out);
    return sent < 0 ? -errno : (size_t)sent == size ? 0 : -EIO;
}

static int read_report(struct la_device *d, int kind, uint8_t *in)
{
    const struct report *r = &d->layout.report[kind];
    memset(in, 0, MAX_REPORT);
    in[0] = r->id;
    int got = ioctl(d->fd, HIDIOCGFEATURE(r->size), in);
    return got < 0 ? -errno : got == r->size && in[0] == r->id ? 0 : -EPROTO;
}

static int request_lamp(struct la_device *d, uint32_t lamp)
{
    uint8_t out[MAX_REPORT] = {d->layout.report[REQUEST].id};
    put(out, d->layout.report[REQUEST].field[LAMP_ID], lamp);
    return send_report(d, out, d->layout.report[REQUEST].size);
}

static int interrogate(struct la_device *d)
{
    const struct layout *l = &d->layout;
    uint8_t in[MAX_REPORT];
    struct timespec start;
    clock_gettime(CLOCK_MONOTONIC, &start);
    int error = read_report(d, ATTRIBUTES, in);
    if (error)
        return error;
    for (int i = 0; i < FIELDS; i++)
        d->info[i] = get(in, l->report[ATTRIBUTES].field[i]);
    if (d->info[WIDTH] > FARTHEST || d->info[HEIGHT] > FARTHEST || d->info[DEPTH] > FARTHEST || d->info[INTERVAL] > MAX_INTERVAL)
        return -EPROTO;
    if (!d->info[LAMP_COUNT] || d->info[LAMP_COUNT] > MAX_LAMPS)
        return -E2BIG;
    d->count = d->info[LAMP_COUNT];
    /* The device moves on to the next lamp by itself (26.8.2). It is asked again if it did not. */
    error = request_lamp(d, 0);
    for (uint32_t i = 0; i < d->count && !error; i++) {
        struct lamp *lamp = &d->lamp[i];
        const struct field *f = l->report[RESPONSE].field;
        error = read_report(d, RESPONSE, in);
        if (!error && get(in, f[LAMP_ID]) != i) {
            error = request_lamp(d, i);
            error = error ? error : read_report(d, RESPONSE, in);
            if (!error && get(in, f[LAMP_ID]) != i)
                error = -EPROTO;
        }
        for (int k = 0; k < FIELDS && !error; k++)
            lamp->value[k] = get(in, f[k]);
        if (!error && (lamp->value[X] > FARTHEST || lamp->value[Y] > FARTHEST || lamp->value[Z] > FARTHEST))
            error = -EPROTO;
        for (int c = 0; c < CHANNELS && !error; c++) {
            /* A lamp with a fixed color ignores red, green and blue, and wants them to be zero (26.11.1). */
            uint32_t level = c == GAIN - RED || lamp->value[PROGRAMMABLE] ? lamp->value[RED_LEVELS + c] : 0;
            for (uint32_t s = 0; s < l->slots; s++)
                if (level > (uint32_t)l->slot[s].channel[c].max)
                    error = -EPROTO;
            lamp->level[c] = (uint16_t)(level > 0xFFFF ? 0xFFFF : level);
        }
        if (!error && since(&start) > INTERROGATION_NS)
            error = -ETIMEDOUT;
    }
    return error;
}

static int describe(struct la_device *d)
{
    struct hidraw_report_descriptor declared = {0};
    int size = 0;
    if (ioctl(d->fd, HIDIOCGRDESCSIZE, &size) < 0)
        return -errno;
    if (size < 1 || size > HID_MAX_DESCRIPTOR_SIZE)
        return -EPROTO;
    declared.size = (uint32_t)size;
    if (ioctl(d->fd, HIDIOCGRDESC, &declared) < 0)
        return -errno;
    return understand(&d->layout, declared.value, (size_t)size);
}

/* Open a hidraw node and read all about its lamps. On failure returns NULL and stores a negative error in *error. */
struct la_device *la_open(const char *path, int *error)
{
    int fd = open(path, O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) {
        *error = -errno;
        return NULL;
    }
    if (flock(fd, LOCK_EX | LOCK_NB)) { /* another copy of this driver has it. No other program asks for this lock */
        close(fd);
        *error = -EBUSY;
        return NULL;
    }
    pthread_mutex_lock(&pool);
    struct la_device *d = closed;
    if (d)
        closed = d->next;
    pthread_mutex_unlock(&pool);
    if (!d) {
        d = calloc(1, sizeof *d);
        if (!d) {
            close(fd);
            *error = -ENOMEM;
            return NULL;
        }
        pthread_mutex_init(&d->lock, NULL);
    }
    pthread_mutex_lock(&d->lock);
    d->fd = fd;
    d->taken = 0;
    d->count = 0;
    *error = describe(d);
    if (!*error)
        *error = interrogate(d);
    pthread_mutex_unlock(&d->lock);
    if (!*error)
        return d;
    pthread_mutex_lock(&pool);
    pthread_mutex_lock(&d->lock);
    close(fd);
    d->fd = -1;
    d->next = closed;
    closed = d;
    pthread_mutex_unlock(&d->lock);
    pthread_mutex_unlock(&pool);
    return NULL;
}

static int copy_info(const struct la_device *d, int32_t *out)
{
    const int fields[] = {LAMP_COUNT, WIDTH, HEIGHT, DEPTH, KIND, INTERVAL};
    for (int i = 0; i < 6; i++)
        out[i] = (int32_t)d->info[fields[i]];
    return 0;
}

/* What the device says about itself: lamps, width, height and depth in um, kind, and us between updates. */
int la_info(struct la_device *d, int32_t out[6])
{
    RETURN_LOCKED(d, copy_info(d, out));
}

static int copy_lamp(const struct la_device *d, uint32_t lamp, int32_t *out)
{
    const int fields[] = {X, Y, Z, PURPOSES, LATENCY, BINDING, PROGRAMMABLE};
    if (lamp >= d->count)
        return -EINVAL;
    for (int i = 0; i < 7; i++)
        out[i] = (int32_t)d->lamp[lamp].value[fields[i]];
    return 0;
}

/* About one lamp: x, y, z in um from the back left corner, purposes, us until it shows, its key, can change color. */
int la_lamp(struct la_device *d, uint32_t lamp, int32_t out[7])
{
    RETURN_LOCKED(d, copy_lamp(d, lamp, out));
}

static int autonomous(struct la_device *d, int on)
{
    const struct report *r = &d->layout.report[CONTROL];
    uint8_t out[MAX_REPORT] = {r->id};
    if (!r->field[AUTONOMOUS].size)
        return 0; /* the device has no lighting of its own (26.10.1) */
    put(out, r->field[AUTONOMOUS], (uint32_t)on);
    return send_report(d, out, r->size);
}

/* The device wants its interval between losing autonomous mode and the first update too (26.10.1). */
static int take_over(struct la_device *d)
{
    int error = autonomous(d, 0);
    clock_gettime(CLOCK_MONOTONIC, &d->last_update);
    d->last_refresh = d->last_update;
    return error;
}

static int update(struct la_device *d, const uint8_t *rgb, int all)
{
    const struct layout *l = &d->layout;
    const struct report *r = &l->report[UPDATE];
    uint16_t changed[MAX_LAMPS];
    uint32_t left = 0;
    int error = 0;
    for (uint32_t i = 0; i < d->count; i++) {
        struct lamp *lamp = &d->lamp[i];
        const uint8_t *color = rgb + 3 * i;
        const int fixed = !lamp->value[PROGRAMMABLE];
        uint8_t most = color[0] > color[1] ? color[0] : color[1];
        most = most > color[2] ? most : color[2];
        const uint8_t wanted[CHANNELS] = {color[0], color[1], color[2], fixed ? most : 255};
        uint16_t now[CHANNELS];
        for (int c = 0; c < CHANNELS; c++)
            now[c] = (uint16_t)((wanted[c] * (uint32_t)lamp->level[c] + 127) / 255);
        if (all || memcmp(now, lamp->shown, sizeof now))
            changed[left++] = (uint16_t)i;
        memcpy(lamp->shown, now, sizeof now);
    }
    if (!left)
        return 0;
    keep_gap(&d->last_update, (int64_t)d->info[INTERVAL] * 1000);
    for (uint32_t done = 0; done < left && !error;) {
        const uint32_t count = left - done < l->slots ? left - done : l->slots;
        uint8_t out[MAX_REPORT] = {r->id};
        put(out, r->field[LAMP_COUNT], count);
        for (uint32_t i = 0; i < count; i++, done++) {
            put(out, l->slot[i].lamp, changed[done]);
            for (int c = 0; c < CHANNELS; c++)
                put(out, l->slot[i].channel[c], d->lamp[changed[done]].shown[c]);
        }
        put(out, r->field[FLAGS], done == left ? COMPLETE : 0);
        error = send_report(d, out, r->size);
    }
    clock_gettime(CLOCK_MONOTONIC, &d->last_update);
    return error;
}

static int frame(struct la_device *d, const uint8_t *rgb, size_t length)
{
    if (!rgb || length != (size_t)d->count * 3)
        return -EINVAL;
    const int all = !d->taken || d->resend;
    int error = d->taken ? 0 : take_over(d);
    d->taken = 0; /* until every report has gone out, so an error leads to a full resend */
    if (!error)
        error = update(d, rgb, all);
    d->resend = 0;
    /* After the frame and not before it, so that the pause falls between two frames. The next one sends everything. */
    if (!error && since(&d->last_refresh) >= REFRESH_NS) {
        error = take_over(d);
        d->resend = 1;
    }
    d->taken = !error;
    return error;
}

/* Show one frame: 3 bytes of RGB for each lamp. Returns 0 or a negative error. */
int la_frame(struct la_device *d, const uint8_t *rgb, size_t length)
{
    RETURN_LOCKED(d, frame(d, rgb, length));
}

static int release(struct la_device *d)
{
    static const uint8_t dark[3 * MAX_LAMPS];
    d->taken = 0;
    /* Without lighting of its own, off is how it starts (26.11). */
    return d->layout.report[CONTROL].field[AUTONOMOUS].size ? autonomous(d, 1) : frame(d, dark, (size_t)d->count * 3);
}

/* Give the lamps back to the device's own lighting. */
int la_release(struct la_device *d)
{
    RETURN_LOCKED(d, release(d));
}

void la_close(struct la_device *d)
{
    if (!d)
        return;
    pthread_mutex_lock(&pool);
    pthread_mutex_lock(&d->lock);
    if (d->fd >= 0) {
        close(d->fd);
        d->fd = -1;
        d->next = closed;
        closed = d;
    }
    pthread_mutex_unlock(&d->lock);
    pthread_mutex_unlock(&pool);
}
