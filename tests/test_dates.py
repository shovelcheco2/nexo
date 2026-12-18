from datetime import date

import pytest

from nexo.core.dates import evaluate

TODAY = date(2026, 12, 18)


@pytest.mark.parametrize("text, title, copy", [
    ("hoje + 30 dias", "domingo, 17 de janeiro de 2027", "17/01/2027"),
    ("hoje+30d", "domingo, 17 de janeiro de 2027", "17/01/2027"),
    ("amanhã", "sábado, 19 de dezembro de 2026", "19/12/2026"),
    ("31/01/2027 + 1 mês", "domingo, 28 de fevereiro de 2027", "28/02/2027"),
    ("hoje - 1 ano", "quinta-feira, 18 de dezembro de 2025", "18/12/2025"),
    ("hoje + 3 semanas + 2 dias", "domingo, 10 de janeiro de 2027", "10/01/2027"),
    ("dias até 25/12", "7 dias", "7"),
    ("dias até 10/01", "23 dias", "23"),
    ("quantos dias entre 01/01/2026 e 18/12/2026", "351 dias", "351"),
    ("25/12/2026 - 18/12/2026", "7 dias", "7"),
    ("25/12 - 18/12", "7 dias", "7"),
    ("18/12/2026", "sexta-feira, 18 de dezembro de 2026", "18/12/2026"),
])
def test_dates(text, title, copy):
    r = evaluate(text, TODAY)
    assert (r.title, r.copy_text) == (title, copy)


def test_labels_use_proper_words():
    assert evaluate("15/03/2027 + 1 mes", TODAY).expression == "15/03/2027 + 1 mês ="
    assert evaluate("hoje + 2 meses", TODAY).expression == "Hoje + 2 meses ="


@pytest.mark.parametrize("text", ["31/02/2027", "hoje + 5 gatos", "13400/12", "hoje + 9999 anos", "1/2", "1/2 - 1/1", "relatorio"])
def test_not_dates(text):
    assert evaluate(text, TODAY) is None
