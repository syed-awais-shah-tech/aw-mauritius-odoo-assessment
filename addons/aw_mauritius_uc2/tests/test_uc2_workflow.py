from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase


class TestUC2Workflow(TransactionCase):
    """End-to-end tests for UC2 Margin Guardrail, BDM Approval, SoD Peer Review & Credit Hold."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        grp_rep = cls.env.ref('sales_team.group_sale_salesman')
        grp_peer = cls.env.ref('aw_mauritius_uc2.group_aw_uc2_peer_reviewer')
        grp_bdm = cls.env.ref('aw_mauritius_uc2.group_aw_uc2_bdm_approver')
        grp_stock = cls.env.ref('stock.group_stock_user')

        cls.rep = cls.env['res.users'].create({
            'name': 'Test Rep',
            'login': 'test_uc2_rep',
            'email': 'test_rep@awmauritius.com',
            'group_ids': [(6, 0, [grp_rep.id, grp_stock.id])],
        })
        cls.peer = cls.env['res.users'].create({
            'name': 'Test Peer',
            'login': 'test_uc2_peer',
            'email': 'test_peer@awmauritius.com',
            'group_ids': [(6, 0, [grp_peer.id, grp_stock.id])],
        })
        cls.bdm = cls.env['res.users'].create({
            'name': 'Test BDM',
            'login': 'test_uc2_bdm',
            'email': 'test_bdm@awmauritius.com',
            'group_ids': [(6, 0, [grp_bdm.id, grp_stock.id])],
        })

        cls.product = cls.env['product.product'].create({
            'name': 'UC2 Test Film',
            'default_code': 'UC2-TEST',
            'type': 'consu',
            'is_storable': True,
            'standard_price': 500.0,
            'list_price': 700.0,
        })
        cls.customer = cls.env['res.partner'].create({
            'name': 'UC2 Credit Test Customer',
            'customer_rank': 1,
            'credit_limit': 5000.0,
            'use_partner_credit_limit': True,
        })

    def test_01_high_margin_peer_review_and_sod(self):
        """TEST 1, 4, 5: >=16% margin enters peer_review, blocks self-confirm, peer confirms & creates delivery."""
        # 500 cost, 700 price => 28.57% margin
        so = self.env['sale.order'].with_user(self.rep).create({
            'partner_id': self.customer.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 2,
                'price_unit': 700.0,
            })],
        })
        self.assertEqual(so.state, 'draft')
        so.with_user(self.rep).action_submit_peer_review()
        self.assertEqual(so.state, 'peer_review')

        # Rep cannot confirm own quotation (SoD)
        with self.assertRaises(UserError):
            so.with_user(self.rep).action_confirm()

        # Peer validates & confirms, then valid order completes outgoing delivery
        so.with_user(self.peer).action_confirm()
        self.assertEqual(so.state, 'sale')
        self.assertEqual(so.peer_reviewed_by, self.peer)
        self.assertTrue(so.peer_reviewed_at)
        self.assertTrue(so.picking_ids)

        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        self.env['stock.quant']._update_available_quantity(self.product, warehouse.lot_stock_id, 20.0)
        picking = so.picking_ids[:1]
        picking.action_assign()
        self.assertFalse(picking.aw_credit_hold)
        picking.button_validate()
        self.assertEqual(picking.state, 'done')

    def test_02_low_margin_auto_hold_bdm_approve_and_bypass_blocked(self):
        """TEST 2 & 3: <16% auto-holds, line edit after BDM approval re-holds, BDM approves -> peer confirms."""
        # 500 cost, 550 price => 9.09% margin
        so = self.env['sale.order'].with_user(self.rep).create({
            'partner_id': self.customer.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 2,
                'price_unit': 550.0,
            })],
        })
        self.assertEqual(so.state, 'margin_hold')

        # Rep and Peer cannot approve margin exception
        with self.assertRaises(UserError):
            so.with_user(self.rep).action_approve_margin_bdm()
        with self.assertRaises(UserError):
            so.with_user(self.peer).action_approve_margin_bdm()

        # Cannot confirm while on margin_hold
        with self.assertRaises(UserError):
            so.with_user(self.peer).action_confirm()

        # Marc (BDM) approves margin exception -> peer_review
        so.with_user(self.bdm).action_approve_margin_bdm()
        self.assertEqual(so.state, 'peer_review')
        self.assertTrue(so.margin_approved)
        self.assertEqual(so.margin_approved_by, self.bdm)
        self.assertTrue(so.margin_approved_at)

        # Bypass attempt: lowering price resets margin_approved and re-enters margin_hold
        so.with_user(self.rep).write({'order_line': [(1, so.order_line.id, {'price_unit': 520.0})]})
        self.assertFalse(so.margin_approved)
        self.assertEqual(so.state, 'margin_hold')

        # Re-approve by BDM, then confirm by Peer
        so.with_user(self.bdm).action_approve_margin_bdm()
        so.with_user(self.peer).action_confirm()
        self.assertEqual(so.state, 'sale')

    def test_03_credit_limit_block_and_override(self):
        """TEST 6 & 7: Exceeding credit limit blocks confirmation until BDM/MD credit override."""
        # 10 * 700 = 7000 > 5000 credit limit
        so = self.env['sale.order'].with_user(self.rep).create({
            'partner_id': self.customer.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 10,
                'price_unit': 700.0,
            })],
        })
        so.with_user(self.rep).action_submit_peer_review()
        self.assertTrue(so.aw_credit_exceeded)

        with self.assertRaises(UserError):
            so.with_user(self.peer).action_confirm()

        with self.assertRaises(UserError):
            so.with_user(self.rep).action_approve_credit_override()

        so.with_user(self.bdm).action_approve_credit_override()
        self.assertTrue(so.credit_override_approved)
        self.assertEqual(so.credit_override_approved_by, self.bdm)

        so.with_user(self.peer).action_confirm()
        self.assertEqual(so.state, 'sale')

    def test_04_peer_cannot_self_confirm_and_delivery_hold_blocks(self):
        """SoD blocks a Peer Reviewer from confirming their own quotation, and Delivery Hold blocks over-limit dispatch."""
        # Peer creates a quotation and tries to self-confirm -> SoD error
        so_self = self.env['sale.order'].with_user(self.peer).create({
            'partner_id': self.customer.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 2,
                'price_unit': 700.0,
            })],
        })
        so_self.with_user(self.peer).action_submit_peer_review()
        with self.assertRaisesRegex(UserError, 'Segregation of Duties Violation'):
            so_self.with_user(self.peer).action_confirm()

        # Confirmed order whose customer later exceeds credit limit triggers Account Delivery Hold
        so_deliv = self.env['sale.order'].with_user(self.rep).create({
            'partner_id': self.customer.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 5,
                'price_unit': 700.0,
            })],
        })
        so_deliv.with_user(self.rep).action_submit_peer_review()
        so_deliv.with_user(self.peer).action_confirm()
        # Lower credit limit below exposure (3500 > 2000) without override -> picking blocked
        self.customer.credit_limit = 2000.0
        picking = so_deliv.picking_ids[:1]
        self.assertTrue(picking.aw_credit_hold)
        with self.assertRaisesRegex(UserError, 'Account Delivery Hold'):
            picking.button_validate()

        # After BDM/MD overrides credit hold, delivery validation succeeds
        so_deliv.with_user(self.bdm).action_approve_credit_override()
        self.assertFalse(picking.aw_credit_hold)
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        self.env['stock.quant']._update_available_quantity(self.product, warehouse.lot_stock_id, 20.0)
        picking.action_assign()
        picking.button_validate()
        self.assertEqual(picking.state, 'done')

    def test_05_rpc_bypass_and_line_recompute_odoo20(self):
        """Direct RPC state/approval tampering is blocked and Odoo 20 UoM/margin edits trigger re-evaluation."""
        # Cannot create directly in sale/peer_review or with margin_approved=True
        with self.assertRaises(UserError):
            self.env['sale.order'].with_user(self.rep).create({
                'partner_id': self.customer.id,
                'state': 'sale',
            })
        with self.assertRaises(UserError):
            self.env['sale.order'].with_user(self.rep).create({
                'partner_id': self.customer.id,
                'margin_approved': True,
            })

        so = self.env['sale.order'].with_user(self.rep).create({
            'partner_id': self.customer.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 2,
                'price_unit': 550.0,
            })],
        })
        self.assertEqual(so.state, 'margin_hold')

        # Cannot spoof approval fields or force state transitions via write()
        with self.assertRaises(UserError):
            so.with_user(self.rep).write({'margin_approved': True})
        with self.assertRaises(UserError):
            so.with_user(self.rep).write({'credit_override_approved': True})
        with self.assertRaises(UserError):
            so.with_user(self.rep).write({'state': 'sale'})
        with self.assertRaises(UserError):
            so.with_user(self.rep).write({'state': 'sent'})
        with self.assertRaises(UserError):
            so.with_user(self.rep).action_quotation_send()

        # Spoofing line margin via write() recomputes true low margin and stays on hold
        so.order_line.with_user(self.rep).write({'margin': 9999.0, 'margin_percent': 0.80})
        self.assertEqual(so.state, 'margin_hold')
        self.assertLess(so.margin_percent, 0.16)

        # Updating tax_ids or product_uom_id on an approved line resets BDM approval;
        # when list_price keeps margin < 16%, order re-enters margin_hold.
        so.with_user(self.bdm).action_approve_margin_bdm()
        self.assertTrue(so.margin_approved)
        so.order_line.with_user(self.rep).write({'tax_ids': [(5, 0, 0)]})
        self.assertFalse(so.margin_approved)
        self.assertEqual(so.state, 'margin_hold')

        # Updating product_uom_id on an approved line also resets BDM approval
        so.with_user(self.bdm).action_approve_margin_bdm()
        self.assertTrue(so.margin_approved)
        uom_unit = self.env.ref('uom.product_uom_unit')
        so.order_line.with_user(self.rep).write({'product_uom_id': uom_unit.id})
        self.assertFalse(so.margin_approved)
