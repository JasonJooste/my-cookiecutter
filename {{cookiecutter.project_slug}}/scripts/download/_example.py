"""Example source. Copy it to a name without the leading _ (e.g. countries.py) to use it.

Downloads one file into data/external/<name>/, so data/interim/clean/external/<name>/countries.csv
is what the rest of the pipeline reads.
"""

from urllib.request import urlopen

URL = "https://example.com/countries.csv"


def download(dst):
    with urlopen(URL, timeout=60) as response:
        (dst / "countries.csv").write_bytes(response.read())
