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


# --- login_whatsapp -------------------------------------------------------------------------

class FakeLocator:
    def __init__(self, visible):
        self._visible = visible  # function that returns True/False

    @property
    def first(self):
        return self

    def filter(self, **kwargs):
        return self

    def is_visible(self, timeout=None):
        return self._visible()

    def or_(self, other):
        return FakeLocator(lambda: self._visible() or other._visible())


class FakePage:
    def __init__(self, logged_in_after_checks):
        self.checks = 0
        self.logged_in_after_checks = logged_in_after_checks

    def goto(self, url, **kwargs):
        self.url = url

    def _logged_in(self):
        self.checks += 1
        return self.logged_in_after_checks is not None and self.checks > self.logged_in_after_checks

    def get_by_test_id(self, test_id):  # "link-device-qr-code": QR code screen, any language
        return FakeLocator(lambda: not self._logged_in())

    def locator(self, selector):
        if selector == "#app div":  # QR code screen (text)
            return FakeLocator(lambda: not self._logged_in())
        return FakeLocator(lambda: self.logged_in_after_checks is not None
                           and self.checks > self.logged_in_after_checks)


class FakeContext:
    def __init__(self, page):
        self.pages = [page]
        self.closed = False

    def close(self):
        self.closed = True


class LoginChromium:
    def __init__(self, page):
        self.context = FakeContext(page)
        self.user_data_dirs = []

    def launch_persistent_context(self, user_data_dir, **kwargs):
        self.user_data_dirs.append(user_data_dir)
        return self.context


class LoginPlaywright:
    def __init__(self, page):
        self.chromium = LoginChromium(page)


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)


def test_login_creates_the_folder_waits_for_the_scan_and_closes_normally(tmp_path, no_sleep):
    page = FakePage(logged_in_after_checks=3)  # QR code shown for a while, then the chat list
    playwright = LoginPlaywright(page)
    profile = tmp_path / "RPA_Profiles" / "WhatsApp"

    module.login_whatsapp(playwright, user_data_dir=profile, espera_sincronizacao_seg=0)

    assert profile.is_dir()
    assert playwright.chromium.user_data_dirs == [str(profile)]
    assert page.url == module.WHATSAPP_URL
    assert playwright.chromium.context.closed


def test_login_times_out_and_still_closes_the_browser(tmp_path, no_sleep):
    page = FakePage(logged_in_after_checks=None)  # nobody scans the QR code
    playwright = LoginPlaywright(page)

    with pytest.raises(TimeoutError, match="Nobody logged in"):
        module.login_whatsapp(playwright, user_data_dir=tmp_path, timeout_login_seg=0)
    assert playwright.chromium.context.closed
