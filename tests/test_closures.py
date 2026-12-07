"""Powered-frunk and tonneau gates. These do not send anything to a car."""

from custom_components.tesla_ble.closures import (
    frunk_close_available,
    frunk_stop_available,
    is_cybertruck,
    powered_frunk,
    preferred_sample,
    reports_tonneau,
    trunk_close_available,
)

CYBERTRUCK = "7G2C00000SA000001"
MODEL_Y = "5YJ30123456789ABC"


def test_cybertruck_vin_is_the_powered_frunk_and_tonneau_fallback():
    assert is_cybertruck(CYBERTRUCK)
    assert not is_cybertruck(MODEL_Y)
    assert powered_frunk(CYBERTRUCK, 0)
    assert not powered_frunk(MODEL_Y, 0)
    assert powered_frunk(MODEL_Y, 5)
    assert powered_frunk(MODEL_Y, None, seen_motion=True)
    assert reports_tonneau(CYBERTRUCK, {}, {})
    assert not reports_tonneau(MODEL_Y, {}, {})
    assert reports_tonneau(MODEL_Y, {"tonneau_percent_open": 40}, {})


def test_stale_closures_poll_does_not_overwrite_a_newer_vcsec_sample():
    older = 0
    newer = 10
    assert preferred_sample(100, newer, 0, older, vcsec_fresh=False) == 100
    assert preferred_sample(100, newer, 0, older, vcsec_fresh=True) == 100
    # A fresh VCSEC reading stays the authority even if carserver is timestamped later.
    assert preferred_sample(100, older, 0, newer, vcsec_fresh=True) == 100
    # Without a fresh VCSEC sample, the newer carserver reading is the fallback.
    assert preferred_sample(100, older, 0, newer, vcsec_fresh=False) == 0
    assert preferred_sample(None, None, 0, newer, vcsec_fresh=False) == 0


def test_cybertruck_tailgate_is_open_only():
    assert not trunk_close_available(CYBERTRUCK)
    assert trunk_close_available(MODEL_Y)
    assert trunk_close_available("5YJ3E1EA0PF000001")
    assert trunk_close_available("7SAXCBE6XPF000001")


def test_frunk_close_only_when_powered_and_open_and_stop_only_while_moving():
    assert frunk_close_available(True, 1)
    assert not frunk_close_available(True, 0)
    assert not frunk_close_available(True, 2)
    assert not frunk_close_available(False, 1)
    assert frunk_stop_available(True, 5)
    assert frunk_stop_available(True, 6)
    assert not frunk_stop_available(True, 1)
    assert not frunk_stop_available(False, 5)
