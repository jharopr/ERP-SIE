/** @odoo-module **/
import { Component, onWillStart, useState } from '@odoo/owl';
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
    ['centro', 'Centro de Agentes IA', 'fa-comments-o', 'mys_erp.action_agent', TODOS, 'INTELIGENCIA ARTIFICIAL'],
    ['ops', 'Panel de operaciones', 'fa-tachometer', 'mys_erp.action_ops_panel', OPS, 'OPERACIONES Y FINANZAS'],
    ['exceptions', 'Excepciones', 'fa-exclamation-triangle', 'mys_erp.action_excepciones', OPS],
    ['purchases', 'Compras y comprobantes', 'fa-truck', 'mys_erp.action_compras_mys', ['COMPRAS', 'FINANZAS', 'GERENCIA']],
    ['replenish', 'Reposición inteligente', 'fa-refresh', 'mys_erp.action_reposicion', ['COMPRAS', 'GERENCIA']],
    ['warehouse', 'Almacén y ubicaciones', 'fa-archive', 'mys_erp.action_productos_abc', ['ALMACEN', 'COMPRAS', 'GERENCIA']],
    ['routes', 'Rutas de reparto', 'fa-map-marker', 'mys_erp.action_hojas_ruta', ['ALMACEN', 'GERENCIA']],
    ['maintenance', 'Equipos y mantenimiento', 'fa-wrench', 'mys_erp.action_equipos_mys', ['ALMACEN', 'COMPRAS', 'GERENCIA']],
    ['finance', 'Facturas, cobros y pagos', 'fa-money', 'mys_erp.action_facturas_clientes', ['FINANZAS', 'GERENCIA']],
    ['bank', 'Conciliación bancaria', 'fa-university', 'mys_erp.action_extractos', ['FINANZAS', 'GERENCIA']],
    ['books', 'Libros contables', 'fa-book', 'mys_erp.action_libros', ['FINANZAS', 'GERENCIA']],
];
const ROL_NOMBRE = {GERENCIA: 'Dueño / Gerencia', VENTAS: 'Vendedor', ALMACEN: 'Almacén y despacho', COMPRAS: 'Compras',
    FINANZAS: 'Contabilidad y finanzas'};

export class MysSidebar extends Component {
    static template = 'mys.Sidebar';
    static props = {};
    setup() {
        this.action = useService('action');
        this.notification = useService('notification');
        this.state = useState({ session: null, active: 'home', mobile: false });
        useBus(this.env.bus, 'MYS:NAVIGATE', ({ detail }) => { this.state.active = detail; });
        useBus(this.env.bus, 'MYS:ALERTAS', ({ detail }) => {
            if (this.state.session && detail) { this.state.session.alertas = detail; }
        });
        useBus(this.env.bus, 'MYS:AGENT_STATE', ({ detail }) => {
            if (this.state.session) { this.state.session.agent = detail; }
        });
        this.rolNombre = ROL_NOMBRE;
        onWillStart(async () => {
            try { this.state.session = await rpc('/mys/session'); } catch { /* Otros usuarios conservan el backend habitual. */ }
            this.avisarAlertas();
            const inicio = this.nav[0];
            if (inicio && this.state.session && !COM.includes(this.state.session.role)) { this.state.active = inicio[0]; }
        });
    }
    get nav() { return NAV.filter(n => this.state.session && n[4].includes(this.state.session.role)); }
    // Aviso interno al entrar: los agentes detectaron algo urgente para el rol de esta persona (una vez por sesión).
    avisarAlertas() {
        const a = this.state.session?.alertas;
        if (!a || !a.urgentes_nuevas || sessionStorage.getItem('mys_alertas_avisadas')) return;
        sessionStorage.setItem('mys_alertas_avisadas', '1');
        this.notification.add(a.primera + (a.urgentes_nuevas > 1 ? ` · y ${a.urgentes_nuevas - 1} urgente(s) más` : ''), {
            title: 'Tus agentes tienen alertas urgentes', type: 'danger', sticky: true,
            buttons: [{ name: 'Ver alertas', primary: true, onClick: () => {
                this.env.bus.trigger('MYS:NAVIGATE', 'centro');
                return this.action.doAction('mys_erp.action_agent', { additionalContext: { mys_abrir_alertas: true } });
            } }],
        });
    }
    async go(item) {
        this.env.bus.trigger('MYS:NAVIGATE', item[0]);
        this.state.mobile = false;
        await this.action.doAction(item[3]);
    }
}

WebClient.components = { ...WebClient.components, MysSidebar };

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
            ops: null,
            caso: null, motivo: '', libro: {tab: 'diario', desde: '', hasta: '', cuenta: '', producto: '', datos: null, cargando: false, abiertos: {}} });
        onWillStart(async () => {
            try {
                if (this.state.page === 'ops') { this.state.ops = await rpc('/mys/ops/panel'); }
                if (this.state.page === 'books') { await this.cargarLibro(); }
                if (this.state.page === 'case') { await this.cargarCaso(this.props.action.context?.mys_caso_id); }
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
        try {
            this.state.caso = await rpc('/mys/caso', {caso_id: id ? Number(id) : (this.state.caso?.caso?.id || null)});
            this.env.bus.trigger('MYS:CASO', this.state.caso.caso?.id);
        }
        catch (e) { this.state.error = e.data?.message || e.message; }
    }
    async accionCaso(accion, motivo) {
        this.state.error = '';
        try { this.state.caso = await rpc('/mys/caso', {caso_id: this.state.caso.caso.id, accion, motivo}); this.state.motivo = ''; }
        catch (e) { this.state.error = e.data?.message || e.message; await this.cargarCaso(); }
    }
    async solicitarAbastecimiento() {
        this.state.error = '';
        try { this.state.caso = await rpc('/mys/caso', {accion: 'solicitar_abastecimiento'}); this.env.bus.trigger('MYS:CASO', this.state.caso.caso?.id); }
        catch (e) { this.state.error = e.data?.message || e.message; }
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
    analizar() {
        return this.action.doAction('mys_erp.action_agent', {
            additionalContext: {mys_consulta_caso: this.state.caso.caso.id},
        });
    }
}
registry.category('actions').add('mys.workspace', MysWorkspace);
