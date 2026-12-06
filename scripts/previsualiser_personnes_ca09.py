#!/usr/bin/env python3
"""Prévisualisation locale CA09, sans écriture ni promotion persistante.

Usage : python scripts/previsualiser_personnes_ca09.py --projection /chemin/projection_NON_VALIDE.json
Le serveur écoute uniquement sur 127.0.0.1. Les données candidates sont
adaptées en mémoire au contrat du lecteur, et ne doivent pas être publiées.
"""
import argparse
import copy
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit

from valider_personnes_fonctions import validate

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CATALOGUES = {
    "/data/personnes.json": ("personnes", "recette/personnes/schemas/personnes-v06.schema.json"),
    "/data/personnes-articles.json": ("personnes_articles", "docs/schemas/personnes-articles.schema.json"),
    "/data/personnes-fonctions.json": ("personnes_fonctions", "recette/personnes/schemas/personnes-fonctions-v01.schema.json"),
}
BANNER = ('<aside role="note" style="padding:12px 20px;background:#fff3cd;color:#594300;'
          'border-bottom:1px solid #d5b765;font-weight:700">RECETTE LOCALE — '
          'Données candidates non validées éditorialement · Ne pas diffuser.</aside>')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prepare_projection(envelope, root=ROOT):
    """Contrôle des contrats et adaptation strictement en mémoire."""
    from jsonschema import Draft202012Validator
    require(envelope.get("status") == "CANDIDAT_NON_VALIDE", "Projection candidate attendue")
    report = envelope.get("rapport", {})
    require(report.get("json_schema_validation") == "OK", "Rapport de validation absent ou incomplet")
    payloads = {}
    objects = {}
    for url, (key, schema_path) in CATALOGUES.items():
        obj = copy.deepcopy(envelope[key])
        require(obj.get("publication_status") == "CANDIDAT_NON_VALIDE", "Statut non candidat : " + key)
        obj["publication_status"] = "PUBLIC_PILOT"
        if key == "personnes_fonctions":
            for row in obj["attestations"]:
                require(row.get("validation") == "candidate", "Attestation non candidate")
                row["validation"] = "validated"
        schema = json.loads((root / schema_path).read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(obj)
        objects[key] = obj
        payloads[url] = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    validate(objects["personnes"], objects["personnes_articles"], objects["personnes_fonctions"])
    for key, report_key in (("personnes", "personnes"), ("personnes_articles", "bibliographie"),
                            ("personnes_fonctions", "fonctions")):
        require(objects[key]["totals"] == report.get(report_key), "Effectifs du rapport divergents : " + key)
    return payloads


class PreviewHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, docs=DOCS, payloads=None, port=8765, **kwargs):
        self.docs = Path(docs).resolve()
        self.payloads = payloads or {}
        self.preview_port = port
        super().__init__(*args, directory=str(self.docs), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Robots-Tag", "noindex, nofollow, noarchive")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def send_bytes(self, body, content_type, head):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def route(self, head=False):
        if self.headers.get("Host") not in {f"127.0.0.1:{self.preview_port}", f"localhost:{self.preview_port}"}:
            self.send_error(403, "Hote local attendu")
            return
        path = unquote(urlsplit(self.path).path)
        if path in self.payloads:
            self.send_bytes(self.payloads[path], "application/json; charset=utf-8", head)
            return
        if path in ("/personnes/", "/personnes/index.html"):
            page = (self.docs / "personnes/index.html").read_text(encoding="utf-8")
            require("<body>" in page, "Balise body absente")
            self.send_bytes(page.replace("<body>", "<body>" + BANNER, 1).encode("utf-8"),
                            "text/html; charset=utf-8", head)
            return
        target = Path(self.translate_path(self.path)).resolve()
        if not target.is_relative_to(self.docs):
            self.send_error(403)
            return
        if target.is_dir() and not (target / "index.html").is_file():
            self.send_error(404)
            return
        if target.is_dir() and not (target / "index.html").resolve().is_relative_to(self.docs):
            self.send_error(403)
            return
        if head:
            super().do_HEAD()
        else:
            super().do_GET()

    def do_GET(self):
        self.route()

    def do_HEAD(self):
        self.route(head=True)

    def list_directory(self, path):
        self.send_error(404)
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    require(1024 <= args.port <= 65535, "Port entre 1024 et 65535 requis")
    envelope = json.loads(args.projection.read_text(encoding="utf-8"))
    payloads = prepare_projection(envelope)
    handler = partial(PreviewHandler, payloads=payloads, port=args.port)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"Recette locale NON VALIDEE : http://127.0.0.1:{args.port}/personnes/", flush=True)
        print("Aucune ecriture dans docs/data. Ctrl-C pour arreter.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
