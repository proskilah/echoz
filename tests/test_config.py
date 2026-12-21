import json

from echoz.config import Settings, migrate_legacy, sanitize

V7 = {
    "language": "es", "theme": "dark", "start_with_windows": True, "minimize_on_close": True,
    "start_minimized": False, "suppress_keys": False, "show_osd": True,
    "osd_fg_color": "#dcb4f2", "osd_position": "Top", "osd_opacity": 0.8, "osd_timeout": 2.5,
    "ducking_enabled": True, "duck_priority_app": "Discord.exe", "duck_target_app": "Spotify.exe",
    "duck_threshold": 0.07, "duck_dim_level": 0.6, "duck_attack": 0.2, "duck_release": 1.5,
    "keys": {"toggle_script": "insert", "focus_mode": "delete", "volume_up": "volume up",
             "volume_down": "volume down", "next_track": "right", "prev_track": "left", "play_pause": None},
    "processes": [{"name": "Spotify.exe", "key": "s"}, {"name": "Discord.exe", "key": "d"},
                  {"name": "Spotify.exe", "key": "x"}, {"name": None, "key": None}],
}


def test_migrate_v7():
    d = migrate_legacy(V7)
    assert d["hotkeys"]["toggle"] == "Insert"
    assert d["hotkeys"]["focus"] == "Delete"
    assert d["hotkeys"]["volume_up"] == "VolumeUp"
    assert d["hotkeys"]["media_next"] == "Right"
    assert d["hotkeys"]["media_prev"] == "Left"
    assert [a["id"] for a in d["apps"]] == ["spotify", "discord"]   # duplicados y vacíos fuera
    assert d["apps"][0]["hotkey"] == "S"
    assert d["osd"]["position"] == "top"
    assert d["osd"]["opacity"] == 0.8
    assert d["close_to_tray"] is True
    assert d["suppress_keys"] is False
    assert d["accent"] == "#dcb4f2"
    dk = d["ducking"]
    assert dk["enabled"] and dk["voice_apps"] == ["discord"] and dk["target_apps"] == ["spotify"]
    assert abs(dk["reduce_to"] - 0.4) < 1e-9


def test_sanitize_clamps_and_defaults():
    d = sanitize({"volume_step": 999, "osd": {"position": "left", "opacity": 7},
                  "ducking": {"threshold": -1}, "language": "xx", "accent": "red"})
    assert d["volume_step"] == 20
    assert d["osd"]["position"] == "bottom" and d["osd"]["opacity"] == 1.0
    assert d["ducking"]["threshold"] == 0.001
    assert d["language"] == "es" and d["accent"].startswith("#")
    assert d["hotkeys"]["toggle"] == "Insert"


def test_settings_load_migrates_and_saves(tmp_path):
    legacy = tmp_path / "config.json"
    legacy.write_text(json.dumps(V7), encoding="utf-8")
    s = Settings(tmp_path / "settings.json", legacy).load()
    assert s.migrated
    assert (tmp_path / "settings.json").exists()
    assert json.loads(legacy.read_text()) == V7       # el antiguo no se toca
    s2 = Settings(tmp_path / "settings.json", legacy).load()
    assert not s2.migrated and s2["apps"][0]["id"] == "spotify"


def test_broken_settings_recovered(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text("{not json", encoding="utf-8")
    s = Settings(p, tmp_path / "none.json").load()
    assert s["hotkeys"]["toggle"] == "Insert"
    assert (tmp_path / "settings.broken.json").exists()


def test_binding_owner(tmp_path):
    s = Settings(tmp_path / "s.json", tmp_path / "n.json").load()
    s.pin_app("spotify", "Spotify")["hotkey"] = "S"
    assert s.binding_owner("insert") == "hotkey:toggle"
    assert s.binding_owner("s") == "app:spotify"
    assert s.binding_owner("F9") is None
