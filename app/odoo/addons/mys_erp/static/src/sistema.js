/** @odoo-module **/
import { Component, onWillStart, useState, useRef, onPatched } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { rpc } from '@web/core/network/rpc';
import { useBus, useService } from '@web/core/utils/hooks';
import { WebClient } from '@web/webclient/webclient';

const COM = ['VENTAS', 'GERENCIA'];
const OPS = ['ALMACEN', 'COMPRAS', 'FINANZAS', 'GERENCIA'];
const TODOS = [...COM, 'ALMACEN', 'COMPRAS', 'FINANZAS'];
// [clave, etiqueta, icono, acción, roles que la ven, sección]
const NAV = [
    ['home', 'Vista general', 'fa-th-large', 'mys_erp.action_workspace', COM, 'GESTIÓN COMERCIAL'],
    ['contacts', 'Contactos', 'fa-address-book-o', 'mys_erp.action_contactos_mys', COM],
    ['leads', 'Leads', 'fa-user-plus', 'mys_erp.action_leads', COM],
    ['crm', 'CRM / Oportunidades', 'fa-filter', 'mys_erp.action_opportunities', COM],
    ['inventory', 'Inventario', 'fa-cubes', 'mys_erp.action_inventory', TODOS],
    ['quotes', 'Cotizaciones', 'fa-file-text-o', 'mys_erp.action_cotizaciones_mys', COM],
    ['sales', 'Ventas', 'fa-shopping-cart', 'mys_erp.action_ventas_mys', COM],
    ['catalog', 'Catálogo', 'fa-th-list', 'mys_erp.action_catalogo_mys', TODOS],
    ['evaluations', 'Evaluación comercial', 'fa-exchange', 'mys_erp.action_evaluations', COM],
    ['decisions', 'Decisiones del dueño', 'fa-check-square-o', 'mys_erp.action_decisions', COM],
    ['trace', 'Trazabilidad', 'fa-history', 'mys_erp.action_trace', COM],
    ['case', 'Caso integrado', 'fa-sitemap', 'mys_erp.action_caso_mys', TODOS, 'CASO INTEGRADO · ORQUESTADOR'],
    ['ops', 'Panel de operaciones', 'fa-tachometer', 'mys_erp.action_ops_panel', OPS, 'OPERACIONES Y FINANZAS'],
    ['exceptions', 'Excepciones', 'fa-exclamation-triangle', 'mys_erp.action_excepciones', OPS],
    ['purchases', 'Compras y comprobantes', 'fa-truck', 'mys_erp.action_compras_mys', ['COMPRAS', 'FINANZAS', 'GERENCIA']],
    ['replenish', 'Reposición inteligente', 'fa-refresh', 'mys_erp.action_reposicion', ['COMPRAS', 'GERENCIA']],
    ['twin', 'Gemelo digital 3D', 'fa-cube', 'mys_erp.action_gemelo', ['ALMACEN', 'COMPRAS', 'GERENCIA']],
    ['warehouse', 'Almacén y ubicaciones', 'fa-archive', 'mys_erp.action_productos_abc', ['ALMACEN', 'COMPRAS', 'GERENCIA']],
    ['routes', 'Rutas de reparto', 'fa-map-marker', 'mys_erp.action_hojas_ruta', ['ALMACEN', 'GERENCIA']],
    ['maintenance', 'Equipos y mantenimiento', 'fa-wrench', 'mys_erp.action_equipos_mys', ['ALMACEN', 'GERENCIA']],
    ['finance', 'Facturas, cobros y pagos', 'fa-money', 'mys_erp.action_facturas_clientes', ['FINANZAS', 'GERENCIA']],
    ['bank', 'Conciliación bancaria', 'fa-university', 'mys_erp.action_extractos', ['FINANZAS', 'GERENCIA']],
    ['books', 'Libros contables', 'fa-book', 'mys_erp.action_libros', ['FINANZAS', 'GERENCIA']],
];
// Los agentes de chat no ocupan el menú: acompañan cada pantalla como burbuja.
const AGENTES = {
    comercial: {nombre: 'Agente Comercial', corto: 'Comercial', icono: 'fa-handshake-o', roles: COM, pagina: 'agent',
        accion: 'mys_erp.action_agent', lema: 'Te ayudo con productos, stock, cotizaciones y clientes',
        sugerencias: ['¿Cuánto stock hay de la radio bluetooth?', '¿Qué cotizaciones están por vencer?', '¿Qué decisiones me faltan tomar?']},
    operaciones: {nombre: 'Agente de Operaciones', corto: 'Operaciones', icono: 'fa-cogs', roles: OPS, pagina: 'agent_ops',
        accion: 'mys_erp.action_agent_ops', lema: 'Te ayudo con compras, almacén, rutas, mantenimiento, facturas y caja',
        sugerencias: ['¿Qué tengo pendiente hoy?', 'Prepara la entrega de Ana Villanueva', '¿La moto puede salir hoy?']},
    ceo: {nombre: 'Agente CEO', corto: 'CEO', icono: 'fa-line-chart', roles: ['GERENCIA'], pagina: 'agent_ceo',
        accion: 'mys_erp.action_agent_ceo', lema: 'Te resumo el negocio: margen, caso integrado, riesgos y recomendaciones',
        sugerencias: ['¿Qué debería decidir hoy?', '¿Cómo va el caso de las radios?', '¿Qué prepararon los otros agentes?']},
};
// Agente que acompaña cada pantalla, en orden de preferencia según lo que el rol pueda usar.
const VENTA = ['comercial', 'operaciones'], OPERA = ['operaciones', 'comercial'];
const PAGINA_AGENTE = {home: ['ceo', ...VENTA], contacts: VENTA, leads: VENTA, crm: VENTA, quotes: VENTA, sales: VENTA, catalog: VENTA,
    evaluations: VENTA, decisions: VENTA, trace: VENTA, inventory: OPERA, case: ['ceo', ...OPERA], ops: ['ceo', ...OPERA],
    exceptions: OPERA, purchases: OPERA, replenish: OPERA, warehouse: OPERA, twin: OPERA, routes: OPERA, maintenance: OPERA,
    finance: OPERA, bank: OPERA, books: OPERA};
const ROL_NOMBRE = {GERENCIA: 'Dueño / Gerencia', VENTAS: 'Vendedor', ALMACEN: 'Almacén y despacho', COMPRAS: 'Compras',
    FINANZAS: 'Contabilidad y finanzas'};

// La barra lateral y la burbuja necesitan la misma sesión: se pide una sola vez por carga de página.
let sesionEnCurso = null;
async function pedirSesion() {
    sesionEnCurso ||= rpc('/mys/session');
    try { return {...await sesionEnCurso}; } catch (e) { sesionEnCurso = null; throw e; }
}

export class MysSidebar extends Component {
    static template = 'mys.Sidebar';
    static props = {};
    setup() {
        this.action = useService('action');
        this.state = useState({ session: null, active: 'home', mobile: false });
        useBus(this.env.bus, 'MYS:NAVIGATE', ({ detail }) => { this.state.active = detail; });
        useBus(this.env.bus, 'MYS:AGENT_STATE', ({ detail }) => {
            if (this.state.session) { this.state.session.agent = detail; }
        });
        this.rolNombre = ROL_NOMBRE;
        onWillStart(async () => {
            try { this.state.session = await pedirSesion(); } catch { /* Otros usuarios conservan el backend habitual. */ }
            const inicio = this.nav[0];
            if (inicio && this.state.session && !COM.includes(this.state.session.role)) { this.state.active = inicio[0]; }
        });
    }
    get nav() { return NAV.filter(n => this.state.session && n[4].includes(this.state.session.role)); }
    async go(item) {
        this.env.bus.trigger('MYS:NAVIGATE', item[0]);
        this.state.mobile = false;
        await this.action.doAction(item[3]);
    }
}

// Lo que devuelve /mys/agent/chat, como mensaje para pintar. `sin_ia` = respondió el respaldo por reglas.
function mensajeAgente(r) {
    return {id: Date.now() + Math.random(), role: r.ok ? 'agent' : 'error', text: r.message, sinIa: r.sin_ia, aviso: r.aviso,
        opciones: r.opciones || [], encargo: r.encargo || null, verPasos: false};
}
async function aprobarAccion(componente, encargo, numero) {
    const accion = encargo.acciones[numero];
    if (accion.ocupada || accion.hecha) { return; }
    accion.ocupada = true; accion.error = '';
    try {
        const r = await rpc('/mys/encargo/aprobar', {encargo: encargo.encargo, numero});
        if (r.detalle) { accion.hecha = true; accion.resultado = r.detalle; }
        if (r.abrir) {
            if (r.abrir.tag === 'mys.gemelo') { componente.env.bus.trigger('MYS:NAVIGATE', 'twin'); }
            await componente.action.doAction(r.abrir);
        }
    } catch (e) { accion.error = e.data?.message || 'No se pudo completar. Reintente.'; }
    finally { accion.ocupada = false; }
}

export class MysAgentBubble extends Component {
    static template = 'mys.AgentBubble';
    static props = {};
    setup() {
        this.action = useService('action');
        this.AGENTES = AGENTES;
        const chat = () => ({messages: [], conversation: null, message: '', sending: false, nuevo: false});
        this.state = useState({session: null, active: 'home', open: false, elegido: null,
            chats: {comercial: chat(), operaciones: chat(), ceo: chat()}});
        this.fin = useRef('fin');
        onPatched(() => this.fin.el?.scrollIntoView({block: 'nearest'}));
        useBus(this.env.bus, 'MYS:NAVIGATE', ({detail}) => { this.state.active = detail; this.state.elegido = null; });
        useBus(this.env.bus, 'MYS:AGENT_STATE', ({detail}) => { if (this.state.session) { this.state.session.agent = {...detail}; } });
        onWillStart(async () => {
            try { this.state.session = await pedirSesion(); } catch { /* Sin rol MYS: no hay burbuja. */ }
        });
    }
    get disponibles() {
        const role = this.state.session?.role;
        return Object.keys(AGENTES).filter(k => AGENTES[k].roles.includes(role));
    }
    get clave() {
        const disp = this.disponibles;
        if (this.state.elegido && disp.includes(this.state.elegido)) { return this.state.elegido; }
        return (PAGINA_AGENTE[this.state.active] || []).find(k => disp.includes(k)) || disp[0];
    }
    get agente() { return AGENTES[this.clave]; }
    get chat() { return this.state.chats[this.clave]; }
    get visible() {
        // En la pantalla completa de un agente la burbuja sobra.
        return this.agente && !Object.values(AGENTES).some(a => a.pagina === this.state.active);
    }
    get habilitado() { return !!this.state.session?.agent?.enabled; }
    get hayNuevo() { return Object.values(this.state.chats).some(c => c.nuevo); }
    toggle() { this.state.open = !this.state.open; if (this.state.open) { this.chat.nuevo = false; } }
    elegir(clave) { this.state.elegido = clave; this.state.chats[clave].nuevo = false; }
    async expandir() {
        const agente = this.agente;
        this.state.open = false;
        this.env.bus.trigger('MYS:NAVIGATE', agente.pagina);
        await this.action.doAction(agente.accion);
    }
    async send(sugerencia) {
        const clave = this.clave, chat = this.state.chats[clave];
        const text = (sugerencia || chat.message).trim();
        if (!text || chat.sending) { return; }
        if (!sugerencia) { chat.message = ''; }
        chat.messages.push({id: Date.now(), role: 'user', text});
        chat.sending = true;
        try {
            const r = await rpc('/mys/agent/chat', {message: text, conversation: chat.conversation, agente: clave});
            chat.conversation = r.conversation || chat.conversation;
            if (r.sin_ia) {
                Object.assign(this.state.session.agent, {enabled: false, code: r.code, message: r.aviso});
                this.env.bus.trigger('MYS:AGENT_STATE', this.state.session.agent);
            }
            chat.messages.push(mensajeAgente(r));
        } catch (e) {
            chat.messages.push({id: Date.now() + 1, role: 'error', text: e.data?.message || 'No se pudo contactar al agente. Reintente.'});
        } finally {
            chat.sending = false;
            if (!this.state.open || this.clave !== clave) { chat.nuevo = true; }
        }
    }
    aprobar(encargo, numero) { return aprobarAccion(this, encargo, numero); }
    keydown(event) {
        if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); this.send(); }
    }
}
WebClient.components = { ...WebClient.components, MysSidebar, MysAgentBubble };

export class MysWorkspace extends Component {
    static template = 'mys.Workspace';
    static props = ['*'];
    setup() {
        this.action = useService('action');
        const params = this.props.action?.params || {};
        this.state = useState({ page: params.page || 'home', data: null, error: '',
            query: params.query || params.correlation_id || '', traceOrderId: params.order_id || false,
            traceFilters: {partner_id: '', user_id: '', date_from: '', date_to: '', version: '', event_type: '', actor_id: ''},
            traceOptions: {customers: [], sellers: [], versions: [], types: [], actors: []},
            events: [], traceOrders: [], traceWarning: '', queried: false, tracing: false,
            message: '', messages: [], conversation: null, sending: false, ops: null,
            caso: null, libro: {tab: 'diario', desde: '', hasta: '', cuenta: '', producto: '', datos: null, cargando: false, abiertos: {}} });
        this.chatEnd = useRef('chatEnd');
        onPatched(() => this.chatEnd.el?.scrollIntoView({ block: 'nearest' }));
        onWillStart(async () => {
            try {
                if (this.state.page === 'ops') { this.state.ops = await rpc('/mys/ops/panel'); }
                if (this.state.page === 'books') { await this.cargarLibro(); }
                if (this.state.page === 'case') { await this.cargarCaso(); }
                this.state.data = await rpc('/mys/workspace');
                this.env.bus.trigger('MYS:AGENT_STATE', this.state.data.agent);
                if (this.state.page === 'trace') { await this.trace(); }
            } catch (e) { this.state.error = e.data?.message || e.message; }
        });
    }
    get cards() {
        const c = this.state.data?.counts || {};
        return [['Contactos', c.contacts, 'contacts'], ['Leads', c.leads, 'leads'],
            ['Oportunidades', c.opportunities, 'crm'], ['Productos de catálogo', c.products, 'catalog'],
            ['Cotizaciones', c.quotes, 'quotes'], ['Ventas', c.sales || 0, 'sales'], ['Por decidir', c.decisions, 'decisions']];
    }
    go(key) { this.env.bus.trigger('MYS:NAVIGATE', key); return this.action.doAction(NAV.find(n => n[0] === key)[3]); }
    async cargarCaso(id) {
        try { this.state.caso = await rpc('/mys/caso', {caso_id: id ? Number(id) : (this.state.caso?.caso?.id || null)}); }
        catch (e) { this.state.error = e.data?.message || e.message; }
    }
    async accionCaso(accion) {
        this.state.error = '';
        try { this.state.caso = await rpc('/mys/caso', {caso_id: this.state.caso.caso.id, accion}); }
        catch (e) { this.state.error = e.data?.message || e.message; await this.cargarCaso(); }
    }
    get librosTabs() {
        return [['diario', 'Libro Diario', '5.1'], ['mayor', 'Libro Mayor', '6.1'], ['balance', 'Balance de comprobación', ''],
            ['caja', 'Caja y Bancos', '1.1'], ['ventas', 'Registro de Ventas', '14.1'], ['compras', 'Registro de Compras', '8.1'],
            ['kardex', 'Kardex valorizado', '13.1']];
    }
    async cargarLibro(tab) {
        const l = this.state.libro;
        if (tab && tab !== l.tab) { l.tab = tab; l.cuenta = ''; l.datos = null; }
        l.cargando = true;
        try {
            l.datos = await rpc('/mys/libros', {libro: l.tab, desde: l.desde || null, hasta: l.hasta || null,
                cuenta: l.cuenta || null, producto: l.producto || null});
            l.desde = l.datos.desde; l.hasta = l.datos.hasta;
            if (l.datos.cuenta) { l.cuenta = l.datos.cuenta; }
            if (l.datos.producto) { l.producto = String(l.datos.producto); }
        } catch (e) { this.state.error = e.data?.message || e.message; }
        finally { l.cargando = false; }
    }
    verCuenta(cuenta) { this.state.libro.cuenta = cuenta; return this.cargarLibro('mayor').then(() => this.cargarLibro()); }
    abrirAsiento(id) { return this.action.doAction({type: 'ir.actions.act_window', res_model: 'account.move', res_id: id, views: [[false, 'form']]}); }
    mesActual() {
        const d = new Date(); const p = n => String(n).padStart(2, '0');
        this.state.libro.desde = `${d.getFullYear()}-${p(d.getMonth() + 1)}-01`; this.state.libro.hasta = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
        return this.cargarLibro();
    }
    soles(v) { return v ? Number(v).toLocaleString('es-PE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) : ''; }
    get agente() { return {agent_ops: 'operaciones', agent_ceo: 'ceo'}[this.state.page] || 'comercial'; }
    money(v) { return v === null || v === undefined ? '—' : 'S/ ' + Number(v).toLocaleString('es-PE', {minimumFractionDigits: 2, maximumFractionDigits: 2}); }
    num(v, suf = '') { return v === null || v === undefined ? '—' : Number(v).toLocaleString('es-PE', {maximumFractionDigits: 1}) + suf; }
    get opsCards() {
        const o = this.state.ops; if (!o) { return []; }
        const k = o.kpis, t = k.tiempo_reposicion;
        const cards = [
            ['Excepciones abiertas', o.excepciones.length, 'exceptions', 'Requieren decisión humana'],
            ['Compras por recibir', o.compras_abiertas, 'purchases', (t.atrasadas || 0) + ' atrasada(s)'],
            ['Comprobantes observados', o.comprobantes_observados, 'purchases', 'No coinciden en 3 vías'],
            ['Productos por reponer', o.reposicion.por_pedir, 'replenish', o.reposicion.riesgo + ' con riesgo de quiebre'],
            ['Entregas sin ruta', o.entregas_sin_ruta, 'routes', o.rutas_hoy + ' ruta(s) hoy'],
            ['Entregas a tiempo (90 d)', this.num(k.entregas_90d.porcentaje_a_tiempo, ' %'), 'routes', k.entregas_90d.total + ' despachos'],
        ];
        return cards.filter(c => NAV.find(n => n[0] === c[2])[4].includes(o.role));
    }
    openEvaluation(id) {
        this.env.bus.trigger('MYS:NAVIGATE', 'evaluations');
        return this.action.doAction({ type: 'ir.actions.act_window', res_model: 'mys.evaluation', res_id: id, views: [[false, 'form']] });
    }
    async trace() {
        if (this.state.tracing) { return; }
        this.state.error = '';
        this.state.tracing = true;
        try {
            const r = await rpc('/mys/trace', {query: this.state.query.trim(), order_id: this.state.traceOrderId, ...this.state.traceFilters});
            this.state.events = r.eventos;
            this.state.traceOrders = r.orders || [];
            this.state.traceOptions = r.options || {customers: [], sellers: [], versions: [], types: [], actors: []};
            this.state.traceWarning = r.warning || '';
            this.state.queried = true;
        } catch (e) { this.state.error = e.data?.message || e.message; }
        finally { this.state.tracing = false; }
    }
    changeTraceQuery() { this.state.traceOrderId = false; }
    async resetTrace() {
        this.state.query = '';
        this.state.traceOrderId = false;
        Object.keys(this.state.traceFilters).forEach(key => { this.state.traceFilters[key] = ''; });
        await this.trace();
    }
    openOrder(id) {
        return this.action.doAction({type: 'ir.actions.act_window', res_model: 'sale.order', res_id: id, views: [[false, 'form']]});
    }
    formatTraceDate(value) {
        return new Intl.DateTimeFormat('es-PE', {dateStyle: 'short', timeStyle: 'medium', timeZone: 'America/Lima'}).format(new Date(value));
    }
    traceLabel(value) {
        const labels = {COTIZACION: 'Cotización', VENTA: 'Venta', ACEPTACION: 'Aceptación del cliente',
            EVALUACION: 'Evaluación', RECIBIDA: 'Solicitud recibida', CONSULTA: 'Reglas consultadas',
            DECISION: 'Resultado de evaluación', APROBACION: 'Decisión de descuento', ESCALADO: 'Solicitud al dueño',
            DECISION_DUENO: 'Decisión del dueño', PLAZO_VENCIDO: 'Plazo vencido', REVALIDACION_VENTA: 'Revalidación para venta',
            HUMANO: 'Persona', SISTEMA: 'Sistema', AGENTE: 'Agente', draft: 'Borrador', sent: 'Enviada', sale: 'Venta confirmada', cancel: 'Cancelada',
            VALIDADA: 'Validada', CREADA: 'Creada', PRESENTADA: 'Presentada', CONFIRMADA: 'Confirmada', CANCELADA: 'Cancelada',
            REGISTRADA: 'Registrada', APROBADA: 'Aprobada', RECHAZADA: 'Rechazada', DESCUENTO_SIN_APROBACION: 'Descuento sin aprobación',
            DISPONIBILIDAD_PARCIAL: 'Disponibilidad parcial', SIN_DECISION: 'Sin decisión', COTIZACION_VENCIDA: 'Cotización vencida'};
        return labels[value] || value.replaceAll('_', ' ');
    }
    aprobar(encargo, numero) { return aprobarAccion(this, encargo, numero); }
    async send(elegido) {
        const text = (typeof elegido === 'string' ? elegido : this.state.message).trim();
        if (!text || this.state.sending || !this.state.data) { return; }
        this.state.message = '';
        this.state.messages.push({ id: Date.now(), role: 'user', text });
        this.state.sending = true;
        try {
            const r = await rpc('/mys/agent/chat', { message: text, conversation: this.state.conversation, agente: this.agente });
            this.state.conversation = r.conversation || this.state.conversation;
            if (r.sin_ia) {
                Object.assign(this.state.data.agent, {enabled: false, code: r.code, message: r.aviso});
                this.env.bus.trigger('MYS:AGENT_STATE', this.state.data.agent);
            }
            this.state.messages.push(mensajeAgente(r));
        } catch (e) {
            this.state.messages.push({ id: Date.now() + 1, role: 'error', text: e.data?.message || 'No se pudo contactar al agente. Reintente.' });
        } finally { this.state.sending = false; }
    }
    keydown(event) {
        if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); this.send(); }
    }
}
registry.category('actions').add('mys.workspace', MysWorkspace);
