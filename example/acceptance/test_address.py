"""Acceptance checks for INT-0001.

Test names carry the id of the check they prove, for example test_AC1_... proves AC-1.
The steer engine reads those ids to measure acceptance coverage.
"""

import json
import unittest

from app.address import Session, change_address, normalise_postcode, offer_route, redirect_pending


class AddressChangeTests(unittest.TestCase):
    def setUp(self):
        self.profile = {"name": "A Customer", "address": {"line1": "1 Old Road", "town": "Oldtown", "postcode": "AB1 2CD"}}
        self.session = Session(customer_id="cust-1001", verified=True)
        self.audit: list = []
        self.new = {"line1": "2 New Street", "town": "Newtown", "postcode": "sw1a1aa"}

    def test_AC1_valid_postcode_is_accepted_and_normalised(self):
        updated = change_address(self.profile, self.session, self.new, self.audit)
        self.assertEqual(updated["address"]["postcode"], "SW1A 1AA")
        self.assertEqual(normalise_postcode(" m11ae "), "M1 1AE")

    def test_AC2_invalid_postcode_is_rejected(self):
        for bad in ["", "12345", "SW1A", "HELLO WORLD"]:
            with self.subTest(postcode=bad):
                with self.assertRaises(ValueError):
                    change_address(self.profile, self.session, {**self.new, "postcode": bad}, self.audit)
        self.assertEqual(self.audit, [])

    def test_AC2_required_fields_are_enforced(self):
        for field in ("line1", "town"):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    change_address(self.profile, self.session, {**self.new, field: "  "}, self.audit)

    def test_AC3_change_is_written_to_the_audit_log(self):
        change_address(self.profile, self.session, self.new, self.audit)
        self.assertEqual(len(self.audit), 1)
        self.assertEqual(self.audit[0]["event"], "address_changed")
        self.assertEqual(self.audit[0]["fields"], ["line1", "postcode", "town"])

    def test_AC4_unverified_session_is_denied(self):
        with self.assertRaises(PermissionError):
            change_address(self.profile, Session("cust-1001", False), self.new, self.audit)
        self.assertEqual(self.profile["address"]["postcode"], "AB1 2CD")
        self.assertEqual(self.audit, [])

    def test_AC5_a_customer_who_fails_the_checks_is_offered_an_assisted_route(self):
        requests: list = []
        offer = offer_route(Session("cust-1001", False), requests)
        self.assertEqual(offer["route"], "assisted")
        self.assertEqual(len(requests), 1)
        self.assertNotIn("cust-1001", json.dumps(requests))
        self.assertEqual(self.profile["address"]["postcode"], "AB1 2CD")
        self.assertEqual(offer_route(self.session, requests)["route"], "self_service")
        self.assertEqual(len(requests), 1)

    def test_AC6_items_already_due_follow_the_customer_to_the_new_address(self):
        pending = [{"id": "stmt-1", "status": "due", "address": self.profile["address"]},
                   {"id": "stmt-2", "status": "sent", "address": self.profile["address"]}]
        moved = redirect_pending(pending, self.new)
        self.assertEqual(moved[0]["address"], self.new)
        self.assertEqual(moved[1]["address"], self.profile["address"])
        self.assertEqual(pending[0]["address"], self.profile["address"])

    def test_C1_audit_log_holds_no_personal_data(self):
        change_address(self.profile, self.session, self.new, self.audit)
        text = json.dumps(self.audit)
        for secret in ("2 New Street", "Newtown", "SW1A", "cust-1001"):
            self.assertNotIn(secret, text)


if __name__ == "__main__":
    unittest.main()
