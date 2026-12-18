import pytest

from nexo.core.units import convert


@pytest.mark.parametrize("text, display, unit", [
    ("10 km", "6,21371", "mi"),
    ("5 kg para lb", "11,0231", "lb"),
    ("100 f", "37,7778", "°C"),
    ("37 °C", "98,6", "°F"),
    ("2 GB em MiB", "1.907,35", "MiB"),
    ("60 mph", "96,5606", "km/h"),
    ("2*3 km", "3,72823", "mi"),
])
def test_convert(text, display, unit):
    c = convert(text)
    assert c is not None
    assert c.calculation.display == display
    assert c.target.symbol == unit


@pytest.mark.parametrize("text", ["iphone 15", "windows 11 pro", "10 km em kg", "top 10 s", "firefox"])
def test_not_conversions(text):
    assert convert(text) is None
