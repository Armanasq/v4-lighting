"""Finds where a strip starts, which way it runs and how far apart its lights are, from where the user sees single ones.

    chip = ask(device, answers)               which light to show next, None when there are no more
    answers.append((chip, (x, y)))            where the user clicked, in mm on the desk
    result = found(now, device, entry, answers)
    take(now, device, entry, result)          the strip in the arrangement lies like that

The place along the edge is a straight line over the number of the light: start + length * share. Both come from least
squares, for every direction and number of rounds that is possible, and the best one counts.

How exact that can be, worked out before this was written, for a strip of 87 chips 50 mm apart and clicks that scatter by
10 or 20 mm (one standard deviation, along the edge) on the lights in the order of ORDER:
    answers   start, mm    end, mm      pitch, mm      one wrong answer is noticed from
    3         8.7, 17.3    9.5, 19.0    0.16, 0.32     195 mm
    4         8.6, 17.2    8.1, 16.2    0.15, 0.31     167 mm
    6         6.7, 13.4    6.4, 12.9    0.12, 0.24     162 mm
So the start is known to less than one chip of 50 mm, and more answers help little. The wrong direction or number of rounds
leaves at least 317 mm of misfit on a way around of 3920 mm, so that is told apart surely. Three answers would do, but clicks
at random fit three too often: four are asked. An answer that is wrong by less than about 170 mm is not noticed, only averaged.
"""
import math

from . import desk

ORDER = 0, 1, .38, .72, .06, .94, .2, .85  # shares of the strip: its ends say most, uneven steps tell the rounds apart
LEAST = 4
SCATTER = 20  # mm, of a click. Answers with three times that do not fit


def ask(device, answers):
    if len(device.leds) == 1 or device.together:
        return None
    shown = {chip for chip, _ in answers}
    chips = (round(share * (len(device.leds) - 1)) for share in ORDER)
    return next((chip for chip in chips if chip not in shown), None)


def _line(shares, places):
    """Least squares: (place at share 0, at share 1 minus that, sum of the squares left). Places may be complex, for x and y."""
    count = len(shares)
    middle, at = sum(shares) / count, sum(places) / count
    slope = sum((s - middle) * (p - at) for s, p in zip(shares, places)) / sum((s - middle) ** 2 for s in shares)
    start = at - slope * middle
    return start, slope, sum(abs(p - start - slope * s) ** 2 for s, p in zip(shares, places))


def _around(shares, places, around):
    """The best line on a closed way, as _line() gives it, and the misfit of the best one that is really another."""
    low, high = shares.index(min(shares)), shares.index(max(shares))
    lines = []
    for way in (1, -1):
        gap = (places[high] - places[low]) * way % around
        for rounds in range(int(desk.LENGTHS[1] / around) + 1):
            start, slope = places[low], way * (gap + rounds * around) / (shares[high] - shares[low])
            start -= slope * shares[low]
            for _ in range(3):  # each place in the round that is nearest to the line, then the line again
                near = [p + around * round((start + slope * s - p) / around) for s, p in zip(shares, places)]
                start, slope, left = _line(shares, near)
            if desk.LENGTHS[0] <= abs(slope) <= desk.LENGTHS[1]:
                lines.append((left, start, slope))
    if not lines:
        raise ValueError("These places do not fit a strip along this edge")
    left, start, slope = min(lines)
    return start, slope, left, min((other for other, _, long in lines if abs(long - slope) > around / 4), default=math.inf)


def found(now, device, entry, answers):
    """{"start", "end": as set_start() takes them, "clockwise": bool or None, "length", "pitch": mm, "misfit": mm, "within": {"start",
    "end", "pitch"}: mm that they are off by at most, in 95 of 100 cases}. ValueError says in words why there is no answer."""
    if len(device.leds) == 1 or device.together:
        raise ValueError("All of this strip has one color, so no single light of it can be shown. Set its start and its end by hand")
    answers = list({chip: (chip, place) for chip, place in answers}.values())
    if len(answers) < min(LEAST, len(device.leds)) or len(answers) < 3:
        raise ValueError(f"At least {LEAST} different lights are needed")
    shares, points = [device.leds[chip].points[0][0] / device.width for chip, _ in answers], [place for _, place in answers]
    where = desk.ends(now, device, entry)
    count, other = len(answers), math.inf
    if where["edge"]:
        line = desk.Edge(now, device, where["edge"])
        places = [line.nearest(*point) for point in points]
        if max(math.dist(point, line.point(at)) for point, at in zip(points, places)) > 5 * SCATTER:
            raise ValueError("One of these places is not on the edge that the strip is on")
        start, slope, left, other = _around(shares, places, line.around)
        ends = {"start": line.name(start), "end": line.name(start + slope), "clockwise": slope > 0}
    elif entry.get("bends") or desk.parts(entry):
        raise ValueError("This works for a strip on an edge and for a straight one, not for one with corners of its own")
    else:
        start, slope, left = _line(shares, [complex(*point) for point in points])
        ends = {key: (at.real, at.imag) for key, at in (("start", start), ("end", start + slope))} | {"clockwise": None}
        left /= 2  # x and y
    misfit = math.sqrt(left / (count - 2))
    if misfit > 3 * SCATTER:
        raise ValueError(f"These places do not fit one strip, they are {misfit:.0f} mm off. Was one of them another light?")
    if math.sqrt(other / (count - 2)) < 3 * SCATTER:
        raise ValueError("These places fit two ways to lay the strip. Show one more light")
    middle = sum(shares) / count
    spread, likely = sum((s - middle) ** 2 for s in shares), 1.96 * max(SCATTER, misfit)
    within = {key: round(likely * math.sqrt(1 / count + (at - middle) ** 2 / spread), 1) for key, at in (("start", 0), ("end", 1))}
    return {**ends, "length": round(abs(slope), 1), "pitch": round(abs(slope) / len(device.leds), 3), "misfit": round(misfit, 1),
            "within": {**within, "pitch": round(likely / math.sqrt(spread) / len(device.leds), 3)}}


def take(now, device, entry, result):
    """Lay the strip as found. A typed length stays: desk.ends() says by how much it disagrees."""
    entry.pop("hangs", None)  # the clicks have found the place of every light, up to the last one
    if result["clockwise"] is None:
        desk.set_end(now, device, entry, result["end"])
        return desk.set_start(now, device, entry, result["start"])
    desk.lay(now, device, entry, {"edge": desk.ends(now, device, entry)["edge"], "about": result["length"],
                                  **{key: result[key] for key in ("clockwise", "start", "end")}})
