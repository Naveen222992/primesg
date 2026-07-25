# -*- coding: utf-8 -*-
{
    'name': "Sale Module",
    'summary': " This Module contains the customization for sale order",
    'description': """ This Module contains the customization for sale order""",
    'author': "My Company",
    'website': "https://www.yourcompany.com",
    'version': '0.1',
    'depends': ['base','sale_management','stock','purchase', 'delivery', 'sale_stock', 'stock_delivery'],
    'data': [
        'security/ir.model.access.csv',
        'security/res_groups.xml',
        'data/ir_sequence_data.xml',
        'reports/custom_paperformat.xml',
        'reports/sale_quote_report.xml',
        'reports/sale_proforma_report.xml',
        'reports/stock_picking_report.xml',
        'reports/receipt_note_report.xml',
        'reports/account_move_report.xml',
        'reports/po_report.xml',
        'reports/tax_invoice.xml',
        'reports/coc_report.xml',
        'views/sale_order.xml',
        'views/account_move.xml',
        'views/purchase_order.xml',
        'views/lead_time_option.xml',
        'views/res_partner.xml',
        'views/stock_picking.xml',
        'views/product_template.xml',
        'reports/custom_paperformat.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sale_module/static/src/xml/form_controller.xml',
            'sale_module/static/src/js/form_edit_button.js',
            'sale_module/static/src/js/many2many_tags_fields.js',
            'sale_module/static/src/xml/grn_lot_traceability.xml',
        ],
        'web.report_assets_common': [
            'sale_module/static/src/css/sale_quote_report.css',
        ],
    },
}

