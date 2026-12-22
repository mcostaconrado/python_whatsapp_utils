"""abrir_conversa: timing of the search and of the chat opening (no browser)."""
import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

import whatsapp_utils.AbreConversa as module


class State:
    def __init__(self, result_exists=True):
        self.result_exists = result_exists
        self.chat_open = False
        self.clicked = False
        self.fills = []


class Header:
    """'#main header' with the chat name: appears only some time after the result is clicked."""

    def __init__(self, state):
        self.state = state

    def get_by_text(self, pattern):
        return self

    @property
    def first(self):
        return self

    def is_visible(self, timeout=None):  # like Playwright: returns at once, never waits
        return self.state.chat_open

    def wait_for(self, state="visible", timeout=None):
        if self.state.clicked:  # the chat finishes opening within the wait
            self.state.chat_open = True
            return
        raise PlaywrightTimeoutError("header not visible")


class SearchBox:
    def __init__(self, state):
        self.state = state

    @property
    def first(self):
        return self

    def fill(self, text):
        self.state.fills.append(text)


class Result:
    def __init__(self, state):
        self.state = state

    def filter(self, **kwargs):
        return self

    @property
    def first(self):
        return self

    def is_visible(self, timeout=None):  # never waits: results are still loading
        return False

    def wait_for(self, state="visible", timeout=None):
        if not self.state.result_exists:
            raise PlaywrightTimeoutError("no result")

    def click(self):
        self.state.clicked = True


class FakePage:
    def __init__(self, state):
        self.state = state

    def locator(self, selector):
        if selector == "#main header":
            return Header(self.state)
        if selector == "#pane-side span":
            return Result(self.state)
        return SearchBox(self.state)


@pytest.fixture(autouse=True)
def no_expect(monkeypatch):
    class Expectation:
        def to_have_value(self, *args, **kwargs):
            pass

    monkeypatch.setattr(module, "expect", lambda locator: Expectation())


def test_chat_name_is_typed_only_once():
    """Typing it again while the chat opens would put the name in the message box."""
    state = State()
    module.abrir_conversa(FakePage(state), "Conrado Costa", timeout_segundos=20)
    assert state.fills == ["Conrado Costa"]
    assert state.chat_open


def test_slow_search_result_is_waited_for_not_reported_as_no_access():
    state = State(result_exists=True)
    module.abrir_conversa(FakePage(state), "Team", timeout_segundos=20)
    assert state.clicked


def test_no_search_result_is_a_business_exception():
    state = State(result_exists=False)
    with pytest.raises(module.BusinessRuleException, match="não tem acesso"):
        module.abrir_conversa(FakePage(state), "Unknown chat", timeout_segundos=20)
