"""The functions of manage.py as a process:  python -m v4.devices.network

One JSON object on standard input names a function and its values; one JSON object comes back on standard output.
A window of any kind can use it without waiting, and a light that hangs or sends garbage can at worst end this process.

    {"do": "search"}                                          {"found": [...], "lights": [...], ...}
    {"do": "add", "family": "wled", "address": "10.0.0.7"}    {"added": "wled:5f...", "lights": [...], ...}
    {"do": "test", "id": "wled:5f..."}                        {"error": "Off or unreachable"}
"""
import errno
import inspect
import json
import logging
import sys

from . import FAMILIES, manage, net

ACTIONS = {function.__name__: function for function in (
    manage.lights, manage.search, manage.add, manage.setup, manage.cancel, manage.choose, manage.rename, manage.adjust, manage.feed, manage.play, manage.test, manage.remove, manage.restore, manage.forget)}


def answer(text):
    try:
        ask = json.loads(text)
        action = ACTIONS[ask.pop("do")]
        inspect.signature(action).bind(**ask)
    except (ValueError, RecursionError, AttributeError, KeyError, TypeError):
        return {"error": "This request makes no sense"}
    try:
        return action(**ask)
    except TimeoutError:
        return {"error": "No answer. Is it switched on and in the same network?"}
    except OSError as error:
        if error.filename or error.errno in (errno.ENOSPC, errno.EDQUOT):  # a file of ours, not the light
            return {"error": f"The change could not be saved: {error.strerror}"}
        if ask.get("family") and hasattr(FAMILIES.get(ask["family"]), "nearby"):
            return {"error": str(error) if str(error).startswith("Bluetooth ") else  # it is off or not possible here
                    "No answer over Bluetooth. Is it switched on, near this computer and not connected to a phone?"}
        return {"error": "It cannot be reached at this address"}
    except (*net.TROUBLE, TypeError) as error:
        plain = type(error) in (ValueError, net.Refused, net.Busy) and str(error)  # not a parser's own words
        return {"error": plain or "The answer makes no sense. Is this the right kind of light?"}


if __name__ == "__main__":
    logging.basicConfig(level=logging.CRITICAL)
    print(json.dumps(answer(sys.stdin.read(1 << 20))))
