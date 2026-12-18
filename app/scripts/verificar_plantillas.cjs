/* Prueba de componentes en DOM simulado, con la misma biblioteca Owl de Odoo instalado.
 * Preparación: npm install --prefix .test-runs/owl jsdom@26.1.0 --ignore-scripts
 * No controla navegadores ni necesita credenciales.
 */
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const { JSDOM } = require(path.join(root, '.test-runs/owl/node_modules/jsdom'));
const dom = new JSDOM('<html><body><div id="app"></div></body></html>', { runScripts: 'dangerously', pretendToBeVisual: true });
const w = dom.window;
w.HTMLElement.prototype.scrollIntoView = function () {};
w.eval(execFileSync('docker', ['compose', 'exec', '-T', 'odoo', 'cat', '/usr/lib/python3/dist-packages/odoo/addons/web/static/lib/owl/owl.js'], { cwd: root }).toString());
Object.assign(w, w.owl);
const counts = {contacts: 8, leads: 6, opportunities: 5, products: 50, quotes: 9, sales: 2, evaluations: 1, decisions: 1};
const agent = {enabled: true, code: 'HABILITADO', message: 'API key verificada.'};
const calls = [];
w.rpc = async (route, data) => {
    calls.push({route, data});
    if (route === '/mys/session') return {name: 'Vendedor demo', role: 'VENTAS', agent};
    if (route === '/mys/workspace') return {counts, agent, evaluations: []};
    if (route === '/mys/trace') return {eventos: [{event_id:'gateway-1', order_id:12, order_name:'S00012', version:1, customer:'Cliente de prueba', seller:'Vendedor 01', detail:'Motivo de prueba', code:'VALIDADA', event_type:'EVALUACION', interface_id:'I03', actor_id:'VEN-DEMO-01', actor_type:'HUMANO', occurred_at:'2026-11-11T10:00:00-05:00'}], orders:[{id:12, name:'S00012', version:1, state:'sent', customer:'Cliente de prueba'}], options:{customers:[{id:5,name:'Cliente de prueba'}],sellers:[{id:6,name:'Vendedor 01'}],versions:[1,2],types:['EVALUACION'],actors:['VEN-DEMO-01']}};
    if (route === '/mys/agent/centro') return {tarjetas:[], historial:[], documentos:[], excepciones:[], pasos:[], sugerencia:'Revisar '+data.agente};
    if (route === '/mys/agent/chat') return {ok:true, message:'Respuesta de prueba', conversation:'a'.repeat(32)};
    throw Error('Ruta inesperada: '+route);
};
const services = {};
w.useService = name => services[name] || ({doAction: a => calls.push({action:a})});
w.useBus = () => {};
w.registry = {category: key => ({add: (name, entry) => { if (key === 'services') services[name] = entry.start(); }})};
w.WebClient = class {};
const dir = path.join(root, 'odoo/addons/mys_erp/static/src');
const source = fs.readFileSync(path.join(dir, 'sistema.js'), 'utf8').replace(/^import .*\r?\n/gm, '').replace(/export class/g, 'class');
w.eval(source + '\nwindow.MysWorkspace = MysWorkspace; window.MysSidebar = MysSidebar;');
w.eval(fs.readFileSync(path.join(dir,'centro.js'),'utf8').replace(/^import .*\r?\n/gm,'') + '\nwindow.Centro = Centro;');
const xml = new w.DOMParser().parseFromString(fs.readFileSync(path.join(dir, 'sistema.xml'), 'utf8'), 'text/xml');
assert.equal(xml.querySelector('parsererror'), null, 'XML válido');
const serializer = new w.XMLSerializer();
const centro = new w.DOMParser().parseFromString(fs.readFileSync(path.join(dir,'centro.xml'),'utf8'), 'text/xml');
assert.equal(centro.querySelector('parsererror'), null);
const templates = '<templates>' + [...xml.documentElement.children, ...centro.documentElement.children].filter(n => !n.hasAttribute('t-inherit')).map(n => serializer.serializeToString(n)).join('') + '</templates>';
async function render(Component, props) {
    const target = w.document.querySelector('#app');
    const app = new w.owl.App(Component, {templates, props: props || {}, env:{bus:{trigger:()=>{}}}});
    const component = await app.mount(target);
    return {app, component, target};
}
(async () => {
    let r = await render(w.MysSidebar);
    assert.equal(r.target.querySelectorAll('nav button').length, 12);
    assert.match(r.target.textContent, /Cotizaciones[\s\S]*Ventas/);
    assert.match(r.target.textContent, /Contactos[\s\S]*CRM \/ Oportunidades[\s\S]*Inventario[\s\S]*Centro de Agentes IA/);
    assert.match(r.target.textContent, /Leads/);
    r.app.destroy();
    r = await render(w.MysWorkspace, {action:{params:{page:'home'}}});
    assert.equal(r.target.querySelectorAll('.mys_stats button').length, 7);
    assert.match(r.target.textContent, /50/);
    r.app.destroy();
    r = await render(w.Centro, {action:{context:{}}});
    assert.match(r.target.textContent, /Revisar comercial/);
    r.component.sugerir();
    assert.equal(r.component.chat.message, 'Revisar comercial');
    await r.component.send();
    await new Promise(resolve => w.requestAnimationFrame(() => w.requestAnimationFrame(resolve)));
    assert.match(r.target.textContent, /Respuesta de prueba/);
    assert(calls.some(c => c.route === '/mys/agent/chat'));
    r.app.destroy();
    r = await render(w.MysWorkspace, {action:{params:{page:'trace', correlation_id:'COR-TEST'}}});
    assert.match(r.target.textContent, /Validada/);
    assert.match(r.target.textContent, /S00012/);
    assert.match(r.target.textContent, /Motivo de prueba/);
    assert.equal(r.target.querySelectorAll('.mys_trace_filters select').length, 5);
    r.component.state.traceFilters.version = '2';
    await r.component.trace();
    assert(calls.some(c => c.route === '/mys/trace' && c.data.version === '2'));
    await r.component.resetTrace();
    assert.equal(r.component.state.traceFilters.version, '');
    assert.equal(r.component.state.query, '');
    r.app.destroy();
    Object.assign(agent, {enabled:false, code:'CUOTA_AGOTADA', message:'Sin cuota en el proveedor.'});
    r = await render(w.Centro, {action:{context:{}}});
    assert.equal(r.target.querySelector('.ia_chat form button').disabled, true);
    assert.match(r.target.textContent, /Sin cuota en el proveedor/);
    r.app.destroy();
    console.log('OWL: 12 accesos, cotizaciones y ventas separadas, 7 indicadores, chat, trazabilidad con filtros y motivos, y estado sin cuota correctos.');
    dom.window.close();
})().catch(e => {console.error(e); dom.window.close(); process.exitCode = 1;});
