# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class PurchaseOrder(models.Model):
    _name= 'purchase.order'
    _inherit = ['purchase.order', 'gst.mixin']

    ship_via = fields.Char(string='Ship Via')
    ship_date = fields.Date(string='Ship Date')
    quote_ref = fields.Char(string='Quote Reference')
    carrier_id = fields.Many2one('delivery.carrier', string='Ship Via')
    is_purchase_order_cancel = fields.Boolean(string="Purchase Order Cancelled",default=False, copy=False)
    is_rfq_cancel = fields.Boolean(string="RFQ Cancelled",default=False,copy=False)
    street = fields.Char(string="Street", tracking=True)
    street2 = fields.Char(string="Street2", tracking=True)
    city = fields.Char(string="City", tracking=True)
    our_ref = fields.Char(string="Our Ref")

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

    ship_partner_id = fields.Many2one(
        'res.partner',
        string='Ship To',
        required=False,
        change_default=True,
        tracking=True,
        check_company=True,
        index=True,
        domain="[('parent_id', '=', partner_id), ('type', '=', 'delivery')]",
        help="Select the Vendor. You can search by Name, VAT, Email, or Internal Code."
    )

    ship_street = fields.Char(
        string="Street",
        tracking=True,
        default="11 Changi South Lane"
    )

    ship_street2 = fields.Char(
        string="Street2",
        tracking=True,
        default="#02-03 Onn Wah Building"
    )

    ship_city = fields.Char(
        string="City",
        tracking=True,
        default="Singapore"
    )

    ship_zip = fields.Char(
        string="ZIP",
        tracking=True,
        default="486154"
    )

    ship_state_id = fields.Many2one(
        'res.country.state',
        string="State",
        tracking=True
    )

    ship_country_id = fields.Many2one(
        'res.country',
        string="Country",
        tracking=True,
        default=lambda self: self.env.ref('base.sg').id
    )
    is_create_po = fields.Boolean()
    po_rfq_id = fields.Many2one('purchase.order', string="RFQ", tracking=True)
    text1 = fields.Char(string="Text 1")
    text2 = fields.Char(string="Text 2")
    is_create_direct_po = fields.Boolean()
    company_partner_id = fields.Many2one(
        'res.partner',
        string="Company Partner",
        related='company_id.partner_id',
        store=False,
    )
    partner_ship_partner_id = fields.Many2one(
        'res.partner',
        string="Ship Partner",
        related='partner_id.ship_partner_id',
        store=False,
    )

    # def button_confirm(self):
    #     res = super(PurchaseOrder, self).button_confirm()
    #
    #     for order in self:
    #
    #         # Remove default picking creation by Odoo
    #         for picking in order.picking_ids:
    #             if picking.state not in ['done', 'cancel']:
    #                 picking.move_ids.unlink()
    #                 picking.unlink()
    #
    #         # Create picking per line + Batch
    #         for line in order.order_line:
    #             if line.product_id and not line.display_type:
    #                 picking = self._create_picking_for_line(order, line)
    #                 if picking:
    #                     self._create_batch_for_picking(picking)
    #
    #     return res

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        company_partner = self.env.company.partner_id

        if company_partner:
            res.update({
                'ship_partner_id': company_partner.id,
                'ship_street': company_partner.street,
                'ship_street2': company_partner.street2,
                'ship_city': company_partner.city,
                'ship_state_id': company_partner.state_id.id,
                'ship_zip': company_partner.zip,
                'ship_country_id': company_partner.country_id.id,
            })

        return res

    def action_open_rfq(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Request for Quotation'),
            'res_model': 'purchase.order',
            'res_id': self.po_rfq_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def copy(self, default=None):
        default = dict(default or {})
        default["is_create_po"] = False
        return super().copy(default)

    def button_quotation_confirm(self):
        self.is_create_po = True
        name = self.env["ir.sequence"].next_by_code("purchase.order")
        new_order = self.copy({
            'name': name,
            'po_rfq_id': self.id,
        })
        for old_line, new_line in zip(self.order_line, new_order.order_line):
            new_line.tax_ids = False
        new_order.button_confirm()
        new_order.message_post(
            body=_("Purchase Order created"),
            message_type="notification",
            subtype_xmlid="mail.mt_note",
        )
        return {
            'name': _('Purchase Order'),
            'type': 'ir.actions.act_window',
            'res_model': 'purchase.order',
            'view_mode': 'form',
            'res_id': new_order.id,
            'target': 'current',
        }

    @api.depends('order_line.price_subtotal', 'amount_subtotal', 'gst_amount')
    def _amount_all(self):
        AccountTax = self.env['account.tax']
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
            print("\n\n\n\n\n\n\n\n\n\n\ndfgffhfghgfh")

    @api.model_create_multi
    def create(self, vals_list):
        orders = self.browse()

        is_direct_po = self.env.context.get('default_is_create_direct_po')

        for vals in vals_list:
            company_id = vals.get(
                "company_id",
                self.default_get(["company_id"])["company_id"]
            )

            self_comp = self.with_company(company_id)

            if vals.get("name", _("New")) in ("New", "/", _("New")):

                seq_date = None
                if vals.get("date_order"):
                    seq_date = fields.Datetime.context_timestamp(
                        self,
                        fields.Datetime.to_datetime(vals["date_order"])
                    )

                if is_direct_po:
                    sequence_code = "purchase.order"
                    vals["is_create_direct_po"] = True
                else:
                    sequence_code = "purchase.quotation"

                vals["name"] = (
                    self_comp.env["ir.sequence"].next_by_code(
                        sequence_code,
                        sequence_date=seq_date,
                    ) or "/"
                )

            order = super(PurchaseOrder, self_comp).create(vals)

            # Replace default creation message
            if not is_direct_po:
                default_message = order.message_ids.filtered(
                    lambda m: m.body and "Purchase Order created" in m.body
                )
                if default_message:
                    default_message.unlink()

                order.message_post(
                    body=_("RFQ is created"),
                    message_type="notification",
                    subtype_xmlid="mail.mt_note",
                )

            if is_direct_po and order.state in ("draft", "sent", "to approve"):
                order.button_confirm()

            orders |= order

        return orders

    @api.onchange('partner_id')
    def _onchange_partner_id_copy_all(self):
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

    @api.onchange('ship_partner_id')
    def _onchange_ship_partner_id(self):
        for rec in self:
            partner = rec.ship_partner_id
            if partner:
                rec.ship_street = partner.street
                rec.ship_street2 = partner.street2
                rec.ship_city = partner.city
                rec.ship_state_id = partner.state_id
                rec.ship_zip = partner.zip
                rec.ship_country_id = partner.country_id
            else:
                rec.ship_street = False
                rec.ship_street2 = False
                rec.ship_city = False
                rec.ship_state_id = False
                rec.ship_zip = False
                rec.ship_country_id = False

    def button_cancel(self):
        self.ensure_one()

        for order in self:
            if order.state in ('draft', 'sent'):
                order.is_rfq_cancel = True

            # Purchase Order Cancel
            if order.state in ('purchase', 'done'):
                order.is_purchase_order_cancel = True


        # -------------------------------------------------------------
        # CREATE PICKING PER LINE WITH SERIAL NUMBER
        # -------------------------------------------------------------

    def _create_picking(self):
        res = super()._create_picking()

        for order in self:
            for picking in order.picking_ids:
                # Only incoming receipts
                if picking.picking_type_id.code == 'incoming':
                    picking.street = self.street
                    picking.street2 = self.street2
                    picking.city = self.city
                    picking.state_id = self.state_id
                    picking.zip = self.zip
                    picking.country_id = self.country_id

        return res

    def _prepare_invoice(self):
        vals = super()._prepare_invoice()

        vals.update({
            'gst_amount': self.gst_amount,
            'misc_charges': self.misc_charges,
            'freight_charges': self.freight_charges,
            'aog_charges': self.aog_charges,
            'amount_subtotal': self.amount_subtotal,
            'amount_subtotal': self.amount_subtotal,
        })

        return vals

    def _create_picking_for_line(self, order, line):
        StockPicking = self.env['stock.picking']
        StockMove = self.env['stock.move']
        MoveLine = self.env['stock.move.line']
        Lot = self.env['stock.lot']

        picking_vals = {
            'partner_id': order.partner_id.id,
            'picking_type_id': order.picking_type_id.id,
            'location_id': order.partner_id.property_stock_supplier.id or order.company_id.partner_id.property_stock_supplier.id,
            'location_dest_id': order.picking_type_id.default_location_dest_id.id,
            'origin': order.name,
            'purchase_id': order.id,
            'company_id': order.company_id.id,
        }
        picking = StockPicking.create(picking_vals)

        # Rename WH/IN → GRN/IN
        if picking.name and picking.name.startswith('WH/IN/'):
            picking.write({'name': picking.name.replace('WH/IN/', 'GRN/IN/')})

        # Create move
        move_vals = {
            'product_id': line.product_id.id,
            'product_uom': line.product_uom_id.id,
            'product_uom_qty': line.product_qty,
            'location_id': picking.location_id.id,
            'location_dest_id': picking.location_dest_id.id,
            'picking_id': picking.id,
            'partner_id': order.partner_id.id,
            'purchase_line_id': line.id,
            'picking_type_id': order.picking_type_id.id,
        }
        move = StockMove.create(move_vals)

        # Create serial numbers
        qty = int(line.product_qty)
        for i in range(qty):
            serial_name = self.env['ir.sequence'].next_by_code('stock.global.serial')
            if not serial_name:
                serial_name = f"{line.product_id.default_code or 'SN'}-{order.id}-{i + 1}"

            lot = Lot.sudo().create({
                'name': serial_name,
                'product_id': line.product_id.id,
            })

            MoveLine.create({
                'picking_id': picking.id,
                'move_id': move.id,
                'product_id': line.product_id.id,
                'lot_id': lot.id,
                'qty_done': 1.0,
                'location_id': picking.location_id.id,
                'location_dest_id': picking.location_dest_id.id,
                'company_id': order.company_id.id,
            })

        picking.action_confirm()
        picking.action_assign()

        return picking



    @api.onchange('company_id')
    def _onchange_company_gst(self):
        if self.company_id.country_id.code == 'AE':
            self.gst_percent = '5'
        elif self.company_id.country_id.code == 'US':
            self.gst_percent = '12'
        elif self.company_id.country_id.code == 'SG':
            self.gst_percent = '9'
        else:
            self.gst_percent = '0'

    # def _prepare_invoice(self):
    #     res = super()._prepare_invoice()
    #     res.update({
    #         'gst_percent': self.gst_percent,
    #         'gst_amount': self.gst_amount,
    #         'amount_subtotal': self.amount_subtotal,
    #     })
    #     return res


    def action_create_invoice(self, attachment_ids=False):
        res = super().action_create_invoice(attachment_ids=attachment_ids)

        invoices = self.env['account.move'].search([
            ('invoice_origin', 'in', self.mapped('name')),
            ('move_type', '=', 'in_invoice'),
        ])

        for invoice in invoices:
            invoice.gst_percent = self.gst_percent
            invoice.gst_amount = self.gst_amount
            invoice.amount_subtotal = self.amount_subtotal

            if self.partner_id:
                invoice.street = self.street
                invoice.street2 = self.street2
                invoice.city = self.city
                invoice.state_id = self.state_id
                invoice.zip = self.zip
                invoice.country_id = self.country_id
                invoice.invoice_date = fields.Date.context_today(self)
            if self.ship_partner_id:
                invoice.partner_shipping_id = self.ship_partner_id.id
                invoice.partner_shipping_street = self.ship_street
                invoice.partner_shipping_street2 = self.ship_street2
                invoice.partner_shipping_city = self.ship_city
                invoice.partner_shipping_zip = self.ship_zip
                invoice.partner_shipping_country_id = self.ship_country_id.id

                print("\n========== INVOICE SHIPPING ADDRESS ==========")
                print("Name  :", invoice.partner_shipping_id.name)
                print("Street  :", invoice.partner_shipping_street)
                print("Street2 :", invoice.partner_shipping_street2)
                print("City    :", invoice.partner_shipping_city)
                print("ZIP     :", invoice.partner_shipping_zip)
                print("Country :", invoice.partner_shipping_country_id.name)
                print("==============================================\n")

            for line in invoice.invoice_line_ids:
                if line.purchase_line_id:
                    line.quantity = line.purchase_line_id.product_qty
                    line.price_unit = line.purchase_line_id.price_unit
        return res



class PurchaseOrderLine(models.Model):
    _inherit= 'purchase.order.line'

    condition = fields.Selection([
        ('fn', 'Factory New (FN)'),
        ('ne', 'New (NE)'),
        ('ns', 'New Surplus (NS)'),
        ('oh', 'Overhauled (OH)'),
        ('sv', 'Serviceable (SV)'),
        ('ar', 'As Removed (AR)'),
        ('rp', 'Repaired (RP)'),
        ('rb', 'Rebuilt (RB)'),
        ('at', 'Annual Test (AT)'),
        ('dt', 'Dimensional Test (DT)'),
        ('lt', 'Load Test (LT)'),
        ('ug', 'Upgrade (UG)'),
        ('unsv', 'Unserviceable (UNSV)'),
    ], string="Condition")
    leadtime_id = fields.Many2one(comodel_name="lead.time.option", string="Lead Time")
    remarks = fields.Text(string="Remarks")