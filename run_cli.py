"""Prueba el bot por consola, sin WhatsApp.

Uso:
    python run_cli.py "González"
    python run_cli.py            # modo interactivo
"""

from __future__ import annotations

import asyncio
import sys

from app.bot import handle_message


async def _once(text: str) -> None:
    print(await handle_message(text))


async def _interactive() -> None:
    print("Bot Localizados (Ctrl+C para salir). Escribe un nombre o apellido:")
    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nHasta luego.")
            return
        if not text:
            continue
        print(await handle_message(text))
        print("-" * 40)


def main() -> None:
    if len(sys.argv) > 1:
        asyncio.run(_once(" ".join(sys.argv[1:])))
    else:
        asyncio.run(_interactive())


if __name__ == "__main__":
    main()
