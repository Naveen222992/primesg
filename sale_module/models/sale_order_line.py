from odoo import models, fields, api

class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    line_no = fields.Integer(string="Line", compute="_compute_line_no")
    qty_bid = fields.Float(string="Bid Qty")
    remaining_qty = fields.Float(string="Remaining Qty")
    leadtime_id = fields.Many2one(comodel_name="lead.time.option",string="Lead Time")
    remarks = fields.Text(string="Remarks")
    quote_type = fields.Selection([
        ('parts', 'Parts Quote'),
        ('repair', 'Repair Quote'),
        ('loan', 'Loan Quote'),
    ], string='Quote Type', related='order_id.quote_type', store=True)
    # for repair quote nad loan quote
    # part_description = fields.Text(string="Part No", related="product_id.description_sale")
    tag_info = fields.Char(string="Tag Info")
    serial_no = fields.Char(string="Serial No.")
    date_start = fields.Date(string='Start Date')
    date_end = fields.Date(string='End Date')
    total_days = fields.Integer(string="Total Days", compute="_compute_total_days")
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

    service_type = fields.Selection([
        ('rp', 'Repair (RP)'),
        ('rb', 'Rebuilt (RB)'),
        ('at', 'Annual Test (AT)'),
        ('dt', 'Dimensional Test (DT)'),
        ('lt', 'Load Test (LT)'),
        ('ug', 'Upgrade (UG)'),
        ('cc', 'Consultation Charges (CC)'),
        ('mo', 'Modification (MO)'),
        ('svc', 'Servicing (SVC)'),
    ], string="Service Type")

    @api.depends('order_id.order_line')
    def _compute_line_no(self):
        for order in self.mapped('order_id'):
            for index, line in enumerate(order.order_line, start=1):
                line.line_no = index

    @api.depends('date_start', 'date_end')
    def _compute_total_days(self):
        for rec in self:
            if rec.date_start and rec.date_end:
                rec.total_days = (rec.date_end - rec.date_start).days
            else:
                rec.total_days = 0

    def _prepare_invoice_line(self, **optional_values):
        """
        ✅ Sale Line → Invoice Line માં
        Custom Fields pass કરો
        """
        vals = super()._prepare_invoice_line(**optional_values)

        # ✅ Custom Fields ઉમેરો
        vals.update({
            'qty_bid': self.product_uom_qty,
            'remarks': self.remarks,
            'tag_info': self.tag_info,
            'condition': self.condition,
            'date_start': self.date_start,
            'date_end': self.date_end,
        })

        return vals


    def _action_launch_stock_rule(self, previous_product_uom_qty=False):
        """
        Odoo 19
        PURPOSE:
        - Keep standard stock behavior
        - ONLY copy shipping address to picking
        - Do NOT create picking
        - Do NOT touch move logic
        """

        if not self.env.context.get("create_picking_manual"):
            return self.env['stock.move']

        # 🔥 STEP 1: standard flow
        moves = super()._action_launch_stock_rule(
            previous_product_uom_qty=previous_product_uom_qty
        )

        # 2️⃣ Copy address to existing picking
        for line in self:
            order = line.order_id
            partner_shipping = order.partner_shipping_id
            print("\n\n\n\n\n\n\n\ndgfhjkyhgfhjkuytghj", partner_shipping)

            if not partner_shipping:
                continue

            picking = order.picking_ids.filtered(
                lambda p: p.state not in ('done', 'cancel')
            )[:1]

            if not picking:
                continue

            # ✅ ONLY ADDRESS COPY
            picking.write({
                'street': order.partner_shipping_street or False,
                'street2': order.partner_shipping_street2 or False,
                'city': order.partner_shipping_city or False,
                'state_id': order.partner_shipping_state_id.id if order.partner_shipping_state_id else False,
                'zip': order.partner_shipping_zip or False,
                'country_id': order.partner_shipping_country_id.id if order.partner_shipping_country_id else False,
            })

        return moves

    def _prepare_procurement_values(self):
        vals = super()._prepare_procurement_values()
        vals['tag_info'] = self.tag_info
        return vals

    @api.onchange('product_id')
    def _onchange_product_id_tag_info(self):
        for line in self:
            if line.product_id:
                line.tag_info = line.product_id.product_tmpl_id.tag_info
            else:
                line.tag_info = False
                line.product_uom_qty = 0
                line.qty_bid = 1



