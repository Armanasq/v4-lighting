# Light from the screen

The effect Screen goes on where the picture of a monitor ends. This says what was compared and measured, and what is not done. `tests/screen_check.py` holds the
app to it, and `python3 tests/support/screen_wall.py [folder with photographs]` works out the numbers for the wall again.

## Reading it

One reader for all effects, `system/screen.py`, on a thread of its own. The effect takes the newest picture and never waits for one. Measured on a real X11 session, 3840 x 2160, 30 changes a
second, while other work ran. The limits were set before: at most 5 % of a core, 8 ms for 95 of 100 pictures, and in 24 x 8 regions a mean error of .01 and a worst of .04 (OKLab).

| Way | One core | Graphics | Time, median and 95 of 100 | |
| --- | --- | --- | --- | --- |
| the whole screen through shared memory | 26.6 % | +27 % | 20 and 24 ms | too dear |
| 36 or 90 rows of it | 18 to 39 % | +30 % | up to 28 ms | too dear |
| **made small by the X server (RENDER), 240 x 135** | 2.5 to 5.4 % | +0 to 3.5 % | 1 and 5 to 9 ms | used |
| the same in several halvings | a little more | +5 to 7 % | | worse with text: it takes means of coded values |

The server says when something changed (DAMAGE), so a still screen costs nothing. A made-up photograph is off by .003 on the mean and .006 at most, two real screens by .001 to .010 on the mean.
**The limits do not hold for text:** a made-up page of small letters is off by .019 on the mean and .073 at most, and the worst region of a real screen by .052. One small pixel is the mean
of 4 real ones, not of all 256.

**Adaptive sampling** (finer where the picture has detail) is not built: with photographs even the mean of every pixel would bring the wall only .001 nearer. With a page of text on evenly spaced
lines on a 3840 x 2160 screen there is something to gain: the wall is .035 off now, and .013 with 480 x 270 everywhere, which needs no search for detail. That took 5.6 to 6.9 % of a core
instead of 3 to 3.9 %, over the limit of 5 %, so it is open and not chosen. On 2560 x 1440 the same page is .013 off now and .007 then.

## From the picture to the lights

`core/ambient.py`: each light takes a weighted mean, in linear light, of 80 x 45 cells. The weights are worked out once for a layout. Behind a monitor a light looks at the
edge next to it, 5 % deep. Elsewhere it takes the nearest part, wider by a quarter of its distance.

**What the wall should show** was tried on 13 photographs that were cut to their middle, so that the part around it is known. The color of the edge held outward, from the outermost 2 to 5 %, comes
nearest to what was cut off (.049 to .052 at 150 mm from the wall). A deeper edge (30 %: .062 to .064), the picture mirrored (.058 to .074), or more blur farther out (.054 to .085) are worse.

**What the LEDs should show for that**, 112 of them, OKLab distance on the wall, the light of each LED spread as the distance to the wall says. That spread agrees with `native/room_light.c`
within .11 %. A difference of .02 is about what one just notices; that was the least gain for which a dearer way would be taken.

| LEDs to the wall | plain mean of the edge | weighted (used) | solved, least squares with limits | weighted, 13 runs | 13 even runs |
| --- | --- | --- | --- | --- | --- |
| 30 mm | .045 | .045 | .038 | .051 | .060 |
| 50 mm | .054 | .054 | .046 | .057 | .064 |
| **70 mm** | .061 | .061 | .052 | .063 | .068 |
| 90 mm | .067 | .067 | .058 | .068 | .073 |
| 150 mm | .081 | .081 | .070 | .082 | .084 |

- **The plain mean is as good as the weighted one** behind a monitor. The weights are there for the lights elsewhere, and for strips that are turned or lie at any place.
- Solving gains at most .011, less than one notices, so it is not used.
- The nearer the LEDs are to the wall, the better: 70 mm is 23 % nearer to the aim than 150 mm, 30 mm another 19 %. 50 or 90 mm instead of 70 changes 9 %. Against what was really cut off the
  steps are smaller: .066, .080 and .096 at 30, 70 and 150 mm with 13 runs. All this is for LEDs that shine straight at a flat, white wall.
- The number that is set for the distance does little, and nothing at all up to 80 mm. Above that the LEDs look wider, so the light gets softer, not nearer to the aim. Set to 150 mm instead of 70 the
  wall changes by .0006 on the mean of the photographs and by .003 at most in pictures with hard edges; set to 400 mm by .004 and .017. A single LED at a hard edge changes much more, up to
  .18 and .42. What counts is where the strip really is, and the color of the wall: on the beige wall of the check white is .035 off in its color without the correction and right with it.
- A strip that is upright behind the desk, or on a wall and shines along it, has a wall of its own (`entry["wall"]`, `desk.at_wall()`). It looks at the picture through a bell of a quarter of its
  distance to it, and a spot of a tenth of the way to the wall is added to that: sqrt(bell² + spot² - 8²) mm, nothing up to 80 mm. With 300 mm the bell of the light in the middle of the check grows
  from 39.9 to 49.1 mm. Lights that shine into the room or at the floor have no wall, so nobody is asked about one.
- A strip with an SP548E takes about 13 runs of one color. At 70 mm the steps between them show more than at 150 mm: 6.5 % of the lit wall is off by more than .02, and 4.5 % at 150 mm. The driver
  already puts the borders at the picture's own edges, which halves that (12 % with even runs), and a search through all divisions is not nearer by more than .0004.
- Dimmed for its power supply, all colors stay as they are to each other, so the pattern on the wall is the same, only darker.

**Moving pictures**, 70 mm, a cut each second, against the same light without delay:

| | still | 150 mm a second | 600 mm a second |
| --- | --- | --- | --- |
| SP548E: 41 ms a picture, 20 ms on the way, 13 runs | .016 | .022 | .036 |
| the same with a color for every LED | .011 | .019 | .036 |
| 60 pictures a second, 12 ms on the way, a color for every LED | .003 | .004 | .007 |

So its delay costs more than its runs. A controller that takes every LED 60 times a second is ahead by more than one notices only in fast pictures.

## Over time

- A cut has 90 % of its way behind it after two pictures at 60 a second, also at the calmest setting. Nothing goes past its aim. Film grain moves an LED by one step at most, .3 times a second.
- A light goes out as a whole color and comes back at twice that light, so gray never turns blue or green in the dark. That counts for the light that leaves (`ambient.DARK`), so with *Brightness* at .5 what is
  darker than about 20 of 255 on the screen may show as black, and with 1 only what is darker than about 6.
- The light is made brighter first (`ambient.lifted`) and smoothed after that. With *Brightness* over .5 it is at least as calm as `ambient.LEVEL`, or film grain would show (steps of .030 without, .008 with it, where
  .02 is the limit). The root of the light r becomes 1 - (1 - r)² at 1, so dark parts get up to four times as much light, and gray of 16, 51, 128 and 255 comes out as 38, 93, 189 and 255.
- Until 31 December 2026 it was smoothed first, and what is too dark for an LED was put out before it was made brighter: 48 % of the light of *Elephants Dream* was black. How far the lights then are from what
  they should show, only by going out, smoothing and 8 bits, OKLab, as a mean of 40 s each of three films that were not used for choosing the numbers (*Tears of Steel*, *Cosmos Laundromat*, *Caminandes*):

| *Brightness* .9 | fast scenes | still scenes |
| --- | --- | --- |
| *Speed* 59 %, before and now | .043, .023 | .010, .005 |
| *Speed* 100 %, before and now | .034, .009 | .010, .004 |

- A small network that guesses the picture beyond the edge at the moment when the light appears was trained on five films and tried on two others, with a limit set before: .010 nearer in fast scenes. It got .0097
  (*Tears of Steel*) and .006 (*Caminandes*), so it is not used. Following the motion at the edge alone gained .003. No delay at all would gain .002 to .027 there.
- The whole way to a strip with an SP548E (60 ms, 13 runs), the same three films: fast scenes .075 before, .059 now and .055 at a *Speed* of 100 %; still ones .028, .025 and .024. A controller that takes every
  LED, 20 ms late, would be .021 and .004 off. So what is left is the controller. Calculated, not filmed.
- `ease` counts by its square below 1.2 s. With .202 in full, a Movie at a Speed of 59 %, a cut took 317 ms to nine tenths and 400 ms on an SP548E, and what moved was 151 and 220 ms behind.
  Now that is 67, 150, 24 and 90 ms. Of these the SP548E alone takes 50 to 70. Calculated with the times measured on a real one, not filmed.
- Black bars count after 1 s. Another picture in between for .2 s changes nothing.
- The flash limiter of the engine comes after all this and is as strict as for every other effect.
- A light always gets the newest picture. One that takes 5 times too long is not later after 10 minutes than at the start.

## End to end

From a change on a private screen (Xvfb) to the frame of a light: 14 ms, 9 of 10 under 31 ms, 49 ms at worst. A light adds its own time, about 40 to 60 ms with an SP548E. After 10 s of a still
screen the service rests and looks 20 times a second, so the first change can be 50 ms later. The whole service, 112 LEDs a light, 30 changes a second:

| | 1 light | 5 lights | 10 lights |
| --- | --- | --- | --- |
| one color | 4 % of a core | 7 % | 9 % |
| Screen | 10 % | 15 % | 22 % |

## Not done, not tried

- Wayland: no app may read the screen without the portal and PipeWire. The lights stay dark, and the window says why: on the page where the profile was chosen, at the top and in the settings of
  the effect. What it would take: `org.freedesktop.portal.ScreenCast` over D-Bus, where the desktop asks the user which screen to share, a token to be asked only once, and a small C library that
  takes the pictures from `libpipewire-0.3` and makes them small. Its headers are needed to build that.
- Windows: read with GDI, tried only against a stand-in and never on a real Windows. Desktop Duplication would cost less and say when something changed.
- Compute shaders and the capture of the graphics driver: the X server already makes the picture small on the graphics card, for less than 4 % of it.
- HDR, and protected films, which some players keep black.
- All numbers for the wall are calculated, none is measured with a camera.

## Read

- [IllumiRoom](https://www.microsoft.com/en-us/research/wp-content/uploads/2013/04/illumiroom-illumiroom_chi2013_bjones.pdf), CHI 2013: the edge of the eye sees motion well, but color and shape poorly;
  light that nearly fits but not quite was feared to spoil the effect.
- [180-degree Outpainting from a Single Image](https://arxiv.org/abs/2001.04568): what is far out may be coarse.
- [US 7932953](https://patents.google.com/patent/US7932953B2/en), [EP 2103146](https://patents.google.com/patent/EP2103146B1/en) and
  [WO 2010/061334](https://patents.google.com/patent/WO2010061334A1/en): light behind a television from the mean of a part near the edge, and spots that overlap much.
