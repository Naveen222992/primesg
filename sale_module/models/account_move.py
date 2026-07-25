from odoo import models, fields, api, _


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['account.move', 'gst.mixin']

    carrier_id = fields.Many2one('delivery.carrier', string='Ship Via', domain="[('id', 'in', delivery_carrier_ids)]")
    tracking_number = fields.Char(string='Tracking Number', related="picking_id.carrier_tracking_ref")
    customer_po = fields.Char(string='Customer PO', compute="_compute_po_so")
    our_so = fields.Char(string='Our SO', compute="_compute_po_so")
    hs_code = fields.Char(string="HS Code", related="picking_id.hs_code")
    coc_number = fields.Char(string="COC Number")
    untaxed_without_charges = fields.Monetary(string="Untaxed (No Charges)", compute="_compute_untaxed_without_charges", currency_field='currency_id')
    total_no_charges = fields.Monetary(string="Total (No Charges)", compute="_compute_untaxed_without_charges", currency_field='currency_id')
    invoice_id = fields.Many2one('account.move', string='Invoice No')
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
    partner_shipping_street = fields.Char(string="Street", tracking=True)
    partner_shipping_street2 = fields.Char(string="Street2", tracking=True)
    partner_shipping_city = fields.Char(string="City", tracking=True)
    partner_shipping_state_id = fields.Many2one(
        'res.country.state',
        string="State",
        tracking=True
    )
    partner_shipping_zip = fields.Char(string="ZIP", tracking=True)
    partner_shipping_country_id = fields.Many2one(
        'res.country',
        string="Country",
        tracking=True
    )
    sale_order_id = fields.Many2one(
        'sale.order',
        string='Sale Order',
        compute='_compute_sale_order_id',
    )
    sale_quotation_id = fields.Many2one(
        'sale.order',
        string='Sale Quotation',
    )
    po_ref = fields.Char(string="PO Ref", related="sale_order_id.po_ref")
    is_export_goods = fields.Boolean(string="Goods For Export Only")
    contact_id = fields.Many2one('res.partner', string='Contact Name',domain="[('parent_id', '=', partner_id), ('type', '=', 'contact')]")
    is_sale_installed = fields.Boolean(
        string="Is Sale Installed",
        compute="_compute_is_sale_installed",
        store=False
    )

    is_draft_duplicated_ref_ids = fields.Boolean(
        string="Has Duplicate",
        default=False
    )
    delivery_carrier_ids = fields.Many2many(related="partner_id.delivery_carrier_ids"
                                            , string='Ship Via'
                                            )
    picking_id = fields.Many2one(
        "stock.picking",
        string="Delivery Order",
        copy=False,
    )

    def action_view_delivery(self):
        self.ensure_one()

        if not self.picking_id:
            return False

        return {
            "type": "ir.actions.act_window",
            "name": "Delivery Order",
            "res_model": "stock.picking",
            "view_mode": "form",
            "res_id": self.picking_id.id,
            "target": "current",
        }

    def _compute_is_sale_installed(self):
        module_installed = self.env['ir.module.module'].search([
            ('name', '=', 'sale'),
            ('state', '=', 'installed')
        ], limit=1)

        for rec in self:
            rec.is_sale_installed = bool(module_installed)

    @api.depends('invoice_line_ids.sale_line_ids.order_id')
    def _compute_sale_order_id(self):
        for move in self:
            orders = move.invoice_line_ids.sale_line_ids.order_id
            move.sale_order_id = orders[:1] if orders else False

    @api.onchange('partner_id')
    def _onchange_partner_id_copy_address(self):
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

    @api.depends('invoice_line_ids.price_subtotal', 'invoice_line_ids.product_id.is_charges','gst_amount','misc_charges','misc_charges',)
    def _compute_untaxed_without_charges(self):
        for move in self:
            total = sum(line.price_subtotal for line in move.invoice_line_ids if not line.product_id.is_charges)
            move.untaxed_without_charges = total
            move.total_no_charges = total
            totals = move.amount_subtotal + move.gst_amount
            move.total_no_charges = totals or 0.00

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

    def action_print_credit_note(self):
        self.ensure_one()

        # Safety check
        if self.move_type not in ('out_refund', 'in_refund'):
            return False

        return self.env.ref(
            'sale_module.report_debit_note_action_id'
        ).report_action(self)

    def action_print_pdf(self):
        self.ensure_one()
        return self.env.ref('sale_module.report_tax_invoice_action_id').report_action(self)

    def action_print_coc(self):
        self.ensure_one()
        return self.env.ref('sale_module.report_coc_invoice_action_id').report_action(self)

    def action_delete_duplicates(self):
        # your logic here
        return True


    @api.depends('invoice_origin')
    def _compute_po_so(self):
        for rec in self:
            rec.customer_po = False
            rec.our_so = False
            if rec.invoice_origin:
                if rec.invoice_origin.startswith('P0'):
                    rec.customer_po = rec.invoice_origin
                else:
                    rec.our_so = rec.invoice_origin


    @api.model_create_multi
    def create(self, vals_list):
        # -------------------------
        # YOUR EXISTING LOGIC
        # -------------------------
        for vals in vals_list:
            if not vals.get('coc_number'):
                vals['coc_number'] = (
                        self.env['ir.sequence'].next_by_code('account.move.coc')
                        or 'COC-00000'
                )

        records = super().create(vals_list)

        for record in records:
            # -------------------------
            # COPY DATA FROM SALE ORDER
            # -------------------------
            if record.sale_order_id:
                if record.sale_order_id.quotation_id:
                    record.sale_quotation_id = record.sale_order_id.quotation_id

                record.street = record.sale_order_id.street
                record.street2 = record.sale_order_id.street2
                record.city = record.sale_order_id.city
                record.state_id = record.sale_order_id.state_id
                record.zip = record.sale_order_id.zip
                record.country_id = record.sale_order_id.country_id

                record.partner_shipping_street = record.sale_order_id.partner_shipping_street
                record.partner_shipping_street2 = record.sale_order_id.partner_shipping_street2
                record.partner_shipping_city = record.sale_order_id.partner_shipping_city
                record.partner_shipping_state_id = record.sale_order_id.partner_shipping_state_id
                record.partner_shipping_zip = record.sale_order_id.partner_shipping_zip
                record.partner_shipping_country_id = record.sale_order_id.partner_shipping_country_id

            # # -------------------------
            # # ⭐ NEW LOGIC: LINK INVOICE TO DELIVERY ORDER
            # # -------------------------
            # if (
            #         record.move_type == "out_invoice"
            #         and record.sale_order_id
            # ):
            #     # find delivery orders of this SO
            #     pickings = self.env["stock.picking"].search([
            #         ("sale_id", "=", record.sale_order_id.id),
            #         ("state", "!=", "cancel"),
            #     ], order="id asc")
            #
            #     for picking in pickings:
            #         # link only if not already linked
            #         if not picking.invoice_id:
            #             picking.invoice_id = record.id
            #             print("\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>", picking.invoice_id)
            #             break  # ✅ ONLY ONE DELIVERY ↔ ONE INVOICE

        return records

    def _update_charge_line(self):
        charges_product = self.env['product.product'].search([('is_charges', '=', True)], limit=1)
        if not charges_product:
            return
        for move in self:
            total_charges = move.misc_charges + move.freight_charges + move.aog_charges + move.gst_amount
            charge_line = move.invoice_line_ids.filtered(lambda l: l.product_id == charges_product)
            if total_charges > 0:
                if charge_line:
                    charge_line.price_unit = total_charges
                    charge_line.quantity = 1
                    # charge_line.write({
                    #     'price_unit': total_charges,
                    #     'quantity': 1,
                    # })
                else:
                    move.write({
                        'invoice_line_ids': [(0, 0, {
                            'product_id': charges_product.id,
                            'name': charges_product.name,
                            'quantity': 1,
                            'price_unit': total_charges,
                            'account_id': charges_product.property_account_income_id.id or charges_product.categ_id.property_account_income_categ_id.id,
                        })]
                    })
            else:
                if charge_line:
                    move.write({'invoice_line_ids': [(2, line.id) for line in charge_line]})

    def action_post(self):
        if self.state == 'draft' and self.move_type == 'out_invoice':
            self._update_charge_line()
        return super().action_post()

    show_date_start = fields.Boolean(
        compute="_compute_show_date_start",
        store=False,
    )

    @api.depends('invoice_line_ids.date_start')
    def _compute_show_date_start(self):
        for move in self:
            move.show_date_start = False

            for line in move.invoice_line_ids:
                if line.date_start:
                    move.show_date_start = True
                    break


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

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
    # commission = fields.Float(string="Commission")
    # commission_type = fields.Selection([('percent', 'Percent%'), ('fixed', 'Fixed Amount')], string="Commission %",default='fixed')
    # invoice_no = fields.Char(string="Invoice No", related="move_id.invoice_id.name")
    ##################################################################################
    original_invoice_id = fields.Many2one('account.move', string='Invoice No.', domain="[('move_type', 'in', ('out_invoice', 'in_invoice'))]")
    invoice_date = fields.Date(related='original_invoice_id.invoice_date', string='Invoice Date', store=True, readonly=True)
    invoice_currency_id = fields.Many2one(related='original_invoice_id.currency_id', string='Invoice Currency', store=True, readonly=True)
    invoice_amount = fields.Monetary(related='original_invoice_id.amount_total', string='Invoice Amount', currency_field='invoice_currency_id', store=True, readonly=True)
    commission_percentage = fields.Float(string='Commission %', digits='Product Price')
    pic_ticket_number = fields.Char(string="PIC / Ticket Number")
    country_of_origin_id = fields.Many2one(
        'res.country',
        string="Country of Origin"
    )
    grn = fields.Char(string="GRN")
    tag_info = fields.Char(string="TAG Info")
    calibration_set = fields.Char(string="Calibration Set")
    serial_number = fields.Char(string="Serial Number")
    commission_amount = fields.Monetary(string='Commission', currency_field='invoice_currency_id', compute='_compute_commission_amount', store=True,)
    qty_shipped = fields.Float(string="Qty Shipped")
    qty_back = fields.Float(string="Qty Back",compute="_compute_qty_back",store=True)
    lot_ids = fields.Many2many(
        'stock.lot',
        string='Serial Numbers',
        compute='_compute_lot_ids',
        store=False,
        readonly=True,
    )
    grn_ids = fields.Many2many(
        'grn.number',
        string="GRN Numbers",
        compute='_compute_grn_ids',
        store=False,
        readonly=True,
    )
    lot_number_ids = fields.Many2many(
        'lot.number',
        'move_lot_rel',
        compute='_compute_lot_no_ids',
        string="Lot Numbers"
    )
    remarks = fields.Text(string="Remarks")
    qty_bid = fields.Float(string="Bid Qty")
    date_start = fields.Date(string='Start Date')
    date_end = fields.Date(string='End Date')
    total_days = fields.Integer(string="Total Days", compute="_compute_total_days")
    # is_sale_installed = fields.Boolean(
    #     string="Is Sale Installed",
    #     compute="_compute_is_sale_installed",
    #     store=False
    # )
    #
    # def _compute_is_sale_installed(self):
    #     sale_installed = self.env['ir.module.module'].search([
    #         ('name', '=', 'sale'),
    #         ('state', '=', 'installed')
    #     ], limit=1)
    #
    #     for rec in self:
    #         rec.is_sale_installed = bool(sale_installed)


    @api.onchange('product_id')
    def _onchange_product_id_tag_info(self):
        for line in self:
            if line.product_id:
                line.tag_info = line.product_id.product_tmpl_id.tag_info
            else:
                line.tag_info = False

    @api.depends(
        'sale_line_ids',
        'sale_line_ids.move_ids.grn_ids',
        'move_id.picking_id',
    )
    def _compute_grn_ids(self):
        for line in self:

            grns = self.env['grn.number']

            invoice = line.move_id

            for sale_line in line.sale_line_ids:
                moves = sale_line.move_ids.filtered(
                    lambda m:
                    m.state == 'done'
                    and invoice.picking_id
                    and m.picking_id == invoice.picking_id
                )

                grns |= moves.mapped('grn_ids')

            line.grn_ids = grns

    @api.depends('date_start', 'date_end')
    def _compute_total_days(self):
        for rec in self:
            if rec.date_start and rec.date_end:
                rec.total_days = (rec.date_end - rec.date_start).days
            else:
                rec.total_days = 0

    @api.depends(
        'sale_line_ids',
        'sale_line_ids.move_ids.lot_number_ids',
        'move_id.picking_id',
    )
    def _compute_lot_no_ids(self):
        for line in self:

            lot_numbers = self.env['lot.number']

            invoice = line.move_id

            for sale_line in line.sale_line_ids:
                moves = sale_line.move_ids.filtered(
                    lambda m:
                    m.state == 'done'
                    and invoice.picking_id
                    and m.picking_id == invoice.picking_id
                )

                lot_numbers |= moves.mapped('lot_number_ids')

            line.lot_number_ids = lot_numbers

    @api.depends('commission_percentage','commission_amount', 'invoice_amount')
    def _compute_commission_amount(self):
        for line in self:
            if line.invoice_amount and line.commission_percentage:
                line.commission_amount = line.invoice_amount * (line.commission_percentage / 100.0)
            else:
                line.commission_amount = 0.0
            if line.move_id.move_type in ['out_refund', 'in_refund']:
                line.price_unit = line.commission_amount
            else:
                line.price_unit = line.price_unit

    # @api.depends('quantity', 'qty_shipped')
    # def _compute_qty_back(self):
    #     for line in self:
    #         line.qty_back = max(line.quantity - line.qty_shipped, 0.0)

    @api.depends(
        'sale_line_ids.qty_invoiced',
        'sale_line_ids.product_uom_qty'
    )
    def _compute_qty_back(self):
        for line in self:
            sale_line = line.sale_line_ids[:1]
            if sale_line:
                so_qty = sale_line.product_uom_qty
                invoiced_qty = sale_line.qty_invoiced
                line.qty_back = max(so_qty - invoiced_qty, 0.0)
            else:
                line.qty_back = 0.0

    @api.depends(
        'sale_line_ids',
        'sale_line_ids.move_ids.move_line_ids.lot_id',
        'move_id.picking_id',
    )
    def _compute_lot_ids(self):
        for line in self:

            lots = self.env['stock.lot']

            invoice = line.move_id

            for sale_line in line.sale_line_ids:
                moves = sale_line.move_ids.filtered(
                    lambda m:
                    m.state == 'done'
                    and invoice.picking_id
                    and m.picking_id == invoice.picking_id
                )

                lots |= moves.mapped('move_line_ids.lot_id')

            line.lot_ids = lots