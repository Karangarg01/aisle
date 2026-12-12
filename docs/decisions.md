# Aisle · Design decisions

Questions a reviewer is likely to ask, answered with links to the code and tests. This file is written documentation, not chat history. The [AI development notes](../prompts/) describe the practice walkthroughs and their scope.

## Reproduce the two race conditions

From the repository root with the [Python environment](../README.md#run-locally) active, run these tests together. They create temporary databases, so no demo account or running server is required.

```sh
python -m unittest -v tests.test_api.Shows.test_race tests.test_api.Shows.test_cancel_race
```

| Test | Starting state | Two concurrent requests | Expected result |
| --- | --- | --- | --- |
| Purchase | Two available seats | Each request asks for both seats | One success, one conflict, zero seats left |
| Cancellation | Two seats held by one booking | Both requests cancel that booking | One success, one conflict, two seats left |

The final count matters as much as the HTTP responses. A cancellation handler could return a conflict on the second call and still accidentally restore inventory twice.

## What happens when two people want the last seats?

Start with two seats. Two buyers each ask for both. Checking availability in the browser would let both see the same count. In [bookings.py](../backend/bookings.py), the booking handler starts a SQLite write transaction before reading availability. The first successful purchase deducts two seats and inserts a receipt in that transaction. The next purchase sees zero seats and returns HTTP 409.

**Evidence** · [The failing tests](https://github.com/Karangarg01/aisle/commit/a9a45ae) came before [the booking implementation](https://github.com/Karangarg01/aisle/commit/e435b6a). The [recorded test run](../docs/tests.txt) includes both cases.

## Can cancelling twice create an extra seat?

The cancellation handler checks the owner, booking status and start time under the same write lock. A second request sees a cancelled booking and cannot return the tickets again. The [concurrent cancellation test](../tests/test_api.py#L221) checks both response codes and the final inventory.

## Which parts of a receipt can change?

Two tickets at ₹10.25 cost ₹20.50. If an organiser later changes the price to ₹99, the receipt still shows ₹20.50. The booking stores its original total in paise. The event name and start time come from the current listing. [The receipt test](../tests/test_api.py#L164) also checks that another account cannot cancel the purchase.

## Where does the application enforce permissions?

[Registration](../backend/auth.py) rejects extra fields, including an attempted admin flag. The API resolves the bearer token to a user on each protected request. The React interface hides organiser actions for buyers, but [the permissions test](../tests/test_api.py#L89) calls those routes directly as a buyer and expects HTTP 403.

## What failed during browser testing?

The demo initially passed a keyword argument to the HTTP client's header update method. [The fix](https://github.com/Karangarg01/aisle/commit/1379770) assigns the bearer header directly. Later, the organiser test started filtering before a newly created event appeared. [The browser test](../tests/smoke.py) now waits for the event title before searching.

## What remains untested?

These two-request tests check inventory consistency on a local SQLite database. They do not measure throughput under sustained load. SQLite serializes unrelated event writes too. A useful next experiment would compare simultaneous purchases for one event with purchases spread across many events.
