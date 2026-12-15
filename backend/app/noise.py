"""What a new project leaves out as noise, and how the entries are written."""

import re

# No scripts, source maps or SVG: they hold endpoints, secrets and code.
EXTENSIONS = (
    *("css", "png", "jpg", "jpeg", "gif", "webp", "avif", "bmp", "ico", "cur"),
    *("woff", "woff2", "ttf", "otf", "eot"),
    *("mp4", "webm", "mov", "m4s", "mp3", "m4a", "ogg", "wav"),
)

# Each one covers its subdomains too.
HOSTS = (
    # Analytics, ads and session recording
    "google-analytics.com",
    "analytics.google.com",
    "googletagmanager.com",
    "doubleclick.net",
    "googlesyndication.com",
    "googleadservices.com",
    "facebook.net",
    "hotjar.com",
    "clarity.ms",
    "bat.bing.com",
    "segment.io",
    "cdn.segment.com",
    "mixpanel.com",
    "amplitude.com",
    "fullstory.com",
    "nr-data.net",
    "newrelic.com",
    "scorecardresearch.com",
    # Fonts
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    # What browsers do on their own
    "detectportal.firefox.com",
    "services.mozilla.com",
    "cdn.mozilla.net",
    "telemetry.mozilla.org",
    "update.googleapis.com",
    "safebrowsing.googleapis.com",
    "optimizationguide-pa.googleapis.com",
    "content-autofill.googleapis.com",
    "clients2.google.com",
    "clientservices.googleapis.com",
)

_HOST = re.compile(r"(?=.{3,253}$)[a-z0-9_-]{1,63}(\.[a-z0-9_-]{1,63})+")


class InvalidEntry(ValueError):
    pass


def parse_extension(raw: str) -> str:
    extension = raw.strip().lower().removeprefix("*").removeprefix(".")
    if not re.fullmatch(r"[a-z0-9]{1,12}", extension):
        raise InvalidEntry(f"“{raw}” is not a file extension, such as png")
    return extension


def parse_host(raw: str) -> str:
    host = raw.strip().lower().removeprefix("*.").rstrip(".")
    if not _HOST.fullmatch(host):
        raise InvalidEntry(f"“{raw}” is not a host, such as cdn.example.com")
    return host
