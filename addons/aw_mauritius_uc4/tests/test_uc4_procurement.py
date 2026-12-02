from datetime import timedelta

from odoo import fields
from odoo.tests.common import TransactionCase


class TestUC4Procurement(TransactionCase):
    """Automated tests for AW Mauritius UC4 Foreign Procurement & Customs Tracking."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.usd = cls.env.ref('base.USD')
        cls.mur = cls.env.ref('base.MUR')
        cls.linpac = cls.env['res.partner'].create({
            'name': 'Test LINPAC',
            'supplier_rank': 1,
        })
        cls.ginnva = cls.env['res.partner'].create({
            'name': 'Test Ginnva',
            'supplier_rank': 1,
        })
        cls.prod_film = cls.env['product.product'].create({
            'name': 'Test Cling Film',
            'default_code': 'TEST-FILM',
            'type': 'consu',
            'is_storable': True,
        })
        cls.prod_tape = cls.env['product.product'].create({
            'name': 'Test Masking Tape',
            'default_code': 'TEST-TAPE',
            'type': 'consu',
            'is_storable': True,
        })
        cls.env['product.supplierinfo'].create({
            'partner_id': cls.linpac.id,
            'product_tmpl_id': cls.prod_film.product_tmpl_id.id,
            'product_code': False,
            'product_name': 'LINCLAIR PVC cling film test',
            'price': 10.40,
            'currency_id': cls.usd.id,
        })
        cls.env['product.supplierinfo'].create({
            'partner_id': cls.ginnva.id,
            'product_tmpl_id': cls.prod_tape.product_tmpl_id.id,
            'product_code': '339C',
            'product_name': 'GINNVA masking tape test',
            'price': 0.362,
            'currency_id': cls.usd.id,
        })

    def test_01_supplier_cross_reference_no_fabrication(self):
        """Supplier codes render for Ginnva without fabricating missing LINPAC codes."""
        po_linpac = self.env['purchase.order'].create({
            'partner_id': self.linpac.id,
            'currency_id': self.usd.id,
            'order_line': [(0, 0, {
                'product_id': self.prod_film.id,
                'product_qty': 10,
                'price_unit': 10.40,
            })],
        })
        po_ginnva = self.env['purchase.order'].create({
            'partner_id': self.ginnva.id,
            'currency_id': self.usd.id,
            'order_line': [(0, 0, {
                'product_id': self.prod_tape.id,
                'product_qty': 100,
                'price_unit': 0.362,
            })],
        })
        self.assertFalse(po_linpac.order_line.aw_supplier_code)
        self.assertEqual(po_linpac.order_line.aw_internal_sku, 'TEST-FILM')
        self.assertEqual(po_linpac.order_line.aw_supplier_product_name, 'LINCLAIR PVC cling film test')

        self.assertEqual(po_ginnva.order_line.aw_supplier_code, '339C')
        self.assertEqual(po_ginnva.order_line.aw_internal_sku, 'TEST-TAPE')
        self.assertEqual(po_ginnva.order_line.aw_supplier_product_name, 'GINNVA masking tape test')

    def test_02_env_permit_expiry_alert_and_cron(self):
        """Expiring/expired environmental permits trigger status, Chatter log, and activity."""
        today = fields.Date.context_today(self.env.user)
        po = self.env['purchase.order'].create({
            'partner_id': self.linpac.id,
            'aw_import_ref': 'TEST-LP01',
            'aw_env_permit_expiry': today + timedelta(days=10),
        })
        self.assertEqual(po.aw_permit_status, 'expiring_soon')
        self.env['purchase.order']._cron_check_env_permit_expiry()
        self.assertTrue(po.activity_ids.filtered(lambda a: 'Env. Permit' in (a.summary or '')))

        # Second cron run should not duplicate activities
        count_before = len(po.activity_ids)
        self.env['purchase.order']._cron_check_env_permit_expiry()
        self.assertEqual(len(po.activity_ids), count_before)

    def test_03_import_forecast_formula(self):
        """Forecast computes conventional (14d) / compostable (30d) buffers and 1.3x peak."""
        fc = self.env['aw.import.forecast'].create({
            'product_id': self.prod_film.id,
            'avg_daily_demand': 10.0,
            'demand_source': 'demo_assumption',
            'supplier_lead_time': 46,
            'lead_time_source': 'demo_assumption',
            'product_class': 'conventional',
            'peak_season': True,
        })
        # (10 * (46 + 14) * 1.3) - 0 - 0 = 780.0
        self.assertEqual(fc.buffer_days, 14)
        self.assertEqual(fc.seasonal_multiplier, 1.3)
        self.assertEqual(fc.total_cover_days, 60)
        self.assertAlmostEqual(fc.gross_requirement, 780.0)
        self.assertAlmostEqual(fc.recommended_reorder_qty, 780.0)

        fc.write({'product_class': 'compostable', 'peak_season': False})
        # (10 * (46 + 30) * 1.0) = 760.0
        self.assertEqual(fc.buffer_days, 30)
        self.assertAlmostEqual(fc.recommended_reorder_qty, 760.0)
