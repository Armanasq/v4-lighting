#!/usr/bin/env python3
"""Check of the window (v4/window): the real window, service and driver, clicked with a mouse, down to the bytes that
simulated devices get. In sections, two at a time: with all at once the computer is too busy for their time limits.

    /usr/bin/python3 tests/window_check.py [section ...]          V4_SHOTS=/some/folder also saves screenshots

Controls are found by the name that a screen reader says, so a control without a name can't pass. It does not show how
the window looks on a real graphics card, nor that Orca reads it well, and it does not run on Windows. Needs Qt for
Python as v4/system/qt.py finds it, xvfb, xdotool, dbus-run-session and cc.

Pass criteria, written before the first run. Known answers: 006CB3 is the color of Ice Blue in the README. The V4 has
W A S D at row 2 column 4 and row 3 columns 3, 4, 5, and H at row 3 column 8 (OpenRGB's razer_blackwidow_v4_layout). At
b percent a color value v is v * b / 100, rounded.
looks
  opens     the window starts the service by itself, and the live colors on the keyboard page are the bytes it got
  choose    a click on Ice Blue in the list of profiles: 006CB3 on all lights of the keyboard and on the mousepad
  dim       the middle of the brightness slider: 50 %, and 6C B3 become 36 5A everywhere
  one       the slider of the mousepad at its middle: 1B 2D there, the keyboard keeps 36 5A. Undo twice: all is back
  own       the mousepad switched off sync, then red put on the keyboard: the mousepad stays 006CB3
  back      switched on again: red as well
  hue       with Ice Blue every colored pixel of the device's picture and of the light around it has the hue of 006CB3
            and while Synced Rainbow moves all of them have one hue. The hue is taken from amounts of light, value ^ 2.2,
            because there the white light of the room on the keys does not change it: 220.2 degrees for 006CB3. The
            median is within 2 degrees, and less than 1 in 1000 of the pixels is more than 10 away (dark ones have only
            8 bits). With the glow as it was before (it wrapped around above 255) this fails with 1 in 10
  links     the simulated keyboard and mousepad are on USB for the system and say so; the mouse and the laptop's
            lights without a driver say why they are not lit, and none gives the names of those that are as its reason; a light the system does not list never says USB
  off       the power button gives both devices back (spectrum effect), and a second click lights them again
  name      a click on a name and "Side pad" typed: it is called that everywhere, also on its button, and in looks.json;
            Ctrl+Z right after Enter takes the name back and Ctrl+Y gives it again; the button in the field brings back the name that the device reports, and Escape leaves everything as it is
  kept      looks.json holds what was clicked; closing the window leaves the lights on
keys
  effect    "Movement" keys and the effect One color with FF0000: exactly the four lights above are red in the bytes
  undo      one Undo per step takes that back
  press     with Water Drop, a click on H: the first lit frame, of up to 40 keys, is brightest at row 3 column 8
  drag      three sliders (all lights, one device, one effect) follow over 20 places, and each is one undo step
  speed     the seconds of the wave at its lowest and highest: the color at H turns about as often as the slider says
  keyboard  without a mouse: Tab reaches the effects, Return puts one on, Escape goes back to all gear
inside    (a third light, a simulated Basilisk V3 Pro that is switched on. It has the values of FULL in razer_settings_check.py, and the bytes are by hand)
  reads     opening its page asks for each value once, 80 to 88, and writes nothing. The page shows 800 DPI, three stages with the second in use, 1000 a
            second, 5 minutes, 15 %, the wheel, and "Battery 50 %, charging", which is on its card too
  asks      before the user allows it, no control there changes a value, and it says that the device may store it for good
  change    1650 typed: one report 04 05 with 01 06 72 06 72, for 1650 = 0672, and the page shows 1650. Typed again it sends nothing
  refuses   0, 50, 99999, "fast" and "800 x 0" send nothing, and it says what can be typed. The arrow Up sends nothing either
  keyboard  Tab reaches stage 3 and Space uses it, 04 06 with 01 03; the list of the polling rate and a switch of the wheel work by keys as well
  stages    one added is the same as the last one, and removed again it is as before
  end       "Only show them" takes the controls away, and only this device was in looks.json before
  fits      the page at 1100x700, 1440x900 and 1920x1080, with and without the controls, cuts off no text
unlit     (a mouse with settings and no lights: a simulated Naga Epic, 1532:001f, one byte for each direction of its resolution) before it is switched on
          on the Add page nothing is sent; switched on, it is not asked about colors, and "Open its page" shows what it keeps, 794 DPI for the byte 30.
          Allowed, 1650 DPI is written as 3e 3e (1650 * 255 / 6750) and shown as 1641, and 100 is refused. The Devices page says "Settings only",
          does not count it as lit, and opens its page; unplugged, the page closes. No text is cut off at 1100x700
desk      (the desk is 1600 mm wide, the mousepad 920 x 294 mm, the keyboard 466 mm wide; numbers by hand from that)
  scale     the picture of the mousepad is 920 / 466 times as wide as the one of the keyboard, and the desk with what is on
            it fills the page in one direction. Both are new and say so until they are placed
  drag      100 pixels to the right are 100 / scale mm in looks.json, a drag is one step to undo, and that brings it back
  snap      the mousepad dragged near the right edge of the desk ends exactly at it, at x = 800 - 460 = 340
  keys      after a click: Right moves it by 1 mm, Shift and Down by 10 mm; no other device moves
  size      in cm, as a new user has it: 90 and 30 typed as the size of the mousepad are 900 and 300 mm in looks.json and 900 / 920
            of the picture before; "Standard size" brings 920 back and leaves nothing of it in the file
  numbers   90 typed as its angle turns it, also in the picture; 99999 to the right ends at the wall, half its width before
            it; words are refused and change nothing
  wave      a click on the bare desk with a ripple of one wide crest at 500 mm/s: how much later a key is brightest than a nearer one is the
            difference of their distances / 500 within 10 %, in the bytes and in the picture alike. (Not when it first
            passes some level: a wave gets weaker on its way, so the engine alone gives 482 mm/s that way and 501 this way)
  several   Ctrl+A, then the brightness at its middle: half the color on both. Red on the mousepad alone: only it is red
  group     saved from the choice, and one click chooses the same again
  together  both chosen: Shift and Left moves both by 10 mm, and one Undo returns both. R turns one by 90 degrees where it stands and the
            other around it: what was dx, dy from it is -dy, dx
  off       the mousepad switched off is dark and the keyboard is not; the Test button makes it blink white, and only it
  four      with the laptop's keyboard and rear lights and the owner's strip added to the window: all at their real size
  strip     around the desk its middle line is 1610 mm at the back and 810 at each side, under the edge 1530 and 730, and the
            rest meets in front. It keeps its start: as 5 m around the desk had their middle at the back, that is 725 mm along
            the front, 720 from the corner of the desk. So the first part is 1610 - 725 = 885 mm around the desk and
            1530 - (720 - 35) = 845 under its edge; along walls 1 m around the desk it is 3590 - (720 - 5) = 2875, and the
            other 1475 go up the left wall from y = 1395, so the middle is at (1400 + 1395 - 1475) / 2 = 660
  corner    reached with Tab, which scrolls the page, a new one keeps the start of the strip in place. One of 1000 + 1000 mm dragged by 100, 50 mm: the first part is
            1100 mm long, 50 mm lower, and the length stays
regions   (a desk of 1600 x 800 with a net of 50 mm. The keyboard, 466 x 152, has its middle at (-140, 190), so its back left corner is at
          (-373, 114). By the drawing of its keys W is 87.7, 68.9 from there, at (-285.3, 182.9), and A, S and D in the row below at -299.5, -280.5
          and -261.4. Places in the picture are worked out here from those of the keyboard and the mousepad in it)
  drawn     a rectangle pulled from 3 pixels beside (-350, 150) to 3 beside (-200, 250) is one of 150 x 100 around (-275, 200) in
            looks.json, as one step, and not before the mouse lets go. The page says as many lights as the keyboard has between 23
            and 173 mm across and 36 and 136 down, and that the mousepad, one light, stays out
  effect    "One color", picked there: in the bytes exactly these keys are white, W A S D with them, and all else is Ice Blue
  move      pulled by 100 mm it is at -175: W and A are Ice Blue again, one step; one Undo, and it is at -275
  keys      Right is 1 mm and Shift and Down one step of the net, 50 mm; both together at most two steps, undone again
  pull      its front right corner pulled by 50, 50: 200 x 150 around (-250, 225), so the back left corner stays
  turn      the round handle pulled to the right of it: 90 degrees, and only that is different
  numbers   300 typed as its width; 99999 to the right ends 200 mm beside the desk, at 1000; a word is refused and changes nothing
  polygon   four clicks at (300, -300), (600, -300), (600, -100), (300, -200) and Enter: these corners. The third one pulled to (650, -50) leaves the
            others. A corner added after the first is at (450, -300), Delete takes it away again. Escape leaves a drawing without a trace
  shape     a rectangle turned into a polygon keeps its four corners within .1 mm
  eyes      a region hidden by its eye is not in the picture and its effect goes on; a hidden keyboard is not in the picture, and lit as before
  keyboard  without a mouse: the button for a new region, three times Right, a corner reached with Tab and moved by Left
  name      a new name is also in the layer that is limited to it, so the light stays
  delete    Delete takes it away, its keys are Ice Blue, the page names the profile; Undo brings light and region back
layers    (the effect layers under the desk, with the region and the 31 keys of `drawn` above)
  add       "One color" added there is on top and white on both devices; the list says so, and the one below is still Ice Blue
  limit     its choice set to the region: these keys white, all else Ice Blue; a click on its row chooses the region, and that of the
            other row chooses none. Set to Everywhere again it is white on both, without "lights" in looks.json
  switch    its switch off: all Ice Blue; on again: the keys white
  order     dragged below the other one: all Ice Blue; Shift and Up brings it back
  gone      with the region deleted the row says so and the keys are Ice Blue. As many Undos as steps bring back the file as it was
  history   200 typed as the width of the desk and entered, Ctrl+Z gives 160 in the field and 1600 mm in the file, and leaving the field keeps that.
            Ctrl+Y, as the user guide names it, does it again, and Ctrl+Z takes it back
  limits    -50 as the width is 30, the smallest desk, and the page says from where to where it goes
  arrangement  "Rename" takes the keyboard: "Study" and Enter name it so, close the field and leave the keyboard on the button, where Ctrl+Z works.
            Escape closes it with nothing changed, and the page stays
  short     0f0 typed as the color of the mousepad is green, as 00FF00 would be
mesh      (a desk of 1600 x 800 mm; the keyboard as above, and the mousepad of 920 x 294 around (0, 230))
  nodes     at 50 mm 33 x 17 = 561; the page counts as many with a light as there are places nearest to a light, worked out here. 10 cm
            typed: 17 x 9 = 153. 99999 ends at 500 mm: 4 x 3 = 12. One Undo each
  frame     from (-310, 140) to (-190, 260) are the 9 nodes from (-300, 150) to (-200, 250), and Shift with a click at (0, -300) makes it 10. "Make a region"
            of the 9 is one from -325 to -175 and from 125 to 275 with the keys in there, which the page counted before
  brush     painted from (200, -300) to (400, -300) are 5 nodes; with Shift over (300, -300) two parts of 2 are left, and they
            become two regions in one step
  keys      the first arrow goes to the middle, (0, 0); Shift and Right twice choose it, (50, 0) and (100, 0); Space takes the last one away
  open      the button beside the keyboard opens its page with exactly these keys selected
  alone     a region shown alone leaves the keyboard in it and neither the mousepad nor the other region; the light of all goes on
  faint     the slider at its middle is .55, as it goes from .1 to 1. Qt draws each part of the keyboard's picture that strongly, so with only
            the keyboard on the desk it is then .55 (one part) to 1 - .45 x .45 = .80 (two over each other) of the way from the bare
            desk to its full picture; in Layout everything is as it was
  preview   neither lists nor regions are there, only the devices and the tabs; a click starts a wave; Escape leads back
resolution, resolution_room (the distance and number of nodes, and whether effects follow them. Known answers by hand: a desk of 1200 x 600 mm has 1200 / 50 + 1 = 25 by
          600 / 50 + 1 = 13 nodes 50 mm apart, 325 of them; 49 across are 1200 / 48 = 25 mm apart, 49 x 25 = 1225)
  number    the page says "25 × 13 = 325 nodes"; 49 typed as the nodes across: 25 mm in looks.json and "49 × 25 = 1225 nodes", one step, and one Undo
            is 50 mm again. The button "1.9 cm" makes 19 mm, "10 cm" 100. On a desk of 2000 mm 192 across stay 192 (at 10.5 mm, a tenth of a
            millimeter, there would be 191). 1 across ends at 500 mm, 9999 at 10 mm, and the page says from where to where it goes; a word is refused
  places    on the desk of `mesh` 133 lights, the keys and the mousepad, at 133 places; at 100 mm as many nodes as there are different ones nearest to a
            key, worked out here, and one more for the mousepad, whose one light is all around it. At 10 mm, less than a key, each has its
            own, and the page says so and that a key is 1.9 cm wide
  follow    "This mesh", reached with Tab and pressed with Space: "effects": ["desk"] in looks.json, one step. With a rainbow at 100 mm and Simulate on, in one
            and the same frame of the service, each key has the color of its nearest node within 1 of 255, and there are no more colors than nodes; with
            "Each light" there are more colors than nodes. Undo leaves no "effects" in the file
  previews  the small picture of a rainbow has on every key the very color that the engine of the service gives there at the same moment: as it is, with "This
            mesh" at 100 mm, where 466 x 152 mm of keys have at most 6 x 3 nodes, and after the keyboard was moved by 100 mm. The rainbow starts from the keyboard,
            so that then the mousepad has another color. (It lies behind the mousepad here. Of that the service takes a part of the light only, the small pictures
            all of it, so its color is not compared)
  beside    the distance stands as a field beside the button "Simulate" while that is on, and only then, in all four tabs of both pages; 10 typed there is 100 mm
  finest    at 10 mm there are 161 x 81 = 13041 nodes, more than the engine takes: a sentence and a button say the finest distance that can be
            shown. A click on it, and the nodes have their light; one mm less, and they have none
  list      the row "Mesh of ..." in the list at the left opens the tab with one click, also from Layout, on both pages
  room      4000 x 3500 x 2500 mm: 500 is "9 × 8 × 6 = 432 nodes"; 17 across are 250 mm, 17 x 15 x 11 = 2805; "10 cm" is 41 x 36 x 26 = 38376, and
            the button beside the sentence makes it one that shows. "This mesh" adds "room" to "effects" and leaves "desk" in it. With the mousepad's light
            on a floor lamp the page says 1 light at 1 node and 1 place, and the desk 132
simulate  (the button "Simulate" on the Desk page. The desk of `mesh`, so 33 x 17 nodes 50 mm apart: the one at (x, y) is number
          (y + 400) / 50 x 33 + (x + 800) / 50)
  hand      with a picture of the service whose nodes are given colors made up here, each of the 297 nodes behind the devices, y <= 0,
            has its own color, within 3 of 255, at exactly its pixel. Half way from a red one to a dark one the line is .5 x .8 of red, 102 within 12,
            and from there to the next dark one it has no red. A dark node has a faint edge that is brighter than its middle. Colors
            for another number of nodes, or for other distances between them, are not shown at all
  real      with Ice Blue from the service the node at (-150, 200) is 006CB3 within 1, and with the pointer at it the page says its place, that color and
            the key that is there: the ones whose nearest node it is, worked out here, O and L among them (by the keys' places above at -152.7, 182.9 and -166.2, 202). At (0, -300) it says "No light here"
  leave     with the pointer from there to the bar at the top, it says nothing of a node any more
  asks      the service is asked at least once a second for "desk" while it is on, and not at all with it off, on another page, or with
            the window hidden; and again after that
  tabs      the same button with its name and whether it is on in all four tabs, reached with Tab and pressed with Space
  moves     a ring of 500 mm/s from a click at (0, -300) in Preview is brightest at the node 450 mm away .5 s after that 200 mm away, within .1 s.
            The time is the one that the service made the picture for: how late it reaches the window says nothing about the ring
  why       with the lights off, and with both devices showing something of their own, one sentence says so and no node has a color
  still     with a color that does not change no new picture is made in 1 s
  arrows    in Mesh the first arrow goes to the middle, the next to (50, 0) and (50, -50), and the page says the place and color of each
  choose    in Mesh the 9 nodes from (-300, 150) to (-200, 250) can still be chosen, also if the picture has to be fitted anew while the frame is
           pulled, as after something was plugged in: it waits for the mouse. And when Mesh opens it is fitted already
strip
  pinned    with the real service and a simulated SP548E that is pinned to its own effect 1, Rainbow flow: it runs that (the
            controller's mode 3), gets no color after that, and the card says so
  back      one click on the card, and within 5 s it gets the profile's Ice Blue
  own       on the Desk page Rainbow stars, the 7th of its effects, at speed 10 and half its
            brightness: the strip is told exactly that, and the page says that the profile is ignored
  torn      every second picture of the service cannot be read, as when it is just being written: for 2 s the window goes on with the last one and
            tells the service nothing, also when it takes 0.3 s for one round of its work. Without any picture it starts one at once, and 5 s later tells the old one to end
  away      for 3 s the service does not name the strip, as while it connects again: it stays chosen with its page; after 11 s it is gone
  numbers   4350 mm, 720 LEDs a metre and 50 mm between chips, typed on the Desk page, are 3132 LEDs with 87 chips; the last
            two and the switch for its own effects near ours are what the light's own entry says, asked of its helper
start     (a desk of 1200 x 900 mm and a strip 10 mm wide under its edge, so its middle line is 30 + 5 mm inside: by hand, 300 mm
          clockwise from the front right corner is x = 600 - 300 = 300, y = 450 - 35 = 415 from the middle of the desk)
  typed     Front right, along the front and 300 typed on the Desk page: looks.json says so, and the LEDs start at 300, 415. The
            mark called Start is drawn there within 1.5 pixels
  engine    pressed on its own page at its start, 865 and 1695 mm from there, a wave starts at 300, 415 and at the corners -565, 415
            and -565, -415; and the previews get its first and last of 100 points 21.75 mm (half
            of 4350 / 100) from its ends
  hit       both marks can be hit on 24 x 24 pixels or more
  dragged   Start dragged to the left side, 200 mm from its front corner, is x = -565, y = 450 - 200 = 250 within 10 mm; it is
            still under the edge, as long and as clockwise as before, and it is one step to undo
  slip      the strip itself pressed and moved by 20 pixels stays where it is
  off       500 mm typed, End dragged on the strip's own page to x = -300, which is 600 from the start: the page says 100 mm
            further apart, and one click takes 600
  turned    one click there, and it runs the other way from the same start; the key Right moves the start by 10 mm to the right
  kept      another window, opened after this one was closed, shows the same start
way, way_deep (the same strip, on the owner's desk of 1200 x 600, and on 1200 x 900 with the last two. From its start 300 mm before the front right corner it
          passes, by hand, front left at 865, back left at 1395 or 1695, back right at 2525 or 2825, front right at 3055 or 3655, and
          on 600 front left again at 3055 + 1130 = 4185. y of the front is 300 - 35 = 265 or 415)
  list      the rows say that in this order, between Start and End, and the numbers stand within 1.5 pixels of their corners
  light     the mouse over row 2 lights up its corner in the picture, and over this corner its row
  here      "Start here" in row 1 starts it at the front left corner, in the picture at -565, 265 or 415; the click on the back right
            corner of the picture at 565, -265 or -415. Each is one step to undo and the typed length stays
  drag      row 3, back right, dragged above row 1: the numbers in the picture change before it is let go. It starts there and goes
            to back left at 1130, the other way round; one Undo brings all of it back
  never     row 2 dragged below row 3 is no way around a desk: everything stays, and the window says why
  keyboard  Up on row 2 starts at the back left corner and goes down to front left, 530 or 830 mm, and stays on this corner
  one       the strip's own page says that its controller has one color, as the simulated one has
  page      the same rows on the strip's own page, in its place and hardware; the first one's "Start here" there does the same
  free      pulled off the edge its rows are Corner 1 to 4; row 2 moved up by keyboard: its first part is as long as the second was
calibration (a made-up mouse whose rainbow takes 11.07 s and was red 900 s ago, with a made-up clock; the presses are real)
  opens     two clicks from Gear to its running test: Calibration, Start. Before that the page says how many minutes and to look at the mouse
  tap       a letter, Space, Tab, F5, Shift and a click are counted: "6 of 10". The field is brighter than before right after a press. A second press
            within .25 s is not counted and does not flash
  keys      while another window has the keyboard it says "Click here first" and nothing is counted; one click there, and it goes on
  early     Escape after 10 at red and 2 at green stays on the page and says that red is kept; the round is 11.07 within .02 s
  result    started again and pressed to its end, the page says so in words with "11.0", and the item is good
  leave     another page chosen in the middle of a test ends it, and says so there
  eye       Earlier, a little says 50 ms earlier; "They are together now" saves it
  forget    "Forget" makes the item new again, and "Take it back" good
  due       10 days later the button on Gear says that something is due
  numbers   an empty field is refused and said; 13 lux typed at 50 cm are 13 x .5 x .5 = 3.25 candela
  slider    dragged to its right end and kept: 500 ms earlier
  copy      the text has the name and the round, and no id
room      (needs Qt Quick 3D from the Addons of Qt for Python, else it fails. A place in the picture is worked out here from
            the angles of the view, by a camera of 40 degrees, and so is the place in the room under the mouse)
  opens     a room of 4000 x 3500 x 2500 mm with the desk in the middle of its back wall, and nothing is saved by looking
  light     with Ice Blue and no work light the wall behind the desk has no red and is within 10 degrees of the hue of 006CB3, 220 as amounts of light;
            with the lights off nothing in the picture is brighter than 4 of 255
  move      the desk dragged by 700, 500 mm in the picture is there in looks.json, on the grid of 50 mm; near the left wall it
            ends at it, x = -2000 + 800; one Undo each, and without Snap the place is the worked out one within 5 mm
  bring     a chair dragged out of the list stands where it was let go, within 50 mm, as one step; Escape while dragging takes it back
  on        a monitor let go over the desk stands on it, 740 mm up, and moves with it
  wall      a TV dragged onto the left wall hangs there, turned to 270 degrees, 30 mm from it to its middle
  numbers   180 cm typed as the width of a sofa and 50 as the height of its seat are 1800 and 500; "Standard size" brings back
            2000 and 440. 500 typed as the width of the room is 5000
  handles   the handle for the angle dragged to the right of the desk turns it by 90 degrees; the one for the width, by 300 mm in the
            picture, makes a table 300 +- 15 mm wider and leaves its left side where it was
  keys      Right moves by 10 mm, Shift and Right by 100, R turns by 90, Ctrl+D copies, Delete removes, Ctrl+Z brings it back
  wave      a click on the desk starts a wave at the place of the desk that is under it, within 5 mm
  kept      looks.json read again by core/looks.py is the same room without a problem
room_again
  again     opened a second time, after the page of the gear, walls and things are as they were, within 1 of 255 on the average
room_regions (places in the picture are worked out as in room; places and sizes by hand, see there)
  add       a region of 1000 mm each way in the middle of the floor, one step to undo; the room is saved with it
  nodes     with Simulate on and One color, red, in it: red are exactly the nodes in it, x -500, 0, 500, y -250, 250 and z 0, 500, 1000, so 18, and Ice Blue
            the other 414
  clear     no two of its handles in the middle lie closer than 24 pixels, their size, in the view that a new one is seen in
  pull      its corner is drawn within 1.5 pixels of 500, 500, 1000. With Alt, so without the net, within 10 mm: a corner pulled to 900, 800,
            the upper side to 1400, the arrow Z by 300 and the middle by -600, -250 move just that. One step each
  keys      Right 1 mm, with Shift 500; Page Up 1 mm up; Page Down with Shift on the upper side makes it 500 lower
  effect    typed as -700 to -200, -1700 to -900 and 700 to 900: the keys in it, counted from the drawing of the keyboard, and the page says
            so and that the mousepad stays out. One color there: just those keys turn red. From 800 up it holds no light
  draw      a box pulled open near nodes of the net goes from node to node, 1000 high; three clicks and one on the first are a triangle
  front     seen from the front a corner pulled to x -1800 and 1500 up changes the width and the height, not the depth
  alone     Show only, by keyboard: this region is chosen then, and no other one is in the picture; the desk hidden and shown again; the lights go on
  net       9 x 8 x 6 = 432 nodes, those nearest to a light counted by hand; three chosen by click and keys, 500 mm each way, make a region of
            1000 x 500 x 750 above the floor; at 100 mm there are 41 x 36 x 26 = 38376
  preview   nothing but the room and the tabs; a click on the desk starts a wave there within 5 mm; Escape leads back
room_simulate (the button "Simulate" on the Room page, with the room of 4000 x 3500 x 2500 mm: 9 x 8 x 6 nodes 500 mm apart. The one at x, y, z
          is number (z / 500 x 8 + (y + 1750) / 500) x 9 + (x + 2000) / 500)
  example   as long as the room is only the example that a new user sees, one sentence says so
  hand      with a picture of the service whose nodes are given colors made up here, every node that no other one lies beside or before within 20 pixels has
            its own color, within 6 of 255, at the pixel worked out from the camera's angles, and there are at least 50 of them
  lines     all dark but (-2000, 1250, 1000) red and its neighbor (-1500, 1250, 1000) green: on the line between them, at 1/4, 1/2 and 3/4 of the way
            on the straight line in the picture, it is more red, as red as green, and more green
  again     switched on again after the service has stopped, all nodes have their color within 1 s and don't fill up from the desk. Room, Gear, Room with
            it on: nodes and lines are the same as before, within 1 of 255 on the average
  real      with Ice Blue from the service each node is 006CB3 within 1. The service is asked for "room", on the Desk page for "desk", and on the
            Gear page for nothing. With the pointer at (2000, 1750, 0) the page says that place and color, and "No light here"
  leave     with the pointer from there to the bar at the top, it says nothing of a node any more
  button    with its name and whether it is on, reached with Tab and pressed with Space. "Points and waves" and it are never on together
  tabs      the same button with its name and state in all four tabs, pressed with Space
  arrows    in Mesh the first arrow goes to the node in the middle, (0, 250, 1500), the next to (500, 250, 1500), Page Up to (500, 250, 2000), and the page
            says place and color of each
  moves     a ring that grows by 1500 mm in 1.5 s from a click on the desk at (0, -1300, 740) is brightest at (0, -1250, 1000), 265 mm away, and at
            (0, -1250, 1500), 762 mm away, .50 s apart, within .1 s of the service's time, as in simulate. (Without lights off the desk a wave ends at its own size)
  spread    5 s after a rainbow was chosen all 432 nodes have a color in the picture of the service, and at the place of all 432 there is one in the window
program
  opens     `python3 v4lighting.py` shows a window called V4 Lighting; a second one ends at once and leaves one
  alive     a window that had to start the service, and 6 s later cannot read one frame because it is just being written, lets the service
            run: it is asked neither to quit nor started again; with nothing to read for 3 s it does start it
  threads   fewer than 8 threads of Python and its libraries: OpenBLAS once started one for each of the 32 processors, and
            they kept 27 of them busy on the owner's computer
  quit      --quit ends the window and the service within 5 s
  private   the serial numbers of the devices are neither in the window nor in status.log
  removal   --uninstall takes the menu entry and login start away in each case. The password refused: it ends with 1, and says
            what is left, and no line is "Removed." The password accepted, or a desktop without GNOME's settings: "Removed." and 0
adding
  silent    opening "Add lights" and each device on it changes nothing in looks.json, to the byte
  says      a mainboard whose driver was never tried: "Nobody has tried this on a real one yet.", the sentence of the list about it, what it
            shows after it is switched off, and a switch. The lights at the back of the laptop (1038:1146) and a mouse that shares
            its number with others have their reason and no switch. What is not known about "after" is not said
  warn      a family with a made-up "warn" shows it on the page of its device before anything is switched on; the lights at the back of
            the laptop, which can't be, don't. One without it shows nothing, and "danger", which is for developers, is never shown. One that
            may store each color gets "one still picture", the others don't say that. The laptop's keyboard, which was tried on a real one,
            says that, and that soft white stays (steelseries.py: "All soft white"), not its own lighting
  moving    of one that is "unknown" the card says why and where, its page has a switch with the risk beside it, which writes "moving" with this id
            and takes it out again; the page of another light has none
  still     the card of a light that the service calls steady says "One still picture, as it may store each color", and only then
  name      a keyboard that only its firmware makes known: the entry is its number and the name that the driver compares, "feed:0001 Maker Test board"
            here, and not the shorter name on the page. Switching off takes exactly that out, and an entry for another name doesn't switch it on
  left      two lights that the service gave up, a USB one and one of the network, are cards that are not lit, with the service's sentence, and
            are not counted as lit. A card of the network says "Network", over Bluetooth "Bluetooth", at a serial port "Serial port"
  one job   the setup job "qmk-access:feed:0001": its button is on the card of this keyboard and on no other
  try       the switch puts exactly this id into "on" of "untried", and only then. While it is dark there is no question; lit for 2 s
            neither; lit for 4 s "Do you see the colors?" is there
  yes       keeps it on, writes the id to "seen" and does not ask again. It still counts as never tried. "lights" stays as it was, as the service
            starts all lights anew when that changes
  no        takes it out of "on"; the numbers of its outputs stay
  card      on the Gear page the power button of the device that is tried takes it out of "on" too, and "Try it" on a card opens the page only.
            "Switch on" on the card of the laptop's keyboard does the same
  outputs   30 and 24 typed for outputs 1 and 3 of 4 are [30, 0, 24, 0]; 121 with at most 120 changes nothing and says why
  keyboard  without the laptop's switch in looks.json it is off; Tab and Space switch its keys on: {"keyboard": true}
network   (no question leaves this computer: the answers are given here, and each question must fit the function in manage.py that it names)
  silent    opening the page asks nobody; "Search now" asks once, {"do": "search"}
  add       a found WLED shows its hint, and "Set it up" asks for exactly wled, 10.0.0.7, port 80, with "setup" so that a strip is described first. Then it is marked as added
  bridge    a Hue bridge at a typed address: the button on it is mentioned; of its two lights one is chosen, and only its id is sent
  token     a token for Home Assistant is sent once, and is not in the window, status.log or looks.json afterwards; neither shown nor read out while it is typed
  pixels    E1.31 with 120 LEDs in 1 row from universe 7 go out as numbers; "12a" LEDs ask nobody and say why
  warn      the form of a family with a made-up "warn" shows it before anything is asked. "danger" is shown for no family
  trouble   what went wrong is said in the words of the helper, and the button can be used again
  remove    needs two clicks. "Keep it" removes nothing
ports     (a port made for this check, whose name has a serial number in it. The service does not know its folder and never opens it)
  silent    opening the page and choosing the port, what it speaks and its speed changes nothing in looks.json, and no byte comes out of the port
  private   the serial number is not in the window
  wrong     5000 LEDs: at most 4096. 4000 LEDs at 115200 baud take more than .8 s by hand (10 x 12006 / 115200 + .12 = 1.16): refused, nothing saved
  light     "Set it up" writes nothing and opens the questions about the strip. "Add it" there writes exactly the strip that was entered, and the port is no longer offered
  switch    off, on, removed, and undo brings it back
supply    (a strip of the network and one on a serial port, dimmed by the real rule in devices/power.py; no question leaves this computer)
  tells     the card and the line under the bar say "Dimmed: tell which power supply it has", and one click on either opens the page with the questions in view
  wrong     "60 mA" and "1000" for the amperes ask nobody and change nothing, and the window says why
  answers   12 V, 5, 10, the length and "No" go out one after the other, each with all that was said before. The length is that of the strip on the desk too.
            Then the notice is gone, the card has one line with the four, and "Change" brings the questions back
  plug      without the last answer it still asks: "Dimmed: tell whether its current goes through the small plug"
  serial    the same questions write exactly these answers into the entry of the strip in looks.json, with its length, and Undo takes the last one back
  fits      the page at 1100x700 and 1440x900 cuts off no text of the card
adding_sizes
  fits      as in "sizes", with each device open, and the page of the serial ports
network_sizes
  fits      as in "sizes", the network page with and without a form, a list to choose from and added lights
tester_sizes
  fits      as in "sizes", the key test with the longest texts that it can show, stopped, paused, with a color, and with lights that can't be tested,
            and every text ends inside its panel, 30 pixels or more above the lower edge of the window
pad_sizes
  fits      as in "sizes", the page of the mousepad
sizes
  fits      at 1100x700, 1440x900 and 1920x1080 and with every page and tab: no text is cut off that is not a user's
            own, no control lies outside the window or over another one in the bar at the top, and everything that can
            be clicked has a name and is 24 pixels or larger, except single lights, which have the size of the drawing
  whole     between two clicks no control is there without its name (tiles were, for some milliseconds, in 1 of 100 looks)
In all sections: Qt and QML report no problem.
"""
import contextlib
import copy
import faulthandler, itertools, json, os, re, resource, shutil, signal, subprocess, sys, time
from pathlib import Path

import smoke_test as smoke
from smoke_test import check, wait

SECTIONS = ("looks", "apart", "keys", "inside", "alone", "unlit", "desk", "desk_choice", "regions", "layers", "mesh", "resolution", "resolution_room", "simulate", "strip", "start", "way", "way_deep", "calibration", "room", "room_work", "room_again", "room_regions", "room_simulate", "room_simulate_ways", "room_strip", "pieces", "wish", "profiles", "studio", "surprises", "following", "timing", "timing_events", "itself", "settings", "adding", "network", "ports", "supply", "adding_sizes", "network_sizes", "program", "sizes", "desk_sizes", "room_sizes", "scene_sizes", "calibration_sizes", "profile_sizes", "following_sizes", "tester_sizes", "pad_sizes", "timing_sizes")
WIDE = (1100, 700), (1440, 900), (1920, 1080)
MOST = 240 if smoke.FEW else 80  # seconds for one section
ICE, HALF = (0, 0x6C, 0xB3), (0, 0x36, 0x5A)
NOISE = re.compile("dbind|freedesktop")  # about the private bus, which has no desktop services
W, A, S, D, H = (2, 4), (3, 3), (3, 4), (3, 5), (3, 8)


def display(width=1920, height=1080, *more):
    r, w = os.pipe()
    smoke.spawn("Xvfb", "-displayfd", w, "-screen", "0", f"{width}x{height}x24", "-nolisten", "tcp", *more, pass_fds=[w], stderr=subprocess.DEVNULL)
    os.environ.update(DISPLAY=":" + os.read(r, 16).decode().strip(), QT_QPA_PLATFORM="xcb", LIBGL_ALWAYS_SOFTWARE="1", NO_AT_BRIDGE="1",
                      QSG_RENDER_LOOP="basic")  # QTest holds Python's lock, for which a drawing thread with Python's 3D objects would wait for ever
    os.environ.pop("WAYLAND_DISPLAY", None)


class Bytes:
    """What the simulated devices got last."""
    def __init__(self):
        self.folders = smoke.fake_lights()

    def frame(self, name):
        """{(row, column): color} of the last picture. Changed rows come first and then the order to show them,
        so rows without it are of a picture that is still being sent."""
        found, shown = {}, False
        for r in reversed(smoke.reports(self.folders[name])[-80:]):
            shown = shown or r[6:8] == b"\x0f\2"
            if shown and r[6:8] == b"\x0f\3" and r[10] not in found:
                found[r[10]] = r[13:]
        return {(row, c): tuple(data[3 * c:3 * c + 3]) for row, data in found.items() for c in range(23 if name == "keyboard" else 1)
                if name == "pad" or c or row > 5}

    def all(self, name, color):
        return set(self.frame(name).values()) == {color}

    def first(self, act, spin):
        """{(row, column): color} of the lit keys in the first picture with any that `act` brings, however late this looks."""
        found = {}

        def lit():
            rows = {}
            for r in smoke.reports(self.folders["keyboard"]):
                if r[6:8] == b"\x0f\3":
                    rows[r[10]] = r[13:]
                elif r[6:8] == b"\x0f\2" and any(any(data[:69]) for data in rows.values()):
                    found.update({(row, c): data[3 * c:3 * c + 3] for row, data in rows.items() for c in range(23) if any(data[3 * c:3 * c + 3])})
                    return True
        for _ in range(6):  # a ring that was late with its first picture has left its key already: then a new one is sent
            found.clear()
            (self.folders["keyboard"] / "sent").write_bytes(b"")
            act()
            spin(2, lit)
            if len(found) <= 40:
                break
            spin(2)
        return found

    def released(self):
        ends = [smoke.reports(folder)[-1] for folder in self.folders.values()]
        return all(r[6:8] == b"\x0f\2" and r[10] == 3 for r in ends)


class Window:
    """The window in this process, clicked and read by the names of its controls."""
    def __init__(self, size=(1440, 900)):
        sys.path.insert(0, str(smoke.APP))
        from v4.system import qt
        qt.load()
        from PySide6 import QtCore, QtGui, QtTest
        self.core, self.gui, self.test = QtCore, QtGui, QtTest.QTest
        self.problems = []
        QtCore.qInstallMessageHandler(lambda kind, where, text: self.problems.append(text) if not NOISE.search(text) else None)
        from v4.window import app
        from v4.devices import catalog
        catalog.connected = catalog.places = lambda: []  # never what hangs on this computer, and nothing is plugged in there
        QtGui.QAccessible.setActive(True)
        self.app = app.application()
        self.view, self.bridge = app.window()
        self.view.resize(*size)
        self.view.show()
        self.view.requestActivate()  # there is no window manager to do it
        self.spin(1)

    def spin(self, seconds=.25, condition=None):
        """Run the window. With a condition: until it is true, and whether it was."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            start = time.monotonic()
            self.bridge.tick()
            self.app.processEvents()
            if condition and condition():
                return True
            time.sleep(max(0, .025 - (time.monotonic() - start)))
        return False

    def controls(self):
        """[(name, role, rectangle in the window, interface)] of what is visible, as a screen reader gets it."""
        found, corner = [], self.view.mapToGlobal(self.core.QPoint(0, 0))
        waiting = [self.gui.QAccessible.queryAccessibleInterface(self.view)]
        while waiting:
            face = waiting.pop(0)
            for child in map(face.child, range(face.childCount())):
                if child and child.isValid() and not child.state().invisible:
                    found.append((child.text(self.gui.QAccessible.Name), child.role(), child.rect().translated(-corner), child))
                    waiting.append(child)
        return found

    def rect(self, name, last=False):
        found = [rect for text, _, rect, _ in self.controls() if text == name or text.startswith(name + ", ")]
        if not found:
            raise LookupError(f"nothing is called {name!r}: {sorted({text for text, *_ in self.controls() if text})[:80]}")
        return found[-1 if last else 0]

    def click(self, name, across=.5, last=False, seconds=.3, shift=False):
        r, aimed = self.rect(name, last), None
        while r != aimed:  # it may move meanwhile, as when a notice comes in under the top bar. A person sees that and aims again
            aimed, point = r, self.core.QPoint(round(r.x() + across * r.width()), r.center().y())
            self.test.mouseMove(self.view, point)
            self.spin(.05)
            with contextlib.suppress(LookupError):  # only its name changed, as of "Search again" when a search begins by itself: it is pressed where it is
                r = self.rect(name, last)
        self.test.mouseClick(self.view, self.core.Qt.LeftButton, self.core.Qt.ShiftModifier if shift else self.core.Qt.NoModifier, point)
        self.spin(seconds)

    def hanging(self, look):
        """What look() gives while the window gets no pictures from the service, as when that hangs for 2 seconds."""
        read, self.bridge.live.read = self.bridge.live.read, lambda *_: None
        self.bridge.frame = {**self.bridge.frame, "stamp": 0}
        self.spin(.3)
        try:
            return look()
        finally:
            self.bridge.live.read = read

    def drag(self, places, modifier=None):
        """Press at the first place, move over all of them and let go at the last."""
        if modifier:  # mouseMove() says nothing of the keys held down. And these go to parts of a pixel, which are 10 mm at the end of a room
            left, none, kinds = self.core.Qt.LeftButton, self.core.Qt.NoButton, self.core.QEvent
            for kind, at, button, buttons in [(kinds.MouseButtonPress, places[0], left, left), *((kinds.MouseMove, at, none, left) for at in places), (kinds.MouseButtonRelease, places[-1], left, none)]:
                at = self.core.QPointF(*map(float, at))
                self.app.sendEvent(self.view, self.gui.QMouseEvent(kind, at, self.view.mapToGlobal(at), button, buttons, modifier))
                self.spin(.03)
            self.spin(.2)
            return
        points = [self.core.QPoint(round(x), round(y)) for x, y in places]
        self.test.mousePress(self.view, self.core.Qt.LeftButton, self.core.Qt.NoModifier, points[0])
        for point in points:
            self.test.mouseMove(self.view, point)
            self.spin(.03)
        self.test.mouseRelease(self.view, self.core.Qt.LeftButton, self.core.Qt.NoModifier, points[-1])
        self.spin(.2)

    def key(self, name):
        self.test.keyClick(self.view, getattr(self.core.Qt, "Key_" + name))
        self.spin(.05)

    def write(self, field, text):
        self.click(field, .3)
        self.test.keyClick(self.view, self.core.Qt.Key_A, self.core.Qt.ControlModifier)
        for letter in text:
            self.test.keyClick(self.view, letter)
        self.key("Return")
        self.spin(.2)

    def place(self, name):
        """Lay the chosen strip at the place of this card, by keyboard."""
        for control in ("Choose another place", name):
            self.focus(control)
            self.key("Space")
            self.spin(.3)

    def describe(self, length="40"):
        """The least that the setup of a strip asks for: no place yet, cm, 5 V and amperes that nobody knows. Then it is added."""
        self.click("Later"), self.click("Next")
        self.write("Length of the strip in " + self.view.rootContext().contextProperty("K").property("unit"), length)
        for button in "Next", "5 V", "Amperes of the supply: I don't know", "Add it":
            self.click(button)

    def reach(self, name, back=False):
        """Tab to a control, which scrolls its page as far as needed. `back`: with Shift, the other way."""
        for _ in range(200):  # once round a page: the Studio has a stop for each effect
            if any(face.state().focused and (text == name or text.startswith(name + ", ")) for text, _, _, face in self.controls()):
                return True
            self.key("Backtab" if back else "Tab")
        return False

    def focus(self, name):
        """As reach(), but at once: all the way round a page can be a hundred controls."""
        next(face for text, _, _, face in self.controls() if text == name or text.startswith(name + ", ")).object().forceActiveFocus(self.core.Qt.TabFocusReason)
        self.spin(.1)

    def shot(self, name):
        if os.environ.get("V4_SHOTS"):
            self.view.grabWindow().save(f"{os.environ['V4_SHOTS']}/{name}.png")

    def quiet(self):
        import numpy as np
        self.bridge.tick()
        whole, shown = (np.clip(self.bridge.colors, 0, 1) * 255 + .5).astype(np.uint8), self.bridge.drawn
        check("colors", shown is not None and np.array_equal(whole, shown), f"the rows drawn one by one are the whole, {np.count_nonzero(whole.any((1, 2)))} with light")
        check("messages", not self.problems, "; ".join(dict.fromkeys(self.problems))[:600] or "none from Qt")


def hues(w, rect):
    """The hues in degrees of the colored pixels in a part of the window."""
    import numpy as np
    image = w.view.grabWindow().convertToFormat(w.gui.QImage.Format_RGB888)
    data = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())[:, :image.width() * 3].reshape(image.height(), -1, 3)
    scale = image.width() / w.view.width()
    x, y, right, bottom = (round(v * scale) for v in (rect.x(), rect.y(), rect.x() + rect.width(), rect.y() + rect.height()))
    p = data[y:bottom, x:right].reshape(-1, 3).astype(float)
    p = p[(p.max(1) > 60) & (p.max(1) - p.min(1) > .35 * p.max(1))] ** 2.2
    high, spread = p.max(1), p.max(1) - p.min(1)
    r, g, b = p.T
    return np.where(high == r, (g - b) / spread % 6, np.where(high == g, (b - r) / spread + 2, (r - g) / spread + 4)) * 60


def drawn(w, name):
    """Where the picture of the setup shows this device, without the pixels at its very edge: there the case and the light behind it are mixed, and at a hue of 300 to 345 that is another hue."""
    def every(item):
        yield item
        for child in item.childItems():
            yield from every(child)
    stage = next(item for item in every(w.view.contentItem()) if item.metaObject().className().startswith("Stage") and item.isVisible())
    t, s = next(t for t in w.view.rootContext().contextProperty("K").things if t["reported"] == name), stage.property("s")
    x, y = stage.property("x0") + s * (t["x"] - t["across"]), stage.property("y0") + s * (t["y"] - t["down"])
    return stage.mapRectToScene(w.core.QRectF(x, y, 2 * s * t["across"], 2 * s * t["down"])).toRect().adjusted(1, 1, -1, -1)


def texts(item):
    """All that is visible in an item of the window."""
    for child in item.childItems():
        if child.isVisible():
            yield child
            yield from texts(child)


def looks():
    lights = Bytes()
    for folder, name in ((lights.folders["keyboard"], "Razer Razer BlackWidow V4"), (lights.folders["pad"], "Razer Razer Goliathus Extended Chroma")):
        with open(folder / "device/uevent", "a") as file:
            file.write(f"HID_NAME={name}\n")
    for node, number, name in (("hidraw20", "000004D9:0000A31C", "E-Signal USB Gaming Mouse"), ("hidraw21", "00001038:00001146", "SteelSeries ALC"),
                               ("hidraw22", "00001038:0000113A", "SteelSeries KLC")):
        folder = smoke.TMP / "hid" / node / "device"
        folder.mkdir(parents=True)
        (folder / "uevent").write_text(f"HID_ID=0003:{number}\nHID_NAME={name}\nHID_PHYS=usb-b-{node}/input0\n")
    display()
    w = Window()
    known = w.spin(12, lambda: lights.frame("keyboard") and lights.frame("pad") and w.bridge.frame and w.bridge.frame["ready"])
    w.spin(1)
    w.shot("gear")
    w.click("Open Razer BlackWidow V4", seconds=1)
    w.shot("device")
    w.click("All gear")
    check("opens", known, f"{len(lights.frame('keyboard'))} lights of the keyboard, {w.bridge.status['text']}")

    def choose(name):
        w.click("Profile " + w.bridge.current)
        w.shot("profiles")
        w.click(name)
    import numpy as np
    found = {d["id"]: d for d in w.bridge.devicesFound}
    on_usb = all(d["link"] == "USB" for d in found.values()) and len(found) == 5
    dark = {id: d["note"] for id, d in found.items() if not d["lit"]}
    check("links", on_usb and len(dark) == 3 and all(dark.values()) and not any("BlackWidow" in note for note in dark.values()) and w.bridge._link("sp:1") == "Connection not known",
          f"{sorted((d['name'], d['link']) for d in found.values())}, {dark}")
    moving = [hues(w, drawn(w, "Razer BlackWidow V4")) for _ in range(4) if not w.spin(1.1)]

    def far(h, middle):
        """Of 1000 pixels, how many are not this hue."""
        return 1000 * float((np.abs((h - middle + 180) % 360 - 180) > 10).mean())
    spread = [far(h, np.median(h)) for h in moving]
    choose("Ice Blue")
    both = w.spin(3, lambda: lights.all("keyboard", ICE) and lights.all("pad", ICE))
    check("choose", both, f"keyboard {set(lights.frame('keyboard').values())}, pad {lights.frame('pad')}")
    w.spin(1)
    still = np.concatenate([hues(w, drawn(w, name)) for name in ("Razer BlackWidow V4", "Razer Goliathus Extended Chroma")])
    check("hue", len(still) > 20000 and abs(np.median(still) - 220.2) < 2 and max(far(still, 220.2), *spread) < 1,
          f"{len(still)} pixels, median {np.median(still):.1f}, far off {far(still, 220.2):.2f} in 1000, moving {', '.join(f'{s:.2f}' for s in spread)}")
    w.click("Brightness of all lights")
    good = w.spin(3, lambda: lights.all("keyboard", HALF) and lights.all("pad", HALF))
    check("dim", good and w.bridge.brightness == 50, f"{w.bridge.brightness} %, keyboard {set(lights.frame('keyboard').values())}")
    w.click("Brightness of Razer Goliathus Extended Chroma")
    good = w.spin(3, lambda: lights.all("pad", (0, 0x1B, 0x2D)) and lights.all("keyboard", HALF))
    w.click(f"Undo: {w.bridge.undoText}"), w.click(f"Undo: {w.bridge.undoText}")
    undone = w.spin(3, lambda: lights.all("pad", ICE) and lights.all("keyboard", ICE))
    check("one", good and undone, f"pad {lights.frame('pad')}, keyboard {set(lights.frame('keyboard').values())}, undone {undone}")

    syncs = "Razer Goliathus Extended Chroma with the desk"
    w.click(syncs)
    alone = w.bridge.store.data["devices"].get("1532:0c02", {}).get("mode") == "own"
    w.click("Open Razer BlackWidow V4", seconds=1)
    w.click("Color 1")
    w.shot("color")
    w.click("Color as a number")
    for key in ("End", *["Backspace"] * 7):
        w.key(key)
    for letter in "FF0000":
        w.key(letter)
    w.key("Return")
    w.key("Escape")
    red = w.spin(3, lambda: lights.all("keyboard", (255, 0, 0)))
    check("own", alone and red and lights.all("pad", ICE), f"keyboard {set(lights.frame('keyboard').values())}, pad {lights.frame('pad')}")
    w.click("All gear")
    w.click(next(text for text, *_ in w.controls() if text.endswith(", with the others again")))  # after the name of its device
    check("back", w.spin(3, lambda: lights.all("pad", (255, 0, 0))), f"pad {lights.frame('pad')}")

    w.click("Turn the lights off")
    gone = w.spin(3, lights.released)
    w.shot("off")
    w.click("Turn the lights on")
    check("off", gone and w.spin(5, lambda: lights.all("keyboard", (255, 0, 0)) and not lights.released()), f"given back {gone}")
    own = "Razer Goliathus Extended Chroma"

    def called():
        return json.loads((smoke.APP / "looks.json").read_text())["devices"]["1532:0c02"].get("name")
    w.click("Rename " + own, .2)
    w.shot("rename")
    for letter in "Side pad":
        w.test.keyClick(w.view, letter)
    w.key("Return")
    w.spin(.2)
    named = called(), w.rect("Open Side pad").width() > 0, w.rect("Brightness of Side pad").width() > 0
    undone = []
    for key in (w.core.Qt.Key_Z, w.core.Qt.Key_Y):
        w.test.keyClick(w.view, key, w.core.Qt.ControlModifier)
        w.spin(.3)
        undone.append(called())
    w.click("Rename Side pad", .2)
    w.click("Back to " + own)
    back = called(), w.rect("Open " + own).width() > 0
    w.click("Rename " + own, .2)
    w.test.keyClick(w.view, "X")
    w.key("Escape")
    check("name", named == ("Side pad", True, True) and undone == [None, "Side pad"] and back == (None, True) and called() is None and w.rect("Open " + own) and not w.bridge.page, f"{named}, Ctrl+Z and Ctrl+Y {undone}, then {back}")
    from v4.core import scene
    known, left = w.bridge.live_devices, []
    for where in ("Gear", "Desk", "its page"):  # a mouse is unplugged while it is in view
        w.bridge.live_devices = [*known, scene.Device("feed:1", "Test mouse", "mouse", 68, 120, 1, 1, (scene.Led(0, 0, ((34., 85.),)),))]
        w.bridge._scene()
        w.click(where) if where != "its page" else w.bridge.open("feed:1")
        w.spin(.6)
        there = w.bridge.device == "feed:1" or where != "its page"
        w.bridge.live_devices = known
        w.bridge._scene()
        w.spin(.6)
        left.append(there and "feed:1" not in w.bridge.devices and not w.bridge.page)
        w.click("Gear")
    check("unplugged", all(left) and not [p for p in w.problems if "TypeError" in p], f"{left}, {[p for p in w.problems if 'TypeError' in p][:3]}")
    saved = json.loads((smoke.APP / "looks.json").read_text())
    from v4.core import ipc
    w.view.close()
    time.sleep(1)
    running = ipc.single_instance("Controller") is None
    check("kept", running and saved["showing"]["look"] == "Ice Blue" and saved["devices"]["1532:0c02"]["mode"] == "flow", f"service still running: {running}")
    w.quiet()


def apart():
    """A mouse that the service lights, with what it says about itself given here: at its limit, with a profile of its own, switched off.
    That Bluetooth is off is said on every page, with what to do (`bluetooth`). That it is at its limit is on its card and nowhere else (`waits`). The longest of these notices is there in full, over no control of the card,
    1100 and 1440 wide, and the page Desk is silent about it (`whole`). While another
    program runs that could light it too its card says so instead of "One still picture", though it is lit, and no more after that (`other`)."""
    Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    from v4.core import scene
    from v4.devices.backends.msi_mouse import CHOICES
    mouse, read, says = "04d9:a31c", w.bridge.live.read, "At its limit for changes, next at 17:24"
    said = {"on": True, "state": says}

    def feed(*_):
        frame = copy.deepcopy(read())  # the window keeps what it read
        if frame and said["on"]:
            frame["lights"][mouse] = {"name": "Test mouse", "kind": "mouse", "by": "msi_mouse", "state": said["state"], "fps": 2, "map": "", "proof": "", "effect": "", "clock": None, "steady": True, "effects": CHOICES, "beside": said.get("beside", "")}
        return frame
    w.bridge.live.read, w.bridge.rooms.read = feed, lambda *_: None
    w.bridge.live_devices = [*w.bridge.live_devices, scene.Device(mouse, "Test mouse", "mouse", 68, 120, 1, 1, (scene.Led(0, 0, ((34., 85.),)),))]
    w.bridge._scene()
    w.spin(1.5)
    name = w.bridge.name(mouse)

    def words():
        return [text for text, *_ in w.controls()]

    def saved():
        return json.loads((smoke.APP / "looks.json").read_text())
    w.shot("apart-waits")
    check("waits", words().count(says) == 1 and not w.bridge.apart, f"{words().count(says)} on the page, below the bar {w.bridge.apart}")
    said["state"] = "Its changes for today are used up, next at 23:59"
    whole = []
    for width, page in ((1100, "Gear"), (1100, "Desk"), (1440, "Desk"), (1440, "Gear")):
        w.view.resize(width, 900)
        w.click(page, seconds=.6)
        found = w.controls()
        rects = [r for t, _, r, _ in found if t == said["state"]]
        over = [t for t, role, r, face in found if t and face.state().focusable and t != f"Open {name}" and any(r.intersects(rect) and not r.contains(rect) for rect in rects)]
        cut = [item.property("text") for item in texts(w.view.contentItem()) if item.property("truncated") and said["state"] in (item.property("text") or "")]
        whole.append([len(rects), any(rect.x() < 0 or rect.right() > width for rect in rects), over, cut])
        w.shot(f"apart-long-{page}-{width}")
    check("whole", whole == [[page == "Gear", False, [], []] for page in ("Gear", "Desk", "Desk", "Gear")], f"how often, outside, over what, cut off: {whole}")
    from v4.system import setup
    told = []
    for state in (setup.BLUETOOTH_OFF, "Lit"):
        said["state"] = state
        w.spin(.6)
        told.append((w.bridge.status["text"], w.bridge.status["good"], any(w.bridge.status["text"] in text for text in words())))
        w.shot(f"apart-bluetooth-{len(told)}")
    check("bluetooth", told[0][0].endswith("Bluetooth is off on this computer. Switch it on to light Test mouse") and told[0][1:] == (False, True)
          and "Bluetooth" not in told[1][0] and told[1][1], told)
    said["state"] = "Lit"
    w.spin(.6)
    quiet = not [t for t in words() if says in t]
    w.click(f"{name} with the desk")
    w.spin(.4)
    alone = saved()["devices"][mouse]["mode"], f"{name} has a profile of its own" in words(), "Profile of its own" in words()
    w.shot("apart-own")
    w.click(next(text for text, *_ in w.controls() if text.endswith(", with the others again")))  # after the name of its device
    back = saved()["devices"][mouse]["mode"], [t for t in words() if "of its own" in t]
    check("own", quiet and alone == ("own", True, True) and back == ("flow", []), f"{alone}, after one click {back}")
    said["beside"], other = "OpenRGB is running, and two programs must not light one device. Close OpenRGB", []
    for text in (said["beside"], ""):  # it stays lit, so this is not its state
        said["beside"] = text
        w.spin(.8)
        other.append([[t for t in words() if key in t] for key in ("OpenRGB is running", "One still picture")])
        w.shot("apart-other" if text else "apart-no-other")
    many = [[len(t) for t in one] for one in other]  # the service looks for real programs, so its own two lights may say it all the time
    check("other", many[0][0] == many[1][0] + 1 and [one[1] for one in many] == [0, 1] and w.bridge._lit()[mouse]["state"] == "Lit", other)
    # Its own effect, as "lights" in looks.json: a name of the driver, speed 0 to 4 shown as 1 to 5, and only the numbers that this effect has
    w.click(f"Open {name}", seconds=.6)
    options = [saved().get("lights", {}).get("msi_mouse")]

    def sliders():
        return [t for t in words() if t.endswith("of the own effect")]
    w.click("Built-in effect")
    options.append(saved()["lights"]["msi_mouse"])
    only = sliders()
    w.click("Built-in effect: Ripple")
    w.click("Wave", last=True)  # in the open list, not the tile of the effect for a profile
    w.click("Speed of the own effect", .99)
    w.click("Brightness of the own effect", .01)
    options.append(saved()["lights"]["msi_mouse"])
    w.shot("apart-effect")
    waits = [r.bottom() < w.view.height() and r.height() > 30 for t, _, r, _ in w.controls() if "some seconds" in t]
    w.click(f"Undo: {w.bridge.undoText}")
    options.append(saved()["lights"]["msi_mouse"])
    w.click("Follows the profile")
    options.append(saved()["lights"]["msi_mouse"])
    check("effect", options == [None, {"effect": "ripple"}, {"effect": "wave", "speed": 4, "brightness": 0}, {"effect": "wave", "speed": 4}, {}]
          and only == ["Brightness of the own effect"] and waits == [True], f"{options}, sliders of Ripple {only}, the reason for the wait can be read whole {waits}")
    w.click("All gear")
    from v4.devices import catalog, detect
    w.bridge.found = [*w.bridge.found, detect.Found(mouse, "test", "Test mouse", "Mouse", "USB")]  # it stays connected
    w.click(f"Switch {name} off, back to its own lighting")
    said["on"], w.bridge.live_devices = False, w.bridge.live_devices[:-1]  # as the service does then
    w.bridge._scene()
    w.spin(.6)
    off = saved()["lights"]["msi_mouse"], [f["note"] for f in w.bridge.devicesFound if f["id"] == mouse]
    w.shot("apart-off")
    w.bridge.known = [catalog.Connected(mouse, "1-1", name, "MSI", "mouse", catalog.OWN_DRIVER, (catalog.OWN_DRIVER,), "", "holtek-mouse")]
    w.reach("Switch on")  # shows first what can go wrong
    w.key("Space")
    w.reach(f"Light {name}")
    w.key("Space")
    check("switch", off[0] == {"on": False} and off[1] and "switched it off" in off[1][0] and saved()["lights"]["msi_mouse"] == {"on": True}, f"{off}, then {saved()['lights']}")
    w.quiet()


def connected():
    """What the lists say about four devices, two of them made up. What newer lists add is given by hand."""
    from types import SimpleNamespace as Made
    from v4.devices import catalog
    own, never = (catalog.OWN_DRIVER,), "never tried on a real one"
    def made(id, name, kind, ways, family, note, **more):
        return Made(id=id, port="1-1", name=name, maker="", kind=kind, way=ways[0] if ways else catalog.NO_WAY, ways=ways, note=note, family=family, **more)
    return [made("0b05:18f3", "Test mainboard", "mainboard", own, "asus-aura", never, tried=False, after="own", outputs=(4, 120),
                 about="It forgets its colors when the computer is switched off."),
            made("1b1c:0001", "Test pad", "mousepad", own, "corsair_mm700", never, tried=False),
            made("feed:0001", "Test board", "keyboard", own, "via", never, tried=False),
            made("1038:1146", "SteelSeries ALC", "strip", own, "steelseries-laptop", never, tried=False),
            made("1038:113a", "SteelSeries KLC", "keyboard", own, "steelseries-laptop", "", tried=True),
            made("258a:1007", "Test mouse", "mouse", (), "", "", blocked=True, about="Many mice have this number, and a wrong message has broken some.")]


def unlit():
    lights, id = Bytes(), "1532:001f"
    folder, place = smoke.TMP / "hid/hidraw11", "usb-0000:00:14.0-9/input0"
    (folder / "device").mkdir(parents=True)
    (folder / "device/uevent").write_text(f"HID_ID=0003:00001532:0000001F\nHID_NAME=Razer Naga Epic\nHID_PHYS={place}\n")
    (folder / "identity").write_text(f"1532 001f {place}")
    (folder / "device/report_descriptor").write_bytes(bytes.fromhex("05010902a1010901a100050919012905150025017501950581029501750381010501093009311581257f750895028106093895018106c0c0"))
    (folder / "device/driver").symlink_to("/sys/bus/hid/drivers/hid-generic")
    (folder / "node").touch(), (folder / "sent").touch()
    for name, data in {"0401": "1e1e", "0005": "01", "0703": "012c", "0701": "26", "0700": "0080", "0704": "0001"}.items():
        (folder / f"has-{name}").write_bytes(bytes.fromhex(data).ljust(80, b"\0"))
    display()
    w = Window()
    from v4.devices import catalog
    w.spin(8, lambda: lights.frame("keyboard"))
    w.bridge.known = [catalog.describe(id, port="1-1")]
    w.bridge.gear.emit()
    w.bridge.changed.emit()
    w.spin(1)

    def sent(writes=True):
        """What was asked or written about anything but the version, as (class, command, arguments)."""
        return [(r[6], r[7], r[8:]) for r in smoke.reports(folder) if r[6:8] != b"\0\x81" and (r[7] < 0x80) == writes]

    def words():
        return [text for text, *_ in w.controls() if text] + [str(i.property("text")) for i in texts(w.view.contentItem()) if i.property("visible")]

    def heard(text):
        return any(text in one for one in words())
    wrong = []

    def look(where):
        w.view.resize(*WIDE[0])  # the smallest window, where text is cut off first; one size, as the section has MOST seconds
        w.spin(.4)
        w.shot(f"unlit-{where}")
        wrong.extend(f"{where}: {item.property('text')!r}" for item in texts(w.view.contentItem()) if item.property("truncated"))
        w.view.resize(1440, 900)
        w.spin(.4)
    untouched = not smoke.reports(folder)
    w.click("Try it", seconds=.6)
    offered = heard("Who can reach it") and heard("It sets no lights of it") and not heard("Who can light it")
    look("asks")
    check("off", untouched and offered and not smoke.reports(folder), f"nothing sent before {untouched}, the page says it {offered}")

    w.click("Try Razer Naga Epic", seconds=.6)
    found = w.spin(12, lambda: w.bridge._kept(id))
    w.spin(4.5)  # longer than it takes until a lit one is asked about, adding.WAIT
    asked = heard("Do you see the colors?")
    w.click("Open its page", seconds=.6)
    shown = ["Resolution: 794 DPI", "Reports: 1000 a second", "Sleeps after: 5 minutes", "Battery low at: 15 %", "Battery 50 %, charging", "settings only"]
    w.spin(8, lambda: all(heard(text) for text in shown))
    missing = [text for text in shown if not heard(text)]
    check("page", found and not asked and not missing and not sent() and id not in w.bridge.devices and w.bridge.page.get("unlit") is True,
          f"found {bool(found)}, asked about colors {asked}, not shown {missing}, writes {sent()}")

    look("page")
    w.reach("Allow changes")
    w.key("Space")
    w.spin(.5)
    w.reach("Resolution in DPI")
    w.write("Resolution in DPI", "1650")
    there = w.spin(4, lambda: next(i for i in w.bridge.children() if type(i).__name__ == "Inside").now["dpi"] == "1641")
    w.spin(1.6)
    came = [(kind, command, data[:2].hex()) for kind, command, data in sent()]
    w.bridge.say("")
    w.write("Resolution in DPI", "100")
    said = w.bridge.message
    w.spin(1.6)
    check("change", came == [(4, 1, "3e3e")] and there and "from 106 to 5600" in said and len(sent()) == 1, f"{came}, shown 1641 {there}, said {said!r}")

    w.bridge.say("")  # the refusal above stays in the bar of every page until then
    w.click("Back to Add lights", seconds=.6)
    w.click("All gear", seconds=.6)
    look("gear")
    card = heard("Settings only") and heard("Open") and not heard("Not lit")
    lit = sum(light["state"] == "Lit" and not light.get("unlit") for light in w.bridge.frame["lights"].values())
    counted = w.bridge.status["text"]
    check("card", card and lit and counted == f"{lit} devices lit", f"the card {card}, {counted!r} for {lit} lit and the mouse")

    w.click("Open", seconds=.6)
    again = w.bridge.page.get("unlit") is True
    shutil.rmtree(folder)
    gone = w.spin(10, lambda: not w.bridge.page and id not in w.bridge._lit())
    w.spin(.6)
    check("gone", again and gone and not heard("Kept in the device"), f"opened again {again}, closed when unplugged {gone}")
    check("fits", not wrong, f"cut off: {wrong}")
    w.quiet()


def adding():
    Bytes()
    display()
    w = Window()
    from v4.devices import catalog
    from types import SimpleNamespace as Made
    from v4.devices import base
    w.spin(8, lambda: w.bridge.frame and w.bridge.frame["ready"] and not w.bridge.searching)
    more, gone, unknown, steady, board, read, lit, path = {}, {}, [], "1532:0c02", "0b05:18f3", w.bridge.live.read, [], smoke.APP / "looks.json"
    made_up = "Its own light keys save what is shown. Don't press them while this app lights it."
    for family in ("asus-aura", "steelseries-laptop"):
        catalog.families()[family]["warn"] = made_up
    w.bridge.known = connected()
    w.bridge.setBrightness(90, "")  # the first step makes the file

    def feed(*_):
        frame = copy.deepcopy(read())
        if frame:
            frame["why"] = {"258a:1007": "Nothing is ever sent to it."}
            frame.update(more)
            frame["lights"].update(gone)
            for id, light in frame["lights"].items():
                light["steady"] = id == steady
            if unknown:
                light = Made(keeps="unknown", still=None, one_color=False)
                base.Light.careful(light)  # the sentence comes from there
                frame["lights"][steady].update(keeps=light.keeps, because=light.because)
            for id in lit:
                frame["lights"][id] = {"name": "Test mainboard", "kind": "other", "by": "hid", "state": "Lit", "fps": 20, "map": "", "proof": "", "effect": "", "clock": None}
        return frame
    w.bridge.live.read = feed
    w.spin(.6)

    def words():
        return [text for text, *_ in w.controls()]

    def options():
        return json.loads(path.read_text()).get("lights", {})

    def heard(text):
        return any(text in one for one in words())
    before = path.read_bytes()
    w.click("Try it")  # the first card with one
    own_page = heard("Try Test mainboard") or heard("Try Test pad") or heard("Try Test board")
    said = {}
    for name in ("Test mainboard", "Test pad", "Test board", "SteelSeries ALC", "SteelSeries KLC", "Test mouse"):
        w.click(name)
        w.shot("adding-" + name.replace(" ", "-"))
        said[name] = words()
    w.spin(1)
    check("silent", own_page and path.read_bytes() == before, f"{len(before)} bytes; the card opened the page: {own_page}")
    never, after = "Nobody has tried this on a real one yet.", "Switched off again, V4 Lighting gives it its own lighting back."
    def has(name, text):
        return any(text in one for one in said[name])
    switches = [name for name in said if has(name, "Try " + name) or has(name, "Light " + name)]
    good = [has("Test mainboard", after), has("Test mainboard", "It forgets its colors"), not has("Test pad", "Switched off again"),
            has("SteelSeries ALC", "so it stays off"), has("Test mouse", "Nothing is ever sent to it."), has("Test mouse", "Many mice have this number"),
            any(never in (i.property("text") or "") for i in texts(w.view.contentItem())) is False]
    check("says", all(good) and switches == ["Test mainboard", "Test pad", "Test board", "SteelSeries KLC"], f"{good}, switches {switches}")
    stands = [name for name in said if has(name, made_up)]
    dangers = [name for name in said for family in catalog.families().values() if family["danger"] and has(name, family["danger"])]
    laptop = has("SteelSeries KLC", "tried on a real one"), has("SteelSeries KLC", "soft white until the computer starts again"), has("SteelSeries KLC", "own lighting back")
    check("warn", stands == ["Test mainboard", "SteelSeries KLC"] and not dangers and [name for name in said if has(name, "one still picture")] == ["Test board"]
          and laptop == (True, True, False), f"{stands}, danger {dangers}, {laptop}")

    w.click("Test mainboard")
    shown = any(never == i.property("text") for i in texts(w.view.contentItem()))
    w.click("Try Test mainboard")
    question, first = "Do you see the colors?", options()
    w.spin(1)
    dark = heard(question)
    lit.append(board)
    w.spin(2)
    early = heard(question)
    late = w.spin(4, lambda: heard(question))
    w.shot("adding-asks")
    check("try", shown and first == {"untried": {"on": [board]}} and not dark and not early and late, f"{first}, asked while dark {dark}, after 2 s {early}, later {late}")

    w.write("Output 1 in lights", "30")
    w.write("Output 3 in lights", "24")
    typed = options()["hid"]["outputs"]
    w.write("Output 2 in lights", "121")
    check("outputs", typed == {board: [30, 0, 24, 0]} and options()["hid"]["outputs"] == typed and "120" in w.bridge.message, f"{typed}, {w.bridge.message!r}")

    kept = options()
    w.click("Yes")
    w.spin(5)
    seen = json.loads(path.read_text()).get("seen")
    check("yes", kept == options() == {"untried": {"on": [board]}, "hid": {"outputs": typed}} and seen == [board] and not heard(question) and any(never == i.property("text") for i in texts(w.view.contentItem())), f"{kept}, seen {seen}")
    w.click("Try Test mainboard")
    w.click("Try Test mainboard")
    w.spin(6, lambda: heard(question))
    again = heard(question)
    w.click("No")
    check("no", again and options() == {"untried": {"on": []}, "hid": {"outputs": typed}} and json.loads(path.read_text())["seen"] == [], f"asked again {again}, {options()}")

    del lit[:]
    w.spin(.5)  # the reason why it is dark comes in above the switch
    w.click("Try Test mainboard")
    w.click("All gear")
    w.spin(.5)
    w.shot("adding-card")
    on = options()["untried"]["on"]
    off = next(t for t in words() if t.startswith("Switch Test mainboard off")) if heard("Switch Test mainboard off") else ""
    if off:
        w.click(off)
    check("card", on == [board] and off == "Switch Test mainboard off, back to its own lighting" and options()["untried"]["on"] == [], f"{on}, {off!r}, {options()}")

    calm = "One still picture, as it may store each color"
    lights = [d["id"] for d in w.bridge.devicesFound if d["lit"]]
    check("still", steady in lights and len(lights) > 1 and words().count(calm) == 1, f"{lights}, said {words().count(calm)} times")

    unknown.append(1)
    w.spin(.3)
    w.bridge.gear.emit()  # it is so from the start, in truth
    w.spin(.5)
    told = [text for text in words() if text.startswith("One still picture")]
    w.bridge.open(steady)
    w.spin(.5)
    risk, name = "Nobody knows whether this light stores each color. If it does, moving pictures wear out its memory for good.", w.bridge.name(steady)
    w.click("Choose what it gets")
    w.shot("moving")
    first = risk in words()
    w.click("Moving pictures on " + name)
    on = options().get("moving")
    w.click("Moving pictures on " + name)
    w.bridge.open(lights[0] if lights[0] != steady else lights[1])
    w.spin(.5)
    check("moving", told == ["One still picture, as nobody knows whether it stores each color. Its page can change that"] and first and on == {"on": [steady]}
          and options()["moving"] == {"on": []} and risk not in words(), f"{told}, {first}, {on}, {options().get('moving')}")
    w.bridge.open("")
    unknown.clear()

    from families import via
    folder, keyboard, name = smoke.TMP / "hid/hidraw40/device", "feed:0001", "feed:0001 Maker Test board"
    folder.mkdir(parents=True)
    (folder / "uevent").write_text("HID_ID=0003:0000FEED:00000001\nHID_NAME=Maker Test board\nHID_PHYS=usb-test/input1\nHID_UNIQ=\n")
    (folder / "report_descriptor").write_bytes(via.DESCRIPTOR)
    w.bridge.agreed = {one.id: catalog.agreed(one) for one in w.bridge.known if catalog.untried(one)}
    w.bridge._edit("Another one", lambda data: data["lights"]["untried"].update(on=[f"{keyboard} Other board"]))
    w.click("Add lights")
    w.click("Test board")
    other = w.bridge.trying(keyboard)
    w.click("Try Test board")
    named, trying = options()["untried"]["on"], w.bridge.trying(keyboard)
    more["fix"] = f"qmk-access:{keyboard}"
    w.spin(.6)
    w.click("All gear")
    asking = [d["name"] for d in w.bridge.devicesFound if d["fix"]], len([t for t in words() if t == w.bridge.status["action"]])
    w.shot("adding-one-job")
    check("one job", asking == (["Test board"], 2), f"{asking}")  # the second is the line at the top of the page
    more.update(fix="keys", why={keyboard: "Test board: V4 Lighting needs permission to control the lights"})
    w.spin(.6)
    fixes = [(d["name"], d["fix"]) for d in w.bridge.devicesFound if d["fix"]]
    check("beside the keys", fixes == [("Test board", "keys")] and w.bridge._why_not(keyboard) == "Needs your permission once.", f"{fixes}, {w.bridge._why_not(keyboard)}")
    more.clear()
    w.bridge.switchOn(keyboard, False)
    check("name", w.bridge.agreed[board] == board and not other and named == [f"{keyboard} Other board", name] and trying and options()["untried"]["on"] == named[:1], f"{named}, for another name {other}")
    said_ = "Left alone: it failed 3 times. Switch the lights off and on to try again"
    w.bridge._edit("Try it again", lambda data: data["lights"]["untried"].update(on=[board]))
    w.spin(.6)
    count = w.bridge.status["text"]
    for id, title, kind in ((board, "Test mainboard", "other"), ("govee:0a1b", "Shelf light", "strip")):
        gone[id] = {"name": title, "kind": kind, "by": "hid", "state": said_, "fps": 20, "map": "", "proof": "", "effect": "", "clock": None, "steady": True, "effects": {}, "stopped": True}
    w.spin(.6)
    cards = {d["name"]: (d["lit"], d["note"]) for d in w.bridge.devicesFound if d["id"] in gone}
    links = [w.bridge._link(id) for id in ("govee:0a1b", "elk:0a1b", "serial:0a1b", "1532:0287")]
    w.shot("adding-left")
    check("left", cards == {"Test mainboard": (False, said_), "Shelf light": (False, said_)} and w.bridge.status["text"] == count and words().count("Switch on") == 1
          and sum(said_ == (i.property("text") or "") for i in texts(w.view.contentItem())) == 2 and not w.bridge.apart  # its card says it, not every page
          and links == ["Network", "Bluetooth", "Serial port", "Connection not known"], f"{links}, {cards}, {count}, then {w.bridge.status['text']}")
    gone.clear()
    w.bridge.switchOn(board, False)
    w.spin(.6)

    w.click("Add lights")
    w.click("Test mainboard")
    w.click("All gear")
    w.reach("Switch on")
    w.key("Space")
    w.spin(.5)
    usual = options().get("steelseries")
    w.reach("Light SteelSeries KLC")
    w.key("Space")
    check("keyboard", usual is None and options().get("steelseries") == {"keyboard": True}, f"{usual}, then {options().get('steelseries')}")
    w.quiet()


HOUSE = {"found": [{"family": "wled", "kind": "WLED", "name": "Shelf", "address": "10.0.0.7", "port": 80, "added": False},
                   {"family": "banlanx", "kind": "BanlanX SP548E", "name": "SP548E", "address": "strip-1", "port": 0, "added": False},
                   {"family": "wled", "kind": "WLED", "name": "Old one", "address": "10.0.0.8", "port": 80, "added": True}]}


def house(w):
    """Answers in the place of the helper. The families are the real ones."""
    import inspect
    from v4.devices.network import manage
    asked, real, wrong = [], manage.lights(), []
    added = []

    def talk(question, answer):
        do, rest = question["do"], {key: value for key, value in question.items() if key != "do"}
        try:
            inspect.signature(getattr(manage, do)).bind(**rest)
        except TypeError as error:
            wrong.append(f"{question}: {error}")
        if do != "lights":
            asked.append(question)
        if rest.get("address") == "10.0.0.99":
            answer["error"] = "It cannot be reached at this address"
            return
        if do == "remove":
            added[:] = [one for one in added if one["id"] != rest["id"]]
        if do == "add" and rest["family"] in ("hue", "homeassistant"):
            answer["choose"] = [{"id": f"{rest['family']}:{n}", "name": name, "added": False} for n, name in ((1, "Ceiling"), (2, "Lamp"))]
        elif do == "add":
            added.append({"id": rest["family"] + ":1", "family": rest["family"], "name": "Shelf", "own": None, "count": 60, "length": 1000})
            answer["added"] = added[-1]["id"]
        elif do == "choose":
            added.extend({"id": id, "family": rest["family"], "name": "Lamp", "own": None, "count": 1, "length": 0} for id in rest["ids"])
            answer["added"] = rest["ids"]
        answer.update({**real, "lights": list(added)}, **(HOUSE if do == "search" else {}))
    w.bridge.lamps._talk = talk
    w.bridge.lamps.ask(do="lights")
    w.spin(1)
    return asked, wrong


def network():
    Bytes()
    display()
    w = Window()
    from v4.devices import catalog
    w.spin(8, lambda: w.bridge.frame and w.bridge.frame["ready"] and not w.bridge.searching)
    asked, wrong = house(w)

    def heard(text):
        return any(text in one for one, *_ in w.controls()) or any(text in (i.property("text") or "") for i in texts(w.view.contentItem()))

    def last(button, seconds=1):
        w.click(button)
        w.spin(seconds)
        return asked[-1] if asked else None
    w.click("Add lights")
    w.click("Network and Bluetooth", seconds=1)
    before = list(asked)
    last("Search now")
    check("silent", before == [] and asked == [{"do": "search"}] and heard("Shelf") and heard("Old one"), f"{before}, then {asked}")
    w.shot("network-found")

    w.click("Add Shelf")
    w.shot("network-form")
    hint = heard("WLED lights need no pairing")
    sent = last("Set it up")
    w.shot("network-added")
    rows = [text for text, *_ in w.controls() if text.startswith("Add ")]
    check("add", hint and sent == {"do": "add", "setup": True, "family": "wled", "address": "10.0.0.7", "port": 80} and "Add Shelf" not in rows and "Add SP548E" in rows, f"{sent}, still to add {rows}")

    def kind(name):
        w.click(name)
    kind("Philips Hue bridge")
    button = heard("Press the round button")
    w.write("Address", "10.0.0.9")
    first = last("I have pressed the button")
    w.shot("network-offers")
    w.click("Add Lamp")
    second = last("Add the chosen ones")
    check("bridge", button and first == {"do": "add", "setup": True, "family": "hue", "address": "10.0.0.9"} and second == {"do": "choose", "family": "hue", "address": "10.0.0.9", "ids": ["hue:2"]}, f"{first}, {second}")

    kind("Home Assistant")
    secret = "eyJhbGciOiJIUzI1NiJ9.TESTTOKEN"
    w.write("Address", "10.0.0.10")
    w.write("Token", secret)
    field = next(i for i in texts(w.view.contentItem()) if i.property("text") == secret and i.property("displayText") is not None)  # what is typed is there, but neither shown nor read out
    told = [face.text(w.gui.QAccessible.Value) for text, _, _, face in w.controls() if text == "Token"]
    dots = len(told) == 1 and secret not in told[0] and secret not in field.property("displayText")
    sent = last("Show its lights")
    left = heard(secret) or any(secret in (smoke.APP / name).read_text() for name in ("status.log", "looks.json") if (smoke.APP / name).exists())
    again = [q for q in asked if secret in json.dumps(q)]
    check("token", dots and sent.get("token") == secret and len(again) == 1 and not left, f"read out as {told}, sent {len(again)} time, left over {left}")
    w.click("Cancel")

    kind("Pixel controller")
    w.write("Address", "10.0.0.11")
    w.click("E1.31")
    w.write("LEDs", "12a")
    count = len(asked)
    last("Set it up")
    refused = len(asked) == count and "whole numbers" in w.bridge.message
    w.write("LEDs", "120")
    w.write("First universe", "7")
    sent = last("Set it up")
    check("pixels", refused and sent == {"do": "add", "setup": True, "family": "pixels", "address": "10.0.0.11", "mode": "sacn", "count": 120, "rows": 1, "universe": 7, "zigzag": False}, f"refused {refused}, {sent}")

    page, count, made_up, found = w.view.rootContext().contextProperty("A"), len(asked), "Its own app is logged out while this one lights it.", {}
    catalog.families()["twinkly"]["warn"] = made_up
    for id in sorted(w.bridge.lamps.families.keys() & catalog.families().keys()):
        page.fill(id, "", 0)
        w.spin(.3)
        danger = catalog.families()[id]["danger"]
        found[id] = heard(made_up), bool(danger) and heard(danger)
    page.fillNothing()
    w.spin(.3)
    check("warn", len(found) > 1 and all(said == (id == "twinkly", False) for id, said in found.items()) and len(asked) == count, f"{found}")

    kind("WLED")
    w.write("Address", "10.0.0.99")
    last("Set it up")
    said = w.bridge.message
    w.write("Address", "10.0.0.12")
    sent = last("Set it up")
    check("trouble", said == "It cannot be reached at this address" and sent["address"] == "10.0.0.12", f"{said!r}, then {sent}")

    count = len(asked)
    w.click("Remove Lamp")
    w.click("Keep it")
    kept = len(asked) == count
    w.click("Remove Lamp")
    sent = last("Remove it")
    check("remove", kept and sent == {"do": "remove", "id": "hue:2"} and not heard("Lamp"), f"kept {kept}, {sent}")
    check("fitting", not wrong, "; ".join(wrong) or f"{len(asked)} questions, each fits its function")
    w.quiet()


def port_here(serial="SECRET0042"):
    """The far end of a port that stands beside the real ones under a name as udev gives them."""
    from v4.devices.backends import serial as driver
    far, near = os.openpty()
    driver.PORTS, driver.PLACES, driver.TTYS = (smoke.TMP / name for name in ("by-id", "by-path", "tty"))
    name = Path(os.ttyname(near)).name
    plug = smoke.TMP / "usb/1-2"  # what Linux tells about a device in a USB socket
    for folder in (driver.PORTS, driver.PLACES, driver.TTYS / name, plug / "1-2:1.0" / name):
        folder.mkdir(parents=True)
    for file, text in {"busnum": "1", "devnum": "7", "serial": serial}.items():
        (plug / file).write_text(text + "\n")
    (driver.TTYS / name / "device").symlink_to(plug / "1-2:1.0" / name)
    (driver.PORTS / f"usb-Maker_Strip_{serial}-if00-port0").symlink_to(os.ttyname(near))
    return far, next(iter(driver.ports())), name


def ports():
    import select
    Bytes()
    display()
    w = Window()
    w.spin(8, lambda: w.bridge.frame and w.bridge.frame["ready"] and not w.bridge.searching)
    far, id, name = port_here()
    path = smoke.APP / "looks.json"
    w.bridge.setBrightness(90, "")
    before = path.read_bytes()

    def strips():
        return json.loads(path.read_text()).get("lights", {}).get("serial", {}).get("strips")
    w.click("Add lights")
    w.click("Strip on a serial port")
    w.click("Port: Choose the port")
    w.click(name)
    w.click("AWA")
    w.click("Adalight")
    w.click("Speed in baud: 115200")
    w.click("230400")
    w.shot("ports")
    w.spin(1)
    check("silent", path.read_bytes() == before and not select.select([far], [], [], 0)[0], "nothing saved, nothing sent")
    shown = [text for text, *_ in w.controls()] + [i.property("text") or "" for i in texts(w.view.contentItem())]
    check("private", not any("SECRET0042" in text for text in shown) and any("printer" in text for text in shown), f"{len(shown)} texts, the port is called {name!r}")
    said = []
    w.click("Speed in baud: 230400")
    w.click("115200")
    for count in ("5000", "4000"):
        w.write("LEDs", count)
        w.click("Set it up")
        said.append(w.bridge.message)
    check("wrong", said == ["Enter 1 to 4096 lights", "4000 lights are too many for 115200 baud"] and path.read_bytes() == before, f"{said}")
    w.write("LEDs", "24")
    w.write("Name", "Behind the screen")
    w.click("Set it up")
    waits = path.read_bytes() == before
    w.describe()
    strip = {"on": True, "port": id, "protocol": "adalight", "speed": 115200, "count": 24, "name": "Behind the screen", "id": id, "numbered": True, "length": {"cm": 400, "mm": 40}.get(w.view.rootContext().contextProperty("K").property("unit")), "volts": 5, "guess": ["amps"]}
    offered = "Port: Choose the port" in [text for text, *_ in w.controls()]
    w.shot("ports-lit")
    check("light", waits and strips() == [strip] and not offered, f"{strips()}")
    w.click("Light Behind the screen")
    off = strips()[0]["on"]
    w.click("Light Behind the screen")
    on = strips()[0]["on"]
    w.click("Remove Behind the screen")
    gone = strips()
    w.click(f"Undo: {w.bridge.undoText}")
    check("switch", (off, on, gone, strips()) == (False, True, [], [strip]), f"{off}, {on}, {gone}, {strips()}")
    check("untouched", not select.select([far], [], [], 0)[0], "still no byte came out of the port")
    w.quiet()


def supply():
    import inspect
    Bytes()
    display()
    w = Window()
    from v4.core import scene
    from v4.devices import power
    from v4.devices.network import manage
    asked, path, read = [], smoke.APP / "looks.json", w.bridge.live.read
    net_, line = "banlanx:0a1b", "serial:0a1b2c3d4e5f"
    real = manage.lights()
    lamp = {"id": net_, "family": "banlanx", "name": "Shelf", "kind": "strip", "own": None, "count": 1, "length": 5000, "spacing": None, "measured": False, "supply": {}}

    def talk(question, answer):
        rest = {key: value for key, value in question.items() if key != "do"}
        inspect.signature(getattr(manage, question["do"])).bind(**rest)
        if question["do"] != "lights":
            asked.append(question)
        if question["do"] == "feed":
            lamp["supply"] = {key: value for key, value in rest.items() if key != "id" and value is not None}
        elif question["do"] == "adjust":
            lamp.update(length=rest["length"], measured=True)
        answer.update({**real, "lights": [dict(lamp)]})
    w.bridge.lamps._talk = talk
    w.bridge.lamps.ask(do="lights")
    w.bridge.setBrightness(90, "")
    strip = {"on": True, "port": "serial:000000000000", "protocol": "adalight", "speed": 921600, "count": 60, "name": "Screen", "id": line, "numbered": True}
    w.bridge._edit("A strip", lambda data: data.setdefault("lights", {}).setdefault("serial", {}).update(strips=[dict(strip)]))

    def entry():
        return json.loads(path.read_text())["lights"]["serial"]["strips"][0]

    def feed(*_):
        frame = copy.deepcopy(read())
        if frame:
            for id, name, said, count, usual in ((net_, "Shelf", {**lamp["supply"], **({"length": lamp["length"]} if lamp["measured"] else {})}, 87, power.STRIP), (line, "Screen", entry(), 60, power.USB)):
                its = power.Supply(said, count, usual)
                its.dim(b"\xff" * 3 * count)
                frame["lights"][id] = {"name": name, "kind": "strip", "by": "", "state": "Lit", "fps": 20, "map": "", "proof": "", "effect": "", "clock": None, "steady": False, "effects": {}, "power": its.says()}
        return frame
    w.bridge.live.read, w.bridge.rooms.read = feed, lambda *_: None
    w.bridge.live_devices = [*w.bridge.live_devices, *(scene.Device(id, name, "strip", long, 10, 1, 60, tuple(scene.Led(0, i, ((long * (i + .5) / 60, 5.),)) for i in range(60))) for id, name, long in ((net_, "Shelf", 5000), (line, "Screen", 1020)))]
    w.bridge._scene()
    w.spin(10, lambda: len(w.bridge.apart) == 2)
    w.spin(.5)

    def words():
        return [text for text, *_ in w.controls()]
    ask = "Dimmed: tell which power supply it has"
    said = words().count(ask), [text for text in words() if text.endswith("devices wait")], [d["text"] for d in w.bridge.apart]
    w.shot("supply-cards")
    w.click("Open Shelf", seconds=.6)
    w.click("Open its power supply")
    questions = [text for text in ("5 V", "12 V", "24 V", "Amperes of the supply in A", "What the strip takes in W per metre", "Yes", "No", "I don't know") if text in words()]
    w.shot("supply-asks")
    unit = w.view.rootContext().contextProperty("K").property("unit")

    for text in ("60 mA", "1000"):
        w.write("Amperes of the supply in A", text)
    check("wrong", not asked and not lamp["supply"] and w.bridge.message == "Enter the amperes from the label of the supply, 0.1 to 100", f"{asked}, {w.bridge.message!r}")
    w.click("12 V")
    w.write("Amperes of the supply in A", "5")
    w.write("What the strip takes in W per metre", "10")
    w.spin(1)
    long = w.bridge.page["power"]
    w.write(f"Length of the strip in {unit}", {"mm": "4350", "cm": "435"}[unit])
    w.spin(1.5)
    plug = w.bridge.page["power"]
    w.click("No")
    w.spin(1)
    base = {"do": "feed", "id": net_, "volts": 12, "sure": None}
    feeds, desk_ = [q for q in asked if q["do"] == "feed"], json.loads(path.read_text())["desk"]
    on_desk = next(e.get("length") for e in desk_["arrangements"][desk_["current"]]["devices"] if e["id"] == net_)
    line_ = "12 V, 5 A, 10 W per metre, " + {"mm": "4350 mm", "cm": "435 cm"}[unit]  # in the unit in which it was typed
    short = line_ in words() and "12 V" not in words() and not w.bridge.page["power"]
    w.shot("supply-done")
    w.click("Change")
    check("answers", feeds == [{**base, "amps": None, "watts": None, "plug": None}, {**base, "amps": 5, "watts": None, "plug": None}, {**base, "amps": 5, "watts": 10, "plug": None}, {**base, "amps": 5, "watts": 10, "plug": False}]
          and [q for q in asked if q["do"] != "feed"] == [{"do": "adjust", "id": net_, "length": 4350}] and on_desk == 4350 and short and "12 V" in words(), f"{asked}, on the desk {on_desk}, short {short}")
    check("plug", (long, plug) == ("Dimmed: tell whether its current goes through the small plug",) * 2, f"{long!r}, {plug!r}")

    w.click("All gear", seconds=.6)
    tab = f"Screen: {ask}"
    lone = tab in words()
    w.shot("supply-notice")
    w.click(tab, seconds=.6)
    check("tells", said == (2, ["2 devices wait"], [ask, ask]) and len(questions) == 8 and lone and w.bridge.page.get("id") == line, f"{said}, {questions}, then the line {lone} opened {w.bridge.page.get('id')}")
    w.click("5 V")
    w.write("Amperes of the supply in A", "4")
    counted = "What the strip takes in W per metre" not in words()  # at 5 V its LEDs count, whatever a seller says
    w.write(f"Length of the strip in {unit}", {"mm": "1000", "cm": "100"}[unit])
    w.click("No")
    w.spin(.6)
    done = entry()
    w.click(f"Undo: {w.bridge.undoText}")
    check("serial", counted and done == {**strip, "volts": 5, "amps": 4, "length": 1000, "plug": False} and entry() == {key: value for key, value in done.items() if key != "plug"}, f"{done}")
    cut = []
    for size in ((1100, 700), (1440, 900)):
        w.view.resize(*size)
        w.spin(.6)
        cut += [item.property("text") for item in texts(w.view.contentItem()) if item.property("truncated")]
        w.shot(f"supply-{size[0]}")
    check("fits", not [text for text in cut if text not in ("Shelf", "Screen")], f"cut off: {cut}")
    w.quiet()


def adding_sizes():
    sizes("adding")


def network_sizes():
    sizes("network")


def keys():
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE))
    w.click("Open BlackWidow V4", seconds=.6)
    w.click("W A S D")
    w.click("One color")
    w.click("Color 1")
    w.click("Color as a number")
    for key in ("End", *["Backspace"] * 7, *"FF0000", "Return", "Escape"):
        w.key(key)
    w.shot("wasd")

    def red():
        return {place for place, color in lights.frame("keyboard").items() if color == (255, 0, 0)}
    good = w.spin(3, lambda: red() == {W, A, S, D}) and lights.frame("keyboard")[H] == ICE
    check("effect", good, f"red at {sorted(red())}, H {lights.frame('keyboard')[H]}")
    for _ in range(2):
        w.click(f"Undo: {w.bridge.undoText}")
    w.shot("undone")
    check("undo", w.spin(3, lambda: lights.all("keyboard", ICE)), f"next would be {w.bridge.undoText!r}")

    def dragged(name, value):
        """Drag a slider over 20 places: the edits that made, where it ended, and where one undo leaves it."""
        before = w.bridge.store.data["revision"]
        r = w.rect(name)
        w.drag([(r.x() + r.width() * (.8 - .03 * i), r.center().y()) for i in range(20)])
        steps, low = w.bridge.store.data["revision"] - before, value()
        w.click(f"Undo: {w.bridge.undoText}")
        return steps, low, value()
    pad = "1532:0c02"
    results = [dragged("Brightness of all lights", lambda: w.bridge.brightness)]
    w.click("All gear")
    results.append(dragged("Brightness of Goliathus Extended Chroma", lambda: w.bridge._entry(pad)["brightness"]))
    w.click("Open BlackWidow V4", seconds=.6)
    results.append(dragged("Strength", lambda: round(100 * w.bridge.chosen["opacity"])))
    check("drag", all(steps > 10 and low < 30 and after == 100 for steps, low, after in results), f"edits, end, after one undo: {results}")

    w.click("Profile " + w.bridge.current)
    w.click("Water Drop", seconds=1.5)
    first = lights.first(lambda: w.click("H key", seconds=0), w.spin)
    best = max(first, key=lambda place: sum(first[place]), default=None)
    check("press", best == H, f"brightest at {best} of {len(first)} lit")
    w.shot("drop")

    w.click("All")
    w.click("Profile " + w.bridge.current)
    w.click("Ice Blue")
    w.focus("Cycle")  # what is made for keys stands above it, so it may be out of sight
    w.click("Cycle", last=True)
    turns = {}
    for name, across in (("slow", .3), ("fast", .9)):
        w.click("Speed", across)
        w.spin(1)
        seconds, last, count, start = next(p["value"] for p in w.bridge.chosen["parameters"] if p["name"] == "seconds"), None, 0, time.monotonic()
        while time.monotonic() - start < 6:
            w.spin(.03)
            color = lights.frame("keyboard").get(H, (0, 0, 0))
            count, last = count + bool(last and last[0] <= last[1] and color[0] > color[1]), color
        turns[name] = seconds, count
    slow, fast = turns["slow"], turns["fast"]
    check("speed", abs(fast[1] - 6 / fast[0]) <= 1.2 and abs(slow[1] - 6 / slow[0]) <= 1.2, f"seconds a turn and turns in 6 s: {turns}")

    names = []
    for _ in range(120):
        w.key("Tab")
        names += [text for text, _, _, face in w.controls() if face.state().focused][-1:]
        if names and names[-1].split(", ")[0] == "Cycle":  # the effects are one stop, at the one that is on. A letter goes to the next that begins with it
            w.key("P")
            names += [text for text, _, _, face in w.controls() if face.state().focused][-1:]
            if names[-1] == "Plasma":
                break
    w.key("Return")
    w.spin(.3)
    put = w.bridge.chosen["pattern"]
    w.key("Escape")
    w.spin(.3)
    check("keyboard", put == "plasma" and not w.bridge.page, f"{len(set(names))} controls on the way, effect {put}")
    w.quiet()


def inside():
    lights, id = Bytes(), "1532:00ab"
    folder, place = smoke.TMP / "hid/hidraw11", "usb-0000:00:14.0-9/input0"
    (folder / "device").mkdir(parents=True)
    (folder / "device/uevent").write_text(f"HID_ID=0003:00001532:000000AB\nHID_PHYS={place}\n")
    (folder / "identity").write_text(f"1532 00ab {place}")
    (folder / "device/report_descriptor").write_bytes(bytes.fromhex("05010902a1010901a100050919012905150025017501950581029501750381010501093009311581257f750895028106093895018106c0c0"))
    (folder / "device/driver").symlink_to("/sys/bus/hid/drivers/hid-generic")
    (folder / "node").touch(), (folder / "sent").touch()
    for name, data in {"0405": "0103200320", "0406": "01020301019001900000020320032000000306400640", "0005": "01", "0703": "012c", "0701": "26", "0214": "0100", "0216": "0100", "0217": "0101",
                       "0700": "0080", "0704": "0001"}.items():
        (folder / f"has-{name}").write_bytes(bytes.fromhex(data).ljust(80, b"\0"))
    display()
    w = Window()
    w.spin(8, lambda: lights.frame("keyboard"))
    w.bridge._edit("Try it", lambda data: data.setdefault("lights", {}).update(untried={"on": [id]}))
    lit = w.spin(12, lambda: any(d["id"] == id and d["lit"] for d in w.bridge.devicesFound))
    if not lit:
        raise SystemExit(f"FAIL  the mouse is not lit: {w.bridge.frame.get('why')}")

    def sent(writes=True):
        """What was asked or written about anything but its light, as (class, command, arguments)."""
        return [(r[6], r[7], r[8:]) for r in smoke.reports(folder) if r[6] not in (3, 0x0F) and r[6:8] != b"\0\x81" and (r[7] < 0x80) == writes]

    def words():
        return [text for text, *_ in w.controls() if text]

    def heard(text):
        return any(text in one for one in words())

    def options():
        return json.loads((smoke.APP / "looks.json").read_text()).get("lights", {})

    def after(act, many=1):
        """The writes that `act` brings, however many: it waits for as many as should come, and then as long as another one could need."""
        old = len(sent())
        act()
        w.spin(4, lambda: len(sent()) >= old + many) if many else None
        w.spin(1.6)
        return [(kind, command, data[:7].hex()) for kind, command, data in sent()[old:]]
    fresh = sent(False)
    w.click("Open Razer Basilisk V3 Pro (Wireless)", seconds=.6), w.click("Device settings")
    shown = ["Resolution: 800 DPI", "Stage 1: 400 DPI", "Stage 2, in use: 800 DPI", "Stage 3: 1600 DPI", "Reports: 1000 a second", "Sleeps after: 5 minutes", "Battery low at: 15 %", "Wheel spins freely: off",
             "Free by itself when spun fast: on", "Battery 50 %, charging"]
    w.spin(8, lambda: all(heard(text) for text in shown))
    w.spin(1)
    asked = [(kind, command) for kind, command, _ in sent(False) if (kind, command) not in ((7, 0x80), (7, 0x84))]
    missing = [text for text in shown if not heard(text)]
    check("reads", lit and not missing and not sent() and len(asked) == len(set(asked)) == 8, f"lit {lit}, before {len(fresh)}, asked {[f'{a:02x}{b:02x}' for a, b in asked]}, not shown {missing}, writes {sent()}")
    warns, controls_ = heard("may store each change for good"), [text for text in words() if "in DPI" in text or text.startswith(("Use stage", "Remove stage", "Add a stage", "Reports, "))]
    wrong = []

    def look(where):
        for size in WIDE:
            w.view.resize(*size)
            w.spin(.4)
            w.shot(f"inside-{where}-{size[0]}")
            wrong.extend(f"{where} {size[0]}: {item.property('text')!r}" for item in texts(w.view.contentItem()) if item.property("truncated"))
        w.view.resize(1440, 900)
        w.spin(.4)
    look("asks")
    w.reach("Allow changes")
    w.key("Space")
    w.spin(.5)
    check("asks", warns and not controls_ and options()["stores"] == {"on": [id]} and not sent(), f"says it {warns}, controls {controls_}, {options()}")

    w.reach("Resolution in DPI")
    came = after(lambda: w.write("Resolution in DPI", "1650"))
    again, there = after(lambda: w.write("Resolution in DPI", "1650"), 0), w.spin(2, lambda: next(i for i in w.bridge.children() if type(i).__name__ == "Inside").now["dpi"] == "1650")
    check("change", came == [(4, 5, "01067206720000")] and there and not again, f"{came}, shown {there}, again {again}")
    said = []
    for text in ("0", "50", "99999", "fast", "800 x 0"):
        w.bridge.say("")
        w.write("Resolution in DPI", text)
        said.append("from 100 to 30000" in w.bridge.message)
    none = after(lambda: (w.click("Resolution in DPI", .3), w.key("Up")), 0)
    check("refuses", all(said) and not none and len(sent()) == 1, f"said why {said}, after Up {none}, {len(sent())} writes")

    w.reach("Use stage 3")
    used = after(lambda: w.key("Space"))
    w.reach("Reports: 1000 a second")
    rate = after(lambda: [w.key(key) for key in ("Return", "Up", "Return")])
    w.reach("Wheel spins freely")
    wheel = after(lambda: w.key("Space"))
    check("keyboard", [one[:2] + (one[2][:4],) for one in used] == [(4, 6, "0103")] and [one[:2] + (one[2][:2],) for one in rate] == [(0, 5, "02")] and [one[:2] + (one[2][:4],) for one in wheel] == [(2, 0x14, "0101")], f"stage {used}, rate {rate}, wheel {wheel}")
    look("may")

    def stages():
        return next(i for i in w.bridge.children() if type(i).__name__ == "Inside").now["stages"]
    old = stages()
    w.reach("Add a stage", True)
    more = after(lambda: w.key("Space")), stages()
    w.reach("Remove stage 4", True)
    less = after(lambda: w.key("Space")), stages()
    check("stages", len(old) == 3 and len(more[0]) == len(less[0]) == 1 and more[1] == [*old, old[-1]] and less[1] == old, f"{old}, {more}, {less}")
    w.reach("Only show them")
    w.key("Space")
    w.spin(.5)
    left = [text for text in words() if "in DPI" in text]
    check("end", options()["stores"] == {"on": []} and not left, f"{options()}, left {left}")
    w.click("All gear", seconds=.6)
    w.shot("inside-gear")
    card = next((i.property("text") for i in texts(w.view.contentItem()) if "Battery 50 %, charging" in str(i.property("text"))), None)
    check("fits", not wrong and card, f"cut off: {wrong}; on the card {card!r}")
    w.quiet()


def alone():
    """The light that a device keeps for the time without this app, from its page to the bytes, which are by hand: 0f 02, then storage, light 05, effect.
    The page says so before anything is stored. Trying the rainbow wave sends it once with storage 0. Only after Allow changes can it be kept: once, with storage 1 and
    the direction and color that were chosen, and pressing again sends nothing. The page then says what is kept. The pad has it too, with fewer effects.
    Nothing is cut off, and the keyboard alone reaches all of it."""
    lights = Bytes()
    display()
    w = Window()
    w.spin(8, lambda: sum(d["lit"] for d in w.bridge.devicesFound) > 1)  # the window hears of it after the lights do

    def ran(name="keyboard"):
        """The effects of its own that it was given: storage, light, effect, option, speed, colors ..."""
        return [r[8:20].hex() for r in smoke.reports(lights.folders[name]) if r[6:8] == b"\x0f\2" and r[10] != 8]

    def heard(text):
        return any(text in one for one, *_ in w.controls() if one)

    def after(act, name="keyboard"):
        old = len(ran(name))
        act()
        w.spin(3, lambda: len(ran(name)) > old)
        w.spin(1.5)
        return ran(name)[old:]

    def choose(label, option):
        w.reach(next(text for text, *_ in w.controls() if text and text.startswith(label + ": ")))
        w.key("Return")
        w.spin(.3)
        w.click(option, last=True, seconds=.3)
    w.click("Open BlackWidow V4", seconds=.6)
    w.click("Device settings")
    before, first, keep = ran(), heard("may store each change for good") and heard("What it holds now is not known"), heard("Keep in the device")
    choose("Light without this app", "Rainbow wave")
    choose("Way of this light", "To the left")
    w.reach("Try it")
    tried = after(lambda: w.key("Space"))
    check("tries", first and not keep and not before and tried == ["000504022800000000000000"], f"says it first {first}, could keep it {keep}, before {before}, {tried}")
    w.reach("Allow changes")
    w.key("Space")
    w.spin(.5)
    w.reach("Keep in the device")
    kept = after(lambda: w.key("Space"))
    again = after(lambda: w.key("Space"))
    said = heard("Rainbow wave, to the left"), w.bridge.message
    check("keeps", kept == ["010504022800000000000000"] and not again and said[0] and "took it" in said[1], f"{kept}, again {again}, {said}")
    choose("Light without this app", "One color")
    its = next(i for i in w.bridge.children() if type(i).__name__ == "Inside")
    its.setColor(0, "#0a141e")
    w.spin(.3)
    w.reach("Keep in the device")
    one = after(lambda: w.key("Space"))
    check("color", one == ["0105010000010a141e000000"] and heard("One color, #0a141e"), f"{one}")
    wrong = []
    for size in WIDE:
        w.view.resize(*size)
        w.spin(.4)
        w.shot(f"alone-{size[0]}")
        wrong.extend(f"{size[0]}: {item.property('text')!r}" for item in texts(w.view.contentItem()) if item.property("truncated"))
    w.view.resize(1440, 900)
    w.click("All gear", seconds=.6)
    w.click("Open Goliathus Extended Chroma", seconds=.6), w.click("Device settings")
    w.reach(next(text for text, *_ in w.controls() if text and text.startswith("Light without this app: ")))
    w.key("Return")
    w.spin(.3)
    pad = heard("Breathing, two colors") and not heard("Rainbow wheel")
    w.key("Escape")
    check("fits", not wrong and pad, f"cut off: {wrong}, the pad has its own {pad}")
    w.quiet()


def desk(choice=False):
    """`choice`: the second half, from several devices chosen at once on."""
    import numpy as np
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    from v4.core import desk, looks, scene
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    w.click("Desk", seconds=.6)
    w.shot("room")
    pad, keyboard, on, off = "Goliathus Extended Chroma", "BlackWidow V4", "1532:0c02", "1532:0287"

    def saved(id):
        return next((e for e in json.loads((smoke.APP / "looks.json").read_text())["desk"]["arrangements"]["My desk"]["devices"] if e["id"] == id), None)

    def body(name):
        """The device in the picture. Its name also stands in the list, but there without numbers."""
        return next(rect for text, _, rect, _ in w.controls() if text.startswith(name + ", "))

    write = w.write

    def pull(name, dx):
        x, y = body(name).x() + 30, body(name).center().y() + 55 * (name == pad)
        w.drag([(x + dx * i / 10, y) for i in range(11)])
    scale = body(pad).width() / 920
    if not choice:
        big, small, width = body(pad), body(keyboard), 1440 - 276 - 316
        scale = big.width() / 920
        new = saved(on) is None and "not placed yet" in next(text for text, *_ in w.controls() if text.startswith(pad))
        check("scale", abs(big.width() / small.width() - 920 / 466) < .01 and 1600 * scale > .9 * width and new, f"{big.width()} and {small.width()} pixels, {1000 * scale:.0f} pixels a metre, new {new}")

        w.click("Snap")
        before = w.bridge.store.data["revision"]
        pull(keyboard, 100)
        moved, steps = saved(off), w.bridge.store.data["revision"] - before
        w.click(f"Undo: {w.bridge.undoText}")
        check("drag", abs(moved["x"] + 140 - 100 / scale) < 1.5 / scale and steps > 3 and saved(off) is None, f"from -140 to {moved['x']}, {-140 + 100 / scale:.1f} expected, {steps} edits, after undo {saved(off)}")
        w.click(f"Undo: {w.bridge.undoText}")
        pull(pad, 340 * scale - 4)
        check("snap", saved(on)["x"] == 340, f"x = {saved(on)['x']}")
        start = saved(on)
        w.key("Right")
        w.test.keyClick(w.view, w.core.Qt.Key_Down, w.core.Qt.ShiftModifier)
        w.spin(.2)
        end = saved(on)
        check("keys", (end["x"], end["y"]) == (341, start["y"] + 10) and saved(off) is None, f"from {start['x']}, {start['y']} to {end['x']}, {end['y']}")

        write("Turned in degrees", "90")
        turned, tall = saved(on)["angle"], body(pad)
        write("Width of the device in cm", "90")
        write("Depth of the device in cm", "30")
        size, seen = saved(on).get("size"), body(pad).height() / tall.height()
        w.reach("Standard size")
        w.key("Space")
        w.spin(.3)
        w.shot("desk-size")
        check("size", size == [900, 300] and abs(seen - 900 / 920) < .004 and "size" not in saved(on), f"{size}, {seen:.3f} of the picture before, then {saved(on).get('size')}")
        w.click("Choose nothing")
        w.reach("mm")
        w.key("Space")
        w.click("In the list: " + pad)
        write("Turned in degrees", "0")
        write("To the right in mm", "99999")
        far = saved(on)["x"]
        write("To the right in mm", "words")
        w.shot("room-numbers")
        same, note = saved(on)["x"], w.bridge.message
        write("To the right in mm", "0")
        check("numbers", turned == 90 and tall.height() > 3 * tall.width() and far == 800 + 1000 - 460 and same == far and note and saved(on)["x"] == 0,
              f"angle {turned}, {tall.width()}x{tall.height()} pixels, right end {far}, then {same}: {note}")

        with w.bridge.store.edit("test") as data:
            looks.add(data, "Test ripple", [{"pattern": "ripple", "speed": 500., "scale": 600., "decay": 10., "background": 0, "crests": 1., "thickness": 200.}])
            looks.show(data, "Test ripple")
        w.key("Escape")
        w.spin(3)
        middle, scale = body(keyboard).center(), body(pad).width() / 920
        spot = w.core.QPoint(round(middle.x() - 500 * scale), middle.y())
        leds = scene.BLACKWIDOW_V4.leds
        distance = {(led.row, led.column): ((led.points[0][0] - 233 + 500) ** 2 + (led.points[0][1] - 76) ** 2) ** .5 for led in leds}
        cells, first, drawn, sent, file, marks, rows = list(distance), w.bridge.first[off], {}, {}, lights.folders["keyboard"] / "sent", {}, {}
        begin, clicked = time.monotonic(), time.time()
        w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, spot)
        while time.monotonic() - begin < 2.6:
            w.spin(.01)
            now = file.stat()
            if now.st_mtime > clicked:
                marks[now.st_size] = now.st_mtime  # when so much of it was sent, however late this looks
            drawn[w.bridge.frame["stamp"]] = w.bridge.colors[0, first:first + len(cells)].max(1) * 255
        data = file.read_bytes()
        for at in range(min(marks), max(marks), 90):  # every picture that was sent, not only those there was time to look at
            r = data[at:at + 90]
            if r[6:8] == b"\x0f\3":
                rows[r[10]] = r[13:]
            elif r[6:8] == b"\x0f\2":
                # The keyboard counts its keys from column 1, as W above shows, and the lights of its sides, in row 6, from 0.
                sent[np.interp(at, list(marks), list(marks.values()))] = [max(rows.get(row, bytes(90))[3 * c:3 * c + 3]) for row, c in ((row, column + (row < 6)) for row, column in cells)]

        def speed(seen):
            """From when each light was brightest."""
            times, levels, far = np.array(list(seen)), np.array(list(seen.values())), np.array(list(distance.values()))
            lit = levels.max(0) > 20
            return (1 / np.polyfit(far[lit], times[levels.argmax(0)][lit], 1)[0], int(lit.sum())) if lit.sum() > 60 else (0, int(lit.sum()))
        found = speed(sent), speed(drawn)
        check("wave", all(abs(v / 500 - 1) < .1 for v, _ in found), "; ".join(f"{v:.0f} mm/s in the {name} of {n} lights" for (v, n), name in zip(found, ("bytes", "picture"))))
        w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, spot)
        w.spin(.9)
        w.shot("room-wave")
        return w.quiet()

    w.reach("mm")
    w.key("Space")
    w.bridge.show("Ice Blue")
    w.spin(1)
    w.click(keyboard, .1)
    w.test.keyClick(w.view, w.core.Qt.Key_A, w.core.Qt.ControlModifier)
    w.spin(.2)
    w.click("Brightness of the choice")
    both = w.spin(3, lambda: lights.all("keyboard", HALF) and lights.all("pad", HALF))
    w.shot("room-both")
    write("Name of the group", "Both")
    w.click("Save")
    w.key("Escape")
    w.click("In the list: " + pad)
    w.click("Brightness of the choice", .96)
    w.click("One color for the choice")
    w.click("Color as a number")
    for key in ("End", *["Backspace"] * 7, *"FF0000", "Return", "Escape"):
        w.key(key)
    red = w.spin(3, lambda: lights.all("pad", (255, 0, 0)) and lights.all("keyboard", HALF))
    w.shot("room-red")
    check("several", both and red, f"half {both}, pad {lights.frame('pad')}, keyboard {set(lights.frame('keyboard').values())}")
    w.click("Both")
    chosen = {text.split(", ")[0] for text, _, _, face in w.controls() if face.state().selected and not text.startswith("In the list")}
    check("group", chosen == {pad, keyboard}, f"chosen {sorted(chosen)}")

    def both_chosen():
        w.click(keyboard, .1)
        w.test.keyClick(w.view, w.core.Qt.Key_A, w.core.Qt.ControlModifier)
    both_chosen()
    w.key("Down")  # from now on both have a place in the file
    w.spin(1.2)  # else the next key belongs to the same step

    def places():
        return [(e["x"], e["y"], e["angle"]) for e in (saved(on), saved(off))]
    was = places()
    w.test.keyClick(w.view, w.core.Qt.Key_Left, w.core.Qt.ShiftModifier)
    w.spin(.2)
    moved = places()
    w.click(f"Undo: {w.bridge.undoText}")
    back = places()
    both_chosen()
    w.key("R")
    w.spin(.2)
    turned = places()
    (x, y, _), (x2, y2, _) = was if turned[0][:2] == was[0][:2] else was[::-1]
    end = turned[1] if turned[0][:2] == was[0][:2] else turned[0]
    check("together", moved == [(x - 10, y, a) for x, y, a in was] and back == was and [a for *_, a in turned] == [90, 90]
          and max(abs(end[0] - (x - (y2 - y))), abs(end[1] - (y + x2 - x))) < .02, f"{was}, moved {moved}, back {back == was}, turned {turned}")
    w.click(f"Undo: {w.bridge.undoText}"), w.click(f"Undo: {w.bridge.undoText}")

    w.click(f"Turn {pad} off")
    dark = w.spin(3, lambda: lights.all("pad", (0, 0, 0)) and lights.all("keyboard", HALF))
    w.click("Test")
    blinks = {w.spin(.12) or tuple(lights.frame("pad").values()) for _ in range(20)}
    kept = lights.all("keyboard", HALF)
    w.click(f"Turn {pad} on")
    check("off", dark and blinks == {((255, 255, 255),), ((0, 0, 0),)} and kept, f"dark {dark}, blinking {blinks}, keyboard as before {kept}")

    # The owner's strip as its controller reports it: 5 m, one color. The laptop's keyboard and rear lights are 397 mm wide.
    strip = scene.Device("banlanx:test", "SP548E", "strip", 5000, 10., 1, 1, (scene.Led(0, 0, tuple((50. * i + 25, 5.) for i in range(100))),))
    w.bridge.live_devices = [*w.bridge.live_devices, scene.TITAN_KEYBOARD, scene.TITAN_REAR, strip]
    w.bridge._scene()
    w.spin(.4)
    scale = body(pad).width() / 920
    wide = [body(d.name).width() / scale for d in (scene.TITAN_KEYBOARD, scene.TITAN_REAR)]
    check("four", all(abs(v - 397) < 2 / scale for v in wide) and len(w.bridge.shapes) == 5, f"{[round(v) for v in wide]} mm in the picture, 397 expected")
    w.click("In the list: SP548E")
    w.reach("Length in mm")
    write("Length in mm", "4350")
    paths = {}
    for name in ("Around the desk", "Under the edge of the desk"):
        w.place(name)
        w.spin(.2)
        paths[name] = saved(strip.id)["bends"]
        w.shot("room-" + name.split()[0].lower())
    w.key("Escape")
    w.click("Lights in the room")
    w.click("In the list: SP548E")
    w.view.rootContext().contextProperty("K").along("room")  # as strips of before 0.2 lie: the window lays others with "Around the room"
    w.spin(.2)
    walls, inside = w.bridge.store.data["desk"]["arrangements"]["My desk"]["room"], saved(strip.id)
    w.shot("room-walls")
    good = paths == {"Around the desk": [885, 1695, 3305, 4115], "Under the edge of the desk": [845, 1575, 3105, 3835]} and walls == [-1800, -1400, 1800, 1400]
    check("strip", good and inside["bends"] == [2875] and abs(inside["y"] - 660) < .01, f"{paths}, walls {inside['bends']} at y {inside['y']}")

    def begins():
        e = saved(strip.id)
        made, _, line = desk.strip(strip, e)
        return scene.on_desk(scene.Device("", "", "", made.width, made.height, 1, 1, (scene.Led(0, 0, (line[0],)),)), scene.Place(e["x"], e["y"], e["angle"]))[0][1][0]
    w.bridge._edit("test", lambda data: next(e for e in data["desk"]["arrangements"]["My desk"]["devices"] if e["id"] == strip.id).update(x=0, y=0))  # it lies free
    w.spin(.3)
    old = begins()
    w.reach("Add a corner")  # it is below the edge of the page until the keyboard gets there
    below = w.rect("Add a corner").bottom() < 900
    w.key("Space")
    w.spin(.3)
    moved, corners = max(abs(a - b) for a, b in zip(old, begins())), len(saved(strip.id)["bends"])
    w.bridge._edit("test", lambda data: next(e for e in data["desk"]["arrangements"]["My desk"]["devices"] if e["id"] == strip.id).update(x=0, y=0, angle=0, length=2000, bends=[1000]))
    w.spin(.3)
    old, r, scale = begins(), body("SP548E"), body(pad).width() / 920
    x, y = r.x() + r.width() - 5 * scale, r.y() + 5 * scale
    w.drag([(x + 100 * scale * i / 10, y + 50 * scale * i / 10) for i in range(11)])
    bent, new = saved(strip.id), begins()
    near = 2 / scale
    check("corner", below and moved < .05 and corners == 1 + 1 and abs(bent["bends"][0] - 1100) < near and bent["length"] == 2000 and abs(new[0] - old[0]) < .1 and abs(new[1] - old[1] - 50) < near,
          f"a new one moved the start by {moved:.2f} mm; dragged by 100, 50: bend at {bent['bends']}, start by {new[0] - old[0]:.1f}, {new[1] - old[1]:.1f}")
    w.shot("room-corner")
    w.quiet()


def desk_choice():
    desk(choice=True)


def on_desk(w):
    """at(x, y): the pixel of a place on the desk, in mm from its middle, by the pictures of the keyboard and the mousepad in it."""
    def body(name):
        return next(rect for text, _, rect, _ in w.controls() if text.startswith(name + ", "))

    def at(x, y, dx=0, dy=0):
        pad, keyboard = body("Goliathus Extended Chroma"), body("BlackWidow V4")
        scale = pad.width() / 920
        return keyboard.x() + keyboard.width() / 2 + (x + 140) * scale + dx, keyboard.y() + keyboard.height() / 2 + (y - 190) * scale + dy
    return at


def regions():
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    w.click("Desk", seconds=.6)
    w.click("Regions", seconds=.5)
    from v4.core import scene
    leds, white = scene.BLACKWIDOW_V4.leds, (255, 255, 255)
    cells = {(led.row, led.column + (led.row < 6)) for led in leds}

    at = on_desk(w)

    def pull(a, b):
        (x, y), (u, v) = a, b
        w.drag([(x + (u - x) * i / 8, y + (v - y) * i / 8) for i in range(9)] + [b])

    def click(place):
        w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(*map(round, place)))
        w.spin(.15)

    def saved():
        return json.loads((smoke.APP / "looks.json").read_text()).get("regions", {})

    def numbers(name="Region"):
        return tuple(saved().get(name, {}).get(key) for key in ("x", "y", "width", "depth", "angle"))

    def steps():
        return len(w.bridge.store.steps["done"])

    def white_keys():
        """Without the places that have no key, such as beside the space bar: the service gives them the color of a neighbor."""
        return {cell for cell, color in lights.frame("keyboard").items() if color == white and cell in cells}

    def inside(x, y, u, v):
        """The keys whose light is in here, as the keyboard counts them, see `wave` of the desk."""
        return {(led.row, led.column + (led.row < 6)) for led in leds if x <= led.points[0][0] - 373 <= u and y <= led.points[0][1] + 114 <= v}
    w.shot("regions-empty")

    before = steps()
    w.click("Draw a rectangle")
    (x, y), (u, v) = at(-350, 150, 3, -3), at(-200, 250, 3, 3)
    w.test.mousePress(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(round(x), round(y)))
    for i in range(9):
        w.test.mouseMove(w.view, w.core.QPoint(round(x + (u - x) * i / 8), round(y + (v - y) * i / 8)))
        w.spin(.04)
    early = saved()
    w.shot("regions-drawing")
    w.test.mouseRelease(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(round(u), round(v)))
    w.spin(.4)
    expected = inside(-350, 150, -200, 250)
    said = [text for text, *_ in w.controls() if text.startswith(("BlackWidow V4: ", "Goliathus Extended Chroma stays out"))]
    check("drawn", not early and numbers() == (-275, 200, 150, 100, 0) and saved()["Region"]["shape"] == "box" and steps() == before + 1 and len(expected) > 20
          and len(said) == 2 and said[0] == f"BlackWidow V4: {len(expected)} of 132", f"{numbers()}, {steps() - before} step, {len(expected)} keys by hand; {said}")

    w.click("Effect only here: No effect of its own")
    w.click("One color", last=True)  # the one in the list, not the layer below the desk
    lit = w.spin(4, lambda: white_keys() == expected)
    rest = {color for cell, color in lights.frame("keyboard").items() if cell in cells - expected}
    check("effect", lit and {(2, 4), (3, 3), (3, 4), (3, 5)} <= expected and rest == {ICE} and lights.all("pad", ICE), f"{len(white_keys())} white keys, not by hand {sorted(white_keys() - expected)}, missing {sorted(expected - white_keys())}, the others {rest}, pad {lights.frame('pad')}")
    w.spin(.5)
    w.shot("regions-effect")

    before = steps()
    pull(at(-230, 230), at(-130, 230))
    moved, one = numbers(), steps() - before
    gone = w.spin(3, lambda: white_keys() == inside(-250, 150, -100, 250))
    w.click(f"Undo: {w.bridge.undoText}")
    check("move", moved == (-175, 200, 150, 100, 0) and one == 1 and gone and not {(2, 4), (3, 3)} & inside(-250, 150, -100, 250) and numbers()[0] == -275, f"{moved}, {one} step, light followed {gone}, after Undo {numbers()}")

    before = steps()
    click(at(-230, 230))
    w.key("Right")
    first = numbers()
    w.test.keyClick(w.view, w.core.Qt.Key_Down, w.core.Qt.ShiftModifier)
    w.spin(.2)
    second, many = numbers(), steps() - before
    for _ in range(many):
        w.bridge.undo()
    w.spin(.2)
    check("keys", first[:2] == (-274, 200) and second[:2] == (-274, 250) and 1 <= many <= 2 and numbers()[:2] == (-275, 200), f"{first[:2]}, {second[:2]}, {many} steps")

    click(at(-230, 230))
    pull(at(-200, 250), at(-150, 300, 2, 2))
    check("pull", numbers() == (-250, 225, 200, 150, 0), f"{numbers()}")
    x, y = at(-250, 150)
    pull((x, y - 28), (x + 160, at(-250, 225)[1]))
    check("turn", numbers() == (-250, 225, 200, 150, 90), f"{numbers()}")
    w.shot("regions-turned")
    w.bridge.undo()
    w.spin(.2)

    w.write("Width of the region in cm", "30")
    wide = numbers()
    w.write("To the right in cm", "99999")
    far = numbers()[0]
    w.write("To the right in cm", "words")
    note, same = w.bridge.message, numbers()[0]
    w.write("To the right in cm", "-25")
    w.write("Width of the region in cm", "20")
    check("numbers", wide == (-250, 225, 300, 150, 0) and far == same == 1000 and note and numbers() == (-250, 225, 200, 150, 0), f"{wide}, {far}, {same}: {note}; {numbers()}")

    places, before = [(300, -300), (600, -300), (600, -100), (300, -200)], steps()
    w.click("Draw a polygon, corner by corner")
    click(at(0, -300)), click(at(100, -200))
    w.shot("regions-polygon")
    w.key("Escape")
    left = steps() == before and not w.view.rootContext().contextProperty("G").points
    for place in places:
        click(at(*place, 2, -2))
    w.key("Return")
    w.spin(.2)

    def corners(name="Region 2"):
        r = saved()[name]
        c, s = {0: (1, 0), 90: (0, 1)}[r["angle"]]
        return [(r["x"] + a * c - b * s, r["y"] + a * s + b * c) for a, b in r["points"]]

    def near(found, wanted):
        return len(found) == len(wanted) and all(abs(a - b) < .1 for p, q in zip(found, wanted) for a, b in zip(p, q))
    drawn = corners()
    pull(at(600, -100), at(650, -50, 2, 2))
    pulled = corners()
    w.shot("regions-corner")
    w.click("Choose no region")
    click(at(400, -270))
    w.reach("Add a corner after corner 1 of Region 2")
    w.key("Return")
    w.spin(.2)
    added = corners()
    w.key("Delete")
    w.spin(.2)
    now = [places[0], places[1], (650, -50), places[3]]
    check("polygon", left and near(drawn, places) and near(pulled, now) and near(added, [now[0], (450, -300), *now[1:]]) and near(corners(), now), f"left {left}, {drawn}, {pulled}, {len(added)}, then {len(corners())}")

    click(at(-230, 230))
    w.click("Shape: Rectangle")
    w.click("Polygon")
    check("shape", near(corners("Region"), [(-350, 150), (-150, 150), (-150, 300), (-350, 300)]), f"{corners('Region')}")

    # 36 to 186 down the keyboard now, so more keys than before
    expected = inside(-350, 150, -150, 300)
    lit = w.spin(3, lambda: white_keys() == expected)
    w.click("Choose no region")
    w.click("Hide Region")
    w.click("Hide BlackWidow V4")
    w.spin(1)
    names = [text for text, *_ in w.controls()]
    w.shot("regions-hidden")
    hidden = not any(text.startswith("BlackWidow V4, ") for text in names) and saved()["Region"]["shown"] is False
    still = white_keys() == expected and w.bridge.store.data["desk"]["arrangements"]["My desk"]["devices"] == []
    w.click("Show Region"), w.click("Show BlackWidow V4")
    check("eyes", lit and hidden and still and saved()["Region"]["shown"], f"lit {lit}, hidden {hidden}, light as before {still}")

    w.reach("Add a region")
    w.key("Return")
    w.spin(.2)
    fresh = numbers("Region 3")
    w.reach("Region Region 3")
    for _ in range(3):
        w.key("Right")
    right = numbers("Region 3")
    w.reach("Back left corner of Region 3")
    w.key("Left")
    w.spin(.1)
    end = numbers("Region 3")
    check("keyboard", fresh == (0, 0, 400, 200, 0) and right == (3, 0, 400, 200, 0) and end == (2.5, 0, 401, 200, 0), f"{fresh}, {right}, {end}")
    w.shot("regions-keyboard")

    w.click("Region Region, polygon")
    w.write("Name of the region", "Keyboard zone")
    layer = json.loads((smoke.APP / "looks.json").read_text())
    layer = next(l for look in layer["looks"] if look["name"] == "Ice Blue" for l in look["layers"] if "lights" in l)
    kept = not w.spin(1) and white_keys() == expected
    check("name", layer["lights"] == [{"region": "Keyboard zone"}] and "Region" not in saved() and kept, f"{layer['lights']}, {[*saved()]}, light stayed {kept}")
    w.shot("regions-three")

    click(at(-300, 265))  # beside its handles, as a held corner would be deleted alone
    w.key("Delete")
    dark, note = w.spin(3, lambda: lights.all("keyboard", ICE)), w.bridge.message
    deleted = "Keyboard zone" not in saved()
    w.click(f"Undo: {w.bridge.undoText}")
    back = w.spin(3, lambda: white_keys() == expected)
    check("delete", deleted and dark and "Ice Blue" in note and back and "Keyboard zone" in saved(), f"deleted {deleted}, dark {dark}: {note}; back {back}")
    w.quiet()


def layers():
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    from v4.core import scene
    leds, white = scene.BLACKWIDOW_V4.leds, (255, 255, 255)
    cells = {(led.row, led.column + (led.row < 6)) for led in leds}
    zone = {(led.row, led.column + (led.row < 6)) for led in leds if 23 <= led.points[0][0] <= 173 and 36 <= led.points[0][1] <= 136}
    w.bridge._edit("test", lambda data: data["regions"].update({"Left keys": {"on": "desk", "shape": "box", "x": -275, "y": 200, "width": 150, "depth": 100}}))
    w.click("Desk", seconds=.6)
    w.click("Regions", seconds=.5)
    file, began, steps = smoke.APP / "looks.json", copy.deepcopy(w.bridge.store.data), len(w.bridge.store.steps["done"])

    def shows(keys, pad=ICE):
        """Exactly these keys white, the other ones Ice Blue."""
        return w.spin(4, lambda: {cell: color for cell, color in lights.frame("keyboard").items() if cell in cells} == {cell: white if cell in keys else ICE for cell in cells} and lights.all("pad", pad))

    def saved():
        return next(look for look in json.loads(file.read_text())["looks"] if look["name"] == "Ice Blue")["layers"]

    def rows():
        return [(text, rect) for text, role, rect, _ in w.controls() if role == w.gui.QAccessible.ListItem and "from the top" in text]

    def pick(name, option):
        w.click(next(text for text, *_ in w.controls() if text.startswith(name + ": ")))
        w.click(option, last=True)
    first = [text for text, _ in rows()]
    w.click("Effect to add: Add an effect")
    w.click("One color", last=True)  # the one in the list, not the row
    everywhere = shows(cells, white)
    names = [text for text, _ in rows()]
    w.shot("layers-two")
    check("add", first == ["One color, Everywhere, layer 1 from the top"] and everywhere and names == ["One color 2, Everywhere, layer 1 from the top", "One color 1, Everywhere, layer 2 from the top"], f"{first}, then {names}, white {everywhere}")

    pick("One color 2 shows in", "Left keys")
    limited, entry = shows(zone), saved()[1].get("lights")
    chosen = []
    for text, rect in reversed(rows()):
        w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(rect.x() + 200, rect.center().y()))
        w.spin(.2)
        chosen.append(any(t == "Delete this region" for t, *_ in w.controls()))
    w.shot("layers-region")
    pick("One color 2 shows in", "Everywhere")
    again = shows(cells, white) and "lights" not in saved()[1]
    pick("One color 2 shows in", "Left keys")
    check("limit", len(zone) == 31 and limited and entry == [{"region": "Left keys"}] and chosen == [False, True] and again and shows(zone), f"{len(zone)} keys, {entry}, region chosen {chosen}, everywhere again {again}")

    w.click("One color 2 shows")
    off = shows(set())
    w.click("One color 2 shows")
    check("switch", off and shows(zone), f"off {off}")

    (_, top), (_, low) = rows()
    x = top.x() + 200
    w.drag([(x, top.center().y()), (x, top.center().y() + 12), (x, low.center().y())])
    below = shows(set())
    w.reach("One color 2")
    w.test.keyClick(w.view, w.core.Qt.Key_Up, w.core.Qt.ShiftModifier)
    w.spin(.3)
    check("order", below and shows(zone), f"dragged below {below}")

    w.click("Region Left keys")
    w.click("Delete this region")
    gone, names = shows(set()), [text for text, _ in rows()]
    w.shot("layers-gone")
    for _ in range(len(w.bridge.store.steps["done"]) - steps):
        w.bridge.undo()
    w.spin(.3)
    same = all(w.bridge.store.data[key] == began[key] for key in ("looks", "regions"))
    check("gone", gone and names[0].startswith("One color 2, Left keys (deleted)") and same and shows(set()), f"{names}, all undone {same}")

    w.click("Layout")
    field = "Width of the desk in cm"

    def wide():
        return json.loads(file.read_text())["desk"]["arrangements"]["My desk"]["width"]

    def typed():
        return next(face.text(w.gui.QAccessible.Value) for text, _, _, face in w.controls() if text == field)

    def ctrl(key):
        w.test.keyClick(w.view, getattr(w.core.Qt, "Key_" + key), w.core.Qt.ControlModifier)
        w.spin(.2)
    w.write(field, "200")
    ctrl("Z")
    undone = typed(), wide()
    w.view.rootObject().forceActiveFocus()  # leaving the field
    w.spin(.2)
    left = wide()
    ctrl("Y")
    again = wide()
    ctrl("Z")
    check("history", undone == ("160", 1600) and left == 1600 and again == 2000 and wide() == 1600, f"field and file after Ctrl+Z {undone}, left {left}, Ctrl+Y {again}, then {wide()}")
    w.write(field, "-50")
    low = wide(), w.bridge.message
    w.click(f"Undo: {w.bridge.undoText}")
    check("limits", low == (300, "The desk can be 30 to 500 cm wide.") and wide() == 1600, f"{low}, then {wide()}")

    def named():
        current = w.bridge.store.data["desk"]["current"]
        return current, any(text == "Name of the arrangement" for text, *_ in w.controls()), [text for text, _, _, face in w.controls() if face.state().focused]
    w.click("Rename")
    for letter in "Study":
        w.test.keyClick(w.view, letter)
    w.key("Return")
    w.spin(.2)
    kept = named()
    ctrl("Z")
    w.click("Rename")
    w.test.keyClick(w.view, "X")
    w.key("Escape")
    w.spin(.2)
    dropped, place = named(), w.view.rootObject().property("place")
    check("arrangement", kept == ("Study", False, ["Rename"]) and dropped == ("My desk", False, ["Rename"]) and place == "desk", f"Enter {kept}, undone and Escape {dropped}, page {place}")

    w.click("In the list: Goliathus Extended Chroma")
    w.click("One color for the choice")
    w.click("Color as a number")
    for key in ("End", *["Backspace"] * 7, *"0F0", "Return", "Escape"):
        w.key(key)
    check("short", w.spin(3, lambda: lights.all("pad", (0, 255, 0))), f"pad {lights.frame('pad')}")
    w.quiet()


def mesh():
    import numpy as np
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    w.click("Desk", seconds=.6)
    w.click("Mesh", seconds=.5)
    from v4.core import scene
    at, shift, plain = on_desk(w), w.core.Qt.ShiftModifier, w.core.Qt.NoModifier
    keys = {i: (led.points[0][0] - 373, led.points[0][1] + 114) for i, led in enumerate(scene.BLACKWIDOW_V4.leds)}
    pad = [(x - 460, y + 83) for x, y in scene.GOLIATHUS.leds[0].points]

    def says(what):
        return any(text == what for text, *_ in w.controls())

    def click(place, how=plain):
        w.test.mouseClick(w.view, w.core.Qt.LeftButton, how, w.core.QPoint(*map(round, place)))
        w.spin(.15)

    def pull(a, b, how=plain):
        w.drag([(a[0] + (b[0] - a[0]) * i / 8, a[1] + (b[1] - a[1]) * i / 8) for i in range(9)], how)

    def saved():
        return json.loads((smoke.APP / "looks.json").read_text()).get("regions", {})

    def steps():
        return len(w.bridge.store.steps["done"])
    taken = {(int((x + 800) / 50 + .5), int((y + 400) / 50 + .5)) for x, y in [*keys.values(), *pad]}
    first, before = says(f"{len(taken)} of 561 nodes have a light"), steps()
    w.shot("mesh")
    w.write("Spacing of the mesh in cm", "10")
    wide = any(text.endswith(" of 153 nodes have a light") for text, *_ in w.controls())
    w.write("Spacing of the mesh in cm", "99999")
    far = any(text.endswith(" of 12 nodes have a light") for text, *_ in w.controls())
    many = steps() - before
    w.bridge.undo(), w.bridge.undo()
    w.spin(.3)
    check("nodes", first and wide and far and many == 2 and says(f"{len(taken)} of 561 nodes have a light"), f"{len(taken)} with a light by hand {first}, 153 {wide}, 12 {far}, {many} steps")

    inside = {i for i, (x, y) in keys.items() if -325 <= x <= -175 and 125 <= y <= 275}
    pull(at(-310, 140), at(-190, 260))
    nine = any(text.startswith("9 nodes chosen, ") for text, *_ in w.controls())
    click(at(0, -300), shift)
    ten = any(text.startswith("10 nodes chosen, ") for text, *_ in w.controls())
    click(at(0, -300), shift)
    w.shot("mesh-chosen")
    w.click("Open", seconds=.6)
    opened = w.bridge.device == "1532:0287" and w.bridge.selected == inside
    w.shot("mesh-open")
    w.click("Desk", seconds=.6)
    check("open", opened, f"{len(w.bridge.selected)} keys selected, {len(inside)} by hand")
    before = steps()
    w.click("Make a region")
    region = saved().get("Region", {})
    said = says(f"BlackWidow V4: {len(inside)} of 132")
    check("frame", nine and ten and [region.get(key) for key in ("x", "y", "width", "depth")] == [-250, 200, 150, 150] and steps() == before + 1 and said, f"9 {nine}, 10 {ten}, {region}, {len(inside)} keys {said}")

    w.click("Mesh", seconds=.4)
    w.click("Choose nodes with a brush")
    pull(at(200, -300), at(400, -300))
    five = any(text.startswith("5 nodes chosen, 0 ") for text, *_ in w.controls())
    click(at(300, -300), shift)
    four = any(text.startswith("4 nodes chosen, 0 ") for text, *_ in w.controls())
    w.shot("mesh-brush")
    before = steps()
    w.click("Make a region")
    two = sorted((r["x"], r["y"], r["width"], r["depth"]) for name, r in saved().items() if name != "Region")
    check("brush", five and four and two == [(225, -300, 100, 50), (375, -300, 100, 50)] and steps() == before + 1, f"5 {five}, 4 {four}, {two}")

    w.click("Mesh", seconds=.4)
    w.key("Right")
    middle = any(text.startswith("Node 0, 0 cm") for text, *_ in w.controls())
    for _ in range(2):
        w.test.keyClick(w.view, w.core.Qt.Key_Right, shift)
        w.spin(.1)
    three = any(text.startswith("3 nodes chosen") for text, *_ in w.controls())
    last = any(text == "Node 10, 0 cm, no light, chosen" for text, *_ in w.controls())
    w.key("Space")
    check("keys", middle and three and last and any(text.startswith("2 nodes chosen") for text, *_ in w.controls()), f"middle {middle}, three {three}, last {last}")

    corners = at(-150, 114), at(93, 266)  # now, as the keyboard will be hidden
    def shade():
        """How bright the picture of the keyboard is, right of the region on it. With the net hidden, as its rings are brighter than keys."""
        (x, y), (u, v) = corners
        image = w.view.grabWindow().convertToFormat(w.gui.QImage.Format_RGB888)
        data = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
        return float(data[round(y):round(v), round(x) * 3:round(u) * 3].mean())
    w.key("Escape")
    w.click("Regions", seconds=.4)
    w.click("Hide the mesh")
    w.click("Layout", seconds=.4)
    before = shade()
    w.click("Regions", seconds=.4)
    w.click("Hide Goliathus Extended Chroma")
    clear = shade()
    w.click("How clearly devices are drawn")
    faint = shade()
    w.shot("mesh-faint")
    w.click("Hide BlackWidow V4")
    bare = shade()
    w.click("Layout", seconds=.4)
    again = shade()
    w.click("Regions", seconds=.4)
    w.click("Show BlackWidow V4"), w.click("Show Goliathus Extended Chroma")
    w.click("How clearly devices are drawn", .97)
    check("faint", clear > bare + 10 and bare + .55 * (clear - bare) - 1 < faint < bare + .8 * (clear - bare) + 1 and abs(again - before) < 1, f"alone {clear:.1f}, bare desk {bare:.1f}, so {bare + .55 * (clear - bare):.1f} to {bare + .8 * (clear - bare):.1f} expected: {faint:.1f}; Layout {before:.1f}, then {again:.1f}")

    w.reach("Region Region")
    w.key("Tab")
    asked = [text for text, _, _, face in w.controls() if face.state().focused]
    w.key("Return")
    w.spin(.3)
    names = [text for text, *_ in w.controls()]
    shown = [name for name in ("BlackWidow V4, ", "Goliathus Extended Chroma, ") if any(text.startswith(name) for text in names)]
    w.shot("mesh-alone")
    lit = not w.spin(1) and lights.all("keyboard", ICE) and lights.all("pad", ICE)
    w.click("Show everything again")
    both = all(any(text.startswith(name) for text, *_ in w.controls()) for name in ("BlackWidow V4, ", "Goliathus Extended Chroma, "))
    check("alone", asked[-1:] == ["Show only Region"] and shown == ["BlackWidow V4, "] and lit and both, f"asked {asked}, shown {shown}, lit {lit}, then both {both}")

    from v4.core import looks
    with w.bridge.store.edit("test") as data:
        looks.add(data, "Test ripple", [{"pattern": "ripple", "speed": 500., "scale": 600., "decay": 10., "background": 0, "crests": 1., "thickness": 200.}])
        looks.show(data, "Test ripple")
    w.spin(3)
    w.click("Preview", seconds=.5)
    names = [text for text, *_ in w.controls()]
    w.shot("mesh-preview")
    bare = not any(text.startswith(("In the list", "In the scene", "Region ", "Effect to add")) for text in names) and any(text.startswith("BlackWidow V4, ") for text in names)
    dark = lights.all("keyboard", (0, 0, 0))
    click(at(-140, 190))
    wave = w.spin(2, lambda: max(max(color) for color in lights.frame("keyboard").values()) > 60)
    w.key("Escape")
    w.spin(.3)
    check("preview", bare and dark and wave and any(text.startswith("In the list") for text, *_ in w.controls()), f"bare {bare}, dark {dark}, wave {wave}")
    w.quiet()


def resolution(on="desk"):
    from base64 import b64decode
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    import numpy as np
    from v4.core import looks, scene
    from v4.engine import player
    from v4.window import light
    L = w.view.rootContext().contextProperty("L")

    def says(what):
        return any(text == what for text, *_ in w.controls())

    def starts(what):
        return next((text for text, *_ in w.controls() if text.startswith(what)), "")

    def saved():
        return json.loads((smoke.APP / "looks.json").read_text())["mesh"]

    def steps():
        return len(w.bridge.store.steps["done"])

    def wide(width, depth):
        with w.bridge.store.edit("test") as data:
            data["desk"]["arrangements"][data["desk"]["current"]].update(width=width, depth=depth)
        w.spin(.3)

    def beside(page):
        fields = []
        for tab in ("Mesh", "Regions", "Preview", "Layout"):
            w.click(tab, seconds=.3)
            on = [r for text, _, r, _ in w.controls() if text == "Distance between nodes in cm"]
            button = w.rect("Simulate")
            fields.append(bool(len(on) == 1 and 0 < on[0].x() - button.right() < 20 and abs(on[0].center().y() - button.center().y()) < 4))
            w.shot(f"resolution-beside-{page}-{tab.lower()}")
        w.write("Distance between nodes in cm", "10")
        fields.append(saved()[page] == 100)
        w.click("Simulate")
        fields.append(not starts("Distance between nodes in cm"))
        check("beside", all(fields), f"{fields}")

    if on == "room":
        in_room(w, says, starts, saved, beside, L)
        return
    w.click("Desk", seconds=.6)
    w.click("In the scene: Mesh of 5 cm", seconds=.4)
    check("list", says("Resolution of the effects"))
    nodes = lambda mm: {(int((led.points[0][0] - 373 + 800) / mm + .5), int((led.points[0][1] + 114 + 400) / mm + .5)) for led in scene.BLACKWIDOW_V4.leds}
    each = f"Every light shows the effect where it is: 133 lights at 133 places. With this mesh they would be at {len(nodes(50)) + 1} nodes."
    exact = says(each)
    w.shot("resolution-each")
    w.click("10 cm")
    before = steps()
    there = w.reach("This mesh")
    w.key("Space")
    w.spin(.3)
    shared = says(f"Lights near one node share its color: 133 lights at {len(nodes(100)) + 1} nodes. On their own they are at 133 places.")
    one = saved() == {"desk": 100, "room": 500, "effects": ["desk"]} and steps() == before + 1
    w.shot("resolution-mesh")

    with w.bridge.store.edit("test") as data:
        looks.add(data, "Test wave", [{"pattern": "wave", "scale": 700}])
        looks.show(data, "Test wave")
    w.click("Simulate", seconds=3)

    def apart():
        """In the newest frame: the most that a key differs from its nearest node, and how many colors the keys have."""
        frame = w.bridge.live.read()
        net, keys, far, found = b64decode(frame["mesh"]["colors"]), b64decode(frame["colors"]["1532:0287"]), 0, set()
        for led in scene.BLACKWIDOW_V4.leds:
            at = 3 * (led.row * 23 + led.column)
            x, y = int((led.points[0][0] - 373 + 800) / 100 + .5), int((led.points[0][1] + 114 + 400) / 100 + .5)
            far = max(far, *(abs(a - b) for a, b in zip(keys[at:at + 3], net[3 * (y * 17 + x):][:3])))
            found.add(keys[at:at + 3])
        return far, len(found)
    same = [apart() for _ in range(20) if not w.spin(.05)]
    w.shot("resolution-simulate")
    w.click("Each light", seconds=1)
    free = [apart() for _ in range(5) if not w.spin(.05)]
    def small():
        """The rainbow at one moment in the small picture of its layer, {device id: colors}, whether the keys have what the engine of the service gives them, and how
        many colors the keys have."""
        number = looks.find(w.bridge.store.data, "Test wave")["layers"][0]["id"]
        preview, given = w.bridge._preview(f"layer/Test wave/{number}"), {}
        colors = preview.draw(5.)
        real = player.Player()
        real.listen = lambda wanted: None
        real.arrange(w.bridge.store.data, w.bridge.live_devices, {})
        frames = real.engines["desk"].render({**real.looks["desk"], "tempo": 1.}, 5.)
        for at, color in zip(preview.order, colors):
            id = next(id for id, first in reversed(w.bridge.first.items()) if first <= at)
            given.setdefault(id, []).append(color)
        same = np.abs(np.array(given["1532:0287"]) - light.colors_of(frames["1532:0287"], w.bridge.cells["1532:0287"])).max() < 1e-6
        return given, same and len(given) == 2, len({tuple(color) for color in given["1532:0287"]})
    def put(x, **mesh):
        """The keyboard behind the mousepad."""
        with w.bridge.store.edit("test") as data:
            data["mesh"].update(mesh)
            places = data["desk"]["arrangements"][data["desk"]["current"]]["devices"]
            places[:] = [one for one in places if one["id"] != "1532:0287"] + [{"id": "1532:0287", "on": True, "x": x, "y": -200, "angle": 0}]
        return small()
    first, meshed = put(0), put(0, effects=["desk"])
    w.bridge.undo()
    moved = put(-100)
    w.bridge.undo(), w.bridge.undo()
    change = float(np.abs(np.array(moved[0]["1532:0c02"]) - np.array(first[0]["1532:0c02"])).max())
    check("previews", first[1] and meshed[1] and moved[1] and meshed[2] <= 18 < first[2] and change > .1, f"as the engine {first[1]}, with the mesh {meshed[1]}, moved {moved[1]}; {first[2]} colors, {meshed[2]} on the mesh; moving changed the mousepad by {change:.2f} of 1")
    w.bridge.undo(), w.spin(.2)
    kept = saved().get("effects")
    w.bridge.undo(), w.bridge.undo(), w.bridge.undo(), w.spin(.3)
    gone = "effects" not in saved()
    check("follow", there and one and max(far for far, _ in same) <= 1 and max(many for _, many in same) <= len(nodes(100)) < min(many for _, many in free) and kept == ["desk"] and gone,
          f"by keyboard {there}, saved {one}; key and node at most {max(far for far, _ in same)} apart, {max(many for _, many in same)} colors at {len(nodes(100))} nodes, {min(many for _, many in free)} on their own; undone {kept}, {gone}")
    w.click("Simulate")

    w.write("Spacing of the mesh in cm", "1")
    fine = starts("Every light has a node of its own now, so a finer mesh shows no more: a key is about 1.9 cm wide")
    check("places", exact and shared and fine, f"133 places {exact}, {len(nodes(100)) + 1} nodes {shared}, {fine!r}")

    w.click("Simulate", seconds=1.5)
    none, told = not L.shown, starts("Too many nodes to show their light. ")
    w.shot("resolution-many")
    use = starts("Use ")
    w.click(use, seconds=.3)
    came = w.spin(4, lambda: L.shown)
    finest = saved()["desk"]
    with w.bridge.store.edit("test") as data:
        data["mesh"]["desk"] = finest - 1
    w.spin(2)
    check("finest", none and use[4:] in told and use == f"Use {finest / 10:g} cm" and came and not L.shown, f"{told!r}, {use!r}, shown at {finest} mm {came}, at {finest - 1} {L.shown}")

    beside("desk")

    wide(1200, 600)
    w.click("Mesh", seconds=.4)
    w.click("5 cm")
    found, before = [says("25 × 13 = 325 nodes")], steps()
    w.write("Nodes across", "49")
    found += [says("49 × 25 = 1225 nodes"), saved()["desk"] == 25, steps() == before + 1]
    w.bridge.undo(), w.spin(.2)
    found.append(saved()["desk"] == 50 and says("25 × 13 = 325 nodes"))
    for button, mm in (("1.9 cm", 19), ("10 cm", 100)):
        w.click(button)
        found.append(saved()["desk"] == mm)
    before = steps()
    w.write("Nodes across", "many")
    found.append(saved()["desk"] == 100 and steps() == before and w.bridge.message == "Please enter a number.")
    for text, mm in (("1", 500), ("9999", 10)):
        w.write("Nodes across", text)
        found.append(saved()["desk"] == mm and w.bridge.message == "Nodes can be 1 to 50 cm apart.")
    wide(2000, 800)
    w.write("Nodes across", "192")
    found.append(bool(starts("192 × ")) and 10 < saved()["desk"] < 11)
    check("number", all(found), f"{found}, {saved()}")
    w.quiet()


def in_room(w, says, starts, saved, beside, L):
    from v4.core import room
    with w.bridge.store.edit("test") as data:
        data["rooms"], wrong = room.clean({"current": "R", "rooms": {"R": {"things": [
            {"id": "d", "kind": "desk", "y": -1300}, {"id": "l", "kind": "floor lamp", "device": "1532:0c02", "x": -1500, "y": 130}]}}}, data["desk"])
    w.click("Desk", seconds=.6)
    w.click("In the scene: Mesh of 5 cm", seconds=.4)
    w.click("This mesh")
    less = bool(starts("Lights near one node share its color: 132 lights at "))
    w.click("Room", seconds=1.5)
    w.click("In the scene: Mesh of 50 cm", seconds=.5)
    check("list", says("Resolution of the effects"))
    w.shot("resolution-room")
    found = [not wrong, less, says("9 × 8 × 6 = 432 nodes"), says("Every light shows the effect where it is: 1 light at 1 place. With this mesh it would be at 1 node.")]
    w.click("This mesh")
    found.append(saved()["effects"] == ["desk", "room"])
    w.write("Nodes across", "17")
    found += [saved()["room"] == 250, says("17 × 15 × 11 = 2805 nodes")]
    w.click("10 cm", seconds=.5)
    found += [says("41 × 36 × 26 = 38376 nodes"), starts("Simulate can show ").endswith("The lights still follow the mesh of 10 cm.")]
    w.click("Simulate", seconds=1.5)
    w.shot("resolution-room-many")
    found.append(not L.shown and starts("Too many nodes to show their light. ") != "")
    w.click(starts("Use "), seconds=.5)
    found.append(w.spin(6, lambda: L.shown))
    w.shot("resolution-room-finest")
    check("room", all(found), f"{found}, {saved()}")
    beside("room")
    w.quiet()


def resolution_room():
    resolution("room")


def rings(w, color, click, *spots):
    """[(seconds since the click, on the clock of the service, how bright each spot is)]. A slow computer shows few pictures of a ring that passes
    in a tenth of a second: then more rings follow, until no 0.05 s of the way are without a picture."""
    import numpy as np
    L, levels = w.view.rootContext().contextProperty("L"), []

    def passing():
        since = w.bridge.frame["stamp"] - max((at for _, at in w.bridge.frame.get("touches") or ()), default=0)
        if L.shown and since < 1.6:
            levels.append((since, *(max(color(*spot)) for spot in spots)))
    for _ in range(8):
        click()
        w.spin(2.2, passing)
        if levels and np.diff(sorted({0., 1.6, *(level[0] for level in levels)})).max() < .05:
            break
    return np.array(levels or [(0.,) * (1 + len(spots))])


def simulate():
    import numpy as np
    from base64 import b64encode
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    w.click("Desk", seconds=.6)
    from v4.core import looks, scene
    at = on_desk(w)
    L = w.view.rootContext().contextProperty("L")
    asked, publish, read = [], L.live.publish, w.bridge.live.read
    L.live.publish = lambda told: asked.append((time.monotonic(), told["on"])) or publish(told)

    def node(x, y):
        return round((y + 400) / 50) * 33 + round((x + 800) / 50)

    def color(x, y):
        """Of a node, as the service told it."""
        return tuple(L.raw[3 * node(x, y):][:3])

    def picture():
        image = w.view.grabWindow().convertToFormat(w.gui.QImage.Format_RGB888)
        return np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())[:, :image.width() * 3].reshape(image.height(), -1, 3).astype(int)

    def button():
        return next(face for text, role, _, face in w.controls() if text == "Simulate" and role in (w.gui.QAccessible.CheckBox, w.gui.QAccessible.Button))

    def point(x, y):
        w.test.mouseMove(w.view, w.core.QPoint(*map(round, at(x, y))))
        w.spin(.3)
        return told()

    def told():
        """What the page says of one node, and of its color."""
        return next(([text, face.text(w.gui.QAccessible.Description)] for text, _, _, face in w.controls() if text.startswith("Node ")), [])

    made = np.array([[60 + 5 * column, 50 + 11 * row, 200 - 5 * column] for row in range(17) for column in range(33)], np.uint8)
    made[node(400, -200)], made[node(450, -200)], made[node(500, -200)] = (255, 0, 0), 0, 0
    given = {"on": "desk", "apart": 50, "count": 561, "colors": b64encode(made.tobytes()).decode()}
    w.bridge.live.read = lambda *_: {**(read() or {}), "mesh": given}
    w.test.mouseMove(w.view, w.core.QPoint(700, 20))
    w.click("Simulate", seconds=.6)
    w.shot("simulate-hand")
    seen, wrong = picture(), []
    for x in range(-800, 801, 50):
        for y in range(-400, 1, 50):
            u, v = at(x, y)
            if abs(seen[round(v), round(u)] - made[node(x, y)].astype(int)).max() > 3 and tuple(made[node(x, y)]) != (0, 0, 0):
                wrong.append((x, y, seen[round(v), round(u)].tolist(), made[node(x, y)].tolist()))
    middle, next_ = (seen[round(at(x, -200)[1]), round(at(x, -200)[0])] for x in (425, 475))
    dark, (u, v) = seen[round(at(450, -200)[1]), round(at(450, -200)[0])], at(450, -200)
    edge = seen[round(v) - 9:round(v) + 1, round(u)].max(1)
    shown = L.shown
    given["count"] = 325
    w.spin(.3)
    other = L.shown
    given.update(count=561, apart=40)
    w.spin(.3)
    check("hand", shown and not other and not L.shown and not wrong and abs(middle[0] - 102) <= 12 and next_[0] < 40 and dark.max() < 40 and edge.max() > dark.max() + 30,
          f"{297 - len(wrong)} of 297 as given, wrong {wrong[:4]}; half way {middle.tolist()}, next {next_.tolist()}, dark {dark.tolist()}, edge {edge.tolist()}; others shown {other}, {L.shown}")

    w.bridge.live.read = read
    real = w.spin(4, lambda: L.shown)
    keys = {i: (led.points[0][0] - 373, led.points[0][1] + 114) for i, led in enumerate(scene.BLACKWIDOW_V4.leds)}
    here = {i for i, (x, y) in keys.items() if node(x, y) == node(-150, 200)}
    said, empty = point(-150, 200), None
    w.shot("simulate-real")
    found, light = color(-150, 200), L.light
    names = {spot.light: spot.name for spot in w.bridge.spots["1532:0287"]}
    names = ", ".join(names[i] for i in sorted(here))
    empty = point(0, -300)
    check("real", real and max(abs(a - b) for a, b in zip(found, ICE)) <= 1 and light == "#" + bytes(found).hex() and light in said[1] and light in empty[1] and said and names in said[0] and {"O", "L"} <= set(names.split(", ")) and "-15, 20 cm" in said[0] and empty and "No light here" in empty[0],
          f"{found}, says {said}, by hand {names}; then {empty}")

    w.test.mouseMove(w.view, w.core.QPoint(700, 20))
    w.spin(.3)
    check("leave", empty and not told(), f"{told()}")
    count = L.number
    w.spin(1)
    check("still", L.number == count, f"{L.number - count} new pictures")

    def times(seconds=2.2):
        asked.clear()
        w.spin(seconds)
        return list(asked)
    start = time.monotonic()
    on = times()
    gaps = np.diff([start, *(t for t, _ in on), time.monotonic()])
    w.view.hide()
    w.spin(.2)
    hidden = times(1.5)
    w.view.show()
    w.spin(.5)
    back = times(1.2)
    w.click("Gear", seconds=.6)
    away = times(1.5)
    w.click("Desk", seconds=.6)
    w.click("Simulate", seconds=.2)
    off = times(1.5)
    check("asks", {on_ for _, on_ in on} == {"desk"} and gaps.max() <= 1 and back and not hidden and not away and not off and not L.shown, f"{len(on)} in 2.2 s, at most {gaps.max():.2f} s apart; hidden {len(hidden)}, back {len(back)}, away {len(away)}, off {len(off)}")

    states = []
    for tab in ("Layout", "Mesh", "Regions", "Preview"):
        w.click(tab, seconds=.4)
        there = w.reach("Simulate")
        before = L.on
        w.key("Space")
        w.spin(.6, lambda: L.shown)
        states.append((there, not before, L.on, bool(button().state().checked), L.shown))
        w.shot("simulate-" + tab.lower())
        w.key("Space")
        states[-1] += (not L.on and not button().state().checked,)
        if tab == "Preview":
            w.key("Escape")
    check("tabs", all(all(state) for state in states), f"{states}")

    w.click("Simulate")
    w.click("Mesh", seconds=.5)
    waiting = [w.view.contentItem()]
    page = next(i for i in waiting if waiting.extend(i.childItems()) or i.metaObject().className().startswith("DeskPage"))

    def fitted(what=None):
        """The scale after the picture was asked to fit, as after something was plugged in."""
        if what:
            page.setProperty("fitted", what)
        w.core.QMetaObject.invokeMethod(page, "fit")
        return round(page.property("s"), 6)
    scales = [round(page.property("s"), 6), fitted()]
    a, b = at(-310, 140), at(-190, 260)
    way = [w.core.QPoint(round(a[0] + (b[0] - a[0]) * i / 8), round(a[1] + (b[1] - a[1]) * i / 8)) for i in range(9)]
    w.test.mousePress(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, way[0])
    for i, point in enumerate(way):
        w.test.mouseMove(w.view, point)
        w.spin(.03)
        if i == 4:
            scales.append(fitted("room"))
    w.test.mouseRelease(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, way[-1])
    w.spin(.2)
    scales.append(round(page.property("s"), 6))
    many = [text for text, *_ in w.controls() if "nodes chosen, " in text]
    check("choose", many and many[0].startswith("9 ") and scales[0] == scales[1] == scales[2] != scales[3],
          f"{many}, scale when Mesh opens {scales[0]}, fitted again {scales[1]}, while the frame is pulled {scales[2]}, then {scales[3]}")
    fitted("desk")
    w.shot("simulate-chosen")
    w.test.mouseMove(w.view, w.core.QPoint(700, 20))
    w.key("Escape")
    ways = []
    for key in ("Right", "Right", "Up"):
        w.key(key)
        ways.append(told())
    check("arrows", [way[0].split(" cm")[0] for way in ways if way] == ["Node 0, 0", "Node 5, 0", "Node 5, -5"] and all("#" + bytes(color(0, 0)).hex() in way[1] for way in ways), f"{ways}")
    w.key("Escape")

    with w.bridge.store.edit("test") as data:
        looks.add(data, "Test ripple", [{"pattern": "ripple", "speed": 500., "scale": 1200., "decay": 10., "background": 0, "crests": 1., "thickness": 200.}])
        looks.show(data, "Test ripple")
    w.spin(3)
    w.click("Preview", seconds=.6)
    nothing, middle = L.shown and not any(L.raw), w.core.QPoint(*map(round, at(0, -300)))
    times = rings(w, color, lambda: w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, middle), (200, -300), (450, -300))
    came = [times[times[:, i].argmax(), 0] for i in (1, 2)]
    check("moves", nothing and times[:, 1:].max(0).min() > 25 and abs(came[1] - came[0] - .5) <= .1, f"dark before {nothing}, brightest {times[:, 1:].max(0).tolist()}, {came[1] - came[0]:.2f} s apart")
    w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, middle)
    w.spin(.75)
    w.shot("simulate-wave")
    with w.bridge.store.edit("test") as data:
        looks.add(data, "Test wave", [{"pattern": "wave"}])
        looks.show(data, "Test wave")
    w.spin(2)
    w.shot("simulate-rainbow")
    w.key("Escape")

    w.click("Turn the lights off", seconds=1.5)
    dark = not L.shown and any("lights are off" in text for text, *_ in w.controls())
    w.shot("simulate-off")
    w.click("Turn the lights on", seconds=1)
    with w.bridge.store.edit("test") as data:
        for id in ("1532:0287", "1532:0c02"):
            data["devices"].setdefault(id, {}).update(mode="own", look="Ember")
    w.spin(4, lambda: L.why.startswith("Every device"))
    own = not L.shown and any(text.startswith("Every device shows something of its own") for text, *_ in w.controls())
    w.shot("simulate-own")
    check("why", dark and own, f"off {dark}, own {own}: {L.why!r}")
    w.quiet()


def strip():
    display()
    log = smoke.TMP / "strip.log"
    log.touch()
    smoke.spawn(sys.executable, smoke.HERE / "tests/support/fake_strip.py", smoke.APP, log, "1")
    wait(lambda: "83 3 1" in log.read_text(), 15)  # it is the service, before anything else starts one
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()

    def told(command):
        """What the strip was told last with this command, and how often."""
        lines = [line.split()[1:] for line in log.read_text().splitlines() if line.split()[0] == str(command)]
        return tuple(map(int, lines[-1])) if lines else (), len(lines)
    def after():
        """The colors it got since the last effect of its own began."""
        return sum(line.startswith("82 ") for line in log.read_text().split("\n83 3 ")[-1].splitlines())
    ran = w.spin(15, lambda: told(0x53)[0] == (3, 1) and any("Runs its own effect" in text for text, *_ in w.controls()))
    w.shot("strip-pinned")
    said = next((text for text, *_ in w.controls() if "Runs its own effect" in text), "")
    check("pinned", ran and "Rainbow flow" in said and not after(), f"{said!r}, then {after()} colors")
    w.click("Follow the profile")
    followed = w.spin(5, lambda: told(0x52)[0][:3] == (0, 38, 115))  # ICE as light, by the published formula of sRGB
    since, words = time.monotonic(), lambda: [text for text, *_ in w.controls() if "Runs its own effect" in text]
    left = words()
    check("back", followed and told(0x53)[0] == (1, 1) and not left, f"told {told(0x52)[0]} in time {followed}, mode {told(0x53)[0]}, the page says {left}")
    if left:
        print("          the page changed", w.spin(5, lambda: not words()), f"after {time.monotonic() - since:.2f} s more")
    w.click("Desk", seconds=.6)
    w.reach("mm")
    w.key("Space")
    w.click("In the list: SP548E")
    w.click("Built-in effect")  # in view without scrolling
    w.click("Built-in effect: Rainbow flow")
    w.click("Rainbow stars")
    w.click("Speed of the own effect", .98)
    w.click("Brightness of the own effect")
    done = w.spin(6, lambda: (told(0x53)[0], told(0x54)[0], told(0x51)[0][1:] and abs(told(0x51)[0][1] - 128) < 4) == ((3, 7), (10,), True))
    w.shot("strip-own")
    page = any("ignores the profile" in text for text, *_ in w.controls())
    check("own", done and page, f"mode {told(0x53)[0]}, speed {told(0x54)[0]}, brightness {told(0x51)[0]}")
    w.reach("Follows the profile")
    w.key("Space")
    for field, text in (("Length in mm", "4350"), ("LEDs per metre", "720"), ("Distance between chips in mm", "50")):
        w.reach(field)
        w.write(field, text)
    w.spin(3, lambda: any("87 chips" in text for text, *_ in w.controls()))
    said = next((text for text, *_ in w.controls() if "LEDs with" in text), "")
    w.reach("Use its own effects when they come near")
    w.key("Space")
    w.spin(2)
    w.shot("strip-numbers")
    light = json.loads(subprocess.run([sys.executable, "-m", "v4.devices.network"], input='{"do": "lights"}', cwd=smoke.APP, capture_output=True, text=True).stdout)["lights"][0]
    check("numbers", "3132 LEDs with 87 chips" in said and "one color" in said and (light["density"], light["spacing"], light["near"]) == (720, 50, True), f"{said!r} {light['density'], light['spacing'], light['near']}")
    w.spin(.3)  # the window stood still while that ran: its own last picture may be too old by now
    ipc, sent, live = sys.modules["v4.core.ipc"], [], w.bridge.live.read
    kept, turns, w.bridge.waited = (ipc.send, ipc.start_service), iter(range(10 ** 9)), 1.
    ipc.send, ipc.start_service, w.bridge.live.read = lambda name, why="": sent.append(name), lambda: sent.append("start"), lambda *_: live() if next(turns) % 2 else None
    dark, ages = [], []
    poll = w.bridge.lamps.poll
    for turn in range(20):
        w.bridge.lamps.poll = lambda: (poll(), time.sleep(.3 if turn in (7, 8) else 0))
        w.spin(.1)
        dark.append(w.bridge.frame is None)
        ages.append(time.monotonic() - live()["stamp"])
    torn, w.bridge.waited, w.bridge.lamps.poll = list(sent), 0., poll
    for at in (1000, 1003, 1006):
        w.bridge._wake_service(at)
    ipc.send, ipc.start_service, w.bridge.live.read = *kept, live
    check("torn", not torn and not any(dark) and sent[len(torn):] == ["start", "quit", "start"], f"{sum(dark)} of 20 dark, sent {torn}, in silence {sent[len(torn):]}, the service's newest picture was up to {max(ages):.2f} s old")
    read = w.bridge.rooms.read

    def without():
        message = read()
        return message and {**message, "devices": [d for d in message["devices"] if "banlanx" not in d["id"]]}

    def chosen():
        return any(text == "Length in mm" for text, *_ in w.controls())
    w.spin(20, lambda: any("banlanx" in d["id"] for d in (read() or {"devices": []})["devices"]))  # the switch above made it connect again
    w.bridge.away, w.bridge.rooms.read = 0, without
    w.spin(3)
    kept = chosen()
    w.spin(8)
    check("away", kept and not chosen(), f"chosen after 3 s {kept}, after 11 s {chosen()}")
    w.quiet()


def strip_window(again=None, *more):
    """A window with a simulated strip, and what start() and way() ask about it."""
    if again:  # the second window, in its own process
        smoke.APP = Path(again)
    else:
        Bytes()
        display()
        log = smoke.TMP / "strip.log"
        log.touch()
        smoke.spawn(sys.executable, smoke.HERE / "tests/support/fake_strip.py", smoke.APP, log, *more)
        wait(lambda: log.read_text(), 15)
        subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()

    def entry():
        return next(e for e in w.bridge.store.data["desk"]["arrangements"]["My desk"]["devices"] if "banlanx" in e["id"])

    def pixel(x, y):
        """A place of the desk in the window, from its picture there."""
        items = [w.view.contentItem()]
        page = next(item for item in items if items.extend(item.childItems()) or item.objectName() == "desk from above" and item.isVisible())
        at = page.mapToScene(w.core.QPointF(page.width() / 2 + x * page.width() / 1200, page.height() / 2 + y * page.height() / w.bridge.store.data["desk"]["arrangements"]["My desk"]["depth"]))
        return at.x(), at.y()

    def shown(name):
        r = w.rect(name)
        return r.x() + r.width() / 2, r.y() + r.height() / 2

    def near(name, x, y):
        a, b = shown(name), pixel(x, y)
        return max(abs(a[0] - b[0]), abs(a[1] - b[1]))

    def lights():
        """Where the first and last piece of the strip lie on the desk, in mm, from what the engine gets."""
        from v4.core import desk, scene
        e, device = entry(), next(d for d in w.bridge.live_devices if "banlanx" in d.id)
        made, _, line = desk.strip(device, e)
        points = scene.on_desk(scene.Device("", "", "", made.width, made.height, 1, 1, (scene.Led(0, 0, (line[0], line[-1])),)), scene.Place(e["x"], e["y"], e["angle"]))[0][1]
        return points[0], points[-1]

    def pull(name, x, y):
        a, b = shown(name), pixel(x, y)
        w.drag([(a[0] + (b[0] - a[0]) * i / 12, a[1] + (b[1] - a[1]) * i / 12) for i in range(13)])
    assert w.spin(15, lambda: any("SP548E" in text for text, *_ in w.controls())), "no strip"
    return w, entry, pixel, shown, near, lights, pull


def lay_strip(w, depth):
    """On the Desk page: the desk 1200 mm wide, the strip 4350 mm long, 300 mm along the front from the front right corner under its edge."""
    w.click("Desk", seconds=.6)
    w.reach("mm")
    w.key("Space")
    for field, text in (("Width of the desk in mm", "1200"), ("Depth of the desk in mm", str(depth))):
        w.reach(field)
        w.write(field, text)
    w.click("In the list: SP548E", seconds=.6)
    w.reach("Length in mm")
    w.write("Length in mm", "4350")
    w.place("Under the edge of the desk")
    w.spin(.4)
    for old, new in (("Front right", "Back left"), ("Back left", "Front right")):
        w.click("Starting corner: " + old)
        w.click(new)
    w.click("First along the front")
    w.write("Start, distance from the corner in mm", "300")


def start(again=None):
    w, entry, pixel, shown, near, lights, pull = strip_window(again)
    if again:
        w.click("Desk", seconds=.6)
        w.click("In the list: SP548E")
        print(json.dumps([entry()["run"]["start"], shown("Start of the strip"), next(text for text, *_ in w.controls() if text.startswith("Start of the strip"))]))
        return
    lay_strip(w, 900)
    w.shot("start-desk")
    run, (first, _) = entry()["run"], lights()
    check("typed", run["start"] == ["front right", 300] and run["edge"] == "under" and max(abs(first[0] - 300), abs(first[1] - 415)) < .1 and near("Start of the strip", 300, 415) < 1.5,
          f"{run['start']}, the light starts at {first[0]:.1f}, {first[1]:.1f}, the mark is {near('Start of the strip', 300, 415):.1f} pixels off")
    asked, kept, device = [], w.bridge.presses.send, next(d for d in w.bridge.live_devices if "banlanx" in d.id)
    from v4.window import light
    real, w.bridge.presses.send = light.Preview, lambda place, **_: asked.append(place)
    w.bridge.device = device.id
    for along in (0, 865, 1695):
        w.bridge.press(0, along / 4350 * device.width, device.height / 2)
    light.Preview = lambda data, layers, devices, places, *more: asked.append((devices, places)) or real(data, layers, devices, places, *more)
    w.bridge._preview("effect/wave")
    light.Preview, w.bridge.presses.send, w.bridge.device = real, kept, ""
    from v4.core import scene
    (devices, places), pressed = asked.pop(), asked
    points = [point for _, light_ in scene.on_desk(next(d for d in devices if d.id == device.id), places[device.id]) for point in light_]
    away = max(abs(a - b) for p, q in zip([*pressed, points[0], points[-1]], [(300, 415), (-565, 415), (-565, -415), (300 - 21.75, 415), (565 - (4350 - 21.75 - 3655), 415)]) for a, b in zip(p, q))
    check("engine", len(pressed) == 3 and away < .1, f"pressed at {[tuple(round(v, 1) for v in p) for p in pressed]}, {away:.2f} mm off at most")
    small = min(min(r.width(), r.height()) for r in (w.rect("Start of the strip"), w.rect("End of the strip")))
    check("hit", small >= 24, f"{small} pixels")

    was = entry()
    pull("Start of the strip", -565, 250)
    now, (first, _) = entry(), lights()
    w.shot("start-dragged")
    w.click(f"Undo: {w.bridge.undoText}")
    check("dragged", max(abs(first[0] + 565), abs(first[1] - 250)) < 10 and now["run"]["edge"] == "under" and now["run"]["clockwise"] == was["run"]["clockwise"] and now["length"] == 4350 and entry()["run"]["start"] == ["front right", 300],
          f"starts at {first[0]:.1f}, {first[1]:.1f}: {now['run']}, after undo {entry()['run']['start']}")
    x, y = pixel(-565, -100)
    w.drag([(x + 2 * i, y) for i in range(11)])
    check("slip", entry() == was, f"{entry()['run']}")

    w.reach("Length in mm")
    w.write("Length in mm", "500")
    w.click("Gear", seconds=.6)
    w.click("Open SP548E", seconds=.8)
    w.click("Place and hardware")
    pull("End of the strip", -300, 415)
    said, was = next(c for c in w.bridge.children() if type(c).__name__ == "Desk").one["ends"]["trouble"], entry()
    w.shot("start-page")
    seen = any(text == said for text, *_ in w.controls())
    w.reach("Use 600 mm")  # it is below the edge of its column until the keyboard gets there
    w.click("Use 600 mm")
    check("off", "100 mm further apart" in said and seen and was["length"] == 500 and was["laid"] == 600 and entry()["length"] == 600, f"{said!r}, then {entry()['length']}")
    w.click("Free the end")
    w.click("Turn direction")
    way, (first, last) = entry()["run"]["clockwise"], lights()
    w.click("Start of the strip")
    w.key("Right")
    check("turned", way is False and max(abs(first[0] - 300), abs(first[1] - 415)) < .1 and last[1] < 415 and entry()["run"]["start"] == ["front right", 290],
          f"clockwise {way}, from {first[0]:.0f}, {first[1]:.0f} to {last[0]:.0f}, {last[1]:.0f}, then {entry()['run']['start']}")
    w.shot("start-turned")
    w.quiet()
    w.view.close()
    said = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import window_check; window_check.start(sys.argv[2])", smoke.HERE / "tests", smoke.APP], capture_output=True, text=True, timeout=40)
    lines = [line for line in said.stdout.splitlines() if line.startswith("[[")]
    check("kept", bool(lines) and json.loads(lines[-1])[0] == ["front right", 290], lines[-1] if lines else said.stderr[-300:])


def way_deep():
    way(900)


def way(depth=600):
    w, entry, pixel, shown, near, lights, pull = strip_window()
    K = next(c for c in w.bridge.children() if type(c).__name__ == "Desk")
    names = ["Front left", "Back left", "Back right", "Front right"]

    def rows():
        found = [text for text, role, _, _ in w.controls() if role == w.gui.QAccessible.ListItem and not text.startswith(("In the list", "In the scene", "Region "))]
        return [(text.split(" corner")[0].split(",")[0], text.rsplit("after ", 1)[-1]) for text in found]

    def middle(name):
        r = w.rect(name)
        return r.x() + 90, r.center().y()

    def places():
        """The numbers in the picture: {text: (x, y) in pixels}."""
        items, found = [w.view.contentItem()], {}
        for item in items:
            items.extend(item.childItems())
            if item.property("text") and item.isVisible() and re.fullmatch(r"\d(, \d)*", str(item.property("text"))) and item.mapToScene(w.core.QPointF()).x() < 1100:
                at = item.mapToScene(w.core.QPointF(item.width() / 2, item.height() / 2))
                found[item.property("text")] = at.x(), at.y()
        return found

    def undo():
        w.click(f"Undo: {w.bridge.undoText}")
    lay_strip(w, depth)
    at = {600: [865, 1395, 2525, 3055, 4185], 900: [865, 1695, 2825, 3655]}[depth]
    y = depth / 2 - 35
    assert w.reach("Start") and w.reach("End")  # the page scrolls to the list
    was = entry()
    said, drawn = rows(), places()
    texts = ["1, 5", "2", "3", "4"] if depth == 600 else ["1", "2", "3", "4"]
    off = max(max(abs(a - b) for a, b in zip(drawn.get(text, (0, 0)), pixel(*place))) for text, place in zip(texts, ((-565, y), (-565, -y), (565, -y), (565, y))))
    good = said == [("Start", said[0][1]), *zip((names + names), map("{} mm".format, at)), ("End", "4350 mm")]
    w.shot(f"way-{depth}")
    check("list", good and off < 1.5, f"{depth}: {said}, numbers {off:.1f} pixels off")

    w.test.mouseMove(w.view, w.core.QPoint(*middle("Back left corner")))
    w.spin(.3)
    by_row = K.litRow
    w.test.mouseMove(w.view, w.core.QPoint(*map(round, pixel(565, -y))))
    w.spin(.3)
    w.shot(f"way-corner-{depth}")
    check("light", (by_row, K.litRow) == (2, 3), f"{depth}: {by_row}, {K.litRow}")

    w.click("Start here")
    one = entry(), lights()[0]
    undo()
    back = entry() == was
    w.click("Start here in the picture: Back right")
    two = entry(), lights()[0]
    undo()
    good = near_(one[1], (-565, y)) and near_(two[1], (565, -y)) and one[0]["run"]["start"] == ["front left", 0] and one[0]["length"] == two[0]["length"] == 4350
    check("here", good and back and entry() == was, f"{depth}: {one[1]}, {two[1]}, undone {back and entry() == was}")

    assert w.reach("Start") and w.reach("End")
    (x, a), b = middle("Back right corner"), w.rect("Front left corner").y() + 8
    w.test.mousePress(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(x, a))
    for i in range(13):
        w.test.mouseMove(w.view, w.core.QPoint(x, round(a + (b - a) * i / 12)))
        w.spin(.04)
    w.spin(.2)
    during = places()
    w.shot(f"way-drag-{depth}")
    w.test.mouseRelease(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(x, b))
    w.spin(.3)
    now, first, begins = entry(), rows()[1], lights()[0]
    live = "1" in during and max(abs(p - q) for p, q in zip(during["1"], pixel(-565, -y))) < 1.5
    undo()
    check("drag", live and near_(begins, (565, -y)) and first == ("Back left", "1130 mm") and not now["run"]["clockwise"] and entry() == was,
          f"{depth}: shown at once {live}, starts at {begins}, then {first}, undone {entry() == was}")

    assert w.reach("Start") and w.reach("End")
    (x, a), b = middle("Back left corner"), w.rect("Back right corner").bottom() - 8
    w.drag([(x, a + (b - a) * i / 8) for i in range(9)])
    check("never", entry() == was and "in turn" in w.bridge.message, f"{depth}: {w.bridge.message!r}")

    w.reach("Back left corner")
    w.key("Up")
    w.spin(.3)
    now, first, begins = entry(), rows()[1], lights()[0]
    check("keyboard", near_(begins, (-565, -y)) and first == ("Front left", f"{depth - 70} mm") and now["length"] == 4350, f"{depth}: {begins}, then {first}")
    undo()
    if depth == 600:
        w.quiet()
        return
    w.click("Gear", seconds=.6)
    w.click("Open SP548E", seconds=.8)
    check("one", any("controller shows one color for the whole strip" in text for text, *_ in w.controls()), "")
    w.click("Place and hardware")
    said = rows()
    w.shot("way-page")
    w.reach("Start here")
    w.click("Start here")
    check("page", said[1:-1] == list(zip(names, map("{} mm".format, at))) and entry()["run"]["start"] == ["front left", 0], f"{said}")
    undo()
    w.click("Desk", seconds=.6)
    w.bridge._edit("test", lambda data: next(e for e in data["desk"]["arrangements"]["My desk"]["devices"] if "banlanx" in e["id"]).update(x=20))
    w.spin(.4)
    was = [abs(b) for b in entry()["bends"]]
    w.reach("Corner 2")
    said = [name for name, _ in rows()]
    w.shot("way-free")
    w.key("Up")
    w.spin(.3)
    now = [abs(b) for b in entry()["bends"]]
    check("free", said == ["Start", "Corner 1", "Corner 2", "Corner 3", "Corner 4", "End"] and now == [was[1] - was[0], was[1], *was[2:]], f"{said}, {was} to {now}")
    w.quiet()


def calibration():
    Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window((1440, 900))
    from v4.core import calibration as cal
    assert str(smoke.TMP) in os.environ["XDG_CONFIG_HOME"]
    mouse, read, clock = "04d9:a31c", w.bridge.live.read, {"now": time.monotonic() - 900}

    first = clock["now"]

    def feed(*_):
        frame = read()
        if frame:
            frame["lights"][mouse] = {"name": "Test mouse", "kind": "mouse", "by": "msi_mouse", "state": "Lit", "fps": 2, "map": "", "proof": "", "effect": "rainbow",
                                      "clock": {"effect": "0301ff", "since": 100., "number": "12"}, "steady": True}
        return frame
    w.bridge.live.read = feed
    w.spin(1)
    M = next(c for c in w.bridge.children() if type(c).__name__ == "Calibrating")
    name = "Test mouse"

    def texts():
        items, found = [w.view.contentItem()], []
        for item in items:
            if item.isVisible():
                items.extend(item.childItems())
                if isinstance(item.property("text"), str):
                    found.append(item.property("text"))
        return found

    def says(part):
        return any(part in text for text in texts())

    def began():
        M.running[1].time = lambda: clock["now"]

    def bright():
        image, r = w.view.grabWindow(), w.rect("Press when it is at its most " + M.session["step"]["color"])
        return image.pixelColor(r.x() + 20, r.y() + 20).lightness()

    def press(key="A", turn=1., wait=.05):
        clock["now"] += 11.07 * turn
        w.test.keyClick(w.view, getattr(w.core.Qt, "Key_" + key))
        w.spin(wait)

    def item(kind="round"):
        return next(i for i in cal.listed(feed()["lights"]) if i["id"].startswith(kind))
    w.click("Calibration", seconds=.8)
    w.shot("cal-page")
    told = says("About 4 minutes") and says(f"Look at {name} all the time") and says("Not measured yet")
    w.click("Start now", seconds=.4)
    began()
    check("opens", told and says("0 of 10"), f"told {told}")

    dark = bright()
    press("A", 0)
    flashed = bright()
    w.spin(.8)
    after = bright()
    w.test.keyClick(w.view, w.core.Qt.Key_A)  # the made-up clock stands still
    again, count = bright(), M.session["step"]["have"]
    for key in ("Space", "Tab", "F5", "Shift"):
        press(key)
    clock["now"] += 11.07
    r = w.rect("Press when it is at its most " + M.session["step"]["color"])
    w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, r.center())
    w.spin(.1)
    w.shot("cal-tap")
    check("tap", says("6 of 10") and count == 1 and flashed > dark + 40 and after == again == dark, f"{M.session['step']['have']}, lightness {dark}, {flashed}, {after}, {again}")

    other = w.gui.QWindow()
    other.setGeometry(0, 0, 80, 80)
    other.show()
    other.requestActivate()
    w.spin(.6)
    lost = says("Click here first")
    w.shot("cal-lost")
    r = w.rect("Press when it is at its most " + M.session["step"]["color"])
    w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, r.center())
    other.close()
    w.view.requestActivate()
    w.spin(.6)
    check("keys", lost and says("6 of 10") and not says("Click here first"), f"said so {lost}, then {M.session['step']['have']}")

    for _ in range(4):
        press()
    press("A", 1 / 3)
    press()
    w.key("Escape")
    w.spin(.3)
    found = item()["constants"][0]["value"]
    check("early", M.session["id"] == "" and says("What you finished is kept: red") and abs(found - 11.07) < .02 and says("The mouse's own rainbow"), f"{w.bridge.message!r}, {found}")
    w.shot("cal-early")

    turns = (clock["now"] - first) / 11.07
    clock["now"] += 11.07 * (1 - turns % 1)
    w.click("Do it again")
    began()
    for color, at in (("red", 0), ("green", 1 / 3), ("blue", 2 / 3)):
        step = M.session["step"]
        if not step or step["color"] != color:
            continue
        for i in range(step["of"]):
            press("A", (at if color == "red" and i == 0 else 1 / 3 if i == 0 else 1))
    w.spin(.3)
    w.shot("cal-result")
    check("result", M.session["done"] and M.session["good"] and says("Done, and saved") and says("11.0") and item()["state"] == "good", f"{M.session['result']}")
    w.click("Keep it")

    w.click("Do it again")
    began()
    press("A", 0)
    w.click("Desk", seconds=.6)
    check("leave", M.session["id"] == "" and says("Stopped. No color was finished"), f"{w.bridge.message!r}")
    w.click("Gear", seconds=.6)
    w.click("Calibration", seconds=.6)
    M.start("eye/" + mouse)
    w.spin(.3)
    w.click("Earlier, a little")
    moved = says("50 ms earlier")
    w.shot("cal-eye")
    w.click("They are together now")
    check("eye", moved and M.session["good"] and item("eye")["state"] == "good", f"{moved}, {M.session['result']}")
    w.click("Keep it")

    M.start("candela/1532:0c02")
    w.spin(.3)
    empty = says("undefined")
    w.click("Save")
    refused = says("please enter a number")
    w.click("The meter shows in lux")
    for letter in "13":
        w.test.keyClick(w.view, letter)
    w.click("Save")
    w.shot("cal-numbers")
    check("numbers", not empty and refused and abs(cal.load()["1532:0c02"]["constants"]["candela"]["value"] - 3.25) < 1e-9, f"refused {refused}, {M.session.get('result')}")
    M.start("delay/1532:0c02")
    w.spin(.3)
    w.click("Sent earlier", .99)
    w.click("Keep it")
    check("slider", cal.load()["1532:0c02"]["constants"]["delay"]["value"] == 500 and M.session["good"], f"{M.session.get('result')}")
    M.stop()
    w.click("Copy all as text")
    text = w.gui.QGuiApplication.clipboard().text()
    check("copy", name in text and "11.0" in text and mouse not in text and "a31c" not in text, repr(text))
    w.click("Forget")
    new = item()["state"]
    w.click("Take it back")
    check("forget", new == "never" and item()["state"] == "good", f"{new}, then {item()['state']}")
    cal.change(mouse, lambda entry: entry["constants"]["phase"].update(when=time.time() - 864000))
    w.spin(1.2)
    w.shot("cal-due")
    w.click("All gear", seconds=.6)
    w.shot("cal-gear")
    face = next(face for text, _, _, face in w.controls() if text == "Calibration")
    check("due", face.text(w.gui.QAccessible.Description) == "Something is due", "")
    w.quiet()


def near_(a, b):
    return max(abs(p - q) for p, q in zip(a, b)) < .1


def program():
    lights = Bytes()
    display()
    os.environ["LP_NUM_THREADS"] = "0"  # Mesa draws without threads of its own, so those of the window can be counted

    def titles():
        return subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^V4 Lighting$"], capture_output=True, text=True).stdout.split()
    first, begin = smoke.app(stderr=open(smoke.TMP / "errors.txt", "w")), time.monotonic()
    shown, first_took = wait(titles, 15), time.monotonic() - begin
    wait(lambda: lights.frame("keyboard"), 10)
    second, begin = smoke.app(), time.monotonic()
    ended, second_took = wait(lambda: second.poll() is not None, 5), time.monotonic() - begin
    check("opens", shown and ended and first.poll() is None and len(titles()) == 1, f"{len(titles())} windows, the second ended with {second.poll()}; {first_took:.1f} and {second_took:.1f} s")
    time.sleep(1)
    names = [task.read_text().strip() for task in Path(f"/proc/{first.pid}/task").glob("*/comm")]
    plain = sum(name.startswith("python") and ":" not in name for name in names)  # those of the graphics driver have a ":"
    check("threads", plain < 8, f"{plain} threads without a name of their own, {os.cpu_count()} processors")
    log = (smoke.APP / "status.log").read_text()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--quit"], check=True, timeout=10)
    gone = wait(lambda: first.poll() is not None, 5)
    sys.path.insert(0, str(smoke.APP))
    from v4.core import ipc
    check("quit", gone and wait(lambda: ipc.single_instance("Controller"), 5) and wait(lights.released, 2)
          and "Asked to end: an installer or the command to end" in (smoke.APP / "status.log").read_text(), f"window ended with {first.poll()}, and the log says who asked")
    errors = [line for line in (smoke.TMP / "errors.txt").read_text().splitlines() if not NOISE.search(line)]
    check("messages", not errors, "; ".join(errors)[:600] or "nothing printed")
    w = Window()
    w.spin(8, lambda: w.bridge.frame and w.bridge.frame["ready"])
    facts = json.dumps(w.bridge.frame["devices"])
    words = json.dumps([text for text, *_ in w.controls()])
    w.click("Open BlackWidow V4", seconds=.6)
    words += json.dumps([text for text, *_ in w.controls()])
    secret = re.compile("TESTKEYBOARD01|TESTPAD02")
    check("private", secret.search(facts) and not secret.search(words + log + (smoke.APP / "status.log").read_text()), f"{len(words)} characters of names")
    w.spin(6)
    read, asked, real, missed = w.bridge.live.read, [], (ipc.send, ipc.start_service), [1]
    ipc.send, ipc.start_service = asked.append, lambda: asked.append("start")
    w.bridge.live.read = lambda *_: None if missed and missed.pop() else read()
    w.spin(1)
    once, missed = list(asked), None
    w.bridge.live.read = lambda *_: None
    w.spin(3)
    ipc.send, ipc.start_service = real
    check("alive", once == [] and asked == ["start"], f"after one missed frame {once}, after 3 s without any {asked}")
    w.quiet()
    removal()


def removal():
    """--uninstall with a stand-in for the password dialog. PATH has nothing else, so nothing can ask for a real password."""
    code = ("import runpy, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); from v4.system import setup; "
            "setup.RULES, setup.MOUSE = Path(sys.argv[2]), Path(sys.argv[2] + '-none'); app = sys.argv[1] + '/v4lighting.py'; "
            "sys.argv = [app, '--uninstall']; runpy.run_path(app, run_name='__main__')")
    found, right = [], True
    for case, answer, gnome in (("refused", 126, True), ("accepted", 0, True), ("no GNOME", 0, False)):
        home = smoke.TMP / case.replace(" ", "-")
        entries = [home / "data/applications/v4-lighting.desktop", home / "config/autostart/v4-lighting.desktop"]
        for entry in entries:
            entry.parent.mkdir(parents=True)
            entry.touch()
        (home / "rule").touch()
        smoke.script(home / "tools/pkexec", f"exit {answer}")
        if gnome:
            (home / "tools/gsettings").symlink_to(shutil.which("gsettings"))
        done = subprocess.run([sys.executable, "-c", code, str(smoke.APP), str(home / "rule")], capture_output=True, text=True, timeout=20,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": str(home / "tools"), "XDG_DATA_HOME": str(home / "data"),
                                                             "XDG_CONFIG_HOME": str(home / "config"), "GSETTINGS_BACKEND": "keyfile"})
        lines = (done.stdout + done.stderr).strip().splitlines()
        good = (done.returncode, "Removed." in lines) == ((1, False) if answer else (0, True)) and not any(entry.exists() for entry in entries)
        right = right and good and ("not" in lines[-1] if answer else lines[-1] == "Removed.")
        found.append(f"{case}: {done.returncode} {lines[-1]!r}")
    check("removal", right, "; ".join(found))


def eye(w, page):
    """Where a place of the room is in the window, worked out from the camera's angles."""
    import math
    import numpy as np
    def camera():
        yaw, tilt = (math.radians(page.property(name)) for name in ("yaw", "tilt"))
        right = np.array([math.cos(yaw), -math.sin(yaw), 0])
        back = np.array([math.sin(yaw) * math.cos(tilt), math.cos(yaw) * math.cos(tilt), math.sin(tilt)])
        up = np.array([-math.sin(yaw) * math.sin(tilt), -math.cos(yaw) * math.sin(tilt), math.cos(tilt)])
        middle = page.property("middle")
        return np.array([middle.x(), middle.y(), middle.z()]) + back * page.property("away"), right, up, back

    def seen(*place):
        eye, right, up, back = camera()
        left, top, wide, high = page.property("before"), 60, w.view.width() - page.property("before") - page.property("after"), page.property("foot") - 60
        way, k = np.array(place, float) - eye, high / 2 / math.tan(math.radians(20))
        far = -way @ back
        return left + wide / 2 + way @ right * k / far, top + high / 2 - way @ up * k / far
    return seen


def room(work=False):
    """`work`: its second half, in which the things of a room are turned, sized, copied and typed on."""
    import math
    import numpy as np
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    w.click("Room", seconds=1.5)

    def items(item):
        for child in item.childItems():
            yield child
            yield from items(child)
    page = next(i for i in items(w.view.contentItem()) if i.metaObject().className().startswith("RoomPage"))
    file, left, top = smoke.APP / "looks.json", 276, 60
    wide, high = w.view.width() - 276 - 316, w.view.height() - 60

    def saved(id=None):
        data = json.loads(file.read_text())["rooms"]
        now = data["rooms"][data["current"]] if data["current"] else None
        return next((t for t in (now or {"things": []})["things"] if t["id"] == id), None) if id else now

    seen = eye(w, page)

    def pull(start, end, steps=8, modifier=None):
        a, b = np.array(seen(*start)), np.array(seen(*end))
        w.drag([a + (b - a) * i / steps for i in range(steps + 1)], modifier)

    def undo():
        w.click(f"Undo: {w.bridge.undoText}")
    start, top_ = (0, -1750 + 50 + 400), 740
    from v4.core import looks as store, room as core

    def bring(label, *place):
        tile, goal = w.rect("Add: " + label).center(), np.array(seen(*place))
        a = np.array([tile.x(), tile.y()], float)
        w.drag([a + (goal - a) * min(1, i / 10) for i in range(13)])

    if work:  # the desk stands away from the wall, so there is room to turn it
        w.spin(1)
        w.click("Top", seconds=1)
        pull((*np.add(start, (500, 250)), top_), (*np.add(start, (500, 750)), top_))
        w.key("Escape")
        w.write("Width of the room in cm", "500")
    else:
        now = page.property("one")
        check("opens", saved() is None and w.bridge.message == "" and [t for t, *_ in w.controls() if t.startswith("Drag to")] == [], f"in looks.json {saved()}, chosen {now}")

        page.setProperty("work", 0.)
        w.spin(2)

        def part(x, y, z, size=12):
            image, (a, b) = w.view.grabWindow().convertToFormat(w.gui.QImage.Format_RGB888), seen(x, y, z)
            data = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())[:, :image.width() * 3].reshape(image.height(), -1, 3)
            return data[round(b) - size:round(b) + size, round(a) - size:round(a) + size].reshape(-1, 3).astype(float) if size else data[top:, left:left + wide]
        w.shot("room-light")
        r, g, b = (part(0, -1749, 1100) ** 2.2).mean(0)
        hue = (4 + (r - g) / (b - min(r, g))) * 60
        want = (4 + (0 - (0x6C / 0xB3) ** 2.2)) * 60
        w.click("Turn the lights off")
        dark = w.spin(6, lambda: w.bridge.frame and not any(w.bridge.colors[0].ravel()))
        w.spin(.6)
        w.shot("room-dark")
        # Below the buttons at the top and above those at the bottom with their glow there is only the picture.
        black = part(0, 0, 0, 0)[70:-100].max()
        w.click("Turn the lights on")
        check("light", r < .03 * b and abs(hue - want) < 10 and dark and black <= 4, f"hue {hue:.0f} of light, {want:.0f} expected, red {r / b:.3f} of blue; brightest in the dark {black}")
        page.setProperty("work", .3)

        cut = []
        for name in ("Front", "Side", "Perspective", "Top"):
            w.click(name, seconds=1)
            corners = [seen(x, y, z) for x in (-700, 700) for y in (-1700, -900) for z in (0, 760)]  # the desk of 1400 x 800, 5 cm from the wall
            if not all(left <= x <= left + wide and top + 52 <= y <= top + high - 92 for x, y in corners):
                cut.append((name, [(round(x - left), round(y - top)) for x, y in corners], (wide, high)))
        check("views", not cut, f"the desk is whole and clear of the buttons, but for {cut}")
        pull((*np.add(start, (500, 250)), top_), (*np.add(start, (1200, 750)), top_))
        first = saved("desk")
        pull((*np.add(start, (700 + 500, 500 + 250)), top_), (*np.add(start, (-1200 + 500 + 30, 500 + 250)), top_))
        at_wall = saved("desk")["x"]
        undo(), undo()
        back = saved()
        w.key("Escape")  # with nothing chosen there are the numbers of the room
        w.click("Snap")
        pull((*np.add(start, (500, 250)), top_), (*np.add(start, (500 + 333, 250 + 222)), top_))
        free = saved("desk")
        undo()
        w.key("Escape")
        w.click("Snap")
        ok = back is None and (first["x"], first["y"]) == (700, -800) and at_wall == -1200 and math.dist((free["x"], free["y"]), (333, start[1] + 222)) < 5
        check("move", ok, f"to {first['x']}, {first['y']}; at the wall {at_wall}; without snap {free['x']}, {free['y']}; after undo {back and back['things']}")
        w.key("Escape")

        revision = w.bridge.undoText
        bring("Chair", 600, 900, 0)
        chair, step = saved("chair"), w.bridge.undoText
        undo()
        gone, before = saved("chair"), w.bridge.undoText == revision
        tile, goal = w.rect("Add: Chair").center(), np.array(seen(600, 900, 0))
        w.test.mousePress(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, tile)
        for i in range(1, 9):
            w.test.mouseMove(w.view, w.core.QPoint(*(round(v) for v in (np.array([tile.x(), tile.y()]) + (goal - (tile.x(), tile.y())) * i / 8))))
            w.spin(.03)
        held = saved("chair")
        w.key("Escape")
        w.test.mouseRelease(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(*(round(v) for v in goal)))
        w.spin(.2)
        check("bring", chair and math.dist((chair["x"], chair["y"]), (600, 900)) <= 50 and step == "New chair" and gone is None and before and held and saved("chair") is None,
              f"at {chair and (chair['x'], chair['y'])}, step {step!r}, undone {gone is None}, while dragging {held is not None}, after Escape {saved('chair')}")

        bring("Monitor", 0, start[1] - 250, 740)
        monitor = saved("monitor")
        w.key("Escape")
        pull((*np.add(start, (500, 250)), top_), (*np.add(start, (500, 750)), top_))
        moved = core.world(saved())["monitor"]
        check("on", monitor["on"] == "desk" and abs(moved[2] - 740) < .01 and abs(moved[1] - (start[1] + 500 + monitor["y"])) < .01, f"on {monitor.get('on')}, in the room at {moved}")
        w.key("Escape")
        w.shot("room-above")
        w.click("Perspective", seconds=1)
        bring("TV", -2000, 300, 1300)
        tv = saved("tv")
        check("wall", tv["angle"] == 270 and tv["x"] == -1970 and abs(tv["y"] - 300) < 60 and abs(tv["z"] + 350 - 1300) < 60, f"at {tv['x']}, {tv['y']}, {tv['z']}, turned {tv['angle']}")
        w.key("Escape")
        R = next(c for c in w.bridge.children() if type(c).__name__ == "Room")
        w.spin(10, lambda: not R.property("settling"))  # on a busy computer the light from wall to wall comes later, and is 8.5 on the desk
        x, y, z, _ = core.world(saved())["desk"]
        before, bare = part(x + 500, y + 200, z + 740), w.view.grabWindow()
        assert w.reach("Add: Light strip")
        w.key("Space")
        w.key("Escape")
        w.spin(1)
        w.spin(10, lambda: not R.property("settling"))
        strip = core.world(saved())["wall-strip"]
        a, b = (round(v) for v in seen(*strip[:3]))
        change = max(abs(getattr(w.view.grabWindow().pixelColor(a, b + i), c)() - getattr(bare.pixelColor(a, b + i), c)()) for i in range(-3, 4) for c in ("red", "green", "blue"))
        after = part(x + 500, y + 200, z + 740)
        check("band", change > 25 and abs(after - before).mean() < 6, f"a new strip changes its place by {change}, and the desk by {abs(after - before).mean():.1f} of 255")
        w.shot("room-corner")

        bring("Sofa", 700, 1000, 0)
        w.write("Width of it in cm", "180")
        w.write("Height of the seat in cm", "50")
        typed = saved("sofa")
        w.reach("Standard size")
        w.key("Space")
        w.spin(.3)
        usual = saved("sofa")
        w.key("Escape")
        w.write("Width of the room in cm", "500")
        check("numbers", typed["size"][0] == 1800 and typed["details"]["seat"] == 500 and usual["size"][0] == 2000 and usual["details"]["seat"] == 440 and saved()["width"] == 5000,
              f"{typed['size']}, seat {typed['details']['seat']}, then {usual['size'][0]}, {usual['details']['seat']}; room {saved()['width']}")
        return w.quiet()

    w.click("Top", seconds=1)
    w.click("Remove") if page.property("one") else None

    desk_ = saved("desk")
    w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(*(round(v) for v in seen(desk_["x"] + 600, desk_["y"] + 250, 740))))
    w.spin(.3)

    def handle(name, end):
        a, b = w.rect("Drag to change the " + name).center(), np.array(seen(*end))
        a = np.array([a.x(), a.y()], float)
        w.drag([a + (b - a) * i / 8 for i in range(9)])
    handle("angle", (desk_["x"] + 1200, desk_["y"], 0))
    turned = saved("desk")["angle"]
    undo()
    w.key("Escape")
    bring("Table", -800, 1100, 0)
    table = saved("table")
    a = w.rect("Drag to change the width").center()
    # The handle is in the middle of the right side, half as high as the table.
    side = table["x"] + 450, table["y"], 225
    where = seen(*side)
    handle("width", (side[0] + 300, side[1], side[2]))
    wider = saved("table")
    check("handles", turned == 90 and abs(wider["size"][0] - 1200) <= 15 and abs(wider["x"] - wider["size"][0] / 2 - (table["x"] - 450)) < .1 and math.dist((a.x(), a.y()), where) < 2,
          f"turned to {turned}; {wider['size'][0]} mm wide, left side from {table['x'] - 450} to {wider['x'] - wider['size'][0] / 2}")

    Q, start_ = w.core.Qt, saved("table")
    w.key("Right")
    one = saved("table")["x"] - start_["x"]
    w.test.keyClick(w.view, Q.Key_Right, Q.ShiftModifier)
    w.spin(.1)
    ten = saved("table")["x"] - start_["x"]
    w.key("R")
    angle = saved("table")["angle"]
    w.test.keyClick(w.view, Q.Key_D, Q.ControlModifier)
    w.spin(.2)
    copied = saved("table-2")
    w.key("Delete")
    w.spin(.2)
    removed = saved("table-2") is None
    w.test.keyClick(w.view, Q.Key_Z, Q.ControlModifier)
    w.spin(.2)
    check("keys", (one, ten, angle) == (10, 110, 90) and copied and copied["size"] == saved("table")["size"] and removed and saved("table-2"), f"{one}, {ten} mm, {angle} degrees, copy {bool(copied)}, removed {removed}")
    w.shot("room-many")

    sent = []
    w.bridge.presses.send = lambda place, on_desk: sent.append(place)
    w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(*(round(v) for v in seen(desk_["x"] + 650, desk_["y"] - 300, 740))))
    w.spin(.2)
    check("wave", len(sent) == 1 and math.dist(sent[0], (650, -300)) < 5, f"at {sent}")
    data, problems = store.clean(json.loads(file.read_text()))[:2]
    check("kept", not problems and data["rooms"]["rooms"][data["rooms"]["current"]] == saved(), f"{len(saved()['things'])} things, problems {problems}")
    w.quiet()


def room_work():
    room(work=True)


def room_again():
    import numpy as np
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    R = w.view.rootContext().contextProperty("R")

    def open_():
        w.click("Room", seconds=1)
        assert w.spin(20, lambda: not R.settling)  # the light that walls throw back comes bit by bit
        w.spin(.5)
    open_()

    def picture():
        image = w.view.grabWindow().convertToFormat(w.gui.QImage.Format_RGB888)
        return np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())[150:800, 900:3300].astype(int)
    before = picture()
    w.shot("room-again-before")
    w.click("Gear", seconds=.6)
    open_()
    after = picture()
    w.shot("room-again-after")
    check("again", before.mean() > 10 and abs(before - after).mean() < 1, f"on the average {before.mean():.1f}, then {after.mean():.1f}")
    w.quiet()


def room_simulate(ways=False):
    """`ways`: its second half, in the four tabs, by keyboard, and with waves."""
    import math
    import numpy as np
    from base64 import b64encode
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    w.click("Room", seconds=1.5)
    def page():
        waiting = [w.view.contentItem()]
        return next(i for i in waiting if waiting.extend(i.childItems()) or i.metaObject().className().startswith("RoomPage"))
    seen, Q, L = eye(w, page()), w.core.Qt, w.view.rootContext().contextProperty("L")
    asked, publish, read = [], L.live.publish, w.bridge.live.read
    L.live.publish = lambda told: asked.append(told["on"]) or publish(told)

    def number(x, y, z):
        return round((z / 500 * 8 + (y + 1750) / 500) * 9 + (x + 2000) / 500)

    def color(*place):
        return tuple(L.raw[3 * number(*place):][:3])

    def says(start):
        return any(text.startswith(start) for text, *_ in w.controls())
    places = [(x, y, z) for z in range(0, 2501, 500) for y in range(-1750, 1751, 500) for x in range(-2000, 2001, 500)]
    assert [number(*place) for place in places] == list(range(432))

    def picture(name):
        w.shot(name)
        image = w.view.grabWindow().convertToFormat(w.gui.QImage.Format_RGB888)
        return np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())[:, :image.width() * 3].reshape(image.height(), -1, 3).astype(int)

    if not ways:
        w.click("Simulate", seconds=1)
        example = not L.shown and says("This is only an example of a room")
        w.shot("room-simulate-example")
        w.write("Width of the room in cm", "410"), w.write("Width of the room in cm", "400")
        real = w.spin(5, lambda: L.shown)
        check("example", example and real, f"said {example}, with the room saved {real}")

        made = np.array([[60 + 20 * ((x + 2000) // 500), 40 + 28 * ((y + 1750) // 500), 230 - 36 * (z // 500)] for x, y, z in places], np.uint8)
        given = {"on": "room", "apart": 500, "count": 432, "colors": b64encode(made.tobytes()).decode()}
        w.bridge.live.read = lambda *_: {**(read() or {}), "mesh": given}
        w.test.mouseMove(w.view, w.core.QPoint(700, 20))
        w.spin(.6)
        data = picture("room-simulate-hand")
        spots, free, wrong = [seen(*place) for place in places], 0, []
        for i, (u, v) in enumerate(spots):
            if 290 < u < w.view.width() - 330 and 170 < v < w.view.height() - 110 and all(math.dist((u, v), spot) > 20 for j, spot in enumerate(spots) if j != i):
                free += 1
                if abs(data[round(v), round(u)] - made[i].astype(int)).max() > 6:
                    wrong.append((places[i], data[round(v), round(u)].tolist(), made[i].tolist()))
        check("hand", free >= 50 and not wrong, f"{free} nodes seen by themselves, {len(wrong)} wrong {wrong[:4]}")

        alone = np.zeros((432, 3), np.uint8)
        ends = (-2000, 1250, 1000), (-1500, 1250, 1000)
        alone[number(*ends[0])], alone[number(*ends[1])] = (255, 0, 0), (0, 255, 0)
        given["colors"] = b64encode(alone.tobytes()).decode()
        w.spin(.4)
        data, (a, b), way = picture("room-simulate-line"), [np.array(seen(*end)) for end in ends], []
        for part in (.25, .5, .75):
            u, v = (a + (b - a) * part).round().astype(int)
            spot = data[v - 1:v + 2, u - 1:u + 2].reshape(-1, 3)
            way.append(spot[spot[:, :2].sum(1).argmax()].tolist())
        check("lines", way[0][0] > way[0][1] + 40 and abs(way[1][0] - way[1][1]) < 40 and min(way[1][:2]) > 80 and way[2][1] > way[2][0] + 40, f"{way}, from {a.round().tolist()} to {b.round().tolist()}")

        w.bridge.live.read = read
        w.spin(4, lambda: L.raw[:3] == bytes(ICE))
        even = {tuple(L.raw[i:i + 3]) for i in range(0, len(L.raw), 3)}
        asked.clear()
        w.spin(1.2)
        on = set(asked)
        w.test.mouseMove(w.view, w.core.QPoint(*map(round, seen(2000, 1750, 0))))
        w.spin(.3)
        told = next(([text, face.text(w.gui.QAccessible.Description)] for text, _, _, face in w.controls() if text.startswith("Node ")), ["", ""])
        w.shot("room-simulate-real")
        w.test.mouseMove(w.view, w.core.QPoint(700, 20))
        w.spin(.3)
        check("leave", told[0] and not says("Node "), f"{[text for text, *_ in w.controls() if text.startswith('Node ')]}")
        w.click("Desk", seconds=.6)
        asked.clear()
        w.spin(1.2)
        desk = set(asked)
        w.click("Gear", seconds=.6)
        asked.clear()
        w.spin(1.2)
        gear = set(asked)
        check("real", len(even) == 1 and max(abs(a - b) for a, b in zip(*even, ICE)) <= 1 and on == {"room"} and desk == {"desk"} and not gear and told[0] == "Node 200, 175, 0 cm, No light here" and told[1].startswith("Its color now is #006"), f"{even}, asked {on}, {desk}, {gear}, {told}")

        w.spin(3)  # so that the service has surely stopped, which it does 3 s after the last time it was asked
        w.click("Room", seconds=1.2)
        seen = eye(w, page())
        w.spin(1, lambda: L.shown)
        w.spin(1)
        early = {tuple(L.raw[i:i + 3]) for i in range(0, len(L.raw), 3)} == even
        before = picture("room-again-1")[150:800, 300:1100]
        w.click("Gear", seconds=.6)
        w.click("Room", seconds=1.5)
        seen = eye(w, page())
        after = picture("room-again-2")[150:800, 300:1100]
        check("again", early and L.shown and before.mean() > 10 and abs(before - after).mean() < 1, f"all lit at once {early}; on the average {before.mean():.1f}, then {after.mean():.1f}")
        w.click("Simulate")
        def on_now(name):
            return next(bool(face.state().checked) for text, _, _, face in w.controls() if text == name)
        reached = w.reach("Simulate")
        w.key("Space")
        states = [reached, L.on, on_now("Simulate"), w.spin(1.5, lambda: L.shown)]
        w.click("Points and waves", seconds=.5)
        states += [on_now("Points and waves"), not L.on, not on_now("Simulate")]
        w.click("Simulate", seconds=.5)
        states += [not on_now("Points and waves"), L.on]
        w.key("Space")
        states += [not L.on, not on_now("Simulate")]
        check("button", all(states), f"{states}")
        return w.quiet()
    w.write("Width of the room in cm", "410"), w.write("Width of the room in cm", "400")  # so that it is saved

    states = []
    for tab in ("Layout", "Mesh", "Regions", "Preview"):
        w.click(tab, seconds=.5)
        there = w.reach("Simulate")
        states.append([there, not L.on])
        w.key("Space")
        w.spin(1.5, lambda: L.shown)
        face = next(face for text, _, _, face in w.controls() if text == "Simulate")
        states[-1] += [L.on, bool(face.state().checked), L.shown]
        w.spin(.3)
        w.shot("room-simulate-" + tab.lower())
        w.key("Space")
        if tab == "Preview":
            w.key("Escape")
    check("tabs", all(map(all, states)), f"{states}")
    w.click("Mesh", seconds=.5)
    w.click("Simulate", seconds=.5)
    w.spin(1.5, lambda: L.shown)
    w.test.mouseMove(w.view, w.core.QPoint(700, 20))
    w.test.mouseClick(w.view, Q.LeftButton, Q.NoModifier, w.core.QPoint(300, 640))  # beside the room, so the keys are for the picture and no node is chosen
    w.test.mouseMove(w.view, w.core.QPoint(700, 20))
    told = []
    for key in ("Right", "Right", "PageUp"):
        w.key(key)
        w.spin(.3)
        told.append(next(([text, face.text(w.gui.QAccessible.Description)] for text, _, _, face in w.controls() if text.startswith("Node ") and "color now" in face.text(w.gui.QAccessible.Description)), ["", ""]))
    w.shot("room-simulate-arrows")
    check("arrows", [way[0].split(" cm")[0] for way in told] == ["Node 0, 25, 150", "Node 50, 25, 150", "Node 50, 25, 200"] and all("Its color now is #006" in way[1] for way in told), f"{told}")
    w.click("Simulate")
    w.click("Layout", seconds=.5)

    from v4.core import looks
    with w.bridge.store.edit("test") as data:
        looks.add(data, "Test drop", [{"pattern": "drop", "seconds": 1.5, "scale": 1500., "thickness": 60., "echo": 0, "background": 0, "colors": [0xFFFFFF]}])
        looks.show(data, "Test drop")
    w.click("Simulate", seconds=1.5)
    w.spin(2, lambda: L.shown and not any(L.raw))

    def drop():
        w.view.rootContext().contextProperty("R").select("")  # a click chooses the desk, and then the handle for its height is where the next one goes
        w.spin(.1)
        w.test.mouseClick(w.view, Q.LeftButton, Q.NoModifier, w.core.QPoint(*map(round, seen(0, -1300, 740))))
    times = rings(w, color, drop, (0, -1250, 1000), (0, -1250, 1500))
    came = [times[times[:, i].argmax(), 0] for i in (1, 2)]
    check("moves", times[:, 1:].max(0).min() > 25 and abs(came[1] - came[0] - .5) <= .1, f"brightest {times[:, 1:].max(0).tolist()}, {came[1] - came[0]:.2f} s apart")
    with w.bridge.store.edit("test") as data:  # for the pictures: closer nodes and a broad ring
        data["mesh"]["room"] = 250
        looks.add(data, "Test ring", [{"pattern": "drop", "seconds": 1.5, "scale": 1500., "thickness": 240., "echo": 0, "background": 0, "colors": [0x00C8FF]}])
        looks.show(data, "Test ring")
    w.key("Escape")  # the desk is chosen now, and has a handle there
    w.spin(3)
    for view, name in (("Perspective", "wave"), ("Front", "wave-front")):
        w.click(view, seconds=1)
        w.test.mouseClick(w.view, Q.LeftButton, Q.NoModifier, w.core.QPoint(*map(round, eye(w, page())(0, -1300, 740))))
        w.key("Escape")  # its handles and its name would lie over the nodes, as would the words at the pointer
        w.test.mouseMove(w.view, w.core.QPoint(700, 20))
        w.spin(.4)
        w.shot(f"room-simulate-{name}")
    with w.bridge.store.edit("test") as data:
        data["mesh"]["room"] = 500
        looks.add(data, "Test wave", [{"pattern": "wave"}])
        looks.show(data, "Test wave")
    w.spin(5)
    w.click("Perspective", seconds=1)
    seen = eye(w, page())
    data, told = picture("room-simulate-rainbow"), np.frombuffer(L.raw, np.uint8).reshape(-1, 3).max(1) > 0
    def around(place):
        u, v = map(round, seen(*place))
        return data[v - 1:v + 2, u - 1:u + 2].reshape(-1, 3)  # exactly there the edge of a nearer one may be
    dark = [place for place in places if np.ptp(around(place), 1).max() <= 60]
    check("spread", told.sum() == 432 and not dark, f"{told.sum()} in the picture of the service, {432 - len(dark)} in the window, not {[(p, around(p).tolist(), color(*p)) for p in dark[:5]]}")
    for view in ("Front", "Top", "Side"):
        w.click(view, seconds=1)
        w.shot(f"room-simulate-rainbow-{view.lower()}")
    w.quiet()


def room_simulate_ways():
    room_simulate(ways=True)


def room_regions():
    """Parts of the room. The desk of 1400 x 800 mm stands in the middle of the back wall of a room of 4000 x 3500 x 2500 mm, 50 mm from
    it, with its top at 740: its middle is at 0, -1300. So what is at x, y on the desk is at x, y - 1300, 740 in the room."""
    import math
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    from v4.core import scene
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    w.click("Room", seconds=1.5)

    def items(item):
        for child in item.childItems():
            yield child
            yield from items(child)
    page = next(i for i in items(w.view.contentItem()) if i.metaObject().className().startswith("RoomPage"))
    seen, Q = eye(w, page), w.core.Qt

    def says(what):
        return any(text == what or text.startswith(what + ", ") for text, *_ in w.controls())

    def read():
        return json.loads((smoke.APP / "looks.json").read_text())

    def saved(name="Region"):
        return read().get("regions", {}).get(name)

    def ends(r):
        return [r["x"] - r["width"] / 2, r["x"] + r["width"] / 2, r["y"] - r["depth"] / 2, r["y"] + r["depth"] / 2, r["z"], r["z"] + r["height"]]

    def near(a, b, by):
        return max(abs(p - q) for p, q in zip(a, b)) <= by

    def steps():
        return len(w.bridge.store.steps["done"])

    def undo(many):
        for _ in range(many):
            w.bridge.undo()
        w.spin(.3)

    def pull(start, end):
        """With Alt, so nothing is pulled to the net."""
        a, b = seen(*start), seen(*end)
        w.drag([(a[0] + (b[0] - a[0]) * i / 10, a[1] + (b[1] - a[1]) * i / 10) for i in range(11)], Q.AltModifier)

    def press(key, how=Q.NoModifier):
        w.test.keyClick(w.view, getattr(Q, "Key_" + key), how)
        w.spin(.1)

    def click(place, how=Q.NoModifier):
        w.test.mouseClick(w.view, Q.LeftButton, how, w.core.QPoint(*map(round, seen(*place))))
        w.spin(.2)
    keys = [(led.points[0][0] - 373, led.points[0][1] + 114 - 1300) for led in scene.BLACKWIDOW_V4.leds]
    pad = [(x - 460, y + 83 - 1300) for x, y in scene.GOLIATHUS.leds[0].points]

    before = steps()
    w.click("Regions", seconds=.5)
    w.click("Add a region", seconds=.5)
    data = read()
    check("add", saved() and ends(saved()) == [-500, 500, -500, 500, 0, 1000] and saved()["on"] == "room" and data["rooms"]["current"] and steps() == before + 1, f"{saved()}, room {data['rooms']['current']!r}, {steps() - before} step")
    w.shot("volumes-new")
    knobs = {name: w.rect(f"{name} Region").center() for name in ("Move", "Turn")} | {way: w.rect(f"Move {way}: Region").center() for way in ("to the right or left", "toward you or away", "up or down")}
    u, v = seen(0, 0, 1000)
    knobs |= {"name": w.core.QPointF(u, v - 27), "upper": w.core.QPointF(u, v)}
    apart = min((math.dist((p.x(), p.y()), (q.x(), q.y())), a, b) for (a, p), (b, q) in itertools.combinations(knobs.items(), 2) if {a, b} != {"name", "upper"})
    check("clear", apart[0] >= 24, f"the nearest two handles are {apart[0]:.0f} pixels apart: {apart[1:]}")

    from v4.core import looks
    L, before = w.view.rootContext().contextProperty("L"), steps()
    w.click("Effect only here: No effect of its own")
    w.click("One color", last=True, seconds=.5)
    with w.bridge.store.edit("test") as data:
        next(one for one in looks.find(data, w.bridge.current)["layers"] if one.get("lights") == [{"region": "Region"}])["colors"] = [0xFF0000]
    w.click("Simulate", seconds=.5)
    def lit():
        return [tuple(L.raw[i:i + 3]) for i in range(0, len(L.raw), 3)]
    places = [(x, y, z) for z in range(0, 2501, 500) for y in range(-1750, 1751, 500) for x in range(-2000, 2001, 500)]
    inside = [abs(x) <= 500 and abs(y) <= 500 and z <= 1000 for x, y, z in places]
    right = w.spin(8, lambda: lit() == [(255, 0, 0) if one else ICE for one in inside])
    w.shot("volumes-simulate")
    check("nodes", right and sum(inside) == 18, f"{sum(inside)} nodes in it by hand; {sum(color == (255, 0, 0) for color in lit())} are red, {sum(color == ICE for color in lit())} Ice Blue")
    w.click("Simulate")
    undo(steps() - before)

    corner = "Front right corner, upper end of Region"
    r, before = w.rect(corner), steps()
    off = math.dist((r.x() + r.width() / 2, r.y() + r.height() / 2), seen(500, 500, 1000))
    found = []
    pull((500, 500, 1000), (900, 800, 1000))
    found.append((ends(saved()), [-500, 900, -500, 800, 0, 1000]))
    pull((200, 150, 1000), (200, 150, 1400))
    found.append((ends(saved()), [-500, 900, -500, 800, 0, 1400]))
    tip = w.rect("Move up or down: Region").center()  # the end of an arrow from the middle
    long = min(range(0, 3000, 2), key=lambda far: math.dist((tip.x(), tip.y()), seen(200, 150, 700 + far)))
    pull((200, 150, 700 + long), (200, 150, 700 + long + 300))
    found.append((ends(saved()), [-500, 900, -500, 800, 300, 1700]))
    pull((200, 150, 1000), (200 - 600, 150 - 250, 1000))
    found.append((ends(saved()), [-1100, 300, -750, 550, 300, 1700]))
    many = steps() - before
    w.shot("volumes-moved")
    undo(4)
    check("pull", off < 1.5 and all(near(*pair, 10) for pair in found) and many == 4 and ends(saved()) == [-500, 500, -500, 500, 0, 1000],
          f"the corner {off:.1f} pixels off; {[[round(v) for v in got] for got, _ in found]}, {many} steps")

    w.reach("Move Region")
    before = steps()
    press("Right"), press("Right", Q.ShiftModifier), press("PageUp"), press("Up")
    keyed = ends(saved())
    assert w.reach("Upper side of Region", back=True)
    press("PageDown", Q.ShiftModifier)
    low = ends(saved())
    undo(steps() - before)
    check("keys", keyed == [1, 1001, -501, 499, 1, 1001] and low == [1, 1001, -501, 499, 1, 501], f"{keyed}, then {low}")

    # From -700 to -200 on the desk, as deep as it is, and from 700 to 900 above the floor
    for field, text in (("Width of the region in cm", "50"), ("Depth of the region in cm", "80"), ("Height of the region in cm", "20"), ("To the right in cm", "-45"), ("Toward you in cm", "-130"), ("Above the floor in cm", "70")):
        w.write(field, text)
    here = {(led.row, led.column + (led.row < 6)) for led, (x, _) in zip(scene.BLACKWIDOW_V4.leds, keys) if -700 <= x <= -200}
    others = {(led.row, led.column + (led.row < 6)) for led in scene.BLACKWIDOW_V4.leds} - here
    typed, part = ends(saved()) == [-700, -200, -1700, -900, 700, 900], says(f"BlackWidow V4: {len(here)} of 132")
    out = any(text.startswith("Goliathus Extended Chroma stays out") for text, *_ in w.controls())
    w.click("Effect only here: No effect of its own")
    w.click("One color", last=True, seconds=.8)
    layer = says("One color 2, Region, layer 1 from the top")
    red = w.bridge.undoText
    with w.bridge.store.edit("test") as data:
        look = looks.find(data, w.bridge.current)
        next(one for one in look["layers"] if one.get("lights") == [{"region": "Region"}])["colors"] = [0xFF0000]
    only = w.spin(5, lambda: all(lights.frame("keyboard")[at] == (255, 0, 0) for at in here)) and all(lights.frame("keyboard")[at] == ICE for at in others) and lights.all("pad", ICE)
    w.shot("volumes-effect")
    w.write("Above the floor in cm", "80")  # now it begins above the lights
    over = w.spin(5, lambda: lights.all("keyboard", ICE)) and says("No light lies in it")
    check("effect", typed and part and out and only and layer and over, f"typed {typed}, {len(here)} of 132 keys by hand {part}, pad stays out {out}, only there {only}, {red!r}, layer {layer}, none above them {over}")

    w.key("Escape"), w.key("Escape")
    w.click("Draw a box on the floor", seconds=.6)
    w.drag([seen(-1490 + 980 * i / 10, 240 + 1020 * i / 10, 0) for i in range(11)])  # near the net, which is at -1500, -500 and 250, 1250
    drawn = saved("Region 2")
    w.shot("volumes-drawn")
    w.click("Draw one corner by corner on the floor")
    for x, y in ((600, 100), (1500, 100), (1500, 900), (600, 100)):
        click((x, y, 0), Q.AltModifier)
    three = saved("Region 3")
    corners = sorted((round(three["x"] + x), round(three["y"] + y)) for x, y in three["points"]) if three else []
    check("draw", drawn and near(ends(drawn), [-1500, -500, 250, 1250, 0, 1000], .1) and len(corners) == 3 and all(any(near(corner, one, 12) for one in corners) for corner in ((600, 100), (1500, 100), (1500, 900))), f"{drawn and ends(drawn)}, {corners}")

    w.click("Front", seconds=.8)
    w.reach("Region Region 2")
    w.key("Return")
    w.shot("volumes-front")
    pull((-1500, 1250, 1000), (-1800, 1250, 1500))
    got = ends(saved("Region 2"))
    undo(1)
    check("front", near(got, [-1800, -500, 250, 1250, 0, 1500], 10), f"seen from the front a corner takes the height along: {[round(v) for v in got]}")
    w.click("Perspective", seconds=.8)
    w.shot("volumes-three")

    w.reach("Region Region 3")
    w.key("Tab"), w.key("Return")
    w.spin(.3)
    alone = [says("Only Region 3 is shown"), says("Show everything again"), [one["name"] for one in w.view.rootContext().contextProperty("V").property("list") if one["shown"]] == ["Region 3"]]
    w.shot("volumes-alone")
    w.click("Show everything again", last=True)
    w.click("Hide Desk", seconds=.5)
    hidden = says("Show Desk")
    w.shot("volumes-hidden")
    w.click("Show Desk")
    check("alone", all(alone) and hidden and lights.all("pad", ICE), f"{alone}, desk hidden {hidden}")

    w.click("Mesh", seconds=.6)
    taken = {(int((x + 2000) / 500 + .5), int((y + 1750) / 500 + .5), int(740 / 500 + .5)) for x, y in [*keys, *pad]}
    first = says(f"{len(taken)} of 432 nodes have a light")
    w.shot("volumes-net")
    click((1500, 1250, 0))
    one = says("1 node chosen, 0 with a light")
    press("Left", Q.ShiftModifier), press("PageUp", Q.ShiftModifier)
    several = says("3 nodes chosen, 0 with a light")
    w.shot("volumes-nodes")
    w.click("Make a region")
    made = next((ends(r) for name, r in read()["regions"].items() if name not in ("Region", "Region 2", "Region 3")), None)
    w.click("Mesh", seconds=.5)
    w.write("Spacing of the mesh in cm", "10")
    w.spin(.5)
    fine = any(text.endswith(" of 38376 nodes have a light") for text, *_ in w.controls())
    w.shot("volumes-fine")
    undo(1)
    check("net", first and one and several and made == [750, 1750, 1000, 1500, 0, 750] and fine, f"{len(taken)} with a light by hand {first}, one {one}, three {several}, {made}, 41 x 36 x 26 {fine}")

    sent = []
    w.bridge.presses.send = lambda place, on_desk: sent.append(place)
    w.click("Preview", seconds=.8)
    bare = not any(text.startswith(("In the list", "In the scene", "Region ", "Effect to add", "Add: ")) for text, *_ in w.controls())
    w.shot("volumes-preview")
    click((600, -1300 + 250, 740))
    w.key("Escape")
    w.spin(.3)
    check("preview", bare and len(sent) == 1 and near(sent[0], (600, 250, 0), 5) and says("Add: Chair"), f"bare {bare}, a wave at {sent}")
    w.quiet()


def pieces():
    """A strip whose controller has a table of 14 pieces. 4350 mm with 50 mm between chips are 87 chips; one color for all of them
    is 87 chips of 0, 38, 115 (Ice Blue as light) in the table; one slot ends it, so its page says 13 and nothing about one color."""
    w, *_ = strip_window(None, "pieces")
    log = smoke.TMP / "strip.log"
    lay_strip(w, 900)
    w.reach("Distance between chips in mm")
    w.write("Distance between chips in mm", "50")
    came = w.spin(15, lambda: "\n99 1 87 0 38 115 " in log.read_text())
    w.click("Gear", seconds=.6)
    w.click("Open SP548E", seconds=.8)
    said = [t for t, *_ in w.controls() if "controller shows" in t]
    w.click("Place and hardware")
    w.click("Strip and supply")
    said += [t for t, *_ in w.controls() if "different color" in t]
    w.shot("pieces")
    check("pieces", came and said == ["It can show 13 stretches of different color at the same time, so fine patterns come out coarser."], f"{said}, {log.read_text().splitlines()[-1][:60]}")
    w.quiet()


def room_strip():
    """A strip under a desk of 1200 x 900 that starts at 300, 415 of the desk and runs clockwise. Of its 4350 mm, 865 lead to the front left
    corner, 830 to the back, 1130 to the right, 830 to the front, and 695 are left: it ends at 565 - 695 = -130, 415. The desk stands
    50 mm from the wall at -1750, so its middle is at 0, -1250, and the strip hangs 20 mm below a top of 25 mm at 740 mm."""
    w, *_ = strip_window()
    lay_strip(w, 900)
    w.click("Room", seconds=1.5)
    items = [w.view.contentItem()]
    page = next(i for i in items if items.extend(i.childItems()) or i.metaObject().className().startswith("RoomPage"))
    seen = eye(w, page)

    def off(name, *place):
        middle = w.rect(name).center()
        return max(abs(a - b) for a, b in zip((middle.x(), middle.y()), seen(*place)))

    def marks():
        return [text for text, *_ in w.controls() if text.startswith(("Start of", "End of"))]
    before = marks()
    at = w.core.QPoint(*map(round, seen(0, -1250, 740)))
    w.test.mouseMove(w.view, at)
    w.spin(.4)
    w.shot("room-strip")
    far = off("Start of SP548E", 300, -835, 695), off("End of SP548E", -130, -835, 695)
    check("pointed", before == [] and max(far) < 2, f"{far} px off, before {before}")
    w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, at)
    w.spin(.3)
    w.click("Turn right by 90 degrees")
    w.spin(.6)
    data = json.loads((smoke.APP / "looks.json").read_text())["rooms"]
    x, y = next((t["x"], t["y"]) for t in data["rooms"][data["current"]]["things"] if t["kind"] == "desk")
    w.shot("room-strip-turned")
    far = off("Start of SP548E", x - 415, y + 300, 695), off("End of SP548E", x - 415, y - 130, 695)
    check("turned", max(far) < 2, f"{far} px off, the desk at {x}, {y}")
    w.quiet()


def wish():
    """A color for a wall. What must come true whatever the room is: for a red wall no light may give any green or blue, for a blue
    one no red, the picture shows the wall in that color, and the profile shown before is the same as ever after an undo."""
    from base64 import b64decode
    import numpy as np
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    w.click("Room", seconds=2)
    items = [w.view.contentItem()]
    page = next(i for i in items if items.extend(i.childItems()) or i.metaObject().className().startswith("RoomPage"))
    page.setProperty("work", 0.)
    seen, file = eye(w, page), smoke.APP / "looks.json"

    def most():
        """The most red, green and blue that any light gets."""
        return np.concatenate([np.frombuffer(b64decode(c), np.uint8).reshape(-1, 3) for c in w.bridge.frame["colors"].values()]).max(0).tolist()

    def ask(wall, color):
        w.reach("Light on: " + wall)
        w.key("Space")
        w.write("Color as a number", color)
        w.key("Escape")
        w.spin(1.5)
        return most()

    def wall():
        image, (a, b) = w.view.grabWindow().convertToFormat(w.gui.QImage.Format_RGB888), seen(0, -1749, 1100)
        data = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
        return data[round(b) - 12:round(b) + 12, 3 * round(a) - 36:3 * round(a) + 36].reshape(-1, 3).mean(0).round().tolist()
    before = json.loads(file.read_text())
    red = ask("Back wall", "#FF0000")
    now, picture = json.loads(file.read_text()), wall()
    w.shot("wish-red")
    kept = next(l for l in before["looks"] if l["name"] == "Ice Blue") == next(l for l in now["looks"] if l["name"] == "Ice Blue")
    check("red", red[0] > 100 and red[1:] == [0, 0] and picture[0] > 20 and max(picture[1:]) < picture[0] / 5 and kept and now["showing"]["look"] == "Room light",
          f"brightest {red}, the wall in the picture {picture}, Ice Blue kept {kept}, shown {now['showing']['look']}")
    both = ask("Left wall", "#0000FF")
    w.shot("wish-both")
    now = json.loads(file.read_text())
    look = next(l for l in now["looks"] if l["name"] == "Room light")
    check("both", both[1] == 0 and both[0] > 0 and both[2] > 0 and look["wanted"]["faces"] == {"back": 0xFF0000, "left": 0x0000FF} and len(now["looks"]) == len(before["looks"]) + 1,
          f"brightest {both}, {look['wanted']}")
    w.reach("Light on: Back wall")
    w.key("Space")
    w.click("Remove", seconds=1.5)
    blue = most()
    for _ in range(3):
        w.click(f"Undo: {w.bridge.undoText}")
    now = json.loads(file.read_text())
    back = w.spin(5, lambda: lights.all("keyboard", ICE))
    check("undo", blue[:2] == [0, 0] and blue[2] > 100 and now["showing"]["look"] == "Ice Blue" and now["looks"] == before["looks"] and back, f"only the left wall: {blue}, then {now['showing']['look']}")
    w.bridge.setMode("1532:0287", "own")
    ask("Ceiling", "#00FF00")
    used = {part["device"] for look in json.loads(file.read_text())["looks"] if "wanted" in look for layer in look["layers"] for part in layer["lights"]}
    check("apart", used and "1532:0287" not in used, f"with the keyboard on its own, the profile lights {len(used)} other devices")
    w.quiet()


def profile_sizes():
    sizes("profiles")


def following_sizes():
    sizes("following")


def timing_sizes():
    sizes("timing")


def desk_sizes():
    sizes("desk")


def room_sizes():
    sizes("room")


def scene_sizes():
    sizes("scene")


def calibration_sizes():
    sizes("calibration")


def tester_sizes():
    sizes("tester")


def pad_sizes():
    sizes("pad")


def profiles():
    """The Profiles page. Known answers: Ice Blue has the hue 220.2 of "looks" in small too; a ready-made profile is taken once and not twice;
    what was saved to a file, deleted and loaded has the same effects as before; saving over it with no room left (100 bytes) says so and
    leaves the old file to the byte and nothing beside it; the pictures take at most 8 ms of a tick, and one
    more that had begun, so the median is at most 12 ms with the ten water and nature ones in view."""
    import statistics
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now)
    from v4.engine import samples
    P, file = next(c for c in w.bridge.children() if type(c).__name__ == "Profiles"), smoke.APP / "looks.json"

    def saved():
        return json.loads(file.read_text())

    def names():
        return [one["name"] for one in P.property("mine")]
    w.click("All profiles, and ready-made ones", seconds=1.5)
    w.shot("profiles-mine")
    found = hues(w, w.rect("Ice Blue"))
    check("small", len(found) and abs(statistics.median(found) - 220.2) < 2, f"hue {statistics.median(found) if len(found) else None} of Ice Blue in its tile")
    before = saved()
    w.click(f"Ready-made, {len(samples.SAMPLES)}", seconds=1)
    w.shot("profiles-ready")
    w.click("Nature", seconds=1)
    took, tick = [], w.bridge.tick

    def timed():
        begin = time.perf_counter()
        tick()
        took.append(1000 * (time.perf_counter() - begin))
    for _ in range(90):
        timed()
        w.spin(.02)
    w.shot("profiles-nature")
    check("time", statistics.median(took) <= 12, f"a tick with {len(w.bridge.rows)} pictures takes {statistics.median(took):.1f} ms, at most {max(took):.1f}")
    w.click("Calm")
    w.click("Slow Tide", seconds=1)
    first = saved()
    w.click("Slow Tide", seconds=1)
    second = saved()
    check("take", first["showing"]["look"] == "Slow Tide" and len(first["looks"]) == len(before["looks"]) + 1 == len(second["looks"]) and second["looks"] == first["looks"],
          f"{len(before['looks'])} profiles, then {len(first['looks'])} and {len(second['looks'])}, showing {first['showing']['look']}")
    w.click(next(t for t, *_ in w.controls() if t.startswith("Yours, ")), seconds=.6)
    w.write("Name of the profile", "Evening")
    w.click("Favorite")
    star = names()[0] == "Evening"
    w.click("Favorite")
    w.click("Earlier in the list")
    order = names()
    w.reach("Tempo of all its effects")
    w.key("Right")
    w.spin(.3)
    look = next(l for l in saved()["looks"] if l["name"] == "Evening")
    check("change", star and order.index("Evening") == len(order) - 2 and look["tempo"] == 1.05 and saved()["showing"]["look"] == "Evening",
          f"a favorite is first {star}, then place {order.index('Evening') + 1} of {len(order)}, tempo {look['tempo']}")
    path = smoke.TMP / "evening.json"
    P.save(w.core.QUrl.fromLocalFile(str(path)))
    good = path.read_bytes()
    limit = resource.getrlimit(resource.RLIMIT_FSIZE)
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (100, limit[1]))
    try:
        P.save(w.core.QUrl.fromLocalFile(str(path)))
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, limit)
    check("full", path.read_bytes() == good and "Could not save" in w.bridge.message and [f.name for f in path.parent.glob("evening.json*")] == ["evening.json"],
          f"{len(good)} bytes stay {len(path.read_bytes())}, {w.bridge.message!r}")
    w.click("Delete it")
    gone = "Evening" not in names()
    P.load(w.core.QUrl.fromLocalFile(str(path)))
    w.spin(.3)
    again = next(l for l in saved()["looks"] if l["name"] == "Evening")
    strip = lambda look: ([{**layer, "id": 0} for layer in look["layers"]], look["tempo"])  # noqa: E731
    check("file", gone and strip(again) == strip(look) and w.bridge.message == "Loaded Evening", f"deleted {gone}, then {w.bridge.message!r}")
    path.write_text("{}")
    P.load(w.core.QUrl.fromLocalFile(str(path)))
    bad = w.bridge.message
    w.write("Search for a profile", "ice bl")
    left = [t for t, r, *_ in w.controls() if t in names() and r == w.gui.QAccessible.Button]
    w.shot("profiles-search")
    check("search", left == ["Ice Blue"] and "no profiles" in bad, f"{left}; an empty file: {bad!r}")
    w.quiet()


def surprises():
    """What a new user stumbled over: a change stays where it was made, nothing is lost by trying things, and the window names what shows."""
    lights = Bytes()
    display()
    w = Window()
    w.spin(8, lambda: lights.frame("pad"))
    file, P, S = smoke.APP / "looks.json", w.view.rootContext().contextProperty("P"), w.view.rootContext().contextProperty("S")
    pad, board = (next(id for id in w.bridge.devices if part in w.bridge.name(id)) for part in ("Goliathus", "BlackWidow"))

    def data():
        return json.loads(file.read_text())

    def names():
        return [l["name"] for l in data()["looks"]]

    def look(name):
        return next((l for l in data()["looks"] if l["name"] == name), None)

    def said(part):
        return any(part in text for text, *_ in w.controls())
    first, ember = names(), look("Ember")
    w.bridge.open(pad)
    w.bridge.setMode(pad, "own")
    w.spin(.4)
    w.click(next(t for t, *_ in w.controls() if t.startswith("Profile of ")))
    w.click("Ember", last=True)
    given = data()["devices"][pad]["look"]
    w.click("Ice colors")
    w.shot("surprises-own")
    mine = look(given)["layers"][0].get("colors")
    alone = not said("also show on")
    check("copy", alone and given.startswith("Ember (") and mine and look("Ember") == ember, f"the mat got {given!r} with {mine}; Ember itself {'stayed' if look('Ember') == ember else 'changed'}")
    w.bridge.setMode(pad, "flow")
    kept = look(given) is not None
    w.bridge.setMode(board, "own")
    trial = data()["devices"][board]["look"]
    w.bridge.setMode(board, "flow")
    check("tidy", kept and trial and look(trial) is None and [n for n in names() if n != given] == first, f"the changed copy stays {kept}; {trial!r} was never changed and goes")

    w.bridge.show("Synced Rainbow")
    w.bridge.open(board)
    w.spin(.4)
    shared = said("Changes here also show on")
    w.shot("surprises-shared")
    w.bridge.open("")
    check("shared", shared, "the page of a device says which others change too")

    w.click("All profiles, and ready-made ones", seconds=.6)
    before = len(names())
    for name in ("Total Eclipse", "Lighthouse", "Two Tides"):
        P.take(name)
    check("taken", len(names()) == before + 1 and names()[-1] == "Two Tides", f"three were looked at, {len(names()) - before} more")
    P.setTempo(150, "")
    P.take("Lighthouse")
    check("changed", {"Two Tides", "Lighthouse"} <= set(names()), "one that was changed stays")

    w.bridge.setProfileOf(pad, "Lighthouse")
    w.bridge.show(data()["devices"][pad]["look"])
    w.spin(.5)
    there, gone = names(), w.bridge.current
    w.click("Delete it", seconds=.05)
    w.click("Delete it")
    told = said(f"{gone} is deleted. Undo brings it back")
    w.shot("surprises-deleted")
    check("delete", len(names()) == len(there) - 1 and told and data()["devices"][pad]["mode"] == "flow", f"two quick clicks took {len(there) - len(names())}, said so {told}, the mat is {data()['devices'][pad]['mode']}")
    w.bridge.quiet()
    w.spin(.3)
    still = w.rect("Delete it")
    P.rename("Ember")
    w.spin(.3)
    where = [r for t, _, r, _ in w.controls() if "already" in t]
    delete = w.rect("Delete it")
    w.click("Gear", seconds=.6)
    check("refused", where and where[0].bottom() < w.view.height() and delete == still and not said("already"), f"the reason stands at {where}, moves no button, and is gone on the next page")

    P.star(True)
    shown = w.bridge.current
    w.bridge.step(1)
    check("favorite", w.bridge.current != shown, "with a single favorite Next goes through all profiles")

    w.bridge.show("Synced Rainbow")
    w.click("All profiles, and ready-made ones", seconds=.6)
    w.click("Change its effects", seconds=.6)
    w.bridge.setColors(["#FF0000", "#00FF00", "#0000FF"], "")
    w.click("Change the chosen one")
    w.focus("Drift")
    w.click("Drift")
    layer = look("Synced Rainbow")["layers"][0]
    check("colors", layer["pattern"] == "drift" and layer.get("colors") == [0xFF0000, 0x00FF00, 0x0000FF], f"{layer}")
    S.remove(layer["id"])
    w.spin(.3)
    w.focus("Wave")
    w.click("Wave")
    check("empty", [l["pattern"] for l in look("Synced Rainbow")["layers"]] == ["wave"], "with nothing to change a click adds the effect")
    w.bridge.setMode(pad, "own")
    w.spin(.3)
    own = [(t, face.state().disabled) for t, role, _, face in w.controls() if t.startswith("Wave on Goliathus")]
    w.shot("surprises-studio")
    check("own", own and own[0][1], f"{own}: the switch of a device on its own is off limits in the Studio")
    w.bridge.setMode(pad, "flow")

    w.click("Desk", seconds=.6)
    w.bridge.gear.emit()
    K = w.view.rootContext().contextProperty("K")
    K.select([pad], "only")
    K.setOn(False)
    w.click("Gear", seconds=.6)
    w.spin(3, lambda: said("Switched off on the Desk"))
    dark, count = said("Switched off on the Desk"), w.bridge.property("status")["text"]
    w.shot("surprises-dark")
    w.click("Switch it on")
    check("dark", dark and count.startswith("1 device lit") and w.spin(4, lambda: w.bridge.property("status")["text"].startswith("2 devices lit")), f"{count!r}, then {w.bridge.property('status')['text']!r}")

    w.bridge.setBrightness(0, False)
    w.spin(.3)
    none = w.bridge.property("status")["text"]
    w.bridge.undo()
    check("none", none == "The brightness is at 0 %", none)
    small = w.bridge._preview("effect/cursor")
    lit = min((small.draw(i / 30).max(axis=1) > .4).sum() for i in range(15, 300))  # the mousepad is one light, so more than that is on the keyboard
    S.add("cursor")
    apart = w.bridge._look()["layers"][-1].get("spread")
    w.bridge.undo()
    check("cursor", lit >= 4 and apart == 1, f"its preview has at least {lit} lights in every moment of 10 s, and it is laid on {'each device' if apart else 'the whole desk'}")

    def focused():
        """The innermost, as the page around it says so too, without a name, if a screen reader could be there."""
        return next((text for text, _, _, face in reversed(w.controls()) if face.state().focused and text), "")
    trail = []  # said if it fails

    def note(step):
        item = w.view.activeFocusItem()
        trail.append((step, focused(), w.bridge.page.get("id"), "active" if w.view.isActive() else "not active", item and (item.metaObject().className(), round(item.width()), round(item.height())),
                      [(one["name"], one["lit"], one["state"]) for one in w.bridge.devicesFound], w.view.rootObject().property("place"), w.view.rootObject().property("last")))
    note("before")
    w.focus("Open BlackWidow V4")
    note("focus")
    w.key("Return")
    note("Return")
    w.spin(.4)
    opened = w.bridge.page["id"] == board
    note("then")
    w.key("Escape")
    note("Escape")
    w.spin(.4)
    note("then")
    card = focused()
    without = w.hanging(focused)  # no lights are known then, so their cards go
    w.spin(3, lambda: focused() == card)
    again = focused()
    w.click("All profiles, and ready-made ones", seconds=.6)
    w.click("Change its effects", seconds=.6)
    S.add("plasma")
    S.add("spiral")
    w.spin(.3)
    w.focus("Spiral")
    w.key("Delete")
    w.spin(.3)
    row = focused()
    while w.bridge.undoText:  # to the first step
        w.focus(f"Undo: {w.bridge.undoText}")
        w.key("Return")
        w.spin(.05)
    w.spin(.3)
    good = bool(opened and card == "Open BlackWidow V4" and without != card and again == card and row.startswith("Plasma") and focused())
    check("focus", good, f"back from a device on {card!r}, while the service hangs on {without!r} and then on {again!r}, after Delete on {row!r}, after the last Undo on {focused()!r}" + ("" if good else f"; {trail}"))
    w.quiet()

    # Ice Blue was made a wave before the app remembered how a profile was: there is nothing kept to go back to, but it came with the app
    looks_ = w.bridge.store.data["looks"]
    looks_[:] = [{**{key: value for key, value in one.items() if key != "default"}, "layers": [{"id": 1, "pattern": "wave"}]} if one["name"] == "Ice Blue" else one for one in looks_]
    w.bridge.show("Ice Blue")
    w.click("Gear", seconds=.6)
    w.click("Open BlackWidow V4", seconds=.8)
    w.shot("surprises-reset")
    w.click("Reset to default", seconds=.5)
    ice = next(one for one in w.bridge.store.data["looks"] if one["name"] == "Ice Blue")["layers"]
    check("reset", [(one["pattern"], one.get("colors")) for one in ice] == [("sync", [0x006CB3])] and not w.bridge.page["resettable"], ice)


def studio():
    """The Studio. Known answers are the bytes that the simulated devices get: with Ice Blue alone 006CB3, with one white color over it
    another color on each device that it is on, and 006CB3 wherever that layer is not on, is hidden, is below or only shows when idle.
    Its layers in looks.json are in the order in which the page lists them, from below, and as many Undos as steps bring back
    the file as it was. A message stands in the panel at the right, beside what it is about."""
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and lights.all("pad", ICE))
    file, steps = smoke.APP / "looks.json", []

    def layers():
        return next(l for l in json.loads(file.read_text())["looks"] if l["name"] == "Ice Blue")["layers"]

    def both(keyboard, pad):
        """Whether each of the two gets Ice Blue, or else white: the same amount of all three, at most one apart."""
        def right(name, ice):
            found = set(lights.frame(name).values())
            return found == {ICE} if ice else bool(found) and all(max(c) - min(c) < 2 and min(c) > 100 for c in found)
        return w.spin(4, lambda: right("keyboard", keyboard) and right("pad", pad))

    def do(*names, **more):
        for name in names:
            before = file.read_bytes()
            w.click(name, **more)
            steps.append(file.read_bytes() != before)
    began = json.loads(file.read_text())["looks"]
    w.click("All profiles, and ready-made ones", seconds=1)
    w.click("Change its effects", seconds=1)
    w.shot("studio")
    lost = [e["label"] for e in w.bridge.property("effects") if e["group"] == "More"]
    labels = [e["label"] for e in w.bridge.property("effects") if not e["reacts"]]
    tile = [face for text, role, _, face in w.controls() if text == labels[0] and role == w.gui.QAccessible.Button][-1]  # the first, whichever group stands there
    tile.object().forceActiveFocus(w.core.Qt.TabFocusReason)
    seen = []
    for key in ("Right", "End", "Home", "Down", "Up", "S"):
        w.key(key)
        seen.append(next(text.split(", ")[0] for text, _, _, face in w.controls() if face.state().focused))
    w.key("Home")
    w.key("Tab")
    beyond = next((text for text, _, _, face in w.controls() if face.state().focused), "")
    check("arrows", not lost and seen[0] == labels[1] and seen[1] == labels[-1] and seen[2] == seen[4] == labels[0] and seen[3] not in labels[:2] and seen[5][0] == "S"
          and beyond.split(", ")[0] not in labels, f"{seen}, then Tab leaves for {beyond!r}; in no group: {lost}")
    first = both(True, True)
    do("One color", last=True)  # the tile; Ice Blue itself is one color too, so the two get numbers
    order = [l["pattern"] for l in layers()]
    check("add", first and both(False, False) and len(layers()) == 2 and w.bridge.chosen["label"] == "One color 2", f"{order}, chosen {w.bridge.chosen['label']}")
    w.shot("studio-two")
    name = "One color 2 on Goliathus Extended Chroma"
    do(name)
    away = both(False, True)
    do(name)
    check("devices", away and both(False, False) and "lights" not in layers()[1], f"away from the mat {away}, then everywhere again without a list of devices: {layers()[1]}")
    do("Hide One color 2")
    hidden = both(True, True)
    do("Show One color 2")
    check("hide", hidden and both(False, False), f"hidden {hidden}")
    rows = [r for t, role, r, _ in w.controls() if role == w.gui.QAccessible.ListItem and "from the top" in t]
    x = rows[0].x() + 60
    w.drag([(x, rows[0].center().y()), (x, rows[0].center().y() + 12), (x, rows[1].center().y())])
    steps.append(True)
    below = both(True, True)
    ids = [l["id"] for l in layers()]
    w.reach("One color 1")
    w.test.keyClick(w.view, w.core.Qt.Key_Down, w.core.Qt.ShiftModifier)
    w.spin(.3)
    steps.append(True)
    check("order", below and both(False, False) and ids == [l["id"] for l in layers()][::-1], f"dragged below {below}; layers {ids}, after Shift and Down on the top one {[l['id'] for l in layers()]}")
    do("When idle")
    idle = both(True, True)
    do("Always")
    check("when", idle and both(False, False), f"only when idle {idle}")
    do("Copy One color 2")
    three = len(layers())
    do("Remove One color 3")
    w.click("Change the chosen one")
    was = layers()[1]
    w.focus("Wave")  # which scrolls to it, as the tabs above went to the end of the list
    do("Wave")
    now = layers()[1]
    check("change", three == 3 and len(layers()) == 2 and now["pattern"] == "wave" and now["id"] == was["id"] and w.bridge.chosen["pattern"] == "wave", f"{three} with a copy; {was} became {now}")
    w.bridge.say("A look has at most 16 layers.")
    w.spin(.3)
    line = next(item for item in texts(w.view.contentItem()) if item.property("text") == "A look has at most 16 layers.")
    said = line.mapRectToScene(line.boundingRect())
    check("says", said.x() > w.view.width() - 300 and said.bottom() < w.view.height() - 20, f"the message is at {said.x():.0f}, {said.y():.0f}, {said.width():.0f}x{said.height():.0f}")
    do(*[t for t, *_ in w.controls() if t.startswith("Remove ")])
    w.shot("studio-none")
    dark = w.spin(4, lambda: lights.all("keyboard", (0, 0, 0)))
    empty = not layers()
    for _ in steps:
        w.click(f"Undo: {w.bridge.undoText}")
    check("undo", all(steps) and empty and dark and json.loads(file.read_text())["looks"] == began and both(True, True) and w.bridge.chosen["label"] != "",
          f"{len(steps)} steps, each saved {all(steps)}; without effects dark {dark}; all taken back")
    w.key("Escape")
    check("back", any(t.startswith("Yours, ") for t, *_ in w.controls()), "Escape leads to the profiles")
    w.quiet()


def following():
    """An effect that follows a signal, from the switch in Settings to the bytes. Known answers: Ice Blue is 006CB3, and at 60 % of its strength 41 6B (64.8 and
    107.4; at half its blue would be 89.5, which is 89 on one device and 90 on another); a bar shows nothing at 0 and all at 100 (what lies between is in signals_check.py). Other
    programs are kept out until the switch is on, and then a signal that one sends is in the list, under its own words and its name. With a range typed
    from 0 to 200 the 120 is that too. Shown only above 80 it is dark at 50 and lit at 100, and with the 80 changed to 40 lit at 50. The lists open with the
    keyboard. As many Undos as steps bring back the file as it was."""
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and lights.all("pad", ICE))
    from v4.core import ipc
    file = smoke.APP / "looks.json"
    saved = lambda: json.loads(file.read_text())  # noqa: E731
    layer = lambda: next(l for l in saved()["looks"] if l["name"] == "Ice Blue")["layers"][0]  # noqa: E731
    everything = lambda color: w.spin(4, lambda: lights.all("keyboard", color) and lights.all("pad", color))  # noqa: E731

    def send(value):
        return ipc.tell({"do": "signal", "name": "build", "value": value, "label": "The build", "unit": "%", "seconds": 60})

    def pick(name, option):
        found = w.reach(next(text for text, *_ in w.controls() if text.startswith(name + ": ")))
        w.key("Return")
        w.spin(.3)
        w.click(option, last=True)
        return found
    try:
        before = send(0)
    except OSError:
        before = None
    w.click("Settings", seconds=.6)
    w.click("Apps")
    w.shot("following-settings")
    w.click("Let programs on this computer use the lights")
    w.spin(3, (ipc.RUNTIME / ipc.DOOR).exists)
    check("switch", before is None and saved()["app"]["programs"] is True and send(0) == {"ok": True}, f"before: {before}, then {saved()['app']}")
    w.click("All gear")
    began, steps = saved()["looks"], len(w.bridge.store.steps["done"])
    w.click("All profiles, and ready-made ones", seconds=1)
    w.click("Change its effects", seconds=1)
    reached = pick("Signal that it follows", "The build (build)")
    dark = everything((0, 0, 0))
    send(100)
    full = everything(ICE)
    w.shot("following-bar")
    row = [text for text, role, *_ in w.controls() if role == w.gui.QAccessible.ListItem and "from the top" in text]
    check("bar", reached and dark and full and layer().get("signal") == {"name": "build", "as": "bar"} and "follows The build (build)" in row[0], f"with the keyboard {reached}, at 0 dark {dark}, at 100 full {full}, {layer()}, {row}")
    w.click("Strength", last=True)
    send(60)
    part = everything((0, 0x41, 0x6B))
    got = {name: sorted(set(lights.frame(name).values())) for name in ("keyboard", "pad")}
    told = any(text == "Now 60 %" for text, *_ in w.controls())
    w.reach("Full at in %")
    w.write("Full at in %", "200")
    send(120)
    ranged = w.spin(3, lambda: any(text == "Now 120 %" for text, *_ in w.controls())) and everything((0, 0x41, 0x6B))
    check("strength", part and told and ranged and layer()["signal"] == {"name": "build", "as": "strength", "high": 200}, f"at 60 {part} with {got}, said {told}, of 200 {ranged}, {layer()['signal']}")
    pick("Signal that it follows", "Nothing")
    pick("Signal that decides whether it shows", "The build (build)")
    w.reach("Limit in %")
    w.write("Limit in %", "80")
    above = everything(ICE)
    send(50)
    under = everything((0, 0, 0))
    w.shot("following-only")
    w.reach("Limit in %")
    w.write("Limit in %", "40")
    lower = everything(ICE)
    w.reach("Below")
    w.key("Space")
    turned = everything((0, 0, 0))
    check("only", above and under and lower and turned and layer().get("only") == {"name": "build", "below": 40} and "signal" not in layer(), f"100 above 80 {above}, 50 dark {under}, above 40 {lower}, below 40 dark {turned}, {layer()}")
    while len(w.bridge.store.steps["done"]) > steps:
        w.bridge.undo()
    w.spin(.3)
    check("undo", saved()["looks"] == began and everything(ICE), f"as at first {saved()['looks'] == began}")
    w.quiet()


def timing(events=False):
    """An effect that changes by itself, from the lists of the window to the bytes. Known answers: "Over and over" is 2 s with the strength from 0 to 100 % and back, so within
    two rounds the pad is all but dark (at most 2 of 179) and all but full (at least 177). A new moment lies in the middle of the first of two equal gaps, .5 s, and has what is there anyway: 50 %. A
    time beyond the 2 s is refused and changes nothing. A color begins with the one it has. With `events`: by the event "done" of a program a middle of 60 s at 100 % shows from the message on and not before, and with 2 s by a
    key the same, until that key again. An unknown key is refused. Without: "a value" of the processor load from 0 to 100 is a strength of 0 to 100 %, and typed 60 at both ends it is 60 %: 41 6B. As
    many Undos as steps bring back the file as it was."""
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    file = smoke.APP / "looks.json"
    data = json.loads(file.read_text())
    data["app"]["programs"] = True
    file.write_text(json.dumps(data))
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and lights.all("pad", ICE))
    from v4.core import ipc
    saved = lambda: json.loads(file.read_text())  # noqa: E731
    layer = lambda: next(l for l in saved()["looks"] if l["name"] == "Ice Blue")["layers"][0]  # noqa: E731
    line = lambda: layer().get("timeline")  # noqa: E731
    everything = lambda color, seconds=4: w.spin(seconds, lambda: lights.all("keyboard", color) and lights.all("pad", color))  # noqa: E731

    def pick(name, option):
        w.focus(next(text for text, *_ in w.controls() if text.startswith(name + ": ")))
        w.key("Return")
        w.spin(.3)
        at = next(rect for text, _, rect, _ in reversed(w.controls()) if text == option).center()  # not what is called the same and more, as "Color 1, #006cb3"
        w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, at)
        w.spin(.5)

    def type_(field, text):
        w.focus(field)
        w.write(field, text)
    began, steps = saved()["looks"], len(w.bridge.store.steps["done"])
    w.click("All profiles, and ready-made ones", seconds=1)
    w.click("Change its effects", seconds=1)
    if events:
        pick("When it changes by itself", "When a program says so")
        type_("Event called", "done")
        type_("Middle in s", "60")
        pick("Value that changes", "Strength")
        w.focus("Remove this moment")
        w.key("Return")  # what is left is one moment
        type_("Strength at that moment in %", "100")
        dark = everything((0, 0, 0))
        ipc.tell({"do": "event", "name": "other"})
        w.spin(.5)
        still = lights.all("pad", (0, 0, 0))
        ipc.tell({"do": "event", "name": "done"})
        lit = everything(ICE)
        w.shot("timing-event")
        check("event", dark and still and lit and line()["event"] == {"name": "done"}, f"dark before {dark}, by another name {still}, lit {lit}, {line()}")
        type_("Middle in s", "2")
        pick("When it changes by itself", "When a key is pressed")
        type_("Key, empty for any", "hyper")
        unknown = line()["event"] == {"key": ""}
        type_("Key, empty for any", "w")
        pick("What the next one does", "Switch it off")
        def press():
            for what in ("keydown", "keyup"):
                subprocess.run(["xdotool", what, "w"], check=True)
                w.spin(.1)
        dark = everything((0, 0, 0))
        press()
        lit = everything(ICE)
        press()
        off = everything((0, 0, 0))
        w.focus("End at once")
        w.key("Space")
        check("key", unknown and dark and lit and off and (line()["event"], line()["toggle"], line()["leave"]) == ({"key": "W"}, True, "end"), f"unknown refused {unknown}, dark {dark}, pressed {lit}, again {off}, {line()}")
        return w.quiet()
    pick("When it changes by itself", "Over and over")
    seen = []
    w.spin(4.2, lambda: seen.append(max(max(color) for color in lights.frame("pad").values())))
    row = [text for text, role, *_ in w.controls() if role == w.gui.QAccessible.ListItem and "from the top" in text]
    check("breath", min(seen) <= 2 and max(seen) >= 177 and "changes by itself" in row[0] and line()["middle"] == 2, f"blue from {min(seen)} to {max(seen)}, {row}")
    w.focus("Remove this moment")
    w.shot("timing-over")
    w.focus("Add a moment")
    w.key("Return")
    w.spin(.3)
    found = line()["frames"]["opacity"]
    type_("Time of the moment in s", "9")
    same = line()["frames"]["opacity"] == found
    type_("Time of the moment in s", "0.25")
    type_("Strength at that moment in %", "80")
    moved = line()["frames"]["opacity"][1]
    check("moments", [one["at"] for one in found] == [0, .5, 1, 2] and abs(found[1]["value"] - .5) < 1e-3 and same and (moved["at"], moved["value"]) == (.25, .8), f"{found}, too late refused {same}, then {moved}")
    pick("Value that changes", "Color 1")
    w.focus("Add a moment")
    w.key("Return")
    w.spin(.3)
    w.focus("Color 1 at that moment, #006cb3")
    w.shot("timing-color")
    colored = line()["frames"].get("color 1")
    pick("When it changes by itself", "No")
    check("color", colored == [{"at": 0, "value": 0x6CB3}] and "timeline" not in layer(), f"{colored}, then none: {layer()}")
    everything(ICE)
    pick("Signal that it follows", "Processor load")
    w.focus("A value")
    w.key("Space")
    follow = layer().get("follow")
    type_("Strength at the first number in %", "60")
    type_("Strength at the second number in %", "60")
    part = everything((0, 0x41, 0x6B))
    w.shot("timing-follow")
    check("follow", follow == {"opacity": {"name": "cpu", "from": 0, "to": 1}} and part and "signal" not in layer(), f"{follow}, then {layer().get('follow')}, at 60 % {part}")
    while len(w.bridge.store.steps["done"]) > steps:
        w.bridge.undo()
    w.spin(.3)
    check("undo", saved()["looks"] == began and everything(ICE), f"as at first {saved()['looks'] == began}")
    w.quiet()


def timing_events():
    timing(True)


def itself():
    """Profiles that come by themselves, from the side of the Profiles page to the bytes. Ice Blue is set to come while a signal "build" is above 60 and by Ctrl+Alt+P; then another
    one is chosen, and Ice Blue is on all lights 1 s after the signal says 90 and gone after it says 0, then from one press of the keys to the next, and the state
    of the lights says so. The same keys for a second profile, and one letter alone, are refused. While held it is there as long as they are down. An empty field and Never leave no "when"."""
    lights = Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    file = smoke.APP / "looks.json"
    data = json.loads(file.read_text())
    data["app"]["programs"] = True
    file.write_text(json.dumps(data))
    w = Window()
    w.spin(8, lambda: lights.all("keyboard", ICE) and lights.all("pad", ICE))
    from v4.core import ipc
    when = lambda name="Ice Blue": next(l for l in json.loads(file.read_text())["looks"] if l["name"] == name).get("when")  # noqa: E731
    blue = lambda: lights.all("keyboard", ICE) and lights.all("pad", ICE)  # noqa: E731

    def say(value):
        ipc.tell({"do": "signal", "name": "build", "value": value, "seconds": 60})

    def pick(option):
        w.focus(next(text for text, *_ in w.controls() if text.startswith("Signal that brings the profile: ")))
        w.key("Return")
        w.spin(.3)
        w.click(option, last=True, seconds=.2)

    def press(*names, up=True, down=True):
        for what, order in [("keydown", names)] * down + [("keyup", names[::-1])] * up:
            for name in order:
                subprocess.run(["xdotool", what, name], check=True)
            w.spin(.2)
    chord = "Control_L", "Alt_L", "p"
    say(0)
    w.click("All profiles, and ready-made ones", seconds=1)
    pick("build")
    w.focus("Limit that brings the profile")
    w.write("Limit that brings the profile", "60")
    w.focus("Keys that bring the profile")
    w.write("Keys that bring the profile", "p")
    alone = "keys" in when()
    w.write("Keys that bring the profile", "ctrl+alt+p")
    w.shot("itself")
    first = when()
    other = "Synced Rainbow"
    w.bridge.show(other)
    w.spin(1)
    away = not blue()
    w.focus("Keys that bring the profile")
    w.write("Keys that bring the profile", "alt+p+ctrl")
    twice, reason = when(other), w.bridge.message
    check("set", not alone and first == {"only": {"name": "build", "above": 60}, "keys": ["Ctrl", "Alt", "P"]} and away and twice is None and "Ice Blue already" in reason, f"{first}, P alone {alone}, the same keys again {twice}: {reason!r}")
    say(90)
    came = w.spin(5, blue)
    told, named = w.bridge.property("status")["text"], [t for t, *_ in w.controls() if "Ice Blue shows now, as it came by itself" in t]
    say(0)
    went = w.spin(5, lambda: not blue())
    check("condition", came and "Ice Blue, which came by itself" in told and named and went, f"came {came}, {told!r}, {named} under the top bar, went {went}")
    press(*chord)
    on = w.spin(3, blue)
    press(*chord)
    off = w.spin(3, lambda: not blue())
    w.bridge.show("Ice Blue")
    w.spin(.5)
    w.focus("While held")
    w.key("Space")
    w.bridge.show(other)
    w.spin(1, lambda: not blue())
    press(*chord, up=False)
    held = w.spin(3, blue)
    press(*chord, down=False)
    let = w.spin(3, lambda: not blue())
    check("keys", on and off and held and let and when()["hold"] is True, f"on {on}, off {off}, held {held}, let go {let}, {when()}")
    w.bridge.show("Ice Blue")
    w.spin(.5)
    pick("Never")
    w.focus("Keys that bring the profile")  # which marks all of it
    w.key("Backspace")
    w.key("Return")
    check("none", when() is None, f"{when()}")
    w.quiet()


def settings():
    """The settings, and what is known about a device. Known answers: the values in looks.json, the file that starts the app at login, and
    what the simulated keyboard answers: serial number TESTKEYBOARD01 and firmware 1.4. The copied text has the firmware and
    not the serial number, and no file has it. Which apps are open is given here, as nothing manages windows on this display. Devices on a
    battery go off after 10 minutes until the user chooses another time, on its own beside the one for all lights."""
    Bytes()
    display()
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    from v4.system import desktop
    assert desktop.AUTOSTART.is_relative_to(smoke.TMP)  # else this would change how the user's own computer starts
    w.spin(8, lambda: (w.bridge.frame or {}).get("devices"))
    O = next(c for c in w.bridge.children() if type(c).__name__ == "Settings")
    O.focus = lambda: None, lambda: {"firefox", "Blender"}

    def saved():
        return json.loads((smoke.APP / "looks.json").read_text())
    w.click("Settings", seconds=.6)
    w.click("Lights")
    w.shot("settings")
    w.click("15 min")
    # Added with the setting: without a battery there is none, and with one 50 % is chosen until the user chooses another. The buttons are his choices
    from v4.system import battery
    named = lambda: any(name == "25 %" for name, *_ in w.controls())  # noqa: E731
    battery.SUPPLIES = smoke.TMP / "supplies"
    O.changed.emit()
    w.spin(.5)
    without = named()
    for name, kind in (("AC", "Mains"), ("BAT0", "Battery")):
        (battery.SUPPLIES / name).mkdir(parents=True)
        (battery.SUPPLIES / name / "type").write_text(kind + "\n")
    O.changed.emit()
    w.spin(.5)
    there, usual = named(), O.all["battery"]
    w.shot("settings-battery")
    w.click("25 %")
    check("battery", not without and there and usual == 50 and saved()["app"].get("battery") == 25, f"without one {without}, with one {there}, {usual} %, then {saved()['app']}")
    w.click("Speed over the desk", .99)
    speed = saved()["change"]["speed"]
    w.click("Another profile spreads over the desk")
    data = saved()
    check("lights", data["app"]["idle_minutes"] == 15 and speed == 10000 and data["change"]["spread"] is False, f"{data['app']}, {speed} mm/s, then {data['change']}")
    usual = O.property("all")["rest"]
    w.click("Not sooner")
    check("rest", usual == 10 and "battery_minutes" not in data["app"] and saved()["app"]["battery_minutes"] == 0 == O.property("all")["rest"] and saved()["app"]["idle_minutes"] == 15,
          f"{usual} minutes at first, then {saved()['app']}")
    w.click("General")
    w.click("Light everything when I sign in")
    there = desktop.AUTOSTART.exists() and "--service" in desktop.AUTOSTART.read_text()
    w.click("Light everything when I sign in")
    check("login", there and not desktop.AUTOSTART.exists(), f"written {there}, then there {desktop.AUTOSTART.exists()}")
    w.click("Apps")
    w.click("Add an app that is open: Choose an app that is open")
    w.click("firefox")
    first = saved()["rules"]
    w.click("Profile for firefox: Ice Blue")
    w.click("Ember")
    second = saved()["rules"]
    w.shot("settings-rule")
    w.click("No rule for firefox")
    check("rule", first == {"firefox": {"look": "Ice Blue"}} and second == {"firefox": {"look": "Ember"}} and saved()["rules"] == {}, f"{first}, {second}, {saved()['rules']}")
    w.key("Escape")
    w.click("Open BlackWidow V4", seconds=.6)
    w.click("What is known about BlackWidow V4", seconds=.6)
    w.shot("facts")
    said = [text for text, *_ in w.controls()]
    w.click("Copy without serial number")
    text = w.gui.QGuiApplication.clipboard().text()
    files = [str(f) for f in [*smoke.APP.glob("*.json"), smoke.APP / "status.log"] if f.exists() and "TESTKEYBOARD01" in f.read_text(errors="replace")]
    check("facts", "Serial number: TESTKEYBOARD01" in said and "Firmware: 1.4" in said and "Firmware: 1.4" in text and "TESTKEYBOARD01" not in text and not files, f"{[t for t in said if ': ' in t][:4]}, {len(text)} letters copied, in files {files}")
    w.key("Escape")
    gone = not any(t.startswith("Serial number") for t, *_ in w.controls())
    check("close", gone and w.bridge.device != "", f"Escape closes only the facts: {gone}, still on the page of {w.bridge.device}")
    w.quiet()


def sizes(page=""):
    Bytes()
    display()
    w = Window((1100, 700))
    w.spin(8, lambda: w.bridge.frame and w.bridge.frame["ready"])
    roles = w.gui.QAccessible
    clickable = (roles.Button, roles.CheckBox, roles.RadioButton, roles.Slider, roles.EditableText, roles.Dial)
    wrong = []

    def seen(face, rect):
        """What is left of a control in the lists it scrolls in, which also get no click outside themselves."""
        item = face.object()
        while item := item.parentItem():
            if item.clip():
                corner = item.mapToScene(w.core.QPointF()).toPoint()
                rect = rect.intersected(w.core.QRect(corner.x(), corner.y(), round(item.width()), round(item.height())))
        return rect

    def look(where):
        w.spin(.4)
        w.shot("sizes-" + where.replace(" ", "-"))
        width, height = w.view.width(), w.view.height()
        for item in texts(w.view.contentItem()):
            if item.property("truncated"):
                wrong.append(f"{where}: {item.property('text')!r} is cut off")
        all_ = w.controls()
        panel = min((rect.x() for name, _, rect, _ in all_ if name in ("Name of the region", "Spacing of the mesh in " + w.bridge.store.data["desk"]["unit"]) or name.startswith("Arrangement: ")), default=width)
        for name, role, rect, face in all_:
            if rect.right() > panel and name.startswith(("Draw a", "Choose nodes", "Distance between nodes", "This is only an example", "Too many nodes")):
                wrong.append(f"{where}: {name!r} lies below the panel at the right")
            if role in clickable and face.state().focusable:
                if not name:
                    wrong.append(f"{where}: a control without a name at {rect.x()}, {rect.y()}")
                if min(rect.width(), rect.height()) < 24 and not re.search(" key(, [a-z ]+)?$|^Side light", name):  # keys have the size of the drawing
                    wrong.append(f"{where}: {name!r} is {rect.width()}x{rect.height()}")
                if rect.y() < 60 and any(r is not rect and n != name and r.y() < 60 and seen(f, r).intersects(seen(face, rect)) for n, o, r, f in all_ if o in clickable):
                    wrong.append(f"{where}: {name!r} lies over another control")
                if rect.x() < 0 or rect.right() > width:
                    wrong.append(f"{where}: {name!r} is outside")
            if page == "tester" and rect.bottom() > height - 30:
                wrong.append(f"{where}: {name!r} ends below its panel")
    def fits(seen):
        check("fits", not wrong, "\n      ".join([f"{len(set(wrong))} problems", *list(dict.fromkeys(wrong))[:40]]) if wrong else seen)
        w.quiet()
    if page == "following":
        from v4.core import looks as looks_
        w.bridge._edit("test", lambda data: looks_.find(data, w.bridge.current)["layers"][-1].update({"signal": {"name": "network", "as": "bar"}, "only": {"name": "cpu_temperature", "above": 80}}))
        w.click("All profiles, and ready-made ones", seconds=.6)
        w.click("Change its effects", seconds=.6)
        w.reach("Limit in °C")
        for size in WIDE:
            w.view.resize(*size)
            look(f"studio following {size[0]}")
        return fits("3 sizes")
    if page == "timing":
        from v4.core import looks as looks_
        moments = [{"at": at / 4, "value": 0xFF0000 + 40 * at} for at in range(9)]
        w.bridge._edit("test", lambda data: looks_.find(data, w.bridge.current)["layers"][-1].update({
            "timeline": {"begin": .5, "middle": 1.5, "end": 1, "event": {"key": "RShift"}, "toggle": True, "frames": {"color 1": moments, "opacity": [{"at": 0, "value": 1}]}},
            "follow": {"opacity": {"name": "network", "from": 0, "to": 1}}, "only": {"name": "cpu_temperature", "above": 80}}))
        w.click("All profiles, and ready-made ones", seconds=.6)
        w.click("Change its effects", seconds=.6)
        for size in WIDE:
            w.view.resize(*size)
            w.focus("Second number in Mbit/s")
            look(f"studio timing top {size[0]}")
            w.focus("Remove this moment")
            look(f"studio timing {size[0]}")
        w.bridge._edit("test", lambda data: looks_.find(data, w.bridge.current).update(when={"only": {"name": "cpu_temperature", "above": 80}, "keys": ["Ctrl", "Shift", "Alt", "PgD"]}))
        w.click("All profiles", seconds=.6)
        for size in WIDE:
            w.view.resize(*size)
            w.focus("While held")
            look(f"profiles itself {size[0]}")
        return fits("3 sizes, 2 pages")
    if page == "profiles":
        w.click("All profiles, and ready-made ones", seconds=.6)
        for size in WIDE:
            w.view.resize(*size)
            w.spin(.4)
            w.click("Change its effects", seconds=.6)
            for kind in ("By itself", "From sound", "From the mouse"):
                w.click(kind, seconds=.5)
                look(f"studio {kind} {size[0]}")
                wrong.extend(f"studio {kind} {size[0]}: {name!r} lies below the panel at the right" for name in ("By itself", "From sound", "From the mouse", "From typing")
                             if w.rect(name).right() > w.view.width() - 316)
            w.click("When idle", seconds=.5)
            look(f"studio idle {size[0]}")
            w.click("Always")
            w.click("All profiles", seconds=.6)
            w.click("Gear")
            w.click("Settings", seconds=.5)
            for part in ("General", "Lights", "Apps", "Shortcuts", "Backup", "About"):
                w.click(part, seconds=.5)
                look(f"settings {part} {size[0]}")
            w.click("All gear")
            w.click("Open BlackWidow V4", seconds=.5)
            w.click("What is known about BlackWidow V4", seconds=.5)
            look(f"facts {size[0]}")
            w.key("Escape")
            w.click("All gear")
            w.click("All profiles, and ready-made ones", seconds=.6)
            for shelf in ("Yours", "Ready-made"):
                w.click(next(t for t, *_ in w.controls() if t.startswith(shelf + ", ")), seconds=.5)
                look(f"profiles {shelf} {size[0]}")
        fits("3 sizes, 3 shelves, 3 states of the Studio, settings and facts")
        return
    if page == "tester":
        from v4.window import testing
        w.click("Open BlackWidow V4", seconds=.6)
        E, lit = next(c for c in w.bridge.children() if type(c).__name__ == "Testing"), w.bridge._lit
        for size in WIDE:
            w.view.resize(*size)
            w.spin(.4)
            w.click("Device settings"), w.click("Test the keys", seconds=.5)
            look(f"tester new {size[0]}")
            by_name = sorted(E.places, key=lambda place: -len(testing.NAMES[place]))
            faulty = by_name[20:]  # the 20 longest names are missing, the next ones have every fault
            for number, place in enumerate(faulty):
                E.monitor.event(1000, place, True, 0), E.monitor.event(100000, place, False, 0)
                if number < 12:
                    E.monitor.event(100029, place, True, time.monotonic() - 99)
            E.other = "Razer BlackWidow V4 Low-profile Tenkeyless"
            E.monitor.last = faulty[0]
            look(f"tester faults {size[0]}")
            w.click("Red", seconds=.5)
            look(f"tester red {size[0]}")
            w.view.isActive = lambda: False
            look(f"tester paused {size[0]}")
            del w.view.isActive
            w.click("Off"), w.click("Stop")
            look(f"tester stopped {size[0]}")
            for name, light in (("steady", {"steady": True}), ("dark", None)):
                w.bridge._lit = lambda: {id: {**one, **(light or {})} for id, one in lit().items() if light}
                look(f"tester {name} {size[0]}")
            w.bridge._lit = lit
            w.click("Back to BlackWidow V4", seconds=.5)
        fits("3 sizes, 7 states")
        return
    if page == "adding":
        from types import SimpleNamespace as Made
        from v4.devices import catalog, products
        longest = products.products()["26ce:01a2"][0]  # a mainboard that needs numbers, may store each color, and has the longest text of its own
        w.bridge.known = [*connected(), Made(id=longest["id"], port="1-9", name=longest["name"], maker="", kind="mainboard", way=catalog.OWN_DRIVER, ways=(catalog.OWN_DRIVER,),
                                             note="never tried on a real one", family=longest["family"], tried=False, after="unknown", outputs=tuple(catalog.families()[longest["family"]]["outputs"])),
                            Made(id="1532:ffff", port="1-8", name="Razer BlackWidow V4 Low-profile Tenkeyless HyperSpeed (Wireless)", maker="", kind="keyboard", way=catalog.OWN_DRIVER,
                                 ways=(catalog.OWN_DRIVER,), note="never tried on a real one", family="corsair_mm700", tried=False)]  # the longest name
        _, _, port = port_here()
        for size in WIDE:
            w.view.resize(*size)
            look(f"adding cards {size[0]}")
            w.click("Add lights", seconds=.5)
            for name in [one.name for one in w.bridge.known]:
                w.click(name)
                look(f"adding {name} {size[0]}")
                if size == WIDE[0] and name == longest["name"]:
                    w.shot("adding-longest")
            w.reach("Strip on a serial port")  # below the edge of the small window until the keyboard gets there
            w.key("Space")
            w.spin(.3)
            look(f"ports {size[0]}")
            if size == WIDE[0]:
                w.click("Port: Choose the port")
                w.click(port)
                w.click("Set it up")
                look(f"ports set up {size[0]}")
                w.describe()
                look(f"ports lit {size[0]}")
            w.click("All gear")
        fits("3 sizes, 11 states")
        return
    if page == "network":
        house(w)
        w.click("Add lights", seconds=.5)
        for size in WIDE:
            w.view.resize(*size)
            w.click("Network and Bluetooth")
            look(f"network {size[0]}")
            w.click("Search now", seconds=.8)
            w.click("Add SP548E")
            look(f"network SP548E {size[0]}")
            if size == WIDE[0]:
                w.click("Set it up", seconds=.8)
            else:
                w.click("Cancel")
            for name in ("Philips Hue bridge", "Home Assistant", "Pixel controller"):
                w.click(name)
                if name == "Philips Hue bridge":
                    w.write("Address", "10.0.0.9")
                    w.click("I have pressed the button", seconds=.8)
                elif name == "Pixel controller":
                    w.click("E1.31")
                    w.write("Rows", "2")
                look(f"network {name} {size[0]}")
                w.click("Cancel")
        fits("3 sizes, 5 states")
        return
    if page == "desk":
        w.click("Desk", seconds=.6)
        for size in WIDE:
            w.view.resize(*size)
            look(f"desk {size[0]}")
            w.click("In the list: BlackWidow V4")
            look(f"desk one {size[0]}")
            w.key("Escape")
            w.click("Regions", seconds=.4)
            look(f"desk regions {size[0]}")  # with none chosen, the desk's numbers stand at the right
            w.click("Add a region", seconds=.4)
            look(f"desk region {size[0]}")
            w.click("Simulate", seconds=.6)
            look(f"desk simulate {size[0]}")
            w.click("Simulate")
            w.click("Shape: Rectangle")
            w.click("Polygon")
            w.click("Corner 1 of Region")
            look(f"desk corner {size[0]}")
            w.click("Delete this region")
            w.click("Mesh", seconds=.5)
            w.click("All with a light")
            look(f"desk mesh {size[0]}")
            w.click("Simulate", seconds=.6)
            look(f"desk mesh simulate {size[0]}")
            w.write("Distance between nodes in cm", "1")
            w.spin(.5)
            look(f"desk mesh many {size[0]}")
            w.bridge.undo()
            w.click("Simulate")
            w.click("Preview")
            look(f"desk preview {size[0]}")
            w.click("Layout")
        fits("3 sizes, 11 states")
        return
    if page == "room":
        w.click("Room", seconds=1)
        for size in WIDE:
            w.view.resize(*size)
            look(f"room {size[0]}")
            for kind in ("Sofa", "Floor lamp", "Light strip"):
                if size == WIDE[0]:  # the only one at which the list has to scroll to it
                    assert w.reach("Add: " + kind)
                    w.key("Space")
                else:
                    w.view.rootContext().contextProperty("R").add({"Light strip": "wall strip"}.get(kind, kind.lower()))
                look(f"room {kind} {size[0]}")
                w.click("Remove")
            w.click("Simulate", seconds=.8)
            look(f"room simulate {size[0]}")
            w.click("Simulate")
            w.click("In the room", across=.7)
            look(f"room list {size[0]}")
            w.click("Add")
        fits("3 sizes, 6 states")
        return
    if page == "scene":
        w.click("Room", seconds=1)
        for size in WIDE:
            w.view.resize(*size)
            for tab in ("Mesh", "Regions"):
                w.click(tab, seconds=.5)
                look(f"scene {tab} {size[0]}")
                if tab == "Mesh":
                    w.click("Simulate", seconds=.8)
                    look(f"scene {tab} simulate {size[0]}")
                    w.click("Simulate")
            w.click("Add a region", seconds=.4)
            look(f"scene region {size[0]}")
            w.click("Shape: Rectangle")
            w.click("Polygon")
            assert w.reach("Corner 1, lower end of Region")
            look(f"scene corner {size[0]}")
            w.click("Simulate", seconds=.8)
            look(f"scene simulate {size[0]}")
            w.click("Preview", seconds=.5)
            look(f"scene preview {size[0]}")
            w.click("Simulate")
            w.click("Regions", seconds=.5)
            w.reach("Region Region")
            w.key("Return")
            w.click("Delete this region")
            w.click("Layout")
        fits("3 sizes, 7 states")
        return
    if page == "calibration":
        w.click("Calibration", seconds=.6)
        for size in WIDE:
            w.view.resize(*size)
            look(f"calibration {size[0]}")
            for number, kind in enumerate(("slider", "numbers")):
                starts = [r for text, _, r, _ in w.controls() if text == "Start"]
                w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, starts[number].center())
                look(f"calibration {kind} {size[0]}")
                w.key("Escape")
        fits("3 sizes, 3 states")
        return
    def tabs(name, size):
        w.click("Open " + name, seconds=.4)
        look(f"{name.split()[0]} {size}")
        for tab in ("When you type", "When idle", "Base", "From sound", "From the mouse"):
            w.click(tab)
            look(f"{name.split()[0]} {tab} {size}")
    if page == "pad":
        for size in WIDE:
            w.view.resize(*size)
            tabs("Goliathus Extended Chroma", size[0])
            w.click("All gear")
        return fits("3 sizes, 5 tabs")
    w.click("Open Goliathus Extended Chroma")
    half = 0
    for role in ("type", "idle", "base") * 8:  # what a screen reader meets right after a click
        w.bridge.chooseRole(role)
        for _ in range(3):
            w.app.processEvents()
            half += sum(not name for name, role_, _, face in w.controls() if role_ in clickable and face.state().focusable)
            w.spin(.02)
    check("whole", not half, f"{half} controls without a name in 72 looks")
    w.click("All gear")
    read = w.bridge.live.read
    w.bridge.live.read = lambda *_: (frame := read()) and {**frame, "follows": {"device": "1532:0287", "name": "Goliathus Extended Chroma", "seconds": 3.694, "assumed": False}}
    w.spin(.3)
    look("gear leads 1100")
    w.bridge.live.read = read
    w.click("Goliathus Extended Chroma with the desk")
    look("gear alone 1100")
    look_of = w.bridge._lit
    w.bridge._lit = lambda: {id: {**light, "effect": "neon"} if id == "1532:0287" else light for id, light in look_of().items()}
    w.bridge.gear.emit()
    look("gear own pace 1100")
    w.bridge._lit = look_of
    w.click(next(text for text, *_ in w.controls() if text.endswith(", with the others again")))  # after the name of its device
    for size in WIDE:
        w.view.resize(*size)
        look(f"gear {size[0]}")
        tabs("BlackWidow V4", size[0])
        w.click("Cursor")  # its settings and what it says about the place of the pointer
        look(f"cursor {size[0]}")
        w.click("All gear")
    fits("3 sizes, 2 pages, 5 tabs")


def main(names):
    begin, failed = time.monotonic(), []
    with smoke.sections(__file__, names or SECTIONS, 2) as running:
        for name, process in running:
            try:
                said = process.communicate(timeout=MOST + 20)[0]
            except subprocess.TimeoutExpired:  # what it started is still there and holds the line
                os.killpg(process.pid, signal.SIGKILL)
                said = process.communicate()[0]
            print(f"{name}\n{said}" + (f"ended with {process.returncode}" if process.returncode else ""), flush=True)
            if process.returncode:
                failed.append(name)
    print(f"Window check, {time.monotonic() - begin:.0f} s:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    return bool(failed)


if __name__ == "__main__":
    if not os.environ.get("V4_PRIVATE_BUS"):  # never on the user's own bus
        sys.exit(main(sys.argv[1:]))
    signal.signal(signal.SIGALRM, lambda *_: sys.exit(f"FAIL  no result within {MOST} s"))  # and clean up
    signal.alarm(MOST)
    faulthandler.dump_traceback_later(MOST + 10, exit=True)  # works too while Python waits for Qt
    setattr(smoke, sys.argv[1], globals()[sys.argv[1]])
    try:
        smoke.section(sys.argv[1])
    except SystemExit as end:
        print(end.code if isinstance(end.code, str) else "", end="", flush=True)
        os._exit(1 if end.code else 0)  # now, as Qt would call the display that is gone already an error
