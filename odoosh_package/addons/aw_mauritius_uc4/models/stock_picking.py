from odoo import fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    # Receiving & Quality Inspection Criteria (from 06_Receiving_and_Quality_Example.pdf)
    aw_qc_shipment_identity = fields.Boolean(
        string='1. Shipment Identity Verified',
        tracking=True,
        help='Supplier, PO, container and seal number verified against packing list and commercial documents.',
    )
    aw_qc_arrival_condition = fields.Selection(
        [
            ('pending', 'Pending Inspection'),
            ('ok', 'Good Condition (No Visible Damage)'),
            ('damaged', 'Damaged — Photos Recorded & Import Notified'),
        ],
        string='2. Condition on Arrival',
        default='pending',
        tracking=True,
    )
    aw_qc_quantity_match = fields.Selection(
        [
            ('pending', 'Pending Count'),
            ('matched', 'Matched PO & Packing List'),
            ('discrepancy', 'Shortage / Excess / Damage Recorded'),
        ],
        string='3. Quantity Verification',
        default='pending',
        tracking=True,
    )
    aw_qc_product_identity = fields.Boolean(
        string='4. Product Identity Checked',
        tracking=True,
        help='Item description, dimensions, colour and material checked against approved order and reference sample.',
    )
    aw_qc_measurements_result = fields.Selection(
        [
            ('pending', 'Pending'),
            ('pass', 'Pass'),
            ('fail', 'Fail'),
        ],
        string='5. Measurements Pass/Fail',
        default='pending',
        tracking=True,
    )
    aw_qc_measurements_note = fields.Char(
        string='Measured Values / Permitted Range',
        help='Record measured results and permitted tolerances (tolerances require client confirmation).',
    )
    aw_qc_defects_note = fields.Text(
        string='6. Defects, Tester, Date & Evidence Ref',
        help='Record defect, affected quantity, tester, date, and attach photos in Chatter.',
    )
    aw_qc_storage_disposition = fields.Char(
        string='7. Storage Location & Authorized Disposition',
        tracking=True,
    )
