from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    # Customs & Shipment Milestone Tracking
    aw_import_ref = fields.Char(string='Import Ref (e.g. LP02JU26)', tracking=True)
    aw_vessel_name = fields.Char(string='Vessel / Voyage', tracking=True)
    aw_bl_number = fields.Char(string='Bill of Lading (B/L)', tracking=True)
    aw_container_no = fields.Char(string='Container & Seal No.', tracking=True)
    aw_port_eta = fields.Date(string='Port ETA', tracking=True)
    aw_store_ets = fields.Date(string='Store Arrival (ETS)', tracking=True)
    aw_tradenet_boe = fields.Char(string='TradeNet BOE Ref', tracking=True)
    aw_maccs_release = fields.Char(string='MACCS Release Notice', tracking=True)
    aw_env_permit_expiry = fields.Date(string='Env. Permit Expiry', tracking=True)

    # Import Forecasting Parameters
    aw_product_class = fields.Selection([
        ('conventional', 'Conventional (2-Week Buffer)'),
        ('compostable', 'Compostable (1-Month Buffer)'),
    ], string='Buffer Class', default='conventional')

    aw_peak_season = fields.Boolean(
        string='Nov-Dec Peak Multiplier (1.3x)',
        default=False
    )

    aw_forecast_note = fields.Char(
        string='Forecast Recommendation',
        compute='_compute_forecast_note'
    )

    @api.depends('aw_product_class', 'aw_peak_season', 'date_planned')
    def _compute_forecast_note(self):
        for rec in self:
            buf = '14 days' if rec.aw_product_class == 'conventional' else '30 days'
            mult = '1.3x (Nov-Dec Peak Active)' if rec.aw_peak_season else '1.0x (Standard)'

            rec.aw_forecast_note = (
                f"Lead time + {buf} safety buffer | Seasonal factor: {mult}"
            )
