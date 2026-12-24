"""Products that nobody has tried on a real device ("proof": "written" in the product list) stay dark until the user asks for each.

    "lights": {"untried": {"on": ["1532:0044", "048d:6006", "feed:0001 Corne"]}}     in looks.json, for the drivers of all makers

With the name behind the number only the one that is called so: makers of small series take any number, and share some.
The lights that Linux drives itself (backends/kernel.py) and keyboards that
say themselves how they talk ("match") are not in the product list, but wait in the same way. Until then OpenRGB may
light such a product. Afterwards never both: an OpenRGB that this app started starts again without it before the first
report of our own driver goes out, and one that the user started keeps it, also if it is started later: the light is
given back then. The hub gives each backend this list as "untried".
"""
from ..system import openrgb
from .base import NotReady
from .products import dangers, left_alone, others, products

learned = {}  # {id: {names that an OpenRGB here had for it although nobody knew them}}, see backends/openrgb.py


def known_as(id, every=False):
    """What OpenRGB calls a USB number that is not in the product list. With `every` also its detector for all of the maker, and the number itself, as
    users can teach it more QMK keyboards by their number, see openrgb._settings()."""
    entries = [*others().get(id, ()), *(others().get(id[:5] + "*", ()) if every else ())]
    return sorted({name for name, *_, by in entries if any(key.startswith("openrgb") for key in by)} | ({id} if every else set()))


def called(product):
    """What OpenRGB calls a product. If its list has nothing about that, a newer OpenRGB may know it all the same: then also its number."""
    return sorted({*(product["openrgb"] if "openrgb" in product else known_as(product["id"], every=True)), *learned.get(product["id"], ())})


def names(options):
    """What OpenRGB calls the devices that it must leave alone: the products that were chosen, and always those of products/shared.json, also by number."""
    return sorted({*left_alone(), *dangers()} | {name for id in options.get("untried", ()) for product in products().get(id[:9]) or [{"id": id[:9], "proof": "written"}]
                                     if product["proof"] == "written" for name in called(product)})


def refusal(product, options):
    """Why the app's own driver must not even open this product now, or must give it back, as NotReady, or None. See Light.refused."""
    if product["proof"] == "tested":
        return None
    if not {product["id"], f"{product['id']} {product['name']}"} & {*options.get("untried", ())}:
        return NotReady(f"There is a driver for the {product['name']}, but nobody has tried it on a real one. Switch it on to try it")
    busy = openrgb.in_the_way(called(product))
    return NotReady(f"The {product['name']} waits: {busy}") if busy else None
