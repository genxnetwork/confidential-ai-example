"""Download the pinned Confido release wheel and verify its committed SHA-256."""

import hashlib
import platform
import sys
import urllib.error
import urllib.parse
import urllib.request


def fetch(url):
    """Fetch public build data without exposing remote error text in diagnostics."""
    request = urllib.request.Request(url, headers={
        "User-Agent": "trustworthy-ai-example/0.2.0",
    })
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read()
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError(
            "Cannot download Confido client wheel. Retry the Docker image build, "
            "or run make build GENXT_DEMO_CLIENT_WHEEL=/path/to/wheel.whl."
        ) from error


def release_asset(source):
    """Select the pinned wheel for this interpreter and image platform."""
    target = (
        f"{platform.system().lower()}-{platform.machine().lower()}-"
        f"cp{sys.version_info.major}{sys.version_info.minor}"
    )
    if platform.python_implementation() != "CPython" or target not in source["assets"]:
        raise ValueError(
            f"No Confido client release wheel configured for {target}. "
            "Use a supported CPython interpreter or supply GENXT_DEMO_CLIENT_WHEEL."
        )
    return source["assets"][target]


def download_pinned(pin, destination):
    """Verify release bytes before writing the wheel; never fall back to main."""
    source = pin["github"]
    asset = release_asset(source)
    name = asset["name"]
    if not name.endswith(".whl") or "/" in name or "\\" in name:
        raise ValueError("Expected a plain wheel filename")
    tag = urllib.parse.quote(source["release_tag"], safe="")
    filename = urllib.parse.quote(name, safe="")
    url = f"https://github.com/{source['repository']}/releases/download/{tag}/{filename}"
    data = fetch(url)
    if hashlib.sha256(data).hexdigest() != asset["sha256"]:
        raise ValueError("Downloaded wheel SHA-256 differs from pin")
    wheel = destination / name
    wheel.write_bytes(data)
    provenance = {
        "repository": source["repository"],
        "release_tag": source["release_tag"],
        "source_commit": source["source_commit"],
        "asset_name": name,
    }
    print(f"Confido client: {source['repository']} release {source['release_tag']}")
    return wheel, provenance
