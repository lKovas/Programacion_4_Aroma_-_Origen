from flask import (
    Blueprint, abort, flash, redirect, render_template, request, url_for,
)

from auth import admin_required, comprobar_csrf
from db import get_db
from shop import CATEGORIAS

bp = Blueprint("admin", __name__, url_prefix="/admin")
bp.before_request(comprobar_csrf)

ESTADOS = ("Pendiente", "En preparación", "Enviado", "Entregado", "Cancelado")


@bp.get("/")
@admin_required
def inicio():
    return redirect(url_for("admin.pedidos"))


# ---------- Pedidos ----------
@bp.get("/pedidos")
@admin_required
def pedidos():
    filtro = request.args.get("estado", "")
    sql = (
        "SELECT p.id, p.fecha, p.total, p.estado, p.direccion, p.telefono, "
        "u.nombre, u.correo, "
        "GROUP_CONCAT(i.cantidad || ' × ' || i.nombre, ', ') AS productos "
        "FROM pedidos p JOIN usuarios u ON u.id = p.usuario_id "
        "LEFT JOIN pedido_items i ON i.pedido_id = p.id "
    )
    params = ()
    if filtro in ESTADOS:
        sql += "WHERE p.estado = ? "
        params = (filtro,)
    sql += "GROUP BY p.id ORDER BY p.id DESC"
    filas = get_db().execute(sql, params).fetchall()
    return render_template("admin/orders.html", pedidos=filas,
                           estados=ESTADOS, filtro=filtro)


@bp.post("/pedidos/<int:pedido_id>/estado")
@admin_required
def cambiar_estado(pedido_id):
    estado = request.form.get("estado", "")
    if estado not in ESTADOS:
        abort(400, description="Estado no válido.")
    db = get_db()
    cur = db.execute("UPDATE pedidos SET estado = ? WHERE id = ?",
                     (estado, pedido_id))
    db.commit()
    if cur.rowcount == 0:
        abort(404)
    flash(f"Pedido #{pedido_id} actualizado a «{estado}».", "success")
    return redirect(url_for("admin.pedidos", estado=request.form.get("filtro", "")))


# ---------- Clientes ----------
@bp.get("/clientes")
@admin_required
def clientes():
    filas = get_db().execute(
        "SELECT u.id, u.nombre, u.correo, u.telefono, u.direccion, u.rol, "
        "COUNT(p.id) AS pedidos, COALESCE(SUM(p.total), 0) AS gastado "
        "FROM usuarios u LEFT JOIN pedidos p "
        "ON p.usuario_id = u.id AND p.estado != 'Cancelado' "
        "GROUP BY u.id ORDER BY u.id DESC"
    ).fetchall()
    return render_template("admin/customers.html", clientes=filas)


# ---------- Productos ----------
def _leer_producto(f):
    d = {
        "nombre": f.get("nombre", "").strip(),
        "categoria": f.get("categoria", ""),
        "precio": f.get("precio", "").strip(),
        "imagen": f.get("imagen", "").strip(),
        "descripcion": f.get("descripcion", "").strip(),
        "origen": f.get("origen", "").strip(),
        "presentacion": f.get("presentacion", "").strip(),
        "disponible": 1 if f.get("disponible") else 0,
    }
    error = None
    if not d["nombre"] or len(d["nombre"]) > 150:
        error = "El nombre es obligatorio (máximo 150 caracteres)."
    elif d["categoria"] not in CATEGORIAS:
        error = "Elige una categoría válida."
    elif not d["precio"].isdigit() or int(d["precio"]) > 10_000_000:
        error = "El precio debe ser un número entero válido."
    elif (not d["imagen"] or any(c in d["imagen"] for c in "/\\")
          or ".." in d["imagen"]):
        error = "Indica solo el nombre del archivo de imagen (ej. cafe.png)."
    elif (len(d["descripcion"]) > 1000 or len(d["origen"]) > 150
          or len(d["presentacion"]) > 150):
        error = "Algún texto supera el largo permitido."
    return d, error


def _guardar(producto_id=None):
    db = get_db()
    actual = None
    if producto_id is not None:
        actual = db.execute("SELECT * FROM productos WHERE id = ?",
                            (producto_id,)).fetchone()
        if actual is None:
            abort(404)
    datos, error = (dict(actual) if actual else {"disponible": 1}), None
    if request.method == "POST":
        datos, error = _leer_producto(request.form)
        if error is None:
            valores = (datos["nombre"], datos["categoria"], int(datos["precio"]),
                       datos["imagen"], datos["descripcion"] or None,
                       datos["origen"] or None, datos["presentacion"] or None,
                       datos["disponible"])
            if actual is None:
                db.execute(
                    "INSERT INTO productos (nombre, categoria, precio, imagen, "
                    "descripcion, origen, presentacion, disponible) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", valores)
                flash("Producto creado.", "success")
            else:
                db.execute(
                    "UPDATE productos SET nombre=?, categoria=?, precio=?, imagen=?, "
                    "descripcion=?, origen=?, presentacion=?, disponible=? "
                    "WHERE id=?", valores + (producto_id,))
                flash("Producto actualizado.", "success")
            db.commit()
            return redirect(url_for("admin.productos"))
    return render_template("admin/product_form.html", p=datos, error=error,
                           categorias=CATEGORIAS, editando=actual is not None)


@bp.get("/productos")
@admin_required
def productos():
    filas = get_db().execute("SELECT * FROM productos ORDER BY id DESC").fetchall()
    return render_template("admin/products.html", productos=filas,
                           categorias=CATEGORIAS)


@bp.route("/productos/nuevo", methods=["GET", "POST"])
@admin_required
def producto_nuevo():
    return _guardar()


@bp.route("/productos/<int:producto_id>/editar", methods=["GET", "POST"])
@admin_required
def producto_editar(producto_id):
    return _guardar(producto_id)


@bp.post("/productos/<int:producto_id>/disponible")
@admin_required
def producto_disponible(producto_id):
    db = get_db()
    db.execute("UPDATE productos SET disponible = 1 - disponible WHERE id = ?",
               (producto_id,))
    db.commit()
    return redirect(url_for("admin.productos"))


@bp.post("/productos/<int:producto_id>/eliminar")
@admin_required
def producto_eliminar(producto_id):
    db = get_db()
    db.execute("DELETE FROM productos WHERE id = ?", (producto_id,))
    db.commit()
    flash("Producto eliminado.", "success")
    return redirect(url_for("admin.productos"))

    # ---------- Mensajes de contacto ----------
@bp.get("/contacto")
@admin_required
def contacto():
    filas = get_db().execute(
        "SELECT * FROM mensajes_contacto ORDER BY id DESC"
    ).fetchall()

    return render_template(
        "admin/contact.html",
        mensajes=filas
    )

@bp.post("/contacto/<int:mensaje_id>/eliminar")
@admin_required
def mensaje_eliminar(mensaje_id):
    db = get_db()
    db.execute(
        "DELETE FROM mensajes_contacto WHERE id = ?",
        (mensaje_id,)
    )
    db.commit()
    flash("Mensaje eliminado correctamente.", "success")
    return redirect(url_for("admin.contacto"))