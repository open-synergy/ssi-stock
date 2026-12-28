# Copyright 2023 OpenSynergy Indonesia
# Copyright 2023 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).


from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare, float_is_zero
from odoo.tools.safe_eval import safe_eval


class StockMove(models.Model):
    _name = "stock.move"
    _inherit = ["stock.move"]

    journal_id = fields.Many2one(
        string="Journal",
        related="picking_id.journal_id",
    )
    debit_usage_id = fields.Many2one(
        string="Debit Usage",
        comodel_name="product.usage_type",
        ondelete="restrict",
    )
    debit_account_id = fields.Many2one(
        string="Debit Account",
        comodel_name="account.account",
    )
    credit_usage_id = fields.Many2one(
        string="Credit Usage",
        comodel_name="product.usage_type",
        ondelete="restrict",
    )
    credit_account_id = fields.Many2one(
        string="Credit Account",
        comodel_name="account.account",
    )
    analytic_account_id = fields.Many2one(
        string="Analytic Account",
        comodel_name="account.analytic.account",
    )

    svl_total_amount = fields.Float(
        string="SVL. Total Amount",
        compute="_compute_svl_total_amount",
        store=True,
    )
    journal_entry_total_amount = fields.Float(
        string="Journal Entry Total Amount",
        compute="_compute_journal_entry_total_amount",
        store=True,
    )
    svl_journal_entry_diff = fields.Boolean(
        string="SVL Different from Journal Entry",
        compute="_compute_svl_journal_entry_diff",
        store=True,
    )
    abs_svl_journal_entry_diff = fields.Boolean(
        string="Absolute SVL Different from Journal Entry",
        compute="_compute_svl_journal_entry_diff",
        store=True,
    )
    picking_location_id = fields.Many2one(
        comodel_name="stock.location",
        compute="_compute_move_location",
        store=False,
        compute_sudo=True,
    )
    picking_location_dest_id = fields.Many2one(
        comodel_name="stock.location",
        compute="_compute_move_location",
        store=False,
        compute_sudo=True,
    )

    @api.depends(
        "picking_id.location_id",
        "picking_id.location_dest_id",
    )
    def _compute_move_location(self):
        for record in self:
            picking_location_id = picking_location_dest_id = False
            if record.picking_id:
                picking = record.picking_id
                picking_location_id = picking.location_id
                picking_location_dest_id = picking.location_dest_id
            record.picking_location_id = picking_location_id
            record.picking_location_dest_id = picking_location_dest_id
            record.onchange_debit_usage_id()
            record.onchange_credit_usage_id()
            record.onchange_debit_account_id()
            record.onchange_credit_account_id()

    @api.depends(
        "stock_valuation_layer_ids",
        "stock_valuation_layer_ids.value",
    )
    def _compute_svl_total_amount(self):
        for record in self:
            result = 0.0
            for svl in record.stock_valuation_layer_ids:
                result += svl.value
            record.svl_total_amount = result

    @api.depends(
        "account_move_ids",
        "account_move_ids.line_ids",
        "account_move_ids.line_ids.debit",
        "account_move_ids.line_ids.credit",
    )
    def _compute_journal_entry_total_amount(self):
        for record in self:
            result = 0.0
            for am in record.account_move_ids:
                for line in am.line_ids:
                    result += line.debit
            record.journal_entry_total_amount = result

    @api.depends(
        "svl_total_amount",
        "journal_entry_total_amount",
    )
    def _compute_svl_journal_entry_diff(self):
        for record in self:
            result = abs_result = False
            if record.svl_total_amount != record.journal_entry_total_amount:
                result = True

            if abs(record.svl_total_amount) != abs(record.journal_entry_total_amount):
                abs_result = True

            record.svl_journal_entry_diff = result
            record.abs_svl_journal_entry_diff = abs_result

    @api.onchange(
        "debit_usage_id",
        "product_id",
    )
    def onchange_debit_account_id(self):
        self.debit_account_id = False
        if self.product_id and self.debit_usage_id:
            self.debit_account_id = self.product_id._get_product_account(
                usage_code=self.debit_usage_id.code
            )

    @api.onchange(
        "credit_usage_id",
        "product_id",
    )
    def onchange_credit_account_id(self):
        self.credit_account_id = False
        if self.product_id and self.credit_usage_id:
            self.credit_account_id = self.product_id._get_product_account(
                usage_code=self.credit_usage_id.code
            )

    @api.onchange(
        "picking_type_id",
        "price_unit",
        "product_id",
        "picking_location_id",
        "picking_location_dest_id",
    )
    def onchange_debit_usage_id(self):
        self.debit_usage_id = False
        if self.picking_type_id and self.picking_type_id.debit_account_method:
            if self.picking_type_id.debit_account_method == "manual":
                self.debit_usage_id = self.picking_type_id.debit_usage_id
            elif self.picking_type_id.debit_account_method == "code":
                try:
                    localdict = self._get_account_localdict()
                    safe_eval(
                        self.picking_type_id.debit_account_code,
                        localdict,
                        mode="exec",
                        nocopy=True,
                    )
                    result = localdict["result"]
                except Exception:
                    result = False
                self.debit_usage_id = result

    @api.onchange(
        "picking_type_id",
        "price_unit",
        "product_id",
        "picking_location_id",
        "picking_location_dest_id",
    )
    def onchange_credit_usage_id(self):
        self.credit_usage_id = False
        if self.picking_type_id and self.picking_type_id.credit_account_method:
            if self.picking_type_id.credit_account_method == "manual":
                self.credit_usage_id = self.picking_type_id.credit_usage_id
            elif self.picking_type_id.credit_account_method == "code":
                try:
                    localdict = self._get_account_localdict()
                    safe_eval(
                        self.picking_type_id.credit_account_code,
                        localdict,
                        mode="exec",
                        nocopy=True,
                    )
                    result = localdict["result"]
                except Exception:
                    result = False
                self.credit_usage_id = result

    def _get_account_localdict(self):
        self.ensure_one()
        return {
            "env": self.env,
            "document": self,
        }

    def _action_assign(self):
        _super = super(StockMove, self)
        _super._action_assign()

        for record in self.sudo():
            if not record.debit_account_id:
                record.onchange_debit_usage_id()
                record.onchange_debit_account_id()

            if not record.credit_account_id:
                record.onchange_credit_usage_id()
                record.onchange_credit_account_id()

    def _action_cancel(self):
        """Cancel moves and give back the FIFO quantity they consumed.

        Cancelling a done move removes its valuation layers, so the remaining
        quantity and value taken from earlier layers must be restored first.

        :return: ``None``
        :raises UserError: if a done move cannot be reversed correctly.
        """
        done_moves = self.sudo().filtered(lambda m: m.state == "done")
        done_moves._check_fifo_cancel()
        _super = super(StockMove, self)
        _super._action_cancel()
        for record in done_moves:
            record._restore_fifo_remaining()
        for record in self.sudo():
            record.stock_valuation_layer_ids.unlink()

    def _is_fifo_tracked(self):
        """Tell whether remaining quantities are tracked for the product.

        :return: ``True`` for FIFO and average cost products.
        """
        self.ensure_one()
        product = self.product_id.with_company(self.company_id)
        return product.cost_method in ("average", "fifo")

    def _get_out_layers(self):
        """Return the outgoing valuation layers of the move.

        :return: ``stock.valuation.layer`` recordset with negative quantity.
        """
        self.ensure_one()
        return self.stock_valuation_layer_ids.filtered(lambda r: r.quantity < 0.0)

    def _check_fifo_cancel(self):
        """Refuse to cancel done moves whose FIFO effect cannot be reversed.

        Every problem found is reported at once, in a single message.

        :return: ``None``
        :raises UserError: if at least one move cannot be reversed.
        """
        problems = []
        solutions = []
        blocked = self.browse()
        needed = {}
        for record in self.filtered(lambda m: m._is_fifo_tracked()):
            for problem, solution in record._get_fifo_cancel_problems(needed):
                problems.append(problem)
                blocked |= record
                if solution not in solutions:
                    solutions.append(solution)

        if not problems:
            return

        documents = blocked.mapped("picking_id")
        names = documents.mapped("name") or blocked.mapped("name")
        ids = documents.ids or blocked.ids
        error_message = (
            _(
                """
Context: Cancel stock transfer %s
Database ID: %s
Problem: %s
Solution: %s
"""
            )
            % (
                ", ".join(names),
                ", ".join(str(i) for i in ids),
                "\n".join(problems),
                "\n".join(solutions),
            )
        )
        raise UserError(error_message)

    def _get_fifo_cancel_problems(self, needed):
        """List the reasons why the move cannot be cancelled.

        :param needed: quantity already claimed for restoration, keyed by
            ``(product id, company id)``; updated in place.
        :return: list of ``(problem, solution)`` tuples.
        """
        self.ensure_one()
        result = []
        product = self.product_id
        rounding = product.uom_id.rounding
        out_layers = self._get_out_layers()
        out_quantity = -sum(out_layers.mapped("quantity"))

        for layer in self.stock_valuation_layer_ids.filtered(lambda r: r.quantity > 0):
            consumed = layer.quantity - layer.remaining_qty
            if float_compare(consumed, out_quantity, precision_rounding=rounding) > 0:
                result.append(self._prepare_consumed_problem(layer, consumed))

        for layer in out_layers:
            if float_compare(layer.remaining_qty, 0.0, precision_rounding=rounding) < 0:
                result.append(
                    (
                        _(
                            "Product %s was issued without enough stock (short by "
                            "%g units), so its FIFO remaining quantity cannot be "
                            "restored correctly."
                        )
                        % (product.display_name, -layer.remaining_qty),
                        _(
                            "Do not cancel this transfer. Correct the quantity "
                            "with an incoming adjustment, or contact the support "
                            "team."
                        ),
                    )
                )
            elif layer.stock_valuation_layer_ids:
                amount = sum(layer.stock_valuation_layer_ids.mapped("value"))
                result.append(
                    (
                        _(
                            "The value of product %s on this transfer has been "
                            "revalued by %s. Cancelling it would make the "
                            "inventory value incorrect."
                        )
                        % (product.display_name, "{:,.2f}".format(amount)),
                        _(
                            "Correct it with an incoming or outgoing adjustment, "
                            "or contact the support team."
                        ),
                    )
                )

        if result or not out_layers:
            return result

        key = (product.id, self.company_id.id)
        needed[key] = needed.get(key, 0.0) + out_quantity
        available = sum(
            layer.quantity - layer.remaining_qty
            for layer in self._get_consumed_layers()
        )
        if float_compare(needed[key], available, precision_rounding=rounding) > 0:
            result.append(
                (
                    _(
                        "Product %s needs %g units returned to its receipts, but "
                        "only %g units are recorded as consumed."
                    )
                    % (product.display_name, needed[key], available),
                    _("Contact the support team to check the valuation data."),
                )
            )
        return result

    def _prepare_consumed_problem(self, layer, consumed):
        """Describe an incoming layer that has already been consumed.

        :param layer: incoming ``stock.valuation.layer`` of the move.
        :param consumed: quantity already taken from that layer.
        :return: ``(problem, solution)`` tuple.
        """
        self.ensure_one()
        later_layers = self.env["stock.valuation.layer"].search(
            [
                ("product_id", "=", layer.product_id.id),
                ("company_id", "=", layer.company_id.id),
                ("quantity", "<", 0.0),
                ("id", ">", layer.id),
            ],
            order="id",
        )
        names = later_layers.mapped("stock_move_id.picking_id.name")[:5]
        problem = _(
            "%g of %g units received for product %s have already been consumed "
            "(%g remaining). Later outgoing transfers of this product: %s."
        ) % (
            consumed,
            layer.quantity,
            layer.product_id.display_name,
            layer.remaining_qty,
            ", ".join(names) or "-",
        )
        solution = _(
            "Cancel the transfers that consumed these goods first, or correct the "
            "quantity with an outgoing adjustment."
        )
        return problem, solution

    def _get_consumed_layers(self):
        """Return incoming layers of the product that are partly consumed.

        :return: ``stock.valuation.layer`` recordset, latest layer first, which
            is the reverse of the order FIFO consumes them in.
        """
        self.ensure_one()
        rounding = self.product_id.uom_id.rounding
        layers = self.env["stock.valuation.layer"].search(
            [
                ("product_id", "=", self.product_id.id),
                ("company_id", "=", self.company_id.id),
                ("quantity", ">", 0.0),
            ],
            order="create_date desc, id desc",
        )
        return layers.filtered(
            lambda r: float_compare(
                r.quantity, r.remaining_qty, precision_rounding=rounding
            )
            > 0
        )

    def _restore_fifo_remaining(self):
        """Give the quantity and value of outgoing layers back to receipts.

        :return: ``None``
        """
        self.ensure_one()
        if not self._is_fifo_tracked():
            return
        for layer in self._get_out_layers():
            self._restore_fifo_layer(-layer.quantity, -layer.value)

    def _restore_fifo_layer(self, quantity, value):
        """Spread a quantity and value over the consumed incoming layers.

        The total value given back always equals ``value`` so that remaining
        values stay consistent with the layers that are left.

        :param quantity: positive quantity to give back.
        :param value: positive value to give back.
        :return: ``None``
        """
        self.ensure_one()
        rounding = self.product_id.uom_id.rounding
        currency = self.company_id.currency_id
        shares = []
        quantity_left = quantity
        for layer in self._get_consumed_layers():
            if float_is_zero(quantity_left, precision_rounding=rounding):
                break
            taken = min(quantity_left, layer.quantity - layer.remaining_qty)
            shares.append((layer, taken, taken * layer.value / layer.quantity))
            quantity_left -= taken

        total_weight = sum(share[2] for share in shares)
        value_left = value
        for index, (layer, taken, weight) in enumerate(shares):
            if index == len(shares) - 1:
                amount = value_left
            elif total_weight:
                amount = currency.round(value * weight / total_weight)
            else:
                amount = currency.round(value * taken / quantity)
            value_left -= amount
            layer.write(
                {
                    "remaining_qty": layer.remaining_qty + taken,
                    "remaining_value": currency.round(layer.remaining_value + amount),
                }
            )
