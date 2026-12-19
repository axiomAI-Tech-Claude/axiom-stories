"""Publie sur Instagram les story sequences deposees dans queue/.

Chaque sequence est un dossier queue/<id>/ qui contient :
  - manifest.json : {"id": "...", "slides": ["01.jpg", "02.jpg", ...]}
  - les images JPEG des slides (1080x1920)

Pour chaque slide, dans l'ordre :
  1. on cree un conteneur STORIES avec l'adresse publique de l'image (raw.githubusercontent.com)
  2. on attend que Meta ait fini de traiter l'image
  3. on publie

Le resultat de chaque sequence est ecrit dans results/<id>.json. Claude le lit
pour savoir si tout s'est bien passe, et cree une alerte Google Calendar sinon.

La cle (IG_TOKEN) n'est jamais affichee.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://graph.facebook.com/v25.0"
TOKEN = os.environ["IG_TOKEN"]
IG_USER_ID = os.environ["IG_USER_ID"]
REPO = os.environ["GITHUB_REPOSITORY"]  # proprietaire/depot
SHA = os.environ["GITHUB_SHA"]  # commit qui contient les images

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
RESULTS = ROOT / "results"


def call(method, path, params):
    """Appel a l'API Instagram. Retourne (ok, reponse_json)."""
    params = dict(params, access_token=TOKEN)
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}", method="GET")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return True, json.loads(resp.read().decode())
    except urllib.error.HTTPError as err:
        try:
            body = json.loads(err.read().decode())
        except Exception:
            body = {"error": {"message": f"HTTP {err.code}"}}
        return False, body
    except Exception as err:  # reseau, delai, etc.
        return False, {"error": {"message": str(err)}}


def clean_error(resp):
    """Garde seulement le message d'erreur, sans jamais inclure la cle."""
    err = resp.get("error", {}) if isinstance(resp, dict) else {}
    msg = err.get("message", str(resp))
    # Codes Meta (code, sous-code, type) : indispensables pour savoir POURQUOI
    # l'acces est refuse (app restreinte, compte a verifier, cle invalide...).
    details = [f"{k}={err[k]}" for k in ("code", "error_subcode", "type", "fbtrace_id") if k in err]
    if err.get("error_user_msg"):
        details.append(f"user_msg={err['error_user_msg']}")
    if details:
        msg = f"{msg} ({', '.join(str(d) for d in details)})"
    return msg.replace(TOKEN, "***")


def publish_slide(image_url):
    ok, resp = call("POST", f"{IG_USER_ID}/media",
                    {"image_url": image_url, "media_type": "STORIES"})
    if not ok or "id" not in resp:
        return {"ok": False, "step": "conteneur", "error": clean_error(resp)}
    container = resp["id"]

    # Attendre que Meta ait telecharge et traite l'image (max ~2 min)
    for _ in range(24):
        ok, st = call("GET", container, {"fields": "status_code"})
        code = st.get("status_code") if ok else None
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            return {"ok": False, "step": "traitement", "error": f"statut {code}"}
        time.sleep(5)
    else:
        return {"ok": False, "step": "traitement", "error": "delai depasse"}

    ok, pub = call("POST", f"{IG_USER_ID}/media_publish", {"creation_id": container})
    if not ok or "id" not in pub:
        return {"ok": False, "step": "publication", "error": clean_error(pub)}
    return {"ok": True, "media_id": pub["id"]}


def main():
    RESULTS.mkdir(exist_ok=True)
    folders = sorted(p for p in QUEUE.iterdir() if p.is_dir()) if QUEUE.exists() else []
    if not folders:
        print("Rien a publier.")
        return 0

    any_error = False
    for folder in folders:
        manifest_path = folder / "manifest.json"
        if not manifest_path.exists():
            print(f"{folder.name} : manifest.json manquant, ignore.")
            continue
        manifest = json.loads(manifest_path.read_text())
        seq_id = manifest.get("id", folder.name)
        result = {
            "id": seq_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "slides": [],
        }
        for name in manifest["slides"]:
            rel = f"queue/{folder.name}/{name}"
            url = f"https://raw.githubusercontent.com/{REPO}/{SHA}/{rel}"
            out = publish_slide(url)
            out["slide"] = name
            result["slides"].append(out)
            print(f"{seq_id} / {name} : {'OK' if out['ok'] else 'ERREUR - ' + out['error']}")
            if not out["ok"]:
                any_error = True
                break  # on n'envoie pas la suite d'une sequence incomplete
            time.sleep(3)
        result["status"] = "ok" if all(s["ok"] for s in result["slides"]) else "erreur"
        result["finished_at"] = datetime.now(timezone.utc).isoformat()
        (RESULTS / f"{seq_id}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))

    return 1 if any_error else 0


if __name__ == "__main__":
    sys.exit(main())
