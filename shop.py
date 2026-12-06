import unicodedata

import click
from flask import Blueprint, abort, render_template, request
from flask.cli import with_appcontext

from db import get_db

bp = Blueprint("shop", __name__)

CATEGORIAS = {"cafe": "Café", "te": "Té", "accesorios": "Accesorios"}

SEED = [
    ("Café de especialidad", "cafe", 4500, "cafe-especialidad.png", "Café costarricense de sabor equilibrado y aroma intenso.", "Costa Rica", "Bolsa de 250 g"),
    ("Café Tarrazú", "cafe", 6500, "cafe-tarrazu.png", "Café de Tarrazú con notas suaves y excelente aroma.", "Tarrazú, Costa Rica", "Bolsa de 340 g"),
    ("Café de altura", "cafe", 5800, "cafe-altura.png", "Café cultivado en zonas altas de Costa Rica.", "Zona de Los Santos, Costa Rica", "Bolsa de 250 g"),
    ("Café orgánico", "cafe", 7200, "cafe-organico.png", "Café de cultivo orgánico con sabor natural.", "Costa Rica", "Bolsa de 340 g"),
    ("Té verde Sencha", "te", 3200, "te-verde.png", "Té verde de sabor fresco y delicado.", "Japón", "Bolsa de 50 g"),
    ("Té negro Assam", "te", 3800, "te-negro.png", "Té negro de sabor intenso y aroma característico.", "India", "Lata de 100 g"),
    ("Té de manzanilla", "te", 3500, "te-manzanilla.png", "Infusión de manzanilla con aroma floral.", "Costa Rica", "Caja de 20 sobres"),
    ("Té de frutos rojos", "te", 4200, "te-frutos-rojos.png", "Infusión de frutos rojos con sabor afrutado.", "Costa Rica", "Bolsa de 80 g"),
    ("Taza de cerámica", "accesorios", 5000, "taza-ceramica.png", "Taza artesanal ideal para disfrutar café o té.", "Costa Rica", "Unidad de 350 ml"),
    ("Prensa francesa", "accesorios", 12500, "prensa-francesa.png", "Prensa francesa para preparar café de forma tradicional.", "Importado", "Unidad de 600 ml"),
    ("Infusor de acero", "accesorios", 4000, "infusor-acero.png", "Infusor reutilizable de acero inoxidable para té.", "Importado", "Unidad"),
    ("Molino manual", "accesorios", 8900, "molino-manual.png", "Molino manual para preparar café recién molido.", "Importado", "Unidad"),
]


def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").strip()


@bp.app_template_filter("colones")
def colones(valor):
    return f"₡{valor:,.0f}".replace(",", ".")


def _destacados():
    return get_db().execute(
        "SELECT * FROM productos WHERE disponible = 1 ORDER BY id LIMIT 8"
    ).fetchall()


@bp.app_context_processor
def datos_destacados():
    return {"productos_destacados": _destacados}

@bp.get("/catalogo")
def catalogo():
    q = request.args.get("q", "").strip()
    categoria = request.args.get("categoria", "todos")
    if categoria not in CATEGORIAS:
        categoria = "todos"

    sql = "SELECT * FROM productos"
    params = []
    if categoria != "todos":
        sql += " WHERE categoria = ?"
        params.append(categoria)
    filas = get_db().execute(sql + " ORDER BY id", params).fetchall()

    if q:
        buscado = normalizar(q)
        filas = [f for f in filas if buscado in normalizar(f["nombre"])]

    return render_template("shop/catalog.html", productos=filas, q=q,
                           categoria=categoria, categorias=CATEGORIAS)


@bp.get("/producto/<int:producto_id>")
def detalle(producto_id):
    producto = get_db().execute(
        "SELECT * FROM productos WHERE id = ?", (producto_id,)
    ).fetchone()
    if producto is None:
        abort(404)
    return render_template("shop/product_detail.html", producto=producto,
                           categorias=CATEGORIAS)


@click.command("seed-productos")
@with_appcontext
def seed_command():
    """Carga los productos de ejemplo si la tabla está vacía."""
    conexion = get_db()
    if conexion.execute("SELECT COUNT(*) FROM productos").fetchone()[0]:
        click.echo("La tabla productos ya tiene datos.")
        return
    conexion.executemany(
        "INSERT INTO productos (nombre, categoria, precio, imagen, descripcion, origen, presentacion) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", SEED)
    conexion.commit()
    click.echo(f"{len(SEED)} productos cargados.")