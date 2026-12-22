import logging
import re
import time
from pathlib import Path
from typing import Iterable
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

logger = logging.getLogger(__name__)

EXTENSOES_IMAGEM = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tiff", ".webp"}

# --- Selectors -----------------------------------------------------------------------------
# WhatsApp Web shows its UI in the language the browser had when the profile logged in
# (Portuguese or English). Names below accept both; language-independent attributes
# (data-testid, role) come first where WhatsApp offers them.

# Main message box ("Digite uma mensagem" / "Type a message to <chat>")
SELETOR_CAMPO_MENSAGEM = (
    '#main footer div[role="textbox"][data-testid="conversation-compose-box-input"], '
    '#main div[role="textbox"][aria-label*="Digite uma mensagem"], '
    '#main div[role="textbox"][aria-label*="Type a message"], '
    '#main footer div[role="textbox"]'
)
# Send button of the message box
NOME_BOTAO_ENVIAR = re.compile(r"^(Enviar|Send)$", re.IGNORECASE)
# "+" button that opens the attach menu
NOME_BOTAO_ANEXAR = re.compile(r"^(Anexar|Attach)$", re.IGNORECASE)
# Attach menu entries
NOME_OPCAO_DOCUMENTO = re.compile(r"^(Documento|Document)$", re.IGNORECASE)
NOME_OPCAO_FOTOS = re.compile(r"^(Fotos.*v[ií]deos|Photos.*videos)$", re.IGNORECASE)
# Caption box of the attachment preview, for photos AND documents
# ("Adicione uma legenda" / "Add a caption"). WhatsApp copies the typed text into it.
SELETOR_LEGENDA = (
    'div[role="textbox"][data-testid="media-caption-input-container"], '
    'div[role="textbox"][aria-label*="legenda" i], '
    'div[role="textbox"][aria-label*="caption" i]'
)
# Older layout: the document preview's own text area
SELETOR_LEGENDA_ANTIGA = '[data-testid="preview-txt"]'

# "Waiting to send" clock on the last message
SELETOR_PENDENTE = (
    'span[aria-label*="Pendente"], span[aria-label*="Pending"], '
    '#main [data-icon="msg-time"]'
)


def enviar_mensagem(
    page: Page,
    mensagem: str = "",
    caminhos_anexos: Iterable[str | Path] | None = None,
    timeout_envio_seg: int = 90,
) -> None:
    """
    Equivalente ao workflow EnvioMensagem.xaml.
    Limpa rascunhos, preenche mensagem (com suporte a @menção),
    anexa arquivos/imagens via FileChooser (sem abrir diálogo do Windows),
    envia e aguarda o ícone 'Pendente' desaparecer.
    Works with WhatsApp Web in Portuguese or English.

    Raises the built-in TimeoutError only when the message was submitted but not confirmed
    in time (Playwright's own timeouts, before sending, are a different class).
    """
    anexos = [str(Path(p).resolve()) for p in (caminhos_anexos or [])]
    if not mensagem and not anexos:
        logger.warning("Nenhuma mensagem ou anexo informado para envio.")
        return

    campo_msg = page.locator(SELETOR_CAMPO_MENSAGEM).first

    # 1. RetryScope (3x, intervalo 1s): limpa qualquer resquício de mensagem antiga
    for tentativa in range(1, 4):

        # Tenta limpar via fill("") ou focus() + Ctrl+A + Backspace
        campo_msg.fill("")

        if campo_msg.inner_text().strip() != "":
            campo_msg.focus()
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
    # 2. Se houver mensagem de texto
    if mensagem:
        # Padroniza menções @xxxx(x)-xxxx
        tem_marcacao = bool(re.search(r"@(\d{5}|\d{4})-?(\d{4})", mensagem))
        if tem_marcacao:
            mensagem = re.sub(r"@(\d{5}|\d{4})-?(\d{4})", r"@\1-\2", mensagem)

        campo_msg.click()
        # insert_text evita que quebras de linha enviem a mensagem antes da hora
        page.keyboard.insert_text(mensagem)

        if tem_marcacao:
            # Tenta clicar no popover de menção (equivalente ao ContinueOnError=True)
            popover = page.locator('#wa-popovers-bucket div[role="button"], #wa-popovers-bucket li').first
            try:
                popover.click(timeout=500)
            except PlaywrightTimeoutError:
                logger.debug("Popover de marcação não apareceu.")

        time.sleep(1)

    # 3. Se houver anexos (imagens ou documentos)
    if anexos:
        sao_imagens = all(Path(p).suffix.lower() in EXTENSOES_IMAGEM for p in anexos)

        # Scoped to the chat footer: the attachment preview has another "Attach" button
        page.locator("#main footer").get_by_role("button", name=NOME_BOTAO_ANEXAR).first.click()

        nome_opcao = NOME_OPCAO_FOTOS if sao_imagens else NOME_OPCAO_DOCUMENTO
        # Menu entries are role="menuitem" buttons; the text match is the older layout
        opcao = page.get_by_role("menuitem", name=nome_opcao).or_(
            page.locator("#app span").filter(has_text=nome_opcao)
        ).first

        with page.expect_file_chooser() as fc_info:
            opcao.click()

        fc_info.value.set_files(anexos)

    # 4. Envio da mensagem
    if anexos:
        legenda = _caixa_legenda(page)
        # The text goes out as the attachment's caption. WhatsApp copies it from the message
        # box; if it did not, type it in the caption box.
        if mensagem and not legenda.inner_text().strip():
            legenda.click()
            page.keyboard.insert_text(mensagem)
        legenda.press("Enter")
    else:
        page.locator("#main footer").get_by_role("button", name=NOME_BOTAO_ENVIAR).first.click()

    # 5. Aguarda o ícone 'Pendente' desaparecer
    icone_pendente = page.locator(SELETOR_PENDENTE)
    try:
        # Pequena espera para dar tempo do ícone aparecer antes de aguardar desaparecer
        if icone_pendente.first.is_visible(timeout=2000):
            icone_pendente.first.wait_for(state="hidden", timeout=timeout_envio_seg * 1000)
        logger.info("Mensagem enviada com sucesso")
    except PlaywrightTimeoutError as exc:
        raise TimeoutError("Envio não pôde ser confirmado no tempo limite") from exc

    if anexos:
        _limpar_rascunho(page, campo_msg)


def _caixa_legenda(page: Page, timeout_seg: int = 30):
    """Waits for the attachment preview and returns its caption box (current layout first)."""
    legenda = page.locator(SELETOR_LEGENDA).first
    antiga = page.locator(SELETOR_LEGENDA_ANTIGA).first
    limite = time.monotonic() + timeout_seg
    while time.monotonic() < limite:
        if legenda.is_visible():
            return legenda
        if antiga.is_visible():
            # The current layout renders the caption box a moment after the file preview
            time.sleep(1)
            return legenda if legenda.is_visible() else antiga
        time.sleep(0.3)
    raise PlaywrightTimeoutError(f"A prévia do anexo não abriu em {timeout_seg}s")


def _limpar_rascunho(page: Page, campo_msg) -> None:
    """
    The text copied into the caption may stay in the message box as a draft after the
    attachment is sent: clear it, so nothing is left behind (or sent by mistake later).
    """
    try:
        if campo_msg.inner_text().strip():
            campo_msg.fill("")
            if campo_msg.inner_text().strip():
                campo_msg.focus()
                page.keyboard.press("Control+A")
                page.keyboard.press("Backspace")
    except Exception:
        logger.debug("Não foi possível limpar o rascunho após o envio do anexo.", exc_info=True)
