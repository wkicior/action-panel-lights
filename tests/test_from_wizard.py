import from_wizard

WIZ = [{"name": "P", "id": "bf1", "ip": "192.168.1.9", "key": "abc123", "mac": "xx"}]


def test_convert_maps_key_to_local_key_and_keeps_id_ip():
    out = from_wizard.convert(WIZ, {"panels": []})
    assert out["panels"] == [
        {"id": "bf1", "ip": "192.168.1.9", "local_key": "abc123", "version": 3.3}
    ]


def test_convert_prefers_existing_probed_version():
    base = {"panels": [{"id": "bf1", "ip": "old", "local_key": "old", "version": 3.5}]}
    out = from_wizard.convert(WIZ, base)  # wizard has no version
    assert out["panels"][0]["version"] == 3.5
    assert out["panels"][0]["local_key"] == "abc123"  # key still refreshed
    assert out["panels"][0]["ip"] == "192.168.1.9"


def test_convert_uses_wizard_version_then_default():
    out = from_wizard.convert([{"id": "n", "ip": "1.2.3.4", "key": "k", "version": "3.4"}], {"panels": []})
    assert out["panels"][0]["version"] == 3.4
    out2 = from_wizard.convert([{"id": "n2", "ip": "1.2.3.4", "key": "k"}], {"panels": []})
    assert out2["panels"][0]["version"] == 3.3


def test_convert_preserves_base_breathe_colors_timing():
    base = {"breathe": False, "colors": {"busy": [255, 0, 0]}, "timing": {"timeout_s": 2}, "panels": []}
    out = from_wizard.convert(WIZ, base)
    assert out["breathe"] is False
    assert out["colors"] == {"busy": [255, 0, 0]}
    assert out["timing"] == {"timeout_s": 2}
