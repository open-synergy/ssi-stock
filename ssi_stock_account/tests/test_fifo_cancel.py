# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo_yaml_test import YamlTransactionCase

from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestFifoCancel(YamlTransactionCase):
    """Cancelling done transfers must keep FIFO remaining values right."""

    def test_fifo_cancel(self):
        """Run the FIFO cancellation scenarios."""
        self.run_yaml_scenario("test_data_fifo_cancel.yaml")
