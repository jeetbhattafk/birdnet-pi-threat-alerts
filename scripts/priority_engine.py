"""Rule-based species priority classification.

The final-report prototype uses this layer to convert BirdNET-Pi detections into
conservation-action categories. The rules are intentionally stored in JSON so the
species lists and thresholds can be changed without modifying code.
"""

from __future__ import annotations

from typing import Any


def _normalise_species_name(name: str | None) -> str:
    return " ".join((name or "").strip().split()).lower()


def _normalised_species_set(species_list: list[str]) -> set[str]:
    return {_normalise_species_name(item) for item in species_list}


def classify_priority(species: str, confidence: float, rules: dict[str, Any]) -> str:
    """Classify a detection as HIGH, MEDIUM, LOW, or IGNORE.

    Args:
        species: Common species name returned by BirdNET-Pi.
        confidence: BirdNET-Pi confidence score, usually between 0 and 1.
        rules: Parsed JSON dictionary from ``priority_rules.json``.

    Returns:
        Priority label: ``HIGH``, ``MEDIUM``, ``LOW``, or ``IGNORE``.
    """
    species_key = _normalise_species_name(species)

    high_rules = rules.get("high", {})
    high_species = _normalised_species_set(high_rules.get("species", []))
    high_min_confidence = float(high_rules.get("min_confidence", 0.70))
    if species_key in high_species and confidence >= high_min_confidence:
        return "HIGH"

    medium_rules = rules.get("medium", {})
    medium_species = _normalised_species_set(medium_rules.get("species", []))
    medium_min_confidence = float(medium_rules.get("min_confidence", 0.70))
    if species_key in medium_species and confidence >= medium_min_confidence:
        return "MEDIUM"

    low_rules = rules.get("low", {})
    low_min_confidence = float(low_rules.get("default_min_confidence", 0.60))
    if confidence >= low_min_confidence:
        return "LOW"

    return "IGNORE"
