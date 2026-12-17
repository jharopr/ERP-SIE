/** @odoo-module **/
import { Component, onWillStart, useState, useRef, onPatched, onMounted } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { rpc } from '@web/core/network/rpc';
import { useBus, useService } from '@web/core/utils/hooks';
import { WebClient } from '@web/webclient/webclient';

const AGENTES = {
    ceo: { corto: 'CEO', rol: 'GERENCIA', icono: 'fa-line-chart', color: '#986218',
        lema: 'Relaciono los documentos de cada área para identificar bloqueos y responsables',
        modulos: 'Ventas, compras, entregas, facturación y cobros' },
    comercial: { corto: 'Comercial', rol: 'VENTAS', icono: 'fa-handshake-o', color: '#2662ad',
        lema: 'Reviso pedidos, precios, disponibilidad y condiciones de venta',
        modulos: 'CRM, clientes, cotizaciones, descuentos y ventas' },
    operaciones: { corto: 'Operaciones', rol: 'COMPRAS', icono: 'fa-cogs', color: '#b95017',
        lema: 'Explico qué reponer, los plazos de compra y las diferencias de recepción',
        modulos: 'Compras, proveedores, reposición y mantenimiento' },
    logistica: { corto: 'Logística', rol: 'ALMACEN', icono: 'fa-truck', color: '#16745e',
        lema: 'Reviso existencias, reservas, recepciones, rutas y entregas',
        modulos: 'Inventario, almacén, lotes, despacho y distribución' },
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
        return msg.text.replace(/^#{1,6}\s+/gm, '').replace(/\*\*(.+?)\*\*/g, '$1').replace(/\x60([^\x60]+)\x60/g, '$1');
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

class Centro extends Chat {
    static template = 'mys.Centro';
    static props = ['*'];
    async inicio() {
        const expandir = this.state.expandir;
        this.env.bus.trigger('MYS:NAVIGATE', 'centro');
        this.state.expandir = null;
        this.state.elegido = expandir || this.disponibles[0];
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
