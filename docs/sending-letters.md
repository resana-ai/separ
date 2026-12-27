## Reviewing the exact letter before email

Read the saved letter through `GET /v1/letters/{letter_id}`. Show the sender the recipient, reply address, subject and saved text together. The REST call `POST /v1/letters/{letter_id}/send` requires `review_id` from that same record plus `to`, `reply_to` and `subject`. Obtain a new review after an edit. A missing review ID returns 422 and a stale or different letter returns 409 with `letter_changed`. Avoid automatic retries on either outcome. A delivery receipt from before version checks may yield `letter_already_sent`. Check delivery history before requesting a second copy.

MCP keeps the existing `send_letter` arguments. Pass the saved text exactly as shown by `get_letter`. The approved content is checked again under the database lock. Offer replies and resignations still require the person to finish on the letter page. Approval of a different destination, text, reply address or subject cannot authorize a send.

Core must grant `core.messages:write` for delivery. This includes `core.messages:read` for the product's own messages. If the status lookup fails, the page shows that the letter entered the queue and delivery remains unconfirmed. A delivered receipt means that the mail service accepted the message. Production activation remains an owner decision.
