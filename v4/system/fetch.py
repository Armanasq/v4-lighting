"""Downloads a file that the user agreed to, checks it, and goes on where an earlier try stopped."""
import hashlib
import http.client
import ssl
import time
import urllib.error
import urllib.request

TRIES = 5


class FetchError(Exception):
    pass


def fetch(what, address, digest, size, part, progress):
    """Get `size` bytes with this SHA-256 into the file `part`. progress(bytes so far) may raise to stop."""
    failures, have = 0, part.stat().st_size if part.exists() else 0
    while have < size:
        before, reason = have, "The connection was closed"
        request = urllib.request.Request(address, headers={"Range": f"bytes={have}-"} if have else {})
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                if answer.status != 206:
                    have = 0  # it starts from the beginning
                with open(part, "ab" if have else "wb") as file:
                    while have < size and (data := answer.read(1 << 16)):
                        file.write(data)
                        have += len(data)
                        progress(have)
        except urllib.error.HTTPError as error:
            raise FetchError(f"The server that has {what} answered: {error.code} {error.reason}. Try again later.") from error
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError, ssl.SSLError) as error:
            reason = getattr(error, "reason", None) or error
            if isinstance(reason, ssl.SSLCertVerificationError):
                raise FetchError(f"The server that has {what} could not prove who it is. Check the date of this computer and "
                              f"that the package ca-certificates is installed. ({reason.verify_message})") from error
        failures = 0 if have > before else failures + 1
        if failures == TRIES:
            raise FetchError(f"{what} could not be downloaded. Check the internet connection and try again; it goes on where "
                          f"it stopped. ({reason})")
        if have < size:
            time.sleep(1)
    with open(part, "rb") as file:
        found = hashlib.sha256()
        while data := file.read(1 << 20):
            found.update(data)
    if found.hexdigest() != digest:
        part.unlink()
        raise FetchError(f"The download of {what} was damaged and is deleted. Try again.")
