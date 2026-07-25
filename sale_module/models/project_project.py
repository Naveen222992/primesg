# from odoo import models, fields, api, _
#
#
#
# class ProjectProject(models.Model):
#     _inherit = 'project.project'
#
#     project_number = fields.Char(string='Project Number', default=lambda self: _('new'), copy=False)
#
#     @api.model
#     def create(self, vals):
#         if vals.get('project_number', _('new')) == _('new'):
#             vals['project_number'] = self.env['ir.sequence'].next_by_code('project.project') or _('new')
#         return super(ProjectProject, self).create(vals)
