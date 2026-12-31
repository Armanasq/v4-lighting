"""Ready-made looks and palettes, as plain data.

A look goes to native.Engine.render() as it is. Only what differs from the pattern's defaults is
listed. "about", where there is one, says what a look shows. "whole_desk": True is for one that is made for the whole place: it takes all lights, also one
that is on its own, for as long as it shows, see core/looks.py shown(). Positions in "keys" are names from core/layout.py.
"""

from ..core import looks, palettes, savers
from . import kinds, scenes

PALETTES = {name: colors for name, (_, colors) in palettes.PALETTES.items()}


def _sample(category, name, pattern, about="", **look):
    return {"name": name, "category": category, "look": {"pattern": pattern, **look}, **({"about": about} if about else {})}


def _game(name, pattern, about, **look):
    """A game that plays itself, on each keyboard in full. `about` says what one sees and how it ends."""
    return {"name": name, "category": "Games", "about": about, "look": {"pattern": pattern, "spread": 1, **look}}


def _layered(category, name, *layers):
    return {"name": name, "category": category, "look": {"layers": list(layers)}}


def _told(about, sample):
    return {**sample, "about": about}


def _wonder(name, pattern, **values):
    """One piece that the whole place plays."""
    return {**_sample("Wonders", name, pattern, **values), "whole_desk": True}


# Music round a monitor, see halo.py: once for the strips, with a quiet light on all else, and once for the whole desk
ROUND = [("Sound Halo", "The spectrum round your monitor: bass below, high notes above, each side on its own.", (0xFF3CA0, 0xFFA000, 0x00C8A0, 0x1464FF, 0xA01EFF)),
         ("Climbing Light", "Light climbs up both sides of your monitor, each as high as its side of the sound is loud.", (0x00DC78, 0xB4E600, 0xFFB400, 0xFF6464, 0xFF50C8)),
         ("Orbit", "Two lights go round your monitor, once in four beats, and one is below when a beat falls.", (0x1464FF, 0x00C8E6, 0xFFA000, 0xFF3CA0)),
         ("Four Sides", "The kick lights the lower side, the snare the left and right ones, and hats spark along the top.", (0xFF3CA0, 0x28DCFF, 0x7850FF)),
         ("Wheel of Harmony", "Each of the twelve notes has its place round your monitor, so every chord is a figure of its own.", (0xFF3CA0, 0xFFA000, 0x00C8A0, 0x1464FF, 0xA01EFF))]


SCORE = "The music writes one piece of light: its tune climbs the wall, bass and drums run along the strips. Another part of the song brings another picture, and a chorus brings its own back."


def _score(joins):
    if joins == 1:
        return _told(SCORE, {**_layered("Music behind the monitor", "Living Score", {"pattern": "sync", "colors": [0x0A0C14]}, {"pattern": "score", "joins": 1}), "whole_desk": True})
    return _told(f"{SCORE} The keys play the notes.", {**_layered("Music on the whole desk", "Living Score, Whole Desk", {"pattern": "score", "joins": 2}), "whole_desk": True})


MIRROR = "Shows the sound that plays now, and nothing else: low notes below, high ones above, left and right as you hear them. Other strips are lit as far as the song is full."


def _mirror(joins):
    if joins == 1:
        return _told(MIRROR, {**_layered("Music behind the monitor", "Music Mirror", {"pattern": "sync", "colors": [0x0A0C14]}, {"pattern": "mirror", "joins": 1}), "whole_desk": True})
    return _told(f"{MIRROR} The keys are columns that rise with it.", {**_layered("Music on the whole desk", "Music Mirror, Whole Desk", {"pattern": "mirror", "joins": 2}), "whole_desk": True})


def _round(scene, joins):
    name, about, colors = ROUND[scene]
    halo = {"pattern": "halo", "scene": scene, "joins": joins, "colors": list(colors)}
    if joins == 1:
        return _told(f"{about} From there it runs on over the other strips.", {**_layered("Music behind the monitor", name, {"pattern": "sync", "colors": [0x0A0C14]}, halo), "whole_desk": True})
    return _told(f"{about} From there it runs over all of your desk.", {**_layered("Music on the whole desk", f"{name}, Whole Desk", halo), "whole_desk": True})


SAMPLES = [
    _told("The sea stands on your wall, with the monitor in it. A great wave runs along the desk and each press throws up another. Type fast and a storm comes. Lock the computer and it all runs off the desk and is gone.",
          _wonder("Sea on the Wall", "sea")),
    _told("The same sea at night under the moon. Leave it alone and it becomes a mirror. Touch a key and it glows, as the living light in warm seas does.",
          _wonder("Sea by Moonlight", "sea", sky=4, swell=.7)),
    _told("The kick swells out of the wall, the snare answers across from it, hats are sparks and the bass lies on the floor: on the beat and not after it. For music with a steady beat, through speakers.",
          _wonder("Drums in the Wall", "drummer")),
    _told("One minute, begun by you. A green light runs round your monitor that no lamp sends, and then half the wall is greener than a lamp can be. Your eye makes both.",
          _wonder("The Color Nobody Sent", "unsent")),
    _told("Music takes the light out of the room. When it ends, or you press pause, all is dark for a breath. Then the whole song stands on the wall as its negative, brightest at its loudest moment.",
          _wonder("What the Music Leaves", "silence")),
    _told("A glacier, a deep forest, a desert at night. The room travels while you work, and stands still whenever you look up. Try to catch it.",
          _wonder("Somewhere Else", "elsewhere")),
    _told("The blue light follows something that your hands do, and nobody tells you what. Bring it to the amber light when one calls. The letter with the answer opens in two weeks.",
          _wonder("The Sealed Letter", "sealed")),
    _told("Someone small lives at your desk. It hides when you hammer on the keys, leaps through the dark to the monitor, drinks a color from your screen, and one evening it sits down beside your hand.",
          {**_layered("Wonders", "Someone Small", {"pattern": "map", "background": 0x030411}, {"pattern": "being"}), "whole_desk": True}),
    _told("By day your screen goes on over the lights. In the evening, when you have left, they dream: the day runs back into the dark monitor, and at the end the sun of tomorrow rises.",
          {**_layered("Wonders", "The Desk Dreams", {"pattern": "screen", "smooth": .5, "glow": .3}, {"pattern": "dream"}), "whole_desk": True}),
    _told("Your screen goes on over the lights. A strip behind a monitor shows on the wall what is at the edge of the picture, and lights farther away glow in its colors.",
          {**_sample("Screen", "Beyond the Screen", "screen"), "whole_desk": True}),
    _sample("Classic", "Synced Rainbow", "sync", colors=[0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF],
            seconds=11),
    _sample("Classic", "Per-Key Aurora", "drift", colors=[0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF],
            seconds=7.5),
    _sample("Classic", "Ember", "sync", colors=[0x350300, 0xA61B00, 0xFF7505, 0xA61B00], seconds=4.1),
    _sample("Classic", "Ice Blue", "sync", colors=[0x006CB3]),
    _sample("Classic", "Water Drop", "drop", colors=[0x00DFFF, 0x367AFF, 0x865BFF, 0xA0FFED], seconds=1.6),

    _sample("Calm", "Slow Tide", "wave", colors=[0x00143C, 0x004696, 0x0096C8, 0x50DCE6], seconds=18, scale=900,
            direction=15),
    _sample("Calm", "Evening Breath", "breathe", colors=[0xFF7828, 0xB43CC8, 0x2850DC], seconds=8,
            background=0x0A0308),
    _sample("Calm", "Mint Gradient", "gradient", colors=[0x00B482, 0xA0FFDC, 0x3CC8FF], direction=25),
    _sample("Calm", "Moonlit Pond", "pond", colors=[0x2846C8, 0x96BEFF, 0xF0F5FF], density=0.12, speed=180,
            thickness=130, decay=3.5, background=0x04081E),
    _sample("Calm", "Warm Lamp", "sync", colors=[0xFFB46E, 0xFFD2A0, 0xFFE6C8], seconds=20),

    _sample("Vivid", "Rainbow Wave", "wave", colors=[0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF],
            seconds=5, scale=560),
    _sample("Vivid", "Neon Whirl", "spiral", colors=[0xFF0090, 0xB400FF, 0x0078FF, 0x00F5D2, 0x0078FF, 0xB400FF],
            seconds=5, scale=700),
    _sample("Vivid", "Candy Rings", "radial", colors=[0xFF50A0, 0xFF9632, 0xFFF03C, 0x50E678, 0x50AAFF], seconds=6,
            scale=420),
    _sample("Vivid", "Liquid Color", "plasma", colors=[0x1400FF, 0xB400FF, 0xFF0096, 0xFF6400, 0xFF0096, 0x7800FF],
            seconds=10, scale=300),
    _sample("Vivid", "Paint Rollers", "wipe", colors=[0xFF2A6D, 0xFF9600, 0xFFE600, 0x00C878, 0x0A78FF, 0x8C28FF],
            seconds=3, direction=25, softness=0.15),
    _sample("Vivid", "Mosaic Shuffle", "steps", colors=[0xFF50A0, 0xFF9632, 0xFFF03C, 0x50E678, 0x50AAFF],
            seconds=2.5, softness=0.4),
    _sample("Vivid", "Double Helix", "helix", colors=[0x00F0FF, 0xFF0090], seconds=4, scale=300),
    _sample("Vivid", "Relay", "scanner", colors=[0x00E5FF, 0xFF3CB4], seconds=7, scale=70, softness=0.7,
            background=0x00040A),
    _layered("Vivid", "Meteor Shower",
             {"pattern": "stars", "colors": [0x6478B4, 0xB4C8FF], "density": 0.3, "seconds": 5,
              "background": 0x02020C},
             {"pattern": "comets", "colors": [0xFFFFFF, 0x78C8FF, 0xFFB45A], "seconds": 4, "density": 0.6,
              "scale": 130, "blend": "add"}),

    _sample("Nature", "Campfire", "fire", colors=[0x0A0000, 0x780A00, 0xE63200, 0xFF7800, 0xFFD03C], seconds=1.8,
            density=0.5),
    _sample("Nature", "Northern Lights", "borealis", colors=[0x2BFF88, 0x00D8A8, 0x4A5CFF, 0xB02CFF], seconds=12,
            background=0x000610),
    _sample("Nature", "Open Sea", "ocean", seconds=7),
    _sample("Nature", "Summer Rain", "rain", seconds=2.2, density=0.7),
    _sample("Nature", "Starry Night", "stars", density=0.35, seconds=4),
    _sample("Nature", "Fireflies", "fireflies", density=0.55, seconds=22),
    _sample("Nature", "Thunderstorm", "lightning", seconds=3, density=0.7),
    _sample("Nature", "Sunset Sky", "gradient", colors=[0x2A0A5E, 0xA3186E, 0xFF3C5A, 0xFF8A3C, 0xFFD25A],
            direction=90),
    _sample("Nature", "Rain on a Lake", "pond", colors=[0x00A08C, 0x3CDCFF, 0xF0FFF5], density=0.5, strength=1.6,
            intensity=1.6, edges=1, reflection=0.7, background=0x001E28),
    _layered("Nature", "Storm at Sea",
             {"pattern": "ocean", "seconds": 5},
             {"pattern": "lightning", "colors": [0x000000, 0x060A1E, 0xFFFFFF], "seconds": 2.5, "density": 0.6,
              "blend": "add"}),

    _sample("Retro", "Red Scanner", "scanner", colors=[0xFF0000], seconds=2.6),
    _sample("Retro", "Synth Horizon", "wave", colors=[0x14004B, 0x7800DC, 0xFF00AA, 0x00DCFF], seconds=7, scale=800,
            direction=90),
    _sample("Retro", "Radar Room", "radar", seconds=4),
    _sample("Retro", "Dance Floor", "checker", colors=[0xFF2D2D, 0xFFC800, 0x1EE61E, 0x1E78FF], seconds=1.6, scale=57,
            softness=0.3),

    _sample("Seasonal", "Candy Cane", "wave", colors=[0xFF0014, 0xFF0014, 0xFFFFFF, 0xFFFFFF], seconds=8, scale=260,
            direction=35),
    _sample("Seasonal", "Cherry Blossom", "drift", colors=[0xFFB4D2, 0xFF6EA0, 0xFFDCEB, 0xFF8CB4], seconds=6),
    _sample("Seasonal", "Falling Leaves", "rain", colors=[0xFF5A00, 0xFFAA14, 0xC81E00, 0x8C5000], seconds=6,
            scale=14, density=0.55, background=0x0C0400),
    _sample("Seasonal", "Fireworks", "sparks", colors=[0xFFFFFF, 0xFF2850, 0xFFC800, 0x28C8FF], seconds=1.5,
            scale=140, background=0x02020C),

    _sample("Gaming", "WASD", "map", background=0x001024,
            keys={"W A S D": 0xFF5000, "Space LShift": 0xFFB400, "1 2 3 4 5": 0x00B4FF, "R E F Q": 0x00E678, "Esc": 0xFF0000}),
    _sample("Gaming", "WASD on a Slow Wave", "wave", colors=[0x001E50, 0x003C78, 0x1E005A], seconds=10, scale=700,
            keys={"W A S D": 0xFFFFFF, "Space": 0xFF9600}),
    _sample("Gaming", "Arrow Keys", "heartbeat", colors=[0xFF0A2A], seconds=1.6, scale=260,
            keys={"↑ ↓ ← →": 0xFFFFFF}),
    _sample("Gaming", "Power Up", "shockwave", colors=[0xFFFFC8, 0x00F0FF, 0x0050FF, 0x280078], background=0x000414,
            keys={"W A S D": 0x00FF96}),
    _layered("Gaming", "Control Room",
             {"pattern": "wave", "colors": [0x0A0032, 0x003C78, 0x0A0032], "seconds": 8, "scale": 900},
             {"pattern": "glow", "colors": [0x00FFC8, 0xFF3CAC], "seconds": 1.2, "scale": 20, "blend": "lighten"},
             {"pattern": "map", "lights": [{"keys": ["W", "A", "S", "D", "Esc"]}],
              "keys": {"W A S D": 0xFFFFFF, "Esc": 0xFF2020}}),

    _sample("Focus", "Soft White", "sync", colors=[0xFFD8B0]),
    _sample("Focus", "Quiet Blue", "gradient", colors=[0x0A2850, 0x14468C], direction=0),
    _sample("Focus", "Blocks", "zones", colors=[0x1E5AC8, 0x00A0A0, 0x7850DC, 0xC86E1E, 0x3C8C46]),
    _sample("Focus", "Home Row", "map", background=0x0A141E,
            keys={"F J": 0xFFB43C, "A S D G H K L ;": 0x1E6EC8, "Space": 0x14465A}),
    _layered("Focus", "Edges Only",
             {"pattern": "sync", "colors": [0x101418]},
             {"pattern": "gradient", "colors": [0x2850C8, 0x00A0A0],
              "lights": [{"group": "function"}, {"group": "navigation"}, {"group": "numpad"}], "opacity": 0.8}),

    _sample("Typing", "Water", "water"),
    _sample("Typing", "Bath Tub", "water", colors=[0x003C46, 0x00A08C, 0x3CE6C8, 0xDCFFF0], edges=2, reflection=0.85,
            decay=2.2, speed=350, background=0x00191E),
    _sample("Typing", "Wide Swell", "water", colors=[0x190064, 0x5A1EDC, 0xDC1E8C, 0xFFBE3C], thickness=220,
            speed=420, crests=1, decay=2.4, background=0x0A0028, strength=2.2, intensity=1.7),
    _sample("Typing", "Fine Ripples", "water", colors=[0x3CB4FF, 0xC8F5FF, 0xFFFFFF], thickness=70, speed=130,
            crests=3, sharpness=0.1, damping=0.0, background=0x001428),
    _sample("Typing", "Ripple", "ripple"),
    _sample("Typing", "Shockwave", "shockwave"),
    _sample("Typing", "Heat Map", "heat"),
    _sample("Typing", "Crosshair", "cross"),
    _sample("Typing", "Neon Keys", "glow", colors=[0xFF0090, 0xB400FF, 0x0078FF, 0x00F5D2], seconds=1.8, scale=16,
            background=0x06000F),
    _sample("Typing", "Across the Desk", "water", colors=[0x00508C, 0x00D2FF, 0xFFFFFF], speed=380, thickness=130,
            strength=2.2, decay=4.5, damping=0.0, intensity=1.4, background=0x00060F),
    _layered("Typing", "Aurora on Water",
             {"pattern": "borealis", "colors": [0x2BFF88, 0x00D8A8, 0x4A5CFF, 0xB02CFF], "seconds": 14,
              "background": 0x000610, "opacity": 0.45},
             {"pattern": "water", "colors": [0x0050A0, 0x00FFD2, 0xFFFFFF], "decay": 3.0, "blend": "add"}),

    {**_sample("Simulated", "Harbor Mouth", "swell", colors=[0x0050C8, 0x00C8E6, 0xF0FFFF]),
     "about": "Waves come in through two openings in a wall. They spread out behind it, add up in some lanes and cancel in others, as real water does. Each press drops in one more ring."},
    {**_sample("Simulated", "Shoals", "swell", colors=[0x005A50, 0x00C89B, 0xFFF5C8], gaps=0, slow=1.0, thickness=150, speed=200),
     "about": "Swell from the left meets shallow water where your keyboards stand. There the waves get slower and shorter, bend, and pile up in bright spots."},
    {**_sample("Simulated", "Slow Fire", "chemical", colors=[0x3C0014, 0xE61E00, 0xFFC850]),
     "about": "The model of a chemical reaction that glows in fronts. They never fade: where two meet, both go out, and a broken one winds up into a spiral. Each press starts a ring."},
    {**_sample("Simulated", "Loose Beads", "marbles", colors=[0xFF3C28, 0xFFC81E, 0x28C8FF, 0xF0F0FF]),
     "about": "Beads on springs, which rest until you type. A press throws those around it, they knock into others and swing back to their places."},

    _sample("Music", "Spectrum", "music"),
    _sample("Music", "Center Stage", "center"),
    _sample("Music", "Bass Pulse", "pulse"),
    _sample("Music", "Bass Rings", "rings"),
    _sample("Music", "Waterfall", "waterfall"),
    _sample("Music", "Beats on Water", "splash", intensity=1.5),
    _sample("Music", "Sound Mosaic", "notes"),

    {**_sample("Nature", "Lightning", "storm"),
     "about": "Every bolt is grown anew by the physics of a spark: it breaks its way where the electric field is strongest, so it branches like real lightning and never comes twice. "
              "Press a key and it strikes there."},
    {**_sample("Nature", "Behind the Clouds", "storm", kind=5, every=5, colors=[0x1E1464, 0x8C78FF, 0xFFF0E6], decay=1),
     "about": "Lightning that stays inside the clouds and lights them up from within. The clouds are drawn, not computed; the strokes come as far apart as measured in real storms."},
    *(one for joins in (1, 2) for one in (_mirror(joins), _score(joins), *(_round(scene, joins) for scene in range(len(ROUND))))),
    _told("Each sound shines where you hear it, left or right, bass in front and high notes up the wall. Drums run over all devices as waves.",
          {**_sample("Music on the whole desk", "Music in the Room", "spatial"), "whole_desk": True}),
    # Pictures of music, see native/music.h
    _sample("Music", "Flame Tube", "flames", spread=1, about="Each note makes its own row of humps in the flames, and the louder the song, the higher they burn. "
            "In silence they shrink to small blue ones."),
    _sample("Music", "Blue Gas", "flames", spread=1, colors=[0x3C00C8, 0x0046FF, 0x00B4FF, 0xDCFAFF]),
    _sample("Music", "Fountains", "fountain", spread=1, about="Five jets for five parts of the sound, bass on the left, treble on the right: the louder, the higher. "
            "All sway with the bars."),
    _sample("Music", "Fountains of Gold", "fountain", spread=1, colors=[0xFF9632, 0xFFB43C, 0xFFD75A, 0xFF7896, 0xFFF5D2]),
    _sample("Music", "Singing Face", "face", spread=1, about="Its mouth opens with voices and tunes, its head nods with the kick and its eyes look to the side that "
            "the sound comes from. In silence it sleeps."),
    _sample("Music", "Pumpkin", "face", spread=1, colors=[0x501900, 0xFFD23C, 0xFF7800, 0xC83C00]),
    _sample("Music", "Song Land", "land", spread=1, about="The hills are how loud the last 20 seconds were, and their ridge glows where low and high notes play now. "
            "The sun rises while the song grows and sets when it goes quiet."),
    _sample("Music", "Red Planet", "land", spread=1, colors=[0x12041E, 0xC8643C, 0xDC9664, 0xDCF0FF, 0x4B1908]),
    _sample("Music", "Dancers", "dancers", spread=1, about="They reach each pose on the beat, bounce with it and change to another move every eight beats: steps "
            "and swaying arms in quiet music, jumps and kicks in loud music. One is brighter with the kick, one with the snare and one with the tune."),
    _sample("Music", "Drum Kit", "drums", spread=1, about="The snare on the left, the big drum in the middle and the cymbal on the right light up when they "
            "are struck. The line above the big drum is the tune."),
    _sample("Music", "Dancing Grains", "grains", spread=1, about="Grains lie on a loudspeaker. The kick throws those in the middle, the snare a heap at the side and "
            "the hi-hat single ones, then they fall and bounce."),
    _sample("Music", "Gold Dust", "grains", spread=1, colors=[0x6E3C00, 0xDC9628, 0xFFEBC8]),
    _sample("Music", "Boombox", "boombox", spread=1, about="The loudspeakers beat with the kick, more on the side where the sound is. The small ones follow the "
            "hi-hat, the reels turn with the beat and the meter shows the loudness."),
    _sample("Music", "Neon Boombox", "boombox", spread=1, colors=[0xFF46A0, 0x8C50FF, 0x3CF0FF, 0xFFE650]),
    _sample("Music", "Tension", "jaws", about="Two jaws beat with the kick, and close slowly while a song builds up without it. When it comes back "
            "loud, all bursts."),
    _sample("Music", "Piano", "piano", spread=1, about="The keys become those of a piano, from C to the E two octaves higher, with the black ones in the upper rows. The notes that "
            "are heard press their keys: orange in the low octave, blue in the middle, green in the high one. The tune is found best, quiet notes behind it are often missed."),
    _sample("Music", "Sheet Music", "sheet", spread=1, about="Five rows are the five lines. A note on a line lights one row, one between two lines lights both. Blue notes are read as with the "
            "treble clef, orange ones as with the bass clef, and a pink mark before a note is a sharp."),
    _sample("Music", "Piano Roll", "roll", spread=1, about="Each of the 12 notes has its color and its place, C at the front and B at the back. They come in on "
            "the right and move away to the left, over a line that marks the kicks."),
    _told("A soft light on every keyboard that moves as the mouse pointer moves on the screen. Its size, color and trail are yours to set.",
          _sample("Pointer", "Cursor", "cursor", spread=1)),
    _told("The screen is laid over the whole desk: one light goes from device to device as the pointer crosses the screen.",
          _sample("Pointer", "Cursor over the Desk", "cursor", colors=[0xFFF0C8, 0xFF8C1E, 0xB4141E], scale=150, trail=0.9, softness=0.8)),
    _told("The lights are dark, and the pointer is a torch that uncovers the colors under it.", _layered("Pointer", "Torch",
          {"pattern": "plasma", "colors": [0x1400FF, 0x00D2FF, 0x00FF96, 0xFFC800, 0xFF3C00, 0xFF0096], "seconds": 24, "scale": 260},
          {"pattern": "cursor", "colors": [0xFFFFFF, 0xFFFFFF], "spread": 1, "scale": 130, "softness": 0.9, "trail": 0.7, "background": 0, "blend": "multiply"})),
    _told("The pointer glows and throws off embers. The faster your hand, the farther they fly before they cool and fall.",
          _sample("Pointer", "Flying Embers", "embers", spread=1)),
    _told("Ice covers warm colors. Your pointer melts a path through it, and the ice slowly grows back.", _layered("Pointer", "Frosted Glass",
          {"pattern": "gradient", "colors": [0xFF3C00, 0xFFB400, 0xFF1478]}, {"pattern": "frost", "blend": "normal"})),
    _told("The pointer is a brush whose color changes along the way. What you painted dries and fades within half a minute.",
          _sample("Pointer", "Finger Paint", "paint", spread=1)),
]
SAMPLES += [{"name": name, "category": category, "about": about, "look": {"layers": make()}} for category, name, about, make in scenes.OTHERS]
SAMPLES += [{"name": name, "category": "Scenes", "about": about, "look": {"layers": make()}} for name, about, make in scenes.SCENES]
SAMPLES += [{"name": name, "category": looks.AMBIENT, "about": about, "whole_desk": True, "look": {"layers": make()}} for name, about, make in kinds.KINDS]

SAMPLES += [
    _game("Falling Blocks", "blocks", "Blocks fall along the keyboard and pile up at its left end; a full line lights up and goes. A game is lost when the "
          "pile reaches the right end, after a minute or two, and very rarely it is won with an empty well."),
    _game("Falling Blocks from Above", "blocks", "You look down into the well: a bright block is moved over the floor and dropped, and the deeper a floor lies "
          "the darker it is. A full floor flashes and all sinks by one. It is lost when the pile gets up to you.", view=0),
    _game("Falling Blocks in a Hurry", "blocks", "Seen from the side, in soft colors and fast, with the pile at the right end. A full line lights up and goes. "
          "The pile reaches the left end when the game is lost.",
          colors=[0xFF9EB5, 0xFFD6A0, 0xFFF5A0, 0xB4F0B4, 0xA0D8FF, 0xD2B4FF, 0xFFFFFF], seconds=1, reverse=1, background=0x06030A),
    _game("Football from Above", "football", "A match on a green pitch, three on each side, with a goal at the left and the right end. The white dot is the ball. A goal "
          "sends a wave in the color of the side over the pitch and the desk; the whistle goes after about two minutes."),
    _game("Football from the Side Line", "football", "The same kind of match from the edge of the pitch: the players run past, high balls fly in arcs, the crowd sits in "
          "the upper rows, and the view follows the ball to the goals.", view=1),
    _game("Penalties", "football", "You stand behind the shooter and look at the goal. Five shots for each side, then on until one is ahead; the keeper guesses a corner. "
          "A strip keeps the score, one light for each shot. The winner's color fills the goal.", view=2),
    _game("Hungry Snake", "hungry_snake", "Seen from above: a snake winds over the keys to the pulsing light, eats it and grows, until it has shut itself in and falls "
          "apart. Now and then it fills the whole board and wins. A strip fills up with it."),
    _game("Ball and Wall", "wall", "Seen from above: a bat at the left end sends a ball against a wall at the right, and every hit takes a brick out. Pale bricks hide another "
          "ball. Each new wall is faster; with the third lost ball what is left comes down."),
    _game("Table Tennis", "rally", "Seen from the side: the ball hops over the net in high arcs and flat smashes, until one of the two misses it. Up to eleven points; the "
          "winner's color fills the room. A strip keeps the score from both ends."),
]

# Small worlds that go on by themselves, see native/scenes.h. "about" says what one sees, and from where.
SAMPLES += [{"name": name, "category": "Scenes", "about": about, "look": {"pattern": pattern, **look}} for name, about, pattern, look in (
    ("Road Trip", "Seen from the side: your car stays in place while town, coast, forest, bridges and tunnels go by, at any hour and in any weather. It stops at red lights.",
     "car", {}),
    ("Night Drive", "Seen from behind your car: the road runs to the horizon, lamps come nearer, others come toward you or are overtaken.", "car",
     {"view": 2, "hour": 4, "car_color": 0x1E50FF}),
    ("Country Road", "Seen from behind your car by day: curves, hills and trees, a village now and then.", "car", {"view": 2, "hour": 2, "car_color": 0xFFB400}),
    ("Headlights", "Seen from above at night: a car drives across the lights where it likes, turns, brakes for others and leaves its tracks.", "car",
     {"view": 0, "hour": 4, "pace": .8}),
    ("Rush Hour", "Seen from above by day: a small city with streets, parks and roofs. Cars and buses queue at the lights, turn off, and make way for an ambulance.", "city",
     {"view": 0, "hour": 2, "density": .6}),
    ("City of Lamps", "Seen from above at night: streets in lamplight, white and red car lights, a few windows, now and then a helicopter or fireworks.", "city",
     {"view": 0, "hour": 4}),
    ("River Skyline", "Seen from a ferry: houses against the sky, a train on its bridge, planes and boats. In the evening the windows light up one by one.", "city", {"view": 1}),
    ("Jungle Falls", "Seen from the side: leaves in the wind, a waterfall and shafts of light. Birds, a monkey, a snake; when a tiger or an elephant comes, the others flee.", "jungle",
     {"weather": 1}),
    ("Eyes in the Dark", "Seen from the side at night: fireflies over the water, until two eyes look out of the dark. Thunderstorms come and go.", "jungle", {"hour": 4, "density": .8}),
    ("Over the Treetops", "Seen from above: a river winds through the forest, clouds throw their shadows, birds cross in a V, a canoe goes by.", "jungle", {"view": 0, "hour": 2}),
    ("Village by the River", "Seen from above at night: a fire between huts, the river in the moonlight, a canoe with a lantern.", "jungle", {"view": 0, "hour": 4, "weather": 1}),
    ("Shop Windows", "Seen from the pavement on a wet evening: people with umbrellas pass lit shops, stop, go in, and the signs mirror on the ground.", "street", {"hour": 3, "weather": 2}),
    ("Passers-by", "Seen from the pavement through the day: walkers, dogs, children with balloons and bicycles in both directions, now and then a bus close by.", "street", {}),
)]

# Made for light strips, see native/strips.h: a flat line that goes through the room, and lights that run along a strip. One effect each, so few settings
SAMPLES += [{"name": name, "category": "Strips", "about": about, "look": {"pattern": pattern, **look}} for name, about, pattern, look in (
    ("Light Curtain", "An upright line goes from left to right and back. It is at the same place on the desk, behind the monitor and on the keys.", "line",
     {"colors": [0x00C8FF], "travel": 1, "speed": 450, "scale": 220, "background": 0x04000C}),
    ("Elevator", "A level line climbs from the desk to the top of the monitor and comes down again. Both sides light up together.", "line",
     {"colors": [0xFFA03C], "heading": 1, "travel": 1, "speed": 180, "scale": 70, "background": 0x080100}),
    ("Slanted Light", "Two lines, tilted like rain in the wind, follow each other through the room.", "line",
     {"colors": [0xFF3C96, 0x7850FF], "heading": 3, "direction": 0, "tilt": 35, "travel": 3, "speed": 400, "scale": 160}),
    ("Two Curtains", "Two lines come from both sides, pass through each other in the middle and go back.", "line", {"colors": [0xFF2850, 0x2864FF], "travel": 2, "speed": 380, "scale": 200}),
    ("Propeller", "A line of two colors turns behind the monitor like a wheel, and over what lies flat like the beam of a lighthouse.", "turning",
     {"colors": [0x00E6B4, 0x8C3CFF], "axis": 1, "seconds": 7, "scale": 170}),
    ("High Tide", "Blue light rises from the desk to the top of the monitor, with a bright edge, and sinks again.", "level", {"heading": 1, "seconds": 14, "scale": 70, "background": 0x000208}),
    ("Round Trip", "One light with a long tail runs around each strip.", "runners", {"speed": 600, "scale": 180, "trail": 1.6}),
    ("Marquee", "Warm lamps move on around the strip, evenly spaced, like those around an old theater sign.", "runners",
     {"colors": [0xFFB450], "count": 4, "speed": 160, "scale": 260, "trail": 0, "background": 0x140500}),
    ("Clash", "Two sparks start together, run around the strip on both sides, and light up where they hit each other.", "meet", {"speed": 700, "scale": 140}),
    ("Full Circle", "The strip fills from its start and empties again, each time in another color.", "fill", {"seconds": 8}),
    ("Tower of Blocks", "Blocks fall down both sides and pile up from the bottom until the strip is full.", "stack", {"seconds": 12}),
    ("Hungry Runner", "A short snake runs around the strip, eats what it finds and gets longer and longer.", "grower", {"speed": 380}),
    ("Quiet Round", "Six parts of the strip breathe one after the other, in soft evening colors.", "parts",
     {"colors": [0xFF7828, 0xFF5A50, 0xC83C82, 0x7846B4, 0x3C50C8, 0x2882D2], "seconds": 14, "background": 0x060204}),
    ("Crossing Tides", "A blue and a red wave go around in opposite directions and mix where they cross.", "crossing", {"speed": 160}),
    ("Break in 25 Minutes", "A full ring empties clockwise and turns from green to red. When the time is over it breathes for half a minute. To start it again, choose another profile and come back.",
     "timer", {"minutes": 25}),
)]
for sample in SAMPLES:  # made for strips, so also for one that is on its own
    if sample["category"] == "Strips":
        sample["whole_desk"] = True
SAMPLES.append({"name": "Word by Word", "category": "Strips", "whole_desk": True,
                "about": "What you type becomes a wall of light: each key moves a block one notch down both sides, and when the ring is full the whole place glows up.",
                "look": {"layers": [{"pattern": "typed", "colors": [0x00B4FF, 0xFF3C8C, 0xFFB428, 0x6E3CFF, 0x14DC96], "background": 0x01030A},
                                    {"pattern": "glow", "colors": [0xFFFFFF, 0x78C8FF], "blend": "add", "lights": [{"group": "keyboards"}]}]}})

SAMPLES += [{"name": {"fireflies": "Fireflies in the Room"}.get(name, saver.label.title()), "category": "Screen savers", "whole_desk": True, "look": {"pattern": "saver", "saver": {"name": name}},
             "about": saver.about + " Here the lights play it alone, also while the monitor shows something else or is off."} for name, saver in savers.SAVERS.items() if name != savers.OWN]
