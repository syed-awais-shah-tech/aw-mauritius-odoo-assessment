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

        # LINPAC PDF renders '-' without fabricating missing supplier code
        html_bytes, _ = self.env['ir.actions.report']._render_qweb_html(
            'purchase.report_purchaseorder', po_linpac.ids
        )
        html = html_bytes.decode('utf-8')
        self.assertIn('LINCLAIR PVC cling film test', html)
        self.assertIn('>-<', html.replace('\n', '').replace(' ', ''))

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

        # Second cron run via ir.cron XML record should not duplicate activities or Chatter notifications
        count_before = len(po.activity_ids)
        msg_count_before = len(po.message_ids)
        cron = self.env.ref('aw_mauritius_uc4.ir_cron_aw_env_permit_expiry')
        self.assertTrue(cron.active)
        cron.ir_actions_server_id.run()
        self.assertEqual(len(po.activity_ids), count_before)
        self.assertEqual(len(po.message_ids), msg_count_before)

        # Transitioning to expired updates status and issues new expiry alert
        po.write({'aw_env_permit_expiry': today - timedelta(days=2)})
        self.assertEqual(po.aw_permit_status, 'expired')
        cron.ir_actions_server_id.run()
        self.assertTrue(po.activity_ids.filtered(lambda a: 'EXPIRED' in (a.summary or '')))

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

        # Verify live available stock + incoming PO qty subtraction
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        self.env['stock.quant']._update_available_quantity(self.prod_film, warehouse.lot_stock_id, 100.0)
        po_incoming = self.env['purchase.order'].create({
            'partner_id': self.linpac.id,
            'currency_id': self.usd.id,
            'order_line': [(0, 0, {
                'product_id': self.prod_film.id,
                'product_qty': 60.0,
                'price_unit': 10.40,
            })],
        })
        po_incoming.button_confirm()
        fc.invalidate_recordset()
        # 760.0 - 100.0 - 60.0 = 600.0
        self.assertAlmostEqual(fc.recommended_reorder_qty, 600.0)

    def test_04_multi_company_forecast_and_po_report_odoo20(self):
        """Forecast enforces multi-company ir.access rules and PO QWeb report renders supplier cross-ref."""
        from odoo.exceptions import AccessError

        company_b = self.env['res.company'].create({'name': 'AW Subsidiary B'})
        grp_po = self.env.ref('purchase.group_purchase_user')
        user_b = self.env['res.users'].create({
            'name': 'Sub B Buyer',
            'login': 'test_uc4_sub_b',
            'email': 'sub_b@awmauritius.com',
            'company_id': company_b.id,
            'company_ids': [(6, 0, [company_b.id])],
            'group_ids': [(6, 0, [grp_po.id])],
        })

        fc_a = self.env['aw.import.forecast'].create({
            'product_id': self.prod_film.id,
            'company_id': self.env.company.id,
            'avg_daily_demand': 5.0,
            'demand_source': 'demo_assumption',
            'supplier_lead_time': 30,
            'lead_time_source': 'demo_assumption',
        })
        with self.assertRaises(AccessError):
            fc_a.with_user(user_b).read(['name'])

        po_ginnva = self.env['purchase.order'].create({
            'partner_id': self.ginnva.id,
            'currency_id': self.usd.id,
            'aw_import_ref': 'TEST-GINNVA-20',
            'aw_container_no': 'MNBU4027030',
            'order_line': [(0, 0, {
                'product_id': self.prod_tape.id,
                'product_qty': 10,
                'price_unit': 0.362,
            })],
        })
        html_bytes, _ = self.env['ir.actions.report']._render_qweb_html(
            'purchase.report_purchaseorder', po_ginnva.ids
        )
        html = html_bytes.decode('utf-8')
        self.assertIn('339C', html)
        self.assertIn('GINNVA masking tape test', html)
        self.assertIn('MNBU4027030', html)

    def test_05_customs_receiving_qc_stock_and_landed_cost(self):
        """End-to-end foreign PO -> customs milestones -> receiving QC -> stock receipt -> shared landed cost."""
        today = fields.Date.context_today(self.env.user)
        categ_lc = self.env.ref('product.product_category_goods').copy({
            'property_cost_method': 'average',
            'property_valuation': 'periodic',
        })
        self.prod_film.categ_id = categ_lc
        self.prod_tape.categ_id = categ_lc

        po_linpac = self.env['purchase.order'].create({
            'partner_id': self.linpac.id,
            'currency_id': self.usd.id,
            'aw_import_ref': 'LP02JU26',
            'aw_vessel_name': 'MSC TEST 01',
            'aw_bl_number': 'JC202607036',
            'aw_container_no': 'MNBU4027030',
            'aw_seal_number': 'ML-CN7951038',
            'aw_port_eta': today + timedelta(days=14),
            'aw_store_ets': today + timedelta(days=18),
            'order_line': [(0, 0, {
                'product_id': self.prod_film.id,
                'product_qty': 10,
                'price_unit': 10.40,
            })],
        })
        self.assertIn('Pending client documents', po_linpac.aw_customs_pending_note)

        po_linpac.write({
            'aw_tradenet_boe': 'BOE-2026-001',
            'aw_maccs_release': 'MACCS-2026-001',
            'aw_env_permit_expiry': today + timedelta(days=90),
        })
        self.assertEqual(po_linpac.aw_permit_status, 'valid')
        self.assertEqual(po_linpac.aw_customs_pending_note, 'All customs & permit references recorded.')

        po_ginnva = self.env['purchase.order'].create({
            'partner_id': self.ginnva.id,
            'currency_id': self.usd.id,
            'aw_import_ref': 'GN02JU26',
            'aw_container_no': 'MNBU4027030',
            'order_line': [(0, 0, {
                'product_id': self.prod_tape.id,
                'product_qty': 100,
                'price_unit': 0.50,
            })],
        })

        po_linpac.button_confirm()
        po_ginnva.button_confirm()
        receipt_linpac = po_linpac.picking_ids[:1]
        receipt_ginnva = po_ginnva.picking_ids[:1]
        self.assertTrue(receipt_linpac and receipt_ginnva)

        # Record 7 Receiving & Quality Checklist criteria and validate receipts
        receipt_linpac.write({
            'aw_qc_shipment_identity': True,
            'aw_qc_arrival_condition': 'ok',
            'aw_qc_quantity_match': 'matched',
            'aw_qc_product_identity': True,
            'aw_qc_measurements_result': 'pass',
            'aw_qc_measurements_note': '350mm x 1500m within tolerance',
            'aw_qc_defects_note': 'None',
            'aw_qc_storage_disposition': 'RACK-A1 / Released',
        })
        receipt_linpac.button_validate()
        receipt_ginnva.button_validate()
        self.assertEqual(receipt_linpac.state, 'done')
        self.assertEqual(receipt_ginnva.state, 'done')
        self.assertGreaterEqual(self.prod_film.qty_available, 10.0)
        self.assertGreaterEqual(self.prod_tape.qty_available, 100.0)

        # Shared-container landed cost apportionment across both incoming receipts
        lc_service = self.env['product.product'].create({
            'name': 'Sea Freight & Customs Duty',
            'type': 'service',
            'landed_cost_ok': True,
            'split_method_landed_cost': 'by_current_cost_price',
        })
        journal = self.env['account.journal'].search([('type', '=', 'general')], limit=1)
        if not journal:
            journal = self.env['account.journal'].create({
                'name': 'Miscellaneous Test',
                'code': 'MISCT',
                'type': 'general',
            })
        landed_cost = self.env['stock.landed.cost'].create({
            'account_journal_id': journal.id,
            'picking_ids': [(6, 0, [receipt_linpac.id, receipt_ginnva.id])],
            'cost_lines': [(0, 0, {
                'product_id': lc_service.id,
                'name': 'Shared Container MNBU4027030 Freight',
                'split_method': 'by_current_cost_price',
                'price_unit': 500.0,
            })],
        })
        landed_cost.compute_landed_cost()
        self.assertEqual(len(landed_cost.valuation_adjustment_lines), 2)
        self.assertAlmostEqual(
            sum(landed_cost.valuation_adjustment_lines.mapped('additional_landed_cost')),
            500.0,
            places=2,
        )
        landed_cost.button_validate()
        self.assertEqual(landed_cost.state, 'done')
