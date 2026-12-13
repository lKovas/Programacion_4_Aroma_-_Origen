import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from werkzeug.security import check_password_hash, generate_password_hash
from jinja2 import DictLoader

with patch.dict(os.environ, {"SECRET_KEY": secrets.token_hex(32)}):
    from app import app, FRAGMENTOS_PUBLICOS

from db import get_db, init_db


class AutenticacionTest(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.config_anterior = app.config.copy()
        app.config.update(TESTING=True, DATABASE=str(Path(self.temporal.name) / "prueba.sqlite"))
        self.cliente = app.test_client()
        with app.app_context():
            init_db()

    def tearDown(self):
        app.config.update(self.config_anterior)
        self.temporal.cleanup()

    def token(self, ruta):
        respuesta = self.cliente.get(ruta)
        self.assertEqual(respuesta.status_code, 200)
        return re.search(rb'name="csrf_token" value="([^"]+)"', respuesta.data)[1].decode()

    def registrar(self, **cambios):
        datos = dict(nombre="Nombre temporal", correo=" Persona@Ejemplo.test ",
                     password="ClaveTemporal123", confirmacion="ClaveTemporal123")
        datos.update(cambios)
        datos["csrf_token"] = self.token("/auth/register")
        return self.cliente.post("/auth/register", data=datos)

    def ingresar(self, correo="persona@ejemplo.test", password="ClaveTemporal123"):
        return self.cliente.post("/auth/login", data=dict(
            correo=correo, password=password, csrf_token=self.token("/auth/login")))

    def test_registro_hash_normalizacion_y_rol_forzado(self):
        respuesta = self.registrar(rol="admin")
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(respuesta.location.endswith("/auth/login"))
        self.assertIn("Cuenta creada", self.cliente.get(respuesta.location).text)
        with app.app_context():
            usuario = get_db().execute("SELECT * FROM usuarios").fetchone()
            self.assertEqual(usuario["correo"], "persona@ejemplo.test")
            self.assertEqual(usuario["rol"], "usuario")
            self.assertNotEqual(usuario["password_hash"], "ClaveTemporal123")
            self.assertTrue(check_password_hash(usuario["password_hash"], "ClaveTemporal123"))
            self.assertIsNone(usuario["telefono"])
            self.assertIsNone(usuario["direccion"])

    def test_correo_duplicado(self):
        self.registrar()
        respuesta = self.registrar(correo="PERSONA@EJEMPLO.TEST")
        self.assertIn("Ya existe", respuesta.text)
        with app.app_context():
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM usuarios").fetchone()[0], 1)

    def test_validaciones_servidor(self):
        for cambios in [dict(nombre=" "), dict(correo=""), dict(password=""),
                        dict(confirmacion=""), dict(correo="sin-arroba"),
                        dict(correo="a@-dominio.test"), dict(correo="a..b@ejemplo.test"),
                        dict(password="corta", confirmacion="corta"),
                        dict(password="x" * 129, confirmacion="x" * 129),
                        dict(confirmacion="NoCoincide123")]:
            with self.subTest(cambios=cambios):
                self.assertIn('role="alert"', self.registrar(**cambios).text)
        with app.app_context():
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM usuarios").fetchone()[0], 0)

    def test_login_sesion_y_logout(self):
        self.registrar()
        with self.cliente.session_transaction() as sesion:
            sesion["dato_anterior"] = "descartar"
            token_anterior = sesion["csrf_token"]
        respuesta = self.ingresar(correo=" PERSONA@EJEMPLO.TEST ")
        self.assertEqual(respuesta.status_code, 302)
        with self.cliente.session_transaction() as sesion:
            self.assertEqual(set(sesion), {"user_id"})
        for _ in range(2):
            cuenta = self.cliente.get("/auth/account")
            self.assertEqual(cuenta.status_code, 200)
            self.assertIn("persona@ejemplo.test", cuenta.text)
            self.assertEqual(cuenta.headers["Cache-Control"], "no-store")
        token = self.token("/auth/account")
        self.assertNotEqual(token, token_anterior)
        self.assertEqual(self.cliente.get("/auth/logout").status_code, 405)
        self.assertEqual(self.cliente.post("/auth/logout", data={"csrf_token": token}).status_code, 302)
        with self.cliente.session_transaction() as sesion:
            self.assertEqual(dict(sesion), {})
        self.assertEqual(self.cliente.get("/auth/account").status_code, 302)

    def test_credenciales_incorrectas_mensaje_generico(self):
        self.registrar()
        for correo, password in [("persona@ejemplo.test", "Incorrecta123"),
                                  ("desconocida@ejemplo.test", "Incorrecta123"),
                                  ("' OR 1=1 --", "Incorrecta123"),
                                  ("persona@ejemplo.test", "")]:
            respuesta = self.ingresar(correo, password)
            self.assertIn("Correo o contraseña incorrectos.", respuesta.text)
            with self.cliente.session_transaction() as sesion:
                self.assertNotIn("user_id", sesion)

    def test_csrf_obligatorio_en_todos_los_post(self):
        self.registrar()
        self.ingresar()
        for ruta in ["/auth/register", "/auth/login", "/auth/logout"]:
            for token in [None, "incorrecto", "á"]:
                datos = {} if token is None else {"csrf_token": token}
                self.assertEqual(self.cliente.post(ruta, data=datos).status_code, 400)
        otra_sesion = app.test_client()
        self.assertEqual(otra_sesion.post("/auth/login", data={
            "csrf_token": self.token("/auth/account")}).status_code, 400)
        self.assertEqual(self.cliente.get("/auth/account").status_code, 200)

    def test_rutas_privadas_y_sesion_obsoleta(self):
        for ruta in ["/auth/account", "/auth/admin"]:
            self.assertEqual(self.cliente.get(ruta).status_code, 302)
        with self.cliente.session_transaction() as sesion:
            sesion["user_id"] = 9999
        self.assertEqual(self.cliente.get("/auth/account").status_code, 302)
        with self.cliente.session_transaction() as sesion:
            self.assertNotIn("user_id", sesion)

    def test_usuario_no_es_administrador_y_rol_se_consulta_en_sqlite(self):
        self.registrar(rol="admin")
        self.ingresar()
        self.assertEqual(self.cliente.get("/auth/admin").status_code, 403)
        with app.app_context():
            get_db().execute("UPDATE usuarios SET rol = 'admin'")
            get_db().commit()
        self.assertEqual(self.cliente.get("/auth/admin").status_code, 200)
        with app.app_context():
            get_db().execute("UPDATE usuarios SET rol = 'usuario'")
            get_db().commit()
        self.assertEqual(self.cliente.get("/auth/admin").status_code, 403)

    def test_creacion_administrativa_controlada(self):
        runner = app.test_cli_runner()
        resultado = runner.invoke(args=["create-admin"], input=
                                  "Admin temporal\nAdmin@Ejemplo.test\nClaveAdmin123\nClaveAdmin123\n")
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        self.assertNotIn("ClaveAdmin123", resultado.output)
        with app.app_context():
            usuario = get_db().execute("SELECT * FROM usuarios").fetchone()
            self.assertEqual(usuario["rol"], "admin")
            self.assertTrue(check_password_hash(usuario["password_hash"], "ClaveAdmin123"))
        self.assertEqual(self.ingresar("admin@ejemplo.test", "ClaveAdmin123").status_code, 302)
        self.assertEqual(self.cliente.get("/auth/admin").status_code, 200)
        duplicado = runner.invoke(args=["create-admin"], input=
                                  "Otro\nADMIN@EJEMPLO.TEST\nClaveAdmin123\nClaveAdmin123\n")
        self.assertNotEqual(duplicado.exit_code, 0)
        invalido = runner.invoke(args=["create-admin"], input="Otro\notro@ejemplo.test\ncorta\ncorta\n")
        self.assertNotEqual(invalido.exit_code, 0)

    def test_migracion_base_anterior_sin_perdida(self):
        antigua = Path(self.temporal.name) / "anterior.sqlite"
        hash_anterior = generate_password_hash("ClaveAnterior123")
        with closing(sqlite3.connect(antigua)) as conexion:
            conexion.execute("CREATE TABLE usuarios (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, "
                             "correo TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL, "
                             "telefono TEXT, direccion TEXT)")
            conexion.execute("INSERT INTO usuarios VALUES (?, ?, ?, ?, ?, ?)",
                             (25, "Anterior", "anterior@ejemplo.test", hash_anterior, "88881234", "Heredia"))
            conexion.commit()
        app.config["DATABASE"] = str(antigua)
        for _ in range(2):
            resultado = app.test_cli_runner().invoke(args=["init-db"])
            self.assertEqual(resultado.exit_code, 0, repr(resultado.exception))
        with app.app_context():
            conexion = get_db()
            usuario = conexion.execute("SELECT * FROM usuarios").fetchone()
            self.assertEqual(tuple(usuario), (25, "Anterior", "anterior@ejemplo.test", hash_anterior,
                                             "88881234", "Heredia", "usuario"))
            self.assertEqual(conexion.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0], 1)
            with self.assertRaises(sqlite3.IntegrityError):
                conexion.execute("UPDATE usuarios SET rol = 'otro'")
        self.assertEqual(self.ingresar("anterior@ejemplo.test", "ClaveAnterior123").status_code, 302)

    def test_roles_validos_y_predeterminado(self):
        with app.app_context():
            conexion = get_db()
            conexion.execute("INSERT INTO usuarios (nombre, correo, password_hash) VALUES (?, ?, ?)",
                             ("Temporal", "rol@ejemplo.test", generate_password_hash("Temporal123")))
            self.assertEqual(conexion.execute("SELECT rol FROM usuarios").fetchone()[0], "usuario")
            for rol in ["otro", "ADMIN", None]:
                with self.assertRaises(sqlite3.IntegrityError):
                    conexion.execute("UPDATE usuarios SET rol = ?", (rol,))
            conexion.execute("UPDATE usuarios SET rol = 'admin'")
            conexion.commit()

    def test_conexion_reutilizada_cerrada_y_claves_foraneas(self):
        with app.app_context():
            conexion = get_db()
            self.assertIs(conexion, get_db())
            self.assertEqual(conexion.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        with self.assertRaises(sqlite3.ProgrammingError):
            conexion.execute("SELECT 1")

    def test_cookies_y_escape_html(self):
        respuesta = self.cliente.get("/auth/register")
        cookie = respuesta.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertNotIn("; Secure", cookie)
        self.registrar(nombre="<script>alert(1)</script>")
        self.ingresar()
        html = self.cliente.get("/auth/account").text
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_rutas_publicas_y_archivos_no_expuestos(self):
        for ruta in ["/", "/index.html"] + ["/views/" + f for f in FRAGMENTOS_PUBLICOS]:
            self.assertEqual(self.cliente.get(ruta).status_code, 200, ruta)
        for archivo in Path(app.static_folder).rglob("*"):
            if archivo.is_file():
                ruta = "/assets/" + archivo.relative_to(app.static_folder).as_posix()
                with self.cliente.get(ruta) as respuesta:
                    self.assertEqual(respuesta.status_code, 200, ruta)
        for ruta in ["/app.py", "/auth.py", "/db.py", "/.env", "/schema.sql",
                     "/instance/aroma_origen.sqlite", "/assets/../db.py",
                     "/views/account/perfil.html", "/views/account/cuenta_provisional.html",
                     "/views/admin/orders.html", "/views/account/auth_base.html"]:
            self.assertEqual(self.cliente.get(ruta).status_code, 404, ruta)

    def test_secret_key_obligatoria(self):
        entorno = os.environ.copy()
        entorno.pop("SECRET_KEY", None)
        resultado = subprocess.run([sys.executable, "-B", "-c", "import app"],
                                  env=entorno, capture_output=True, text=True, cwd=app.root_path)
        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn("Configura la variable de entorno SECRET_KEY", resultado.stderr)

    def actualizar_perfil(self, **cambios):
        datos = dict(nombre="Nombre actualizado", correo=" NUEVO@Ejemplo.test ",
                     telefono="+506 8888 1234", direccion="Heredia, Costa Rica")
        datos.update(cambios)
        datos["csrf_token"] = self.token("/auth/account")
        return self.cliente.post("/auth/account", data=datos)

    def test_navbar_dirige_a_cuenta_protegida(self):
        navbar = self.cliente.get("/views/main/navbar/navbar.html").text
        self.assertIn('href="/auth/account" class="ao-navbar-icon"', navbar)
        self.assertNotIn('data-vista="perfil"', navbar)
        respuesta = self.cliente.get("/auth/account")
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(respuesta.location.endswith("/auth/login"))
        self.registrar()
        self.ingresar()
        self.assertEqual(self.cliente.get("/auth/account").status_code, 200)
        self.assertEqual(self.cliente.get("/views/account/perfil.html").status_code, 404)

    def test_navbar_recarga_la_plantilla_en_un_proceso_existente(self):
        ruta = "main/navbar/navbar.html"
        actual = (Path(app.root_path) / "views" / ruta).read_text(encoding="utf-8")
        anterior = '<button type="button" aria-label="Mi cuenta" data-vista="perfil"></button>'
        cargador = DictLoader({ruta: anterior})
        app.jinja_env.cache.clear()
        try:
            with patch.object(app.jinja_env, "loader", cargador):
                primera = self.cliente.get("/views/" + ruta).text
                self.assertIn('data-vista="perfil"', primera)
                cargador.mapping[ruta] = actual
                segunda = self.cliente.get("/views/" + ruta).text
                self.assertIn('href="/auth/account" class="ao-navbar-icon"', segunda)
                self.assertNotIn('data-vista="perfil"', segunda)
        finally:
            app.jinja_env.cache.clear()

    @unittest.skipUnless(shutil.which("node"), "Node no está disponible para simular los eventos JavaScript")
    def test_click_mi_cuenta_no_se_cancela_por_javascript(self):
        archivo = Path(app.root_path) / "tests" / "test_navbar_events.js"
        resultado = subprocess.run([shutil.which("node"), str(archivo)],
                                  capture_output=True, text=True, cwd=app.root_path)
        self.assertEqual(resultado.returncode, 0, resultado.stdout + resultado.stderr)

    def test_perfil_original_datos_reales_y_sin_pedidos_ficticios(self):
        self.registrar(nombre="Persona real de prueba")
        self.ingresar()
        html = self.cliente.get("/auth/account").text
        for contenido in ['class="ao-perfil"', 'value="Persona real de prueba"',
                          'value="persona@ejemplo.test"', 'id="perfilEditar"',
                          'id="perfilCancelar"', "Cerrar sesión", "no hay pedidos disponibles"]:
            self.assertIn(contenido, html)
        for contenido in ["María Jiménez", "#1045", "#1052", "#1058", "Área administrativa"]:
            self.assertNotIn(contenido, html)

    def test_actualizacion_persiste_al_recargar_y_volver_a_ingresar(self):
        self.registrar()
        self.ingresar()
        respuesta = self.actualizar_perfil()
        self.assertEqual(respuesta.status_code, 302)
        with app.app_context():
            usuario = get_db().execute("SELECT * FROM usuarios").fetchone()
            self.assertEqual((usuario["nombre"], usuario["correo"], usuario["telefono"], usuario["direccion"]),
                             ("Nombre actualizado", "nuevo@ejemplo.test", "+506 8888 1234", "Heredia, Costa Rica"))
        for _ in range(2):
            html = self.cliente.get("/auth/account").text
            self.assertIn('value="Nombre actualizado"', html)
            self.assertIn('value="+506 8888 1234"', html)
        token = self.token("/auth/account")
        self.cliente.post("/auth/logout", data={"csrf_token": token})
        self.assertEqual(self.ingresar("nuevo@ejemplo.test").status_code, 302)
        self.assertIn('value="Heredia, Costa Rica"', self.cliente.get("/auth/account").text)

    def test_perfil_rechaza_correo_duplicado_sin_cambios_parciales(self):
        self.registrar()
        self.registrar(nombre="Otra persona", correo="otra@ejemplo.test")
        self.ingresar()
        respuesta = self.actualizar_perfil(correo=" OTRA@EJEMPLO.TEST ")
        self.assertIn("Ya existe una cuenta", respuesta.text)
        self.assertIn('value="Nombre actualizado"', respuesta.text)
        with app.app_context():
            usuario = get_db().execute("SELECT * FROM usuarios WHERE correo = ?", ("persona@ejemplo.test",)).fetchone()
            self.assertEqual(usuario["nombre"], "Nombre temporal")
            self.assertIsNone(usuario["telefono"])

    def test_perfil_ignora_ids_rol_y_password_hash_del_navegador(self):
        self.registrar()
        self.registrar(nombre="Otra persona", correo="otra@ejemplo.test")
        self.ingresar()
        with app.app_context():
            usuarios = get_db().execute("SELECT * FROM usuarios ORDER BY id").fetchall()
            hash_original = usuarios[0]["password_hash"]
            otra_cuenta = tuple(usuarios[1])
            otro_id = usuarios[1]["id"]
        self.actualizar_perfil(id=otro_id, user_id=otro_id, rol="admin", password_hash="alterado")
        with app.app_context():
            usuarios = get_db().execute("SELECT * FROM usuarios ORDER BY id").fetchall()
            self.assertEqual(usuarios[0]["nombre"], "Nombre actualizado")
            self.assertEqual(usuarios[0]["rol"], "usuario")
            self.assertEqual(usuarios[0]["password_hash"], hash_original)
            self.assertEqual(tuple(usuarios[1]), otra_cuenta)
        html = self.cliente.get('/auth/account?id=' + str(otro_id)).text
        self.assertIn('value="nuevo@ejemplo.test"', html)
        self.assertNotIn('value="otra@ejemplo.test"', html)

    def test_perfil_valida_campos_y_permite_opcionales_vacios(self):
        self.registrar()
        self.ingresar()
        for cambios in [dict(nombre=" "), dict(correo="invalido"), dict(nombre="x" * 151),
                        dict(telefono="x" * 31), dict(direccion="x" * 501)]:
            with self.subTest(cambios=cambios):
                self.assertIn('role="alert"', self.actualizar_perfil(**cambios).text)
        self.assertEqual(self.actualizar_perfil(telefono="", direccion="").status_code, 302)
        with app.app_context():
            usuario = get_db().execute("SELECT telefono, direccion FROM usuarios").fetchone()
            self.assertEqual(tuple(usuario), (None, None))

    def test_perfil_post_exige_csrf_y_sesion(self):
        self.registrar()
        token = self.token("/auth/login")
        respuesta = self.cliente.post("/auth/account", data={"csrf_token": token, "nombre": "Intruso"})
        self.assertEqual(respuesta.status_code, 302)
        self.ingresar()
        for token in [None, "incorrecto"]:
            datos = {} if token is None else {"csrf_token": token}
            self.assertEqual(self.cliente.post("/auth/account", data=datos).status_code, 400)
        with app.app_context():
            self.assertEqual(get_db().execute("SELECT nombre FROM usuarios").fetchone()[0], "Nombre temporal")

    def test_perfil_enlace_admin_solo_para_admin_y_sin_hash(self):
        self.registrar()
        self.ingresar()
        self.assertNotIn("Área administrativa", self.cliente.get("/auth/account").text)
        with app.app_context():
            conexion = get_db()
            conexion.execute("UPDATE usuarios SET rol = 'admin'")
            conexion.commit()
            hash_guardado = conexion.execute("SELECT password_hash FROM usuarios").fetchone()[0]
        html = self.cliente.get("/auth/account").text
        self.assertIn('href="/auth/admin"', html)
        self.assertNotIn(hash_guardado, html)
        self.assertEqual(self.cliente.get("/auth/admin").status_code, 200)


if __name__ == "__main__":
    unittest.main()
