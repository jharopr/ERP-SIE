/** @odoo-module **/
import { Component, onWillStart, onWillUnmount, useState, useRef, onPatched, onMounted, markup } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { rpc } from '@web/core/network/rpc';
import { useBus, useService } from '@web/core/utils/hooks';
import { WebClient } from '@web/webclient/webclient';

// Markdown básico y seguro para las respuestas de los agentes: se escapa todo el HTML y solo se
// reconocen negritas, código, listas, encabezados y tablas (con alineación por columna).
function escapar(t) {
    return t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
function enLinea(t) {
    return escapar(t).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/\x60([^\x60]+)\x60/g, '<code>$1</code>');
}
function celdas(linea) {
    return linea.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map(c => c.trim());
}
// Acepta tablas con o sin barras laterales («Modelo | Días» o «| Modelo | Días |»).
const FILA = /\S\s*\|\s*\S|^\s*\|.*\|\s*$/;
function esTabla(lineas, i) {
    return FILA.test(lineas[i]) && i + 1 < lineas.length && /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$/.test(lineas[i + 1]);
}
function markdownAHtml(texto) {
    const lineas = (texto || '').replace(/\r\n/g, '\n').split('\n');
    const salida = [];
    let parrafo = [];
    const cerrarParrafo = () => {
        if (parrafo.length) salida.push('<p>' + parrafo.map(enLinea).join('<br/>') + '</p>');
        parrafo = [];
    };
    for (let i = 0; i < lineas.length; i++) {
        const linea = lineas[i];
        if (!linea.trim()) { cerrarParrafo(); continue; }
        if (esTabla(lineas, i)) {
            cerrarParrafo();
            const cab = celdas(linea), alinear = celdas(lineas[i + 1]).map(c => c.endsWith(':') ? (c.startsWith(':') ? 'center' : 'right') : 'left');
            let html = '<div class="ia_tabla"><table><thead><tr>' + cab.map((c, k) => '<th style="text-align:' + (alinear[k] || 'left') + '">' + enLinea(c) + '</th>').join('') + '</tr></thead><tbody>';
            i += 2;
            while (i < lineas.length && FILA.test(lineas[i])) {
                html += '<tr>' + celdas(lineas[i]).map((c, k) => '<td style="text-align:' + (alinear[k] || 'left') + '">' + enLinea(c) + '</td>').join('') + '</tr>';
                i++;
            }
            i--;
            salida.push(html + '</tbody></table></div>');
            continue;
        }
        const lista = /^\s*([-*•]|\d+[.)])\s+(.*)$/.exec(linea);
        if (lista) {
            cerrarParrafo();
            const ordenada = /\d/.test(lista[1]);
            let html = ordenada ? '<ol>' : '<ul>';
            while (i < lineas.length) {
                const m = /^\s*([-*•]|\d+[.)])\s+(.*)$/.exec(lineas[i]);
                if (!m || /\d/.test(m[1]) !== ordenada) break;
                html += '<li>' + enLinea(m[2]) + '</li>';
                i++;
            }
            i--;
            salida.push(html + (ordenada ? '</ol>' : '</ul>'));
            continue;
        }
        const titulo = /^#{1,6}\s+(.*)$/.exec(linea);
        if (titulo) { cerrarParrafo(); salida.push('<p class="ia_titulo">' + enLinea(titulo[1]) + '</p>'); continue; }
        parrafo.push(linea);
    }
    cerrarParrafo();
    return salida.join('');
}

const AGENTES = {
    ceo: { corto: 'CEO', rol: 'GERENCIA', icono: 'fa-line-chart', color: '#986218',
        lema: 'Relaciono los documentos de cada área para identificar bloqueos y responsables',
        modulos: 'Ventas, compras, entregas, facturación y cobros' },
    comercial: { corto: 'Comercial', rol: 'VENTAS', icono: 'fa-handshake-o', color: '#2662ad',
        lema: 'Reviso pedidos, precios, disponibilidad y condiciones de venta',
        modulos: 'CRM, clientes, cotizaciones, descuentos y ventas' },
    operaciones: { corto: 'Operaciones', rol: 'COMPRAS', icono: 'fa-cogs', color: '#b95017',
        lema: 'Explico qué reponer, los plazos de compra, las diferencias con el proveedor y el estado de los equipos',
        modulos: 'Compras, proveedores, reposición y mantenimiento',
        proceso: ['Demanda y reposición', 'Orden de compra', 'Recepción (Logística)', 'Cotejo de 3 vías del comprobante',
            'Pago (Finanzas)', 'Mantenimiento de equipos'],
        casos: [
            ['caso', '¿Comprar las consolas en Perú o esperar la importación?', 'Compara la compra local con la importación de las consolas: unidades, costos y si la trimoto puede recoger la compra.'],
            ['caso', '¿Cuánto demora reponer? Nacional o extranjero', '¿Cuánto demoraría en reponer el amplificador Black Hawk si compro nacional o si compro en el extranjero? Dame las fechas de llegada.'],
            ['caso', 'Qué reponer y con qué inversión', '¿Qué productos tienen riesgo de quiebre? Para cada uno dime disponible, en camino, mínimo, cuánto pedir e inversión.'],
            ['incidencia', 'Proveedor atrasado o recepción parcial', '¿Qué órdenes de compra están atrasadas o recibidas a medias y qué falta recibir?'],
            ['incidencia', 'Comprobante que no coincide', '¿Qué comprobantes de proveedor no coinciden con la orden y la recepción? Detalla cada diferencia.'],
            ['incidencia', 'Equipo vencido', '¿Qué equipos tienen el mantenimiento vencido o por vencer y qué bloquean?'],
        ] },
    logistica: { corto: 'Logística', rol: 'ALMACEN', icono: 'fa-truck', color: '#16745e',
        lema: 'Reviso existencias, conteos, reservas, recepciones, rutas y entregas',
        modulos: 'Inventario, almacén, lotes, despacho y distribución',
        proceso: ['Recepción', 'Ubicación (ABC)', 'Conteo frente al ERP', 'Preparación y reserva', 'Ruta de la trimoto', 'Entrega al cliente'],
        casos: [
            ['caso', 'Stock real de consolas y venta en riesgo', 'Compara el stock del ERP con el conteo físico de consolas, dime la cobertura de cada modelo y cuánta venta está en riesgo.'],
            ['caso', '¿Cómo está el almacén hoy?', '¿Cómo está el almacén hoy? Resume recepciones pendientes, despachos y conteos por validar.'],
            ['incidencia', 'Conteo distinto del sistema', '¿Qué conteos físicos no coinciden con el ERP y en qué ubicación?'],
            ['incidencia', 'Recepción pendiente o atrasada', '¿Qué recepciones están pendientes o atrasadas y qué falta recibir?'],
            ['incidencia', '¿Puede salir la trimoto?', '¿La trimoto puede salir hoy a repartir? Si no, explica por qué y qué alternativa hay.'],
        ] },
    finanzas: { corto: 'Finanzas', rol: 'FINANZAS', icono: 'fa-university', color: '#7246a5',
        lema: 'Llevo el dato operativo a la decisión: ventas, margen, caja, cobros, pagos, asientos, presupuesto y si la caja alcanza',
        modulos: 'Facturación, cobros, pagos, bancos, contabilidad y resultados',
        proceso: ['Pedido y entrega aceptada', 'Factura o boleta: 12 contra 70 y 40', 'Cobro y banco: 10 contra 12',
            'Compra a pago (3 vías): 60 y 40 contra 42', 'Resultados: ventas, margen y caja', 'Presupuesto frente a lo real', 'Flujo de caja proyectado'],
        casos: [
            ['caso', 'Ventas, margen y caja del mes', '¿Cómo nos fue el mes pasado frente al anterior? Ventas, margen bruto y flujo de efectivo, con los puentes.'],
            ['caso', 'Presupuesto frente a lo real', '¿Cómo vamos frente al presupuesto de este mes y del mes pasado? Separa resultados, compras y caja.'],
            ['caso', 'Del pedido a la caja con asientos', 'Sigue la venta S00026 desde el pedido hasta el banco y muéstrame el asiento de cada paso.'],
            ['caso', 'Simular un cambio de fecha en la caja', 'Si el pago a Audio Pacífico de la F001-00000263 se mueve 14 días, ¿cómo cambia la caja? ¿Hay asiento?'],
            ['caso', 'Cierre de cajas del 15/12', 'Explícame el cierre de cajas del 15/12: cuánto difiere, por qué, cuánto hay disponible y cuánto se paga el 16/12.'],
            ['incidencia', 'Entregas sin factura', '¿Qué ventas no se han facturado y por qué? Separa las fallas de las excepciones válidas.'],
            ['incidencia', 'Factura bloqueada', '¿Puedo facturar la venta S00002? Si no, explica por qué y qué falta.'],
            ['incidencia', 'Depósito sin identificar', '¿Hay movimientos del banco sin identificar? Dime fecha, monto y qué hacer.'],
        ] },
};
for (const a of Object.values(AGENTES)) a.nombre = 'Agente ' + a.corto;
const PAGINA = {
    contacts:'comercial', leads:'comercial', crm:'comercial', quotes:'comercial', sales:'comercial',
    catalog:'comercial', evaluations:'comercial', decisions:'comercial', trace:'comercial',
    purchases:'operaciones', replenish:'operaciones', maintenance:'operaciones', warehouse:'logistica',
    inventory:'logistica', routes:'logistica', finance:'finanzas', bank:'finanzas', books:'finanzas',
};
const MODELOS = {
    'sale.order':'comercial', 'crm.lead':'comercial', 'res.partner':'comercial',
    'mys.evaluation':'comercial', 'mys.decision':'comercial', 'purchase.order':'operaciones',
    'mys.comprobante.proveedor':'operaciones', 'maintenance.equipment':'operaciones', 'mys.reposicion.linea':'operaciones',
    'stock.picking':'logistica', 'mys.hoja.ruta':'logistica', 'stock.lot':'logistica',
    'account.move':'finanzas', 'account.payment':'finanzas', 'mys.extracto.bancario':'finanzas',
    'mys.extracto.linea':'finanzas', 'mys.caso':'ceo',
};
const nuevo = () => ({messages: [], conversation: null, message: '', sending: false, nuevo: false,
    data: null, error: '', loading: false, version: 0, contexto: null, dias: 30});
registry.category('services').add('mys.conversaciones', {
    start() {
        return {chats: Object.fromEntries(Object.keys(AGENTES).map(k => [k, nuevo()])), session:null,
            active:'home', open:false, elegido:null, documento:null, caso:null, expandir:null};
    }
});

class Chat extends Component {
    setup() {
        this.action = useService('action');
        this.orm = useService('orm');
        this.AGENTES = AGENTES;
        this.state = useState(useService('mys.conversaciones'));
        this.fin = useRef('fin');
        const scroll = () => {
            const el = this.fin.el?.parentElement;
            if (el) el.scrollTop = el.scrollHeight;
        };
        onMounted(scroll);
        onPatched(scroll);
        onWillStart(async () => {
            try {
                this.state.session = await rpc('/mys/session');
                await this.inicio();
            } catch (e) {
                if (this.chat) this.chat.error = e.data?.message || e.message;
            }
        });
    }
    get disponibles() {
        const rol = this.state.session?.role;
        return Object.keys(AGENTES).filter(k => rol === 'GERENCIA' || AGENTES[k].rol === rol);
    }
    get clave() {
        const key = this.state.elegido || MODELOS[this.state.documento?.model] || PAGINA[this.state.active];
        return this.disponibles.includes(key) ? key : this.disponibles[0];
    }
    get agente() { return AGENTES[this.clave]; }
    get chat() { return this.state.chats[this.clave]; }
    get habilitado() { return !!this.state.session?.agent?.enabled; }
    respuesta(msg) {
        if (msg.role !== 'agent') return msg.text;
        return markup(markdownAHtml(msg.text));
    }
    async cargar(hilo=null, contexto=null) {
        const chat = this.chat, agente = this.clave;
        const v = ++chat.version;
        chat.loading = true;
        chat.error = '';
        try {
            const data = await rpc('/mys/agent/centro', {agente, contexto, conversation:hilo, dias:chat.dias});
            if (chat.version !== v) return;
            chat.data = data;
            chat.contexto = data.contexto || null;
            if (hilo) {
                chat.messages = data.mensajes;
                chat.conversation = hilo;
                chat.message = '';
            }
        } catch (e) {
            if (chat.version === v) chat.error = e.data?.message || e.message;
        } finally {
            if (chat.version === v) chat.loading = false;
        }
    }
    async elegir(k) {
        this.state.elegido = k;
        this.chat.nuevo = false;
        await this.cargar(null, this.chat.contexto);
    }
    async send(sugerencia) {
        const chat = this.chat, agente = this.clave;
        const message = (sugerencia || chat.message).trim();
        if (!message || chat.sending || chat.loading || !this.habilitado) return;
        chat.message = '';
        chat.sending = true;
        const id = Date.now();
        chat.messages.push({id, role:'user', text:message});
        try {
            const r = await rpc('/mys/agent/chat', {agente, message, conversation:chat.conversation,
                contexto:chat.contexto, dias:chat.dias});
            if (r.ok) {
                chat.conversation = r.conversation;
                chat.contexto = r.contexto || null;
                if (chat.data) {
                    chat.data.historial = [{id:r.conversation, titulo:chat.messages[0].text.slice(0,90)},
                        ...chat.data.historial.filter(h => h.id !== r.conversation)];
                }
            } else if (r.code) {
                Object.assign(this.state.session.agent, {enabled:false, code:r.code, message:r.message});
            }
            // Si el CEO propone abrir el caso, la respuesta lleva la propuesta y la solicitud del gerente: el caso
            // solo se abre cuando el gerente pulsa «Abrir caso» (la IA no crea registros).
            chat.messages.push({id:id+1, role:r.ok ? 'agent' : 'error', text:r.message, fuentes:r.fuentes,
                propuesta:r.ok ? r.propuesta || null : null, solicitud:message,
                fecha:new Date().toLocaleString("es-PE", {dateStyle:"short", timeStyle:"short"})});
            if (r.ok && agente === this.clave && this.chat.conversation === r.conversation) await this.cargar(null, chat.contexto);
        } catch(e) {
            chat.messages.push({id:id+1, role:'error', text:e.data?.message || 'El agente no pudo responder.'});
        } finally {
            chat.sending = false;
            chat.nuevo = this.clave !== agente || (!this.state.open && this.state.active !== 'centro');
        }
    }
    keydown(ev) {
        if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); this.send(); }
    }
    fecha(iso) {
        if (!iso) return 'después de la llegada de la importación';
        const [a, m, d] = String(iso).slice(0, 10).split('-');
        return `${d}/${m}/${a}`;
    }
    dias(n) { return n === null || n === undefined ? '—' : Number(n).toLocaleString('es-PE', {maximumFractionDigits:1}) + ' días'; }
    async abrirCaso(msg) {
        // El gerente confirma su propia solicitud: el orquestador abre el caso con ese texto y llama a Comercial (W4).
        if (msg.abriendo || msg.abierto) return;
        msg.abriendo = true;
        msg.errorCaso = '';
        try {
            const r = await rpc('/mys/caso', {accion:'solicitar_abastecimiento', solicitud:msg.solicitud});
            const caso = r.caso;
            msg.abierto = caso ? `${caso.codigo} · ${caso.nombre.split(' · ')[0]}` : 'Caso abierto';
            this.env.bus.trigger('MYS:CASO', caso?.id);
            this.chat.contexto = caso ? {model:'mys.caso', id:caso.id} : null;
            await this.cargar(null, this.chat.contexto);
            // Lleva la vista al recorrido animado del orquestador, que empieza a reproducirse.
            setTimeout(() => document.querySelector('.ia_recorrido')?.scrollIntoView({behavior:'smooth', block:'start'}), 300);
        } catch (e) {
            msg.errorCaso = e.data?.message || e.message;
        } finally {
            msg.abriendo = false;
        }
    }
}

class MysAgentBubble extends Chat {
    static template = 'mys.AgentBubble';
    static props = {};
    inicio() {}
    setup() {
        super.setup();
        useBus(this.env.bus, 'MYS:NAVIGATE', ({detail}) => {
            this.state.active = detail;
            this.state.documento = null;
            this.state.elegido = null;
            this.state.open = false;
        });
        useBus(this.env.bus, 'MYS:CASO', ({detail}) => { this.state.caso = detail; });
        useBus(this.env.bus, 'MYS:AGENT_STATE', ({detail}) => {
            if (this.state.session) this.state.session.agent = detail;
        });
        useBus(this.env.bus, 'ACTION_MANAGER:UI-UPDATED', () => this.sincronizar());
    }
    sincronizar() {
        const controller = this.action.currentController;
        if (!controller || controller.action.tag === 'mys.centro') return;
        const page = controller.action.params?.page;
        if (this.state.active === 'centro' || (page && page !== this.state.active)) {
            const pages = {'sale.order':'sales','purchase.order':'purchases','stock.picking':'inventory',
                'account.move':'finance','crm.lead':'crm','mys.hoja.ruta':'routes','mys.excepcion.operativa':'exceptions'};
            this.env.bus.trigger('MYS:NAVIGATE', page || pages[controller.action.res_model] || 'home');
        }
        const model = controller.props?.resModel || controller.action.res_model;
        const id = controller.currentState?.resId || controller.props?.resId || controller.action.res_id;
        this.state.documento = model && Number.isInteger(id) ? {model, id} : null;
    }
    get visible() { return this.agente && this.state.active !== 'centro'; }
    get hayNuevo() { return Object.values(this.state.chats).some(c => c.nuevo); }
    toggle() {
        if (this.state.open) { this.state.open = false; return; }
        this.sincronizar();
        this.state.open = true;
        this.chat.nuevo = false;
        const d = this.state.documento;
        const ctx = this.clave === 'ceo' && this.state.active === 'case' && this.state.caso ?
            {model:'mys.caso', id:this.state.caso} : d && (MODELOS[d.model] === this.clave ||
                (this.clave !== 'finanzas' && d.model.startsWith('product.')) ||
                (this.clave === 'finanzas' && ['purchase.order','mys.comprobante.proveedor','sale.order'].includes(d.model)) ||
                (this.clave === 'logistica' && d.model === 'maintenance.equipment') ||
                (this.clave !== 'comercial' && d.model === 'mys.excepcion.operativa')) ? d : null;
        if (ctx && !this.chat.sending && (ctx.id !== this.chat.contexto?.id || ctx.model !== this.chat.contexto?.model)) {
            this.state.chats[this.clave] = nuevo();
        }
        this.cargar(null, ctx || this.chat.contexto);
    }
    expandir() {
        this.state.expandir = this.clave;
        this.state.open = false;
        return this.action.doAction('mys_erp.action_agent');
    }
}
WebClient.components = {...WebClient.components, MysAgentBubble};

// ---------------------------------------------------------------------------------------------------------------
// Recorrido del orquestador en vivo. Odoo ejecuta y registra cada paso (la evidencia); esta vista los REPRODUCE uno
// a uno, con animación, a un ritmo legible (≈1,5 s por agente, 0,6 s por traspaso del orquestador). No inventa pasos:
// solo muestra los que devuelve /mys/caso. Consulta el caso cada 3 s, así que lo que hace otra persona en su sesión
// (Almacén, Finanzas, el gerente) reanuda la animación en todas las pantallas.
const RUTA_ABAST = [
    ['a_comercial', 'W4', 'Comercial', 'fa-handshake-o'], ['a_logistica', 'W8', 'Logística', 'fa-truck'],
    ['a_compra', 'W6', 'Operaciones · compra', 'fa-cogs'], ['a_mantenimiento', 'W6', 'Operaciones · trimoto', 'fa-wrench'],
    ['a_finanzas', 'W9', 'Finanzas', 'fa-university'], ['a_ceo', 'W7', 'CEO', 'fa-line-chart'],
];
const FASES = ['Revisa los datos', 'Aplica la regla', 'Explica el resultado'];
const COLORES = ['#b92331', '#282b32', '#a86a12', '#387354', '#d8cfc5'];
const ICONOS = Object.fromEntries(RUTA_ABAST.map(r => [r[0], r[3]]));
const miles = v => Number(v || 0).toLocaleString('en-US', {maximumFractionDigits:0});
const esperar = ms => new Promise(r => setTimeout(r, ms));
const recortar = (t, n=170) => !t ? '' : t.length > n ? t.slice(0, n - 1).trimEnd() + '…' : t;

class Recorrido extends Component {
    static template = 'mys.Recorrido';
    static props = ['*'];
    setup() {
        this.FASES = FASES;
        this.recortar = recortar;
        this.miles = miles;
        this.state = useState({caso:null, vistos:0, activo:-1, fase:0, motivo:'', error:'', ocupado:false});
        this.lista = useRef('lista');
        this.vivo = true;
        this.reducido = !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
        onWillStart(() => this.cargar(true));
        onMounted(() => { this.timer = setInterval(() => this.cargar(), 3000); });
        onWillUnmount(() => { this.vivo = false; clearInterval(this.timer); });
        onPatched(() => { const el = this.lista.el; if (el && this.state.activo >= 0) el.scrollTop = el.scrollHeight; });
        useBus(this.env.bus, 'MYS:CASO', () => this.cargar());
    }
    async cargar(inicial=false) {
        if (this.cargando || !this.vivo) return;
        this.cargando = true;
        try {
            this.recibir((await rpc('/mys/caso', {tipo:'abastecimiento'})).caso, inicial);
        } catch (e) {
            this.state.error = e.data?.message || e.message;
        } finally {
            this.cargando = false;
        }
    }
    recibir(caso, inicial=false) {
        caso = caso && caso.tipo === 'abastecimiento' ? caso : null;
        const otro = (caso && caso.id) !== (this.state.caso && this.state.caso.id);
        this.state.caso = caso;
        if (!caso) { this.state.vistos = 0; return; }
        // Al entrar con un caso ya avanzado se muestra lo hecho al instante; un caso nuevo se reproduce desde el inicio.
        if (otro) this.state.vistos = inicial ? caso.pasos.length : 0;
        this.reproducir();
    }
    async reproducir() {
        if (this.reproduciendo) return;
        this.reproduciendo = true;
        const gen = this.gen = (this.gen || 0) + 1;     // «Repetir» o «Ver al instante» cambian la generación y la cortan
        try {
            while (this.vivo && gen === this.gen && this.state.caso && this.state.vistos < this.state.caso.pasos.length) {
                const i = this.state.vistos, p = this.state.caso.pasos[i];
                if (this.reducido) { this.state.vistos = this.state.caso.pasos.length; break; }
                this.state.activo = i;
                const agente = p.actor !== 'orquestador';
                for (let f = 1; f <= (agente ? 3 : 1); f++) {
                    this.state.fase = f;
                    await esperar(agente ? 520 : 600);
                    if (gen !== this.gen) return;
                }
                this.state.vistos = i + 1;
                this.state.activo = -1;
                this.state.fase = 0;
                await esperar(140);
            }
        } finally {
            if (gen === this.gen) this.reproduciendo = false;
        }
    }
    repetir() {
        this.gen = (this.gen || 0) + 1;
        this.reproduciendo = false;
        this.state.activo = -1;
        this.state.vistos = 0;
        this.reproducir();
    }
    alInstante() {
        this.gen = (this.gen || 0) + 1;
        this.reproduciendo = false;
        this.state.activo = -1;
        this.state.fase = 0;
        this.state.vistos = this.state.caso ? this.state.caso.pasos.length : 0;
    }
    get pasos() {
        const c = this.state.caso;
        if (!c) return [];
        const n = this.state.activo >= 0 ? this.state.activo + 1 : this.state.vistos;
        const visibles = c.pasos.slice(0, n).map((p, i) => ({...p, idx:i, activo:i === this.state.activo}));
        // Una tarjeta por agente: si el mismo agente volvió a actuar (tras la decisión de una persona), se muestra su
        // estado final en el lugar de la primera tarjeta y se oculta la repetición.
        const ultimo = {};
        visibles.forEach((p, i) => { if (p.actor === 'agente') ultimo[p.etapa] = i; });
        const vistos = new Set();
        return visibles.flatMap((p, i) => {
            if (p.actor !== 'agente') return [p];
            if (vistos.has(p.etapa)) return [];
            vistos.add(p.etapa);
            const fin = visibles[ultimo[p.etapa]];
            return [fin === p ? p : {...fin, activo: fin.activo}];
        });
    }
    icono(etapa) { return ICONOS[etapa] || 'fa-cog'; }
    maxDe(datos, campo) { return Math.max(...datos.map(d => d[campo] || 0)) || 1; }
    mayor(a, b) { return Math.max(a, b); }
    pct(v) { return Math.round((v || 0) * 100) + ' %'; }
    dias(v) { return (Math.round(v * 10) / 10).toLocaleString('es-PE') + ' días'; }
    soles(v, d=0) { return 'S/ ' + Number(v || 0).toLocaleString('en-US', {minimumFractionDigits:d, maximumFractionDigits:d}); }
    escala(v, max) { return max ? Math.max(2, Math.min(100, (v / max) * 100)).toFixed(1) : 0; }
    sumaPrincipales(datos) { return datos.slice(0, 4).reduce((a, d) => a + d.valor, 0); }
    anillo(datos) {
        const total = datos.reduce((a, d) => a + d.valor, 0) || 1, C = 2 * Math.PI * 42;
        let acum = 0;
        return datos.map((d, i) => {
            const largo = (d.valor / total) * C, seg = {etiqueta:d.etiqueta, valor:d.valor, color:COLORES[i % COLORES.length],
                dash:`${largo.toFixed(2)} ${(C - largo).toFixed(2)}`, offset:(-acum).toFixed(2)};
            acum += largo;
            return seg;
        });
    }
    linea(datos) {
        const W = 320, H = 92, x0 = 10, y0 = 14, max = Math.max(...datos.map(d => d.valor)) || 1, paso = (W - 2 * x0) / Math.max(1, datos.length - 1);
        const marcas = datos.map((d, i) => ({x:+(x0 + i * paso).toFixed(1), y:+(y0 + (H - y0) * (1 - d.valor / max)).toFixed(1),
            valor:d.valor, etiqueta:d.etiqueta, rotulo: i === 0 || i === datos.length - 1 || i % 3 === 0}));
        const puntos = marcas.map(m => `${m.x},${m.y}`).join(' ');
        return {marcas, puntos, area:`M${marcas[0].x},${H} L${puntos.replaceAll(' ', ' L')} L${marcas[marcas.length - 1].x},${H} Z`};
    }
    get terminado() { return this.state.caso && this.state.activo < 0 && this.state.vistos >= this.state.caso.pasos.length; }
    get nodos() {
        const visibles = this.pasos, actual = visibles.find(p => p.activo);
        return RUTA_ABAST.map(([clave, codigo, nombre, icono]) => {
            const hechos = visibles.filter(p => p.actor === 'agente' && p.etapa === clave && !p.activo);
            const ultimo = hechos[hechos.length - 1];
            let estado = 'pendiente';
            if (actual && actual.actor === 'agente' && actual.etapa === clave) estado = 'activo';
            else if (ultimo) estado = ultimo.estado === 'ok' ? 'ok' : 'espera';
            // El orquestador registra su traspaso con la etapa de destino: esa flecha «viaja».
            const fluye = !!(actual && actual.actor === 'orquestador' && actual.etapa === clave);
            return {clave, codigo, nombre, icono, estado, fluye};
        });
    }
    get orquestadorActivo() { const a = this.pasos.find(p => p.activo); return !!(a && a.actor === 'orquestador'); }
    get espera() { return this.terminado && this.state.caso.estado === 'espera' ? this.state.caso.pendiente : ''; }
    async accion(nombre) {
        const c = this.state.caso;
        const conMotivo = nombre.startsWith('decidir_') || nombre.startsWith('trimoto_');
        if (!c || this.state.ocupado) return;
        if (conMotivo && !this.state.motivo.trim()) { this.state.error = 'Escribe el motivo de la decisión.'; return; }
        this.state.ocupado = true;
        this.state.error = '';
        try {
            const r = await rpc('/mys/caso', {caso_id:c.id, accion:nombre, motivo:conMotivo ? this.state.motivo.trim() : null});
            this.state.motivo = '';
            this.recibir(r.caso);
            this.env.bus.trigger('MYS:CASO_CAMBIO', c.id);
        } catch (e) {
            this.state.error = e.data?.message || e.message;
        } finally {
            this.state.ocupado = false;
        }
    }
}

class Centro extends Chat {
    static template = 'mys.Centro';
    static props = ['*'];
    static components = { Recorrido };
    setup() {
        super.setup();
        // La campana solo muestra cuántas alertas hay; se ven y se resuelven en la Vista general.
        this.alertas = useState({resumen:null});
        // Una persona actuó desde el recorrido (validar, aprobar, decidir): se actualizan la tarjeta y la sugerencia.
        useBus(this.env.bus, 'MYS:CASO_CAMBIO', () => this.cargar(null, this.chat.contexto));
    }
    async cargarAlertas() {
        try {
            this.alertas.resumen = await this.orm.call('mys.alerta', 'resumen_usuario', []);
            this.env.bus.trigger('MYS:ALERTAS', this.alertas.resumen);
        } catch { /* sin rol MYS: no hay alertas */ }
    }
    irAlertas() {
        this.env.bus.trigger('MYS:NAVIGATE', 'home');
        return this.action.doAction('mys_erp.action_workspace', {additionalContext: {mys_abrir_alertas: true}});
    }
    async inicio() {
        const expandir = this.state.expandir;
        this.env.bus.trigger('MYS:NAVIGATE', 'centro');
        this.state.expandir = null;
        this.state.elegido = expandir || this.disponibles[0];
        this.cargarAlertas();
        // Viene de una alerta («Preguntar al agente»): abre el agente que la emitió con la pregunta ya escrita.
        const desdeAlerta = this.props.action.context?.mys_alerta_agente;
        if (desdeAlerta && this.disponibles.includes(desdeAlerta)) {
            this.state.elegido = desdeAlerta;
            await this.cargar(null, null);
            this.chat.message = this.props.action.context.mys_alerta_pregunta || '';
            return;
        }
        const caso = this.props.action.context?.mys_consulta_caso;
        if (caso && this.clave === 'ceo') return this.cambiarCaso(caso);
        await this.cargar(null, this.chat.contexto);
    }
    get datos() { return this.chat.data; }
    get rol() {
        return {GERENCIA:'Gerencia', VENTAS:'Ventas', FINANZAS:'Contabilidad', ALMACEN:'Almacén',
            COMPRAS:'Compras'}[this.state.session.role];
    }
    get documentos() {
        return this.datos.documentos.filter(d => !['mys.caso','mys.excepcion.operativa'].includes(d.model));
    }
    valor(t) {
        if (t.value === null) return 'Sin registros';
        return t.value.toLocaleString('es-PE', t.currency ? {style:'currency', currency:t.currency} : {});
    }
    nuevoChat(ctx=null) {
        if (this.chat.sending) return;
        const dias = this.chat.dias;
        this.state.chats[this.clave] = {...nuevo(), dias};
        return this.cargar(null, ctx);
    }
    consultarResponsable() {
        const agente = this.datos.responsable;
        const id = this.datos.caso.id;
        if (!this.disponibles.includes(agente) || this.state.chats[agente].sending) return;
        this.state.elegido = agente;
        return this.cambiarCaso(id);
    }
    cambiarCaso(id) { return this.nuevoChat({model:'mys.caso', id:Number(id)}); }
    periodo(ev) {
        this.chat.dias = Number(ev.target.value);
        return this.cargar(null, (this.chat.conversation || this.clave === 'ceo') ? this.chat.contexto : null);
    }
    async actualizar() {
        this.state.session.agent = await rpc('/mys/agent/status');
        await this.cargar(null, (this.chat.conversation || this.clave === 'ceo') ? this.chat.contexto : null);
    }
    usarCaso(texto) {
        if (this.chat.sending) return;
        this.chat.message = texto;
        const box = this.fin.el?.closest('.ia_chat')?.querySelector('textarea');
        box?.focus();
    }
    sugerir() {
        this.chat.message = this.datos.sugerencia;
        const box = this.fin.el?.closest('.ia_chat')?.querySelector('textarea');
        box?.focus();
    }
    ver(r) {
        if (r.model === 'mys.caso') return this.orquestador(r.id);
        return this.action.doAction({type:'ir.actions.act_window', name:r.label || r.name,
            res_model:r.model, domain:r.domain || [], res_id:r.id || false,
            views:r.id ? [[false,'form']] : [[false,'list'],[false,'form']], target:'current',
            context:{create:false, edit:false, delete:false, form_view_initial_mode:'readonly'}});
    }
    orquestador(id) {
        return this.action.doAction('mys_erp.action_caso_mys', {additionalContext:{mys_caso_id:id}});
    }
}
registry.category('actions').add('mys.centro', Centro);
