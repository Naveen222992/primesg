from odoo import models, fields, api


class GstMixin(models.AbstractModel):
    _name = 'gst.mixin'
    _description = 'Reusable GST logic'

    currency_id = fields.Many2one('res.currency', string="Currency")
    gst_percent = fields.Selection(
        selection='_get_gst_selection',
        string='GST %',default='0'
    )
    gst_amount = fields.Monetary(string="GST Amount", compute="_compute_gst_amount", store=True)
    amount_subtotal = fields.Monetary(string="Sub Total", compute="_compute_gst_amount", store=True)
    # Optional charges (used in Sale/Account but not in Purchase)
    misc_charges = fields.Monetary(string="Misc Charges")
    freight_charges = fields.Monetary(string="Freight Charges")
    aog_charges = fields.Monetary(string="AOG Charges")

    def _get_gst_selection(self):
        company = self.env.company
        country_code = company.country_id.code if company.country_id else False

        if country_code == 'SG':  # Singapore
            return [('9', '9%'), ('0', 'Zero Rated')]
        elif country_code == 'AE':  # UAE
            return [('5', '5%'), ('0', 'Zero Rated')]
        elif country_code == 'US':  # USA
            return [('12', '12%'), ('0', 'Zero Rated')]
        else:
            return [('0', 'Zero Rated')]

    def _get_gst_base_amount(self):
        """Return base amount for GST, excluding 'charges' product line."""
        subtotal = 0.0
        if hasattr(self, 'invoice_line_ids') and self.invoice_line_ids:
            subtotal = sum(
                line.price_subtotal for line in self.invoice_line_ids
                if not line.product_id.is_charges
            )
        else:
            subtotal = getattr(self, 'amount_untaxed', 0.0) or 0.0
        for field in ['misc_charges', 'freight_charges', 'aog_charges']:
            if hasattr(self, field):
                subtotal += getattr(self, field) or 0.0
        return subtotal

    @api.depends('amount_total', 'gst_percent', 'misc_charges', 'freight_charges', 'aog_charges')
    def _compute_gst_amount(self):
        for rec in self:
            subtotal = rec._get_gst_base_amount()
            rec.amount_subtotal = subtotal
            rec.gst_amount = subtotal * (float(rec.gst_percent) / 100) if not rec.gst_percent == '0' and subtotal else 0.00

