"""Foto opcional del reporte (docs/api-contract.md sección 7)."""
import io
import uuid

import pytest
from PIL import Image

from app.core.config import settings
from app.services import classification
from tests.test_reports_api import make

P = "/api/v1"
EXIF_ORIENTATION = 0x0112
GPS_IFD = 0x8825


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(classification, "classify_report", lambda rid: None)
    return tmp_path / "uploads"


def img_bytes(fmt="JPEG", size=(80, 40), mode="RGB", **save):
    buf = io.BytesIO()
    Image.new(mode, size, (200, 30, 30) if mode == "RGB" else (200, 30, 30, 128)).save(buf, fmt, **save)
    return buf.getvalue()


def up(client, rid, data, name="foto.jpg", ctype="image/jpeg"):
    return client.post(f"{P}/reports/{rid}/photo", files={"file": (name, data, ctype)})


@pytest.mark.parametrize("fmt,ctype", [("JPEG", "image/jpeg"), ("PNG", "image/png"), ("WEBP", "image/webp")])
def test_subida_valida_y_get_webp(client, db, fmt, ctype):
    r = make(db)
    resp = up(client, r.id, img_bytes(fmt, size=(3000, 1000)), ctype=ctype)
    assert resp.status_code == 201
    assert resp.json()["photo_url"] == f"/reports/{r.id}/photo"
    g = client.get(f"{P}/reports/{r.id}/photo")
    assert g.status_code == 200 and g.headers["content-type"] == "image/webp"
    assert g.headers["cache-control"] == "no-cache"
    img = Image.open(io.BytesIO(g.content))
    assert img.format == "WEBP" and max(img.size) == 1600 and img.size == (1600, 533)


def test_png_con_transparencia_se_aplana(client, db):
    r = make(db)
    assert up(client, r.id, img_bytes("PNG", mode="RGBA"), "a.png", "image/png").status_code == 201
    img = Image.open(io.BytesIO(client.get(f"{P}/reports/{r.id}/photo").content))
    assert img.mode == "RGB"


def test_exif_gps_se_elimina(client, db):
    r = make(db)
    exif = Image.Exif()
    exif[0x010F] = "CamaraX"
    exif.get_ifd(GPS_IFD).update({1: "N", 2: (3.0, 15.0, 36.0), 3: "W", 4: (76.0, 32.0, 24.0)})
    data = img_bytes("JPEG", exif=exif)
    assert Image.open(io.BytesIO(data)).getexif().get_ifd(GPS_IFD)  # el original sí lo trae
    assert up(client, r.id, data).status_code == 201
    served = client.get(f"{P}/reports/{r.id}/photo").content
    img = Image.open(io.BytesIO(served))
    assert len(img.getexif()) == 0 and not img.getexif().get_ifd(GPS_IFD)
    assert b"CamaraX" not in served and b"EXIF" not in served and not img.info.get("icc_profile")


def test_orientacion_exif_aplicada(client, db):
    r = make(db)
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = 6  # rotar 90° horario: 80x40 -> 40x80
    assert up(client, r.id, img_bytes("JPEG", size=(80, 40), exif=exif)).status_code == 201
    img = Image.open(io.BytesIO(client.get(f"{P}/reports/{r.id}/photo").content))
    assert img.size == (40, 80)


def test_mayor_de_5mb_422(client, db):
    r = make(db)
    resp = up(client, r.id, b"\xff\xd8" + b"0" * (5 * 1024 * 1024 + 10))
    assert resp.status_code == 422
    d = resp.json()["detail"][0]
    assert d["loc"] == ["body", "file"] and d["type"] == "value_error" and "5 MB" in d["msg"]


def test_texto_renombrado_jpg_422(client, db):
    r = make(db)
    resp = up(client, r.id, b"esto no es una imagen", "x.jpg", "image/jpeg")
    assert resp.status_code == 422 and resp.json()["detail"][0]["loc"] == ["body", "file"]


def test_gif_422_aunque_declare_jpeg(client, db):
    r = make(db)
    gif = img_bytes("GIF")
    for ctype in ("image/gif", "image/jpeg"):
        resp = up(client, r.id, gif, "a.gif", ctype)
        assert resp.status_code == 422 and resp.json()["detail"][0]["loc"] == ["body", "file"]


def test_bomba_de_descompresion_422(client, db, monkeypatch):
    from app.services import photos
    monkeypatch.setattr(photos, "MAX_PIXELS", 1000)
    r = make(db)
    resp = up(client, r.id, img_bytes("PNG", size=(100, 100)), "a.png", "image/png")
    assert resp.status_code == 422 and "píxeles" in resp.json()["detail"][0]["msg"]


def test_sin_campo_422(client, db):
    r = make(db)
    resp = client.post(f"{P}/reports/{r.id}/photo", files={"otro": ("a.jpg", img_bytes(), "image/jpeg")})
    assert resp.status_code == 422 and resp.json()["detail"][0]["loc"] == ["body", "file"]


def test_reporte_inexistente_y_no_uuid_404(client):
    assert up(client, uuid.uuid4(), img_bytes()).status_code == 404
    assert up(client, "abc", img_bytes()).status_code == 404
    assert client.get(f"{P}/reports/abc/photo").status_code == 404


def test_get_sin_foto_404(client, db):
    r = make(db)
    assert client.get(f"{P}/reports/{r.id}/photo").status_code == 404
    assert client.get(f"{P}/reports/{uuid.uuid4()}/photo").status_code == 404


def test_nombre_del_usuario_no_se_usa(client, db, isolated):
    r = make(db)
    up(client, r.id, img_bytes(), "../../evil.jpg")
    assert [p.name for p in isolated.iterdir()] == [f"{r.id}.webp"]


def test_reemplazo_de_foto(client, db, isolated):
    r = make(db)
    up(client, r.id, img_bytes(size=(100, 50)))
    first = client.get(f"{P}/reports/{r.id}/photo").content
    assert up(client, r.id, img_bytes("PNG", size=(50, 100)), "b.png", "image/png").status_code == 201
    img = Image.open(io.BytesIO(client.get(f"{P}/reports/{r.id}/photo").content))
    assert img.size == (50, 100) and client.get(f"{P}/reports/{r.id}/photo").content != first
    assert len(list(isolated.iterdir())) == 1  # sin temporales ni duplicados


def test_delete_reporte_borra_archivo(client, db, isolated):
    r = make(db, source="synthetic")
    up(client, r.id, img_bytes())
    assert (isolated / f"{r.id}.webp").exists()
    assert client.delete(f"{P}/reports/{r.id}").status_code == 204
    assert not (isolated / f"{r.id}.webp").exists()


def test_lista_y_detalle_incluyen_photo_url(client, db):
    con, sin = make(db), make(db)
    up(client, con.id, img_bytes())
    items = {i["id"]: i for i in client.get(f"{P}/reports").json()["items"]}
    assert items[str(con.id)]["photo_url"] == f"/reports/{con.id}/photo"
    assert items[str(sin.id)]["photo_url"] is None
    assert client.get(f"{P}/reports/{con.id}").json()["photo_url"] == f"/reports/{con.id}/photo"
    assert client.get(f"{P}/reports/{sin.id}").json()["photo_url"] is None


def test_geojson_no_incluye_foto(client, db):
    r = make(db)
    up(client, r.id, img_bytes())
    props = client.get(f"{P}/reports/geojson").json()["features"][0]["properties"]
    assert "photo_url" not in props


def test_post_reportes_photo_url_null(client):
    j = client.post(f"{P}/reports", json={"description": "Llantas con agua acumulada",
                                           "latitude": 3.26, "longitude": -76.54}).json()
    assert j["photo_url"] is None
