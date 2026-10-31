"""Override rows under a retired telemetry name are renamed: EngPCT to
EnginePCT anywhere, and EngRPM on MSFS, where it carried the percent of
maximum, to EnginePCT; a SimVar row declared Percent Over 100 is requested in
percent and an L:var row keeps its scale.  Other names are left as they are."""
import xml.etree.ElementTree as ET

import pytest

from telemffb.utils.settings import migrate_telemetry_names_userconfig

pytestmark = [pytest.mark.unit]


def row(tag, **fields):
    return "<%s>%s</%s>" % (tag, "".join("<%s>%s</%s>" % (k, v, k) for k, v in fields.items()), tag)


def write_config(path, rows):
    path.write_text('<?xml version="1.0"?>\n<TelemFFB_v3>\n' + "\n".join(rows) + "\n</TelemFFB_v3>\n",
                    encoding="utf-8")


def overrides(path):
    return {e.findtext("model"): {c.tag: (c.text or "").strip() for c in e}
            for e in ET.parse(path).getroot().findall("sc_overrides")}


@pytest.fixture
def user(tmp_path):
    return tmp_path / "userconfig_v3.xml"


def test_msfs_percent_rows_are_renamed_once_and_simvars_requested_in_percent(user):
    write_config(user, [
        row("sc_overrides", name="EngRPM", model="FlyInside B206.*", sim="MSFS",
            var="L:Aircraft.Engine.1.Turbine.N2.Smooth", sc_unit="Percent Over 100"),
        row("sc_overrides", name="EngRPM:1", model="Twin.*", sim="MSFS",
            var="L:Eng2.N2", sc_unit="Percent Over 100", scale="0.5"),
        row("sc_overrides", name="EngRPM", model="Jet.*", sim="MSFS",
            var="TURB ENG N1", sc_unit="Percent Over 100"),
        row("sc_overrides", name="EngRPM", model="Old.*", sim="MSFS",
            var="L:Custom.Pct", sc_unit="percent"),
    ])
    assert migrate_telemetry_names_userconfig(str(user)) is True
    rows = overrides(user)
    assert rows["FlyInside B206.*"]["name"] == "EnginePCT"
    assert "scale" not in rows["FlyInside B206.*"]
    assert rows["Twin.*"]["name"] == "EnginePCT:1"
    assert rows["Twin.*"]["scale"] == "0.5"
    assert rows["Jet.*"]["name"] == "EnginePCT"
    assert rows["Jet.*"]["sc_unit"] == "percent"
    assert "scale" not in rows["Jet.*"]
    assert rows["Old.*"]["name"] == "EnginePCT"
    assert rows["Old.*"]["sc_unit"] == "percent"
    assert "scale" not in rows["Old.*"]
    assert migrate_telemetry_names_userconfig(str(user)) is False
    assert overrides(user) == rows


def test_engpct_renames_anywhere_and_other_names_are_left_alone(user):
    write_config(user, [
        row("sc_overrides", name="EngRPM", model="Cessna.*", sim="XPLANE",
            var="sim/cockpit2/engine/indicators/engine_speed_rpm", sc_unit="float"),
        row("sc_overrides", name="EngRPM", model="Unsimmed.*",
            var="sim/flightmodel/engine/ENGN_tacrad", sc_unit="float"),
        row("sc_overrides", name="EngPCT:1", model="Citation.*", sim="XPLANE",
            var="sim/flightmodel/engine/ENGN_N1_", sc_unit="Percent Over 100"),
        row("sc_overrides", name="RotorRPM", model="FlyInside B47.*", sim="MSFS",
            var="L:Aircraft.Rotor.RPM.Percent", sc_unit="Percent Over 100", scale="3.6"),
    ])
    assert migrate_telemetry_names_userconfig(str(user)) is True
    rows = overrides(user)
    assert rows["Cessna.*"]["name"] == "EngRPM"      # not MSFS: left alone
    assert rows["Unsimmed.*"]["name"] == "EngRPM"    # a dataref path: not MSFS
    assert rows["Citation.*"] == {"name": "EnginePCT:1", "model": "Citation.*", "sim": "XPLANE",
                                  "var": "sim/flightmodel/engine/ENGN_N1_", "sc_unit": "Percent Over 100"}
    assert rows["FlyInside B47.*"]["name"] == "RotorRPM"
    assert rows["FlyInside B47.*"]["scale"] == "3.6"
