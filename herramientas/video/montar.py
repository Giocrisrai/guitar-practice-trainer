"""Paso 2 y 3 del video: recibe el video del navegador y monta el archivo final.

    uv run python -m herramientas.video.montar PASADAS SALIDA.mp4
    (cd interfaz && pnpm exec vite --port 8430)
    abrir http://127.0.0.1:8430/video/?tramo=0,2 y /video/?tramo=1

Los dos enlaces se pueden renderizar a la vez. Cuando llega el ultimo trozo, une los
tramos, mezcla el sonido y termina. Necesita ffmpeg.
"""

from __future__ import annotations

import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from scipy.io import wavfile

FPS = 60
PUERTO = 8431
ORIGEN = "http://127.0.0.1:8430"
# (pasada, segundo del cabezal en que empieza, duracion), igual que en render.ts.
TRAMOS = [("acordes", -1.0, 17.0), ("melodia", -1.0, 33.0), ("acordes", 16.0, 14.0)]


class Tramo:
    """El video crudo de un tramo, con los trozos en orden aunque lleguen desordenados."""

    def __init__(self, archivo: Path) -> None:
        self.candado = threading.Lock()
        self.espera: dict[int, bytes] = {}
        self.siguiente = 0
        self.hecho = threading.Event()
        self.archivo = archivo.open("wb")

    def poner(self, n: int, total: int, trozo: bytes) -> None:
        with self.candado:
            self.espera[n] = trozo
            while self.siguiente in self.espera:
                self.archivo.write(self.espera.pop(self.siguiente))
                self.siguiente += 1
            if self.siguiente == total and not self.hecho.is_set():
                self.archivo.close()
                self.hecho.set()


def mezclar(pasadas: Path) -> tuple[int, np.ndarray]:
    """La banda sonora: cada tramo con su pasada, fundidos para que no haya cortes."""
    trozos = []
    for nombre, desde, dura in TRAMOS:
        fs, y = wavfile.read(pasadas / f"{nombre}.wav")
        previo = np.zeros(int(max(0.0, -desde) * fs), dtype=np.float32)
        y = np.concatenate([previo, y[int(max(0.0, desde) * fs) :], np.zeros(int(dura * fs))])
        y = y[: int(dura * fs)].copy()
        fundido = int(0.6 * fs)
        y[:fundido] *= np.linspace(0, 1, fundido)
        y[-fundido:] *= np.linspace(1, 0, fundido)
        trozos.append(y / np.sqrt(np.mean(y**2)))
    mezcla = np.concatenate(trozos)
    return fs, (mezcla * 0.89 / np.max(np.abs(mezcla))).astype(np.float32)


def main(pasadas: Path, salida: Path) -> None:
    parciales = [salida.with_name(f"{salida.stem}-tramo{i}.h264") for i in range(len(TRAMOS))]
    tramos = [Tramo(p) for p in parciales]

    class Manejador(BaseHTTPRequestHandler):
        def _responder(self, codigo: int, cuerpo: bytes = b"") -> None:
            self.send_response(codigo)
            self.send_header("Access-Control-Allow-Origin", ORIGEN)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_GET(self) -> None:
            nombre = self.path.removeprefix("/")
            if nombre not in {f"{t[0]}.json" for t in TRAMOS}:
                return self._responder(404)
            self._responder(200, (pasadas / nombre).read_bytes())

        def do_POST(self) -> None:
            trozo = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.headers.get("Origin") != ORIGEN:
                return self._responder(403)
            _, tramo, n, total = self.path.strip("/").split("/")
            tramos[int(tramo)].poner(int(n), int(total), trozo)
            self._responder(200)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", ORIGEN)
            self.send_header("Access-Control-Allow-Headers", "content-type")
            self.end_headers()

        def log_message(self, *_: object) -> None:
            pass

    servidor = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    print(f"Esperando video en http://127.0.0.1:{PUERTO}", flush=True)
    for i, tramo in enumerate(tramos):
        tramo.hecho.wait()
        print(f"tramo {i} listo", flush=True)
    servidor.shutdown()

    sonido = salida.with_suffix(".wav")
    wavfile.write(sonido, *mezclar(pasadas))
    crudo = salida.with_suffix(".h264")
    with crudo.open("wb") as unido:
        for parcial in parciales:
            unido.write(parcial.read_bytes())
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "h264", "-framerate", str(FPS),
         "-i", str(crudo), "-i", str(sonido), "-c:v", "libx264", "-preset", "medium",
         "-b:v", "2850k", "-maxrate", "9M", "-bufsize", "12M",
         "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(salida)],
        check=True,
    )
    for sobra in (*parciales, sonido, crudo):
        sobra.unlink()
    print("video", salida, salida.stat().st_size // 1024, "kB", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
