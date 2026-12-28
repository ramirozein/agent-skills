"""Small in-memory order service for integration tests."""

from copy import deepcopy


class OrderService:
    def __init__(self):
        self._orders = {}

    def create(self, key, initial):
        self._orders[key] = deepcopy(initial)

    def read(self, key):
        return deepcopy(self._orders[key])

    def perform(self, key, action):
        order = self._orders[key]
        if order["state"] != "open":
            return "deny"
        if action == "ship":
            if order["payment"] == "unpaid":
                return "deny"
            order["state"] = "shipped"
        elif action == "pay":
            if order["payment"] == "paid":
                return "deny"
            order["payment"] = "paid"
        elif action == "cancel":
            order["state"] = "cancelled"
        else:
            raise ValueError("Unknown order action")
        return "allow"
