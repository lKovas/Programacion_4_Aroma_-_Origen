import re
import secrets
import sqlite3
from functools import wraps

import click
from flask import (
    Blueprint, abort, flash, g, redirect, render_template, request,
    session, url_for,
)
from flask.cli import with_appcontext
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db


bp = Blueprint("auth", __name__, url_prefix="/auth")
ESTADOS = ("Pendiente", "En preparación", "Enviado", "Entregado", "Cancelado")

def normalizar_correo(correo):
    return correo.strip().lower()


def validar_identidad(nombre, correo):
    if not nombre or not correo:
        return "Completa todos los campos obligatorios."
    if len(nombre) > 150:
        return "El nombre no debe superar 150 caracteres."
    patron_correo = r"[a-z0-9._%+-]+@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
    parte_local = correo.split("@", 1)[0]
    if (len(correo) > 254 or len(parte_local) > 64
            or not re.fullmatch(patron_correo, correo)
            or parte_local.startswith(".") or parte_local.endswith(".")
            or ".." in parte_local):
        return "Ingresa un correo electrónico válido."
    return None


def validar_datos(nombre, correo, password, confirmacion):
    error = validar_identidad(nombre, correo)
    if error:
        return error
    if not password or not confirmacion:
        return "Completa todos los campos obligatorios."
    if len(password) < 8 or len(password) > 128:
        return "La contraseña debe tener entre 8 y 128 caracteres."
    if password != confirmacion:
        return "Las contraseñas no coinciden."
    return None


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


@bp.app_context_processor
def funciones_plantillas():
    return {"csrf_token": csrf_token}


@bp.before_request
def comprobar_csrf():
    if request.method == "POST":
        esperado = session.get("csrf_token")
        recibido = request.form.get("csrf_token", "")
        if not esperado or not secrets.compare_digest(esperado.encode(), recibido.encode()):
            abort(400, description="Formulario vencido o inválido. Recarga la página e intenta de nuevo.")


@bp.before_app_request
def cargar_usuario():
    g.usuario = None
    usuario_id = session.get("user_id")
    if usuario_id is not None:
        g.usuario = get_db().execute(
            "SELECT id, nombre, correo, telefono, direccion, rol FROM usuarios WHERE id = ?",
            (usuario_id,),
        ).fetchone()
        if g.usuario is None:
            session.clear()


@bp.after_request
def evitar_cache_privada(respuesta):
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


def login_required(vista):
    @wraps(vista)
    def protegida(*args, **kwargs):
        if g.usuario is None:
            return redirect(url_for("auth.login"))
        return vista(*args, **kwargs)
    return protegida


def admin_required(vista):
    @wraps(vista)
    @login_required
    def protegida(*args, **kwargs):
        if g.usuario["rol"] != "admin":
            abort(403)
        return vista(*args, **kwargs)
    return protegida


@bp.route("/register", methods=["GET", "POST"])
def register():
    nombre = ""
    correo = ""
    error = None
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        correo = normalizar_correo(request.form.get("correo", ""))
        password = request.form.get("password", "")
        confirmacion = request.form.get("confirmacion", "")
        error = validar_datos(nombre, correo, password, confirmacion)
        if error is None:
            conexion = get_db()
            try:
                conexion.execute(
                    "INSERT INTO usuarios (nombre, correo, password_hash, rol) "
                    "VALUES (?, ?, ?, 'usuario')",
                    (nombre, correo, generate_password_hash(password)),
                )
                conexion.commit()
            except sqlite3.IntegrityError:
                conexion.rollback()
                error = "Ya existe una cuenta con ese correo electrónico."
            else:
                flash("Cuenta creada correctamente. Ya puedes iniciar sesión.", "success")
                return redirect(url_for("auth.login"))
    return render_template("account/register.html", error=error, nombre=nombre, correo=correo)


@bp.route("/login", methods=["GET", "POST"])
def login():
    correo = ""
    error = None
    if request.method == "POST":
        correo = normalizar_correo(request.form.get("correo", ""))
        password = request.form.get("password", "")
        usuario = get_db().execute(
            "SELECT id, password_hash FROM usuarios WHERE correo = ?", (correo,)
        ).fetchone()
        if (usuario is None or not password or len(password) > 128
                or not check_password_hash(usuario["password_hash"], password)):
            error = "Correo o contraseña incorrectos."
        else:
            carrito = session.get("carrito")
            session.clear()
            session["user_id"] = usuario["id"]
            if carrito:
                session["carrito"] = carrito
            return redirect(url_for("auth.account"))
    return render_template("account/login.html", error=error, correo=correo)


@bp.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/account", methods=["GET", "POST"])
@login_required
def account():
    datos = {campo: g.usuario[campo] or ""
             for campo in ("nombre", "correo", "telefono", "direccion")}
    error = None
    if request.method == "POST":
        datos = {campo: request.form.get(campo, "").strip() for campo in datos}
        datos["correo"] = normalizar_correo(datos["correo"])
        error = validar_identidad(datos["nombre"], datos["correo"])
        if error is None and len(datos["telefono"]) > 30:
            error = "El teléfono no debe superar 30 caracteres."
        if error is None and len(datos["direccion"]) > 500:
            error = "La dirección no debe superar 500 caracteres."
        if error is None:
            conexion = get_db()
            try:
                conexion.execute(
                    "UPDATE usuarios SET nombre = ?, correo = ?, telefono = ?, direccion = ? "
                    "WHERE id = ?",
                    (datos["nombre"], datos["correo"], datos["telefono"] or None,
                     datos["direccion"] or None, g.usuario["id"]),
                )
                conexion.commit()
            except sqlite3.IntegrityError:
                conexion.rollback()
                error = "Ya existe una cuenta con ese correo electrónico."
            else:
                flash("Datos personales guardados correctamente.", "success")
                return redirect(url_for("auth.account"))
    pedidos = get_db().execute(
        "SELECT p.id, p.fecha, p.total, p.estado, "
        "GROUP_CONCAT(i.cantidad || ' × ' || i.nombre, ', ') AS productos "
        "FROM pedidos p LEFT JOIN pedido_items i ON i.pedido_id = p.id "
        "WHERE p.usuario_id = ? GROUP BY p.id ORDER BY p.id DESC LIMIT 10",
        (g.usuario["id"],),
    ).fetchall()
    return render_template("main/home.html", perfil=datos, error=error,
                           editando=bool(error), pedidos=pedidos)

@bp.get("/admin")
@admin_required
def admin():
   return redirect(url_for("admin.pedidos"))


@bp.post("/admin/pedidos/<int:pedido_id>/estado")
@admin_required
def cambiar_estado(pedido_id):
    estado = request.form.get("estado", "")
    if estado not in ESTADOS:
        abort(400, description="Estado no válido.")
    conexion = get_db()
    cur = conexion.execute(
        "UPDATE pedidos SET estado = ? WHERE id = ?", (estado, pedido_id)
    )
    conexion.commit()
    if cur.rowcount == 0:
        abort(404)
    flash(f"Pedido #{pedido_id} actualizado a «{estado}».", "success")
    return redirect(url_for("auth.admin", estado=request.form.get("filtro", "")))


@click.command("create-admin")
@with_appcontext
def create_admin_command():
    """Crea un administrador desde la terminal; no modifica cuentas existentes."""
    nombre = click.prompt("Nombre").strip()
    correo = normalizar_correo(click.prompt("Correo"))
    password = click.prompt("Contraseña", hide_input=True, confirmation_prompt=True)
    error = validar_datos(nombre, correo, password, password)
    if error:
        raise click.ClickException(error)
    conexion = get_db()
    try:
        conexion.execute(
            "INSERT INTO usuarios (nombre, correo, password_hash, rol) "
            "VALUES (?, ?, ?, 'admin')",
            (nombre, correo, generate_password_hash(password)),
        )
        conexion.commit()
    except sqlite3.IntegrityError:
        conexion.rollback()
        raise click.ClickException("Ya existe una cuenta con ese correo.") from None
    click.echo("Cuenta administrativa creada.")
    