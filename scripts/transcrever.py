"""Transcreve o áudio de uma aula em vídeo com faster-whisper (CPU).

Uso (dentro do .venv):
    .venv\\Scripts\\python scripts\\transcrever.py transcricoes\\midia\\aula.mp4 [--modelo small.en] [--idioma en]

Gera, ao lado de transcricoes/: <nome>.srt (com tempos), <nome>.txt (texto corrido) e
<nome>.meta.json (modelo, duração do áudio, tempo de processamento). transcricoes/ fica fora do git.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from faster_whisper import WhisperModel

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "transcricoes"


def _tempo_srt(seg: float) -> str:
    ms = int(round(seg * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arquivo", type=Path)
    ap.add_argument("--modelo", default="small.en")
    ap.add_argument("--idioma", default="en")
    ap.add_argument("--threads", type=int, default=4)
    args = ap.parse_args()

    if not args.arquivo.is_file():
        print(f"[ERRO] arquivo não encontrado: {args.arquivo}", file=sys.stderr)
        return 1
    SAIDA.mkdir(exist_ok=True)
    base = SAIDA / args.arquivo.stem

    inicio = time.monotonic()
    modelo = WhisperModel(args.modelo, device="cpu", compute_type="int8", cpu_threads=args.threads)
    segmentos, info = modelo.transcribe(str(args.arquivo), language=args.idioma, vad_filter=True, beam_size=5)
    print(f"Áudio: {info.duration:.0f} s. Modelo {args.modelo}. Transcrevendo...", flush=True)

    linhas_txt: list[str] = []
    with open(base.with_suffix(".srt"), "w", encoding="utf-8") as srt:
        for i, seg in enumerate(segmentos, 1):
            texto = seg.text.strip()
            srt.write(f"{i}\n{_tempo_srt(seg.start)} --> {_tempo_srt(seg.end)}\n{texto}\n\n")
            srt.flush()
            linhas_txt.append(texto)
            if i % 50 == 0:
                decorrido = time.monotonic() - inicio
                print(f"  {seg.end:.0f}/{info.duration:.0f} s de áudio em {decorrido:.0f} s", flush=True)

    base.with_suffix(".txt").write_text(" ".join(linhas_txt) + "\n", encoding="utf-8")
    decorrido = time.monotonic() - inicio
    meta = {
        "arquivo": args.arquivo.name,
        "modelo": args.modelo,
        "idioma": args.idioma,
        "dispositivo": "cpu/int8",
        "duracao_audio_s": round(info.duration, 1),
        "processamento_s": round(decorrido, 1),
        "fator_tempo_real": round(decorrido / info.duration, 3) if info.duration else None,
        "segmentos": len(linhas_txt),
        "gerado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "aviso": "Transcrição automática, não revisada. Citação exata só depois de conferir no vídeo.",
    }
    base.with_suffix(".meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] {base.name}: {len(linhas_txt)} segmentos em {decorrido:.0f} s "
          f"(fator {meta['fator_tempo_real']}x do tempo real)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
