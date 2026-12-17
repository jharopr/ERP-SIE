/** @odoo-module **/
import { Component, onWillStart, useState, useRef, onPatched, onMounted, markup } from '@odoo/owl';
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
function esTabla(lineas, i) {
    return /^\s*\|.*\|\s*$/.test(lineas[i]) && i + 1 < lineas.length && /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(lineas[i + 1]);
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
            while (i < lineas.length && /^\s*\|.*\|\s*$/.test(lineas[i])) {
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
        lema: 'Relaciono comprobantes, impuestos, saldos y movimientos registrados',
        modulos: 'Facturación, cobros, pagos, bancos y contabilidad' },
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
            chat.messages.push({id:id+1, role:r.ok ? 'agent' : 'error', text:r.message, fuentes:r.fuentes, fecha:new Date().toLocaleString("es-PE", {dateStyle:"short", timeStyle:"short"})});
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

const AGENTE_DEL_ROL = {COMPRAS:'operaciones', ALMACEN:'logistica', FINANZAS:'finanzas', VENTAS:'comercial', GERENCIA:'ceo'};
const SEVERIDADES = [['urgente', 'Urgentes', 'fa-exclamation-circle'], ['aviso', 'Avisos', 'fa-exclamation-triangle'],
    ['info', 'Informativas', 'fa-info-circle']];

class Centro extends Chat {
    static template = 'mys.Centro';
    static props = ['*'];
    setup() {
        super.setup();
        this.SEVERIDADES = SEVERIDADES;
        // Panel de alertas dentro del Centro: se abre con la campana de la cabecera.
        this.alertas = useState({abierto:false, cargando:false, items:[], resumen:null, resueltas:0, hoy:'', filtro:'todas'});
    }
    async cargarAlertas() {
        this.alertas.cargando = true;
        try {
            const r = await this.orm.call('mys.alerta', 'panel', []);
            Object.assign(this.alertas, {items:r.alertas, resumen:r.resumen, resueltas:r.resueltas_7d, hoy:r.hoy});
            this.env.bus.trigger('MYS:ALERTAS', r.resumen);
        } catch { /* sin rol MYS: no hay alertas */ } finally {
            this.alertas.cargando = false;
        }
    }
    async abrirAlertas() {
        this.alertas.abierto = !this.alertas.abierto;
        if (this.alertas.abierto) await this.cargarAlertas();
    }
    get alertasVisibles() {
        const f = this.alertas.filtro;
        return this.alertas.items.filter(a => f === 'todas' || (f === 'nuevas' ? !a.leida : a.severidad === f));
    }
    // ---- dashboard: todo se calcula de las alertas activas del usuario
    get tablero() {
        const items = this.alertas.items;
        const fecha = s => { const [d, m, y] = s.split('/'); return new Date(+y, m - 1, +d); };
        const hoy = this.alertas.hoy ? fecha(this.alertas.hoy) : new Date();
        const en7 = new Date(hoy); en7.setDate(en7.getDate() + 7);
        const conFecha = items.filter(a => a.fecha_limite).map(a => ({...a, f:fecha(a.fecha_limite)}));
        const proximas = conFecha.filter(a => a.f <= en7).sort((x, y) => x.f - y.f);
        const porAgente = {};
        for (const a of items) porAgente[a.agente_nombre] = (porAgente[a.agente_nombre] || 0) + 1;
        const agentes = Object.entries(porAgente).sort((x, y) => y[1] - x[1]);
        const max = Math.max(1, ...agentes.map(a => a[1]));
        const total = Math.max(1, items.length);
        return {
            activas: items.length,
            urgentes: items.filter(a => a.severidad === 'urgente').length,
            nuevas: items.filter(a => !a.leida).length,
            proximas: proximas.slice(0, 6), vencen7: proximas.length,
            vencidas: conFecha.filter(a => a.f < hoy).length,
            agentes: agentes.map(([nombre, n]) => ({nombre, n, pct: Math.round(n / max * 100)})),
            severidad: SEVERIDADES.map(([k, nombre, icono]) => {
                const n = items.filter(a => a.severidad === k).length;
                return {k, nombre, icono, n, pct: n / total * 100};
            }),
        };
    }
    diasHasta(fechaTexto) {
        const [d, m, y] = fechaTexto.split('/');
        const [hd, hm, hy] = (this.alertas.hoy || fechaTexto).split('/');
        const dias = Math.round((new Date(+y, m - 1, +d) - new Date(+hy, hm - 1, +hd)) / 86400000);
        return dias < 0 ? `vencida hace ${-dias} d` : dias === 0 ? 'hoy' : dias === 1 ? 'mañana' : `en ${dias} días`;
    }
    async marcarLeida(a) {
        if (a.leida) return;
        a.leida = true;
        try { await this.orm.call('mys.alerta', 'action_marcar_leida', [[a.id]]); } catch { /* solo lectura */ }
        if (this.alertas.resumen) this.alertas.resumen.nuevas = Math.max(0, this.alertas.resumen.nuevas - 1);
        this.env.bus.trigger('MYS:ALERTAS', this.alertas.resumen);
    }
    async marcarTodas() {
        const resumen = await this.orm.call('mys.alerta', 'marcar_todas_leidas', []);
        for (const a of this.alertas.items) a.leida = true;
        this.alertas.resumen = resumen;
        this.env.bus.trigger('MYS:ALERTAS', resumen);
    }
    async preguntarAlerta(a) {
        await this.marcarLeida(a);
        const destino = a.agente === 'orquestador' ? AGENTE_DEL_ROL[a.rol] : a.agente;
        this.alertas.abierto = false;
        if (this.disponibles.includes(destino) && destino !== this.clave) await this.elegir(destino);
        this.usarCaso(a.pregunta);
    }
    async abrirDocumentoAlerta(a) {
        const accion = await this.orm.call('mys.alerta', 'action_abrir_documento', [[a.id]]);
        if (accion) return this.action.doAction(accion);
    }
    async inicio() {
        const expandir = this.state.expandir;
        this.env.bus.trigger('MYS:NAVIGATE', 'centro');
        this.state.expandir = null;
        this.state.elegido = expandir || this.disponibles[0];
        this.cargarAlertas();
        if (this.props.action.context?.mys_abrir_alertas) this.alertas.abierto = true;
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
    async usarAlerta(a) {
        if (!a.leida) {
            a.leida = true;
            try { await this.orm.call('mys.alerta', 'action_marcar_leida', [[a.id]]); } catch { /* solo marca lectura */ }
        }
        this.usarCaso(a.pregunta);
    }
    verAlertas() {
        if (this.alertas) { this.alertas.abierto = true; return this.cargarAlertas(); }
        return this.action.doAction('mys_erp.action_alertas');
    }
    verListaAlertas() { return this.action.doAction('mys_erp.action_alertas'); }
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
