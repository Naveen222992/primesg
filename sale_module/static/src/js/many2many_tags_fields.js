/** @odoo-module */
import { useService } from "@web/core/utils/hooks";
import { Many2ManyTagsField, Many2ManyTagsFieldColorEditable } from "@web/views/fields/many2many_tags/many2many_tags_field";
import { patch } from "@web/core/utils/patch";

function patchClickableTags(Component) {
    patch(Component.prototype, {
        setup() {
            super.setup();
            this.action = useService("action");
        },
        getTagProps(record) {
            const props = super.getTagProps(record);
            return {
                ...props,
                onClick: (ev) => {
                    ev.stopPropagation();
                    ev.preventDefault();
                    this.action.doAction({
                        type: "ir.actions.act_window",
                        res_model: this.relation,
                        res_id: record.resId,
                        views: [[false, "form"]],
                        target: "current",
                    });
                },
            };
        },
    });
}

patchClickableTags(Many2ManyTagsField);
patchClickableTags(Many2ManyTagsFieldColorEditable);