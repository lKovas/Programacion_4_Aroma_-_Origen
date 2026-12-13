import os
from pathlib import Path
import secrets

from flask import Flask, render_template, abort, redirect, request, session, url_for, flash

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

@app.post("/contacto")
def enviar_contacto():
    esperado = session.get("csrf_token")
    recibido = request.form.get("csrf_token", "")

    if not esperado or not secrets.compare_digest(esperado, recibido):
        abort(400, description="Formulario inválido. Recarga la página.")

    nombre = request.form.get("nombre", "").strip()
    correo = request.form.get("correo", "").strip()
    asunto = request.form.get("asunto", "").strip()
    mensaje = request.form.get("mensaje", "").strip()

    if not nombre or not correo or not asunto or not mensaje:
        abort(400, description="Todos los campos son obligatorios.")

    if len(nombre) > 100 or len(correo) > 150 or len(asunto) > 150 or len(mensaje) > 3000:
        abort(400, description="Uno de los campos supera el tamaño permitido.")

    conexion = db.get_db()
    conexion.execute(
        """INSERT INTO mensajes_contacto (nombre, correo, asunto, mensaje)
           VALUES (?, ?, ?, ?)""",
        (nombre, correo, asunto, mensaje)
    )
    conexion.commit()
    flash("¡Gracias por contactarnos! Hemos recibido tu mensaje.", "success")
    return redirect(url_for("inicio") + "#contacto")

if __name__ == "__main__":
    app.run()