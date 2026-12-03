import sqlite3
from pathlib import Path

import click
from flask import current_app, g
from flask.cli import with_appcontext


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


def close_db(error=None):
    conexion = g.pop("db", None)
    if conexion is not None:
        conexion.close()


def init_db():
    esquema = Path(__file__).with_name("schema.sql")
    conexion = get_db()
    conexion.executescript(esquema.read_text(encoding="utf-8"))
    columnas = conexion.execute("PRAGMA table_info(usuarios)").fetchall()
    if "rol" not in [columna["name"] for columna in columnas]:
        conexion.execute(
            "ALTER TABLE usuarios ADD COLUMN rol TEXT NOT NULL "
            "DEFAULT 'usuario' CHECK (rol IN ('usuario', 'admin'))"
        )
    conexion.commit()


@click.command("init-db")
@with_appcontext
def init_db_command():
    """Crea las tablas que no existen, sin borrar los datos actuales."""
    init_db()
    click.echo("Base de datos inicializada.")


def init_app(app):
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    app.config.setdefault(
        "DATABASE", str(Path(app.instance_path) / "aroma_origen.sqlite")
    )
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
