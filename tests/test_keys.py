from echoz.core import keys
from echoz.core.keys import Binding


def test_parse_simple_and_combo():
    assert Binding.parse("Insert") == Binding(0x2D, 0)
    b = Binding.parse("ctrl+shift+s")
    assert b == Binding(0x53, keys.MOD_CTRL | keys.MOD_SHIFT)
    assert b.to_text() == "Ctrl+Shift+S"


def test_legacy_keyboard_names():
    assert keys.normalize("volume up") == "VolumeUp"
    assert keys.normalize("volume down") == "VolumeDown"
    assert keys.normalize("insert") == "Insert"
    assert keys.normalize("page up") == "PageUp"
    assert keys.normalize("s") == "S"
    assert keys.normalize("f13") == "F13"
    assert keys.normalize("play/pause media") == "MediaPlayPause"


def test_numpad_plus_and_invalid():
    assert keys.normalize("Num+") == "Num+"
    assert keys.normalize("Ctrl+Num+") == "Ctrl+Num+"
    assert keys.normalize("") is None
    assert keys.normalize("nonsense") is None
    assert keys.normalize("ctrl") is None


def test_roundtrip_all_names():
    for vk, name in keys.VK_NAMES.items():
        assert Binding.parse(name) == Binding(vk, 0), name
        assert Binding.parse("Alt+" + name) == Binding(vk, keys.MOD_ALT), name


def test_display():
    assert keys.display("VolumeUp") == "Vol +"
    assert keys.display("Ctrl+Right") == "Ctrl + →"
