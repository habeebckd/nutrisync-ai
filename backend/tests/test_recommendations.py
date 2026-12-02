from __future__ import annotations

from collections import Counter

from fastapi.testclient import TestClient

from app.core.config import DEFAULT_RECO_WEIGHTS
from app.models.profile import Profile
from app.services.recommendation import scoring
from app.services.recommendation.engine import Candidate, rank
from app.services.safety.engine import SafetyContext, SafetyItem
from tests.conftest import API


def _candidate(name: str, kcal: float | None, *, allergens=(), protein=5.0, confidence="estimated") -> Candidate:
    return Candidate(
        key=f"food:{name}",
        name=name,
        mode="log",
        nutrients={"kcal": kcal, "protein_g": protein, "carbs_g": 10, "fat_g": 5, "fibre_g": 2},
        confidence=confidence,
        data_source="test",
        safety_item=SafetyItem(name, "veg", list(allergens), "declared", [name.lower()]),
        serving_label="1 serving",
        serving_grams=100,
    )


def _rank(candidates, *, allergies=None, liked=None):
    profile = Profile(liked_foods=liked or [], disliked_foods=[], cuisines=[])
    return rank(
        candidates,
        safety_ctx=SafetyContext(allergies=allergies or {}, diet_type="veg"),
        profile=profile,
        meal_period="lunch",
        budgets={"kcal": 500, "protein_g": 20, "fibre_g": 8},
        per_meal_price_budget=None,
        recent=Counter(),
        weights=dict(DEFAULT_RECO_WEIGHTS),
    )


def test_closer_to_budget_ranks_higher() -> None:
    ranked, excluded = _rank([_candidate("Big plate", 1200), _candidate("Right size", 480)])
    assert excluded == 0
    assert [r.candidate.name for r in ranked] == ["Right size", "Big plate"]
    assert 0 <= ranked[-1].score <= ranked[0].score <= 100


def test_score_cannot_readmit_excluded_item() -> None:
    perfect_but_unsafe = _candidate("Paneer tikka", 500, allergens=[("milk", "contains")], protein=30,
                                    confidence="verified")
    ranked, excluded = _rank([perfect_but_unsafe, _candidate("Dal", 900)], allergies={"milk": "allergy"},
                             liked=["paneer"])
    assert excluded == 1
    assert [r.candidate.name for r in ranked] == ["Dal"]


def test_unknown_energy_only_when_nothing_else() -> None:
    ranked, _ = _rank([_candidate("Mystery", None), _candidate("Known", 400)])
    assert [r.candidate.name for r in ranked] == ["Known"]
    ranked, _ = _rank([_candidate("Mystery", None)])
    assert ranked[0].candidate.name == "Mystery"
    assert any("unknown" in w.lower() for w in ranked[0].warnings)


def test_meal_budget_weighting() -> None:
    # 1000 kcal left; lunch (0.30) vs evening snack (0.10) + dinner (0.25)
    assert scoring.meal_budget(1000, "lunch", ["lunch", "evening_snack", "dinner"]) == 1000 * 0.30 / 0.65
    assert scoring.budget_fit(None, 100) == 0.5
    assert scoring.budget_fit(150, 100) == 0.5


def test_recommendations_api_respects_allergies_and_diet(client: TestClient, auth_headers, seeded, onboard) -> None:
    onboard(auth_headers, diet_type="veg")
    client.put(f"{API}/profile/allergies", headers=auth_headers, json=[{"allergen_code": "milk"}])
    resp = client.get(f"{API}/recommendations", headers=auth_headers, params={"meal_period": "lunch", "limit": 20})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["meal_period"] == "lunch"
    assert body["weights"] == DEFAULT_RECO_WEIGHTS
    assert body["excluded_count"] > 0
    names = {i["name"] for i in body["items"]}
    assert names and not names & {"Paneer butter masala", "Dal makhani", "Palak paneer", "Chicken curry", "Naan"}
    scores = [i["score"] for i in body["items"]]
    assert scores == sorted(scores, reverse=True)
    for item in body["items"]:
        assert item["is_mock"] is (item["mode"] == "order")  # demo provider items are always labelled
        assert item["confidence"] == "estimated" and "Nutrition values are estimates." in item["warnings"]
        assert item["reasons"]
    assert body["supervision_notice"] is None


def test_supervision_notice_on_recommendations(client: TestClient, auth_headers, seeded, onboard) -> None:
    client.put(f"{API}/profile/health", headers=auth_headers, json={"consent": True, "eating_disorder_history": True})
    onboard(auth_headers)
    body = client.get(f"{API}/recommendations", headers=auth_headers).json()
    assert body["supervision_notice"] == "Please follow targets from your doctor or dietitian."
