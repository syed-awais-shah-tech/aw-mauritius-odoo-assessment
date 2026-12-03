from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    state = fields.Selection(
        selection_add=[
            ('margin_hold', 'Low-Margin Hold'),
            ('peer_review', 'Pending Peer Review'),
        ],
        ondelete={
            'margin_hold': 'set default',
            'peer_review': 'set default',
        },
    )

    margin_approved = fields.Boolean(
        string='BDM Margin Approved',
        default=False,
        copy=False,
        tracking=True,
    )
    margin_approved_by = fields.Many2one(
        'res.users',
        string='Margin Approved By',
        readonly=True,
        copy=False,
    )
    margin_approved_at = fields.Datetime(
        string='Margin Approved At',
        readonly=True,
        copy=False,
    )

    credit_override_approved = fields.Boolean(
        string='BDM/MD Credit Override',
        default=False,
        copy=False,
        tracking=True,
    )
    credit_override_approved_by = fields.Many2one(
        'res.users',
        string='Credit Override By',
        readonly=True,
        copy=False,
    )
    credit_override_approved_at = fields.Datetime(
        string='Credit Override At',
        readonly=True,
        copy=False,
    )

    peer_reviewed_by = fields.Many2one(
        'res.users',
        string='Peer Validated By',
        readonly=True,
        copy=False,
    )
    peer_reviewed_at = fields.Datetime(
        string='Peer Validated At',
        readonly=True,
        copy=False,
    )

    aw_company_currency_id = fields.Many2one(
        'res.currency',
        string='Company Currency',
        related='company_id.currency_id',
        readonly=True,
    )
    aw_credit_exposure = fields.Monetary(
        string='Projected Credit Exposure',
        currency_field='aw_company_currency_id',
        compute='_compute_aw_credit_status',
    )
    aw_credit_exceeded = fields.Boolean(
        string='Credit Limit Exceeded',
        compute='_compute_aw_credit_status',
    )

    def _aw_get_partner_credit_exposure(self):
        """Return partner receivables plus confirmed uninvoiced sales exposure in company currency."""
        self.ensure_one()
        company = self.company_id or self.env.company
        partner = self.partner_id.commercial_partner_id.sudo()
        partner.invalidate_recordset(['credit', 'credit_to_invoice'])
        credit_to_invoice = partner.credit_to_invoice
        if not company.account_use_credit_limit:
            confirmed_orders = self.env['sale.order'].sudo().search([
                ('company_id', '=', company.id),
                ('partner_invoice_id.commercial_partner_id', '=', partner.id),
                ('state', '=', 'sale'),
                ('invoicing_closed', '=', False),
            ])
            credit_to_invoice = sum(
                o.currency_id._convert(o.amount_to_invoice, company.currency_id, company)
                if o.currency_id else o.amount_to_invoice
                for o in confirmed_orders
                if o.amount_to_invoice > 0
            )
        return partner.credit + credit_to_invoice

    @api.depends(
        'partner_id',
        'partner_id.commercial_partner_id.credit',
        'partner_id.commercial_partner_id.credit_to_invoice',
        'partner_id.commercial_partner_id.credit_limit',
        'amount_total',
        'currency_id',
        'state',
        'date_order',
    )
    def _compute_aw_credit_status(self):
        for order in self:
            partner = order.partner_id.commercial_partner_id.sudo()
            company = order.company_id or self.env.company
            order_total_company = order.currency_id._convert(
                order.amount_total,
                company.currency_id,
                company,
                (order.date_order.date() if order.date_order else fields.Date.context_today(order)),
            ) if order.currency_id else order.amount_total
            base_exposure = order._aw_get_partner_credit_exposure() if order.partner_id else 0.0
            projected = base_exposure if order.state in ('sale', 'cancel') else base_exposure + order_total_company
            order.aw_credit_exposure = projected
            order.aw_credit_exceeded = bool(
                partner.credit_limit > 0
                and float_compare(projected, partner.credit_limit, precision_digits=2) > 0
            )

    def _recompute_uc2_margins(self):
        """Force fresh cost and margin computation on quotation lines to prevent stale cache reads."""
        draft_orders = self.filtered(lambda o: o.state in ('draft', 'sent', 'margin_hold', 'peer_review'))
        if not draft_orders:
            return
        lines = draft_orders.order_line.with_context(uc2_skip_eval=True)
        lines._compute_purchase_price()
        lines._compute_margin()
        draft_orders.with_context(uc2_skip_eval=True)._compute_margin()

    def _is_low_margin(self):
        """Return True if order contains product lines and gross margin is below 16.00%."""
        self.ensure_one()
        product_lines = self.order_line.filtered(lambda l: not l.display_type)
        if not product_lines:
            return False
        if self.amount_untaxed > 0:
            return float_compare(self.margin_percent, 0.16, precision_digits=4) < 0
        return float_compare(self.margin, 0.0, precision_digits=2) < 0

    def _evaluate_margin_hold(self, reset_approvals=False):
        """Automatically evaluate the 16% margin rule when quotation pricing changes."""
        for order in self:
            if order.state not in ('draft', 'sent', 'margin_hold', 'peer_review'):
                continue
            if reset_approvals and (order.margin_approved or order.peer_reviewed_by):
                order.with_context(uc2_skip_eval=True).write({
                    'margin_approved': False,
                    'margin_approved_by': False,
                    'margin_approved_at': False,
                    'peer_reviewed_by': False,
                    'peer_reviewed_at': False,
                })
            order._recompute_uc2_margins()
            low_margin = order._is_low_margin()

            if low_margin and not order.margin_approved:
                if order.state != 'margin_hold':
                    order.with_context(uc2_skip_eval=True).write({'state': 'margin_hold'})
                    order.message_post(
                        body=Markup(
                            '<b>LOW-MARGIN HOLD (AUTO):</b> Gross margin is <b>%.2f%%</b> '
                            '(below AW\'s 16.00%% threshold). Escalated to BDM for digital approval.'
                        ) % (order.margin_percent * 100.0),
                        subtype_xmlid='mail.mt_note',
                    )
            elif order.state == 'margin_hold' and not low_margin:
                order.with_context(uc2_skip_eval=True).write({'state': 'draft'})
                order.message_post(
                    body=Markup(
                        '<b>MARGIN RESTORED:</b> Gross margin is now <b>%.2f%%</b> (&gt;= 16.00%%). '
                        'Returned to Quotation for Peer Review submission.'
                    ) % (order.margin_percent * 100.0),
                    subtype_xmlid='mail.mt_note',
                )

    _UC2_PROTECTED_FIELDS = frozenset({
        'margin_approved',
        'margin_approved_by',
        'margin_approved_at',
        'credit_override_approved',
        'credit_override_approved_by',
        'credit_override_approved_at',
        'peer_reviewed_by',
        'peer_reviewed_at',
    })

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get('uc2_skip_eval'):
            for vals in vals_list:
                if self._UC2_PROTECTED_FIELDS & set(vals.keys()):
                    raise UserError(self.env._(
                        "Approval and peer review fields cannot be set directly on creation."
                    ))
                if vals.get('state') in ('sale', 'peer_review'):
                    raise UserError(self.env._(
                        "Quotations cannot be created directly in '%s' state; use the UC2 review workflow."
                    ) % vals['state'])
        orders = super().create(vals_list)
        if not self.env.context.get('uc2_skip_eval'):
            orders._evaluate_margin_hold(reset_approvals=False)
        return orders

    def write(self, vals):
        if self.env.context.get('uc2_skip_eval'):
            return super().write(vals)

        if self._UC2_PROTECTED_FIELDS & set(vals.keys()):
            raise UserError(self.env._(
                "Approval and peer review fields can only be updated through authorized UC2 workflow actions."
            ))

        if 'state' in vals:
            target_state = vals['state']
            if target_state == 'sale' and not self.env.context.get('uc2_confirmed'):
                raise UserError(self.env._(
                    "Direct confirmation is blocked. Quotations must pass Peer Review via Peer Validate & Confirm."
                ))
            if target_state == 'peer_review' and not self.env.context.get('uc2_allow_peer_review'):
                for order in self:
                    order._recompute_uc2_margins()
                    if order._is_low_margin() and not order.margin_approved:
                        raise UserError(self.env._(
                            "Low-Margin Hold: Gross margin (%.2f%%) is below 16%% and cannot bypass BDM approval."
                        ) % (order.margin_percent * 100.0))
            if target_state == 'sent':
                for order in self:
                    if order.state == 'margin_hold' or (order._is_low_margin() and not order.margin_approved):
                        raise UserError(self.env._(
                            "Low-Margin Hold: Quotation %s cannot be marked as sent while awaiting BDM margin approval."
                        ) % order.name)

        pricing_fields = {'order_line', 'pricelist_id', 'partner_id', 'currency_id', 'fiscal_position_id', 'date_order'}
        pricing_changed = bool(pricing_fields & set(vals.keys()))

        res = super().write(vals)
        if pricing_changed:
            self._evaluate_margin_hold(reset_approvals=True)
        return res

    def action_submit_peer_review(self):
        for order in self:
            product_lines = order.order_line.filtered(lambda l: not l.display_type)
            if not product_lines:
                raise UserError(self.env._("Please add at least one product line before submitting."))

            order._recompute_uc2_margins()

            if order._is_low_margin() and not order.margin_approved:
                order.with_context(uc2_skip_eval=True).write({'state': 'margin_hold'})
                order.message_post(
                    body=Markup(
                        '<b>LOW-MARGIN HOLD:</b> Gross margin is <b>%.2f%%</b> '
                        '(below AW\'s 16.00%% threshold). Escalated to Business Development Manager (BDM) '
                        'for digital approval.'
                    ) % (order.margin_percent * 100.0),
                    subtype_xmlid='mail.mt_note',
                )
                continue

            order.with_context(uc2_skip_eval=True, uc2_allow_peer_review=True).write({'state': 'peer_review'})
            order.message_post(
                body=Markup(
                    'Submitted for <b>Mandatory Peer Review</b> by %s (Gross margin: <b>%.2f%%</b>). '
                    'An independent sales peer must validate and confirm.'
                ) % (escape(self.env.user.name), order.margin_percent * 100.0),
                subtype_xmlid='mail.mt_note',
            )
        return True

    def _check_bdm_authority(self):
        if not (
            self.env.user.has_group('aw_mauritius_uc2.group_aw_uc2_bdm_approver')
            or self.env.user.has_group('sales_team.group_sale_manager')
        ):
            raise UserError(self.env._(
                "Only the Business Development Manager (BDM / MD) can perform this approval."
            ))

    def action_approve_margin_bdm(self):
        self._check_bdm_authority()
        now = fields.Datetime.now()
        for order in self:
            order._recompute_uc2_margins()
            order.with_context(uc2_skip_eval=True, uc2_allow_peer_review=True).write({
                'margin_approved': True,
                'margin_approved_by': self.env.user.id,
                'margin_approved_at': now,
                'state': 'peer_review',
            })
            order.message_post(
                body=Markup(
                    '<b>BDM MARGIN EXCEPTION APPROVED</b> by %s (Margin: <b>%.2f%%</b>). '
                    'Order moved to Pending Peer Review.'
                ) % (escape(self.env.user.name), order.margin_percent * 100.0),
                subtype_xmlid='mail.mt_note',
            )
        return True

    def action_approve_credit_override(self):
        self._check_bdm_authority()
        now = fields.Datetime.now()
        for order in self:
            order.with_context(uc2_skip_eval=True).write({
                'credit_override_approved': True,
                'credit_override_approved_by': self.env.user.id,
                'credit_override_approved_at': now,
            })
            order.message_post(
                body=Markup(
                    '<b>CREDIT LIMIT OVERRIDE APPROVED</b> by %s.'
                ) % escape(self.env.user.name),
                subtype_xmlid='mail.mt_note',
            )
        return True

    def _check_uc2_confirm_rules(self):
        """Enforce all UC2 governance controls prior to Sales Order confirmation."""
        if not (
            self.env.user.has_group('aw_mauritius_uc2.group_aw_uc2_peer_reviewer')
            or self.env.user.has_group('sales_team.group_sale_manager')
        ):
            raise UserError(self.env._(
                "Only an authorized Independent Peer Reviewer can validate and confirm quotations."
            ))

        for order in self:
            if order.state != 'peer_review':
                raise UserError(self.env._(
                    "This quotation (%s) is in state '%s' and must be in Pending Peer Review before confirmation."
                ) % (order.name, order.state))

            order._recompute_uc2_margins()
            if order._is_low_margin() and not order.margin_approved:
                raise UserError(self.env._(
                    "Low-Margin Hold: Gross margin is %.2f%% (below 16%%). "
                    "BDM approval is required before this quotation can be confirmed."
                ) % (order.margin_percent * 100.0))

            partner = order.partner_id.commercial_partner_id.sudo()
            if order.aw_credit_exceeded and not order.credit_override_approved:
                raise UserError(self.env._(
                    "Account Delivery / Credit Hold: Customer '%s' projected exposure (%.2f) "
                    "exceeds credit limit (%.2f). BDM or MD approval is required."
                ) % (partner.name, order.aw_credit_exposure, partner.credit_limit))

            if order.create_uid == self.env.user:
                raise UserError(self.env._(
                    "Segregation of Duties Violation: You prepared this quotation (%s). "
                    "An independent sales peer must validate and confirm it."
                ) % order.name)

    def action_confirm(self):
        self._check_uc2_confirm_rules()
        now = fields.Datetime.now()
        self.with_context(uc2_skip_eval=True, uc2_confirmed=True).write({
            'state': 'draft',
            'peer_reviewed_by': self.env.user.id,
            'peer_reviewed_at': now,
        })
        for order in self:
            order.message_post(
                body=Markup(
                    '<b>PEER REVIEW VALIDATED &amp; CONFIRMED</b> by %s. '
                    'Sales Order confirmation initiated.'
                ) % escape(self.env.user.name),
                subtype_xmlid='mail.mt_note',
            )
        return super(SaleOrder, self.with_context(uc2_skip_eval=True, uc2_confirmed=True)).action_confirm()

    def _action_confirm(self):
        if not self.env.context.get('uc2_confirmed'):
            self._check_uc2_confirm_rules()
        return super()._action_confirm()

    def action_draft(self):
        res = super(SaleOrder, self.with_context(uc2_skip_eval=True)).action_draft()
        self.with_context(uc2_skip_eval=True).write({
            'margin_approved': False,
            'margin_approved_by': False,
            'margin_approved_at': False,
            'credit_override_approved': False,
            'credit_override_approved_by': False,
            'credit_override_approved_at': False,
            'peer_reviewed_by': False,
            'peer_reviewed_at': False,
        })
        self._evaluate_margin_hold(reset_approvals=False)
        return res

    def action_quotation_send(self):
        for order in self:
            if order.state == 'margin_hold':
                raise UserError(self.env._(
                    "Low-Margin Hold: Quotation %s cannot be sent while awaiting BDM margin approval."
                ) % order.name)
        return super().action_quotation_send()


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        if not self.env.context.get('uc2_skip_eval'):
            lines.mapped('order_id')._evaluate_margin_hold(reset_approvals=True)
        return lines

    def write(self, vals):
        if not self.env.context.get('uc2_skip_eval') and 'purchase_price' in vals:
            if not (
                self.env.user.has_group('aw_mauritius_uc2.group_aw_uc2_bdm_approver')
                or self.env.user.has_group('sales_team.group_sale_manager')
            ):
                raise UserError(self.env._("You cannot manually override product cost on quotation lines."))

        res = super().write(vals)
        if not self.env.context.get('uc2_skip_eval'):
            trigger_fields = {
                'product_id', 'product_uom_qty', 'price_unit', 'discount',
                'product_uom_id', 'tax_ids', 'margin', 'margin_percent', 'purchase_price',
            }
            if trigger_fields & set(vals.keys()):
                self.mapped('order_id')._evaluate_margin_hold(reset_approvals=True)
        return res

    def unlink(self):
        orders = self.mapped('order_id')
        res = super().unlink()
        if not self.env.context.get('uc2_skip_eval') and orders:
            orders._evaluate_margin_hold(reset_approvals=True)
        return res
