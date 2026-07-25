/** @odoo-module **/
/*
  Robust Parent-Child widget for Odoo 19.
  - Uses ES modules imports recommended in Odoo 19.
  - Waits until container element is actually connected to the document to avoid "target is not a valid DOM element".
  - Defensive try/catch to prevent uncaught Owl lifecycle errors.
*/

import { Component, xml, mount, whenReady } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";

/* Simple debug log to confirm file load */
console.log('[pc-widget] loaded');

class ParentChildLines extends Component {
    static template = xml`
        <div class="o_parent_child_wrapper">
            <t t-if="!props.orderId">
                <div>Please open a Sale Order to view parent-child lines.</div>
            </t>
            <t t-foreach="state.lines" t-as="l" t-key="l.id">
                <t t-if="l.is_parent">
                    <div class="o-pc-parent-row">
                        <div><strong><t t-esc="l.name"/></strong>
                            <span t-if="l.product_id"> (<t t-esc="l.product_id[1]"/>)</span>
                        </div>
                        <div>
                            <a role="button" class="o-pc-add-child-btn" t-on-click.prevent="() => this.add_child(l.id)">➕ Add Product</a>
                        </div>
                    </div>
                </t>
                <t t-if="!l.is_parent">
                    <div class="o-pc-child-row">
                        <div>
                            <t t-esc="l.name"/>
                            <t t-if="l.product_id"> - <t t-esc="l.product_id[1]"/></t>
                            <span> — <t t-esc="l.product_uom_qty"/> x <t t-esc="l.price_unit"/></span>
                        </div>
                    </div>
                </t>
            </t>
        </div>
    `;

    constructor() {
        super(...arguments);
        this.lines = [];
    }

    async willStart() {
        try {
            await this._fetch_lines();
        } catch (err) {
            console.error('[pc-widget] willStart error', err);
            this.lines = [];
        }
    }

    async _fetch_lines() {
        const orderId = this.props.orderId;
        if (!orderId) { this.lines = []; return; }

        try {
            const lines = await rpc.query({
                model: 'sale.order.line',
                method: 'search_read',
                args: [[['order_id', '=', orderId]],
                       ['id', 'product_id', 'name', 'product_uom_qty', 'price_unit', 'is_parent', 'parent_line_id']],
            });

            const parentMap = {};
            const orphans = [];

            lines.forEach(l => { if (l.is_parent) parentMap[l.id] = Object.assign({}, l, { children: [] }); });
            lines.forEach(l => {
                if (!l.is_parent && l.parent_line_id && l.parent_line_id[0] && parentMap[l.parent_line_id[0]]) {
                    parentMap[l.parent_line_id[0]].children.push(l);
                } else if (!l.is_parent) {
                    orphans.push(l);
                }
            });

            const out = [];
            Object.keys(parentMap).forEach(pid => {
                out.push(parentMap[pid]);
                parentMap[pid].children.forEach(c => out.push(c));
            });
            orphans.forEach(o => out.push(o));
            this.lines = out;
        } catch (err) {
            console.error('[pc-widget] _fetch_lines RPC error', err);
            this.lines = [];
        }
    }

    async add_child(parent_id) {
        if (!this.props.orderId) return;
        try {
            const vals = {
                order_id: this.props.orderId,
                product_uom_qty: 1.0,
                is_parent: false,
                parent_line_id: parent_id,
            };
            await rpc.query({ model: 'sale.order.line', method: 'create', args: [vals] });
            await this._fetch_lines();
            this.render();
        } catch (err) {
            console.error('[pc-widget] add_child error', err);
        }
    }

    get state() { return { lines: this.lines }; }
}

/* Helpers */

function isElementConnected(el) {
    // Element exists and attached to document
    return !!el && el.nodeType === 1 && el.isConnected;
}

function detectOrderIdFromContainer(el) {
    const form = el && el.closest ? el.closest('.o_form_view') : null;
    if (form) {
        const dataId = form.getAttribute('data-id') || form.dataset.recordId || form.dataset.id;
        if (dataId) {
            const parsed = parseInt(dataId, 10);
            if (!Number.isNaN(parsed)) return parsed;
        }
    }
    const m = window.location.search.match(/id=(\d+)/);
    if (m) return parseInt(m[1], 10);
    return null;
}

// wait until the element is connected (max timeout ms)
function waitForConnected(el, timeout = 2000) {
    return new Promise((resolve) => {
        if (isElementConnected(el)) return resolve(true);
        const interval = 50;
        let elapsed = 0;
        const t = setInterval(() => {
            elapsed += interval;
            if (isElementConnected(el)) {
                clearInterval(t);
                return resolve(true);
            }
            if (elapsed >= timeout) {
                clearInterval(t);
                return resolve(false);
            }
        }, interval);
    });
}

async function mountSingleContainer(el) {
    try {
        if (!el) return;
        // avoid double mount
        if (el.dataset.pcMounted === '1') return;

        const connected = await waitForConnected(el, 2000);
        if (!connected) {
            console.warn('[pc-widget] mount skipped: container not connected to document', el);
            return;
        }

        const orderId = detectOrderIdFromContainer(el);

        // Use class + options signature for mount to avoid "C is not a constructor"
        mount(ParentChildLines, { target: el, props: { orderId } });
        el.dataset.pcMounted = '1';
        console.log('[pc-widget] mounted on', el, 'orderId=', orderId);
    } catch (err) {
        console.error('[pc-widget] mountSingleContainer error', err, el);
    }
}

function mountAllContainers() {
    const nodes = Array.from(document.querySelectorAll('.o_parent_child_container'));
    nodes.forEach(el => {
        // schedule microtask mount to avoid racing with DOM modifications
        Promise.resolve().then(() => mountSingleContainer(el));
    });
}

/* Start when ready and observe DOM changes */
whenReady(() => {
    try {
        mountAllContainers();
        const mo = new MutationObserver(() => {
            // debounce via microtask
            Promise.resolve().then(() => mountAllContainers());
        });
        mo.observe(document.body, { childList: true, subtree: true });
    } catch (err) {
        console.error('[pc-widget] whenReady error', err);
    }
});
