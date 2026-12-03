import os
from pathlib import Path

from flask import Flask, abort, render_template, render_template_string

import db
import auth


app = Flask(__name__, template_folder="views", static_folder="assets",
            static_url_path="/assets")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
if not app.config["SECRET_KEY"] or not app.config["SECRET_KEY"].strip():
    raise RuntimeError("Configura la variable de entorno SECRET_KEY antes de iniciar Flask.")
app.config.update(
    TEMPLATES_AUTO_RELOAD=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,
)
app.config["DATABASE"] = str(Path(app.instance_path) / "aroma_origen.sqlite")

db.init_app(app)
app.register_blueprint(auth.bp)
app.cli.add_command(auth.create_admin_command)

FRAGMENTOS_PUBLICOS = {
    "main/navbar/navbar.html",
    "main/body/body.html",
    "main/footer/footer.html",
    "shop/catalog.html",
    "shop/product_list.html",
    "checkout/checkout.html",
}


@app.get("/")
@app.get("/index.html")
def inicio():
    archivo = Path(app.root_path) / "index.html"
    return render_template_string(archivo.read_text(encoding="utf-8"))


@app.get("/views/<path:fragmento>")
def fragmento_publico(fragmento):
    if fragmento not in FRAGMENTOS_PUBLICOS:
        abort(404)
    return render_template(fragmento)


if __name__ == "__main__":
    app.run()
