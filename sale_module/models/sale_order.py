# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from datetime import datetime, timedelta
from odoo.exceptions import ValidationError, UserError
import logging

_logger = logging.getLogger(__name__)

class SaleOrder(models.Model):
    _name= 'sale.order'
    _inherit = ['sale.order', 'gst.mixin']

    quote_type = fields.Selection([('parts', 'Parts Quote'), ('repair', 'Repair Quote'),('loan', 'Loan Quote')], string='Quote Type')
    po_number = fields.Char(string='PO Ref.')
    remit_payment = fields.Char(string='Account Details')
    bank_id = fields.Many2one('res.partner.bank', string="Bank Account",)
    contact_id = fields.Many2one('res.partner', string='Contact Name', domain="[('parent_id', '=', partner_id), ('type', '=', 'contact')]")
    quotation_id = fields.Many2one('sale.order', string="Quotation No.", readonly=True)
    # domain = lambda self: [('partner_id', '=', self.env.company.partner_id.id)]
    rfq = fields.Char(string="RFQ")
    po_ref = fields.Char(string="PO Ref")
    is_create_sale_order = fields.Boolean(string="Is Sale Order", default=False, tracking=True)
    street = fields.Char(string="Street", tracking=True)
    street2 = fields.Char(string="Street2", tracking=True)
    city = fields.Char(string="City", tracking=True)

    state_id = fields.Many2one(
        'res.country.state',
        string="State",
        tracking=True
    )

    zip = fields.Char(string="ZIP", tracking=True)

    country_id = fields.Many2one(
        'res.country',
        string="Country",
        tracking=True
    )
    is_sale_order_cancel = fields.Boolean(string="Sale Order Cancelled",default=False, copy=False)
    is_quotation_cancel = fields.Boolean(string="Quotation Cancelled",default=False,copy=False)

    # Expose as a direct field so the JS evaluator can access it
    ship_partner_id = fields.Many2one(
        'res.partner',
        related='partner_id.ship_partner_id',
        string='Ship Partner',
        store=False,
    )

    partner_shipping_id = fields.Many2one(
        'res.partner',
        string='Partner Shipping',
        related='partner_id.ship_partner_id',
        readonly=False,
        domain="['|','|',('id','=',ship_partner_id),('id','=',partner_id),'&',('parent_id','=',partner_id),('type','=','delivery')]"
    )
    partner_shipping_street = fields.Char(string="Street", tracking=True)
    partner_shipping_street2 = fields.Char(string="Street2", tracking=True)
    partner_shipping_city = fields.Char(string="City", tracking=True)
    partner_shipping_state_id = fields.Many2one( 'res.country.state', string="State",tracking=True)
    partner_shipping_zip = fields.Char(string="ZIP", tracking=True)
    partner_shipping_country_id = fields.Many2one('res.country',string="Country",tracking=True)
    text1 = fields.Char(string="Text 1")
    text2 = fields.Char(string="Text 2")
    currency_id = fields.Many2one(
        'res.currency',
        string="Currency",
        default=lambda self: self.env.company.currency_id,
        required=True
    )
    delivery_carrier_ids = fields.Many2many(related="partner_id.delivery_carrier_ids"
,        string='Ship Via'
    )
    carrier_id = fields.Many2one('delivery.carrier', string="Ship Via",
                                 domain="[('id', 'in', delivery_carrier_ids)]",
                                 help="Fill this field if you plan to invoice the shipping based on picking.")
    is_create_direct_so = fields.Boolean(string="Create Direct SO",default=False, copy=False)
    loan_note = fields.Text(
        string="Loan Note",
        default="Beyond return date, daily late penalty rate will be chargeable."
    )

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.partner_id:
            child_contacts = self.env['res.partner'].search([
                ('parent_id', '=', self.partner_id.id)
            ], order='id ASC', limit=1)
            if child_contacts:
                self.contact_id = child_contacts[0]
            else:
                self.contact_id = False
        else:
            self.contact_id = False

    @api.onchange('partner_id')
    def _onchange_partner_id_copy_company_details(self):
        for rec in self:
            partner = rec.partner_id
            if partner:
                rec.street = partner.street
                rec.street2 = partner.street2
                rec.city = partner.city
                rec.state_id = partner.state_id
                rec.zip = partner.zip
                rec.country_id = partner.country_id
            else:
                rec.street = False
                rec.street2 = False
                rec.city = False
                rec.state_id = False
                rec.zip = False
                rec.country_id = False

    def action_confirm(self):
        return super(SaleOrder,self.with_context(skip_auto_picking=True)).action_confirm()

    def action_create_picking_manual(self):

        for order in self:

            if order.state != 'sale':
                raise UserError(_("Order must be confirmed first"))

            lines = order.order_line.filtered(
                lambda l:
                l.product_id
            )

            if not lines:
                raise UserError(_("No valid order lines to create picking"))

            # create picking
            lines.with_context(
                create_picking_manual=True
            )._action_launch_stock_rule()

            # update address
            for picking in order.picking_ids:
                picking.street = order.partner_shipping_street
                picking.street2 = order.partner_shipping_street2
                picking.city = order.partner_shipping_city
                picking.state_id = order.partner_shipping_state_id
                picking.zip = order.partner_shipping_zip
                picking.country_id = order.partner_shipping_country_id

            # -----------------------------
            # 🔔 SEND INVENTORY NOTIFICATION
            # -----------------------------

            inventory_group = self.env.ref(
                'stock.group_stock_manager', raise_if_not_found=False
            )

            if not inventory_group:
                return

            inventory_users = inventory_group.user_ids.filtered(lambda u: u.active)

            order_name = order.name
            user_name = self.env.user.name
            date_formatted = datetime.now().strftime('%d-%m-%Y %H:%M')

            message_for_inventory = _(
                "Picking Slip Created\n\n"
                "Sale Order: %s\n"
                "Created By: %s\n"
                "Date: %s\n\n"
                "Please check the inventory operation."
            ) % (
                                        order_name,
                                        user_name,
                                        date_formatted,
                                    )

            chatter_message = _(
                "✔ Picking created from Sale Order %s by %s"
            ) % (order_name, user_name)

            # 🔔 Send Bus Notification
            for picking in order.picking_ids:

                for user in inventory_users:
                    self.env['bus.bus']._sendone(
                        user.partner_id,
                        "gom_channel",
                        {
                            "type": "inventory_picking_notification",
                            "message": message_for_inventory,
                            "record_id": picking.id,
                            "model": "stock.picking",
                        }
                    )

            # 💬 Post chatter message
            order.message_post(
                body=chatter_message,
                message_type="notification",
                subtype_xmlid="mail.mt_note",
            )

    @api.onchange('partner_shipping_id')
    def _onchange_partner_shipping_id(self):
        for rec in self:
            partner = rec.partner_shipping_id
            if partner:
                rec.partner_shipping_street = partner.street
                rec.partner_shipping_street2 = partner.street2
                rec.partner_shipping_city = partner.city
                rec.partner_shipping_state_id = partner.state_id
                rec.partner_shipping_zip = partner.zip
                rec.partner_shipping_country_id = partner.country_id
            else:
                rec.partner_shipping_street = False
                rec.partner_shipping_street2 = False
                rec.partner_shipping_city = False
                rec.partner_shipping_state_id = False
                rec.partner_shipping_zip = False
                rec.partner_shipping_country_id = False

    def action_cancel(self):
        for order in self:
            if order.state in ('draft', 'sent'):
                order.is_quotation_cancel = True

            # Purchase Order Cancel
            if order.state in ('sale'):
                order.is_sale_order_cancel = True

    @api.model_create_multi
    def create(self, vals_list):

        currency_map = []

        # =====================================
        # CHECK DIRECT SO CONTEXT
        # =====================================
        is_direct_so = self.env.context.get(
            'default_is_create_direct_so'
        )

        for vals in vals_list:

            currency_map.append(
                vals.get('currency_id')
            )

            if vals.get("name", _("New")) == _("New"):

                seq_date = False

                if vals.get("date_order"):
                    seq_date = fields.Datetime.context_timestamp(
                        self,
                        fields.Datetime.to_datetime(
                            vals["date_order"]
                        )
                    )

                # =================================
                # DIRECT SALE ORDER
                # =================================
                if is_direct_so:

                    sequence_code = 'sale.order.parts'

                    if vals.get('quote_type') == 'repair':
                        sequence_code = 'sale.order.repair'

                    elif vals.get('quote_type') == 'loan':
                        sequence_code = 'sale.order.loan'

                # =================================
                # QUOTATION
                # =================================
                else:

                    sequence_code = 'sale.quote.parts'

                    if vals.get('quote_type') == 'repair':
                        sequence_code = 'sale.quote.repair'

                    elif vals.get('quote_type') == 'loan':
                        sequence_code = 'sale.quote.loan'

                vals["name"] = self.env[
                                   "ir.sequence"
                               ].with_company(
                    vals.get("company_id")
                    or self.env.company.id
                ).next_by_code(
                    sequence_code,
                    sequence_date=seq_date
                ) or _("New")

        orders = super().create(vals_list)

        for order, currency_id in zip(
                orders,
                currency_map
        ):

            # Currency
            if currency_id:

                order.currency_id = currency_id

            elif order.pricelist_id:

                order.currency_id = (
                    order.pricelist_id.currency_id.id
                )

            if is_direct_so:

                if order.state in ['draft', 'sent']:
                    order.action_confirm()

        return orders

    @api.onchange('company_id')
    def _onchange_company_gst(self):
        if not self.company_id or not self.company_id.country_id:
            self.gst_percent = '0'
            return

        country_code = self.company_id.country_id.code

        if country_code == 'SG':
            self.gst_percent = '9'
        elif country_code == 'AE':
            self.gst_percent = '5'
        elif country_code == 'US':
            self.gst_percent = '12'
        else:
            self.gst_percent = '0'

    @api.model
    def _prepare_invoice(self):
        res = super()._prepare_invoice()
        res.update({
            'gst_percent': self.gst_percent,
            'gst_amount': self.gst_amount,
            'amount_subtotal': self.amount_subtotal,
            'misc_charges': self.misc_charges,
            'freight_charges': self.freight_charges,
            'aog_charges': self.aog_charges,
        })
        return res

    # def action_confirm_quotation(self):
    #     new_order = self.copy({
    #         'state': 'draft',
    #         'quotation_id': self.id,
    #     })
    #     new_order.action_confirm()
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'res_model': 'sale.order',
    #         'view_mode': 'form',
    #         'res_id': new_order.id,
    #         'target': 'current',
    #     }

    def action_confirm_quotation(self):

        self.is_create_sale_order = True

        # -------------------------
        # SEQUENCE BASED ON TYPE
        # -------------------------
        sequence_code = 'sale.order.parts'

        if self.quote_type == 'repair':
            sequence_code = 'sale.order.repair'

        elif self.quote_type == 'loan':
            sequence_code = 'sale.order.loan'

        name = self.env['ir.sequence'].next_by_code(
            sequence_code
        )

        new_order = self.with_context(
            default_currency_id=self.currency_id.id
        ).copy({
            'name': name,
            'state': 'draft',
            'origin': self.name,
            'quotation_id': self.id,
        })

        new_order.currency_id = self.currency_id.id

        new_order.action_confirm()

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'view_mode': 'form',
            'res_id': new_order.id,
            'target': 'current',
        }

    def action_view_quotation(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'view_mode': 'form',
            'res_id': self.quotation_id.id,
            'target': 'current',
        }

    @api.depends('order_line.price_subtotal', 'amount_subtotal', 'gst_amount')
    def _compute_amounts(self):
        for order in self:
            subtotal = sum(order.order_line.mapped('price_subtotal'))

            tax_total = 0.0
            for line in order.order_line:
                if line.tax_ids:
                    taxes = line.tax_ids.compute_all(
                        line.price_subtotal,
                        currency=order.currency_id,
                        quantity=1.0,
                        product=line.product_id,
                        partner=order.partner_id,
                    )
                    tax_total += sum(t['amount'] for t in taxes['taxes'])

            order.amount_untaxed = subtotal
            order.amount_tax = tax_total
            order.amount_total = order.amount_subtotal + order.gst_amount
            print("\n\n\n\n\n\n\n\n\n>>>>>>>>>>>>>>>>>>>>>>>>", order.amount_total)

    @api.onchange('commitment_date', 'expected_date')
    def _onchange_commitment_date(self):
        # ❌ Remove warning completely
        return


class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = 'sale.advance.payment.inv'

    def _prepare_down_payment_invoice_values(self, order, so_lines):

        """
        Extend down payment invoice creation to copy
        billing and shipping address from Sale Order
        into Invoice (account.move).

        NOTE:
        - Billing address fields exist by default on account.move
        - Shipping address fields MUST be custom fields
        """

        # Call super to get default invoice values
        vals = super()._prepare_down_payment_invoice_values(order, so_lines)
        print("\n\n\n\n\n\n\n\nVals is....", vals)

        # # -------------------------------
        # # Billing Address (Invoice Partner)
        # # -------------------------------
        # partner_invoice = order.partner_invoice_id
        #
        # vals.update({
        #     'street': partner_invoice.street,
        #     'street2': partner_invoice.street2,
        #     'city': partner_invoice.city,
        #     'state_id': partner_invoice.state_id.id
        #         if partner_invoice.state_id else False,
        #     'zip': partner_invoice.zip,
        #     'country_id': partner_invoice.country_id.id
        #         if partner_invoice.country_id else False,
        # })
        #
        # # -------------------------------
        # # Shipping Address (Delivery Partner)
        # # These fields MUST exist on account.move
        # # -------------------------------
        # partner_shipping = order.partner_shipping_id
        #
        # if partner_shipping:
        #     vals.update({
        #         'partner_shipping_street': partner_shipping.street,
        #         'partner_shipping_street2': partner_shipping.street2,
        #         'partner_shipping_city': partner_shipping.city,
        #         'partner_shipping_state_id': partner_shipping.state_id.id
        #             if partner_shipping.state_id else False,
        #         'partner_shipping_zip': partner_shipping.zip,
        #         'partner_shipping_country_id': partner_shipping.country_id.id
        #             if partner_shipping.country_id else False,
        #     })

        return vals

    def _create_invoices(self, sale_orders):
        invoices = super()._create_invoices(sale_orders)
        print("\n\n\n\n\n\n\n\n\n<><><><><><><><", invoices)
        for invoice in invoices:
            sale_order = False
            if invoice.invoice_line_ids:
                sale_lines = invoice.invoice_line_ids[0].sale_line_ids
                if sale_lines:
                    sale_order = sale_lines.order_id

            if sale_order:
                if sale_order.currency_id:
                    invoice.currency_id = sale_order.currency_id.id
                if sale_order.contact_id:
                    invoice.contact_id = sale_order.contact_id.id
                if sale_order.carrier_id:
                    invoice.carrier_id = sale_order.carrier_id.id

                # =====================================
                # LINK ONLY ONE UN-INVOICED DONE PICKING
                # =====================================
                print("\n\n\nsale order is...", sale_order)
                print("\n\n\nsale order is...", sale_order.picking_ids)
                picking = sale_order.picking_ids.filtered(
                    lambda p: p.state == 'done' and not p.invoice_id
                )[:1]
                print("\n\n\n\n\n\n\n\n\n\n\n\n>>>>>>>>>>>>>pickingpicking", picking)

                if picking:
                    invoice.picking_id = picking.id
                    print("\n\n\n\n\n\n\n\n\n>>>>>>>>>>>>>>>>", invoice.picking_id)
                    picking.invoice_id = invoice.id
                    print("\n\n\n\n\n\n\n\n\n>>>>>>>>>>>>>>>>===========", invoice.invoice_id)

        return invoices