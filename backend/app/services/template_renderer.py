from typing import Any
from jinja2 import TemplateError, meta
from jinja2.sandbox import SandboxedEnvironment

_ENV = SandboxedEnvironment(autoescape=False)


def render_equipment_template(
    template_text: str,
    context: dict[str, Any],
) -> tuple[str, list[str], list[str]]:
    """
    Render a Jinja2 description template with the step's context.

    Returns:
      (rendered_text, all_declared_variables, missing_variables)
    """
    if not template_text.strip():
        return "", [], []

    ast = _ENV.parse(template_text)
    declared_vars = sorted(meta.find_undeclared_variables(ast))

    render_ctx: dict[str, Any] = dict(context)
    missing_vars: list[str] = []

    for var in declared_vars:
        val = render_ctx.get(var)
        is_empty = val is None or (isinstance(val, str) and not val.strip())
        if is_empty:
            missing_vars.append(var)
            render_ctx[var] = f"[{var.upper()} PENDENTE]"

    try:
        rendered = _ENV.from_string(template_text).render(**render_ctx).strip()
    except TemplateError as exc:
        rendered = f"[Erro ao renderizar template: {exc}]"

    return rendered, declared_vars, missing_vars
