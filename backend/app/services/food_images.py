"""Live food photos from Openverse (openly licensed pictures).

Only the names of shared catalogue foods and recipes are sent, never anything a
person typed or saved. Photos are not stored: we keep the link, author and
licence in memory for a while. No match is normal; the app then draws a picture.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from typing import Any

import httpx

from app import __version__
from app.core.config import get_settings
from app.schemas.food import FoodImage, FoodImageOut

logger = logging.getLogger(__name__)

API = "https://api.openverse.org/v1/images/"
LICENCES = {"cc0": "CC0", "pdm": "Public domain", "by": "CC BY", "by-sa": "CC BY-SA"}
FOUND_SECONDS = 7 * 86400
MISSING_SECONDS = 86400
BACKOFF_SECONDS = 120
GAP_SECONDS = 1.0  # at most one search a second
WAIT_SECONDS = 6
CACHE_SIZE = 1000

# Our dish name -> the words photographers use.
SEARCH = {
    "home-style toor dal": "tadka dal", "dal tadka": "tadka dal", "jain moong dal with spinach": "moong dal palak",
    "banana oats porridge": "banana oatmeal", "tofu bhurji": "scrambled tofu", "soya matar curry": "soya curry",
    "egg and spinach bhurji": "egg bhurji", "sprouts peanut chaat": "sprouts salad",
    "aloo matar": "matar curry", "khichdi": "khichdi",
    "moong dal khichdi": "khichdi", "chole": "chana masala",
    "oats": "rolled oats", "coconut": "coconut half", "veg pulao": "pulao",
}
# These words mean too many other things to search for; a similar food is shown.
NO_SEARCH = {"milk", "sugar", "salt", "apple", "rice", "guava", "potato", "ghee", "moong dal", "toor dal", "besan",
             "semolina", "sesame seeds", "cashews",
             "onion", "papaya", "mango", "banana", "tomato", "peanuts", "roti", "poha", "tofu", "brown bread", "medu vada", "banana curd smoothie"}  # fmt: skip
# When a dish has no photo of its own: a meat-free dish of the same kind, by name and then by category.
SIMILAR_BY_NAME = [
    (re.compile(pattern), wanted)
    for pattern, wanted in (
        (r"chicken|mutton|fish|prawn|egg|omelette", ""),
        (r"smoothie|lassi|shake", "sweet lassi"),
        (r"sprouts|salad|chaat", "kachumber salad"),
        (r"peanut|cashew|almond|\(raw\)|flour|biscuit", ""),  # a look-alike would mislead
        (r"roti|paratha", "paratha"),
        (r"chilla", "chilla besan"),
        (r"dal", "dal makhani"),
        (r"rice", "jeera rice"),
        (r"poha|upma", "upma"),
        (r"vada|idli", "idli"),
        (r"sabzi", "aloo gobi"),
    )
]
SIMILAR_BY_CATEGORY = {
    "beverage": "masala chai", "bread": "naan", "breakfast": "upma", "curry": "chana masala", "dairy": "",
    "dal": "dal makhani", "fruit": "fruit salad", "ingredient": "", "protein": "", "rice": "jeera rice",
    "salad": "kachumber salad", "snack": "samosa", "sweet": "gulab jamun", "vegetable": "vegetables", "": "chana masala",
}  # fmt: skip
# One-word names need a hint, or "apple" finds a logo. The hint is not required in the title.
HINTS = {"fruit": "fruit", "vegetable": "vegetable", "ingredient": "food", "beverage": "drink", "dairy": "food"}
MEAT = {"chicken", "mutton", "fish", "prawn", "beef", "pork", "meat", "lamb", "shrimp", "bacon", "turkey", "gosht",
        "keema", "ham", "egg", "eggs", "omelette", "omelet", "anda"}  # fmt: skip
NOT_FOOD = set("""
logo map tree trees plant plants flower flowers farm field market shop store stall street cookies cookie cake muffin
muffins loaf pizza thali stamp painting poster seller vendor leaf leaves seedling ingredients raw uncooked making prep
preparing before packet package bag truck restaurant menu man woman girl boy people dog cat festival harvest pancake
pancakes burger soup kale brussels brussel strawberry blueberry chocolate ice cream machine mill grinder powder pickle
batter pan stove juice collage
""".split())
FOOD_TAGS = {"food", "cuisine", "cooking", "recipe", "dish", "curry", "breakfast", "lunch", "dinner", "snack", "indian",
             "fruit", "fruits", "vegetable", "vegetables", "dessert", "sweet", "drink", "beverage", "foodphotography",
             "indianfood", "vegetarian", "vegan", "spice", "spices", "meal", "homemade", "foodporn"}  # fmt: skip
SMALL_WORDS = {"a", "an", "and", "at", "in", "of", "on", "the", "with", "my", "for", "jpg", "jpeg", "img", "homemade",
               "indian", "food", "dish", "recipe"}  # fmt: skip
WIKIMEDIA = re.compile(r"^https://upload\.wikimedia\.org/wikipedia/commons/([0-9a-f]/[0-9a-f]{2})/([^/?#]+\.jpe?g)$", re.I)

_cache: dict[str, tuple[float, FoodImage | None]] = {}
_cache_lock = threading.Lock()
_search_lock = threading.Lock()
_next_search = 0.0
_paused_until = 0.0


def reset_cache() -> None:
    global _next_search, _paused_until
    with _cache_lock:
        _cache.clear()
    _next_search = _paused_until = 0.0


def search_words(name: str) -> str:
    """'Roti (whole wheat)' -> 'roti'; our own recipe names become common ones."""
    plain = re.sub(r"\([^)]*\)|,.*$", " ", name.lower())
    plain = re.sub(r"\bat home\b", " ", plain)
    plain = " ".join(plain.split())
    return SEARCH.get(plain, plain)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower()))


def _text(value: Any) -> str:
    return " ".join(value.split())[:100] if isinstance(value, str) else ""


def _photo_url(row: dict[str, Any]) -> str | None:
    """Openverse's small copy, or Wikimedia's own one (Openverse often cannot copy those)."""
    full = row.get("url")
    wiki = WIKIMEDIA.match(full) if isinstance(full, str) else None
    if wiki:
        return f"https://upload.wikimedia.org/wikipedia/commons/thumb/{wiki[1]}/{wiki[2]}/500px-{wiki[2]}"
    thumb = row.get("thumbnail")
    return thumb if isinstance(thumb, str) and thumb.startswith(API) and row.get("source") != "wikimedia" else None


def _photo(row: dict[str, Any]) -> FoodImage | None:
    url, source = _photo_url(row), row.get("foreign_landing_url")
    licence = LICENCES.get(str(row.get("license")))
    if url is None or licence is None or not isinstance(source, str) or not source.startswith("https://"):
        return None
    if licence.startswith("CC BY"):
        licence = f"{licence} {_text(row.get('license_version'))}".strip()
    return FoodImage(url=url, source_url=source, licence=licence, author=_text(row.get("creator")) or "Unknown author")


def pick(wanted: str, data: Any) -> FoodImage | None:
    """The free photo whose title is closest to the food's name. Wrong photos are worse than none."""
    need = _words(wanted)
    results = data.get("results") if isinstance(data, dict) else None
    best: tuple[int, FoodImage] | None = None
    for row in results if isinstance(results, list) else []:
        if not isinstance(row, dict):
            continue
        title = _words(_text(row.get("title")))
        tags = row.get("tags") if isinstance(row.get("tags"), list) else []
        about = title.union(*(_words(_text(t.get("name"))) for t in tags if isinstance(t, dict)))
        extra = title - need - SMALL_WORDS
        if not need <= title or (MEAT - need) & about or (NOT_FOOD - need) & title or len(extra) > 4:
            continue
        # Flickr titles can mean anything, so its tags must say this is food.
        if row.get("source") != "wikimedia" and len(FOOD_TAGS & about) < 2:
            continue
        photo = _photo(row)
        # Wikimedia names its pictures more carefully.
        score = len(extra) + (0 if row.get("source") == "wikimedia" else 2)
        if photo and (best is None or score < best[0]):
            best = (score, photo)
    return best[1] if best else None


def _client() -> httpx.Client:
    return httpx.Client(timeout=6, headers={"User-Agent": f"NutriSyncAI/{__version__}"})


def _search(wanted: str, hint: str) -> FoodImage | None:
    params: dict[str, str | int] = {
        "q": f"{wanted} {hint}".strip(), "license": ",".join(LICENCES), "page_size": 20, "mature": "false",
    }  # fmt: skip
    with _client() as client:
        resp = client.get(API, params=params)
    resp.raise_for_status()
    data = resp.json()
    return pick(wanted, data)


def _cached(key: str) -> tuple[bool, FoodImage | None]:
    with _cache_lock:
        hit = _cache.get(key)
    return (True, hit[1]) if hit and hit[0] > time.monotonic() else (False, None)


def similar_to(name: str, category: str) -> str:
    for pattern, wanted in SIMILAR_BY_NAME:
        if pattern.search(name.lower()):
            return wanted
    return SIMILAR_BY_CATEGORY.get(category, "")


def find(name: str, category: str = "") -> FoodImageOut:
    """A photo of this food, or else of a similar one (marked `similar`)."""
    out = _find(search_words(name), category)
    if out.image is not None or out.retry:
        return out
    wanted = similar_to(name, category)
    if not wanted:
        return out
    other = _find(wanted, "")
    return other.model_copy(update={"similar": other.image is not None})


def _find(wanted: str, category: str) -> FoodImageOut:
    """`retry` means "ask again later": the search was busy or unreachable."""
    global _next_search, _paused_until
    if not get_settings().food_images_enabled:
        return FoodImageOut(image=None, retry=False)
    hint = HINTS.get(category, "") if len(_words(wanted)) == 1 else ""
    key = f"{wanted}|{hint}"
    known, image = _cached(key)
    if known:
        return FoodImageOut(image=image, retry=False)
    if not _words(wanted) or wanted in NO_SEARCH:
        return FoodImageOut(image=None, retry=False)
    if time.monotonic() < _paused_until or not _search_lock.acquire(timeout=WAIT_SECONDS):
        return FoodImageOut(image=None, retry=True)
    try:
        known, image = _cached(key)
        if known:
            return FoodImageOut(image=image, retry=False)
        if time.monotonic() < _paused_until:
            return FoodImageOut(image=None, retry=True)
        time.sleep(max(0.0, _next_search - time.monotonic()))
        _next_search = time.monotonic() + GAP_SECONDS
        try:
            image = _search(wanted, hint)
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("food image search failed: %s", type(exc).__name__)
            _paused_until = time.monotonic() + BACKOFF_SECONDS
            return FoodImageOut(image=None, retry=True)
        with _cache_lock:
            if len(_cache) >= CACHE_SIZE:
                _cache.pop(next(iter(_cache)))
            _cache[key] = (time.monotonic() + (FOUND_SECONDS if image else MISSING_SECONDS), image)
        return FoodImageOut(image=image, retry=False)
    finally:
        _search_lock.release()
