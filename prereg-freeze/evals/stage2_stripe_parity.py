# /// script
# dependencies = ["httpx"]
# ///
"""Qualify Stripe test-mode read and metadata operations on both MCP surfaces."""
import json
import os
from secrets import token_hex

from setup_check import Session, gateway_exec
from thirdparty import PREFIX, SERVERS, STRIPE, pace_write, rest, stripe

READS = dict(zip(STRIPE, ("GetCustomers", "GetProducts", "GetPrices", "GetPaymentIntents", "GetCharges")))
VOLATILE = {"updated"}  # Stripe bumps this timestamp on every product update


def stable(row):
    return {k: v for k, v in row.items() if k not in VOLATILE}


WRITES = {"customers": "PostCustomersCustomer", "products": "PostProductsId", "prices": "PostPricesPrice"}


def parity():
    endpoint, variable = SERVERS["stripe"]
    session = Session(endpoint, "Bearer " + os.environ[variable])
    if session.open() != 200:
        raise RuntimeError("could not initialize Stripe MCP")

    def invoke(surface, operation, parameters, write=False):
        tool = "stripe_api_write" if write else "stripe_api_read"
        args = {"stripe_api_operation_id": operation, "parameters": parameters}
        if write:
            pace_write()
        if surface == "direct":
            error, raw = session.call(tool, args)
            if error:
                raise RuntimeError(f"Stripe direct {operation} returned an MCP error: {raw[:400]}")
            return json.loads(raw)
        response = gateway_exec(f"return await tools.stripe_study.{tool}(**{args!r})")
        if not isinstance(response.get("result"), dict):
            raise RuntimeError(f"Stripe gateway {operation} did not return an object")
        return response["result"]

    for collection, operation in READS.items():
        expected_page = rest("stripe", "GET", f"/{collection}?limit=1")
        cursor = expected_page["data"][-1]["id"]
        second_page = rest("stripe", "GET", f"/{collection}?limit=1&starting_after={cursor}")
        for surface in ("direct", "gateway"):
            for args, expected in (({"limit": 1}, expected_page),
                                   ({"limit": 1, "starting_after": cursor}, second_page)):
                page = invoke(surface, operation, args)
                if ([row["id"] for row in page.get("data", [])] != [row["id"] for row in expected["data"]]
                        or page.get("has_more") != expected["has_more"]):
                    raise RuntimeError(f"Stripe {surface} {operation} page differs from REST")
            print(json.dumps({"surface": surface, "operation": operation, "fixture_comparison": "PASS"}), flush=True)
    for collection, operation in WRITES.items():
        for surface in ("direct", "gateway"):
            target = next(row for row in stripe(collection)
                          if row["metadata"].get("fixture") == PREFIX and row["metadata"].get("slot") == "0")
            if "study_review" in target["metadata"]:
                raise RuntimeError("Stripe metadata was not reset")
            run_id = "stage2-" + token_hex(6)
            path = f"/{collection}/{target['id']}"
            before = rest("stripe", "GET", path)
            try:
                identifier = "id"  # Stripe MCP names every path parameter id (stripe_api_details, 2026-11-25)
                invoke(surface, operation, {identifier: target["id"], "metadata": {"study_review": run_id}}, write=True)
                after = rest("stripe", "GET", path)
                if stable(after) != stable(before | {"metadata": before["metadata"] | {"study_review": run_id}}):
                    raise RuntimeError(f"Stripe {surface} {operation} requires approval or changed unexpected state")
            finally:
                current = rest("stripe", "GET", path)
                if current["metadata"].get("study_review") == run_id:
                    rest("stripe", "POST", path, {"metadata[study_review]": ""})
                if stable(rest("stripe", "GET", path)) != stable(before):
                    raise RuntimeError(f"Stripe {surface} {operation} reset did not restore state")
            print(json.dumps({"surface": surface, "operation": operation, "fixture_comparison": "PASS",
                              "reset": "PASS"}), flush=True)


if __name__ == "__main__":
    parity()
