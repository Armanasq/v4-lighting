/*
 * The rendering engine: a desk of lights, looks and a time in, one color per LED out.
 *
 *     struct v4e *e = v4e_create(1);
 *     v4e_layout(e, &desk);                       where every LED is; call again when something moves
 *     v4e_press(e, led, time);                    for looks that react to keys
 *     v4e_bands(e, levels, count);                for looks that react to sound
 *     v4e_music(e, &now);                         and to what it is made of: drums, beat, notes, sides
 *     v4e_pointer(e, x, y, time);                 for looks that follow the mouse pointer
 *     v4e_render(e, &look, 1, tempo, brightness, time, out, leds * 3);
 *
 * Several looks at once are layers, first at the bottom. A layer covers what is below only where
 * its pattern draws something: what lies below is its background, so the dips of water darken it
 * and a ring fades into it. `solid` gives a layer its own background. Blend modes, opacity and a
 * mask of lights (v4e_overlay) do the rest. Keys, touches and sound reach every layer.
 *
 * It makes no system calls, reads no clock and allocates only in v4e_create. The same calls give
 * the same bytes. Scenes (scenes.h) take another course for every time at which they begin. Any value is safe: numbers out of range are clamped, numbers that are not finite
 * become the default, and an unknown pattern becomes pattern 0. One engine belongs to one thread.
 *
 * Positions are millimetres on the desk, x to the right and y toward the user. Patterns see only
 * positions, so an effect crosses from one device to the next by itself. The desk is where effects
 * are laid out: a gradient spans it, and the water covers it.
 *
 * Lights may stand anywhere up to 30 m from the middle, and change nothing on the desk by that. Out there
 *   - what travels goes on at its own speed: waves, colors that roll or turn, bass rings, water. Beyond the desk
 *     water is not simulated but worked out: each drop is one ring, which neither edges nor other water disturb.
 *     Rings add up and cancel out there too, and a touch out there sends its ring to the desk;
 *   - patterns that end where the desk ends, such as a gradient, show the color of the nearest edge.
 * V4E_ROOM changes that for patterns that have it. Pictures are laid out over all lights in the room instead of
 * the desk or each device, and all in them is larger by as much, so they look different on the desk too. Rings from keys and from bass
 * reach the farthest light with half their strength, and burn out behind their front. For water, where it is on
 * unless switched off, only the way over the desk weakens a wave as it would in water. Without lights off the
 * desk it does nothing.
 *
 * Lights at other heights have two positions. `places` says where they are, for what spreads by distance: rings,
 * waves from a point, water, heat. They cross the air on the straight way, as sound would. `points` says where they
 * are in the picture, for everything else; the caller unfolds the walls for that (core/room.py), so that back in the picture is
 * up on a wall: fire climbs, rain falls.
 *
 * A light of one color that covers several places, such as a strip or a mousepad, shows their mean. Where a
 * pattern has moving things narrower than the light, the mean of them all would hide them, so there it shows
 * only the places close to its middle, within an eighth of a wave. If it is the only light of its device, a wave from a
 * press, a beat or a drop reaches it where it touches it first, and it stays lit until the wave has passed all of it, each
 * moment as bright as where the wave is strongest. `around` is for such a light of which a part is covered, as a mousepad's by
 * a keyboard: everything else shows only the part in `points`.
 *
 * Patterns for strips (strips.h) are another matter: a plane that moves through the room sees only `places`, and what runs along a device sees
 * only how far each point is along its way.
 *
 * A device can be smoothed over time, for lights that take few updates per second: they get the
 * recent average instead of whatever the moment happens to show.
 *
 * Pictures depend on time, not on how often they are asked for. The water runs in fixed steps of
 * its own. Exceptions, all within about a frame: the 0.4 s fade after new looks (none for `play`) starts from the last
 * frame shown, and sound tracking and calming (below) work on the frames they see. If more than
 * 0.25 s passes between two frames, the water only fades for the rest of the gap, and the chemical waves and the
 * marbles stand still for it.
 *
 * What is simulated and what is drawn. `water`, `pond`, `splash` and `swell` solve the wave equation of shallow water,
 * `chemical` an excitable medium, and `marbles` the impacts of round bodies; the source of each model stands above it
 * in engine.c. The heights, the state and the places are computed; their colors, glow and shine are drawn. All other
 * patterns are drawn. Swell, chemical waves and marbles live on the desk: lights beyond it show what its edge shows.
 *
 * Blending. Colors mix in Oklab, so a mix keeps its brightness instead of dipping through dark mud,
 * and equal steps look equal. Mixes also keep most of the saturation of what is mixed, so opposite
 * colors do not meet in gray. Values are decoded with a cube instead of the sRGB curve: how these
 * devices turn values into light is not documented, and with a cube, fading to black is exactly a
 * scaling of the value, which is what the app's brightness control does and keeps the hue on any
 * display. The ends of a mix are returned untouched, so chosen colors come out exactly.
 *
 * Calming. Repeated flashes over a large area can cause seizures (WCAG 2.3.1: no more than three in
 * one second, for brightness and for saturated red). When more than a quarter of a device's LEDs each
 * finish a third flash within one second, at the same time (within a tenth of a second), that device is
 * smoothed over time until the flashing stops. For red a sixth is enough. v4e_calming() says when that
 * happens.
 */
#ifndef V4_ENGINE_H
#define V4_ENGINE_H
#include <stddef.h>
#include <stdint.h>

#ifdef _WIN32
#define V4E_API __declspec(dllexport)
#else
#define V4E_API __attribute__((visibility("default")))
#endif

#define V4E_NODE INT32_MIN  /* zone of a place without a light: it shows the picture there and changes nothing for any light */
enum { V4E_COLORS = 64, V4E_SAMPLE_COLORS = 8, V4E_DEVICES = 32, V4E_POINTS = 4096, V4E_LAYERS = 16,
       V4E_NOTES = 12, V4E_KEYS = 61, V4E_RANGES = 24, V4E_WAVE = 128 };

enum v4e_parameter_id {
    V4E_SECONDS, V4E_DIRECTION, V4E_SCALE, V4E_DENSITY, V4E_SOFTNESS, V4E_RANDOMNESS, V4E_ECHO,
    V4E_PER_KEY, V4E_REVERSE, V4E_MIRROR, V4E_SPREAD, V4E_ORIGIN_X, V4E_ORIGIN_Y,
    V4E_SPEED, V4E_THICKNESS, V4E_CRESTS, V4E_SHARPNESS, V4E_STRENGTH, V4E_DAMPING, V4E_DECAY,
    V4E_INTENSITY, V4E_EDGES, V4E_REFLECTION, V4E_COLOR_BY,
    V4E_GAIN, V4E_ATTACK, V4E_RELEASE, V4E_FLOOR, V4E_AUTO_GAIN, V4E_SENSITIVITY,
    V4E_BACKGROUND, V4E_SEED, V4E_ROOM, V4E_WEIGHT, V4E_SWELL, V4E_GAPS, V4E_SLOW,
    V4E_KIND, V4E_EVERY, V4E_BRANCHES, V4E_BOLT, V4E_STRIKES, V4E_VIEW,
    V4E_PACE, V4E_HOUR, V4E_WEATHER, V4E_PAINT, V4E_TRAIL, V4E_REST,
    V4E_SHOWS, V4E_DEPTH, V4E_SMOOTH, V4E_VIVID, V4E_GLOW, V4E_EASE,
    V4E_HEADING, V4E_TILT, V4E_TRAVEL, V4E_COUNT, V4E_AXIS, V4E_MINUTES, V4E_PRESSES,
    V4E_SKY, V4E_BALANCE, V4E_KEEP, V4E_PLACE, V4E_CALLS,
    V4E_NATURE, V4E_COMPANY, V4E_LASTS, V4E_AFTER, V4E_NIGHTS, V4E_DAWN, V4E_LIGHT, V4E_SIDES, V4E_HELD, V4E_STRUCK, V4E_SCENE, V4E_JOINS, V4E_PARAMETERS
};
enum { V4E_VALUES = 96 };  /* room for parameters in the structures below. A new one changes no size, so engine/native.py has to know only this */
_Static_assert((int)V4E_PARAMETERS <= (int)V4E_VALUES, "more room for parameters is needed, here and in engine/native.py");
enum v4e_kind { V4E_NUMBER, V4E_SWITCH, V4E_CHOICE, V4E_COLOR, V4E_WHOLE };
enum v4e_reacts { V4E_TO_NOTHING, V4E_TO_KEYS, V4E_TO_SOUND, V4E_TO_POINTER, V4E_TO_SCREEN };
enum { V4E_AND_KEYS = 16, V4E_AND_SOUND = 32, V4E_AND_POINTER = 64, V4E_AND_SCREEN = 128 };  /* in `reacts`: it shows something by itself, and answers these too. What is V4E_TO_KEYS shows nothing until a press */
enum v4e_palette { V4E_UNUSED, V4E_LOOP, V4E_RAMP, V4E_ANY };
enum v4e_edges { V4E_OPEN, V4E_DESK_EDGE, V4E_DEVICE_EDGES };
enum v4e_blend { V4E_NORMAL, V4E_ADD, V4E_LIGHTEN, V4E_MULTIPLY, V4E_SCREEN, V4E_BLENDS };
enum v4e_overlay_as { V4E_PATTERN = -1, V4E_BELOW = -2 };
enum v4e_color_by { V4E_BY_HEIGHT, V4E_BY_AGE, V4E_BY_POSITION, V4E_BY_PRESS };

enum v4e_view { V4E_FROM_ABOVE, V4E_FROM_THE_SIDE, V4E_FROM_BEHIND };  /* a pattern may have only the first ones */

struct v4e_point { double x, y; };
struct v4e_place { double x, y, z; };  /* z: above the top of the desk */
struct v4e_device {
    double x, y, width, height, angle;  /* center, size, degrees clockwise */
    double early;                       /* seconds to draw ahead, for a device that responds late;
                                         * reactions to keys and sound cannot come early */
    double smooth;                      /* seconds of averaging, for a device that updates slowly */
    double brightness;                  /* 0 to 1, on top of the brightness of everything */
};
struct v4e_led {
    int32_t device, row, column;        /* its identity: random colors stay with it when it moves */
    int32_t zone;                       /* which block it belongs to, for the Zones pattern. Negative: the same,
                                         * but beside the main lights, so not part of the device's outline */
    int32_t first, points;              /* its sample points; the LED shows their average, see above */
    int32_t around;                     /* this many more points come after those: all that a wave can touch, if not the same */
};
struct v4e_path {                      /* the way along a device, for patterns that run around it: core/paths.py works it out */
    double length;                      /* mm, once around if it is closed. 0: it has none, and such patterns show nothing there */
    double grain;                       /* mm of it that one light covers */
    double again;                       /* mm of a closed one that have a second light on them */
    int32_t closed, strip;              /* strip: it may show only few runs of color at a time */
};
struct v4e_layout {
    const struct v4e_device *devices;
    const struct v4e_led *leds;
    const struct v4e_point *points;
    int32_t device_count, led_count, point_count, reserved;
    double left, top, right, bottom;    /* the desk; if empty, 20 mm around the first device
                                         * and those centered within 1 m of it */
    const struct v4e_place *places;     /* where each of the points really is, or NULL if all lie flat, where they are drawn */
    const struct v4e_path *paths;       /* one for each device, or NULL if none has one */
    const double *ways;                 /* with `paths`: mm from the start of its device's way to each of the points. Below 0: it is not on it */
};

struct v4e_look {
    uint32_t pattern, count;            /* count colors; 0 means the pattern's own */
    uint32_t colors[V4E_COLORS];        /* 0xRRGGBB */
    double value[V4E_VALUES];           /* by v4e_parameter_id; those a pattern does not use are ignored */
    double opacity;                     /* 0 to 1; for the bottom layer, over black */
    int32_t blend;                      /* with the layers below, by v4e_blend. Normal and opacity mix as described
                                         * under Blending, the others work on the values as they are sent */
    int32_t solid;                      /* 1: with its own background. The bottom layer always is */
    int32_t slot;                       /* 0 to V4E_LAYERS - 1, no two the same: its water, touches and place in the
                                         * cycle live here, so they stay with a layer that moves up or down */
    int32_t from;                       /* the LED that the Follow pattern copies, or -1 */
    int32_t play;                       /* 0, or for a layer that a timeline moves the number of its run: whatever changes in it, and that it
                                         * comes or goes, shows at once, without the fade for new looks. Another number starts its pattern anew */
    int32_t reserved;                   /* 0 */
};

/* What the sound is made of at one moment, see music.c. Everything goes from 0 to 1 unless it says more. */
struct v4e_music {
    double level, energy;               /* how loud it is: now, against the last ten seconds; and over three seconds, against the last minutes */
    double bass, middle, treble;        /* three ranges of notes, each against its own last ten seconds: up to 150 Hz, up to 2 kHz, above */
    double kick, snare, hat;            /* jump to the strength of a drum when it is struck, and fall */
    double tempo;                       /* beats a minute, 0 if there is none to be heard */
    double beat, bar;                   /* the place in this beat, and in four of them: 0 when the beat falls. The first of the four is a guess. 0 without a tempo */
    double sure;                        /* how certain the tempo is */
    double bright, rough;               /* where the middle of the sound lies, low to high; noise (1) against notes (0) */
    double side, wide;                  /* -1 all left to 1 all right; how much the two sides differ */
    double drop;                        /* jumps to 1 when the bass of a song comes back after more than 3 s without, and falls */
    double chroma[V4E_NOTES];           /* how strong each note is, whatever its octave: C, C sharp, D ... B. The strongest is near 1 while there are notes */
    double key[V4E_KEYS];               /* the keys of a piano from C2 to C7: how strongly each sounds, 0 while it is not held. Worked out, so some are wrong */
    double left[V4E_RANGES], right[V4E_RANGES];  /* levels of each side, low to high notes, as v4e_bands */
    double wave[V4E_WAVE];              /* -1 to 1: the form of the sound, starting where it rises through zero */
    uint32_t kicks, snares, hats;       /* how many were struck so far. It wraps around; compare with the last one seen */
    uint32_t presses[V4E_KEYS];         /* and how often each key was pressed so far, the same way */
};

struct v4e_parameter {
    const char *name, *label, *unit;    /* a choice lists its options in `unit`, as "First|Second" */
    int64_t kind;
};
struct v4e_range { double low, high, standard; };  /* low == high: the pattern does not use it */
struct v4e_pattern {
    const char *name, *label, *about;
    int32_t reacts, palette;            /* palette: colors are used in a loop, first to last, or any */
    uint32_t count, colors[V4E_SAMPLE_COLORS], reserved;
    struct v4e_range range[V4E_VALUES];
};

/* The tables a window can build its controls from. NULL past the end. */
V4E_API const struct v4e_pattern *v4e_pattern(uint32_t id);
V4E_API const struct v4e_parameter *v4e_parameter(uint32_t id);

/* Slots for 1 to V4E_LAYERS layers. Each reserves 4 MB and uses about 1 of them. */
V4E_API struct v4e *v4e_create(uint32_t slots);
V4E_API void v4e_destroy(struct v4e *e);

/* Copies the layout. The effect goes on when the LEDs are the same ones in new places.
 * Returns 0, or -1 and keeps the old layout if anything is missing, inconsistent or over a limit. */
V4E_API int v4e_layout(struct v4e *e, const struct v4e_layout *layout);

/* `time` may lie between two frames. v4e_touch does the same anywhere on the desk, in any strength. */
V4E_API void v4e_press(struct v4e *e, int32_t led, double time);
V4E_API void v4e_touch(struct v4e *e, double x, double y, double z, double strength, double time);

/* Where the mouse pointer is now, 0 to 1 from left to right and from top to bottom over all screens together. NaN: nobody knows, and what
 * follows it shows nothing. It is laid over the desk, or over each device for a layer with `spread`. */
V4E_API void v4e_pointer(struct v4e *e, double x, double y, double time);

/* Levels from 0 to 1, low to high notes, evenly spaced by pitch. Any count. */
V4E_API void v4e_bands(struct v4e *e, const float *levels, size_t count);

/* The latest of what the sound is made of, for all slots. It stays until the next. NULL is silence. */
V4E_API void v4e_music(struct v4e *e, const struct v4e_music *now);

/* For one slot, one value per LED: a fixed color, V4E_PATTERN, or V4E_BELOW where the layer is not. NULL clears. `at_once`: 1 for a layer
 * with a `play`, else a change fades in like a new look. */
V4E_API int v4e_overlay(struct v4e *e, uint32_t slot, const int32_t *colors, size_t count, int at_once);

/* The place in the cycle, 0 to 1, that a slot shows from now on, one for each device, instead of going on by itself: for lights that
 * follow the clock of another one. Give it before every frame. NULL: it goes on by itself again, from where it is. */
V4E_API int v4e_follow(struct v4e *e, uint32_t slot, const double *turns, size_t count);

/* For one slot, what its Picture or Screen pattern shows on each LED: red, green and blue as sent to the device, and how much of the LED the
 * picture covers, all 0 to 1. The caller works out both (core/pictures.py). It stays until the next one or a new layout. NULL: no picture. */
V4E_API int v4e_picture(struct v4e *e, uint32_t slot, const float *colors, size_t count);

/* What lights show of a screen, in two steps that need no engine, so any thread may take them. Both return 0, or -1 and write nothing if anything
 * is missing or out of range.
 * v4e_cells: the mean light of each square of `side` x `side` pixels, row by row, those at the right and lower edge cut off there: red, green and
 * blue, linear, in `out`. `pixels` has 4 bytes for each: blue, green, red and one that is not used. `light` says how much light each value is.
 * v4e_weigh: light i gets the cells cell[first[i]] to cell[first[i + 1] - 1], each times its `weight`, by a table that the caller worked out once
 * for where the lights are (core/ambient.py). The result is not limited: there may be negative weights. */
V4E_API int v4e_cells(const uint8_t *pixels, int32_t columns, int32_t rows, int32_t side, const float light[256], float *out);
V4E_API int v4e_weigh(const float *cells, int32_t count, const int32_t *first, const int32_t *cell, const float *weight, int32_t lights, float *out);

/* Writes 3 bytes per LED in the layout's order. Returns 0, or -1 if anything is missing, a slot is wrong or
 * used twice, or `size` is wrong. `tempo` is how fast time runs for the patterns, 1 as it is; sound and
 * calming keep to real seconds. New tempo and brightness apply at once and without a jump, new looks fade in. */
V4E_API int v4e_render(struct v4e *e, const struct v4e_look *looks, size_t count, double tempo, double brightness,
                       double time, uint8_t *out, size_t size);

/* Which of the light's points it shows waves at, see above. -1: there is no such light. */
V4E_API int v4e_middle(const struct v4e *e, int led);

/* 1 while the last frame was smoothed because the picture flashed too fast. */
V4E_API int v4e_calming(const struct v4e *e);
#endif
