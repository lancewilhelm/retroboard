"""A small helper for apps that read data from the internet."""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


def get_json(url, timeout=10, **params):
    """Return the JSON at a URL. The keyword arguments become its query."""
    if params:
        url += "?" + urlencode(params)
    site = urlsplit(url).hostname
    try:
        with urlopen(Request(url, headers={"User-Agent": "retroboard"}), timeout=timeout) as response:
            return json.load(response)
    except HTTPError as error:
        raise OSError(f"{site} answered with error {error.code}") from None
    except TimeoutError:
        raise OSError(f"{site} did not answer in {timeout} seconds") from None
    except URLError as error:
        raise OSError(f"{site} cannot be reached ({error.reason})") from None
