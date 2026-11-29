"""Prefer dated evidence to an unvalidated current-season model estimate."""
from datetime import date
import math


def evidence_first_value(value):
    """Keep the experimental model intact and expose its reference separately.

    An old source observation remains old; this never verifies a current quote.
    Historical experiments and their fitted checkpoints are not modified.
    """
    if value.get("kind") != "model_estimate" or value.get("context") != "current_season_archival_trained_estimate":
        return dict(value)
    amount, when, source = value.get("archive_value_eur"), value.get("archive_valuation_date"), value.get("archive_source_url")
    if amount is None or not math.isfinite(amount) or amount <= 0 or not when or not source:
        return {**value, "experimental_only": True}
    if value.get("identity_match_status") != "unique_exact_name_birth_year":
        raise ValueError("Dated source requires an unambiguous identity link")
    if date.fromisoformat(when) > date.fromisoformat(value["estimate_generated_as_of"]):
        raise ValueError("Future source reference cannot be displayed")
    return {**value, "kind": "dated_source_reference", "context": "last_known_source_not_verified_current",
            "value_eur": int(amount), "valuation_date": when, "source_url": source,
            "lower_eur": None, "upper_eur": None, "model_id": None, "estimate_generated_as_of": None,
            "is_verified_current": False, "experimental_estimate": {**value, "experimental_only": True}}
