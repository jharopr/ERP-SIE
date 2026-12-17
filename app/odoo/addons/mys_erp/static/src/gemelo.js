/** @odoo-module **/
// Gemelo digital del local: el edificio viene de Blender (local_mys.glb) y las cajas se dibujan según el stock de Odoo.
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { rpc } from '@web/core/network/rpc';
import { loadJS } from '@web/core/assets';
import { useService } from '@web/core/utils/hooks';

const BASE = '/mys_erp/static/gemelo/';
const CAPAS = {
    real: {nombre: 'Cajas reales', leyenda: []},
    ocupacion: {nombre: 'Ocupación', leyenda: [['#3f8f6b', 'Hasta 85 %'], ['#d99a2b', '85 a 100 %'], ['#c0303c', 'Más de lo que cabe']]},
    clase: {nombre: 'Rotación ABC', leyenda: [['#b92331', 'A: se vende más'], ['#d99a2b', 'B: intermedio'], ['#5b7fa6', 'C: casi no rota']]},
    antiguedad: {nombre: 'Antigüedad', leyenda: [['#3f8f6b', 'Menos de 60 días'], ['#d99a2b', '60 a 180 días'], ['#c0303c', 'Más de 180 días']]},
};
const VISTAS = {
    local: {nombre: 'Todo el local', pos: [-8.5, 13, 10], mira: [4, 1.2, -6.4], piso: 0},
    piso1: {nombre: 'Primer piso', pos: [-4.5, 11.5, 7], mira: [4, 0, -6.6], piso: 1},
    piso2: {nombre: 'Segundo piso', pos: [-4.5, 14.5, 7], mira: [4, 3.2, -6.6], piso: 2},
    pasillo: {nombre: 'Entrar al pasillo', pos: [4.25, 4.85, -2.3], mira: [4.15, 4.5, -8], piso: 0, techo: true},
};
// Grupos del GLB que se ocultan para poder mirar dentro de cada piso.
const OCULTOS = {0: ['TECHO', 'VIGA2', 'LUZ2', 'P2F'], 1: ['TECHO', 'P2', 'P2F', 'VIGA1', 'VIGA2', 'LUZ1', 'LUZ2', 'P1F'], 2: ['TECHO', 'VIGA2', 'LUZ2', 'P2F']};

class Escena {
    constructor(canvas, plano, alElegir) {
        const T = this.T = window.MYS_THREE;
        this.canvas = canvas; this.plano = plano; this.alElegir = alElegir; this.piso = 0; this.capa = 'real'; this.vivo = true;
        this.render = new T.WebGLRenderer({canvas, antialias: true, powerPreference: 'low-power'});
        this.render.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
        this.render.shadowMap.enabled = true; this.render.shadowMap.type = T.PCFSoftShadowMap; this.render.shadowMap.autoUpdate = false;
        this.render.toneMapping = T.ACESFilmicToneMapping; this.render.toneMappingExposure = 1.05;
        this.escena = new T.Scene(); this.escena.background = new T.Color('#e9e7e3');
        this.camara = new T.PerspectiveCamera(42, 1, .1, 120);
        this.control = new T.OrbitControls(this.camara, canvas);
        Object.assign(this.control, {enableDamping: true, dampingFactor: .12, maxPolarAngle: Math.PI * .495, minDistance: .6, maxDistance: 34});
        this.control.addEventListener('change', () => this.pintar());
        this.escena.add(new T.HemisphereLight('#ffffff', '#a89f94', 1.5));
        const sol = new T.DirectionalLight('#fff3e0', 2.2);
        sol.position.set(-7, 16, 7); sol.target.position.set(4, 0, -7); sol.castShadow = true;
        sol.shadow.mapSize.set(2048, 2048); sol.shadow.bias = -.0004; sol.shadow.normalBias = .03;
        Object.assign(sol.shadow.camera, {left: -13, right: 13, top: 13, bottom: -13, near: 1, far: 45});
        this.escena.add(sol, sol.target);
        this.cajas = []; this.fantasmas = new T.Group(); this.ruta = new T.Group(); this.escena.add(this.fantasmas, this.ruta);
        this.unidad = new T.BoxGeometry(1, 1, 1); this.apuntador = new T.Raycaster();
        canvas.addEventListener('pointerdown', this._abajo = (e) => { this.inicio = [e.clientX, e.clientY]; });
        canvas.addEventListener('pointerup', this._arriba = (e) => {
            if (this.inicio && Math.hypot(e.clientX - this.inicio[0], e.clientY - this.inicio[1]) < 5) { this.elegirEn(e); }
        });
        this.observador = new ResizeObserver(() => this.medir()); this.observador.observe(canvas.parentElement);
        this.medir(); this.vista('local', true);
    }
    // Plano (x derecha, y fondo, z arriba) → three (x derecha, y arriba, z hacia la calle)
    punto(x, y, z) { return new this.T.Vector3(x, z, -y); }
    async cargar() {
        const T = this.T, texturas = new T.TextureLoader();
        const [glb, sotma, pioneer] = await Promise.all([new T.GLTFLoader().loadAsync(BASE + 'local_mys.glb'),
            texturas.loadAsync(BASE + 'caja_sotma.jpg'), texturas.loadAsync(BASE + 'caja_pioneer.jpg')]);
        for (const t of [sotma, pioneer]) { t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4; }
        this.mapas = {sotma, pioneer};
        this.edificio = glb.scene;
        this.edificio.traverse(o => { if (o.isMesh) { o.receiveShadow = true; o.castShadow = !/vidrio|foco|linea/.test(o.name); } });
        this.escena.add(this.edificio);
    }
    medir() {
        const c = this.canvas.parentElement, w = c.clientWidth || 1, h = c.clientHeight || 1;
        this.render.setSize(w, h, false); this.camara.aspect = w / h; this.camara.updateProjectionMatrix(); this.pintar();
    }
    /** Solo dibuja cuando algo cambió: en reposo el visor no gasta GPU ni batería. */
    pintar() {
        if (this.pedido || !this.vivo) { return; }
        this.pedido = requestAnimationFrame(() => {
            this.pedido = null;
            if (this.viaje) { this.avanzarCamara(); }
            if (this.caminante) { this.avanzarCaminante(); }
            this.control.update();
            this.render.render(this.escena, this.camara);
            if (this.viaje || this.caminante) { this.pintar(); }
        });
    }
    vista(clave, directo) {
        const v = VISTAS[clave]; this.mostrarPiso(v.piso, v.techo);
        this.volar(v.pos, v.mira, directo);
    }
    volar(pos, mira, directo) {
        const T = this.T, p = new T.Vector3(...pos), m = new T.Vector3(...mira);
        if (directo || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
            this.camara.position.copy(p); this.control.target.copy(m); this.viaje = null;
        } else {
            this.viaje = {t0: performance.now(), p0: this.camara.position.clone(), m0: this.control.target.clone(), p, m};
        }
        this.pintar();
    }
    avanzarCamara() {
        const v = this.viaje, t = Math.min(1, (performance.now() - v.t0) / 900), s = t * t * (3 - 2 * t);
        this.camara.position.lerpVectors(v.p0, v.p, s); this.control.target.lerpVectors(v.m0, v.m, s);
        if (t >= 1) { this.viaje = null; }
    }
    mostrarPiso(piso, techo) {
        this.piso = piso;
        this.edificio?.traverse(o => { if (o.isMesh) { o.visible = techo || !OCULTOS[piso].includes(o.name.split('__')[0]); } });
        for (const g of [...this.cajas, ...this.fantasmas.children]) { g.visible = piso !== 1 || g.userData.piso === 1; }
        for (const g of this.ruta.children) { g.visible = piso !== 1 || g.userData.piso !== 2; }
        this.render.shadowMap.needsUpdate = true; this.pintar();
    }
    color(codigo, datos) {
        if (this.capa === 'ocupacion') { return datos.ocupacion > 100 ? '#c0303c' : datos.ocupacion > 85 ? '#d99a2b' : '#3f8f6b'; }
        if (this.capa === 'antiguedad') { return datos.antiguedad > 180 ? '#c0303c' : datos.antiguedad >= 60 ? '#d99a2b' : '#3f8f6b'; }
        if (this.capa === 'clase') {
            const clases = datos.productos.map(p => p.clase);
            return clases.includes('A') ? '#b92331' : clases.includes('B') ? '#d99a2b' : '#5b7fa6';
        }
        return '#ffffff';
    }
    /** Dibuja tantas cajas como el volumen registrado en Odoo. Si lo de abajo no llega, las de arriba bajan: nada flota. */
    actualizar(estado, capa, elegida) {
        const T = this.T, u = this.plano.ubicaciones; this.estado = estado; this.capa = capa; this.elegida = elegida;
        for (const m of this.cajas) { this.escena.remove(m); m.material.dispose(); m.dispose(); }
        for (const f of this.fantasmas.children) { f.geometry.dispose(); f.material.dispose(); }
        this.cajas = []; this.fantasmas.clear();
        const lotes = {}, alturas = {};
        for (const codigo of Object.keys(u).sort((a, b) => u[a].nivel - u[b].nivel)) {
            const def = u[codigo], datos = estado.ubicaciones[codigo]; if (!datos) { continue; }
            const capas = def.nivel === 3 ? 1 : 2, porCapa = def.cajas.length / capas;
            const cuantas = datos.m3 > 0 ? Math.max(1, Math.min(def.cajas.length, Math.ceil(def.cajas.length * datos.m3 / def.capacidad_m3))) : 0;
            const base = def.piso === 2 ? this.plano.config.Z2 : 0;
            for (let i = 0; i < cuantas; i++) {
                const [tipo, x, y, , giro] = def.cajas[i], medida = this.plano.cajas[tipo].medida, columna = def.rack + '|' + (i % porCapa);
                const n = alturas[columna] = (alturas[columna] || 0) + 1;
                (lotes[tipo + '|' + def.piso] ||= []).push({codigo, x, y, z: base + medida[2] * (n - .5), giro, medida, color: this.color(codigo, datos)});
            }
        }
        const pieza = new T.Object3D();
        for (const [clave, filas] of Object.entries(lotes)) {
            const [tipo, piso] = clave.split('|');
            const material = new T.MeshStandardMaterial({roughness: .88, map: capa === 'real' ? this.mapas[tipo === 'PIONEER' ? 'pioneer' : 'sotma'] : null});
            const malla = new T.InstancedMesh(this.unidad, material, filas.length);
            filas.forEach((f, i) => {
                pieza.position.copy(this.punto(f.x, f.y, f.z)); pieza.rotation.set(0, f.giro * Math.PI / 180, 0);
                pieza.scale.set(f.medida[0] - .012, f.medida[2] - .008, f.medida[1] - .012); pieza.updateMatrix(); malla.setMatrixAt(i, pieza.matrix);
                const c = new T.Color(f.color); if (elegida && f.codigo !== elegida) { c.lerp(new T.Color('#d8d4ce'), capa === 'real' ? .55 : .7); }
                malla.setColorAt(i, c);
            });
            malla.userData = {piso: Number(piso), codigos: filas.map(f => f.codigo)}; malla.castShadow = malla.receiveShadow = true;
            this.cajas.push(malla); this.escena.add(malla);
        }
        // Contorno de cada bloque: muestra el espacio libre y permite elegirlo aunque esté vacío.
        for (const [rack, b] of Object.entries(this.plano.bloques)) {
            const alto = rack === 'RECEPCION' ? .9 : 2.2, z = b.piso === 2 ? this.plano.config.Z2 : 0;
            for (const [x0, y0, x1, y1] of b.rects) {
                const geo = new T.BoxGeometry(x1 - x0, alto, y1 - y0);
                const caja = new T.Mesh(geo, new T.MeshBasicMaterial({transparent: true, opacity: 0, depthWrite: false}));
                const marcado = elegida && u[elegida]?.rack === rack;
                const borde = new T.LineSegments(new T.EdgesGeometry(geo), new T.LineBasicMaterial({color: marcado ? '#b92331' : '#8b8279', transparent: true, opacity: marcado ? 1 : .35}));
                caja.position.copy(this.punto((x0 + x1) / 2, (y0 + y1) / 2, z + alto / 2)); caja.add(borde);
                caja.userData = {piso: b.piso, rack}; this.fantasmas.add(caja);
            }
        }
        this.mostrarPisoActual();
    }
    mostrarPisoActual() {
        for (const g of [...this.cajas, ...this.fantasmas.children]) { g.visible = this.piso !== 1 || g.userData.piso === 1; }
        this.render.shadowMap.needsUpdate = true; this.pintar();
    }
    elegirEn(e) {
        const r = this.canvas.getBoundingClientRect(), v = new this.T.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2);
        this.apuntador.setFromCamera(v, this.camara);
        const visibles = [...this.cajas, ...this.fantasmas.children].filter(o => o.visible);
        const golpes = this.apuntador.intersectObjects(visibles, false), caja = golpes.find(g => g.object.isInstancedMesh);
        if (caja) { this.alElegir(caja.object.userData.codigos[caja.instanceId]); return; }
        const rack = golpes[0]?.object.userData.rack;
        this.alElegir(rack ? (rack === 'RECEPCION' ? rack : rack + '-1') : null);
    }
    enfocar(codigo) {
        const b = this.plano.bloques[this.plano.ubicaciones[codigo].rack], [x0, y0, x1, y1] = b.rects[0], z = b.piso === 2 ? this.plano.config.Z2 : 0;
        const centro = this.punto((x0 + x1) / 2, (y0 + y1) / 2, z + 1);
        this.mostrarPiso(b.piso);
        this.volar([centro.x - 4.2, centro.y + 5.6, centro.z + 5.2], [centro.x, centro.y, centro.z]);
    }
    rotulo(texto) {
        const c = document.createElement('canvas'); c.width = c.height = 96; const g = c.getContext('2d');
        g.beginPath(); g.arc(48, 48, 43, 0, 7); g.fillStyle = '#b92331'; g.fill(); g.lineWidth = 6; g.strokeStyle = '#fff'; g.stroke();
        g.fillStyle = '#fff'; g.font = 'bold 48px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(texto, 48, 51);
        const s = new this.T.Sprite(new this.T.SpriteMaterial({map: new this.T.CanvasTexture(c), depthTest: false, toneMapped: false})); s.scale.setScalar(.62); s.renderOrder = 5; return s;
    }
    /** Con un recorrido a la vista los muros se vuelven translúcidos, como una radiografía. */
    radiografia(activa) {
        this.edificio?.traverse(o => {
            if (!o.isMesh || !/^(P1|P1F|P2)__(blanco|cemento)/.test(o.name)) { return; }
            o.material.transparent = activa; o.material.opacity = activa ? .32 : 1; o.material.depthWrite = !activa; o.material.needsUpdate = true;
        });
    }
    limpiarRuta() {
        this.radiografia(false);
        for (const o of this.ruta.children) { o.geometry?.dispose?.(); o.material?.map?.dispose?.(); o.material?.dispose?.(); }
        this.ruta.clear(); this.caminante = null; this.pintar();
    }
    dibujarRuta(r) {
        this.limpiarRuta(); if (!r || r.camino.length < 2) { return; }
        const T = this.T, puntos = r.camino.map(n => { const [piso, x, y, z] = this.plano.nodos[n]; return {piso, v: this.punto(x, y, z + .12)}; });
        const curva = new T.CurvePath();
        for (let i = 1; i < puntos.length; i++) {
            const a = puntos[i - 1], b = puntos[i]; if (a.v.distanceTo(b.v) < .02) { continue; }
            const linea = new T.LineCurve3(a.v, b.v); curva.add(linea);
            const tubo = new T.Mesh(new T.TubeGeometry(linea, 1, .045, 8), new T.MeshBasicMaterial({color: '#d3202f', depthTest: false, transparent: true, toneMapped: false}));
            tubo.renderOrder = 4; tubo.userData.piso = Math.max(a.piso, b.piso) === 2 && a.piso === b.piso ? 2 : 1; this.ruta.add(tubo);
        }
        r.paradas.forEach(p => {
            const [piso, x, y, z] = this.plano.nodos[p.rack], s = this.rotulo(String(p.n)); s.position.copy(this.punto(x, y, z + 2.55)); s.userData.piso = piso; this.ruta.add(s);
        });
        const persona = new T.Mesh(new T.SphereGeometry(.17, 18, 14), new T.MeshBasicMaterial({color: '#282b32', depthTest: false, transparent: true, toneMapped: false})); persona.renderOrder = 6; this.ruta.add(persona);
        if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) { this.caminante = {persona, curva, t0: performance.now(), largo: curva.getLength()}; }
        persona.position.copy(puntos[0].v); this.radiografia(true);
        this.mostrarPiso(r.paradas.every(p => p.piso === 1) ? 1 : 0);
        const v = VISTAS[this.piso === 1 ? 'piso1' : 'local']; this.volar(v.pos, v.mira);
    }
    avanzarCaminante() {
        const c = this.caminante, duracion = Math.max(5000, c.largo * 190), t = (performance.now() - c.t0) / duracion;
        c.persona.position.copy(c.curva.getPointAt(Math.min(1, t))); c.persona.position.y += .1;
        if (t >= 1) { this.caminante = null; }       // un solo recorrido; luego el visor vuelve a reposo
    }
    cerrar() {
        this.vivo = false; cancelAnimationFrame(this.pedido); this.observador.disconnect(); this.control.dispose();
        this.canvas.removeEventListener('pointerdown', this._abajo); this.canvas.removeEventListener('pointerup', this._arriba);
        this.escena.traverse(o => { o.geometry?.dispose?.(); for (const m of [].concat(o.material || [])) { m.map?.dispose?.(); m.dispose?.(); } });
        this.render.dispose(); this.render.forceContextLoss();
    }
}

export class MysGemelo extends Component {
    static template = 'mys.Gemelo';
    static props = ['*'];
    setup() {
        this.action = useService('action');
        this.lienzo = useRef('lienzo'); this.CAPAS = CAPAS; this.VISTAS = VISTAS;
        this.state = useState({cargando: true, error: '', datos: null, capa: 'real', vista: 'local', elegida: null, buscar: '', entregas: [], ruta: null,
            destino: '', mover: null, simulacion: null, propuesta: null, supuestos: false, tab: 'estado'});
        onWillStart(async () => {
            try {
                const [datos, plano] = await Promise.all([rpc('/mys/gemelo'), fetch(BASE + 'plano.json').then(r => r.json()), loadJS('/mys_erp/static/lib/three/three_mys.min.js')]);
                this.state.datos = datos; this.plano = plano;
            } catch (e) { this.state.error = e.data?.message || 'No se pudo abrir el gemelo digital.'; }
        });
        onMounted(async () => {
            if (this.state.error) { return; }
            try {
                this.escena = new Escena(this.lienzo.el, this.plano, c => this.elegir(c));
                await this.escena.cargar();
            } catch { this.state.error = 'Este navegador no pudo iniciar el visor 3D (WebGL). La lista de ubicaciones sigue en «Almacén y ubicaciones».'; this.state.cargando = false; return; }
            if (!this.escena.vivo) { return; }
            this.escena.vista('local', true); this.redibujar(); this.state.cargando = false;
            const entregas = this.props.action?.params?.entregas;
            if (entregas?.length) { this.state.tab = 'recojo'; this.state.entregas = entregas; await this.trazar(); }
            // El gemelo sigue al almacén: relee Odoo cada 30 s mientras la pestaña está a la vista.
            this.reloj = setInterval(() => { if (!document.hidden) { this.refrescar(); } }, 30000);
        });
        onWillUnmount(() => { clearInterval(this.reloj); this.escena?.cerrar(); });
    }
    redibujar() { this.escena?.actualizar(this.state.datos, this.state.capa, this.state.elegida); }
    async refrescar() {
        try {
            const datos = await rpc('/mys/gemelo', {}, {silent: true});
            const cambio = JSON.stringify(datos.ubicaciones) !== JSON.stringify(this.state.datos.ubicaciones);
            this.state.datos = datos; if (cambio) { this.redibujar(); }
        } catch { /* Se conserva la última lectura; la hora mostrada indica de cuándo es. */ }
    }
    get hora() { return this.state.datos?.leido.slice(11, 16); }
    get detalle() {
        const c = this.state.elegida; if (!c) { return null; }
        const u = this.plano.ubicaciones[c]; return {codigo: c, ...this.state.datos.ubicaciones[c], ...u, origen: this.plano.bloques[u.rack].origen};
    }
    get niveles() {
        const u = this.plano.ubicaciones[this.state.elegida];
        return Object.keys(this.plano.ubicaciones).filter(c => this.plano.ubicaciones[c].rack === u.rack);
    }
    get codigos() { return Object.keys(this.plano.ubicaciones).filter(c => c !== 'RECEPCION'); }
    get encontrados() {
        const limpio = s => (s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ');
        const partes = limpio(this.state.buscar).split(' ').filter(Boolean); if (!partes.length) { return []; }
        const salida = [];
        for (const [codigo, u] of Object.entries(this.state.datos.ubicaciones)) {
            for (const p of u.productos) {
                const t = limpio(p.sku + ' ' + p.nombre); if (partes.every(x => t.includes(x))) { salida.push({...p, codigo}); }
            }
        }
        return salida.slice(0, 8);
    }
    nivelAlerta(o) { return o > 100 ? 'malo' : o > 85 ? 'medio' : 'bueno'; }
    num(v, d = 1) { return Number(v || 0).toLocaleString('es-PE', {maximumFractionDigits: d}); }
    elegir(codigo, enfocar) {
        this.state.elegida = codigo; this.state.mover = null; this.state.simulacion = null; this.redibujar();
        if (codigo) { this.state.tab = 'estado'; }
        if (codigo && enfocar) { this.state.vista = ''; this.escena.enfocar(codigo); }
    }
    verAlerta(a) { if (a.codigo === 'TRIMOTO') { this.escena.volar([-.5, 3.2, 8.5], [4.6, .4, 2.3]); } else if (a.codigo) { this.elegir(a.codigo, true); } }
    cambiarCapa(c) { this.state.capa = c; this.redibujar(); }
    cambiarVista(v) { this.state.vista = v; this.escena.vista(v); }
    marcar(id) {
        const i = this.state.entregas.indexOf(id);
        if (i >= 0) { this.state.entregas.splice(i, 1); } else { this.state.entregas.push(id); }
        return this.trazar();
    }
    async trazar() {
        this.state.error = '';
        if (!this.state.entregas.length) { this.state.ruta = null; this.escena.limpiarRuta(); return; }
        try { this.state.ruta = await rpc('/mys/gemelo/recorrido', {picking_ids: [...this.state.entregas]}); this.state.vista = ''; this.state.elegida = null; this.redibujar(); this.escena.dibujarRuta(this.state.ruta); }
        catch (e) { this.state.ruta = null; this.escena.limpiarRuta(); this.state.entregas = []; this.state.error = e.data?.message || 'No se pudo calcular el recorrido.'; }
    }
    async simular() {
        if (!this.state.mover || !this.state.destino) { return; }
        try { this.state.simulacion = await rpc('/mys/gemelo/simular', {product_id: this.state.mover.id, ubicacion: this.state.destino}); }
        catch (e) { this.state.error = e.data?.message || 'No se pudo simular.'; }
    }
    async proponer() {
        try { this.state.propuesta = await rpc('/mys/gemelo/propuesta'); } catch (e) { this.state.error = e.data?.message || 'No se pudo calcular.'; }
    }
    abrirUbicaciones() { this.env.bus.trigger('MYS:NAVIGATE', 'warehouse'); return this.action.doAction('mys_erp.action_productos_abc'); }
}
registry.category('actions').add('mys.gemelo', MysGemelo);
