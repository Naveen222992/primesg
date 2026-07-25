# -*- coding: utf-8 -*-

from odoo import models
from odoo.tools import format_datetime


class StockTraceabilityReport(models.TransientModel):
    _inherit = "stock.traceability.report"

    def _make_dict_move(self, level, parent_id, move_line, unfoldable=False):
        data = super()._make_dict_move(
            level,
            parent_id,
            move_line,
            unfoldable=unfoldable,
        )

        if data:
            lot = move_line.lot_id
            grn_number_id = lot.grn_number_id.name
            custom_lot_number_id = lot.custom_lot_number_id.lot_number
            print("\n\n\n\n\n\n\n\n\n\n\n\nLines Value Is...", lot, lot.grn_number_id.name, lot.custom_lot_number_id.lot_number)

            data[0].update({
                'grn_no':grn_number_id or '',
                'custom_lot_no': custom_lot_number_id or '',
            })

        return data

    def _final_vals_to_lines(self, final_vals, level):
        lines = []

        for data in final_vals:
            lines.append({
                'id': data['model_id'],
                'model': data['model'],
                'model_id': data['model_id'],
                'parent_id': data['parent_id'],
                'usage': data.get('usage', False),
                'is_used': data.get('is_used', False),
                'lot_name': data.get('lot_name', False),
                'lot_id': data.get('lot_id', False),
                'reference': data.get('reference_id', False),
                'location_source': data.get('location_source', False),
                'location_destination': data.get('location_destination', False),
                'partner_id': data.get('partner_id', False),
                'picking_type_code': data.get('picking_type_code', False),
                'res_id': data.get('res_id', False),
                'res_model': data.get('res_model', False),

                # IMPORTANT
                'columns': [
                    data.get('reference_id', False),
                    data.get('product_id', False),
                    format_datetime(
                        self.env,
                        data.get('date', False),
                        tz=False,
                        dt_format=False
                    ),

                    # Serial No
                    data.get('lot_name', False),

                    # New Column
                    data.get('grn_no', ''),

                    # New Column
                    data.get('custom_lot_no', ''),

                    # Existing Columns
                    data.get('location_source', False),
                    data.get('location_destination', False),
                    data.get('product_qty_uom', 0),
                ],

                'level': level,
                'unfoldable': data['unfoldable'],
            })

        return lines