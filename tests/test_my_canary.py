"""Unit tests for Bonus B1 (StickyRouter) and Bonus B2 (PSI drift)."""

import pytest

from lab.canary import StickyRouter
from lab.drift import drift_level, psi


def _find_session_in_range(router: StickyRouter, low: int, high: int, prefix: str = "sess") -> str:
    for i in range(10000):
        sid = f"{prefix}-{i}"
        if low <= router.bucket(sid) < high:
            return sid
    raise AssertionError(f"Could not find session with bucket in [{low}, {high})")


def test_ramp_up_does_not_flip_open_sessions():
    """Ramping canary 5% -> 25% -> 50% must keep open sessions pinned to their initial cohort.
    This test fails if assign() re-evaluates bucket(session_id) < canary_percent on every turn.
    """
    router = StickyRouter(salt="day26-test")
    router.set_percent(5)

    # Session with bucket in [5, 25): initially assigned to "stable" at 5%
    s_mid = _find_session_in_range(router, 5, 25, prefix="mid")
    # Session with bucket in [25, 50): initially assigned to "stable" at 5%
    s_high = _find_session_in_range(router, 25, 50, prefix="high")
    # Session with bucket in [0, 5): initially assigned to "canary" at 5%
    s_low = _find_session_in_range(router, 0, 5, prefix="low")

    assert router.assign(s_mid) == "stable"
    assert router.assign(s_high) == "stable"
    assert router.assign(s_low) == "canary"

    # Ramp 5% -> 25% -> 50%
    for pct in (25, 50):
        router.set_percent(pct)
        assert router.assign(s_mid) == "stable"
        assert router.assign(s_high) == "stable"
        assert router.assign(s_low) == "canary"

    # A brand new session with bucket in [25, 50) opened at 50% goes to canary
    s_new = _find_session_in_range(router, 25, 50, prefix="new")
    assert router.assign(s_new) == "canary"


def test_abort_stops_new_canary_and_returns_sorted_drain_list():
    """abort() sets canary_percent=0, sends all new sessions to stable, keeps existing
    canary sessions sticky until drained, and returns sorted active canary session IDs.
    """
    router = StickyRouter(salt="day26-abort")
    router.set_percent(50)

    c_b = _find_session_in_range(router, 0, 50, prefix="ticket-z")
    c_a = _find_session_in_range(router, 0, 50, prefix="ticket-a")
    s_stable = _find_session_in_range(router, 50, 100, prefix="ticket-s")

    assert router.assign(c_b) == "canary"
    assert router.assign(c_a) == "canary"
    assert router.assign(s_stable) == "stable"

    to_drain = router.abort()
    assert router.aborted is True
    assert router.canary_percent == 0
    assert to_drain == sorted([c_a, c_b])

    # Existing canary sessions stay sticky until ended
    assert router.assign(c_a) == "canary"
    assert router.assign(c_b) == "canary"

    # New session with bucket < 50 must route to stable after abort
    s_after = _find_session_in_range(router, 0, 10, prefix="after-abort")
    assert router.assign(s_after) == "stable"

    # Once drained (end_session), re-opening routes to stable
    router.end_session(c_a)
    assert router.assign(c_a) == "stable"


def test_psi_identity_and_missing_keys():
    dist = {"giao_tre": 0.4, "hang_hong": 0.3, "khac": 0.3}
    assert psi(dist, dist) == pytest.approx(0.0, abs=1e-12)
    shifted = {"giao_tre": 0.1, "hang_hong": 0.6, "sai_dia_chi": 0.3}
    val = psi(dist, shifted)
    assert val > 0.2
    assert drift_level(val) == "drift"
