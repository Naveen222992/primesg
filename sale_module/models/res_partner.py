from odoo import models, fields, api, _

class ResPartner(models.Model):
    _inherit = 'res.partner'

    customer_code = fields.Char(string="Customer Code")
    vendor_code = fields.Char(string="Vendor Code")

    same_as_above = fields.Boolean(string="Same as Above Address")
    ship_partner_id = fields.Many2one(
        'res.partner',
        string='Ship To',
        required=False,
        change_default=True,
        tracking=True,
        check_company=True,
        index=True,
        help="Select the Vendor. You can search by Name, VAT, Email, or Internal Code."
    )

    ship_street = fields.Char(string="Street", tracking=True)
    ship_street2 = fields.Char(string="Street2", tracking=True)
    ship_state_id = fields.Many2one( 'res.country.state', string="State",tracking=True)
    ship_city = fields.Char(string="City", tracking=True)
    ship_zip = fields.Char(string="ZIP", tracking=True)
    ship_country_id = fields.Many2one(
        'res.country',
        string="Country",
        tracking=True
    )

    delivery_carrier_ids = fields.Many2many(
        'delivery.carrier',
        string='Ship Via'
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('company_type') == 'company' and not vals.get('parent_id'):
                if vals.get('customer_rank') == 1:
                    vals['customer_code'] = self.env['ir.sequence'].next_by_code('res.partner.customer')
                elif vals.get('supplier_rank') == 1:
                    vals['vendor_code'] = self.env['ir.sequence'].next_by_code('res.partner.vendor')
        return super().create(vals_list)

    @api.onchange('same_as_above')
    def _onchange_same_as_above(self):
        for partner in self:
            if partner.same_as_above:
                partner.ship_partner_id = self.id
            else:
                partner.ship_partner_id = False

    @api.onchange('ship_partner_id')
    def _onchange_ship_partner_id(self):
        for rec in self:
            partner = rec.ship_partner_id
            if partner:
                rec.ship_street = partner.street
                rec.ship_street2 = partner.street2
                rec.ship_city = partner.city
                rec.ship_zip = partner.zip
                rec.ship_state_id = partner.state_id
                rec.ship_country_id = partner.country_id
            else:
                rec.ship_street = False
                rec.ship_street2 = False
                rec.ship_city = False
                rec.ship_zip = False
                rec.ship_state_id = False
                rec.ship_country_id = False


    def _compute_display_name(self):
        for partner in self:
            partner.display_name = partner.name or ''
        return False
