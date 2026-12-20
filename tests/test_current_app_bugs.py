"""Current-app bugs from docs/REBUILD_PLAN.md section 4c, kept as regression tests.

Phase 0 wrote these as strict expected failures against the legacy Qt modules. Phase 5 fixes
them in the rebuild (the API and web UI), so each test now calls the rebuild's implementation with
the same inputs and expected output. The legacy Qt app keeps its own behaviour; these tests do not
cover it.
"""

import math

from urdf2dt.counts import link_count
from urdf2dt_api.display import angle_display, decimal
from urdf2dt_api.recent import visible_recent


def test_dh_table_shows_four_decimals_by_default():
    assert decimal(-0.0825) == "-0.0825"


def test_recent_list_shows_only_existing_files(tmp_path):
    existing = tmp_path / "arm.urdf"
    existing.write_text("<robot name='arm'/>", encoding="utf-8")
    records = [{"path": str(existing), "kind": "URDF"},
               {"path": str(tmp_path / "gone.urdf"), "kind": "URDF"}]
    assert [record["path"] for record in visible_recent(records)] == [str(existing)]


def test_link_count_comes_from_one_function():
    assert link_count(("base", "a", "b")) == 3


def test_angles_can_be_shown_in_degrees():
    assert angle_display(math.pi, "deg") == "180.0000"
