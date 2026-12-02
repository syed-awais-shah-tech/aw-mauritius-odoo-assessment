from odoo import api, fields, models, _
from odoo.exceptions import UserError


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

    credit_override_approved = fields.Boolean(
        string='BDM/MD Credit Override',
        default=False,
        copy=False,
        tracking=True,
    )

    peer_reviewed_by = fields.Many2one(
        'res.users',
        string='Peer Validated By',
        readonly=True,
        copy=False,
    )

    def action_submit_peer_review(self):
        for order in self:
            if not order.order_line:
                raise UserError(
                    _("Please add at least one product line before submitting.")
                )

            # Check the 16% gross margin requirement.
            if (
                order.amount_untaxed > 0
                and order.margin_percent < 0.16
                and not order.margin_approved
            ):
                order.state = 'margin_hold'

                order.message_post(
                    body=_(
                        "<b>LOW-MARGIN HOLD:</b> Gross margin is %.2f%% "
                        "(below AW's 16.00%% threshold). "
                        "Escalated to Business Development Manager (BDM) "
                        "for digital approval."
                    ) % (order.margin_percent * 100)
                )
                continue

            order.state = 'peer_review'

            order.message_post(
                body=_(
                    "Submitted for <b>Mandatory Peer Review</b> by %s. "
                    "An independent sales peer must validate and confirm."
                ) % self.env.user.name
            )

    def action_approve_margin_bdm(self):
        if not self.env.user.has_group('sales_team.group_sale_manager'):
            raise UserError(
                _("Only the Business Development Manager (BDM / Sales Administrator) can approve low-margin exceptions.")
            )

        for order in self:
            order.write({
                'margin_approved': True,
                'margin_approved_by': self.env.user.id,
                'state': 'peer_review',
            })

            order.message_post(
                body=_(
                    "<b>BDM MARGIN EXCEPTION APPROVED</b> by %s. "
                    "Order moved to Pending Peer Review."
                ) % self.env.user.name
            )

    def action_approve_credit_override(self):
        if not self.env.user.has_group('sales_team.group_sale_manager'):
            raise UserError(
                _("Only the BDM or Managing Director can override a Customer Credit Limit Hold.")
            )

        for order in self:
            order.credit_override_approved = True

            order.message_post(
                body=_(
                    "<b>CREDIT LIMIT OVERRIDE APPROVED</b> by %s."
                ) % self.env.user.name
            )

    
    
    def action_confirm(self):
        for order in self:

            # Only quotations awaiting peer review can be confirmed here.
            if order.state != 'peer_review':
                raise UserError(_(
                    "This quotation is not awaiting peer review."
                ))

            # Check the 16% gross margin requirement.
            if (
                order.amount_untaxed > 0
                and order.margin_percent < 0.16
                and not order.margin_approved
            ):
                raise UserError(_(
                    "Low-Margin Hold: BDM approval is required "
                    "before this quotation can be confirmed."
                ))

            # Check customer credit limit.
            partner = order.partner_id.commercial_partner_id

            if (
                partner.credit_limit > 0
                and (partner.credit + order.amount_total) > partner.credit_limit
                and not order.credit_override_approved
            ):
                raise UserError(_(
                    "Account Delivery Hold: Customer '%s' credit limit "
                    "(%.2f) would be exceeded. BDM or MD approval is required."
                ) % (partner.name, partner.credit_limit))

            # Prevent self-approval.
            if order.create_uid == self.env.user:
                raise UserError(_(
                    "Segregation of Duties Violation: You prepared this "
                    "quotation. An independent sales peer must confirm it."
                ))

        # Record the independent reviewer and move the quotation
        # into a state accepted by standard Odoo confirmation.
        self.write({
            'state': 'draft',
            'peer_reviewed_by': self.env.user.id,
        })

        for order in self:
            order.message_post(
                body=_(
                    "<b>PEER REVIEW VALIDATED &amp; CONFIRMED</b> by %s. "
                    "Sales Order confirmation initiated."
                ) % self.env.user.name
            )

        # Run Odoo's original confirmation process.
        return super().action_confirm()
