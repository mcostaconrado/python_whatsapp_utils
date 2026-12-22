"""enviar_mensagem: selectors that must work in both WhatsApp Web languages (no browser)."""
import pytest

from whatsapp_utils.EnviaMensagem import NOME_BOTAO_ENVIAR


@pytest.mark.parametrize("name", ["Enviar", "Send", "send"])
def test_send_button_matches_portuguese_and_english(name):
    assert NOME_BOTAO_ENVIAR.match(name)


@pytest.mark.parametrize("name", ["Send voice message", "Enviar mensagem de voz", "Sending"])
def test_send_button_does_not_match_other_buttons(name):
    assert not NOME_BOTAO_ENVIAR.match(name)


from whatsapp_utils.EnviaMensagem import (  # noqa: E402
    NOME_BOTAO_ANEXAR, NOME_OPCAO_DOCUMENTO, NOME_OPCAO_FOTOS,
)


@pytest.mark.parametrize("pattern, names", [
    (NOME_BOTAO_ANEXAR, ["Anexar", "Attach"]),
    (NOME_OPCAO_DOCUMENTO, ["Documento", "Document"]),
    (NOME_OPCAO_FOTOS, ["Fotos e vídeos", "Fotos e videos", "Photos & videos", "Photos and videos"]),
])
def test_attach_names_match_portuguese_and_english(pattern, names):
    for name in names:
        assert pattern.match(name), name


@pytest.mark.parametrize("pattern, name", [
    (NOME_OPCAO_DOCUMENTO, "Documentos recentes"),
    (NOME_OPCAO_FOTOS, "Camera"),
    (NOME_OPCAO_FOTOS, "Câmera"),
    (NOME_BOTAO_ANEXAR, "Remove attachment"),
])
def test_attach_names_do_not_match_other_entries(pattern, name):
    assert not pattern.match(name)


# --- caption box of the attachment preview ----------------------------------------------------

import whatsapp_utils.EnviaMensagem as em  # noqa: E402


class _Box:
    def __init__(self, name, visible):
        self.name, self.visible = name, visible

    @property
    def first(self):
        return self

    def is_visible(self, timeout=None):
        return self.visible


class _PreviewPage:
    def __init__(self, caption_visible, legacy_visible):
        self.boxes = {em.SELETOR_LEGENDA: _Box("caption", caption_visible),
                      em.SELETOR_LEGENDA_ANTIGA: _Box("preview-txt", legacy_visible)}

    def locator(self, selector):
        return self.boxes[selector]


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(em.time, "sleep", lambda seconds: None)


def test_caption_box_is_preferred_over_the_document_preview_area(no_sleep):
    """Pressing Enter in preview-txt sent the document without its text."""
    assert em._caixa_legenda(_PreviewPage(caption_visible=True, legacy_visible=True)).name == "caption"


def test_older_layout_falls_back_to_preview_txt(no_sleep):
    assert em._caixa_legenda(_PreviewPage(caption_visible=False, legacy_visible=True)).name == "preview-txt"


def test_preview_that_never_opens_is_a_playwright_timeout(no_sleep, monkeypatch):
    """Before anything is submitted: a Playwright timeout (System Exception, safe to retry)."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
    with pytest.raises(PlaywrightTimeoutError):
        em._caixa_legenda(_PreviewPage(caption_visible=False, legacy_visible=False), timeout_seg=0)
