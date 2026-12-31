# Spatial Music

`engine/spatial.py`: one field of light in the room, which each light samples at its place. `tests/spatial_check.py` has the criteria.

## Why it was made

Measured first, with chord and drums .8 to the left and then to the right: how far the middle of the light moves on the desk. Of the 21 effects that heard music none moved by a quarter of the desk, though
`native/music.c` knew the side. With Spatial Music it is over .5.

## What was asked for, and where it is

| | |
| --- | --- |
| loudness, bands, onsets, tempo, middle of the sound, notes, two lengths of pieces, gain by the loudest of late | were there: `native/music.c`. Bands and pieces: 24 and 110 ranges, 21 and 340 ms |
| held and struck apart, looking only back | `RANK`, `KEEPS`. Drums change the held light by 17 to 21 %, also with kits that were not used to choose the numbers. A new note takes .18 s |
| side of each range, side of each drum | from the levels of both sides |
| what the sides have in common | one number for all ranges, without what comes from instruments that stand apart, see `_width()` |
| whitening | each range counts half against its own loudest |
| distances over the desk and up the wall | the way from the front over the top and up, unfolded, so a straight line there is the shortest way |
| brightness and speed | `light`, `smooth`, and the sliders of `core/dials.py` |
| soft patches, fronts, sway | Gauss kernels, distance over speed, two slow sines |
| light on time | foreseen on a steady beat (`drummer.Pattern`); each light by how late it is |

## Left out

- **Constant-Q transform:** `music.c` finds the notes from overtones already.
- **Separation by a neural network:** far over 2 % of the computer, or a graphics card, and some 100 ms late.
- **Reaction and diffusion, wave equation, graphs:** `chemical` and `splash` have the first two on the desk. Here a front needs only a distance.
- **Curl noise:** two sines cannot be told from it with so few lights.

## Measured

Without lights, on made sounds. Drums out of the blue: 10 to 14 ms from the first sample to a third of the light. On a steady beat, 120 a minute: 10 ms from the sound on the median, all of 22 within 35 ms. About .5 ms a picture for 211
lights. The app's reading of the sound (20 ms asked for) and the light itself come on top: an SP548E takes 40 to 60 ms, so without a steady beat it misses the 50 ms from sound to light that were aimed for.

## Behind a monitor: `engine/halo.py`

The user said that the music effects are good on the desk and not behind the screen. Measured on the ring in a whole song: Bass Pulse is always dark there, Spectrum 57 % of the time and Sound on Water 88 %.
Center Out, Bass Rings, Song Land and Spatial Music are nearly one color all round, spread / mean .20 to .41. The five scenes of Halo have .64 to 1.07 and are never dark. `tests/halo_check.py` has the criteria.

A ring of 120 places is worked out whether there is a strip or not. All other lights show what the lower side in front of them showed a moment ago, by their distance: first the strips, then the desk.


## Living Score: `engine/score.py`

The user said, after all this, that the music is still shallow. So six patterns were played seven soundtracks and four songs for the first time, 30 s each, and drawn over time. What was wrong was plain to see: each kick was one
pale bar over all lights, the strip and the keys copied the ring, nobody drew the tune, and quiet and loud parts looked alike, as `energy` is between .7 and 1 nearly always.

`tests/score_check.py` has the criteria for made-up sounds. On real music, on the ring behind the monitor, for pieces that were not used while it was built (three soundtracks and the ends of three songs):

| | develops: difference in OKLab of 4 s from the mean of the piece | hues at once | how alike ring, strip and keys are over time, the most alike two |
| --- | --- | --- | --- |
| the best of the six before | .059 (Sound Halo) | 3.9 (Sound Halo) | .50 (Orbit) |
| Spatial Music as it was | .047 | 1.8 | .84 |
| Living Score | .096 | 3.2 | .47 |

A first verdict on five other pieces failed: 1.2 times the best, where 1.5 was asked for. The cause was that the notes moved one way for 28 s. Now that is 16 s, and the second verdict, on pieces never opened, is 1.6.

**Parts of a song** (`Form`): in two made-up songs all 9 changes are heard, 4.2 s late, with nothing too much, and each part that comes back is known again. In four real songs what is found is nearer to the parts that
librosa finds with the whole song at hand than as many at random in three, and in one it is not. So real parts are often missed. Networks do that better (SongFormer, arXiv 2510.02797) and want the whole song.

**Learned light** was read about and left out: Skip-BART (arXiv 2506.01482, ICLR 2026) learned from lighting engineers and gives one color for all, ten times a second; SeqLight (arXiv 2605.03660) shares it among lamps.
Neither knows places, notes or parts, which its authors name as what comes next.

## Music Mirror: `engine/mirror.py`

The user liked the look of Living Score and saw nothing of the music in it. That was measured: of eleven pieces, which one plays could be told from its light in 51 % of stretches of 5 s on the ring and in 11 % on the keyboard,
where chance is 9 %. Notes glowed for two to three seconds, drifted by themselves, and colors followed the part of the song and not the sound.

Four numbers say how much of the music is in the light, as it arrives: strips in 13 blocks, a picture each 45 ms, 60 ms late. The sound is described by a calculation of its own and not by the app's ear. **which**: the rises
of the light over 5 s fit the right piece best. **hits**: how surely a rise within 60 to 230 ms tells a strong onset from a moment without one, .5 is chance. **loud** and **pitch**: correlation of the light with loudness, and
of its height or place with that of the sound. Known answers: loudness itself has .90 and 1.00, the light of another piece .52 and .05.

Nine pieces that were not used to build it (floor, jazz and sintel were):

| | wall which / hits / loud / pitch | other strips which / hits / loud | keyboard which / hits / loud / pitch |
| --- | --- | --- | --- |
| Living Score | 58 % / .59 / .16 / .18 | 38 % / .48 / .05 | 20 % / .50 / .18 / .08 |
| Sound Halo | 84 % / .70 / .42 / **.52** | 31 % / .56 / .17 | 27 % / .46 / .15 / .15 |
| best of the seven before, each number | 84 % / .70 / **.49** / **.52** | 38 % / .56 / .24 | 58 % / .59 / .32 / .15 |
| Music Mirror | **91 %** / **.74** / .45 / .42 | **82 %** / **.75** / **.45** | **84 %** / **.62** / **.44** / **.49** |

It was asked to be the best in all eleven, and is in nine. On the wall Orbit follows loudness and Sound Halo pitch more closely: here each range is measured against itself, so that soft voices are seen, and that costs both.

What the tests showed on the way, each as a cause and not as a guess:

- All small rises as flashes: the three flashes a second that are allowed went to noise. So what sounds is drawn softly, and only strikes that stand out in this song are strong.
- Deep notes are heard 130 ms late, as one needs time to tell them apart, but a kick is noticed after 13 ms. So it learns how each drum of a song looks, its bass included, and shows that at once.
- The summed loudness of the app's 24 ranges told songs apart in 55 % of stretches, how many of the song's own ranges sound now in 100 %. That is what the other strips show.
- The engine counts six turns up or down within a second as flashing. A beat cannot wait, so the fall before it does: a light falls again only 1.02 s after its last fall but one.
- Colors begin at orange. Pure red has a flash rule of its own, and a bass in red ran into it.

## Not known

- Nobody has measured it on real strips. Real records were only played by calculation.
- Strong strikes are at least .52 s apart, by the rule of at most three flashes a second. Over 115 beats a minute every second kick is a faint wave.
- At more than the usual brightness the flash limiter may step in: then it is what keeps to three a second.
