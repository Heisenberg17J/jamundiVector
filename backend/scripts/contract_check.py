"""Verificación de contrato: servidor simulado (mock) vs backend real. Compara CLAVES y TIPOS, no valores.

El mock y el backend real comparten el puerto 8000, así que normalmente se ejecutan uno tras otro:

    # 1) con el mock corriendo en :8000 (cd mock; npm install; node mock-server.mjs)
    uv run python -m scripts.contract_check --capture-mock mock_capture.json --mock http://localhost:8000

    # 2) detener el mock y arrancar la API real en :8000, luego:
    uv run python -m scripts.contract_check --mock-json mock_capture.json --real http://localhost:8000/api/v1

Si se pueden tener ambos a la vez (p. ej. mock en otro puerto), también sirve:

    uv run python -m scripts.contract_check --mock http://localhost:8001 --real http://localhost:8000/api/v1

Código de salida: 0 si solo hay diferencias aceptadas (documentadas en docs/api-contract.md); 1 si hay
diferencias nuevas; 2 si no se pudo consultar alguno de los servidores.
"""
import argparse
import json
import sys
from typing import Any

import httpx

# Diferencias esperadas y aceptadas (ver docs/api-contract.md). Se comparan por (endpoint, ruta de la clave).
ACCEPTED: dict[tuple[str, str], str] = {
    ("health", "notifications"): "el backend real añade `notifications` a /health",
    ("neighborhoods", "features[].properties.source_name"): "el backend real añade `source_name` a los sectores",
}


# ------------------------------------------------------------------ formas (claves + tipos)
def _type_name(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "string"
    return "object" if isinstance(v, dict) else "array"


def shape(v: Any) -> dict:
    """Forma de un valor JSON: {"types": {...}, "keys": {k: forma}, "item": forma} (keys/item si aplican)."""
    t = _type_name(v)
    s: dict = {"types": {t}}
    if isinstance(v, dict):
        s["keys"] = {k: shape(x) for k, x in v.items()}
    elif isinstance(v, list):
        item: dict | None = None
        for x in v:
            item = shape(x) if item is None else merge(item, shape(x))
        s["item"] = item
    return s


def merge(a: dict, b: dict) -> dict:
    out: dict = {"types": a["types"] | b["types"]}
    if "keys" in a or "keys" in b:
        ka, kb = a.get("keys", {}), b.get("keys", {})
        out["keys"] = {k: merge(ka[k], kb[k]) if k in ka and k in kb else (ka.get(k) or kb[k]) for k in {*ka, *kb}}
    if "item" in a or "item" in b:
        ia, ib = a.get("item"), b.get("item")
        out["item"] = ia if ib is None else ib if ia is None else merge(ia, ib)
    return out


def diff(a: dict, b: dict, path: str, out: list[tuple[str, str]]) -> None:
    """Acumula (ruta, mensaje) con las diferencias de `a` (mock) a `b` (real)."""
    ta, tb = a["types"] - {"null"}, b["types"] - {"null"}
    if ta and tb and ta != tb:
        out.append((path or "(raíz)", f"tipo distinto: mock={sorted(a['types'])} real={sorted(b['types'])}"))
        return
    if ("null" in a["types"]) != ("null" in b["types"]):
        out.append((path or "(raíz)", f"nulabilidad distinta (info): mock={sorted(a['types'])} real={sorted(b['types'])}"))
    if "keys" in a and "keys" in b:
        for k in sorted(set(a["keys"]) | set(b["keys"])):
            p = f"{path}.{k}" if path else k
            if k not in b["keys"]:
                out.append((p, "clave presente solo en el MOCK"))
            elif k not in a["keys"]:
                out.append((p, "clave presente solo en el REAL"))
            else:
                diff(a["keys"][k], b["keys"][k], p, out)
    if a.get("item") and b.get("item"):
        diff(a["item"], b["item"], f"{path}[]", out)
    elif ("item" in a and a["item"] is None) != ("item" in b and b["item"] is None):
        out.append((f"{path}[]", "una de las listas está vacía: no se pudo comparar el elemento (info)"))


# ------------------------------------------------------------------ captura
def capture(base: str) -> dict:
    """Llama los endpoints de lectura y devuelve {nombre: {path, status, body}}."""
    base = base.rstrip("/")
    results: dict[str, dict] = {}
    with httpx.Client(timeout=30) as c:
        def get(name: str, path: str, method: str = "GET") -> Any:
            r = c.request(method, base + path)
            try:
                body = r.json()
            except ValueError:
                body = None
            results[name] = {"path": f"{method} {path}", "status": r.status_code, "body": body}
            return body

        get("health", "/health")
        lst = get("reports?limit=2", "/reports?limit=2")
        first = lst["items"][0]["id"] if lst and lst.get("items") else None
        if first:
            get("reports/{id}", f"/reports/{first}")
        get("reports/geojson", "/reports/geojson")
        get("dashboard/summary", "/dashboard/summary")
        get("neighborhoods", "/neighborhoods")
        # /nearby: busca un reporte con vecinos para poder comparar la forma de los elementos.
        full = c.get(base + "/reports?limit=200").json().get("items", [])
        nearby_id, nearby_body = first, None
        for it in full:
            r = c.get(f"{base}/reports/{it['id']}/nearby")
            nearby_id, nearby_body = it["id"], r.json()
            if nearby_body:
                break
        if nearby_id:
            results["reports/{id}/nearby"] = {"path": f"GET /reports/{nearby_id}/nearby", "status": 200, "body": nearby_body}
        get("notifications/test", "/notifications/test", method="POST")
    return results


def compare(mock: dict, real: dict) -> tuple[list, list, list]:
    accepted, new, info = [], [], []
    for name in mock:
        if name not in real:
            new.append((name, "(endpoint)", "falta en el real"))
            continue
        m, r = mock[name], real[name]
        if m["status"] != r["status"]:
            new.append((name, "(status HTTP)", f"mock={m['status']} real={r['status']}"))
        found: list[tuple[str, str]] = []
        diff(shape(m["body"]), shape(r["body"]), "", found)
        for p, msg in found:
            reason = ACCEPTED.get((name, p))
            if reason:
                accepted.append((name, p, f"{msg}  -> ACEPTADA: {reason}"))
            elif "(info)" in msg:
                info.append((name, p, msg))
            else:
                new.append((name, p, msg))
    for name in real:
        if name not in mock:
            new.append((name, "(endpoint)", "falta en el mock"))
    return accepted, new, info


def main() -> int:
    ap = argparse.ArgumentParser(description="Compara claves y tipos de respuestas: mock vs backend real")
    ap.add_argument("--mock", help="URL base del mock (p. ej. http://localhost:8000 o :8001)")
    ap.add_argument("--real", help="URL base del backend real (p. ej. http://localhost:8000/api/v1)")
    ap.add_argument("--capture-mock", metavar="ARCHIVO", help="guarda las respuestas del --mock en un JSON y termina")
    ap.add_argument("--mock-json", metavar="ARCHIVO", help="usa respuestas del mock capturadas antes")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    try:
        if args.capture_mock:
            if not args.mock:
                ap.error("--capture-mock requiere --mock")
            data = capture(args.mock)
            with open(args.capture_mock, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            print(f"Capturadas {len(data)} respuestas del mock en {args.capture_mock}:")
            for n, v in data.items():
                print(f"  {v['path']:55s} -> {v['status']}")
            return 0
        if not args.real or not (args.mock or args.mock_json):
            ap.error("indique --real y (--mock o --mock-json), o bien --capture-mock")
        if args.mock_json:
            with open(args.mock_json, encoding="utf-8") as f:
                mock = json.load(f)
        else:
            mock = capture(args.mock)
        real = capture(args.real)
    except httpx.HTTPError as e:
        print(f"ERROR: no se pudo consultar un servidor: {e}")
        return 2

    print("Endpoints comparados:")
    for n in mock:
        print(f"  {mock[n]['path']:55s} mock={mock[n]['status']}  real={real.get(n, {}).get('status')}")
    accepted, new, info = compare(mock, real)
    print(f"\nDiferencias ACEPTADAS ({len(accepted)}):")
    for n, p, msg in accepted:
        print(f"  [{n}] {p}: {msg}")
    print(f"\nDiferencias NUEVAS ({len(new)}):")
    for n, p, msg in new:
        print(f"  [{n}] {p}: {msg}")
    if not new:
        print("  (ninguna)")
    print("\nNota: los valores no se comparan (p. ej. notifications/test: mock 'enviada' vs real 'simulada').")
    return 1 if new else 0


if __name__ == "__main__":
    raise SystemExit(main())
