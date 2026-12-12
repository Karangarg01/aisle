# Aisle · AI development notes

**Reconstructed technical summary.** These questions were written after development to explain the work. They are not verbatim prompts or a complete chat export. ChatGPT (Codex) designed and implemented the application, wrote and ran the tests, and prepared the documentation.

## What happens when two people want the last seats?

Start with two seats. Two buyers each ask for both. Checking availability in the browser would let both see the same count. In [events.py](../events.py), the booking handler starts a SQLite write transaction before reading availability. The first successful purchase deducts two seats and inserts a receipt in that transaction. The next purchase sees zero seats and returns HTTP 409.

**Evidence** · [The failing tests](https://github.com/Karangarg01/aisle/commit/a9a45ae) came before [the booking implementation](https://github.com/Karangarg01/aisle/commit/e435b6a). Run `python -m unittest test_api.Shows.test_race -v` to check for one 201, one 409 and zero seats left.

## Can cancelling twice create an extra seat?

The cancellation handler checks the owner, booking status and start time under the same write lock. A second request sees a cancelled booking and cannot return the tickets again. The [concurrent cancellation test](../test_api.py#L214) checks both response codes and the final inventory.

## Which parts of a receipt can change?

Two tickets at ₹10.25 cost ₹20.50. If an organiser later changes the price to ₹99, the receipt still shows ₹20.50. The booking stores its original total in paise. The event name and start time come from the current listing. [The receipt test](../test_api.py#L157) also checks that another account cannot cancel the purchase.

## Where does the application enforce permissions?

[Registration](../main.py) rejects extra fields, including an attempted admin flag. The API resolves the bearer token to a user on each protected request. The React interface hides organiser actions for buyers, but [the permissions test](../test_api.py#L82) calls those routes directly as a buyer and expects HTTP 403.

## What failed during browser testing?

The demo initially passed a keyword argument to the HTTP client's header update method. [The fix](https://github.com/Karangarg01/aisle/commit/1379770) assigns the bearer header directly. Later, the organiser test started filtering before a newly created event appeared. [The browser test](../smoke.py) now waits for the event title before searching.

## What remains untested?

These two-request tests check inventory consistency on a local SQLite database. They do not measure throughput under sustained load. SQLite serializes unrelated event writes too. A useful next experiment would compare simultaneous purchases for one event with purchases spread across many events.
