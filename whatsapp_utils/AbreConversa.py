import logging
import re
import time
from playwright.sync_api import Page, expect

logger = logging.getLogger(__name__)


class BusinessRuleException(Exception):
    """Equivalente à BusinessRuleException do UiPath."""
    pass


def normalizar_numero_telefone(nome_conversa: str) -> str:
    """
    Equivalente ao workflow General\\NormalizaNumeroTelefone.xaml.
    Se for um número de telefone, formata para '+55 xx xxxxx-xxxx'.
    Caso contrário, retorna o texto original inalterado.
    """
    apenas_digitos = re.sub(r"\D", "", nome_conversa)
    match = re.search(r"(\d{2})?(\d{2})(\d{4}\d?)(\d{4})", apenas_digitos)

    if match:
        ddd, prefixo, sufixo = match.group(2), match.group(3), match.group(4)
        numero_formatado = f"+55 {ddd} {prefixo}-{sufixo}"
        logger.info("A conversa é um número pessoal: %s", numero_formatado)
        return numero_formatado

    return nome_conversa

def abrir_conversa_(
    page: Page,
    nome_conversa: str,
    timeout_segundos: int = 20,
    max_tentativas_pesquisa: int = 3,
) -> None:
    """
    Equivalente ao workflow AbreConversa.xaml.
    Verifica se a conversa já está aberta; caso contrário, pesquisa e abre.
    """
    inicio = time.monotonic()
    nome_conversa = normalizar_numero_telefone(nome_conversa)

    padrao_exato = re.compile(rf"^{re.escape(nome_conversa)}$", re.IGNORECASE)
    padrao_contem = re.compile(re.escape(nome_conversa), re.IGNORECASE)

    # Seletores traduzidos do .xaml
    cabecalho_conversa = page.locator("#main header").get_by_text(padrao_contem).first
    caixa_pesquisa = page.locator(
        '#side div[role="textbox"][aria-label="Caixa de texto de pesquisa"], '
        '#side div[role="textbox"], '
        '#side input'
    ).first
    resultado_pesquisa = page.locator("#pane-side span").filter(has_text=padrao_exato).first

    while True:
        logger.debug("Iniciando abertura da conversa %s", nome_conversa)

        # 1. Verifica se a conversa certa já está aberta (timeout 1s)
        if cabecalho_conversa.is_visible(timeout=1000):
            logger.info("Conversa %s aberta com sucesso", nome_conversa)
            return

        # 2. Valida timeout global
        if time.monotonic() - inicio >= timeout_segundos:
            raise TimeoutError(f"Timeout na abertura da conversa {nome_conversa}")

        # 3. RetryScope (3 tentativas, intervalo de 2s) para digitar o nome corretamente
        pesquisa_ok = False
        ultimo_erro = None

        for tentativa in range(1, max_tentativas_pesquisa + 1):
            try:
                caixa_pesquisa.click()
                # Limpa campo e preenche (substitui SetToClipboard + Ctrl+V)
                caixa_pesquisa.fill(nome_conversa)

                # Lê o texto efetivamente inserido (suporta tanto <input> quanto <div contenteditable>)
                tag = caixa_pesquisa.evaluate("el => el.tagName.toLowerCase()")
                texto_digitado = (
                    caixa_pesquisa.input_value() if tag == "input" else caixa_pesquisa.inner_text()
                ).strip()

                if texto_digitado.upper() != nome_conversa.upper():
                    raise ValueError(
                        f"O nome do chat foi inserido incorretamente (esperado='{nome_conversa}', obtido='{texto_digitado}')"
                    )

                pesquisa_ok = True
                break
            except Exception as exc:
                ultimo_erro = exc
                logger.warning(
                    "Tentativa %d/%d de pesquisar '%s' falhou: %s",
                    tentativa,
                    max_tentativas_pesquisa,
                    nome_conversa,
                    exc,
                )
                if tentativa < max_tentativas_pesquisa:
                    time.sleep(2)

        if not pesquisa_ok:
            raise RuntimeError(f"Falha ao inserir o nome da conversa {nome_conversa}: {ultimo_erro}")

        # 4. Aguarda o resultado da pesquisa em #pane-side e clica
        if resultado_pesquisa.is_visible(timeout=3000):
            resultado_pesquisa.click()
        else:
            raise BusinessRuleException(f"O usuário não tem acesso à conversa {nome_conversa}")

import logging
import re
import time
from playwright.sync_api import Page, expect, TimeoutError as PlaywrightTimeoutError

logger = logging.getLogger(__name__)


class BusinessRuleException(Exception):
    """Equivalente à BusinessRuleException do UiPath."""
    pass


def normalizar_numero_telefone(nome_conversa: str) -> str:
    """
    Equivalente ao workflow General\\NormalizaNumeroTelefone.xaml.
    Se for um número de telefone, formata para '+55 xx xxxxx-xxxx'.
    Caso contrário, retorna o texto original inalterado.
    """
    apenas_digitos = re.sub(r"\D", "", nome_conversa)
    match = re.search(r"(\d{2})?(\d{2})(\d{4}\d?)(\d{4})", apenas_digitos)

    if match:
        ddd, prefixo, sufixo = match.group(2), match.group(3), match.group(4)
        numero_formatado = f"+55 {ddd} {prefixo}-{sufixo}"
        logger.info("A conversa é um número pessoal: %s", numero_formatado)
        return numero_formatado

    return nome_conversa


def abrir_conversa(
    page: Page,
    nome_conversa: str,
    timeout_segundos: int = 20,
) -> None:
    """
    Equivalente ao workflow AbreConversa.xaml.
    Verifica se a conversa já está aberta; caso contrário, pesquisa e abre.
    """
    inicio = time.monotonic()
    nome_conversa = normalizar_numero_telefone(nome_conversa)

    padrao_exato = re.compile(rf"^{re.escape(nome_conversa)}$", re.IGNORECASE)
    padrao_contem = re.compile(re.escape(nome_conversa), re.IGNORECASE)

    # Seletores principais da tela do WhatsApp Web
    cabecalho_conversa = page.locator("#main header").get_by_text(padrao_contem).first
    caixa_pesquisa = page.locator(
        '#side div[role="textbox"][aria-label="Caixa de texto de pesquisa"], '
        '#side div[role="textbox"], '
        '#side input'
    ).first
    
    resultado_pesquisa = page.locator("#pane-side span").filter(has_text=padrao_exato).first

    while True:
        logger.debug("Iniciando abertura da conversa %s", nome_conversa)

        # 1. Verifica se a conversa certa já está aberta (timeout 1s)
        if cabecalho_conversa.is_visible(timeout=1000):
            logger.info("Conversa %s aberta com sucesso", nome_conversa)
            return

        # 2. Valida o timeout global do loop
        if time.monotonic() - inicio >= timeout_segundos:
            raise TimeoutError(f"Timeout na abertura da conversa {nome_conversa}")

        # 3. Preenche e valida a caixa de pesquisa (substitui o RetryScope + clipboard)
        caixa_pesquisa.fill(nome_conversa)
        expect(caixa_pesquisa).to_have_value(nome_conversa, timeout=3000)

        # 4. Waits up to 3 s for the result in #pane-side and clicks it.
        #    (is_visible(timeout=...) does not wait: Playwright ignores that timeout.)
        try:
            resultado_pesquisa.wait_for(state="visible", timeout=3000)
        except PlaywrightTimeoutError:
            raise BusinessRuleException(f"O usuário não tem acesso à conversa {nome_conversa}")
        resultado_pesquisa.click()

        # 5. Waits for the chat to open before checking again. Filling the search box again
        #    while the chat is opening sends the text to the message box (WhatsApp moves the
        #    focus there), which left the chat name as a draft.
        try:
            cabecalho_conversa.wait_for(state="visible", timeout=5000)
        except PlaywrightTimeoutError:
            logger.debug("Conversa %s ainda não abriu; tentando novamente.", nome_conversa)