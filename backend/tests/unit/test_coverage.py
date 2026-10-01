from app.services.ingestion.coverage import coverage_allows, is_live_status

FULL_COVERAGE = {
    "fixtures": {"events": True, "lineups": False, "statistics_fixtures": True, "statistics_players": True},
    "standings": True,
    "predictions": False,
}


def test_covered_features_allowed():
    assert coverage_allows(FULL_COVERAGE, "events") is True
    assert coverage_allows(FULL_COVERAGE, "standings") is True
    assert coverage_allows(FULL_COVERAGE, "statistics_fixtures") is True


def test_explicitly_false_features_blocked():
    assert coverage_allows(FULL_COVERAGE, "lineups") is False
    assert coverage_allows(FULL_COVERAGE, "predictions") is False


def test_unknown_coverage_is_optimistic():
    assert coverage_allows(None, "events") is True
    assert coverage_allows({}, "events") is True


def test_live_status_classification():
    assert is_live_status("2H") is True
    assert is_live_status("HT") is True
    assert is_live_status("FT") is False
    assert is_live_status("NS") is False
    assert is_live_status(None) is False
