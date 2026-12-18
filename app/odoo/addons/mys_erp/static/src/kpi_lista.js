/** @odoo-module **/
/* Franja de indicadores sobre las listas con muchos registros (Inventario, Almacén, Leads, Cotizaciones, Compras,
 * Facturas, Reposición y Excepciones). Aparece solo si la acción trae `mys_kpi` en el contexto; cada indicador filtra
 * la lista con su dominio y un segundo clic quita el filtro. */
import { patch } from "@web/core/utils/patch";
import { rpc } from "@web/core/network/rpc";
import { ListController } from "@web/views/list/list_controller";
import { onWillStart, useState } from "@odoo/owl";

patch(ListController.prototype, {
    setup() {
        super.setup(...arguments);
        const clave = this.props.context?.mys_kpi;
        this.mysKpi = useState({ clave: clave || false, items: [], activo: null });
        if (clave) {
            onWillStart(() => this.mysCargarKpis());
        }
    },
    async mysCargarKpis() {
        try {
            this.mysKpi.items = await rpc("/mys/kpis_lista", { clave: this.mysKpi.clave, modelo: this.props.resModel });
        } catch {
            this.mysKpi.items = [];
        }
    },
    mysAplicarKpi(k) {
        if (!k.dominio) {
            return;
        }
        const busqueda = this.env.searchModel;
        busqueda.clearQuery();
        if (this.mysKpi.activo === k.clave) {
            this.mysKpi.activo = null;
            return;
        }
        busqueda.createNewFilters([{ description: k.titulo, domain: k.dominio }]);
        this.mysKpi.activo = k.clave;
    },
});
