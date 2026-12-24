#!/usr/bin/env python3
"""Checks how light travels through the room, v4/engine/room_light.py with v4/native/room_light.c. No device, no window.

    python3 tests/native/room_light_check.py [part ...]

Pass criteria, written before the first run. The known answers come from outside: by hand, from published formulas
(J. R. Howell, A Catalog of Radiation Heat Transfer Configuration Factors, C-11 and C-14), or from a second method.
  square    a point that shines 100 lm all around gives a small patch 1 m in front of it 100 / 4 pi = 7.958 lx, at 2 m a
            quarter, and 1 m away but tilted by 60 degrees one half. A matt surface of 100 lm gives 100 / pi = 31.83 lx on its axis
            and cos 45 of that 45 degrees beside it. All within .5 %
  factors   two squares opposite each other, one side apart: .1998. Two squares with a common edge at a right angle: .2000.
            Rectangles 2 x 1 and 1.5 apart, and 3 x 2 meeting 3 x 1: the closed formulas. All within 1 %
  energy    in a closed room, with and without furniture, the light that arrives directly adds up to the lumens of the lamp:
            within .5 % when empty, 2 % furnished. When every surface returns the share r, everything that arrives adds up to
            lumens / (1 - r), within 1 % for r = .5 and 2 % for r = .8. In the usual room never more than for its best surface
  shadow    a lamp 2000 mm over the floor, a plate 500 mm to each side at 1000 mm: its shadow ends 500 * 2000 / 1000 = 1000 mm from
            the middle. A cylinder of 300 mm radius there: 600 mm. Half of the light within half a patch of that
  tracer    single photons, followed by a small program that shares nothing with the kernel: in a furnished room the light that each
            wall, the floor, the ceiling and the desk's top get differs by at most 4 % of the lamp's lumens or 5 % of the value
  fallback  the NumPy version gives the same as C, within .1 % of the brightest place
  drag      what comes out after ten moves is the same as when the room is computed anew. The first picture after a move has the
            direct light right, the bounces follow
  colors    a red wall beside a white lamp gives its neighbors red light and never more blue or green than a black one
  time      the owner's room, 4 devices and 10 lamps and 12 pieces of furniture: a frame takes at most 1.67 ms of processor time (5 %
            of a core at 30 a second), direct light under 1 s, and arrange() returns within 5 ms
"""
