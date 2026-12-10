#!/usr/bin/env python3
"""Publica no Instagram os posts aprovados da fila (queue.json) cujo horario ja chegou.

Usa a API oficial do Instagram (Graph API) com o token do usuario de sistema
guardado no segredo IG_TOKEN. Midias servidas pelo GitHub Pages deste repositorio.

Modos:
  python scripts/publish.py            -> publica o que estiver vencido
  python scripts/publish.py --check    -> so confere token e acesso, nao publica nada
  python scripts/publish.py --audios   -> lista musicas em alta liberadas para uso por terceiros
                                          (Instagram Audio API) e grava em audios.json; nao publica nada
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

GRAPH = "https://graph.facebook.com/v23.0"
IG_USER_ID = os.environ.get("IG_USER_ID", "17841421191737137")
TOKEN = os.environ.get("IG_TOKEN", "")
PAGES_BASE = os.environ.get(
    "PAGES_BASE", "https://larangeiraemiranda-creator.github.io/lm-instagram"
)
QUEUE = "queue.json"
MAX_LATE = timedelta(hours=6)  # depois disso o post nao sai sozinho (vira "expirado")


class PublishUncertain(Exception):
    """Erro na etapa final: o post pode ter saido. Exige conferencia humana."""


def api(method, path, params=None):
    params = dict(params or {})
    params["access_token"] = TOKEN
    data = urllib.parse.urlencode(params).encode()
    url = f"{GRAPH}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise RuntimeError(f"HTTP {e.code} em {path}: {body}") from None


def media_url(rel):
    if rel.startswith("http"):
        return rel
    return f"{PAGES_BASE}/{rel.lstrip('/')}"


def url_ok(url):
    try:
        req = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200
    except Exception:
        return False


def wait_container(cid, timeout_s=600):
    start = time.time()
    while time.time() - start < timeout_s:
        st = api("GET", cid, {"fields": "status_code,status"})
        code = st.get("status_code")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {cid} falhou: {st}")
        time.sleep(10)
    raise RuntimeError(f"container {cid} nao ficou pronto em {timeout_s}s")


def is_video(rel):
    return rel.lower().endswith((".mp4", ".mov"))


def child_container(rel):
    url = media_url(rel)
    if is_video(rel):
        c = api("POST", f"{IG_USER_ID}/media",
                {"media_type": "VIDEO", "video_url": url, "is_carousel_item": "true"})
        wait_container(c["id"])
    else:
        c = api("POST", f"{IG_USER_ID}/media",
                {"image_url": url, "is_carousel_item": "true"})
    return c["id"]


def publish(post):
    kind = post["type"].upper()
    caption = post.get("caption", "")
    files = post["media"]

    for f in files + ([post["cover"]] if post.get("cover") else []):
        if not url_ok(media_url(f)):
            raise FileNotFoundError(f"midia ainda nao disponivel no Pages: {media_url(f)}")

    if kind == "IMAGE":
        c = api("POST", f"{IG_USER_ID}/media",
                {"image_url": media_url(files[0]), "caption": caption})
        cid = c["id"]
    elif kind == "CAROUSEL":
        children = [child_container(f) for f in files]
        c = api("POST", f"{IG_USER_ID}/media",
                {"media_type": "CAROUSEL", "children": ",".join(children), "caption": caption})
        cid = c["id"]
        wait_container(cid)
    elif kind == "REELS":
        params = {"media_type": "REELS", "video_url": media_url(files[0]),
                  "caption": caption, "share_to_feed": "true"}
        if post.get("cover"):
            params["cover_url"] = media_url(post["cover"])
        if post.get("audio_id"):  # musica liberada para terceiros (Instagram Audio API)
            params["audio_configuration"] = json.dumps({
                "audio_id": str(post["audio_id"]),
                "audio_volume": int(post.get("audio_volume", 100)),
                "video_volume": int(post.get("video_volume", 0)),
            })
        c = api("POST", f"{IG_USER_ID}/media", params)
        cid = c["id"]
        wait_container(cid)
    else:
        raise ValueError(f"tipo desconhecido: {kind}")

    try:
        pub = api("POST", f"{IG_USER_ID}/media_publish", {"creation_id": cid})
    except Exception as e:  # noqa: BLE001
        # pode ter publicado mesmo com erro de rede: nao tenta de novo sozinho
        raise PublishUncertain(str(e)) from None
    try:  # o post ja saiu; falha aqui nao pode gerar nova tentativa (evita post duplicado)
        link = api("GET", pub["id"], {"fields": "permalink"}).get("permalink", "")
    except Exception:  # noqa: BLE001
        link = ""
    return pub["id"], link


def parse_dt(s):
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone(timedelta(hours=-3)))  # America/Sao_Paulo
    return dt


def main():
    if not TOKEN:
        print("ERRO: segredo IG_TOKEN ausente.")
        sys.exit(1)

    if "--check" in sys.argv:
        me = api("GET", IG_USER_ID, {"fields": "username,media_count"})
        lim = api("GET", f"{IG_USER_ID}/content_publishing_limit",
                  {"fields": "quota_usage,config"})
        print(f"OK: token valido para @{me.get('username')} "
              f"({me.get('media_count')} posts). Limite de publicacao: {lim}")
        return

    if "--audios" in sys.argv:
        termo = os.environ.get("AUDIO_BUSCA", "").strip()
        params = {"audio_type": "music", "user_id": IG_USER_ID}
        if termo:
            params["search_query"] = termo
        res = api("GET", "ig_audio", params)
        out = {"gerado_em": datetime.now(timezone.utc).isoformat(),
               "busca": termo or "(em alta)", "resultado": res}
        with open("audios.json", "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        print(f"OK: {len(res.get('data', []))} faixas gravadas em audios.json")
        return

    with open(QUEUE, encoding="utf-8") as fh:
        queue = json.load(fh)

    now = datetime.now(timezone.utc)
    changed = False
    failures = 0
    for post in queue:
        if post.get("status") != "pendente":
            continue
        due = parse_dt(post["publish_at"])
        if due > now:
            continue
        if now - due > MAX_LATE:
            post["status"] = "expirado"
            post["result"] = f"nao publicado: passou mais de {MAX_LATE} do horario"
            changed = True
            print(f"[{post['id']}] expirado")
            continue
        try:
            mid, link = publish(post)
            post["status"] = "publicado"
            post["result"] = {"media_id": mid, "permalink": link,
                              "published_at": now.isoformat()}
            print(f"[{post['id']}] publicado: {link}")
        except PublishUncertain as e:
            post["status"] = "verificar"
            post["last_error"] = str(e)[:500]
            failures += 1
            print(f"[{post['id']}] VERIFICAR no Instagram se saiu: {e}")
        except FileNotFoundError as e:
            print(f"[{post['id']}] aguardando Pages: {e}")  # tenta de novo na proxima rodada
            continue
        except Exception as e:  # noqa: BLE001
            post["attempts"] = post.get("attempts", 0) + 1
            post["last_error"] = str(e)[:500]
            if post["attempts"] >= 3:
                post["status"] = "falhou"
            failures += 1
            print(f"[{post['id']}] erro: {e}")
        changed = True

    if changed:
        with open(QUEUE, "w", encoding="utf-8") as fh:
            json.dump(queue, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
