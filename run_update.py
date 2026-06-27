"""Actualiza el registro maestro desde el `consolidado.md` de GitHub.

Regenera ``data/pacientes.xlsx`` con la tabla «Listado consolidado» del
documento (ya deduplicado), normalizando nombre/apellido, edad y cédula.
Pensado para ejecutarse a demanda (o periódicamente, vía cron/Programador).

Uso:
    python run_update.py             # descarga, normaliza y escribe
    python run_update.py --dry-run   # solo reporta, sin escribir
    python run_update.py --url <URL> --out <ruta>
"""
from __future__ import annotations

import argparse
import sys

from app.data_update import actualizar


def main() -> int:
    ap = argparse.ArgumentParser(description="Actualiza el registro maestro desde el consolidado.md.")
    ap.add_argument("--url", default=None, help="URL cruda del consolidado.md (por defecto, la configurada).")
    ap.add_argument("--out", default=None, help="Ruta de salida del Excel consolidado.")
    ap.add_argument("--dry-run", action="store_true", help="Calcula y reporta, sin escribir.")
    args = ap.parse_args()

    try:
        stats = actualizar(args.url, args.out, dry_run=args.dry_run)
    except Exception as exc:  # noqa: BLE001 - reporte legible en consola/cron
        print(f"[ERROR] No se pudo actualizar: {exc}", file=sys.stderr)
        print("        El archivo existente NO fue modificado.", file=sys.stderr)
        return 1

    print("Actualización del registro maestro")
    print(f"  Fuente:              {stats['fuente']}")
    print(f"  Consolidado:         {stats['consolidado']} personas")
    print(f"    con cédula:        {stats['con_cedula']}")
    print(f"    con edad:          {stats['con_edad']}")
    print(f"    con hospital:      {stats['con_hospital']} ({stats['hospitales_unicos']} hospitales/áreas)")
    if stats["escrito"]:
        print(f"  Escrito en:          {stats['salida']}")
    else:
        print("  (dry-run: no se escribió nada)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
