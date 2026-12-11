#!/usr/bin/env python3
"""Importa midias aprovadas de links publicos do Google Drive para media/ (lista em importar.json).

importar.json: [{"drive_id": "...", "path": "media/AAAA-MM-DD-slug/01.jpg"}, ...]
Baixa cada arquivo, confere que nao e pagina HTML e grava no caminho indicado.
"""
import json
import os
import sys
import urllib.request

URL = "https://drive.usercontent.google.com/download?id={}&export=download&confirm=t"

itens = json.load(open("importar.json", encoding="utf-8"))
erros = 0
for it in itens:
    dest = it["path"]
    if not dest.startswith("media/") or ".." in dest:
        print(f"ignorado (caminho invalido): {dest}")
        erros += 1
        continue
    try:
        with urllib.request.urlopen(URL.format(it["drive_id"]), timeout=120) as r:
            ctype = r.headers.get("Content-Type", "")
            data = r.read()
        if "text/html" in ctype or len(data) < 1000:
            raise RuntimeError(f"resposta inesperada ({ctype}, {len(data)} bytes): link nao publico?")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as fh:
            fh.write(data)
        print(f"ok: {dest} ({len(data)} bytes)")
    except Exception as e:  # noqa: BLE001
        print(f"ERRO {dest}: {e}")
        erros += 1
sys.exit(1 if erros else 0)
