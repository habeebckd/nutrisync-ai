"""Food photos, with a fake Openverse: no real network calls."""

from __future__ import annotations

import httpx
import pytest

from app.core.config import get_settings
from app.services import food_images as fi
from tests.conftest import API, food_id


def page(title, licence="by-sa", url="https://api.openverse.org/v1/images/a/thumb/", tags=("food", "indian")):
    return {
        "title": title,
        "thumbnail": url,
        "foreign_landing_url": "https://www.flickr.com/photos/1",
        "license": licence,
        "license_version": "2.0",
        "creator": "Asha & co",
        "tags": [{"name": t} for t in tags],
    }


def result(*pages):
    return {"results": list(pages)}


@pytest.fixture
def wiki(monkeypatch):
    fi.reset_cache()
    monkeypatch.setattr(get_settings(), "food_images_enabled", True)
    monkeypatch.setattr(fi, "GAP_SECONDS", 0)
    state = {"calls": [], "reply": lambda: httpx.Response(200, json=result(page("Dal tadka")))}

    def handler(request):
        state["calls"].append(request)
        return state["reply"]()

    monkeypatch.setattr(fi, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    yield state
    fi.reset_cache()


def test_names_become_search_words() -> None:
    assert fi.search_words("Roti (whole wheat)") == "roti"
    assert fi.search_words("Rice, cooked (white)") == "rice"
    assert fi.search_words("Palak paneer at home") == "palak paneer"
    assert fi.search_words("Tofu bhurji") == "scrambled tofu"


@pytest.mark.parametrize(
    "bad",
    [
        page("Chicken aloo paratha"),
        page("Paratha"),
        page("Aloo paratha shop"),
        page("Aloo paratha", tags=["food", "indian", "egg"]),
        page("Aloo paratha", tags=["holiday"]),
        page("Aloo paratha", licence="nd"),
        page("Aloo paratha", licence="by-nc"),
        page("Aloo paratha", url="https://evil.example/a.jpg"),
        page("Aloo paratha", url="javascript:alert(1)"),
    ],
)
def test_wrong_or_unfree_photos_are_skipped(bad) -> None:
    assert fi.pick("aloo paratha", result(bad)) is None
    good = fi.pick("aloo paratha", result(bad, page("Aloo Paratha 2")))
    assert good is not None and good.author == "Asha & co" and good.licence == "CC BY-SA 2.0"


@pytest.mark.parametrize("junk", [None, [], {}, {"results": 3}, {"results": [7, {"title": "Dal", "tags": [1]}]}])
def test_broken_replies_are_harmless(junk) -> None:
    assert fi.pick("dal", junk) is None


def test_endpoint_finds_once_and_needs_sign_in(client, auth_headers, seeded, wiki) -> None:
    dal = food_id(client, auth_headers, "dal tadka")
    for _ in range(2):
        body = client.get(f"{API}/foods/{dal}/image", headers=auth_headers).json()
        assert body["image"]["url"].startswith("https://api.openverse.org/") and body["retry"] is False
    assert len(wiki["calls"]) == 1
    assert client.get(f"{API}/foods/{dal}/image").status_code == 401


def test_failure_pauses_searching(client, auth_headers, seeded, wiki) -> None:
    wiki["reply"] = lambda: httpx.Response(429)
    assert fi.find("Poha").retry and fi.find("Idli").retry
    assert len(wiki["calls"]) == 1


def test_recipes_and_private_recipes(client, auth_headers, seeded, db, wiki) -> None:
    from sqlalchemy import select

    from app.models.recipe import Recipe
    from app.models.user import User

    recipe = client.get(f"{API}/recipes", headers=auth_headers).json()[0]
    assert client.get(f"{API}/recipes/{recipe['id']}/image", headers=auth_headers).status_code == 200
    calls = len(wiki["calls"])
    mine = db.scalar(select(Recipe).where(Recipe.title == recipe["title"]))
    mine.owner_user_id = db.scalar(select(User)).id
    db.commit()
    body = client.get(f"{API}/recipes/{recipe['id']}/image", headers=auth_headers).json()
    assert body == {"image": None, "retry": False, "similar": False}  # a personal recipe name is never sent out
    assert len(wiki["calls"]) == calls


def test_can_be_turned_off(wiki, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "food_images_enabled", False)
    assert fi.find("Poha").image is None and wiki["calls"] == []


def test_wikimedia_photos_use_its_own_small_copy_and_closest_title_wins() -> None:
    wiki = page("File Aloo paratha", tags=()) | {
        "source": "wikimedia",
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Aloo_Paratha.jpg",
    }
    found = fi.pick("aloo paratha", result(page("Aloo paratha near our blue hills"), wiki))
    assert found is not None
    assert found.url == "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Aloo_Paratha.jpg/500px-Aloo_Paratha.jpg"
    assert fi.pick("aloo paratha", result(wiki | {"url": "https://upload.wikimedia.org/x.svg"})) is None


def test_a_similar_meat_free_food_is_shown_and_marked(wiki) -> None:
    wiki["reply"] = lambda: httpx.Response(200, json=result(page("Upma")))
    out = fi.find("Poha", "breakfast")
    assert out.similar and out.image is not None
    assert "poha" not in str(wiki["calls"][0].url).lower()  # this word is never searched
    assert fi.find("Sugar", "ingredient").image is None  # a look-alike would mislead
    assert fi.similar_to("Peanuts", "ingredient") == ""
    assert fi.similar_to("Chicken breast (raw)", "protein") == ""
    meat = {w for _, w in fi.SIMILAR_BY_NAME} | set(fi.SIMILAR_BY_CATEGORY.values())
    assert not any(fi.MEAT & fi._words(w) for w in meat)
