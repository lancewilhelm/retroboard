"""The few calls to the Tronbyt server API that a note needs."""

import base64
import json
import urllib.error
import urllib.request

INSTALLATION = "lovenote"


class TronbytError(RuntimeError):
    """Tronbyt could not be reached or refused a call."""


class Tronbyt:
    def __init__(self, url, device, key, timeout=15):
        self.base = f"{url.rstrip('/')}/v0/devices/{device}"
        self.key, self.timeout = key, timeout

    def _call(self, method, path="", body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, method=method)
        request.add_header("Authorization", f"Bearer {self.key}")
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                text = response.read().decode()
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace").strip()
            raise TronbytError(f"Tronbyt refused {method} {path or '/'}: {error.code} {detail}") from error
        except OSError as error:
            raise TronbytError(f"Tronbyt cannot be reached: {error}") from error
        try:
            return json.loads(text)
        except ValueError:
            return text

    def _installations(self):
        answer = self._call("GET", "/installations")
        return answer.get("installations", []) if isinstance(answer, dict) else answer

    def pushed(self):
        """IDs of the pushed images on the device."""
        return {str(item["id"]) for item in self._installations() if item.get("pushed")}

    def resume(self):
        """Show the device's first regular app now, instead of waiting for the panel to move on by itself."""
        for item in self._installations():
            if item.get("enabled", True) and not item.get("pushed"):
                self._call("POST", "/push_app", {"installationID": str(item["id"]), "background": False})
                return

    def show(self, webp, previous=None):
        """Show the image now and keep it on the panel. Return the installation ID that holds it."""
        before = self.pushed()
        body = {"installationID": INSTALLATION, "image": base64.b64encode(webp).decode(), "background": False}
        self._call("POST", "/push", body)
        after = self.pushed()
        new = after - before
        if new:
            installation = max(new, key=lambda value: (len(value), value))
        elif previous in after:
            installation = previous  # Tronbyt replaced the picture of the note that was already there.
        elif len(after) == 1:
            installation = next(iter(after))
        else:
            raise TronbytError("Tronbyt took the note but did not say where it keeps it.")
        self._call("PATCH", f"/installations/{installation}", {"pinned": True})
        return installation

    def remove(self, installation):
        """Take the note off the panel. A note that is already gone is fine."""
        if installation not in self.pushed():
            return
        self._call("PATCH", f"/installations/{installation}", {"pinned": False})
        self._call("DELETE", f"/installations/{installation}")
