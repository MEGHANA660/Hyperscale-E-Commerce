# HyperScale Commerce

![CI](https://github.com/MEGHANA660/Hyperscale-E-Commerce/actions/workflows/ci-cd.yml/badge.svg)

This is my e-commerce project. It is a set of small FastAPI services with a React storefront. I wanted to see if using the right data structure in the right place makes a real difference, so I used a few classic ones (Trie, Min-Heap, Bloom filter and so on) in the places where a shop actually needs them, and then timed them against the simple approach.

Payments are simulated. There is no real payment gateway and no real money.

Stack: Python 3.11, FastAPI, SQLAlchemy 2.0, PostgreSQL 15, Redis 7, React 19, Vite, Tailwind v4, Docker Compose, GitHub Actions.

## How it fits together

The storefront calls the services over HTTP with a JWT. Each service owns its own data and talks to the others through their APIs, never through their tables.

![HLD](docs/HLD.png)
![LLD](docs/LLD.png)

| Service | Port | What it does | DSA used |
|---|---|---|---|
| product | 5002 | Catalogue, stock (reserve / release), search | Trie, Bloom filter, TF-IDF |
| user | 5001 | Accounts, login, profiles | LRU cache |
| order | 5004 | Orders, checkout flow, delivery queue | Min-Heap |
| payment | 5010 | Simulated charges and refunds | none |
| recommendation | 5005 | "Customers also bought" | Graph BFS |
| analytics | 5006 | Revenue reports, discount picker | Segment tree, knapsack |

Checkout works like this:

1. The order service saves the order as `pending`.
2. It reserves stock for every item through the product service (one atomic `UPDATE ... WHERE stock >= qty`, so two buyers cannot take the last item).
3. It charges through the payment service, using an idempotency key so a retry never charges twice.
4. It marks the order `paid` (or `cod_pending` for cash on delivery) and puts it in the Min-Heap queue.

If any step fails, the stock is put back and the order is marked failed. Orders that get stuck are cleaned up by a background job.

The repo also has some older prototype folders (`cart_service`, `auth-service`, `inventory-service`, `notification-service`, `review_service`, `main-service`). They are not part of the checkout flow above.

## Data structures

| Structure | Where | Used for |
|---|---|---|
| Trie | product | search autocomplete |
| Bloom filter | product | skipping the database for product ids that don't exist |
| TF-IDF + cosine similarity | product | closest-match search when normal search finds nothing |
| LRU cache | user | fast profile lookups |
| Min-Heap | order | Express orders before Priority before Standard |
| Graph BFS | recommendation | related products |
| Segment tree | analytics | revenue over a date range |
| 0/1 knapsack | cart | best set of discounts for the budget |

### Benchmarks

I timed each one in memory against the simple version, using `benchmarks/performance_tests.py`. The raw numbers are in `benchmarks/results.csv`. These are small tests on made-up data, not load tests. The Performance page in the storefront shows these same measured numbers.

| | Simple version | Mine | Speed-up |
|---|---|---|---|
| Trie search | linear scan | Trie | about 115x |
| Min-Heap | sort | heap pop | about 17x |
| Segment tree | linear sum | range query | about 9x |
| Graph BFS | naive search | BFS | about 6x |

The Bloom filter row in the CSV is a count (about 54% of lookups for invalid ids never hit the database), not a speed-up. The LRU cache row uses fixed timings I put in by hand, so ignore it, it is only an estimate.

### Smart search

If the normal search returns nothing (for example "headfones" or "laptap bag"), the storefront asks `GET /products/smart-search`, which shows the closest products instead. It is plain TF-IDF with cosine similarity over words and character trigrams, plus a very small synonym list. It is not an LLM and there is no model to train.

I checked it with `benchmarks/smart_search_eval.py`, using 30 queries I wrote myself (typos, synonyms, vague wording), and the results are in `benchmarks/smart_search_eval.csv`:

| | Found the right product |
|---|---|
| Normal `LIKE` search | 9 of 30 |
| Smart search, first result | 27 of 30 |
| Smart search, in the top 3 | 28 of 30 |

This is a small test set I made, so treat it as a sanity check, not a proper benchmark.

## What works

Checkout and payments
- Card (Luhn, expiry and CVV checks) or UPI, then a simulated OTP step (`123456`). The OTP check exists only in the frontend, there is no backend OTP verification.
- Cash on delivery is saved as `cod_pending`. The order is confirmed but nothing is charged, and it can be cancelled with no refund.
- Standard / Priority / Express delivery change the total. The free-delivery voucher is capped at 150 rupees.

Security and bug fixes (more detail in the commit history)
- Passwords are hashed with bcrypt. Old plain-text passwords get upgraded the first time that user logs in.
- JWT login with customer, admin and service roles. Refunds and payment lookups need the service or admin role.
- The order service checks the total the browser sends against the real product prices and rejects anything outside the range the cart's own discount rules allow.
- Only one successful payment per order (unique index, a second try gets a 409).
- If a payment goes through but the order service timed out, it looks the payment up and refunds it.
- Rate limiting returns a proper 429.
- The delivery queue is rebuilt from the database after a restart.
- A concurrency test sends 50 buyers at a stock of 5 and checks that exactly 5 get through.

Storefront
- 158 products in 7 categories, generated from one script (`tools/build_catalog.py`).
- Each product shows a generated icon picture by default. If you save a photo as `frontend/public/products/<product id>.jpg`, it is used instead.
- Search with filters, sorting and paging, autocomplete, the closest-match fallback above, a cart with the discount picker, login, and a profile page with order history and wishlist.
- If the backend is not running, the storefront shows built-in demo data and a red "offline" banner so it is clear the data is not real.

## Tests and CI

- 211 backend tests: `python -m pytest tests -q`
- 11 frontend unit tests (image fallback, login session, offline detection): `cd frontend && npm test`

Bugs I ran into and how I fixed them are written up in [DEBUGGING.md](DEBUGGING.md).

GitHub Actions (`.github/workflows/ci-cd.yml`) runs the backend tests and a frontend job (`npm ci`, `npm test`, `npm run build`) on every push and pull request. On a push to `main`, once the tests pass, it builds the service Docker images and pushes them to GitHub Container Registry. There is also a deploy job over SSH, but it is switched off unless `DEPLOY_ENABLED=true` and the deploy secrets are set. Nothing is deployed anywhere right now.

## Running it

```bash
docker compose up -d --build
cd frontend
npm install
npm run dev
```

Test card for the fake payment: `4242 4242 4242 4242`, expiry `12/30`, CVV `123`, OTP `123456`.

To rerun the smart search check: `python benchmarks/smart_search_eval.py`

## Known limitations

- Payments are simulated.
- The server only range-checks the order total, it does not work out the exact discount itself.
- If a payment succeeds after a timeout and the follow-up lookup also fails, it is only logged.
- Smart search is TF-IDF with a tiny synonym list, tested on 30 queries I wrote. It is not an LLM.
- Most products still use the generated picture instead of a real photo.
- The home page category tiles use external stock images.
- The frontend has unit tests only, no component or end-to-end tests.
- The LRU cache benchmark is an estimate.
