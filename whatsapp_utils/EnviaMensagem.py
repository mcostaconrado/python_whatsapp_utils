import logging
import re
import time
from pathlib import Path
from typing import Iterable
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

logger = logging.getLogger(__name__)

EXTENSOES_IMAGEM = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tiff"}

# Send button name in both WhatsApp Web languages (the UI follows the browser language)
NOME_BOTAO_ENVIAR = re.compile(r"^(Enviar|Send)$", re.IGNORECASE)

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
    """
    anexos = [str(Path(p).resolve()) for p in (caminhos_anexos or [])]
    if not mensagem and not anexos:
        logger.warning("Nenhuma mensagem ou anexo informado para envio.")
        return

    campo_msg = page.locator(
        '#main div[role="textbox"][aria-label*="Digite uma mensagem"], '
        '#main div[role="textbox"][aria-label*="Type a message"], '
        '#main div[role="textbox"]'
    ).last

    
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

        botao_anexar = page.get_by_role(
            "button", name=re.compile(r"^(Anexar|Attach)$", re.IGNORECASE)
        )

        botao_anexar.click()

        if sao_imagens:
            opcao = page.locator("#app span").filter(
                has_text=re.compile(r"(Fotos.+vídeos|Photos.+videos)", re.IGNORECASE)
            ).first
        else:
            opcao = page.locator("#app span").filter(
                has_text=re.compile(r"^(Documento|Document)$", re.IGNORECASE)
            ).first

        with page.expect_file_chooser() as fc_info:
            opcao.click()
            
        fc_info.value.set_files(anexos)

    # 4. Envio da mensagem (Enter)

    if anexos: 
        page.get_by_test_id("preview-txt").press("Enter")
    else:
        page.get_by_role("button", name=NOME_BOTAO_ENVIAR).click()

    # 5. Aguarda o ícone 'Pendente' desaparecer
    icone_pendente = page.locator('span[aria-label*="Pendente"], span[aria-label*="Pending"]')
    try:
        # Pequena espera para dar tempo do ícone aparecer antes de aguardar desaparecer
        if icone_pendente.first.is_visible(timeout=2000):
            icone_pendente.first.wait_for(state="hidden", timeout=timeout_envio_seg * 1000)
        logger.info("Mensagem enviada com sucesso")
    except PlaywrightTimeoutError as exc:
        raise TimeoutError("Envio não pôde ser confirmado no tempo limite") from exc