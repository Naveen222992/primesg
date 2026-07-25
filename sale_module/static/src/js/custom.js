/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

export class LinkWiseNotificationListener extends Component {
    static template = "custom_linkwise.LinkWiseNotificationListener";

    setup() {
        this.bus = useService("bus_service");
        this.notification = useService("notification");
        this.action = useService("action");

        console.log("LinkWiseNotificationListener Loaded...");

        // Subscribe to notification channel
        this.bus.subscribe("gom_channel", (payload) => {
            console.log("Received GOM notification:", payload);

            if (payload && payload.type) {
                this.handleNotification(payload);
            }
        });
    }

    /**
     * Handle different types of notifications
     * @param {Object} payload - Notification payload
     */
    handleNotification(payload) {
        const notificationConfig = {
            'crm_approval_notification': {
                type: 'info',
            },
            'crm_lead_assigned': {
                type: 'success',
            },
            'crm_lead_approved': {
                type: 'success',
            },
            'crm_lead_rejected': {
                type: 'warning',
            },
            'sale_department_approval': {
                type: 'info',
            },
            'sale_top_management_approval': {
                type: 'info',
            }
        };

        const config = notificationConfig[payload.type] || {
            type: 'info',
        };

        // ✅ Critical: Store the close function returned by notification.add()
        const closeNotification = this.notification.add(payload.message, {
            type: config.type,
            title: config.title,
            sticky: true,
            buttons: [
                {
                    name: "View",
                    primary: true,
                    onClick: () => {
                        // 1. Open the form
                        this.openForm(payload.record_id, payload.model);
                        // 2. Close the notification
                        closeNotification();
                    },
                },
            ],
        });
    }

    /**
     * Open the form view for the specified record
     * @param {number} recordId - The ID of the record to open
     * @param {string} model - The model name (e.g., 'crm.lead')
     */
    openForm(recordId, model) {
        if (!recordId || !model) {
            console.error("Missing record_id or model in notification payload");
            return;
        }

        const modelDisplayNames = {
            'crm.lead': 'Lead',
            'hr.attendance': 'Attendance',
            'sale.order': 'Sale Order',
        };

        const displayName = modelDisplayNames[model] || model;

        this.action.doAction({
            type: "ir.actions.act_window",
            name: displayName,
            res_model: model,
            res_id: recordId,
            views: [[false, "form"]],
            view_mode: "form",
            target: "current",
        });
    }
}

LinkWiseNotificationListener.template = "custom_linkwise.LinkWiseNotificationListener";

// Register in Systray
registry.category("systray").add("LinkWiseNotificationListener", {
    Component: LinkWiseNotificationListener,
});