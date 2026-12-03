# Programacion_4_Aroma_-_Origen

## Ejecución local: Flask y SQLite

Ejecutar desde la raíz del repositorio, en la terminal PowerShell de VS Code:

```powershell
& 'C:/Users/SUPPORT/AppData/Local/Programs/Python/Python314/python.exe' -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:SECRET_KEY = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe app.py
```

Abrir http://127.0.0.1:5000/. Detener el servidor con Ctrl+C.
No es necesario activar el entorno virtual ni cambiar la política de PowerShell.
Si `.venv` ya existe y tiene las dependencias, omitir los dos primeros comandos.
Para crear un administrador, con `SECRET_KEY` configurada en la misma terminal:

```powershell
.\.venv\Scripts\python.exe -m flask --app app create-admin
```

`create-admin` es opcional: ejecutarlo únicamente para crear una cuenta
administrativa real. Solicita nombre, correo y contraseña con confirmación;
la contraseña no se muestra. No hay credenciales predeterminadas ni creación
automática de administradores. No convierte cuentas existentes en administradores.

`SECRET_KEY` se configura en el entorno de esta terminal y no se guarda en el
repositorio. Repetir su configuración al abrir otra terminal. El comando genera
una clave nueva; cambiarla invalidará las sesiones anteriores. Ahora es obligatoria:
si falta o está vacía, Flask no inicia. Para conservar sesiones entre reinicios,
mantener la misma clave mediante un gestor de secretos o configuración externa.
No se cargan archivos `.env` automáticamente.

La inicialización genera `instance/aroma_origen.sqlite` con la tabla `usuarios`.
Puede repetirse sin eliminar registros existentes. Si la tabla anterior no tiene
`rol`, `db.py` añade la columna mediante `ALTER TABLE`, asignando `usuario` a los
registros existentes. Esta actualización cubre únicamente la incorporación de
`rol`; no es un sistema general de migraciones. La carpeta `instance` está excluida
de Git y no se sirve al navegador. No se generan usuarios ficticios permanentes.

## Tabla usuarios

| Campo | Definición |
|---|---|
| id | INTEGER PRIMARY KEY |
| nombre | TEXT NOT NULL |
| correo | TEXT NOT NULL UNIQUE COLLATE NOCASE |
| password_hash | TEXT NOT NULL |
| telefono | TEXT opcional |
| direccion | TEXT opcional |
| rol | TEXT NOT NULL DEFAULT 'usuario', CHECK (rol IN ('usuario', 'admin')) |

No hay otras tablas. El perfil permite consultar y actualizar nombre, correo,
teléfono y dirección del usuario autenticado.

## Autenticación y rutas

| Método | URL | Acceso y función |
|---|---|---|
| GET / POST | /auth/register | Registro público, siempre con rol usuario |
| GET / POST | /auth/login | Inicio de sesión |
| POST | /auth/logout | Cierre de sesión, con CSRF |
| GET / POST | /auth/account | Perfil original: consulta y actualización, requiere sesión |
| GET | /auth/admin | Comprobación provisional, requiere rol admin |

Con el servidor activo, abrir:

- http://127.0.0.1:5000/auth/register
- http://127.0.0.1:5000/auth/login
- http://127.0.0.1:5000/auth/account
- http://127.0.0.1:5000/auth/admin

El icono original Mi cuenta del Navbar enlaza a `/auth/account`. Flask dirige al
login cuando falta una sesión; después de autenticar muestra el perfil original.
El formulario permite editar, guardar y cancelar. Cancelar recarga los datos
persistidos, incluso después de un error de validación. Guardar usa POST y
redirige al perfil para evitar reenvíos al recargar.

Nombre y correo son obligatorios y mantienen las validaciones del registro.
Teléfono (máximo 30 caracteres) y dirección (máximo 500) son opcionales; los
valores vacíos se guardan como NULL. El teléfono no impone un formato nacional
específico. El correo se normaliza y debe ser único entre las demás cuentas.
Los cambios persisten al recargar y al cerrar e iniciar sesión, utilizando el
correo actualizado. No se permite cambiar contraseña ni rol desde el perfil.

La actualización obtiene el identificador exclusivamente de la sesión e ignora
IDs, roles y hashes enviados desde el navegador. Incluye CSRF y usa consultas
parametrizadas. La sección de pedidos conserva su estructura visual y muestra
un estado vacío, sin presentar las compras ficticias anteriores como reales.

El perfil incluye logout mediante POST y un enlace al área administrativa solo
para administradores. La ruta administrativa continúa verificando el rol desde
Flask y devuelve 403 a usuarios normales. No hay panel administrativo completo.
Login y registro ahora incorporan el logo original con los estilos existentes.

El correo se recorta y convierte a minúsculas; se validan formatos habituales
con caracteres ASCII, sin verificar la existencia del buzón. Las contraseñas
deben tener entre 8 y 128 caracteres y coincidir con su confirmación.

## Organización e incorporación posterior de módulos

`app.py` conserva la aplicación principal, configura `views` para plantillas y
`assets` para recursos públicos, integra `db.init_app(app)` y registra el Blueprint
de `auth.py`. La portada se renderiza desde `index.html` en la raíz. Se conservan
`/`, `/index.html`, `/assets/...` y los seis fragmentos de `FRAGMENTOS_PUBLICOS`,
además de las rutas `/auth/...` anteriores. No se publica la raíz del repositorio
ni se permite descargar directamente las plantillas de cuenta o administración.

La navegación por `fetch()` conserva las URLs actuales. Los fragmentos de
catálogo y carrito únicamente se sirven; sus datos y lógica siguen en JavaScript.
`/views/account/perfil.html` sigue devolviendo 404: nunca se publica directamente.
`auth.account` renderiza el `index.html` original incluyendo el perfil protegido
y sus datos. Una base URL mantiene los recursos y enlaces relativos apuntando a
la raíz. `scripts.js` reconoce el perfil ya renderizado y carga solo Navbar y
footer, evitando sustituirlo por Inicio. La navegación restante por `fetch()` se
conserva. `perfil.js` mantiene la edición y navegación interna; el formulario
ahora se envía a Flask en lugar de simular el guardado.

Se reutilizan `styles.css` y `perfil.css` sin modificarlos. `app.py`, `db.py`, el
esquema, el catálogo, el carrito y el formulario de contacto no cambiaron en esta
etapa. `cuenta_provisional.html` se conserva como archivo anterior, sin ruta pública
ni uso en el flujo actual; la vista administrativa provisional sigue activa.

Los módulos posteriores pueden registrarse como blueprints en esta misma
aplicación, después de su configuración. Deben reutilizar `db.get_db()` dentro
del contexto de Flask. No se debe crear otra aplicación ni publicar `views`
como carpeta estática para habilitar vistas privadas.

Para futuras rutas protegidas, importar `login_required` o `admin_required` de
`auth.py` y colocar el decorador debajo del decorador de ruta. Ambos reciben al
usuario actual en `g.usuario`, consultado desde SQLite en cada solicitud; los
permisos no dependen de datos de rol enviados por el navegador.

## Seguridad implementada y despliegue posterior

- Hashes con `generate_password_hash()` y verificación con `check_password_hash()`.
- Consultas parametrizadas; el registro público fuerza el rol `usuario` en SQL.
- Validación del servidor y mensaje genérico para credenciales incorrectas.
- Limpieza de la sesión al ingresar y salir. El único dato de identidad guardado
  es `user_id`; el rol se consulta en SQLite. El token CSRF y los mensajes flash
  son datos auxiliares de sesión; nunca se almacenan contraseñas o hashes allí.
- Token CSRF aleatorio ligado a la sesión, comparación segura y rechazo con 400
  de los POST del Blueprint sin token válido. El token cambia al iniciar sesión.
  Los formularios de futuros módulos deberán incorporar su propia comprobación
  o reutilizar este mecanismo explícitamente; no se protegen automáticamente.
- Cookies `HttpOnly` y `SameSite=Lax`. `Secure=False` permite HTTP local.
- Las respuestas de autenticación usan `Cache-Control: no-store`.
- Los permisos administrativos se comprueban en Flask mediante `admin_required`.

Antes de desplegar: exigir HTTPS y configurar `SESSION_COOKIE_SECURE=True`,
mantener una clave estable y privada, desactivar debug, usar un servidor WSGI
de producción, definir duración de sesión, límites de intentos de login y
cabeceras de seguridad adecuadas (incluido HSTS una vez disponible HTTPS).
No se han añadido dependencias para estas funciones futuras. La sesión firmada
de Flask no incluye revocación central de cookies copiadas; logout borra la
sesión del navegador actual. SQLite y sus copias deben permanecer fuera del
directorio público, con permisos de acceso adecuados.

Referencia: [seguridad de Flask](https://flask.palletsprojects.com/en/stable/web-security/)
y [autenticación con Blueprint](https://flask.palletsprojects.com/en/stable/tutorial/views/).

## Pruebas

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Las 25 pruebas de `tests/test_auth.py` usan bases temporales y no modifican la
base local. Cubren migración con conservación de los seis campos originales,
roles, reinicialización, validaciones, hash, correos duplicados, login, sesiones,
logout POST, CSRF, creación de administradores, permisos, intento de elevar rol,
cookies, escape HTML, conexiones SQLite, SECRET_KEY obligatoria y rutas públicas
y privadas. La suite genera su clave en memoria, sin guardarla en archivos.
Las dos regresiones del Navbar verifican la recarga de plantillas en el mismo
proceso y los eventos reales de JavaScript sobre el enlace y sus elementos SVG.
La segunda ejecuta `tests/test_navbar_events.js` con Node si está disponible;
no instala paquetes y se omite si no encuentra Node. Es una simulación de DOM,
no sustituye una comprobación en un navegador real.
Las pruebas adicionales verifican Navbar, datos reales del perfil original,
persistencia tras recargar y volver a ingresar, correos duplicados sin cambios
parciales, rechazo de modificaciones de otras cuentas o roles, CSRF del perfil,
campos opcionales, enlaces administrativos e historial vacío.
Verificadas con Python 3.14.5, Flask 3.1.3 y SQLite 3.50.4.
También se verificó el arranque con `python app.py`, las respuestas HTTP reales
de login y registro y la actualización repetida de la base local sin pérdida de
datos ni creación de cuentas en etapas anteriores. En la cuarta etapa el acceso
al navegador de pruebas no estuvo disponible: falta comprobar visualmente el
perfil y los controles editar/guardar/cancelar en el navegador local.
Sí se verificó por HTTP real el flujo login → perfil → actualización → recarga
→ logout, junto con el Navbar y los recursos del perfil, usando una base temporal.
El servidor de prueba se detuvo y la cuenta temporal no se conservó.

Comprobación manual sugerida: desde Inicio pulsar Mi cuenta sin sesión, ingresar,
editar los cuatro campos, guardar, recargar, editar y cancelar; finalmente cerrar
sesión e ingresar con el correo actualizado. Con otra cuenta, comprobar que no
se muestran los datos anteriores. Con un administrador, comprobar el enlace
administrativo y que un usuario normal recibe 403 al abrir su URL directamente.

Si Mi cuenta no hace nada después de actualizar el código, reiniciar Flask una
vez (Ctrl+C y volver a ejecutar `python app.py` con el entorno y SECRET_KEY ya
configurados). Se comprobó que un proceso anterior podía seguir sirviendo el
antiguo botón `data-vista="perfil"` desde la caché de Jinja, aunque el archivo ya
contenía el enlace protegido. `TEMPLATES_AUTO_RELOAD=True` ahora permite detectar
cambios de plantillas sin activar debug. Este cambio de configuración sí requiere
reiniciar el proceso existente; después, recargar la página del navegador.

## Incidencias previas del frontend

Sin corregir en esta etapa:

- `index.html` solicita `productos.js`, `catalogo.js`, `detalle-producto.js` y
  `catalogo.css`, que no existen con esos nombres. Sus solicitudes devuelven 404.
- `scripts.js` se incluye dos veces e intenta cargar el contenedor inexistente
  `catalog`.
- El botón del detalle no tiene conectado el manejador de agregar al carrito.

Estas incidencias impiden considerar el catálogo y el carrito funcionales de
extremo a extremo, aunque Flask sirva sus archivos existentes correctamente.
