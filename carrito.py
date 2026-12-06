from flask import (
    Blueprint, flash, g, redirect, render_template, request, session, url_for,
)

from auth import comprobar_csrf as _csrf, login_required
from db import get_db
import db

bp = Blueprint("carrito", __name__, url_prefix="/carrito")
MAX_POR_PRODUCTO = 20

bp.before_request(_csrf)


def _carrito():
    return session.get("carrito", {})


def _lineas():
    carrito = _carrito()
    if not carrito:
        return [], 0
    db = get_db()
    lineas, total = [], 0
    for pid, cant in carrito.items():
        p = db.execute("SELECT * FROM productos WHERE id = ?", (pid,)).fetchone()
        if p is None or not p["disponible"]:
            continue
        subtotal = p["precio"] * cant
        total += subtotal
        lineas.append({"producto": p, "cantidad": cant, "subtotal": subtotal})
    return lineas, total


@bp.app_context_processor
def datos_carrito():
    return {"carrito_cantidad": sum(_carrito().values())}


@bp.get("/")
def ver():
    lineas, total = _lineas()
    return render_template("shop/cart.html", lineas=lineas, total=total)


@bp.post("/agregar/<int:producto_id>")
def agregar(producto_id):
    producto = get_db().execute(
        "SELECT id, disponible FROM productos WHERE id = ?", (producto_id,)
    ).fetchone()
    if producto is None or not producto["disponible"]:
        flash("Producto no disponible.")
        return redirect(url_for("carrito.ver"))
    cantidad = request.form.get("cantidad", 1, type=int)
    carrito = dict(_carrito())
    clave = str(producto_id)
    carrito[clave] = min(MAX_POR_PRODUCTO, carrito.get(clave, 0) + max(1, cantidad))
    session["carrito"] = carrito
    flash("Producto agregado al carrito.")
    return redirect(url_for("carrito.ver"))


@bp.post("/actualizar/<int:producto_id>")
def actualizar(producto_id):
    cantidad = request.form.get("cantidad", 0, type=int)
    carrito = dict(_carrito())
    clave = str(producto_id)
    if clave in carrito:
        if cantidad <= 0:
            del carrito[clave]
        else:
            carrito[clave] = min(MAX_POR_PRODUCTO, cantidad)
        session["carrito"] = carrito
    return redirect(url_for("carrito.ver"))


@bp.post("/quitar/<int:producto_id>")
def quitar(producto_id):
    carrito = dict(_carrito())
    carrito.pop(str(producto_id), None)
    session["carrito"] = carrito
    flash("Producto eliminado del carrito.")
    return redirect(url_for("carrito.ver"))


@bp.get("/pago")
@login_required
def pago():
    lineas, total = _lineas()
    if not lineas:
        flash("Tu carrito está vacío.")
        return redirect(url_for("carrito.ver"))
    return render_template("checkout/checkout.html", lineas=lineas, total=total)

@bp.post("/confirmar")
@login_required
def confirmar():
    lineas, total = _lineas()
    direccion = request.form.get("direccion", "").strip()
    telefono = request.form.get("telefono", "").strip()
    tarjeta = "".join(request.form.get("tarjeta", "").split())
    if not direccion or not telefono or len(direccion) > 500 or len(telefono) > 30:
        flash("Completa una dirección y un teléfono válidos.")
        return redirect(url_for("carrito.pago"))
    if not (tarjeta.isdigit() and 13 <= len(tarjeta) <= 19):
        flash("Ingresa un número de tarjeta válido (simulado).")
        return redirect(url_for("carrito.pago"))
    db = get_db()
    cur = db.execute(
        "INSERT INTO pedidos (usuario_id, total) VALUES (?, ?)",
        (g.usuario["id"], total),
    )
    for l in lineas:
        p = l["producto"]
    cur = db.execute(
        "INSERT INTO pedidos (usuario_id, total, direccion, telefono) VALUES (?, ?, ?, ?)",
        (g.usuario["id"], total, direccion, telefono),
    )
    db.commit()
    session.pop("carrito", None)
    flash("Compra simulada finalizada. Revisa tu pedido en tu cuenta.")
    return redirect(url_for("auth.account"))