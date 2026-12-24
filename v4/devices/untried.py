"""Products that nobody has tried on a real device ("proof": "written" in the product list) stay dark until the user asks for each.

    "lights": {"untried": {"on": ["1532:0044", "048d:6006"]}}     in looks.json, for the drivers of all makers

The lights that Linux drives itself (backends/kernel.py) are not in the product list, but wait in the same way. Until then OpenRGB may light such a product. Afterwards never both: an OpenRGB that this app started starts again without it before
the first report of our own driver goes out, and one that the user started keeps it. The hub gives each backend this list as "untried".
"""
from ..system import openrgb
from .base import NotReady
from .products import left_alone, others, products


def known_as(id):
    """The names of OpenRGB's detectors for a USB number, for the lights of backends/kernel.py. The one for all of Logitech speaks HID++ 2.0, which G13 and G510 don't."""
    return sorted({name for name, *_, by in others().get(id, ()) if any(key.startswith("openrgb") for key in by)})


def names(options):
    """What OpenRGB calls the devices that it must leave alone: the products that were chosen, and always those of products/shared.json."""
    return sorted({*left_alone()} | {name for id in options.get("untried", ()) for product in products().get(id) or [{"proof": "written", "openrgb": known_as(id)}]
                                     if product["proof"] == "written" for name in product.get("openrgb", ())})


def refusal(product, options):
    """Why the app's own driver must not even open this product now, as NotReady, or None."""
    if product["proof"] == "tested":
        return None
    if product["id"] not in options.get("untried", ()):
        return NotReady(f"There is a driver for the {product['name']}, but nobody has tried it on a real one. Switch it on to try it")
    busy = openrgb.in_the_way(product.get("openrgb", ()))
    return NotReady(f"The {product['name']} waits: {busy}") if busy else None
