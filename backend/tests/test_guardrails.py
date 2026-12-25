from datetime import datetime
from types import SimpleNamespace

import pytest

from app.guardrails import (
    dish_has_allergen, dish_violates_diet, eta_minutes, haversine_km, is_within_open_hours,
)
from app.models import Diet


def dish(veg_type="veg", jain_friendly=False, allergens=None):
    return SimpleNamespace(veg_type=veg_type, jain_friendly=jain_friendly, allergens=allergens or [])


class TestDishViolatesDiet:
    def test_nonveg_diet_allows_everything(self):
        assert dish_violates_diet(dish(veg_type="nonveg"), Diet.nonveg) is False
        assert dish_violates_diet(dish(veg_type="veg"), Diet.nonveg) is False

    def test_eggetarian_blocks_only_nonveg(self):
        assert dish_violates_diet(dish(veg_type="nonveg"), Diet.eggetarian) is True
        assert dish_violates_diet(dish(veg_type="egg"), Diet.eggetarian) is False
        assert dish_violates_diet(dish(veg_type="veg"), Diet.eggetarian) is False

    def test_veg_blocks_egg_and_nonveg(self):
        assert dish_violates_diet(dish(veg_type="nonveg"), Diet.veg) is True
        assert dish_violates_diet(dish(veg_type="egg"), Diet.veg) is True
        assert dish_violates_diet(dish(veg_type="veg"), Diet.veg) is False

    def test_jain_requires_veg_and_jain_friendly(self):
        assert dish_violates_diet(dish(veg_type="veg", jain_friendly=True), Diet.jain) is False
        assert dish_violates_diet(dish(veg_type="veg", jain_friendly=False), Diet.jain) is True
        assert dish_violates_diet(dish(veg_type="nonveg", jain_friendly=True), Diet.jain) is True


class TestDishHasAllergen:
    def test_no_user_allergens_never_flags(self):
        assert dish_has_allergen(dish(allergens=["peanut"]), []) is False

    def test_matching_allergen_flags(self):
        assert dish_has_allergen(dish(allergens=["peanut", "dairy"]), ["peanut"]) is True

    def test_case_insensitive(self):
        assert dish_has_allergen(dish(allergens=["Peanut"]), ["PEANUT"]) is True

    def test_no_overlap(self):
        assert dish_has_allergen(dish(allergens=["gluten"]), ["peanut"]) is False

    def test_dish_with_no_allergens(self):
        assert dish_has_allergen(dish(allergens=[]), ["peanut"]) is False


class TestEta:
    def test_zero_distance_is_floor_minutes(self):
        assert eta_minutes(10, 12.97, 77.59, 12.97, 77.59) == 15  # 10 prep + 5 min floor

    def test_farther_away_takes_longer(self):
        near = eta_minutes(10, 12.97, 77.59, 12.97, 77.59)
        far = eta_minutes(10, 12.97, 77.59, 13.5, 78.2)
        assert far > near

    def test_haversine_known_distance(self):
        # Bengaluru to Chennai is roughly 290 km as the crow flies.
        km = haversine_km(12.9716, 77.5946, 13.0827, 80.2707)
        assert 260 < km < 320


class TestOpenHours:
    def test_within_normal_hours(self):
        assert is_within_open_hours("10:00-23:00", datetime(2026, 1, 1, 14, 0)) is True

    def test_outside_normal_hours(self):
        assert is_within_open_hours("10:00-23:00", datetime(2026, 1, 1, 2, 0)) is False

    def test_wraps_past_midnight(self):
        assert is_within_open_hours("18:00-02:00", datetime(2026, 1, 1, 23, 30)) is True
        assert is_within_open_hours("18:00-02:00", datetime(2026, 1, 1, 1, 30)) is True
        assert is_within_open_hours("18:00-02:00", datetime(2026, 1, 1, 10, 0)) is False

    def test_malformed_string_defaults_open(self):
        assert is_within_open_hours("always open") is True
