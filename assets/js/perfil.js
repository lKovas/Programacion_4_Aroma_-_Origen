function iniciarPerfil() {
    const formulario = document.getElementById("perfilFormulario");

    if (!formulario || formulario.dataset.inicializado === "true") {
        return;
    }

    formulario.dataset.inicializado = "true";

    const campos = document.getElementById("perfilCampos");
    const editar = document.getElementById("perfilEditar");
    const cancelar = document.getElementById("perfilCancelar");
    const acciones = document.getElementById("perfilAcciones");
    const mensaje = document.getElementById("perfilMensaje");

    editar.addEventListener("click", function () {
        campos.disabled = false;
        acciones.hidden = false;
        editar.hidden = true;
        mensaje.textContent = "";

        document.getElementById("perfilNombre").focus();
    });

    cancelar.addEventListener("click", function () {
        window.location.assign(formulario.action);
    });

    // Navegación interna de la cuenta
    document.querySelectorAll(".ao-perfil-opcion").forEach(enlace => {
        enlace.addEventListener("click", function (evento) {
            evento.preventDefault();

            const destino = document.querySelector(
                enlace.getAttribute("href")
            );

            if (!destino) {
                return;
            }

            document.querySelectorAll(".ao-perfil-opcion").forEach(item => {
                item.classList.remove("activa");
            });

            enlace.classList.add("activa");

            destino.scrollIntoView({
                behavior: window.matchMedia(
                    "(prefers-reduced-motion: reduce)"
                ).matches ? "instant" : "smooth",
                block: "start"
            });
        });
    });
}


iniciarPerfil();
