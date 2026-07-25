from odoo import models, fields, api, _
from odoo.exceptions import UserError

class StockPicking(models.Model):
    _inherit = 'stock.picking'

    hs_code = fields.Char(string="HS Code")
    number_of_packages = fields.Integer(string="Number of Packages")
    number_of_package = fields.Char(string="Number of Packages")
    # number_of_packages = fields.Integer(string="Number of Packages", compute="_compute_number_of_packing",inverse="_inverse_number_of_packages")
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
    rfq = fields.Char(string="RFQ", related="sale_id.rfq", tracking=True)
    po_ref = fields.Char(string="PO Ref", related="sale_id.po_ref", tracking=True)

    invoice_id = fields.Many2one("account.move",string="Invoice",readonly=True, copy=False)
    grn_id = fields.Many2one("purchase.order", string="RFQ", tracking=True, related="purchase_id.po_rfq_id")
    total_net_weight = fields.Float(
        string="Total Net Weight",
        compute="_compute_total_weight",
        store=True
    )

    total_gross_weight = fields.Float(
        string="Total Gross Weight",
        compute="_compute_total_weight",
        store=True
    )
    delivery_carrier_ids = fields.Many2many(related="partner_id.delivery_carrier_ids"
                                            , string='Ship Via'
                                            )
    carrier_id = fields.Many2one('delivery.carrier', string="Transporter",domain="[('id', 'in', delivery_carrier_ids)]",)
    weight_unit_id = fields.Many2one("weight.uom",string="Weight Unit")

    @api.depends('move_ids.net_weight', 'move_ids.gross_weight', 'move_ids.weight_unit_id')
    def _compute_total_weight(self):
        for picking in self:
            total_net = sum(picking.move_ids.mapped('net_weight'))
            total_gross = sum(picking.move_ids.mapped('gross_weight'))
            picking.weight_unit_id = (
                    picking.move_ids.filtered(lambda m: m.weight_unit_id)[:1].weight_unit_id
                    or False
            )
            picking.total_net_weight = total_net
            picking.total_gross_weight = total_gross

    # @api.depends('move_ids.quantity')
    # def _compute_number_of_packing(self):
    #     for picking in self:
    #         picking.number_of_packages = max([int(sum(picking.move_ids.mapped('quantity'))),0])

    # def _inverse_number_of_packages(self):
    #     # 👉 user value save કરવા માટે
    #     # normally nothing needed
    #     return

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

    def action_print_do(self):
        self.ensure_one()
        return self.env.ref('sale_module.report_delivery_note_action_id').report_action(self)

    def action_print_grn(self):
        self.ensure_one()
        return self.env.ref('sale_module.report_receipt_note_action_id').report_action(self)

    def button_validate(self):
        res = super().button_validate()

        for picking in self:
            # ============================================
            # INCOMING RECEIPT
            # ============================================
            if (picking.picking_type_code == 'incoming'
                    and picking.location_id.usage == 'supplier'
                    and not any(move.origin_returned_move_id for move in picking.move_ids)):

                missing_lots = picking.move_line_ids.filtered(
                    lambda l: l.qty_done > 0 and not l.manual_lot_number
                )
                if missing_lots:
                    raise UserError(_("Lot Number required for:\n%s") % ", ".join(
                        missing_lots.mapped('product_id.display_name')
                    ))

                serials = picking.move_line_ids.filtered(
                    lambda l: l.qty_done > 0 and l.lot_id
                ).mapped('lot_id')

                grn = picking.move_ids.mapped('grn_ids')[:1]

                # Create GRN if not already present
                if not grn:
                    grn = self.env['grn.number'].create({
                        'name': self.env['ir.sequence'].next_by_code('grn.number'),
                        'product_id': picking.move_ids[0].product_id.id,
                        'quantity': sum(picking.move_line_ids.mapped('qty_done')),
                        'serial_ids': [(6, 0, serials.ids)],
                        'receipt_ids': [(4, picking.id)],
                    })
                    picking.move_ids.write({'grn_ids': [(4, grn.id)]})

                # Create/update lot numbers
                for line in picking.move_line_ids.filtered(lambda l: l.qty_done > 0):
                    lot = self.env['lot.number'].search([
                        ('product_id', '=', line.product_id.id),
                        ('lot_number', '=', line.manual_lot_number),
                    ], limit=1)

                    if not lot:
                        lot = self.env['lot.number'].create({
                            'product_id': line.product_id.id,
                            'lot_number': line.manual_lot_number,
                            'qty': line.qty_done,
                        })
                    else:
                        lot.qty += line.qty_done

                    if line.lot_id and line.lot_id.id not in lot.serial_ids.ids:
                        lot.write({'serial_ids': [(4, line.lot_id.id)]})

                    if lot.id not in line.move_id.lot_number_ids.ids:
                        line.move_id.write({'lot_number_ids': [(4, lot.id)]})

                    if line.lot_id:
                        line.lot_id.write({
                            'grn_number_id': grn.id,
                            'custom_lot_number_id': lot.id,
                        })

            # ============================================
            # OUTGOING DELIVERY
            # ============================================
            elif (picking.picking_type_code == 'outgoing'
                  and picking.location_dest_id.usage == 'customer'):

                for line in picking.move_line_ids.filtered(lambda l: l.qty_done > 0):
                    grn = lot = False

                    if line.lot_id:
                        grn = line.lot_id.grn_number_id
                        if grn and picking.id not in grn.delivery_ids.ids:  # ✅ changed
                            grn.write({'delivery_ids': [(4, picking.id)]})
                        lot = line.lot_id.custom_lot_number_id

                    elif line.manual_lot_number:
                        lot = self.env['lot.number'].search([
                            ('lot_number', '=', line.manual_lot_number),
                            ('product_id', '=', line.product_id.id),
                        ], limit=1)
                        grn = self.env['grn.number'].search([
                            ('product_id', '=', line.product_id.id),
                        ], limit=1)

                    if grn and grn.id not in line.move_id.grn_ids.ids:
                        line.move_id.write({'grn_ids': [(4, grn.id)]})

                    if lot and lot.id not in line.move_id.lot_number_ids.ids:
                        line.move_id.write({'lot_number_ids': [(4, lot.id)]})

        return res

class StockLot(models.Model):
    _inherit = 'stock.lot'

    grn_number_id = fields.Many2one(
        'grn.number',
        string='GRN Number'
    )

    custom_lot_number_id = fields.Many2one(
        'lot.number',
        string='Lot Number'
    )

class GrnNumber(models.Model):
    _name = 'grn.number'
    _description = 'Goods Number Note'
    _order = 'name asc'
    _rec_name = 'name'

    name = fields.Char(string="GRN Number",required=True,copy=False,readonly=True,default=lambda self: 'New')
    product_id = fields.Many2one('product.product',string="Product")
    quantity = fields.Float(string="Received Quantity")
    serial_id = fields.Many2one('stock.lot',string="Serial Number")
    serial_ids = fields.Many2many('stock.lot',string="Serial Numbers")
    active = fields.Boolean(string="Is Active", default=True)
    location_id = fields.Many2one(
        'stock.location',
        string="Location",
        domain="[('usage', '=', 'internal')]"  # only internal locations
    )
    receipt_ids = fields.Many2many(
        'stock.picking',
        relation='grn_receipt_picking_rel',
        column1='grn_id',
        column2='picking_id',
        string='Receipts',
        domain="[('picking_type_code', '=', 'incoming')]"
    )
    delivery_ids = fields.Many2many(
        'stock.picking',
        relation='grn_delivery_picking_rel',
        column1='grn_id',
        column2='picking_id',
        string='Deliveries',
        domain="[('picking_type_code', '=', 'outgoing')]"
    )
    @api.onchange('serial_id')
    def _onchange_serial_id(self):
        if self.serial_id and self.serial_id.location_id:
            self.location_id = self.serial_id.location_id


class LotNumber(models.Model):
    _name = 'lot.number'
    _description = 'Lot Number'
    _order = 'id desc'
    _rec_name = 'lot_number'

    product_id = fields.Many2one('product.product',string="Product",required=True)
    lot_number = fields.Char(string="Lot Number",required=True)
    qty = fields.Float(string="Quantity",required=True)
    serial_id = fields.Many2one('stock.lot',string="Serial Number")
    serial_ids = fields.Many2many('stock.lot', string="Serial Numbers")
    location_id = fields.Many2one(
        'stock.location',
        string="Location",
        domain="[('usage', '=', 'internal')]"
    )

    _sql_constraints = [
        ('product_lot_unique',
         'unique(product_id, lot_number)',
         'This Lot Number already exists for this product!')
    ]

class StockMove(models.Model):
    _inherit = 'stock.move'

    grn_ids = fields.Many2many(
        'grn.number',
        'move_grn_rel',
        'move_id',
        'grn_id',
        string="GRN Numbers"
    )

    lot_number_ids = fields.Many2many(
        'lot.number',
        'move_lot_rel',
        'move_id',
        'lot_id',
        string="Lot Numbers"
    )
    dimensions = fields.Char(string="Dimensions")
    net_weight = fields.Float(string="Net Weight")
    gross_weight = fields.Float(string="Gross Weight")
    tag_info = fields.Char(string="Tag Info")
    remark = fields.Text(string='Remark')
    weight_unit_id = fields.Many2one(
        "weight.uom",
        string="Weight Unit"
    )

    @api.onchange('product_id')
    def _onchange_product_id_tag_info(self):
        for line in self:
            if line.product_id:
                line.tag_info = line.product_id.product_tmpl_id.tag_info
            else:
                line.tag_info = False


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    manual_lot_number = fields.Char(
        string="Lot Number"
    )
    lot_id = fields.Many2one(
        'stock.lot', 'Serial Number',
        domain="[('product_id', '=', product_id)]", check_company=True)
    lot_name = fields.Char('Serial Number Name')
    grn_number_id = fields.Many2one(
        'grn.number',related="lot_id.grn_number_id",
        string='GRN Number'
    )

    custom_lot_number_id = fields.Many2one(
        'lot.number',related="lot_id.custom_lot_number_id",
        string='Lot Number'
    )

    @api.onchange('quant_id')
    def _onchange_quant_id(self):
        for line in self:
            print("\n\n\n\n\n\n\n\n\n\n\n\n\nLine is....", line)
            if line.quant_id:
                line.lot_id = line.quant_id.lot_id.id
                lot = self.env['lot.number'].search([
                    ('serial_ids', 'in', line.quant_id.lot_id.id)
                ], limit=1)
                if lot:
                    line.manual_lot_number = lot.lot_number

class StockRule(models.Model):
    _inherit = 'stock.rule'

    def _get_stock_move_values(
        self, product_id, product_qty, product_uom,
        location_dest_id, name, origin, company_id, values
    ):
        res = super()._get_stock_move_values(
            product_id, product_qty, product_uom,
            location_dest_id, name, origin, company_id, values
        )
        res['tag_info'] = values.get('tag_info')
        return res

class WeightUOM(models.Model):
    _name = "weight.uom"
    _description = "Weight UOM"
    _rec_name = "name"

    name = fields.Char(string="Name", required=True)
    active = fields.Boolean(default=True)

class DeliveryCarrier(models.Model):
    _inherit = "delivery.carrier"

    product_id = fields.Many2one(
        'product.product',
        string='Delivery Product',
        required=False,
        ondelete='restrict',
    )