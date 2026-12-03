from odoo import api, fields, models


class AwImportForecast(models.Model):
    """Import Forecast & Reorder Advisor for UC4 foreign procurement planning."""

    _name = 'aw.import.forecast'
    _description = 'AW Import Forecast & Reorder Advisor'
    _order = 'product_id'

    name = fields.Char(
        string='Reference',
        compute='_compute_name',
        store=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        index=True,
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        required=True,
        domain=[('is_storable', '=', True)],
    )
    default_code = fields.Char(
        string='AW SKU',
        related='product_id.default_code',
        readonly=True,
    )
    categ_id = fields.Many2one(
        'product.category',
        string='Category',
        related='product_id.categ_id',
        readonly=True,
    )
    supplier_id = fields.Many2one(
        'res.partner',
        string='Primary Supplier',
        compute='_compute_supplier_defaults',
        store=True,
        readonly=False,
    )

    # Configurable forecasting inputs (explicitly distinguish verified vs demo assumption)
    avg_daily_demand = fields.Float(
        string='Avg Daily Demand (Rolls/Day)',
        default=0.0,
        digits=(12, 2),
        help='Historical average daily demand. Set manually or mark as Demo Assumption when sales history is unavailable.',
    )
    demand_source = fields.Selection(
        [
            ('missing', 'Missing Historical Sales Data'),
            ('demo_assumption', 'Demo Assumption (Not Verified History)'),
            ('verified_history', 'Verified Sales History'),
        ],
        string='Demand Data Status',
        default='missing',
        required=True,
    )
    supplier_lead_time = fields.Integer(
        string='Supplier Lead Time (Days)',
        default=0,
        help='Total procurement/transit lead time in days.',
    )
    lead_time_source = fields.Selection(
        [
            ('missing', 'Missing Lead Time'),
            ('demo_assumption', 'Demo Assumption / Schedule Estimate'),
            ('verified_history', 'Verified Supplier SLA'),
        ],
        string='Lead Time Status',
        default='missing',
        required=True,
    )
    product_class = fields.Selection(
        [
            ('conventional', 'Conventional (14-Day Buffer)'),
            ('compostable', 'Compostable (30-Day Buffer)'),
        ],
        string='Buffer Class',
        default='conventional',
        required=True,
    )
    peak_season = fields.Boolean(
        string='Nov-Dec Peak (1.3x)',
        default=False,
    )
    next_vessel_eta = fields.Date(
        string='Next Vessel ETA',
        help='Optional vessel arrival reference from active import POs.',
    )
    assumption_notes = fields.Text(
        string='Notes / Explicit Assumptions',
    )

    # Live stock & incoming quantities
    qty_available = fields.Float(
        string='Available Stock',
        related='product_id.qty_available',
        readonly=True,
    )
    incoming_qty = fields.Float(
        string='Incoming PO Qty',
        related='product_id.incoming_qty',
        readonly=True,
    )

    # Computed formula outputs
    buffer_days = fields.Integer(
        string='Safety Buffer (Days)',
        compute='_compute_forecast',
    )
    seasonal_multiplier = fields.Float(
        string='Seasonal Multiplier',
        compute='_compute_forecast',
        digits=(4, 2),
    )
    total_cover_days = fields.Integer(
        string='Total Cover Days (Lead + Buffer)',
        compute='_compute_forecast',
    )
    gross_requirement = fields.Float(
        string='Gross Requirement',
        compute='_compute_forecast',
        digits=(12, 2),
    )
    recommended_reorder_qty = fields.Float(
        string='Recommended Reorder Qty',
        compute='_compute_forecast',
        digits=(12, 2),
    )
    calculation_breakdown = fields.Text(
        string='Formula & Calculation Breakdown',
        compute='_compute_forecast',
    )

    @api.depends('product_id')
    def _compute_name(self):
        for rec in self:
            rec.name = (
                f"Forecast: {rec.product_id.display_name}"
                if rec.product_id
                else self.env._("New Import Forecast")
            )

    @api.depends('product_id', 'company_id')
    def _compute_supplier_defaults(self):
        for rec in self:
            seller = rec.product_id.seller_ids.filtered(
                lambda s: not s.company_id or s.company_id == rec.company_id
            )[:1]
            rec.supplier_id = seller.partner_id if seller else False

    @api.depends(
        'avg_daily_demand',
        'demand_source',
        'supplier_lead_time',
        'lead_time_source',
        'product_class',
        'peak_season',
        'company_id',
        'product_id.qty_available',
        'product_id.incoming_qty',
        'next_vessel_eta',
    )
    def _compute_forecast(self):
        for rec in self:
            buf = 30 if rec.product_class == 'compostable' else 14
            mult = 1.3 if rec.peak_season else 1.0
            cover_days = max(0, rec.supplier_lead_time) + buf
            gross = max(0.0, rec.avg_daily_demand) * cover_days * mult
            product = rec.product_id.with_company(rec.company_id) if rec.product_id else False
            avail = product.qty_available if product else 0.0
            incoming = product.incoming_qty if product else 0.0
            reorder = max(0.0, gross - avail - incoming)

            rec.buffer_days = buf
            rec.seasonal_multiplier = mult
            rec.total_cover_days = cover_days
            rec.gross_requirement = gross
            rec.recommended_reorder_qty = reorder

            demand_lbl = dict(self._fields['demand_source'].selection).get(rec.demand_source)
            lt_lbl = dict(self._fields['lead_time_source'].selection).get(rec.lead_time_source)
            eta_txt = str(rec.next_vessel_eta) if rec.next_vessel_eta else 'Not scheduled'

            rec.calculation_breakdown = (
                f"Formula: MAX(0, (AvgDailyDemand * (LeadTime + BufferDays) * SeasonalMultiplier) - Available - Incoming)\n"
                f"Inputs:\n"
                f"  - Avg Daily Demand: {rec.avg_daily_demand:.2f} [{demand_lbl}]\n"
                f"  - Supplier Lead Time: {rec.supplier_lead_time} days [{lt_lbl}]\n"
                f"  - Safety Buffer: {buf} days ({rec.product_class})\n"
                f"  - Total Cover Days: {cover_days} days\n"
                f"  - Seasonal Multiplier: {mult:.2f}x\n"
                f"  - Available Stock: {avail:.2f}\n"
                f"  - Incoming PO Stock: {incoming:.2f}\n"
                f"  - Next Vessel ETA: {eta_txt}\n"
                f"Result:\n"
                f"  - Gross Requirement = {rec.avg_daily_demand:.2f} * {cover_days} * {mult:.2f} = {gross:.2f}\n"
                f"  - Net Reorder Qty = MAX(0, {gross:.2f} - {avail:.2f} - {incoming:.2f}) = {reorder:.2f}\n"
                f"Note: Manual approval required before creating any Purchase Order."
            )
