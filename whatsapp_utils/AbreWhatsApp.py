import logging
import re
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, BrowserContext, Page
import os

logger = logging.getLogger(__name__)


class BusinessRuleException(Exception):
    """Equivalente à BusinessRuleException do UiPath."""
    pass


def abrir_whatsapp(
    playwright,
    nome_pasta_perfil: str = "WhatsAppWeb_Profile",
    timeout_global_seg: int = 600,
    timeout_navegador_seg: int = 180,
    user_data_dir: str | Path | None = None,
) -> tuple[BrowserContext, Page]:
    """
    Abre o WhatsApp Web no Edge usando um perfil persistente e aguarda
    até detectar sessão ativa ou tela de QR Code (desconectado).

    user_data_dir: Edge user-data folder that holds the logged-in profile.
    Optional: when omitted, "Resources" in the current folder is used (original behaviour).
    """
    inicio = time.monotonic()
    if user_data_dir is None:
        user_data_dir = Path().resolve() / "Resources"
    user_data_dir = Path(user_data_dir)

    while True:
        if time.monotonic() - inicio >= timeout_global_seg:
            raise TimeoutError("Tempo limite atingido na abertura do WhatsApp Web")

        context = None
        try:
            context, page = _abrir_contexto(playwright, user_data_dir, nome_pasta_perfil, timeout_navegador_seg)
            seletor_desconectado, seletor_logado = _seletores(page)

            # Loop interno de verificação (equivalente aos 2 NCheckState com timeout de 1s)
            while True:
                if time.monotonic() - inicio >= timeout_global_seg:
                    raise TimeoutError("Tempo limite atingido na abertura do WhatsApp Web")

                if seletor_desconectado.first.is_visible(timeout=1000):
                    raise BusinessRuleException("WhatsApp web desconectado")

                if seletor_logado.is_visible(timeout=1000):
                    seletor_logado.click()
                    page.keyboard.press("Escape")
                    logger.info("Sucesso na abertura do WhatsApp")
                    return context, page

                time.sleep(0.5)

        except BusinessRuleException:
            # Não faz retry quando o motivo é desconexão (comportamento do Throw no .xaml)
            if context:
                context.close()
            raise

        except Exception as exc:
            # Equivalente ao ContinueOnError=True + retry no loop externo
            logger.warning("Falha ao abrir WhatsApp Web, tentando novamente: %s", exc)
            if context:
                context.close()
            time.sleep(2)


WHATSAPP_URL = "https://web.whatsapp.com/"


def _abrir_contexto(playwright, user_data_dir: Path, nome_pasta_perfil: str, timeout_navegador_seg: int):
    """Launches Edge with the persistent profile and opens WhatsApp Web. Returns (context, page)."""
    # Equivalent to Use Browser Edge with --profile-directory and WindowResize=Maximize
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(user_data_dir),
        channel="msedge",
        headless=False,
        no_viewport=True,
        args=[
            "--start-maximized",
            f"--profile-directory={nome_pasta_perfil}",
        ],
        timeout=timeout_navegador_seg * 1000,
    )
    try:
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(WHATSAPP_URL, timeout=timeout_navegador_seg * 1000, wait_until="domcontentloaded")
    except Exception:
        context.close()
        raise
    return context, page


def _seletores(page):
    """
    (QR code screen = disconnected, chat list = logged in). Selectors translated from the .xaml.
    The QR code is recognised in Portuguese and English, and by its language-independent test id.
    """
    seletor_desconectado = page.get_by_test_id("link-device-qr-code").or_(
        page.locator("#app div").filter(has_text=re.compile(r"^(Scan to log in|Escaneie para entrar)$"))
    )
    seletor_logado = page.locator('span[aria-label="WhatsApp"]').first
    return seletor_desconectado, seletor_logado


def login_whatsapp(
    playwright,
    user_data_dir: str | Path,
    nome_pasta_perfil: str = "WhatsAppWeb_Profile",
    timeout_login_seg: int = 300,
    timeout_navegador_seg: int = 180,
    espera_sincronizacao_seg: int = 15,
) -> None:
    """
    One-time login: opens the profile and waits while a person scans the QR code.

    Creates user_data_dir if it does not exist. When the chat list appears, waits
    espera_sincronizacao_seg more seconds (WhatsApp keeps saving the session right after
    the login), then closes the browser normally so the session is written to disk.
    Raises TimeoutError if nobody logs in within timeout_login_seg.
    """
    user_data_dir = Path(user_data_dir)
    user_data_dir.mkdir(parents=True, exist_ok=True)

    context, page = _abrir_contexto(playwright, user_data_dir, nome_pasta_perfil, timeout_navegador_seg)
    try:
        seletor_desconectado, seletor_logado = _seletores(page)
        logger.info("Scan the QR code with the phone (WhatsApp > Linked devices > Link a device). "
                    "Waiting up to %ss...", timeout_login_seg)
        inicio = time.monotonic()
        while True:
            if time.monotonic() - inicio >= timeout_login_seg:
                raise TimeoutError(f"Nobody logged in to WhatsApp Web within {timeout_login_seg}s")
            if not seletor_desconectado.first.is_visible(timeout=1000) and seletor_logado.is_visible(timeout=1000):
                break
            time.sleep(1)

        logger.info("Logged in. Waiting %ss for WhatsApp to save the session...", espera_sincronizacao_seg)
        time.sleep(espera_sincronizacao_seg)
        logger.info("Login saved in %s (profile '%s').", user_data_dir, nome_pasta_perfil)
    finally:
        # Normal close (never a kill): the browser writes the session to disk.
        context.close()
