from app.services.validation import find_invalid_fields


def test_values_inside_ranges_are_valid():
    assert find_invalid_fields({"soil_moisture": 30, "ph": 6.8, "ec": 0.5, "humidity": 64}) == []


def test_out_of_range_values_are_flagged():
    invalid = find_invalid_fields({"soil_moisture": 140, "ph": 2.1, "ec": 0.4, "soil_temp": 75})
    assert set(invalid) == {"soil_moisture", "ph", "soil_temp"}


def test_missing_values_are_not_invalid():
    assert find_invalid_fields({"soil_moisture": None}) == []


def test_non_numeric_and_nan_are_flagged():
    assert set(find_invalid_fields({"ph": "abc", "ec": float("nan")})) == {"ph", "ec"}


def test_range_edges_are_valid():
    assert find_invalid_fields({"soil_moisture": 0, "humidity": 100, "ph": 3, "ec": 10}) == []
