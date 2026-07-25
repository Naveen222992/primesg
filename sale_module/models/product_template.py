from odoo import fields, models, api, _


# =========================================================
# Product Template (Your Existing Logic)
# =========================================================
class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_charges = fields.Boolean(string='Is Charges')

    freight_per_item = fields.Float(
        string="Freight Per Item"
    )

    total_unit_cost = fields.Float(
        string="Total Unit Cost",
        compute="_compute_total_unit_cost",
        store=True
    )
    pic_ticket_number = fields.Char(string="PIC / Ticket Number")
    country_of_origin_id = fields.Many2one(
        'res.country',
        string="Country of Origin"
    )
    tag_info = fields.Char(string="TAG Info")
    calibration_set = fields.Char(string="Calibration Set")

    @api.depends('standard_price', 'freight_per_item')
    def _compute_total_unit_cost(self):
        for product in self:
            product.total_unit_cost = (
                (product.standard_price or 0.0) +
                (product.freight_per_item or 0.0)
            )

    @api.model
    def default_get(self, fields_list):
        vals = super().default_get(fields_list)

        vals['taxes_id'] = [(6, 0, [])]  # Sales Taxes = False
        vals['supplier_taxes_id'] = [(6, 0, [])]  # Purchase Taxes = False

        return vals


# =========================================================
# Product Variant – Display Name Override (IMPORTANT)
# =========================================================
class ProductProduct(models.Model):
    _inherit = 'product.product'

    @api.depends('name', 'default_code', 'product_tmpl_id')
    @api.depends_context('display_default_code', 'formatted_display_name')
    def _compute_display_name(self):

        def get_display_name(name, code):
            # 👉 FIRST CODE, THEN PRODUCT NAME
            if self.env.context.get('display_default_code', True) and code:
                return f'{code} - {name}'
            return name

        for product in self:
            name = product.name or ''
            code = product.default_code or ''
            product.display_name = get_display_name(name, code)

    @api.model
    def default_get(self, fields_list):
        vals = super().default_get(fields_list)

        vals['taxes_id'] = [(6, 0, [])]  # Sales Taxes = False
        vals['supplier_taxes_id'] = [(6, 0, [])]  # Purchase Taxes = False

        return vals
