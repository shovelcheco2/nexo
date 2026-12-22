import math
import re

BUILTIN_CONNECTORS = ("eDP", "LVDS", "DSI")
# Pixels por mm e lado menor da tela para a qual a janela foi desenhada, usados em PC sem tela embutida.
NOTEBOOK = (1366 / 340, 768)
MIN_FACTOR = 0.8
MAX_FACTOR = 1.6
DEAD_ZONE = 0.05
PX = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)px\b")


def measure(monitor) -> tuple[float, int] | None:
    width_mm = monitor.get_width_mm()
    if width_mm <= 0:
        return None
    area = monitor.get_geometry()
    # O lado menor vale tanto para ultrawide quanto para monitor em pé.
    return area.width / width_mm, min(area.width, area.height)


def monitor_factor(monitor, monitors) -> float:
    builtin = next((m for m in monitors if (m.get_connector() or "").startswith(BUILTIN_CONNECTORS)), None)
    if monitor is None or monitor == builtin:
        return 1.0
    here = measure(monitor)
    reference = (builtin and measure(builtin)) or NOTEBOOK
    if not here:
        return 1.0
    # Só o tamanho físico deixa a janela perdida numa tela grande, vista de mais longe; só a proporção a deixa
    # enorme. A média geométrica fica no meio.
    factor = math.sqrt((here[0] / reference[0]) * (here[1] / reference[1]))
    factor = min(MAX_FACTOR, max(MIN_FACTOR, factor))
    return 1.0 if abs(factor - 1) < DEAD_ZONE else round(factor, 2)


def scaled_css(css: str, factor: float) -> str:
    if factor == 1.0:
        return css

    def scale(match: re.Match) -> str:
        value = float(match[1])
        # Linhas de 1 px continuam finas.
        return match[0] if value <= 1 else f"{value * factor:.2f}px"
    return PX.sub(scale, css)
