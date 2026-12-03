"""Rule-based assistant used when no live AI model is configured (and in tests).

It only picks a tool from the words in the message and fills reply templates in
English or Malayalam. It never works out or invents numbers.
"""

from __future__ import annotations

import json
import re
from typing import Any

MALAYALAM = re.compile(r"[ഀ-ൿ]")
_UNTRUSTED = re.compile(r"<untrusted[^>]*>(.*?)</untrusted>", re.DOTALL)

# Malayalam (and Manglish) words people type about food, without the final virama.
ML_WORDS = {
    "ഞാൻ": "", "ഞാന്": "", "njan": "", "ഇന്ന്": "today", "innu": "today",
    "കഴിച്ചു": "ate", "കുടിച്ചു": "ate", "തിന്നു": "ate", "kazhichu": "ate", "kudichu": "ate",
    "ഗ്രാം": "gram", "കപ്പ": "cup", "ഗ്ലാസ": "glass", "കഷണം": "piece", "എണ്ണം": "piece",
    "ഒരു": "one", "രണ്ട": "two", "മൂന്ന": "three",
    "ചോറ": "rice", "choru": "rice", "ചീര": "cheera", "ചിക്കൻ": "chicken", "കോഴി": "chicken", "ഫ്രൈ": "fry",
    "ഇഡ്ഡലി": "idli", "ഇഡ്ഡ്ലി": "idli", "ദോശ": "dosa", "സാമ്പാർ": "sambar", "സാമ്പാറ": "sambar",
    "ചപ്പാത്തി": "chapati", "തൈര": "curd", "പാൽ": "milk", "ചായ": "chai", "കാപ്പി": "coffee", "മുട്ട": "egg",
    "പഴം": "banana", "മാങ്ങ": "mango", "മീൻകറി": "fish curry", "ബിരിയാണി": "biryani", "വട": "vada",
    "പ്രഭാതഭക്ഷണം": "breakfast", "ഉച്ചഭക്ഷണം": "lunch", "അത്താഴം": "dinner", "അത്താഴത്തിന": "dinner",
    "രാത്രി": "dinner", "എന്ത": "what", "എന്താണ": "what", "കഴിക്കണം": "should i eat",
    "കഴിക്കാം": "should i eat", "ബാക്കി": "remaining", "എത്ര": "how much",
}  # fmt: skip

EATEN = r"i['’]?ve had|just had|ate|eate|eated|eaten|eat|had|drank|drink|log"
QUESTION = re.compile(
    r"(?i)\?|\b(what|which|who|when|where|why|how|should|can you|could you|tell|show|explain|help)\b"
)
GREETING = re.compile(
    r"(?i)^\W*(hi|hello|hey|hai|namaste|namaskaram|നമസ്കാരം|(are )?(you|u) (here|there)|anyone here)\b.{0,12}$"
)
THANKS = re.compile(r"(?i)^\W*(thanks?|thank you|ok|okay|yes|no|fine|good|great|nice|നന്ദി)\W*$")
LANGUAGE = re.compile(r"(?i)\b(?:(?:in|to)\s+)?(malayalam|english)\b|മലയാളത്തിൽ|മലയാളം")
LANGUAGE_FILLER = re.compile(
    r"(?i)\b(can|could|will|you|u|please|pls|tell|say|speak|talk|reply|answer|write|it|me|this|that|language|now|again|"
    r"translate|the|to|in|use|only)\b"
)
MEALS = (
    (re.compile(r"(?i)\b(?:for |in |at |my )*breakfast\b"), "breakfast"),
    (re.compile(r"(?i)\b(?:for |in |at |my )*lunch\b"), "lunch"),
    (re.compile(r"(?i)\b(?:for |in |at |my )*(?:dinner|supper)\b"), "dinner"),
    (re.compile(r"(?i)\b(?:for |in |at |my |evening )*snacks?\b"), "evening_snack"),
)
ROUTES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)\bsafe\b|allerg|\bcan i (eat|have|drink)\b"), "check_food_safety"),
    (re.compile(r"(?i)\bsuggest|\brecommend|\bideas?\b|\bwhat (should|can|do|to|shall)\b.*\b(eat|have|cook)\b|"
                r"\bwhat to eat\b|\bshould i eat\b|\boptions?\b"), "get_recommendations"),
    (re.compile(r"(?i)\b(calories|kcal|protein|carbs|fat|nutrition) (in|of)\b|\b(find|search)\b"), "search_foods"),
    (re.compile(r"(?i)\bmy (profile|goal|diet)\b"), "get_profile_summary"),
)  # fmt: skip
DRAFT = re.compile(rf"(?i)\b({EATEN})\b")
LEDGER = re.compile(r"(?i)\b(remaining|left|how much|calories|kcal|protein|targets?|need today)\b")

MEAL_NAMES = {
    "en": {"breakfast": "breakfast", "mid_morning": "a mid-morning snack", "lunch": "lunch",
           "evening_snack": "an evening snack", "dinner": "dinner", "late_night": "late night"},
    "ml": {"breakfast": "പ്രഭാതഭക്ഷണത്തിന്", "mid_morning": "രാവിലത്തെ ലഘുഭക്ഷണത്തിന്", "lunch": "ഉച്ചഭക്ഷണത്തിന്",
           "evening_snack": "വൈകുന്നേരത്തെ ലഘുഭക്ഷണത്തിന്", "dinner": "അത്താഴത്തിന്", "late_night": "രാത്രി വൈകി"},
}  # fmt: skip

TEXT = {
    "en": {
        "help": "I didn't understand that. Tell me what you ate, like \"rice 100 g and chicken curry 50 g\", or ask "
        "\"What should I eat for dinner?\", \"How much protein is left today?\" or \"Is peanut chikki safe for me?\"",
        "hello": "Yes, I'm here. Tell me what you ate, or ask what to eat next.",
        "thanks": "Okay. Tell me what you ate, or ask what to eat next.",
        "language": "Okay, I'll reply in English.",
        "error": "I couldn't do that: {0}",
        "no_targets": "You don't have targets yet. Finish setting up your profile to see what's left today.",
        "left": "You have about {0} kcal and {1} g protein left in today's estimated targets.",
        "options": "Some options for {0}: {1}.",
        "no_options": "I couldn't find a suitable option right now. Consider asking a dietitian.",
        "draft": "I found: {0}. Press Confirm to log it.",
        "unmatched": "I don't know: {0}. You can add it from the Log page.",
        "note": "Please note: {0}",
        "no_food": "I couldn't find that food. You can add it from the Log page.",
        "found": "I found: {0}.",
        "found_item": "{0} ({1} kcal per 100 g, estimated)",
        "none": "No matching foods.",
        "profile": "Your goal is {0} and your diet is {1}.",
        "not_set": "not set",
        "done": "Done.",
    },
    "ml": {
        "help": "എനിക്ക് മനസ്സിലായില്ല. കഴിച്ചത് എഴുതൂ, ഉദാഹരണം: \"ചോറ് 100 ഗ്രാം\". അല്ലെങ്കിൽ ചോദിക്കൂ: "
        "\"അത്താഴത്തിന് എന്ത് കഴിക്കണം?\"",
        "hello": "ഞാൻ ഇവിടെയുണ്ട്. കഴിച്ചത് എഴുതൂ, അല്ലെങ്കിൽ ഇനി എന്ത് കഴിക്കണം എന്ന് ചോദിക്കൂ.",
        "thanks": "ശരി. കഴിച്ചത് എഴുതൂ, അല്ലെങ്കിൽ ഇനി എന്ത് കഴിക്കണം എന്ന് ചോദിക്കൂ.",
        "language": "ശരി, ഇനി ഞാൻ മലയാളത്തിൽ മറുപടി പറയാം.",
        "error": "അത് ചെയ്യാൻ കഴിഞ്ഞില്ല: {0}",
        "no_targets": "നിങ്ങളുടെ ലക്ഷ്യങ്ങൾ ഇതുവരെ ഇല്ല. ആദ്യം പ്രൊഫൈൽ പൂർത്തിയാക്കൂ.",
        "left": "ഇന്നത്തെ ഏകദേശ ലക്ഷ്യത്തിൽ {0} kcal, {1} g പ്രോട്ടീൻ ബാക്കിയുണ്ട്.",
        "options": "{0} ചില നിർദ്ദേശങ്ങൾ: {1}.",
        "no_options": "ഇപ്പോൾ അനുയോജ്യമായ ഭക്ഷണം കണ്ടെത്താനായില്ല. ഒരു ഡയറ്റീഷ്യനോട് ചോദിക്കൂ.",
        "draft": "ഞാൻ കണ്ടെത്തിയത്: {0}. രേഖപ്പെടുത്താൻ Confirm അമർത്തൂ.",
        "unmatched": "എനിക്ക് അറിയാത്തത്: {0}. Log പേജിൽ ചേർക്കാം.",
        "note": "ശ്രദ്ധിക്കുക: {0}",
        "no_food": "ആ ഭക്ഷണം കണ്ടെത്താനായില്ല. Log പേജിൽ ചേർക്കാം.",
        "found": "ഞാൻ കണ്ടെത്തിയത്: {0}.",
        "found_item": "{0} (100 ഗ്രാമിൽ ഏകദേശം {1} kcal)",
        "none": "ആ ഭക്ഷണം കണ്ടെത്താനായില്ല.",
        "profile": "നിങ്ങളുടെ ലക്ഷ്യം: {0}. ഭക്ഷണരീതി: {1}.",
        "not_set": "നൽകിയിട്ടില്ല",
        "done": "ശരി.",
    },
}


def tool_payload(block: dict[str, Any]) -> Any:
    content = block.get("content")
    text = content if isinstance(content, str) else "".join(c.get("text", "") for c in content or [])
    m = _UNTRUSTED.search(text)
    try:
        return json.loads(m.group(1) if m else text)
    except (json.JSONDecodeError, TypeError):
        return {}


def _user_texts(messages: list[dict[str, Any]]) -> list[str]:
    return [m["content"] for m in messages if m["role"] == "user" and isinstance(m["content"], str)]


def language(messages: list[dict[str, Any]]) -> str:
    """Last language asked for or typed. Malayalam stays on until English is asked for."""
    lang = "en"
    for m in messages:
        if not isinstance(m["content"], str):
            continue
        if m["role"] == "user" and (asked := LANGUAGE.search(m["content"])):
            lang = "en" if (asked.group(1) or "").lower() == "english" else "ml"
        elif MALAYALAM.search(m["content"]):
            lang = "ml"
    return lang


def _language_only(text: str) -> bool:
    return bool(LANGUAGE.search(text)) and not re.sub(r"\W+", "", LANGUAGE_FILLER.sub("", LANGUAGE.sub("", text)))


def to_english(text: str) -> str:
    """Swap the Malayalam food words we know for English; leave everything else."""
    out = []
    for token in text.split():
        word = token.strip(".,?!")
        low = word.lower()
        english = next((ML_WORDS[k] for k in (low, low.rstrip("്")) if k in ML_WORDS), None)
        if english is None and MALAYALAM.search(word):
            stem = re.sub("(?:യും|ും)$", "", word)  # "... and"
            if stem != word and stem in ML_WORDS:
                english = f"{ML_WORDS[stem]} and"
        if english is None:
            out.append(token)
            continue
        out.append(english + token[len(token.rstrip(".,?!")):])
    return " ".join(o for o in out if o)


def meal_period(text: str) -> str | None:
    return next((period for pattern, period in MEALS if pattern.search(text)), None)


def _food_text(text: str) -> str:
    for pattern, _ in MEALS:
        text = pattern.sub(" ", text)
    text = re.sub(r"(?i)\b(today|now|just now|please)\b", " ", text)
    after = re.sub(rf"(?i)^.*?\b({EATEN})\b", "", text).strip(" .,")
    return " ".join((after or DRAFT.sub(" ", text)).split()).strip(" .,")


def _input_for(tool: str, text: str) -> dict[str, Any]:
    period = meal_period(text)
    extra = {"meal_period": period} if period else {}
    if tool == "draft_food_log":
        return {"text": (_food_text(text) or text)[:500], **extra}
    if tool in ("check_food_safety", "search_foods"):
        words = re.sub(
            r"(?i)\b(is|are|am|safe|allergic|allergy|for|me|my|to|can|i|eat|have|drink|find|search|the|a|an|nutrition|"
            r"of|how|many|much|what|calories|kcal|protein|carbs|fat|in)\b", " ", text)
        query = " ".join(re.sub(r"[^\w\s]", " ", words).split())[:100]
        return {"food_name": query} if tool == "check_food_safety" else {"query": query or text[:100]}
    if tool == "get_recommendations":
        return {"limit": 3, **extra}
    return {}


def pick_tool(text: str) -> str | None:
    for pattern, tool in ROUTES:
        if pattern.search(text):
            return tool
    if QUESTION.search(text) is None or re.search(r"(?i)\b(i|am) (ate|eate|had|drank)\b", text):
        if DRAFT.search(text):
            return "draft_food_log"
    if LEDGER.search(text):
        return "get_daily_ledger"
    # A short plain statement such as "white rice" is most likely something eaten.
    if not QUESTION.search(text) and len(text.split()) <= 15:
        return "draft_food_log"
    return None


def plan(messages: list[dict[str, Any]], available: set[str]) -> tuple[str, dict[str, Any]] | str:
    """(tool, input) to run, or the reply to give."""
    say = TEXT[language(messages)]
    texts = _user_texts(messages)
    text = texts[-1] if texts else ""
    if _language_only(text):
        # "in Malayalam" answers the question before it again.
        earlier = [t for t in texts[:-1] if not _language_only(t)]
        if not earlier:
            return say["language"]
        text = earlier[-1]
    else:
        text = LANGUAGE.sub(" ", text).strip()
    if GREETING.match(text):
        return say["hello"]
    if THANKS.match(text):
        return say["thanks"]
    text = to_english(text)
    tool = pick_tool(text) if text.strip() else None
    if tool is None or tool not in available:
        return say["help"]
    return tool, _input_for(tool, text)


def _number(value: float) -> str:
    return f"{value:g}"


def compose(name: str, data: Any, messages: list[dict[str, Any]]) -> str:
    lang = language(messages)
    say = TEXT[lang]
    if not isinstance(data, dict):
        data = {}
    if "error" in data:
        if name == "check_food_safety" and "not found" in str(data["error"]):
            return say["no_food"]
        return say["error"].format(data["error"])
    if name == "get_daily_ledger":
        rem = data.get("remaining") or {}
        if rem.get("kcal") is None:
            return say["no_targets"]
        return say["left"].format(f"{rem['kcal']:.0f}", f"{rem.get('protein_g') or 0:.0f}")
    if name == "get_recommendations":
        items = data.get("items") or []
        if not items:
            return say["no_options"]
        listed = ", ".join(f"{i['name']} (~{(i.get('kcal') or 0):.0f} kcal)" for i in items)
        period = str(data.get("meal_period") or "")
        return say["options"].format(MEAL_NAMES[lang].get(period, period), listed)
    if name == "draft_food_log":
        return _compose_draft(data, say, messages)
    if name == "check_food_safety":
        return str(data.get("summary") or say["no_food"])
    if name == "search_foods":
        foods = data.get("foods") or []
        if not foods:
            return say["none"]
        listed = ", ".join(
            say["found_item"].format(f["name"], f"{f['kcal_per_100g']:.0f}") if f.get("kcal_per_100g") is not None
            else f["name"] for f in foods
        )
        return say["found"].format(listed)
    if name == "get_profile_summary":
        return say["profile"].format(data.get("goal") or say["not_set"], data.get("diet_type") or say["not_set"])
    return say["done"]


def _compose_draft(data: dict[str, Any], say: dict[str, str], messages: list[dict[str, Any]]) -> str:
    drafts, unmatched = data.get("drafts") or [], data.get("unmatched") or []
    if not drafts:
        texts = _user_texts(messages)
        said_eaten = bool(texts) and DRAFT.search(to_english(texts[-1]))
        return say["unmatched"].format(", ".join(unmatched)) if said_eaten and unmatched else say["help"]
    listed = ", ".join(
        f"{d['name']} {_number(d['quantity'])} {d['unit']}"
        + (f" (~{d['kcal']:.0f} kcal)" if d.get("kcal") is not None else "")
        for d in drafts
    )
    lines = [say["draft"].format(listed)]
    if unmatched:
        lines.append(say["unmatched"].format(", ".join(unmatched)))
    warnings = list(dict.fromkeys(f"{d['name']}: {w}" for d in drafts for w in d.get("warnings") or []))
    lines.extend(say["note"].format(w) for w in warnings)
    return "\n".join(lines)
