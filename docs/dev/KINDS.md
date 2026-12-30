# Kinds of ambient light

Thirteen ready-made looks for what somebody does at the screen: `engine/kinds.py`. They are looks like any other, so the Studio, Undo, copies, files and rules for apps work with them, and
the only new parts are those that the looks lacked: places (`core/regions.py`), a time for cuts (`ease` of the pattern `screen`), and the hour as a signal. What each has to do is a table in
`tests/kinds_check.py`, worked out by hand and measured there.

## Rules for a new one

1. It has a row in that table first: what it is for, where its light comes from, how fast, how strong, what black does, how colorful, and what each place gets.
2. It differs from every other by at least .1 (OKLab, five times what one can just see) for a fifth of a second in one of ten made-up scenes, at one of the four places. Else it is another name for one
   that is there.
3. Its sentence says what one sees. Nothing about health, sleep or performance.
4. It rests: what does not follow sound or move by itself sends nothing while the screen stands still.
5. It takes all lights, also one that is on its own (`whole_desk`, see `core/looks.py` `shown()`): a desk half in Cinema and half in something else is not Cinema.

Ambient Focus, in the list after Office, is made in `scenes.session()` and held to its own numbers by `tests/focus_check.py`. Here it is only measured how far it is from the others.

## Measured

Nearest to each other: Ambient Focus, in its first minutes, and Coding at Night .23, Relax and Party .28, Coding at Night and Cinema .28, Relax and Music and Picture .29. Light and speed behind the monitor, 1 for all a light can give:

| | Light for white | for black | A cut to black falls to a tenth in | A white flash of .1 s reaches | Moves with a pan (OKLab) |
| --- | --- | --- | --- | --- | --- |
| Movie | .69 | 0 | .40 s | 6.5 % | .013 |
| Game | 1 | 0 | at once | all | .011 |
| Competitive | .26 | 0 | 1.48 s | 1.2 % | .002 |
| Sport | 1 | .036 | .27 s | | .002 |
| Music and Picture | .12, to 1 with the bass | .010 | | | |

**Left out, by the same measure:**

| Candidate | Nearest | Distance | |
| --- | --- | --- | --- |
| Racing: Game, a little softer | Game | .026 | the same. It needs motion that goes on past the screen, which is another effect |
| News: white as by day | Office | .024 | the same |
| Anime: Movie with stronger colors | Movie | .045 | the same: a slider in one of the user's own does it |
| Series: Movie, brighter and quicker | Movie | .15 | can be told apart, but nobody would know which to take |
| Story game: between Movie and Sport | Sport | .38 | can be told apart. The first to add if somebody asks |

## What was read

| Source | What it says | What came of it |
| --- | --- | --- |
| ITU-R BT.2035 | where films and programs are judged: a wall behind the screen in D65 at 10 % (± 2 %) of the white of the screen, 10 lux in the room, dark matte surfaces | Cinema: neutral, a tenth, and dark everywhere else |
| SMPTE ST 2080-3:2017 | the surround of a reference monitor: 5 cd/m² (± .5), in the color of its white, over at least 90° x 60°, so that the eye keeps a constant neutral reference | Cinema never changes |
| Brown and others 2022, PLOS Biology | advice for healthy adults, as melanopic light at the eye: at least 250 lux by day, at most 10 in the three hours before bed, at most 1 at night | only the direction of Office and Coding at Night: less and warmer in the evening. The app can't measure light at the eye, so it claims nothing |
| manuals and help pages of a television and of lamps that follow a screen | modes for films and for games side by side; the strongest setting is advised for shooters, a gentle one for story games; one music mode takes its colors from the picture and its strength from the sound | Movie and Game, and Music and Picture. Competitive does the opposite of that advice: what moves at the edge of sight draws the eye, so it is there for those whom that disturbs, and Game is for the others |

Not found: a study that measures whether light behind a screen helps or disturbs a player. Not read, only seen quoted: that lamps answer faster and more abruptly in a mode for games than in one for films, and EN 12464-1 about the ratio of light between a task and what surrounds it.

## What is not known

- **How bright any of it is.** The app sends shares of what a strip can give. "A tenth" holds if the strip at full power makes the wall as bright as white on the screen, so Cinema has to be set by eye.
- **White on real LEDs.** The whites are worked out for sRGB (Planck's law, within 6 of 255 of published values). A strip has other primaries: its correction is a setting of the device.
- **Office knows the clock**, not the sun and not when somebody sleeps.
- Nobody has looked at these on a real strip yet.
- The small pictures in the window are drawings: a glow around each light, not light worked out on a wall as in `native/room_light.c`.
