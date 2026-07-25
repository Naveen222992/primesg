# -*- coding: utf-8 -*-
# from odoo import http


# class SaleModule(http.Controller):
#     @http.route('/sale_module/sale_module', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/sale_module/sale_module/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('sale_module.listing', {
#             'root': '/sale_module/sale_module',
#             'objects': http.request.env['sale_module.sale_module'].search([]),
#         })

#     @http.route('/sale_module/sale_module/objects/<model("sale_module.sale_module"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('sale_module.object', {
#             'object': obj
#         })

