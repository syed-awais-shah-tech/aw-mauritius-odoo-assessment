from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools import float_compare


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    aw_credit_hold = fields.Boolean(
        string='Account Delivery Hold',
        compute='_compute_aw_credit_hold',
    )
    aw_credit_hold_reason = fields.Char(
        string='Delivery Hold Reason',
        compute='_compute_aw_credit_hold',
    )

    @api.depends(
        'picking_type_code',
        'sale_id',
        'sale_id.credit_override_approved',
        'sale_id.partner_id.commercial_partner_id.credit',
        'sale_id.partner_id.commercial_partner_id.credit_to_invoice',
        'sale_id.partner_id.commercial_partner_id.credit_limit',
    )
    def _compute_aw_credit_hold(self):
        for picking in self:
            if picking.picking_type_code != 'outgoing' or not picking.sale_id:
                picking.aw_credit_hold = False
                picking.aw_credit_hold_reason = False
                continue

            order = picking.sale_id
            partner = order.partner_id.commercial_partner_id.sudo()
            partner.invalidate_recordset(['credit', 'credit_to_invoice'])
            exposure = partner.credit + partner.credit_to_invoice
            if (
                partner.credit_limit > 0
                and float_compare(exposure, partner.credit_limit, precision_digits=2) > 0
                and not order.credit_override_approved
            ):
                picking.aw_credit_hold = True
                picking.aw_credit_hold_reason = _(
                    "Customer '%s' exposure (%.2f) exceeds credit limit (%.2f) without BDM/MD override."
                ) % (partner.name, exposure, partner.credit_limit)
            else:
                picking.aw_credit_hold = False
                picking.aw_credit_hold_reason = False

    def button_validate(self):
        for picking in self:
            if picking.aw_credit_hold:
                raise UserError(_("Account Delivery Hold: %s") % picking.aw_credit_hold_reason)
        return super().button_validate()
