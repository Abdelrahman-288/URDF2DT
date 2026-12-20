"""Current-app bugs from docs/REBUILD_PLAN.md section 4c, kept as expected failures.

Each test states the behaviour the rebuild must deliver. They are strict
xfails: when a fix lands, the test starts passing (XPASS), which fails the
suite, so the marker is removed on purpose. Each xfail is limited to the
failure that is expected today (raises=...), so an unrelated error still
shows up as a failure.
"""

import pytest


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DH table rounds to 3 decimals; 4 decimals by default is required (plan 4c)")
def test_dh_table_shows_four_decimals_by_default():
    from urdf2dt.ui.number_display import decimal

    assert decimal(-0.0825) == "-0.0825"


@pytest.mark.xfail(strict=True, raises=ImportError,
                   reason="recent-files filter does not exist yet; missing files still listed as unavailable")
def test_recent_list_shows_only_existing_files(tmp_path):
    from urdf2dt.ui.welcome import visible_recent

    existing = tmp_path / "arm.urdf"
    existing.write_text("<robot name='arm'/>", encoding="utf-8")
    records = [{"path": str(existing), "kind": "URDF"},
               {"path": str(tmp_path / "gone.urdf"), "kind": "URDF"}]
    assert [record["path"] for record in visible_recent(records)] == [str(existing)]


@pytest.mark.xfail(strict=True, raises=ImportError,
                   reason="no single link-count function yet; desktop and parser count links differently (plan 4c)")
def test_link_count_comes_from_one_function():
    from urdf2dt.counts import link_count

    assert link_count(("base", "a", "b")) == 3


@pytest.mark.xfail(strict=True, raises=ImportError,
                   reason="angles are shown in radians only; no degree/radian display function yet (plan 4c)")
def test_angles_can_be_shown_in_degrees():
    from urdf2dt.ui.number_display import angle_display

    assert angle_display(3.141592653589793, "deg") == "180.0000"
