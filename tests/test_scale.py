from nexo.ui.scale import monitor_factor, scaled_css


class Monitor:
    def __init__(self, connector, width, width_mm):
        self.connector, self.width, self.width_mm = connector, width, width_mm

    def get_connector(self):
        return self.connector

    def get_width_mm(self):
        return self.width_mm

    def get_geometry(self):
        return type("Rect", (), {"width": self.width})()


NOTEBOOK = Monitor("eDP-1", 1366, 340)
EXTERNAL = Monitor("HDMI-1", 1920, 360)


def test_external_monitor_matches_notebook_physical_size():
    assert monitor_factor(EXTERNAL, [NOTEBOOK, EXTERNAL]) == 1.33
    assert monitor_factor(NOTEBOOK, [NOTEBOOK, EXTERNAL]) == 1.0


def test_no_reference_or_unknown_size_keeps_size():
    assert monitor_factor(EXTERNAL, [EXTERNAL]) == 1.0
    assert monitor_factor(Monitor("HDMI-1", 1920, 0), [NOTEBOOK]) == 1.0
    assert monitor_factor(None, [NOTEBOOK]) == 1.0


def test_factor_is_clamped_and_ignores_small_differences():
    assert monitor_factor(Monitor("DP-1", 3840, 300), [NOTEBOOK]) == 1.6
    assert monitor_factor(Monitor("DP-1", 1024, 600), [NOTEBOOK]) == 0.8
    assert monitor_factor(Monitor("DP-1", 1400, 340), [NOTEBOOK]) == 1.0


def test_scaled_css_keeps_hairlines():
    css = "a { font-size: 13.5px; padding: 6px 10px; box-shadow: inset 0 -1px x; border: 1px; }"
    assert scaled_css(css, 2.0) == \
        "a { font-size: 27.00px; padding: 12.00px 20.00px; box-shadow: inset 0 -1px x; border: 1px; }"
    assert scaled_css(css, 1.0) == css
