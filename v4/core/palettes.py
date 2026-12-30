"""Palettes: lists of colors for effects, each made after something real. See PALETTES at the end; the window and samples.py take them from there.

Colors are worked out in OKLCH: lightness 0 to 1, chroma, hue in degrees. It is the engine's own Oklab (native/engine.c, to_lab()), with a cube
in place of the sRGB curve, so steps that are even here are even on the lights too, and what the engine mixes between two of them lies in between.
Two things that a screen forgives and LEDs don't: hues of full strength look alike where one of the three LEDs does nearly all the work, so neighbors
differ in lightness as well; and dark colors vanish, so the darkest one of a palette is black on purpose or has at least DARKEST
in one channel.

Three of them are not chosen but computed: glowing metal and daylight from Planck's law, a soap film from the interference of its two sides.
"""
import math

DARKEST = 0x28
FORWARD = ((.4122214708, .5363325363, .0514459929), (.2119034982, .6806995451, .1073969566), (.0883024619, .2817188376, .6299787005))
TO_LAB = ((.2104542553, .7936177850, -.0040720468), (1.9779984951, -2.4285922050, .4505937099), (.0259040371, .7827717662, -.8086757660))
TO_CONES = ((1., .3963377774, .2158037573), (1., -.1055613458, -.0638541728), (1., -.0894841775, -1.2914855480))
BACK = ((4.0767416621, -3.3077115913, .2309699292), (-1.2684380046, 2.6097574011, -.3413193965), (-.0041960863, -.7034186147, 1.7076147010))


def _times(matrix, vector):
    return [sum(a * b for a, b in zip(row, vector)) for row in matrix]


def lab(color):
    """0xRRGGBB in the engine's Oklab."""
    return _times(TO_LAB, [v ** (1 / 3) for v in _times(FORWARD, [((color >> n & 255) / 255) ** 3 for n in (16, 8, 0)])])


def _packed(linear):
    red, green, blue = (round(255 * min(1, max(0, v)) ** (1 / 3)) for v in linear)
    return red << 16 | green << 8 | blue


def lch(lightness, chroma, hue):
    """The color, with as much of its chroma as the lights can show at this lightness and hue."""
    def linear(share):
        across, up = (share * chroma * way(math.radians(hue)) for way in (math.cos, math.sin))
        return _times(BACK, [v ** 3 for v in _times(TO_CONES, (lightness, across, up))])
    low, high = 0., 2.  # the first guess is all of it
    for _ in range(14):
        share = (low + high) / 2
        if all(-1e-3 <= v <= 1.001 for v in linear(share)):
            low = share
            if share == 1:
                break
        else:
            high = share
    return _packed(linear(low))


def path(count, *points):
    """`count` colors in even steps of Oklab distance along a way through these (lightness, chroma, hue)."""
    fine = []
    for (l, c, h), (m, d, i) in zip(points, points[1:]):
        fine += [(l + (m - l) * n / 40, c + (d - c) * n / 40, h + (i - h) * n / 40) for n in range(40)]
    fine.append(points[-1])
    places = [lab(lch(*one)) for one in fine]
    far = [0.]
    for a, b in zip(places, places[1:]):
        far.append(far[-1] + math.dist(a, b))
    return [lch(*fine[min(range(len(far)), key=lambda i: abs(far[i] - far[-1] * n / (count - 1)))]) for n in range(count)]


def _seen(spectrum):
    """The color of a spectrum, a function of the wavelength in nm: linear sRGB by the CIE 1931 observer, as Wyman, Sloan and Shirley (2013)
    write it with a few bell curves."""
    def bell(x, middle, left, right):
        return math.exp(-.5 * ((x - middle) * (left if x < middle else right)) ** 2)
    total = [0., 0., 0.]
    for nm in range(390, 721, 6):
        eye = (1.056 * bell(nm, 599.8, .0264, .0323) + .362 * bell(nm, 442, .0624, .0374) - .065 * bell(nm, 501.1, .049, .0382),
               .821 * bell(nm, 568.8, .0213, .0247) + .286 * bell(nm, 530.9, .0613, .0322), 1.217 * bell(nm, 437, .0845, .0278) + .681 * bell(nm, 459, .0385, .0725))
        total = [t + e * spectrum(nm) for t, e in zip(total, eye)]
    return _times(((3.2406, -1.5372, -.4986), (-.9689, 1.8758, .0415), (.0557, -.2040, 1.0570)), total)


def _planck(kelvin):
    return lambda nm: nm ** -5. / (math.exp(1.4388e7 / (nm * kelvin)) - 1)


def glowing(kelvin, lightness):
    """What glows at this temperature, at a lightness of its own, as the real one would span a factor of thousands."""
    linear = [max(0, v) for v in _seen(_planck(kelvin))]
    _, a, b = lab(_packed([v / max(linear) for v in linear]))
    return lch(lightness, math.hypot(a, b), math.degrees(math.atan2(b, a)))


def white(kelvin, light=1.):
    """The white of a lamp of this temperature, in sRGB, as such colors are published. `light`: 1 is all that its strongest color part can give."""
    linear = [max(0, v) for v in _seen(_planck(kelvin))]
    red, green, blue = (light * v / max(linear) for v in linear)
    return sum(round(255 * (12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055)) << n for v, n in ((red, 16), (green, 8), (blue, 0)))


def film(nm, index=1.33):
    """What a film this thick reflects of white light: its two sides are in step or out of it, which depends on the wavelength. Newton's colors."""
    white, linear = (_seen(lambda x: 1.), _seen(lambda x: math.sin(2 * math.pi * index * nm / x) ** 2))
    linear = [max(0, v / w) for v, w in zip(linear, white)]
    return _packed([v * v for v in linear])  # an LED shows the pale colors of high orders as white: squared they stay apart


def apart(one, other):
    """How different two palettes look, about 0 to 1: from each color of each, also those that the engine mixes, the way to the nearest of the other, at the mean."""
    def all_(colors):
        labs = [lab(color) for color in colors]
        return [tuple(x + (y - x) * n / 6 for x, y in zip(a, b)) for a, b in zip(labs, labs[1:]) for n in range(6)] + [tuple(labs[-1])]
    a, b = all_(one), all_(other)
    return (sum(min(math.dist(p, q) for q in b) for p in a) / len(a) + sum(min(math.dist(p, q) for q in a) for p in b) / len(b)) / 2


SAME = .06  # apart() of two palettes of which one is enough: three times what the eye tells apart side by side

PALETTES = {  # name: (what it is made after, colors)
    "Rainbow": ("The six full colors of an RGB light", [0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF]),
    "Even Rainbow": ("All hues, each as light as the next, which the full colors are not", [lch(.74, .14, hue) for hue in range(20, 380, 45)]),
    "Pastel": ("Chalk on a pavement", [0xFF9EB5, 0xFFD6A0, 0xFFF5A0, 0xB4F0B4, 0xA0D8FF, 0xD2B4FF]),
    "Neon": ("Gas tubes over a bar", [0xFF0090, 0xB400FF, 0x0078FF, 0x00F5D2]),
    "Sunset": ("The sky from above to the horizon as the sun goes", [0x2A0A5E, 0xA3186E, 0xFF3C5A, 0xFF8A3C, 0xFFD25A]),
    "Blue Hour": ("Twenty minutes after sunset: deep blue above, the last peach below", path(5, (.3, .17, 266), (.5, .19, 266), (.68, .13, 300), (.8, .13, 400), (.88, .12, 425))),
    "Ocean": ("Open water from the deep to the foam", [0x00143C, 0x004696, 0x0096C8, 0x50DCE6]),
    "Lagoon": ("Shallow water over white sand", [0x003C46, 0x00A08C, 0x3CE6C8, 0xDCFFF0]),
    "Forest": ("Leaves from the shade to the light", [0x05280F, 0x0F6E28, 0x5AB43C, 0xC8DC50]),
    "Moss and Rust": ("An iron gate in a wet wood", [lch(.36, .13, 140), lch(.7, .19, 122), lch(.6, .19, 48), lch(.36, .15, 34)]),
    "Cherry Blossom": ("Petals and the first leaves", [0xFFB4D2, 0xFF6EA0, 0xFFE6F0, 0x96D28C]),
    "Ice": ("A glacier from its cracks to its snow", [0x003C82, 0x3CA0F0, 0xB4E6FF, 0xFFFFFF]),
    "Fire": ("What glows from 850 to 2000 kelvin, by Planck's law", [0, *(glowing(kelvin, light) for kelvin, light in ((850, .35), (1100, .55), (1400, .72), (2000, .9)))]),
    "Daylight": ("One day outside: 1900 kelvin at sunrise, 5500 at noon, the blue of the shade in the evening",
                 [glowing(kelvin, light) for kelvin, light in ((1500, .62), (2200, .8), (5500, .98), (12000, .75), (40000, .45))]),
    "Soap Film": ("Newton's colors: a film of soap from 0 to 0.7 thousandths of a millimeter", [film(nm) for nm in range(0, 701, 50)]),
    "Lavender Field": ("Rows of lavender in the haze", [0x32146E, 0x7846DC, 0xB48CFF, 0xF0D2FF]),
    "Gold": ("Brass, polished and in the shade", [0x6E3C00, 0xDC8C00, 0xFFD250]),
    "Verdigris": ("A copper roof, new and after fifty years", path(5, (.42, .14, 44), (.72, .17, 56), (.8, .1, 110), (.74, .14, 180), (.48, .11, 200))),
    "Candy": ("A jar in a shop window", [0xFF50A0, 0xFF9632, 0xFFF03C, 0x50E678, 0x50AAFF]),
    "Deep Space": ("Hydrogen and dust", [0x0C0C30, 0x281478, 0x7828C8, 0xE650DC]),
    "Northern Sky": ("Oxygen glows green and nitrogen violet", [0x2BFF88, 0x00D8A8, 0x4A5CFF, 0xB02CFF]),
    "Synth City": ("The skyline on a record sleeve of 1984", [0x14004B, 0x7800DC, 0xFF00AA, 0x00DCFF]),
    "City Lamps": ("A street at night: sodium lamps, shop windows, a tram's green, the wet road", [lch(.72, .18, 62), lch(.95, .06, 90), lch(.78, .17, 158), lch(.28, .09, 262)]),
    "Warm White": ("Lamps in a living room", [0xFFB46E, 0xFFD2A0, 0xFFE6C8]),
    "Coral Reef": ("Corals, and the water around them", [0xFF5A5A, 0xFFAA78, 0x00C8C8, 0x005A96]),
    "Citrus": ("Orange, lemon, lime", [0xFF6400, 0xFFB400, 0xFFFF00, 0x96F000]),
    "Berry": ("Blackberries and cream", [0x3C0028, 0xA00064, 0xFF286E, 0xFF96BE]),
    "Royal": ("Velvet and a gold hem", [0x190064, 0x5A1EDC, 0xDC1E8C, 0xFFBE3C]),
    "Cathedral": ("Old window glass: cobalt, ruby, silver stain, copper green, manganese violet",
                  [lch(.45, .2, 264), lch(.56, .23, 25), lch(.86, .16, 90), lch(.64, .16, 150), lch(.48, .19, 305)]),
    "Carpet": ("Wool dyed with madder, indigo and pomegranate, and left as it was", [lch(.44, .2, 24), lch(.3, .15, 264), lch(.72, .15, 78), lch(.92, .05, 85)]),
    "Tiles": ("The domes of Isfahan: cobalt, turquoise, white, ochre", [lch(.42, .17, 262), lch(.76, .12, 205), 0xFFFFFF, lch(.74, .13, 78)]),
    "Saffron": ("Crocus petals and what is picked from them", [lch(.5, .17, 305), lch(.74, .11, 310), lch(.55, .22, 28), lch(.78, .17, 62)]),
    "Signals": ("A harbor at night: red to port, green to starboard, white", [0xFF1414, 0xFFFFFF, 0x00C850]),
    "Night Shift": ("Red that leaves the eyes used to the dark", [0x2C0800, 0x5A1400, 0xA03200]),
}


if __name__ == "__main__":  # python3 -m v4.core.palettes
    assert all(lch(l, math.hypot(a, b), math.degrees(math.atan2(b, a))) == color for color in (0xFF5010, 0x2040A0, 0x808080) for l, a, b in [lab(color)]), "there and back"
    assert max(abs(v) for v in lab(0xFFFFFF)[1:]) < 1e-3 and abs(lab(0xFFFFFF)[0] - 1) < 1e-3, "white is light and has no color"
    sun = [v / 255 for v in _packed([v / max(_seen(_planck(6504))) for v in _seen(_planck(6504))]).to_bytes(3, "big")]
    assert min(sun) > .95, f"what glows at 6504 K is nearly the white of a screen, {sun}"
    assert film(0) == 0, "a film that thin is black: its two sides cancel each other"
    names = list(PALETTES)
    near = min((apart(PALETTES[a][1], PALETTES[b][1]), a, b) for i, a in enumerate(names) for b in names[:i])
    assert near[0] >= SAME, near
    dark = [name for name, (_, colors) in PALETTES.items() for color in colors if 0 < max(color.to_bytes(3, "big")) < DARKEST]
    assert not dark, dark
    print(f"ok: {len(names)} palettes, the nearest are {near[1]} and {near[2]} with {near[0]:.3f}")
