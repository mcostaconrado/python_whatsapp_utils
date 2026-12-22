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

    url = "https://web.whatsapp.com/"

    while True:
        if time.monotonic() - inicio >= timeout_global_seg:
            raise TimeoutError("Tempo limite atingido na abertura do WhatsApp Web")

        context = None
        try:
            # Equivalente ao Use Browser Edge com --profile-directory e WindowResize=Maximize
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

            page = context.pages[0] if context.pages else context.new_page()
            page.goto(url, timeout=timeout_navegador_seg * 1000, wait_until="domcontentloaded")

            # Seletores traduzidos do .xaml
            seletor_desconectado = page.locator("#app div").filter(
                has_text=re.compile(r"^(Scan to log in|Escaneie para entrar)$")
            )
            seletor_logado = page.locator('span[aria-label="WhatsApp"]').first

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