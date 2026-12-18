"""Keep the tests away from the player's real settings (graphics style, pop-up options, remembered paths)."""
import pytest

try:
    from PySide6.QtCore import QSettings
except ImportError:                                  # PySide6 missing: the GUI tests skip themselves
    QSettings = None


@pytest.fixture(autouse=True, scope="session")
def _isolated_qsettings(tmp_path_factory):
    if QSettings is None:
        yield
        return
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path_factory.mktemp("qsettings")))
    yield


@pytest.fixture(autouse=True)
def _fresh_settings_file(tmp_path, monkeypatch):
    """Every test gets its own empty settings file (LOSTEXPEDITION_SETTINGS_FILE, see gui/assets.settings()), so it never
    sees the player's real options (on Windows they live in the registry) or what another test left behind."""
    monkeypatch.setenv("LOSTEXPEDITION_SETTINGS_FILE", str(tmp_path / "settings.ini"))
