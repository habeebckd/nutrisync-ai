"""Deterministic free-text food parser ("2 rotis and a bowl of dal").

Pure tokenising + catalogue alias lookup. Produces drafts only; nothing is saved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

NUMBER_WORDS = {
    "a": 1.0,
    "an": 1.0,
    "one": 1.0,
    "two": 2.0,
    "three": 3.0,
    "four": 4.0,
    "five": 5.0,
    "six": 6.0,
    "seven": 7.0,
    "eight": 8.0,
    "nine": 9.0,
    "ten": 10.0,
    "half": 0.5,
    "quarter": 0.25,
    "couple": 2.0,
    "few": 3.0,
    "ek": 1.0,
    "do": 2.0,
    "teen": 3.0,
}
UNICODE_FRACTIONS = {"½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3}

UNIT_ALIASES = {
    "piece": "piece", "pieces": "piece", "pc": "piece", "pcs": "piece", "nos": "piece", "no": "piece",
    "katori": "katori", "katoris": "katori", "bowl": "katori", "bowls": "katori", "vati": "katori",
    "cup": "cup", "cups": "cup",
    "glass": "glass", "glasses": "glass",
    "plate": "plate", "plates": "plate", "thali": "plate",
    "tbsp": "tbsp", "tablespoon": "tbsp", "tablespoons": "tbsp", "spoon": "tbsp", "spoons": "tbsp",
    "tsp": "tsp", "teaspoon": "tsp", "teaspoons": "tsp",
    "slice": "slice", "slices": "slice",
    "g": "g", "gm": "g", "gms": "g", "gram": "g", "grams": "g",
    "ml": "ml", "millilitre": "ml", "milliliter": "ml", "millilitres": "ml",
}  # fmt: skip

FILLER = {"of", "some", "with", "plain", "the", "my", "i", "had", "ate", "eaten", "drank", "for", "and"}
SPLIT_PATTERN = re.compile(r"\s*(?:,|;|\+|\n|&|\band\b|\bwith\b|\bplus\b)\s*", re.IGNORECASE)
NUMBER_PATTERN = re.compile(r"^(\d+(?:\.\d+)?|\d+/\d+)$")
BRACKETS = re.compile(r"\(([^()]*)\)")
GLUED_UNIT = re.compile(r"^(\d+(?:\.\d+)?)(g|gm|gms|ml)$", re.IGNORECASE)
LEADING_PHRASES = re.compile(r"^(?:(?:i\s+|am\s+|i\s+am\s+)?(?:had|ate|eate|drank)|for\s+\w+\s+i\s+had)\s+", re.IGNORECASE)


@dataclass(frozen=True)
class ParsedSegment:
    source_text: str
    quantity: float
    unit: str | None
    food_text: str
    quantity_given: bool
    note: str = ""  # words in brackets: shown to the person, never counted


def _parse_number(token: str) -> float | None:
    token = token.lower()
    if token in UNICODE_FRACTIONS:
        return UNICODE_FRACTIONS[token]
    if NUMBER_PATTERN.match(token):
        return float(Fraction(token))
    return NUMBER_WORDS.get(token)


def singularise(word: str) -> str:
    w = word.lower()
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("es") and w[-3] in "sxz":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def split_segments(text: str) -> list[str]:
    text = LEADING_PHRASES.sub("", text.strip())
    # Words in brackets stay with their food instead of being cut at a comma or "and".
    notes: list[str] = []

    def keep(match: re.Match[str]) -> str:
        notes.append(" ".join(match.group(1).split()))
        return f"\x00{len(notes) - 1}\x00"

    text = BRACKETS.sub(keep, text.replace("\x00", " "))
    parts = [s.strip(" .") for s in SPLIT_PATTERN.split(text) if s and s.strip(" .")]
    return [re.sub(r"\x00(\d+)\x00", lambda m: f"({notes[int(m.group(1))]})", s) for s in parts]


def _quantity_first(tokens: list[str]) -> list[str]:
    """'cheera 10 gram' and 'cheera 10g' -> quantity first."""
    if len(tokens) >= 3 and tokens[-1].lower().strip(".") in UNIT_ALIASES and NUMBER_PATTERN.match(tokens[-2]):
        return [*tokens[-2:], *tokens[:-2]]
    if len(tokens) >= 2 and (GLUED_UNIT.match(tokens[-1]) or NUMBER_PATTERN.match(tokens[-1])):
        return [tokens[-1], *tokens[:-1]]
    return tokens


def parse_segment(segment: str) -> ParsedSegment:
    note = " ".join(n.strip() for n in BRACKETS.findall(segment) if n.strip())
    tokens = BRACKETS.sub(" ", segment).replace("(", " ").replace(")", " ").replace("-", " ").split()
    if not any(_parse_number(t) is not None or GLUED_UNIT.match(t) for t in tokens[:1]):
        tokens = _quantity_first(tokens)
    quantity: float | None = None
    unit: str | None = None
    rest: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        low = tok.lower().strip(".")
        glued = GLUED_UNIT.match(low)
        if quantity is None and glued:
            quantity, unit = float(glued.group(1)), UNIT_ALIASES[glued.group(2).lower()]
        elif quantity is None and not rest and _parse_number(low) is not None:
            quantity = _parse_number(low)
            # "1 1/2", "half a"
            if i + 1 < len(tokens):
                nxt = _parse_number(tokens[i + 1].lower())
                if nxt is not None and nxt < 1 and tokens[i + 1].lower() not in ("a", "an"):
                    quantity = (quantity or 0) + nxt
                    i += 1
                elif low == "half" and tokens[i + 1].lower() in ("a", "an"):
                    i += 1
        elif unit is None and not rest and low in UNIT_ALIASES:
            unit = UNIT_ALIASES[low]
        elif low in FILLER and not rest:
            pass
        else:
            rest.append(tok)
        i += 1
    while rest and rest[-1].lower() in FILLER:
        rest.pop()
    return ParsedSegment(
        source_text=segment,
        quantity=quantity if quantity is not None else 1.0,
        unit=unit,
        food_text=" ".join(rest).strip(),
        quantity_given=quantity is not None,
        note=note,
    )


def candidate_names(food_text: str) -> list[str]:
    """Lookup keys to try, most specific first."""
    text = food_text.lower().strip()
    words = text.split()
    singular = " ".join([*words[:-1], singularise(words[-1])]) if words else text
    names = [text, singular]
    return [n for n in dict.fromkeys(names) if n]
