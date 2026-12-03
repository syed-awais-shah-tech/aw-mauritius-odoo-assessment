from datetime import timedelta
from markupsafe import Markup, escape

from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    # Customs & Shipment Milestone Tracking
    aw_import_ref = fields.Char(string='Import Ref (e.g. LP02JU26)', tracking=True)
    aw_vessel_name = fields.Char(string='Vessel / Voyage', tracking=True)
    aw_bl_number = fields.Char(string='Bill of Lading (B/L)', tracking=True)
    aw_container_no = fields.Char(string='Container No.', tracking=True)
    aw_seal_number = fields.Char(string='Container Seal No.', tracking=True)
    aw_port_eta = fields.Date(string='Port ETA', tracking=True)
    aw_store_ets = fields.Date(string='Store Arrival (ETS)', tracking=True)
    aw_tradenet_boe = fields.Char(string='TradeNet BOE Ref', tracking=True)
    aw_maccs_release = fields.Char(string='MACCS Release Notice', tracking=True)
    aw_env_permit_expiry = fields.Date(string='Env. Permit Expiry', tracking=True)

    aw_permit_status = fields.Selection(
        [
            ('missing', 'Pending Permit Info'),
            ('valid', 'Valid'),
            ('expiring_soon', 'Expiring Within 30 Days'),
            ('expired', 'Expired'),
        ],
        string='Env. Permit Status',
        compute='_compute_permit_status',
    )
    aw_customs_pending_note = fields.Char(
        string='Pending Customs Docs',
        compute='_compute_customs_pending_note',
    )

    # Import Forecasting Parameters
    aw_product_class = fields.Selection(
        [
            ('conventional', 'Conventional (2-Week / 14d Buffer)'),
            ('compostable', 'Compostable (1-Month / 30d Buffer)'),
        ],
        string='Buffer Class',
        default='conventional',
    )
    aw_peak_season = fields.Boolean(
        string='Nov-Dec Peak Multiplier (1.3x)',
        default=False,
    )
    aw_buffer_days = fields.Integer(
        string='Safety Buffer (Days)',
        compute='_compute_forecast_params',
    )
    aw_seasonal_multiplier = fields.Float(
        string='Seasonal Multiplier',
        compute='_compute_forecast_params',
        digits=(4, 2),
    )
    aw_forecast_note = fields.Char(
        string='Forecast Recommendation',
        compute='_compute_forecast_note',
    )

    @api.depends('aw_env_permit_expiry')
    def _compute_permit_status(self):
        today = fields.Date.context_today(self)
        soon_cutoff = today + timedelta(days=30)
        for rec in self:
            if not rec.aw_env_permit_expiry:
                rec.aw_permit_status = 'missing'
            elif rec.aw_env_permit_expiry < today:
                rec.aw_permit_status = 'expired'
            elif rec.aw_env_permit_expiry <= soon_cutoff:
                rec.aw_permit_status = 'expiring_soon'
            else:
                rec.aw_permit_status = 'valid'

    @api.depends('aw_tradenet_boe', 'aw_maccs_release', 'aw_env_permit_expiry')
    def _compute_customs_pending_note(self):
        for rec in self:
            missing = []
            if not rec.aw_tradenet_boe:
                missing.append('TradeNet BOE Ref')
            if not rec.aw_maccs_release:
                missing.append('MACCS Release Notice')
            if not rec.aw_env_permit_expiry:
                missing.append('Env. Permit Expiry')
            rec.aw_customs_pending_note = (
                self.env._("Pending client documents: %s") % ', '.join(missing)
                if missing
                else self.env._("All customs & permit references recorded.")
            )

    @api.depends('aw_product_class', 'aw_peak_season')
    def _compute_forecast_params(self):
        for rec in self:
            rec.aw_buffer_days = 30 if rec.aw_product_class == 'compostable' else 14
            rec.aw_seasonal_multiplier = 1.3 if rec.aw_peak_season else 1.0

    @api.depends('aw_product_class', 'aw_peak_season', 'date_planned', 'aw_port_eta')
    def _compute_forecast_note(self):
        for rec in self:
            buf = 30 if rec.aw_product_class == 'compostable' else 14
            mult = 1.3 if rec.aw_peak_season else 1.0
            anchor = rec.aw_port_eta or (rec.date_planned.date() if rec.date_planned else False)
            if anchor:
                cover_until = anchor + timedelta(days=buf)
                date_part = self.env._("Anchor %s + %sd buffer -> cover through %s") % (anchor, buf, cover_until)
            else:
                date_part = self.env._("%sd safety buffer") % buf
            rec.aw_forecast_note = self.env._("%s | Seasonal factor: %.1fx") % (date_part, mult)

    def action_check_env_permit_expiry(self):
        """Evaluate environmental permit expiry and schedule a reminder activity when due."""
        today = fields.Date.context_today(self)
        soon_cutoff = today + timedelta(days=30)
        todo_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)

        for rec in self:
            if not rec.aw_env_permit_expiry:
                continue
            if rec.aw_env_permit_expiry > soon_cutoff:
                continue

            is_expired = rec.aw_env_permit_expiry < today
            status_label = self.env._('EXPIRED') if is_expired else self.env._('EXPIRING SOON')
            summary = self.env._('Env. Permit %s (%s)') % (status_label, rec.aw_env_permit_expiry)

            existing = rec.activity_ids.filtered(
                lambda a: a.summary and a.summary == summary
            )
            if not existing:
                if todo_type:
                    rec.activity_schedule(
                        activity_type_id=todo_type.id,
                        date_deadline=rec.aw_env_permit_expiry,
                        summary=summary,
                        note=Markup(
                            '<p>Environmental Permit for import <b>%s</b> (%s) requires attention. '
                            'Expiry date: <b>%s</b>.</p>'
                        ) % (escape(rec.aw_import_ref or rec.name), escape(rec.partner_id.name), rec.aw_env_permit_expiry),
                        user_id=rec.user_id.id or self.env.user.id,
                    )

                rec.message_post(
                    body=Markup(
                        '<b>ENVIRONMENTAL PERMIT %s:</b> Expiry date <b>%s</b> for %s (%s).'
                    ) % (
                        escape(status_label),
                        rec.aw_env_permit_expiry,
                        escape(rec.aw_import_ref or rec.name),
                        escape(rec.partner_id.name),
                    )
                )
        return True

    @api.model
    def _cron_check_env_permit_expiry(self):
        """Daily scheduled job to alert on expiring/expired import environmental permits."""
        soon_cutoff = fields.Date.context_today(self) + timedelta(days=30)
        orders = self.search([
            ('state', '!=', 'cancel'),
            ('aw_env_permit_expiry', '!=', False),
            ('aw_env_permit_expiry', '<=', soon_cutoff),
        ])
        if orders:
            orders.action_check_env_permit_expiry()


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    aw_internal_sku = fields.Char(
        string='AW SKU',
        related='product_id.default_code',
        readonly=True,
    )
    aw_supplier_code = fields.Char(
        string='Supplier Ref',
        compute='_compute_supplier_cross_ref',
    )
    aw_supplier_product_name = fields.Char(
        string='Supplier Description',
        compute='_compute_supplier_cross_ref',
    )

    @api.depends('product_id', 'order_id.partner_id')
    def _compute_supplier_cross_ref(self):
        for line in self:
            if not line.product_id or not line.order_id.partner_id:
                line.aw_supplier_code = False
                line.aw_supplier_product_name = False
                continue
            seller = line.product_id.seller_ids.filtered(
                lambda s: s.partner_id == line.order_id.partner_id
                and (not s.company_id or s.company_id == line.company_id)
            )[:1]
            if seller:
                line.aw_supplier_code = seller.product_code or False
                line.aw_supplier_product_name = seller.product_name or line.product_id.name
            else:
                line.aw_supplier_code = False
                line.aw_supplier_product_name = line.product_id.name
