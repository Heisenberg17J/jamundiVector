import pytest

from app.services.priority import compute_priority


@pytest.mark.parametrize(
    "sug,vec,esperado",
    [
        (None, 0, (50, "media")),  # sin clasificación
        (None, 4, (65, "media")),  # 50 + 15 (tope)
        ("baja", 0, (25, "baja")),
        ("baja", 2, (35, "baja")),  # justo por debajo del umbral 40
        ("baja", 3, (40, "media")),  # 25 + 15 = 40 -> umbral media
        ("media", 0, (55, "media")),
        ("media", 2, (65, "media")),  # justo por debajo del umbral 70
        ("media", 3, (70, "alta")),  # 55 + 15 = 70 -> umbral alta
        ("alta", 0, (85, "alta")),
        ("alta", 1, (90, "alta")),
        ("alta", 10, (100, "alta")),  # 85 + 15 = 100
    ],
)
def test_compute_priority(sug, vec, esperado):
    assert compute_priority(sug, vec) == esperado


def test_umbrales_69_70_y_39_40():
    # Los saltos de 5 desde las bases no producen 69 ni 39; se verifica el cambio de nivel
    # en los valores adyacentes alcanzables: 65 -> media, 70 -> alta; 35 -> baja, 40 -> media.
    assert compute_priority("media", 2) == (65, "media")
    assert compute_priority("media", 3) == (70, "alta")
    assert compute_priority("baja", 2) == (35, "baja")
    assert compute_priority("baja", 3) == (40, "media")


def test_bonus_tope_15():
    assert compute_priority("baja", 3)[0] == compute_priority("baja", 100)[0] == 40


def test_clasificacion_invalida_o_ausente_usa_base_50():
    assert compute_priority("desconocida", 0) == (50, "media")
    assert compute_priority(None, 0) == (50, "media")


def test_vecinos_negativos_no_restan():
    assert compute_priority("media", -3) == (55, "media")
