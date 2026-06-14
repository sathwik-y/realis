from vic.diffing.models import Change
from vic.diffing.semver import next_version, overall_bump


def ch(impact):
    return Change("X", "GET /a", "detail", impact == "MAJOR", impact)


def test_overall_bump_takes_max():
    assert overall_bump([]) == "NONE"
    assert overall_bump([ch("PATCH"), ch("MINOR")]) == "MINOR"
    assert overall_bump([ch("MINOR"), ch("MAJOR")]) == "MAJOR"


def test_next_version():
    assert next_version("1.2.3", "MAJOR") == "2.0.0"
    assert next_version("1.2.3", "MINOR") == "1.3.0"
    assert next_version("1.2.3", "PATCH") == "1.2.4"
    assert next_version("1.2.3", "NONE") == "1.2.3"
    assert next_version("garbage", "MINOR") == "0.1.0"
