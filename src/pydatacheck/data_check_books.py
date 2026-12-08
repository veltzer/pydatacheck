"""
This code checks goodreads ids of books
"""

import os
import shelve
from typing import TYPE_CHECKING, Any, Protocol

import bs4
import requests
import yaml

if TYPE_CHECKING:
    from collections.abc import MutableMapping


CHEKC_ID_FOR_EVERY_BOOK = True


class Fetcher(Protocol):
    """What the checks need of a requests session."""

    def get(self, url: str) -> Any: ...


def get_goodreads_data(f_goodreads_id: str, session: Fetcher) -> dict[str, str]:
    # /book/show/ answers non-browser clients with an empty 202 (AWS WAF
    # challenge); the /en/ prefixed url serves the same page unchallenged.
    url = f"https://www.goodreads.com/en/book/show/{f_goodreads_id}"
    response = session.get(url)
    response.raise_for_status()
    soup = bs4.BeautifulSoup(response.content, "html.parser")
    f_title = soup.find(id="bookTitle")
    if f_title is None:
        f_title = soup.find("h1", {"data-testid": "bookTitle"})
    if f_title is not None:
        f_title = f_title.text.strip()
    if f_title is None:
        with open("/tmp/temp.html", "w") as file:
            file.write(str(soup))
    assert f_title is not None, "Could not find title"
    return {
        "title": f_title,
    }


def get_simania_data(f_simania_id: str, session: Fetcher) -> dict[str, str]:
    url = f"https://simania.co.il/bookdetails.php?item_id={f_simania_id}"
    response = session.get(url)
    response.raise_for_status()
    soup = bs4.BeautifulSoup(response.content, "html.parser")
    # simania's rebuilt site puts the book title in the page's h1 (the old
    # markup had it in an unstyled h2, which no longer exists)
    f_title = soup.find("h1")
    if f_title is not None:
        f_title = f_title.text.strip()
    if f_title is None:
        with open("/tmp/temp.html", "w") as file:
            file.write(str(soup))
    assert f_title is not None, "Could not find title"
    return {
        "title": f_title,
    }


def goodreads_id_to_goodreads_data(f_goodreads_id: str, cache: MutableMapping[str, Any], session: Fetcher):
    if f_goodreads_id in cache:
        obj = cache[f_goodreads_id]
    else:
        obj = get_goodreads_data(f_goodreads_id, session)
        cache[f_goodreads_id] = obj
    return obj


def simania_id_to_simania_data(f_simania_id: str, cache: MutableMapping[str, Any], session: Fetcher):
    if f_simania_id in cache:
        obj = cache[f_simania_id]
    else:
        obj = get_simania_data(f_simania_id, session)
        cache[f_simania_id] = obj
    return obj


def do_check_books(files_to_check: list[str]) -> None:
    """main entry point"""
    # the data repo keeps all its shelve caches under shelve/
    with (
        shelve.open(os.path.join("shelve", "goodreads_id_to_goodreads_data.shelve")) as cache_goodreads,
        shelve.open(os.path.join("shelve", "simania_id_to_simania_data.shelve")) as cache_simania,
    ):
        session = requests.Session()
        for file_to_check in files_to_check:
            with open(file_to_check, encoding="utf-8") as stream:
                data = yaml.safe_load(stream)
            data = data["items"]
            for datum in data:
                done = False
                for name in datum["names"]:
                    if "goodreads_id" in name:
                        f_goodreads_id = name["goodreads_id"]
                        f_name = name["name"]
                        goodreads_data = goodreads_id_to_goodreads_data(f_goodreads_id, cache_goodreads, session)
                        f_title = goodreads_data["title"]
                        assert f_title == f_name, f"{f_goodreads_id} {f_title} {f_name}"
                        done = True
                    if "simania_id" in name:
                        f_simania_id = name["simania_id"]
                        f_name = name["name"]
                        simania_data = simania_id_to_simania_data(f_simania_id, cache_simania, session)
                        f_title = simania_data["title"]
                        assert f_title == f_name, f"{f_simania_id} {f_title} {f_name}"
                        done = True
                if CHEKC_ID_FOR_EVERY_BOOK:
                    names = datum["names"]
                    assert done is True, f"no id found for {names}..."
