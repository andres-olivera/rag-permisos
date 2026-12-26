"""Regenera y comprueba una réplica temporal. No cambia la copia de referencia."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def run(*args):
    subprocess.run([sys.executable, "-B", *args], cwd=ROOT, check=True)


def main():
    if sys.version_info < (3, 10):
        raise SystemExit("Necesitas Python 3.10 o posterior.")
    with tempfile.TemporaryDirectory() as output:
        run("experimento.py", "--salida", output, "--sin-tiempos")
        run("auditoria.py", output)
        viewer = Path(output) / "visor.html"
        run("crear_visor.py", output, "--salida", viewer)
        if viewer.stat().st_size < 500_000:
            raise RuntimeError("Visor incompleto")
        print("Réplica y visor verificados.")


if __name__ == "__main__":
    main()
