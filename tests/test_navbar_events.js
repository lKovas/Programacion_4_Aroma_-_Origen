// Simulación de eventos, sin navegador ni dependencias externas.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const raiz = path.resolve(__dirname, "..");

class Elemento {
    constructor(etiqueta, atributos = {}, padre = null) {
        this.etiqueta = etiqueta;
        this.atributos = atributos;
        this.parentElement = padre;
    }

    coincide(selector) {
        if (selector.startsWith("#")) return this.atributos.id === selector.slice(1);
        if (selector.startsWith(".")) {
            return (this.atributos.class || "").split(" ").includes(selector.slice(1));
        }
        const partes = selector.match(/^(\w+)(?:\[([\w-]+)(?:="([^"]*)")?\])?$/);
        assert.ok(partes, `Selector no soportado por esta simulación: ${selector}`);
        return this.etiqueta === partes[1] && (!partes[2] ||
            (Object.hasOwn(this.atributos, partes[2]) &&
             (partes[3] === undefined || this.atributos[partes[2]] === partes[3])));
    }

    closest(selector) {
        for (let nodo = this; nodo; nodo = nodo.parentElement) {
            for (const alternativa of selector.split(",")) {
                const partes = alternativa.trim().split(/\s+/).reverse();
                if (!nodo.coincide(partes[0])) continue;
                let ancestro = nodo.parentElement;
                let coincide = true;
                for (const parte of partes.slice(1)) {
                    while (ancestro && !ancestro.coincide(parte)) ancestro = ancestro.parentElement;
                    if (!ancestro) { coincide = false; break; }
                    ancestro = ancestro.parentElement;
                }
                if (coincide) return nodo;
            }
        }
        return null;
    }
}

async function comprobar() {
    const html = fs.readFileSync(path.join(raiz, "index.html"), "utf8");
    const navbar = fs.readFileSync(path.join(raiz, "views/main/navbar/navbar.html"), "utf8");
    assert.match(navbar, /<a href="\{\{ url_for\('auth.account'\) \}\}" class="ao-navbar-icon" aria-label="Mi cuenta">/);
    const cabecera = new Elemento("header", {id: "navbar"});
    const enlace = new Elemento("a", {href: "/auth/account", class: "ao-navbar-icon"}, cabecera);
    const svg = new Elemento("svg", {}, enlace);
    const circulo = new Elemento("circle", {}, svg);
    const trazo = new Elemento("path", {}, svg);
    const eventos = [];
    const documento = {
        getElementById: id => id === "navbar" ? cabecera : null,
        querySelectorAll: () => [],
        addEventListener: (tipo, funcion) => { if (tipo === "click") eventos.push(funcion); },
    };
    const contexto = vm.createContext({
        document: documento,
        // La carga inicial queda pendiente: el Navbar se modela como insertado por fetch.
        fetch: () => new Promise(() => {}),
        localStorage: {getItem: () => null},
        MutationObserver: class {observe() {}},
        console,
    });
    // Ejecuta los scripts locales realmente referenciados, incluidas sus duplicaciones.
    for (const coincidencia of html.matchAll(/<script src="(assets\/js\/[^" ]+)"/g)) {
        const archivo = path.join(raiz, coincidencia[1]);
        if (fs.existsSync(archivo)) vm.runInContext(fs.readFileSync(archivo, "utf8"), contexto);
    }
    assert.ok(eventos.length > 0, "Deben ejecutarse los manejadores reales del proyecto");
    for (const destino of [enlace, svg, circulo, trazo]) {
        const evento = {
            target: destino, ctrlKey: false, metaKey: false, shiftKey: false, altKey: false,
            defaultPrevented: false,
            preventDefault() { this.defaultPrevented = true; },
        };
        for (const manejador of eventos) await manejador(evento);
        assert.equal(evento.defaultPrevented, false, `Clic sobre ${destino.etiqueta} cancelado`);
        assert.equal(destino.closest("a[href]").atributos.href, "/auth/account");
    }
    console.log("Clic en enlace, SVG, círculo y trazado: ningún manejador cancela la navegación.");
}

comprobar().catch(error => { console.error(error); process.exitCode = 1; });
