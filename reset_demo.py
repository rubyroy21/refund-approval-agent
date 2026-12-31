"""
reset_demo.py - start the demo again from a clean slate.

    .venv/bin/python reset_demo.py            # empty: only the sample orders
    .venv/bin/python reset_demo.py --samples  # also add a few example refunds

It EMPTIES the tables in refunds.db and checkpoints.db (it does not delete
the files), so it is safe to run while the server is running.
"""
import sys

import database

database.init_db()        # make sure the tables exist
database.clear_all_data(keep_accounts=True)  # sample orders come back; accounts stay
print("Emptied the demo data; sample orders are back.")

if "--samples" in sys.argv:
    from graph import start_refund

    examples = [  # amounts in rupees
        ("1001", "The phone cover arrived broken", 99),            # small -> automatic
        ("1003", "Delivery was two weeks late", 89),               # small -> automatic partial
        ("1002", "I changed my mind about the jacket", 2999),      # big -> waits for a human
        ("1004", "The laptop screen is defective", 54990),         # big -> waits for a human
    ]
    for order_id, reason, amount in examples:
        result = start_refund(order_id, reason, amount)
        print(f"  order {order_id}: {result['status']}")

print("Done. Refresh the page.")
