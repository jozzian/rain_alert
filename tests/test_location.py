"""
Tests for Switzerland-only location resolution.

The bot supports Switzerland and nothing else, by design. The behaviour
worth protecting is the *loud* failure: Open-Meteo's geocoding endpoint
matches place names rather than postal codes, so a non-Swiss code returns a
plausible foreign town instead of an error. Resolution must reject that
rather than silently forecast the wrong continent.

No network access: the geocoder is stubbed throughout.
"""
import importlib.util
import sys
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parent.parent


def load_bot(monkeypatch, **env):
    """Import rain_alert fresh with the given environment."""
    for key in ("POSTAL_CODE", "LATITUDE", "LONGITUDE",
                "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)

    spec = importlib.util.spec_from_file_location(
        "rain_alert_undertest", ROOT / "rain_alert.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["rain_alert_undertest"] = module
    spec.loader.exec_module(module)
    return module


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def stub_geocoder(monkeypatch, module, results):
    monkeypatch.setattr(
        module.requests, "get", lambda *a, **k: FakeResponse({"results": results})
    )


# --- format validation ----------------------------------------------------

@pytest.mark.parametrize("code", ["1000", "8001", "9999", "8910"])
def test_valid_swiss_postcodes(monkeypatch, code):
    bot = load_bot(monkeypatch)
    assert bot.is_valid_swiss_postcode(code)


@pytest.mark.parametrize("code", [
    "999",       # too short
    "10115",     # five digits (Berlin)
    "0999",      # below the Swiss range
    "SW1A",      # not numeric
    "",
    "80 01",
])
def test_rejects_non_swiss_postcodes(monkeypatch, code):
    bot = load_bot(monkeypatch)
    assert not bot.is_valid_swiss_postcode(code)


# --- resolution -----------------------------------------------------------

def test_resolves_swiss_postcode(monkeypatch):
    bot = load_bot(monkeypatch, POSTAL_CODE="8001")
    stub_geocoder(monkeypatch, bot, [
        {"name": "Cape Town", "country_code": "ZA",
         "latitude": -33.92, "longitude": 18.42},
        {"name": "Zurich", "country_code": "CH", "admin1": "Zurich",
         "latitude": 47.3667, "longitude": 8.55},
    ])
    lat, lon, name = bot.resolve_location()
    # The Swiss result must win even though it is not first.
    assert (round(lat, 2), round(lon, 2)) == (47.37, 8.55)
    assert "Zurich" in name


def test_rejects_five_digit_postcode_before_any_request(monkeypatch):
    """A German postcode must fail on format, without reaching the network."""
    bot = load_bot(monkeypatch, POSTAL_CODE="10115")

    def explode(*a, **k):
        raise AssertionError("geocoder must not be called for a bad format")

    monkeypatch.setattr(bot.requests, "get", explode)
    with pytest.raises(ValueError, match="not a Swiss postcode"):
        bot.resolve_location()


def test_no_swiss_match_raises_instead_of_using_foreign_result(monkeypatch):
    """
    The regression that motivated this: a well-formed code whose only
    geocoding hits are foreign must raise, not silently forecast abroad.
    """
    bot = load_bot(monkeypatch, POSTAL_CODE="1234")
    stub_geocoder(monkeypatch, bot, [
        {"name": "New York", "country_code": "US",
         "latitude": 40.71, "longitude": -74.01},
    ])
    with pytest.raises(ValueError, match="did not match any Swiss location"):
        bot.resolve_location()


def test_explicit_coordinates_still_work(monkeypatch):
    bot = load_bot(monkeypatch, LATITUDE="47.3769", LONGITUDE="8.5417")
    lat, lon, _ = bot.resolve_location()
    assert (round(lat, 2), round(lon, 2)) == (47.38, 8.54)


def test_network_failure_falls_back_to_coordinates(monkeypatch):
    """A transient geocoder outage is not a bad postcode."""
    bot = load_bot(monkeypatch, POSTAL_CODE="8001",
                   LATITUDE="47.3769", LONGITUDE="8.5417")

    def boom(*a, **k):
        raise requests.RequestException("network down")

    monkeypatch.setattr(bot.requests, "get", boom)
    lat, lon, _ = bot.resolve_location()
    assert (round(lat, 2), round(lon, 2)) == (47.38, 8.54)


def test_no_location_configured_raises(monkeypatch):
    bot = load_bot(monkeypatch)
    with pytest.raises(ValueError, match="Switzerland only"):
        bot.resolve_location()
