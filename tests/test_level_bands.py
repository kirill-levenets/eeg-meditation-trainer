"""The time a session's scored value spent in each 10-point band from 80 up (#160)."""
from app.session.level_bands import band_times
from app.session.scoring import TICK_SECONDS


def test_each_band_gets_its_ticks_time_from_under_80_up_to_the_highest_value():
    values = [70.0, 80.0, 85.0, 89.9, 90.0, 141.0]
    assert band_times(values) == [("under 80", 0.5), ("80–89", 1.5), ("90–99", 0.5), ("100–109", 0.0),
                                  ("110–119", 0.0), ("120–129", 0.0), ("130–139", 0.0), ("140–149", 0.5)]


def test_the_bands_add_up_to_the_ticks_time():
    values = [40.0 + (i * 7) % 130 for i in range(500)]
    assert sum(seconds for _label, seconds in band_times(values)) == len(values) * TICK_SECONDS


def test_a_band_starts_at_its_level_and_ends_below_the_next():
    assert band_times([79.99])[-1][0] == "under 80"
    assert band_times([80.0])[-1][0] == "80–89"
    assert band_times([199.9])[-1][0] == "190–199"


def test_200_and_over_is_one_band():
    rows = band_times([200.0, 350.0])
    assert rows[-1] == ("200 and over", 1.0) and len(rows) == 14  # under 80, the twelve bands up to 199, 200 and over


def test_a_session_all_under_80_has_one_row_and_none_has_none():
    assert band_times([50.0, 60.0]) == [("under 80", 1.0)]
    assert band_times([]) == []
