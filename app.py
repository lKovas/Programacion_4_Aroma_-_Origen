import os
from pathlib import Path

from flask import Flask, render_template

import carrito
import db
import auth
import shop
import admin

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
app.register_blueprint(carrito.bp)
app.register_blueprint(admin.bp)
app.register_blueprint(shop.bp)
app.cli.add_command(shop.seed_command)
app.cli.add_command(auth.create_admin_command)


@app.get("/")
@app.get("/index.html")
def inicio():
    return render_template("main/home.html")


if __name__ == "__main__":
    app.run()