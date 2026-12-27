# What an agent can do in Separ

Written by `python -m separ_api.mcp_actions`; do not edit it by hand. Every route under `/v1` is here, with its tool or the reason why it has none. `read` and `write` act at once, `outward` waits for the person's yes, `critical` returns the page where the person presses the button. A tool whose permission the manifest does not give to agents does nothing and names the page instead.

For `send_letter`, see [reviewing the exact letter before email](sending-letters.md).

| Action of the pages | Tool | Class |
|---|---|---|
| `GET /cases/{case_id}` | `get_case` | read |
| `GET /advice` | `get_next_steps` | read |
| `POST /advice/dismissed` | `dismiss_suggestion` | write |
| `POST /cases` | `create_case` | write |
| `PATCH /cases/{case_id}` | `update_case` | write |
| `POST /offers` | `add_offer` | write |
| `PUT /cases/{case_id}/terms` | `update_offer_terms` | write |
| `GET /offers/weights` | `get_offer_priorities` | read |
| `PUT /offers/weights` | `set_offer_priorities` | write |
| `POST /cases/{case_id}/reviews` | `review_contract_again` | write |
| `PATCH /reviews/{review_id}/flags/{flag_id}` | `update_review_finding` | write |
| `GET /reviews/{review_id}/negotiation-drafts` | `list_negotiation_drafts` | read |
| `PUT /negotiation-drafts/{draft_id}` | `edit_negotiation_draft` | write |
| `GET /cases/{case_id}/negotiation` | `get_negotiation_plan` | read |
| `PUT /cases/{case_id}/negotiation` | `save_negotiation_plan` | write |
| `POST /cases/{case_id}/negotiation/message` | `write_negotiation_message` | write |
| `PUT /cases/{case_id}/negotiation/message` | `edit_negotiation_message` | write |
| `GET /letters/templates` | `list_letter_kinds` | read |
| `GET /letters` | `list_letters` | read |
| `GET /letters/{letter_id}` | `get_letter` | read |
| `PUT /letters/{letter_id}` | `edit_letter` | write |
| `GET /rule-sets` | `show_pay_tables` | read |
| `POST /calculations` | `save_calculation` | write |
| `GET /calculations` | `list_saved_calculations` | read |
| `GET /questions` | `list_questions` | read |
| `POST /questions/{question_id}/retry` | `retry_question` | write |
| `GET /usage` | `get_usage` | read |
| `GET /reminders` | `list_reminders` | read |
| `GET /cases/{case_id}/date-suggestions` | `suggest_dates` | read |
| `POST /reminders` | `add_reminder` | write |
| `PATCH /reminders/{reminder_id}` | `update_reminder` | write |
| `GET /lawyers/{lawyer_id}` | `get_lawyer` | read |
| `GET /consultations` | `list_consultations` | read |
| `POST /consultations` | `book_consultation` | outward |
| `POST /consultations/{consultation_id}/cancel` | `cancel_consultation` | outward |
| `GET /cases/{case_id}/shares` | `list_case_shares` | read |
| `DELETE /shares/{share_id}` | `stop_sharing_case` | outward |
| `GET /lawyers/me/consultations` | `list_consultation_requests` | read |
| `POST /consultations/{consultation_id}/confirm` | `confirm_consultation` | outward |
| `POST /consultations/{consultation_id}/decline` | `decline_consultation` | outward |
| `GET /cases` | `list_my_cases` | read |
| `the search of the whole workspace in Core` | `search_records` | read |
| `GET /cases/{case_id}/review` | `review_contract` | read |
| `POST /calculations/net-pay` | `calculate_rights` | read |
| `POST /calculations/severance` | `calculate_rights` | read |
| `POST /calculations/eidi` | `calculate_rights` | read |
| `POST /calculations/scenario` | `calculate_rights` | read |
| `GET /offers/compare` | `compare_offers` | read |
| `POST /questions` | `ask_labor_law` | read |
| `GET /lawyers` | `find_lawyers` | read |
| `POST /reviews/{review_id}/negotiation-drafts` | `create_negotiation_draft` | write |
| `POST /letters` | `draft_letter` | write |
| `an answer to an offer, by letter` | `answer_offer` | critical |
| `POST /letters/{letter_id}/send` | `send_letter` | outward |
| `POST /cases/{case_id}/shares` | `share_case_with_lawyer` | outward |
| `DELETE /cases/{case_id}` | `delete_saved_item` | critical |
| `DELETE /cases/{case_id}/terms` | `delete_saved_item` | critical |
| `DELETE /cases/{case_id}/negotiation` | `delete_saved_item` | critical |
| `DELETE /negotiation-drafts/{draft_id}` | `delete_saved_item` | critical |
| `DELETE /letters/{letter_id}` | `delete_saved_item` | critical |
| `DELETE /calculations/{calculation_id}` | `delete_saved_item` | critical |
| `DELETE /questions/{question_id}` | `delete_saved_item` | critical |
| `DELETE /reminders/{reminder_id}` | `delete_saved_item` | critical |
| `DELETE /me/data` | `delete_saved_item` | critical |
| `POST /cases/{case_id}/documents` | `open_separ_page` | read |
| `GET /cases/{case_id}/documents/{document_id}/url` | `open_separ_page` | read |
| `GET /cases/{case_id}/clauses` | `open_separ_page` | read |
| `GET /cases/{case_id}/changes` | `open_separ_page` | read |
| `GET /cases/{case_id}/terms/found` | `open_separ_page` | read |
| `GET /cases/{case_id}/report` | `open_separ_page` | read |
| `GET /letters/{letter_id}/docx` | `open_separ_page` | read |
| `GET /letters/{letter_id}/report` | `open_separ_page` | read |
| `GET /calculations/{calculation_id}/report` | `open_separ_page` | read |
| `GET /reminders/calendar` | `open_separ_page` | read |
| `GET /me/export` | `open_separ_page` | read |
| `GET /lawyers/me` | `open_separ_page` | read |
| `PUT /lawyers/me` | `open_separ_page` | read |
| `GET /shared-cases` | `open_separ_page` | read |

| Action without a tool | Reason |
|---|---|
| `POST /cases/{case_id}/changes/highlights` | the owner chooses to send rule labels for one comparison |
| `POST /cases/options` | private search terms and matching records are visible only to the signed-in person |
| `POST /questions/search` | private search terms and matching records are visible only to the signed-in person |
| `POST /consultations/search` | private search terms and matching records are visible only to the signed-in person |
| `POST /offers/search` | private search terms and matching records are visible only to the signed-in person |
| `POST /letters/search` | private search terms and matching records are visible only to the signed-in person |
| `POST /reminders/search` | private search terms and matching records are visible only to the signed-in person |
| `POST /reminders/{reminder_id}/reschedule` | the person confirms the new deadline and notification date on the page |
| `GET /me` | who is signed in; Core tells the agent |
| `GET /neighbours` | addresses of other products for the pages' links; nothing a person does |
| `POST /offers/handover` | reads a one-time link from another product that the person opens on the page |
| `POST /shared-cases/{share_id}/declaration` | a lawyer's own professional statement |
| `GET /shared-cases/{share_id}` | another person's confidential case: only the lawyer it was shared with opens it, on the page |
| `GET /shared-cases/{share_id}/documents/{document_id}` | another person's confidential case: only the lawyer it was shared with opens it, on the page |
| `PUT /shared-cases/{share_id}/flags/{flag_id}/opinion` | a lawyer's own professional opinion |
| `DELETE /shared-cases/{share_id}/flags/{flag_id}/opinion` | a lawyer's own professional opinion |
| `GET /console/rule-sets` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `POST /console/rule-sets/import` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `POST /console/rule-sets/{rule_set_id}/sign-off` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `POST /console/rule-sets/{rule_set_id}/withdraw` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `GET /console/provisions` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `POST /console/provisions` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `PUT /console/provisions/{provision_id}` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `POST /console/provisions/{provision_id}/sign-off` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `POST /console/provisions/{provision_id}/withdraw` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `GET /console/lawyers` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `POST /console/lawyers/{lawyer_id}/sign-off` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `POST /console/lawyers/{lawyer_id}/reject` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
| `POST /console/lawyers/{lawyer_id}/suspend` | staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer |
