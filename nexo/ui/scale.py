import re

BUILTIN_CONNECTORS = ("eDP", "LVDS", "DSI")
MIN_FACTOR = 0.8
MAX_FACTOR = 1.6
DEAD_ZONE = 0.05
PX = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)px\b")


def density(monitor) -> float | None:
    width_mm = monitor.get_width_mm()
    if width_mm <= 0:
        return None
    return monitor.get_geometry().width / width_mm


def monitor_factor(monitor, monitors) -> float:
    # O tamanho de referência é o da tela do notebook: noutro monitor, a janela fica com o mesmo tamanho físico.
    builtin = next((m for m in monitors if (m.get_connector() or "").startswith(BUILTIN_CONNECTORS)), None)
    if builtin is None or monitor is None or monitor == builtin:
        return 1.0
    here, reference = density(monitor), density(builtin)
    if not here or not reference:
        return 1.0
    factor = min(MAX_FACTOR, max(MIN_FACTOR, here / reference))
    return 1.0 if abs(factor - 1) < DEAD_ZONE else round(factor, 2)


def scaled_css(css: str, factor: float) -> str:
    if factor == 1.0:
        return css

    def scale(match: re.Match) -> str:
        value = float(match[1])
        # Linhas de 1 px continuam finas.
        return match[0] if value <= 1 else f"{value * factor:.2f}px"
    return PX.sub(scale, css)
