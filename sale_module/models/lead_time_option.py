from odoo import models, fields



class LeadTimeOption(models.Model):
    _name = 'lead.time.option'
    _description = 'Lead Time Option'

    name = fields.Char(required=True)

