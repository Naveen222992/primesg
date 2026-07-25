/** @troxia-module **/
import { patch } from "@web/core/utils/patch";
import { FormController } from "@web/views/form/form_controller";
import { Record } from "@web/model/relational_model/record";

patch(FormController.prototype, {
    setup() {
        super.setup();
//        this.model.config.mode = "readonly";
        console.log("FormController setup ---", this.model.config.resModel);
    },
    edit(params) {
        if (this.canEdit && this.model.config.mode === "readonly") {
            this.model.config.mode = "edit";
            this.model.load().then(() => {
                this.render(true);
            });
        }
    },
    async saveAndClose() {
        const res = await this.save({ savebtn: true });
        if (res) {
            this.model.config.mode = "readonly";
        }
    },
    async discardAndClose() {
        await this.discard();
        this.model.config.mode = "readonly";
    },
});

patch(Record.prototype, {
    async save(options) {
        const isDirty = await this.isDirty(false);
        return super.save(...arguments);
    },

    async isDirty(changeMode = true) {
        const res = await super.isDirty(...arguments);
        if (!res && changeMode) {
            this.model.config.mode = "readonly";
        }
        return res;
    },
});
