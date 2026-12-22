"""enviar_mensagem: selectors that must work in both WhatsApp Web languages (no browser)."""
import pytest

from whatsapp_utils.EnviaMensagem import NOME_BOTAO_ENVIAR


@pytest.mark.parametrize("name", ["Enviar", "Send", "send"])
def test_send_button_matches_portuguese_and_english(name):
    assert NOME_BOTAO_ENVIAR.match(name)


@pytest.mark.parametrize("name", ["Send voice message", "Enviar mensagem de voz", "Sending"])
def test_send_button_does_not_match_other_buttons(name):
    assert not NOME_BOTAO_ENVIAR.match(name)
