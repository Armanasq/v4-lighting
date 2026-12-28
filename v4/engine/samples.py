"""Ready-made looks and palettes, as plain data.

A look goes to native.Engine.render() as it is. Only what differs from the pattern's defaults is
listed. Positions in "keys" are names from core/layout.py.
"""

PALETTES = {
    "Rainbow": [0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF],
    "Pastel": [0xFF9EB5, 0xFFD6A0, 0xFFF5A0, 0xB4F0B4, 0xA0D8FF, 0xD2B4FF],
    "Neon": [0xFF0090, 0xB400FF, 0x0078FF, 0x00F5D2],
    "Sunset": [0x2A0A5E, 0xA3186E, 0xFF3C5A, 0xFF8A3C, 0xFFD25A],
    "Sunrise": [0x1E2A78, 0x7A3CA0, 0xFF5F7E, 0xFFA050, 0xFFE6A0],
    "Ocean": [0x00143C, 0x004696, 0x0096C8, 0x50DCE6],
    "Lagoon": [0x003C46, 0x00A08C, 0x3CE6C8, 0xDCFFF0],
    "Forest": [0x05280F, 0x0F6E28, 0x5AB43C, 0xC8DC50],
    "Autumn": [0x5A1400, 0xC83C00, 0xFF8C14, 0xFFC83C],
    "Cherry Blossom": [0xFFB4D2, 0xFF6EA0, 0xFFE6F0, 0x96D28C],
    "Ice": [0x003C82, 0x3CA0F0, 0xB4E6FF, 0xFFFFFF],
    "Fire": [0x280000, 0xA01400, 0xFF5A00, 0xFFC828],
    "Ember": [0x350300, 0xA61B00, 0xFF7505, 0xA61B00],
    "Lavender Field": [0x32146E, 0x7846DC, 0xB48CFF, 0xF0D2FF],
    "Mint": [0x00503C, 0x00C896, 0xA0FFDC],
    "Gold": [0x6E3C00, 0xDC8C00, 0xFFD250],
    "Candy": [0xFF50A0, 0xFF9632, 0xFFF03C, 0x50E678, 0x50AAFF],
    "Deep Space": [0x05051E, 0x281478, 0x7828C8, 0xE650DC],
    "Northern Sky": [0x2BFF88, 0x00D8A8, 0x4A5CFF, 0xB02CFF],
    "Volcano": [0x140000, 0x780014, 0xFF3200, 0xFFAA00],
    "Synth City": [0x14004B, 0x7800DC, 0xFF00AA, 0x00DCFF],
    "Arcade": [0xFF2D2D, 0xFFC800, 0x1EE61E, 0x1E78FF],
    "Terminal": [0x001E05, 0x00A032, 0x78FF96],
    "Warm White": [0xFFB46E, 0xFFD2A0, 0xFFE6C8],
    "Coral Reef": [0xFF5A5A, 0xFFAA78, 0x00C8C8, 0x005A96],
    "Citrus": [0xFF6400, 0xFFB400, 0xFFFF00, 0x96F000],
    "Berry": [0x3C0028, 0xA00064, 0xFF286E, 0xFF96BE],
    "Royal": [0x190064, 0x5A1EDC, 0xDC1E8C, 0xFFBE3C],
    "Holiday": [0xFF0F0F, 0xFFFFFF, 0x00B428],
    "Night Shift": [0x1E0500, 0x5A1400, 0xA03200],
}


def _sample(category, name, pattern, **look):
    return {"name": name, "category": category, "look": {"pattern": pattern, **look}}


def _game(name, pattern, about, **look):
    """A game that plays itself, on each keyboard in full. `about` says what one sees and how it ends."""
    return {"name": name, "category": "Games", "about": about, "look": {"pattern": pattern, "spread": 1, **look}}


def _layered(category, name, *layers):
    return {"name": name, "category": category, "look": {"layers": list(layers)}}


SAMPLES = [
    _sample("Classic", "Synced Rainbow", "sync", colors=[0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF],
            seconds=11),
    _sample("Classic", "Per-Key Aurora", "drift", colors=[0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF],
            seconds=7.5),
    _sample("Classic", "Ember", "sync", colors=[0x350300, 0xA61B00, 0xFF7505, 0xA61B00], seconds=4.1),
    _sample("Classic", "Ice Blue", "sync", colors=[0x006CB3]),
    _sample("Classic", "Water Drop", "drop", colors=[0x00DFFF, 0x367AFF, 0x865BFF, 0xA0FFED], seconds=1.6),

    _sample("Calm", "Slow Tide", "wave", colors=[0x00143C, 0x004696, 0x0096C8, 0x50DCE6], seconds=18, scale=900,
            direction=15),
    _sample("Calm", "Lavender Drift", "drift", colors=[0x32146E, 0x7846DC, 0xB48CFF, 0xF0D2FF], seconds=9),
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
    _sample("Retro", "Code Rain", "matrix", seconds=3),
    _sample("Retro", "Synth Horizon", "wave", colors=[0x14004B, 0x7800DC, 0xFF00AA, 0x00DCFF], seconds=7, scale=800,
            direction=90),
    _sample("Retro", "Snake", "snake", seconds=12),
    _sample("Retro", "Radar Room", "radar", seconds=4),
    _sample("Retro", "Amber Terminal", "glow", colors=[0xFFB000, 0xFF8200], background=0x1E0C00, seconds=1.6),
    _sample("Retro", "Dance Floor", "checker", colors=[0xFF2D2D, 0xFFC800, 0x1EE61E, 0x1E78FF], seconds=1.6, scale=57,
            softness=0.3),

    _sample("Seasonal", "Winter Lights", "stars", colors=[0xFFFFFF, 0xB4E6FF, 0x78BEFF], density=0.5,
            background=0x001428, seconds=5),
    _sample("Seasonal", "Holiday Lights", "steps", colors=[0xFF1414, 0x00B428, 0xFFC83C, 0x1E50FF], seconds=1.6,
            softness=0.5),
    _sample("Seasonal", "Candy Cane", "wave", colors=[0xFF0014, 0xFF0014, 0xFFFFFF, 0xFFFFFF], seconds=8, scale=260,
            direction=35),
    _sample("Seasonal", "Cherry Blossom", "drift", colors=[0xFFB4D2, 0xFF6EA0, 0xFFDCEB, 0xFF8CB4], seconds=6),
    _sample("Seasonal", "Falling Leaves", "rain", colors=[0xFF5A00, 0xFFAA14, 0xC81E00, 0x8C5000], seconds=6,
            scale=14, density=0.55, background=0x0C0400),
    _sample("Seasonal", "Pumpkin Glow", "fire", colors=[0x0F0014, 0x5A1400, 0xFF5A00, 0xFFA028], seconds=3.5,
            density=0.6),
    _sample("Seasonal", "Fireworks", "sparks", colors=[0xFFFFFF, 0xFF2850, 0xFFC800, 0x28C8FF], seconds=1.5,
            scale=140, background=0x02020C),

    _sample("Gaming", "WASD", "map", background=0x001024,
            keys={"W A S D": 0xFF5000, "Space LShift": 0xFFB400, "1 2 3 4 5": 0x00B4FF, "R E F Q": 0x00E678, "Esc": 0xFF0000}),
    _sample("Gaming", "WASD on a Slow Wave", "wave", colors=[0x001E50, 0x003C78, 0x1E005A], seconds=10, scale=700,
            keys={"W A S D": 0xFFFFFF, "Space": 0xFF9600}),
    _sample("Gaming", "Arena", "map", background=0x0A0014,
            keys={"Q W E R": 0xFF1E50, "D F": 0xFFD200, "1 2 3 4 5 6": 0x00C8FF, "B": 0xFFFFFF, "Tab Space": 0x8C3CFF}),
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
    _sample("Focus", "Night Shift", "sync", colors=[0x1E0500, 0x5A1400, 0xA03200], seconds=30),
    _layered("Focus", "Edges Only",
             {"pattern": "sync", "colors": [0x101418]},
             {"pattern": "gradient", "colors": [0x2850C8, 0x00A0A0],
              "lights": [{"group": "function"}, {"group": "navigation"}, {"group": "numpad"}], "opacity": 0.8}),

    _sample("Typing", "Water", "water"),
    _sample("Typing", "Harbor", "water", colors=[0x0064FF, 0x00D2FF, 0xE6FFFF], edges=1, reflection=0.9, decay=2.6,
            background=0x000F28),
    _sample("Typing", "Bath Tub", "water", colors=[0x003C46, 0x00A08C, 0x3CE6C8, 0xDCFFF0], edges=2, reflection=0.85,
            decay=2.2, speed=350, background=0x00191E),
    _sample("Typing", "Wide Swell", "water", colors=[0x190064, 0x5A1EDC, 0xDC1E8C, 0xFFBE3C], thickness=220,
            speed=420, crests=1, decay=2.4, background=0x0A0028, strength=2.2, intensity=1.7),
    _sample("Typing", "Fine Ripples", "water", colors=[0x3CB4FF, 0xC8F5FF, 0xFFFFFF], thickness=70, speed=130,
            crests=3, sharpness=0.1, damping=0.0, background=0x001428),
    _sample("Typing", "Colored Waves", "water", colors=[0xFF50A0, 0xFF9632, 0xFFF03C, 0x50E678, 0x50AAFF], color_by=3,
            background=0x0A0A14, decay=2.0),
    _sample("Typing", "Ripple", "ripple"),
    _sample("Typing", "Shockwave", "shockwave"),
    _sample("Typing", "Heat Map", "heat"),
    _sample("Typing", "Crosshair", "cross"),
    _sample("Typing", "Sparks", "sparks"),
    _sample("Typing", "Neon Keys", "glow", colors=[0xFF0090, 0xB400FF, 0x0078FF, 0x00F5D2], seconds=1.8, scale=16,
            background=0x06000F),
    _sample("Typing", "Crossing Waves", "water", colors=[0x0032FF, 0x9600FF, 0xFF0078, 0xFFE600], decay=3.5,
            intensity=1.3, damping=0.0, background=0x00041E),
    _sample("Typing", "Across the Desk", "water", colors=[0x00508C, 0x00D2FF, 0xFFFFFF], speed=380, thickness=130,
            strength=2.2, decay=4.5, damping=0.0, intensity=1.4, background=0x00060F),
    _layered("Typing", "Aurora on Water",
             {"pattern": "borealis", "colors": [0x2BFF88, 0x00D8A8, 0x4A5CFF, 0xB02CFF], "seconds": 14,
              "background": 0x000610, "opacity": 0.45},
             {"pattern": "water", "colors": [0x0050A0, 0x00FFD2, 0xFFFFFF], "decay": 3.0, "blend": "add"}),

    _sample("Music", "Spectrum", "music"),
    _sample("Music", "Sunset Bars", "music", colors=[0x2A0A5E, 0xA3186E, 0xFF3C5A, 0xFF8A3C, 0xFFD25A]),
    _sample("Music", "Center Stage", "center"),
    _sample("Music", "Bass Pulse", "pulse"),
    _sample("Music", "Bass Rings", "rings"),
    _sample("Music", "Waterfall", "waterfall"),
    _sample("Music", "Beats on Water", "splash", intensity=1.5),
    _sample("Music", "Sound Mosaic", "notes"),
    _layered("Music", "Drums and Notes",
             {"pattern": "rings", "colors": [0x1400A0, 0xB400FF, 0xFF3C96], "background": 0x04000C},
             {"pattern": "notes", "colors": [0x000000, 0x00C8FF, 0xFFFFFF], "blend": "add", "opacity": 0.7,
              "lights": [{"group": "function"}, {"group": "numpad"}]}),
]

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
