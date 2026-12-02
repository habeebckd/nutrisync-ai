from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.admin import SafetyRule
from app.services.safety.engine import (
    CROSS_CONTACT_WARNING,
    UNKNOWN_ALLERGEN_WARNING,
    RuleView,
    SafetyContext,
    SafetyItem,
    evaluate,
)
from tests.conftest import API, food_id


def ctx(**kw) -> SafetyContext:
    return SafetyContext(**kw)


def test_declared_allergen_excluded() -> None:
    item = SafetyItem("Paneer butter masala", "veg", [("milk", "contains")], "declared", ["paneer"])
    r = evaluate(item, ctx(allergies={"milk": "allergy"}))
    assert r.excluded and r.matched_allergens == ["milk"]


def test_ingredient_synonym_excludes_even_without_declaration() -> None:
    samosa = SafetyItem("Samosa", "vegan", [], "unknown", ["maida", "potato"])
    r = evaluate(samosa, ctx(allergies={"wheat_gluten": "intolerance"}))
    assert r.excluded and "maida" in r.reasons[0]
    ghee_dish = SafetyItem("Jeera rice", "veg", [], "declared", ["rice", "ghee"])
    assert evaluate(ghee_dish, ctx(allergies={"milk": "allergy"})).excluded


def test_besan_is_not_wheat() -> None:
    kadhi = SafetyItem("Kadhi", "veg", [("milk", "contains")], "declared", ["curd", "besan"])
    r = evaluate(kadhi, ctx(allergies={"wheat_gluten": "allergy"}))
    assert not r.excluded and r.verdict == "ok"


def test_synonym_exceptions() -> None:
    item = SafetyItem("Toast", "vegan", [], "declared", ["peanut butter", "coconut milk"])
    assert not evaluate(item, ctx(allergies={"milk": "allergy"})).excluded
    assert evaluate(item, ctx(allergies={"peanut": "allergy"})).excluded


def test_may_contain_warns() -> None:
    naan = SafetyItem("Naan", "veg", [("egg", "may_contain")], "declared", ["maida"])
    r = evaluate(naan, ctx(allergies={"egg": "allergy"}))
    assert r.verdict == "warn" and any("May contain egg" in w for w in r.warnings)


def test_unknown_allergen_status_is_never_ok() -> None:
    biscuit = SafetyItem("Glucose biscuits", "veg", [], "unknown", [])
    r = evaluate(biscuit, ctx(allergies={"peanut": "allergy"}))
    assert r.verdict == "warn" and UNKNOWN_ALLERGEN_WARNING in r.warnings
    # Without allergies there is nothing to warn about.
    assert evaluate(biscuit, ctx()).verdict == "ok"


def test_provider_item_cross_contact_warning() -> None:
    item = SafetyItem("Restaurant dal", "veg", [], "declared", ["toor dal"], is_provider_item=True)
    assert CROSS_CONTACT_WARNING in evaluate(item, ctx(allergies={"sesame": "allergy"})).warnings


def test_diet_violation_excluded() -> None:
    egg = SafetyItem("Egg bhurji", "egg", [("egg", "contains")], "declared", ["egg", "onion"])
    assert evaluate(egg, ctx(diet_type="veg")).excluded
    assert not evaluate(egg, ctx(diet_type="egg")).excluded
    onion_dish = SafetyItem("Poha", "vegan", [], "declared", ["flattened rice", "onion"])
    assert evaluate(onion_dish, ctx(diet_type="jain")).excluded


def test_preference_severity_only_warns() -> None:
    item = SafetyItem("Curd", "veg", [("milk", "contains")], "declared", ["milk"])
    r = evaluate(item, ctx(allergies={"milk": "preference"}))
    assert r.verdict == "warn" and not r.excluded


def test_rules_need_matching_person_terms() -> None:
    rule = RuleView(
        id=__import__("uuid").uuid4(),
        effect="escalate",
        message="Leafy greens can affect some blood thinners; check with your clinician.",
        trigger={"food_terms": ["spinach", "palak"], "medication_terms": ["warfarin"]},
    )
    item = SafetyItem("Palak paneer", "veg", [], "declared", ["spinach", "paneer"])
    assert evaluate(item, ctx(rules=[rule])).verdict == "ok"
    r = evaluate(item, ctx(rules=[rule], health_text="warfarin 5 mg"))
    assert r.verdict == "warn" and r.escalate


def test_food_safety_endpoint_and_only_approved_rules(client: TestClient, auth_headers, seeded, db: Session) -> None:
    client.put(f"{API}/profile/allergies", headers=auth_headers, json=[{"allergen_code": "milk"}])
    pbm = food_id(client, auth_headers, "paneer butter masala")
    body = client.get(f"{API}/foods/{pbm}/safety", headers=auth_headers).json()
    assert body["verdict"] == "exclude" and body["excluded"] and "milk" in body["matched_allergens"]
    assert "not comprehensive" in body["disclaimer"]

    client.put(f"{API}/profile/health", headers=auth_headers, json={"consent": True, "medications": "warfarin"})
    rule = SafetyRule(
        rule_type="food_medication",
        trigger={"food_terms": ["spinach"], "medication_terms": ["warfarin"]},
        effect="warn",
        message="Check leafy greens with your clinician.",
        source="test fixture",
        status="draft",
    )
    db.add(rule)
    db.commit()
    spinach = food_id(client, auth_headers, "spinach")
    assert client.get(f"{API}/foods/{spinach}/safety", headers=auth_headers).json()["warnings"] == []
    rule.status = "approved"
    db.commit()
    approved = client.get(f"{API}/foods/{spinach}/safety", headers=auth_headers).json()
    assert approved["warnings"] == ["Check leafy greens with your clinician."]
    assert "warfarin" not in str(approved)
