# Debugging notes

Problems I found while building HyperScale Commerce, what caused them, and how I checked the fix. Bugs 1 to 4 were **found in review** of the code and then **proved with a test**. Bugs 5 to 8 are ones I ran into while building and running the project.

| # | Bug | Root cause | Fix | Guarded by |
|---|---|---|---|---|
| 1 | Two buyers take the last item | read, check, then write | one atomic conditional `UPDATE` | `test_concurrency_oversell.py` |
| 2 | Customer charged twice for one order | idempotency covered one request only | unique index, one successful payment per order | payment tests |
| 3 | Order total trusted from the browser | server never re-priced the cart | range check against real prices (422) | `test_order_total_check.py` |
| 4 | Charged, but the order failed (timeout) | no check after a payment timeout | look up and refund before failing | `test_payment_reconcile.py` |
| 5 | Services could not start on a fresh install | unpinned SQLAlchemy changed the DB driver | pin `sqlalchemy>=2.0,<2.1` | CI install step |
| 6 | "Order placed" screen did not match reality | UI showed success before the real response | wait for the real response, show errors | frontend tests |
| 7 | Plain-text passwords | stored as typed | bcrypt, upgrade on login | user-service test |
| 8 | Small ones | see below | see below | see below |

## 1. Two buyers could take the last item (overselling)

**Found in review.** The risk: with stock of 5 and many people buying at once, more than 5 orders could succeed and stock could go negative.

**Cause:** a read, check, then write pattern. The code would read the stock, check it in Python, then write the new value. Two requests could both read "5" before either wrote.

**Fix:** one atomic statement in the product service: `UPDATE products SET stock = stock - :qty WHERE id = :id AND stock >= :qty`. If zero rows change, the item is sold out and the order is rejected.

**How I checked:** `tests/test_concurrency_oversell.py` sends 50 parallel buyers (threads released together with a barrier) at a stock of 5 and asserts exactly 5 succeed and stock ends at 0. A test only means something if it can fail, so I removed the `stock >= :qty` condition once and confirmed the test went red.

**Limit:** the test runs on SQLite, which serialises writes, so it proves the statement is correct but it is not a full PostgreSQL race. Running it against PostgreSQL in CI would be a stronger check.

## 2. Customer could be charged twice for one order

**Found in review.** The risk: a retry or a double click could create two successful payments for the same order.

**Cause:** idempotency keys protected one request, but nothing stopped a second payment row for the same order with a different key, and two requests could pass the "already paid?" check at the same moment.

**Fix:** a unique index in Postgres, one successful payment per order (`UNIQUE (order_id) WHERE status = 'success'`). The payment service also checks first and returns 409 if the order is already paid, and handles the database error from a race the same way.

**How I checked:** tests for the 409 and for an idempotent retry returning the same payment.

## 3. The order total was trusted from the browser

**Found in review.** The order service stored and charged whatever `total_price` the frontend sent, so someone could edit the request and pay 1 rupee for a 5,000 rupee cart.

**Fix:** the order service now asks the product service for the current prices, works out the cart value, and rejects (HTTP 422) any total outside the range the cart's own discount and delivery rules allow.

**Limit:** it is a range check. It cannot tell exactly which discounts were chosen, so a tampered total inside the allowed range still passes. Exact recomputation on the server is still to do.

**How I checked:** tests for a tampered low total, a tampered high total, honest totals, and an unknown product.

## 4. Payment succeeded but the order failed (timeout)

**Found in review of the checkout flow.** If the payment service charged the card but the reply timed out, the order service marked the order failed and released the stock, but the customer was still charged.

**Fix:** after a timeout or a 5xx from the payment service, the order service looks up whether a successful payment exists for that order and refunds it before failing the order. If that lookup also fails, it is logged.

**How I checked:** a test where the charge times out but a payment exists (it must be refunded), and one where none exists (no refund).

## 5. Services could not start: `No module named 'psycopg'`

**Symptom:** on a fresh install without pinned versions, a service that uses PostgreSQL fails to start with `ModuleNotFoundError: No module named 'psycopg'`.

**How to reproduce:**
```bash
pip install sqlalchemy psycopg2-binary      # unpinned: pulls SQLAlchemy 2.1
python -c "from sqlalchemy import create_engine; create_engine('postgresql://u:p@localhost/db')"
```
**Cause:** the requirements did not pin SQLAlchemy. Release 2.1 changed the default PostgreSQL driver for `postgresql://` URLs to psycopg 3, but my images install psycopg2.

**Fix:** pin `sqlalchemy>=2.0,<2.1` in the service requirements and in `master_requirements.txt`, add the test dependencies the CI job was missing (pyyaml), then rebuild the images.

**Lesson:** pin the libraries that talk to the database.

## 6. The "order placed" screen did not reflect what actually happened

**Symptom:** the success screen could show an order as placed with made-up queue rows, even if the order service had not saved the order.

**Fix:** the checkout dialog now waits for the real response, shows the real payment result, and shows the error if the order service rejects the order. Related: when the backend is unreachable the storefront shows a red "offline" banner, so demo data is never mistaken for real data.

## 7. Plain-text passwords

**Symptom:** user passwords were stored as typed.

**Fix:** bcrypt hashing for new passwords. Existing plain-text rows are accepted once at login and re-saved hashed, so nobody gets locked out. A test reads the stored value to make sure it is a hash.

## 8. Small ones

- `seed_db.py` failed with `NameError: bcrypt` because I forgot the import. *Lesson: run the seed script after any change to password handling.*
- Running `pytest` from the folder above the project collected stray copies of test files and gave 26 collection errors. *Lesson: run it from the project folder, on `tests`.*
- The rate limiter raised an exception that became a 500 in some services. It now returns a clean 429 JSON response. *Lesson: middleware must return a response, not raise.*
- The fulfilment queue lived only in memory, so a restart lost it. It is now rebuilt from the database when the order service starts. *Lesson: in-memory state needs a way to rebuild itself.*
