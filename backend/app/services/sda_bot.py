from __future__ import annotations

from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
from typing import Any

from app.config import PLAYWRIGHT_PROFILE_DIR, SDA_SELECTORS_PATH
from app.schemas.sda import (
    SdaFillProductInput,
    SdaFillRequest,
    SdaFillResult,
    SdaLogEntry,
    SdaOpenSessionRequest,
    SdaSelectorFieldConfig,
    SdaSelectorsConfig,
    SdaSessionStatus,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%S")


def is_playwright_installed() -> bool:
    return importlib.util.find_spec("playwright") is not None


def load_selectors_config(path: Path | None = None) -> SdaSelectorsConfig:
    target = path or SDA_SELECTORS_PATH
    if not target.exists():
        return SdaSelectorsConfig()
    raw = json.loads(target.read_text(encoding="utf-8"))
    return SdaSelectorsConfig.model_validate(raw)


def save_selectors_config(config: SdaSelectorsConfig, path: Path | None = None) -> SdaSelectorsConfig:
    # Enforce hard safety invariants regardless of payload
    config.safety.never_auto_login = True
    config.safety.never_auto_submit = True
    target = path or SDA_SELECTORS_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(config.model_dump(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return config


def build_field_values_from_request(payload: SdaFillRequest) -> dict[str, str]:
    """Assemble plain-text values mapped to logical field keys from the reviewed Memorial."""
    est = payload.estabelecimento
    produtos: list[SdaFillProductInput] = payload.produtos

    product_names = ", ".join(p.nome for p in produtos if p.nome.strip())

    # Narrative flow text ordered by product & step
    flow_blocks: list[str] = []
    equip_lines: list[str] = []

    for p_idx, prod in enumerate(produtos, start=1):
        step_lines: list[str] = []
        for step in prod.etapas:
            qty = f"{step.quantidade}x " if step.quantidade > 1 else ""
            tag = f" [{step.tag}]" if step.tag else ""
            sector = f" ({step.setor})" if step.setor else ""
            body = step.texto.strip() or "[Descrição pendente]"
            step_lines.append(f"{step.ordem}. {qty}{step.nome}{tag}{sector}\n{body}")

            cap = f"{step.capacidade} {step.unidade}".strip()
            cap_part = f" | Cap.: {cap}" if cap else ""
            equip_lines.append(
                f"• [{step.tag or 'S/TAG'}] {step.quantidade} un. – {step.nome} | Setor: {step.setor or 'N/I'}{cap_part}"
            )

        header = f"{p_idx}. {prod.nome.upper()}\n" if len(produtos) > 1 else ""
        flow_blocks.append(f"{header}" + "\n\n".join(step_lines))

    return {
        "estabelecimento.razao_social": est.razao_social.strip(),
        "estabelecimento.cnpj": est.cnpj.strip(),
        "estabelecimento.classificacao": est.classificacao.strip(),
        "estabelecimento.responsavel_tecnico": est.responsavel_tecnico.strip(),
        "produto.nome": product_names,
        "produto.descricao_fluxo": "\n\n".join(b for b in flow_blocks if b.strip()),
        "produto.relacao_equipamentos": "\n".join(equip_lines),
    }


async def _find_first_visible_locator(page: Any, selectors: list[str], timeout_ms: int) -> tuple[Any | None, str]:
    """Try each configured CSS or XPath selector in order and return the first visible element."""
    for sel in selectors:
        cleaned = sel.strip()
        if not cleaned:
            continue
        try:
            locator = page.locator(cleaned).first
            count = await locator.count()
            if count > 0:
                try:
                    await locator.wait_for(state="visible", timeout=min(timeout_ms, 1500))
                    return locator, cleaned
                except Exception:  # noqa: BLE001
                    continue
        except Exception:  # noqa: BLE001
            continue
    return None, ""


async def _highlight_element(locator: Any, label: str, dry_run: bool) -> None:
    color = "#DD6718" if dry_run else "#479d94"
    bg = "#fff7ed" if dry_run else "#f0faf8"
    tag_text = f"[DRY RUN] {label}" if dry_run else f"[G5S PREENCHIDO] {label}"
    try:
        await locator.evaluate(
            """(el, opts) => {
                el.scrollIntoView({ behavior: 'smooth', block: 'center' });
                el.style.outline = '3px solid ' + opts.color;
                el.style.backgroundColor = opts.bg;
                el.setAttribute('data-g5s-status', opts.tag);
                el.title = opts.tag;
            }""",
            {"color": color, "bg": bg, "tag": tag_text},
        )
    except Exception:  # noqa: BLE001
        pass


async def _apply_field_value(
    locator: Any,
    field_cfg: SdaSelectorFieldConfig,
    value: str,
) -> None:
    if field_cfg.field_type == "contenteditable":
        await locator.evaluate(
            """(el, val) => {
                el.focus();
                el.innerText = val;
                el.dispatchEvent(new Event('input', { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }""",
            value,
        )
    else:
        await locator.fill(value)


class SdaAutomationSession:
    """
    Human-in-the-loop Playwright session manager for SDA Digital (MAPA).

    Safety guarantees:
    - Never automates Gov.br login, 2FA, or certificates.
    - Never clicks Save/Submit/Protocolar buttons.
    - Supports Dry Run mode (visual highlight + logs without changing form values).
    """

    def __init__(self, selectors_path: Path | None = None) -> None:
        self._selectors_path = selectors_path
        self._playwright: Any = None
        self._browser: Any = None
        self._context: Any = None
        self._page: Any = None
        self._mode: str | None = None
        self._state: str = "idle"
        self._last_error: str = ""
        self._logs: list[SdaLogEntry] = []

    def _log(
        self,
        level: str,
        message: str,
        field_key: str = "",
        selector_used: str = "",
        preview: str = "",
    ) -> SdaLogEntry:
        entry = SdaLogEntry(
            timestamp=_now_iso(),
            level=level,  # type: ignore[arg-type]
            field_key=field_key,
            selector_used=selector_used,
            message=message,
            preview=preview[:180],
        )
        self._logs.append(entry)
        # Keep recent logs bounded
        if len(self._logs) > 250:
            self._logs = self._logs[-250:]
        return entry

    def clear_logs(self) -> None:
        self._logs.clear()

    def attach_page_for_testing(self, page: Any, mode: str = "headed") -> None:
        """Inject a mock or test Playwright page directly (used in unit tests)."""
        self._page = page
        self._mode = mode
        self._state = "waiting_login"
        self._last_error = ""

    def _is_page_alive(self) -> bool:
        if self._page is None:
            return False
        try:
            return not self._page.is_closed()
        except Exception:  # noqa: BLE001
            return False

    async def get_status(self) -> SdaSessionStatus:
        connected = self._is_page_alive()
        current_url = ""
        page_title = ""
        if connected:
            try:
                current_url = str(self._page.url or "")
                page_title = await self._page.title()
            except Exception:  # noqa: BLE001
                connected = False
        elif self._state in ("waiting_login", "running", "completed"):
            self._state = "idle"

        return SdaSessionStatus(
            state=self._state,  # type: ignore[arg-type]
            mode=self._mode,  # type: ignore[arg-type]
            playwright_installed=is_playwright_installed(),
            connected=connected,
            current_url=current_url,
            page_title=page_title,
            last_error=self._last_error,
            logs=list(self._logs),
        )

    async def open_session(self, req: SdaOpenSessionRequest) -> SdaSessionStatus:
        if not is_playwright_installed():
            msg = "Playwright não está instalado no ambiente Python. Execute: pip install playwright && playwright install chromium"
            self._state = "error"
            self._last_error = msg
            self._log("error", msg)
            raise RuntimeError(msg)

        await self.close_session()
        cfg = load_selectors_config(self._selectors_path)
        portal_url = (req.portal_url or cfg.portal_url).strip()
        url_filter = (req.url_filter or cfg.url_filter_hint or "").strip().lower()

        from playwright.async_api import async_playwright

        try:
            self._playwright = await async_playwright().start()
            if req.mode == "cdp":
                self._browser = await self._playwright.chromium.connect_over_cdp(req.cdp_url)
                contexts = self._browser.contexts
                pages = [p for ctx in contexts for p in ctx.pages if not p.is_closed()]
                chosen = None
                if url_filter:
                    for p in reversed(pages):
                        if url_filter in (p.url or "").lower():
                            chosen = p
                            break
                if chosen is None and pages:
                    chosen = pages[-1]
                if chosen is None:
                    ctx = contexts[0] if contexts else await self._browser.new_context()
                    chosen = await ctx.new_page()
                    await chosen.goto(portal_url, wait_until="domcontentloaded")
                self._page = chosen
                self._mode = "cdp"
                self._state = "waiting_login"
                self._last_error = ""
                self._log(
                    "success",
                    f"Conectado ao navegador existente via CDP ({req.cdp_url}). Aba ativa: {self._page.url}",
                )
            else:
                PLAYWRIGHT_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
                self._context = await self._playwright.chromium.launch_persistent_context(
                    user_data_dir=str(PLAYWRIGHT_PROFILE_DIR),
                    headless=False,
                    viewport={"width": 1366, "height": 860},
                )
                self._page = (
                    self._context.pages[0]
                    if self._context.pages
                    else await self._context.new_page()
                )
                await self._page.goto(portal_url, wait_until="domcontentloaded")
                self._mode = "headed"
                self._state = "waiting_login"
                self._last_error = ""
                self._log(
                    "info",
                    f"Navegador visível aberto em {portal_url}. Faça login manual no Gov.br e navegue até o formulário do SDA Digital antes de clicar em Iniciar Preenchimento.",
                )
        except Exception as exc:  # noqa: BLE001
            self._state = "error"
            self._last_error = str(exc)
            self._log("error", f"Falha ao abrir/conectar navegador: {exc}")
            await self.close_session(preserve_error=True)
            raise RuntimeError(str(exc)) from exc

        return await self.get_status()

    async def run_fill(self, req: SdaFillRequest) -> SdaFillResult:
        if not self._is_page_alive():
            msg = "Nenhuma sessão de navegador conectada. Abra o navegador ou conecte via CDP primeiro."
            self._log("error", msg)
            raise RuntimeError(msg)

        cfg = load_selectors_config(self._selectors_path)
        field_values = build_field_values_from_request(req)
        self._state = "running"
        self._last_error = ""

        run_logs: list[SdaLogEntry] = []
        mode_label = "DRY RUN (simulação sem gravar)" if req.dry_run else "PREENCHIMENTO ASSISTIDO (sem enviar)"
        run_logs.append(self._log("info", f"Iniciando {mode_label} na aba: {self._page.url}"))

        total_attempted = 0
        filled_or_highlighted = 0
        missing_selectors = 0
        errors = 0

        allowed_keys = set(req.selected_field_keys) if req.selected_field_keys else None

        for field_key, field_cfg in cfg.fields.items():
            if allowed_keys is not None and field_key not in allowed_keys:
                continue
            # Safety guard: never click buttons automatically unless explicitly designed later
            if field_cfg.field_type == "button":
                run_logs.append(
                    self._log(
                        "warning",
                        f"Campo '{field_key}' é do tipo botão e foi ignorado por segurança (sem envio automático).",
                        field_key=field_key,
                    )
                )
                continue

            value = field_values.get(field_key, "").strip()
            if not value:
                run_logs.append(
                    self._log(
                        "info",
                        f"Campo '{field_cfg.label}' sem valor no Memorial atual — pulado.",
                        field_key=field_key,
                    )
                )
                continue

            total_attempted += 1
            locator, matched_selector = await _find_first_visible_locator(
                self._page, field_cfg.selectors, cfg.default_timeout_ms
            )

            if locator is None:
                missing_selectors += 1
                level = "warning" if field_cfg.optional else "error"
                run_logs.append(
                    self._log(
                        level,
                        f"Nenhum seletor visível encontrado para '{field_cfg.label}'. Atualize sda_selectors.json após inspecionar a tela real.",
                        field_key=field_key,
                    )
                )
                continue

            try:
                if req.dry_run:
                    await _highlight_element(locator, field_cfg.label, dry_run=True)
                    filled_or_highlighted += 1
                    run_logs.append(
                        self._log(
                            "dry_run",
                            f"[DRY RUN] Campo '{field_cfg.label}' localizado e destacado (não preenchido).",
                            field_key=field_key,
                            selector_used=matched_selector,
                            preview=value,
                        )
                    )
                else:
                    await _apply_field_value(locator, field_cfg, value)
                    await _highlight_element(locator, field_cfg.label, dry_run=False)
                    filled_or_highlighted += 1
                    run_logs.append(
                        self._log(
                            "success",
                            f"Campo '{field_cfg.label}' preenchido ({len(value)} caracteres). Revise antes de salvar no SDA Digital.",
                            field_key=field_key,
                            selector_used=matched_selector,
                            preview=value,
                        )
                    )
            except Exception as exc:  # noqa: BLE001
                errors += 1
                run_logs.append(
                    self._log(
                        "error",
                        f"Erro ao interagir com '{field_cfg.label}': {exc}",
                        field_key=field_key,
                        selector_used=matched_selector,
                    )
                )

        self._state = "completed"
        run_logs.append(
            self._log(
                "info",
                f"Execução concluída: {filled_or_highlighted}/{total_attempted} campo(s) processado(s), {missing_selectors} seletor(es) não encontrado(s), {errors} erro(s). Nenhum formulário foi enviado.",
            )
        )

        return SdaFillResult(
            dry_run=req.dry_run,
            total_attempted=total_attempted,
            filled_or_highlighted=filled_or_highlighted,
            missing_selectors=missing_selectors,
            errors=errors,
            logs=run_logs,
        )

    async def close_session(self, preserve_error: bool = False) -> SdaSessionStatus:
        mode_was = self._mode
        try:
            # For CDP, detach cleanly without closing the user's own browser tabs
            if self._context is not None and mode_was == "headed":
                await self._context.close()
            if self._browser is not None and mode_was == "cdp":
                await self._browser.close()
            if self._playwright is not None:
                await self._playwright.stop()
        except Exception:  # noqa: BLE001
            pass
        finally:
            self._page = None
            self._context = None
            self._browser = None
            self._playwright = None
            self._mode = None
            if not preserve_error:
                self._state = "idle"
                self._last_error = ""

        return await self.get_status()


# Singleton session instance for local single-user desktop workflow
sda_session = SdaAutomationSession()
