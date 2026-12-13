"""Pipeline das aulas em vídeo de Tom Mitchell (archive.org) usadas no mestrado.

Uso (sempre com o Python do .venv):
    .venv\\Scripts\\python scripts\\aula_mitchell.py listar
    .venv\\Scripts\\python scripts\\aula_mitchell.py status      <aula>
    .venv\\Scripts\\python scripts\\aula_mitchell.py baixar      <aula>
    .venv\\Scripts\\python scripts\\aula_mitchell.py transcrever <aula> [--limite 480]
    .venv\\Scripts\\python scripts\\aula_mitchell.py juntar      <aula>
    .venv\\Scripts\\python scripts\\aula_mitchell.py gravar      <aula>

<aula> é o id mostrado por `listar` ("2", "02", "13b"...). Um número que corresponde a mais
de um arquivo (a aula 13 tem quatro) exige a letra.

`transcrever` trabalha em blocos: para depois de --limite segundos de processamento e grava o
progresso; rode de novo até sair "[OK]". A tradução não é feita aqui: o tutor (ou o agente
aula-mitchell) escreve transcricoes/_trad/<base>/parteN.txt com linhas "N|texto" e `juntar`
monta o .pt-BR.srt com os tempos do original.

Tudo fica em transcricoes/ (fora do git).
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ITEM = "academictorrents_35b6b8bf0c2931ba7ecd8a1a8e65fa32f3e7473f"
URL_META = f"https://archive.org/metadata/{ITEM}/files"
URL_DOWNLOAD = f"https://archive.org/download/{ITEM}/"
RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "transcricoes"
MIDIA = SAIDA / "midia"
CACHE_META = SAIDA / "_archive-files.json"
PREFIXO = "mitchell-2012"  # rótulo do item no archive.org; a aula 01 é de 2015-01-12 (ver BIBLIOGRAFIA/FONTES)
MODELO = "small.en"


# ---------- catálogo ----------

def _arquivos() -> list[dict]:
    if not CACHE_META.exists():
        SAIDA.mkdir(exist_ok=True)
        req = urllib.request.Request(URL_META, headers={"User-Agent": "agi-master-estudos/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            CACHE_META.write_bytes(r.read())
    dados = json.loads(CACHE_META.read_text(encoding="utf-8"))
    lista = dados["result"] if isinstance(dados, dict) else dados
    return [f for f in lista if f.get("source") == "original" and f["name"].lower().endswith(".mp4")]


def _slug(nome: str) -> str:
    s = re.sub(r"^\d+[._ ]*", "", Path(nome).stem)
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def catalogo() -> list[dict]:
    """Aulas em ordem, com id estável: número com 2 dígitos e letra quando o número se repete."""
    por_num: dict[int, list[dict]] = {}
    for f in _arquivos():
        m = re.match(r"^(\d+)", f["name"])
        if m:
            por_num.setdefault(int(m.group(1)), []).append(f)
    aulas = []
    for n in sorted(por_num):
        grupo = sorted(por_num[n], key=lambda f: f["name"])
        for i, f in enumerate(grupo):
            aid = f"{n:02d}" + ("abcdefgh"[i] if len(grupo) > 1 else "")
            aulas.append({"id": aid, "arquivo": f["name"], "bytes": int(f.get("size", 0)),
                          "md5": f.get("md5"), "duracao_s": float(f.get("length", 0) or 0),
                          "base": f"{PREFIXO}-{aid}-{_slug(f['name'])}"})
    return aulas


def achar(aula: str) -> dict:
    aula = aula.strip().lower()
    m = re.fullmatch(r"(\d+)([a-h]?)", aula)
    if not m:
        sys.exit(f"[ERRO] id de aula inválido: {aula!r} (use o que `listar` mostra)")
    alvo = f"{int(m.group(1)):02d}{m.group(2)}"
    aulas = catalogo()
    exata = [a for a in aulas if a["id"] == alvo]
    if exata:
        return exata[0]
    mesmas = [a for a in aulas if a["id"].startswith(alvo)]
    if mesmas:
        opcoes = "; ".join(f"{a['id']} = {a['arquivo']}" for a in mesmas)
        sys.exit(f"[AMBIGUO] a aula {alvo} tem {len(mesmas)} arquivos: {opcoes}. Informe a letra.")
    sys.exit(f"[ERRO] aula {alvo} não existe. Rode `listar`.")


def caminhos(a: dict) -> dict[str, Path]:
    b = a["base"]
    return {"mp4": MIDIA / f"{b}.mp4", "srt": SAIDA / f"{b}.srt", "txt": SAIDA / f"{b}.txt",
            "meta": SAIDA / f"{b}.meta.json", "parcial": SAIDA / f"{b}.parcial.srt",
            "estado": SAIDA / f"{b}.parcial.json", "trad": SAIDA / "_trad" / b,
            "srt_pt": SAIDA / f"{b}.pt-BR.srt", "txt_pt": SAIDA / f"{b}.pt-BR.txt",
            "legendado": MIDIA / f"{b}.legendado-pt-BR.mp4", "quadro": SAIDA / "_quadros" / f"{b}.png"}


# ---------- utilidades SRT ----------

def _tempo_srt(seg: float) -> str:
    ms = int(round(seg * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _blocos_srt(p: Path) -> list[list[str]]:
    texto = p.read_text(encoding="utf-8").strip() if p.exists() else ""
    return [b.splitlines() for b in re.split(r"\n\s*\n", texto) if b.strip()]


# ---------- comandos ----------

def cmd_listar(_):
    for a in catalogo():
        mm = int(a["duracao_s"] // 60)
        print(f"{a['id']:>4}  {mm:>3} min  {a['bytes'] / 1e6:>6.0f} MB  {a['arquivo']}")
    return 0


def cmd_status(args):
    a = achar(args.aula)
    c = caminhos(a)
    partes = sorted(c["trad"].glob("parte*.txt")) if c["trad"].exists() else []
    trad_n = sum(1 for p in partes for l in p.read_text(encoding="utf-8").splitlines() if l.strip())
    total = len(_blocos_srt(c["srt"]))
    estado = json.loads(c["estado"].read_text(encoding="utf-8")) if c["estado"].exists() else None
    print(f"aula {a['id']}: {a['arquivo']} ({a['duracao_s'] / 60:.0f} min) → base {a['base']}")
    print(f"  baixado:     {'sim' if c['mp4'].exists() else 'não'}")
    if c["srt"].exists():
        print(f"  transcrição: completa ({total} trechos)")
    elif estado:
        print(f"  transcrição: parcial ({estado['ate_s']:.0f}/{estado['duracao_s']:.0f} s)")
    else:
        print("  transcrição: não iniciada")
    print(f"  tradução:    {trad_n}/{total or '?'} trechos em {len(partes)} parte(s)"
          + (" · pt-BR.srt pronto" if c["srt_pt"].exists() else ""))
    print(f"  legendado:   {'sim' if c['legendado'].exists() else 'não'}")
    return 0


def cmd_baixar(args):
    a = achar(args.aula)
    c = caminhos(a)
    MIDIA.mkdir(parents=True, exist_ok=True)
    if c["mp4"].exists() and _md5(c["mp4"]) == a["md5"]:
        print(f"[OK] já baixado e íntegro: {c['mp4']}")
        return 0
    url = URL_DOWNLOAD + urllib.parse.quote(a["arquivo"])
    tmp = c["mp4"].with_suffix(".baixando")
    req = urllib.request.Request(url, headers={"User-Agent": "agi-master-estudos/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    md5 = _md5(tmp)
    if a["md5"] and md5 != a["md5"]:
        tmp.unlink()
        print(f"[ERRO] MD5 não confere ({md5} ≠ {a['md5']}); arquivo descartado", file=sys.stderr)
        return 1
    tmp.replace(c["mp4"])
    print(f"[OK] {c['mp4'].name}: {c['mp4'].stat().st_size} bytes, MD5 confere com o archive.org")
    return 0


def _md5(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def cmd_transcrever(args):
    a = achar(args.aula)
    c = caminhos(a)
    if c["srt"].exists():
        print(f"[OK] transcrição já completa: {c['srt'].name}")
        return 0
    if not c["mp4"].exists():
        print("[ERRO] vídeo não baixado; rode `baixar` antes", file=sys.stderr)
        return 1
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    from faster_whisper import WhisperModel, decode_audio

    inicio = time.monotonic()
    estado = (json.loads(c["estado"].read_text(encoding="utf-8")) if c["estado"].exists()
              else {"ate_s": 0.0, "n": 0, "processamento_s": 0.0, "duracao_s": None})
    taxa = 16000
    audio = decode_audio(str(c["mp4"]), sampling_rate=taxa)
    duracao = len(audio) / taxa
    estado["duracao_s"] = round(duracao, 1)
    deslocamento = estado["ate_s"]
    trecho = audio[int(deslocamento * taxa):]
    modelo = WhisperModel(MODELO, device="cpu", compute_type="int8", cpu_threads=4)
    segmentos, _ = modelo.transcribe(trecho, language="en", vad_filter=True, beam_size=5)

    terminou = True
    with open(c["parcial"], "a", encoding="utf-8") as srt:
        for seg in segmentos:
            texto = seg.text.strip()
            if not texto:
                continue
            ini, fim = seg.start + deslocamento, seg.end + deslocamento
            estado["n"] += 1
            srt.write(f"{estado['n']}\n{_tempo_srt(ini)} --> {_tempo_srt(fim)}\n{texto}\n\n")
            srt.flush()
            estado["ate_s"] = round(fim, 3)
            if time.monotonic() - inicio > args.limite:
                terminou = False
                break
    estado["processamento_s"] = round(estado["processamento_s"] + time.monotonic() - inicio, 1)

    if not terminou:
        c["estado"].write_text(json.dumps(estado, indent=2), encoding="utf-8")
        print(f"[CONTINUAR] {estado['ate_s']:.0f}/{duracao:.0f} s transcritos "
              f"({estado['n']} trechos). Rode `transcrever {a['id']}` de novo.")
        return 0

    c["parcial"].replace(c["srt"])
    c["estado"].unlink(missing_ok=True)
    blocos = _blocos_srt(c["srt"])
    c["txt"].write_text(" ".join(b[2] for b in blocos if len(b) > 2) + "\n", encoding="utf-8")
    meta = {"arquivo": c["mp4"].name, "origem": URL_DOWNLOAD + urllib.parse.quote(a["arquivo"]),
            "modelo": MODELO, "idioma": "en", "dispositivo": "cpu/int8",
            "duracao_audio_s": round(duracao, 1), "processamento_s": estado["processamento_s"],
            "fator_tempo_real": round(estado["processamento_s"] / duracao, 3) if duracao else None,
            "segmentos": len(blocos), "gerado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
            "aviso": "Transcrição automática, não revisada. Citação exata só depois de conferir no vídeo."}
    c["meta"].write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] {c['srt'].name}: {len(blocos)} trechos, {estado['processamento_s']:.0f} s de processamento")
    return 0


def cmd_juntar(args):
    a = achar(args.aula)
    c = caminhos(a)
    blocos = _blocos_srt(c["srt"])
    if not blocos:
        print("[ERRO] transcrição em inglês ausente; rode `transcrever`", file=sys.stderr)
        return 1
    trad: dict[int, str] = {}
    erros = []
    for p in sorted(c["trad"].glob("parte*.txt")):
        for i, linha in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if not linha.strip():
                continue
            if "|" not in linha:
                erros.append(f"{p.name}:{i} sem '|'")
                continue
            n, txt = linha.split("|", 1)
            if not n.strip().isdigit():
                erros.append(f"{p.name}:{i} número inválido {n!r}")
                continue
            if int(n) in trad:
                erros.append(f"{p.name}:{i} trecho {n} duplicado")
            trad[int(n)] = txt.strip()
    numeros = [int(b[0]) for b in blocos]
    faltam = [n for n in numeros if n not in trad or not trad[n]]
    extras = sorted(set(trad) - set(numeros))
    if erros or faltam or extras:
        print(f"[ERRO] tradução incompleta. faltam: {faltam[:40]}{' ...' if len(faltam) > 40 else ''} "
              f"({len(faltam)}); extras: {extras[:20]}; problemas: {erros[:20]}", file=sys.stderr)
        return 1
    saida = [f"{b[0]}\n{b[1]}\n{trad[int(b[0])]}\n" for b in blocos]
    c["srt_pt"].write_text("\n".join(saida), encoding="utf-8")
    c["txt_pt"].write_text(" ".join(trad[n] for n in numeros) + "\n", encoding="utf-8")
    print(f"[OK] {c['srt_pt'].name}: {len(saida)} trechos com os tempos do original; {c['txt_pt'].name}")
    return 0


def _ffmpeg() -> str:
    achado = shutil.which("ffmpeg")
    if achado:
        return achado
    padrao = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin\ffmpeg.exe")
    candidatos = sorted(glob.glob(padrao))
    if not candidatos:
        sys.exit("[ERRO] ffmpeg não encontrado (instale com: winget install --id Gyan.FFmpeg -e)")
    return candidatos[-1]


def cmd_gravar(args):
    a = achar(args.aula)
    c = caminhos(a)
    if not c["srt_pt"].exists():
        print("[ERRO] legenda pt-BR ausente; rode `juntar` antes", file=sys.stderr)
        return 1
    ff = _ffmpeg()
    estilo = "FontName=Arial,FontSize=16,Outline=1,Shadow=0,MarginV=12"
    filtro = f"subtitles={c['srt_pt'].name}:charenc=UTF-8:force_style='{estilo}'"
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(c["mp4"]), "-vf", filtro,
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "copy",
           "-movflags", "+faststart", str(c["legendado"])]
    inicio = time.monotonic()
    r = subprocess.run(cmd, cwd=SAIDA)  # cwd = transcricoes/, para o filtro receber nome sem barras
    if r.returncode != 0:
        print("[ERRO] ffmpeg falhou", file=sys.stderr)
        return 1
    # quadro de conferência no meio do primeiro trecho com fala após 1 minuto
    blocos = _blocos_srt(c["srt_pt"])
    t = next((b[1].split(" --> ")[0] for b in blocos if b[1] >= "00:01:00"), "00:01:00,000").replace(",", ".")
    c["quadro"].parent.mkdir(exist_ok=True)
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", t, "-i", str(c["legendado"]),
                    "-frames:v", "1", str(c["quadro"])])
    mb = c["legendado"].stat().st_size / 1e6
    print(f"[OK] {c['legendado'].name}: {mb:.0f} MB em {time.monotonic() - inicio:.0f} s; "
          f"quadro de conferência em {c['quadro']} ({t})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("listar").set_defaults(f=cmd_listar)
    for nome, f in (("status", cmd_status), ("baixar", cmd_baixar), ("juntar", cmd_juntar), ("gravar", cmd_gravar)):
        p = sub.add_parser(nome)
        p.add_argument("aula")
        p.set_defaults(f=f)
    p = sub.add_parser("transcrever")
    p.add_argument("aula")
    p.add_argument("--limite", type=int, default=480, help="segundos de processamento por chamada")
    p.set_defaults(f=cmd_transcrever)
    args = ap.parse_args()
    return args.f(args)


if __name__ == "__main__":
    sys.exit(main())
