"""abrir_whatsapp: which profile folder is used (no browser is opened)."""
from pathlib import Path

import pytest

import whatsapp_utils.AbreWhatsApp as module


class FakeChromium:
    """Records the user-data folder, then stops the call with the module's BusinessRuleException."""

    def __init__(self):
        self.user_data_dirs = []

    def launch_persistent_context(self, user_data_dir, **kwargs):
        self.user_data_dirs.append(user_data_dir)
        raise module.BusinessRuleException("stop here")


class FakePlaywright:
    def __init__(self):
        self.chromium = FakeChromium()


def test_default_is_resources_in_the_current_folder(monkeypatch, tmp_path):
    """Original behaviour, kept for robots that don't pass user_data_dir."""
    monkeypatch.chdir(tmp_path)
    playwright = FakePlaywright()
    with pytest.raises(module.BusinessRuleException):
        module.abrir_whatsapp(playwright)
    assert playwright.chromium.user_data_dirs == [str(tmp_path.resolve() / "Resources")]


def test_user_data_dir_is_used_when_given(tmp_path):
    playwright = FakePlaywright()
    profile = tmp_path / "Profile"
    with pytest.raises(module.BusinessRuleException):
        module.abrir_whatsapp(playwright, user_data_dir=str(profile))
    assert playwright.chromium.user_data_dirs == [str(Path(profile))]
