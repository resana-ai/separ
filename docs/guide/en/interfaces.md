# Separ · Interfaces

[Introduction](index.md) · [Features](features.md) · [AI agents](agents.md) · **Interfaces** · [Deployment](deployment.md) · [فارسی](../fa/interfaces.md)

Check the numbers in Shafaf and retain the agreement text in Separ. Use a separate consent step when sharing a case with a reviewer.

<p align="center"><img src="../figures/connections.svg" alt="Service handoff and event delivery" width="496"></p>

Use the service base URL and audience-bound token for the target environment. Substitute identifiers from an authorized record. Inspect parameters, request fields and response types in the interactive reference before sending a request.

[Interactive reference](../../../apps/web/public/reference/index.html) · [Connections](../../explore.html?lang=en#connections) · [Filter tools](../../explore.html?lang=en#tools)

## Declared scopes

A dash means the public entry does not assert that flag. Verify effective permissions for the current session.

| Scope | Purpose | Assistant | Staff only |
| --- | --- | --- | --- |
| `separ.cases:read` | Read your cases | Yes | — |
| `separ.cases:write` | Create and delete your cases | Yes | — |
| `separ.reviews:read` | Read contract reviews | Yes | — |
| `separ.reviews:write` | Review an offer or contract | Yes | — |
| `separ.calculations:write` | Calculate pay, severance and bonus | Yes | — |
| `separ.questions:read` | Read your labour law questions | Yes | — |
| `separ.questions:write` | Ask a labour law question | Yes | — |
| `separ.letters:write` | Draft negotiation letters | Yes | — |
| `separ.lawyers:read` | Find verified lawyers | Yes | — |
| `separ.shares:write` | Share a case with a lawyer | Yes | — |
| `separ.consultations:write` | Book a consultation | Yes | — |
| `separ.console:read` | See the reference data console | — | Yes |
| `separ.console:write` | Review rule sets and lawyers | — | Yes |

## MCP tools

<p align="center"><img src="../figures/tools.svg" alt="Workflow, tools and verification" width="496"></p>

Each row names a tool and its declared class. Read the tool policy and approval steps before a change.

| Tool | Class | Activation indicated in the reference |
| --- | --- | --- |
| `separ.answer_offer` | `critical` | No |
| `separ.delete_saved_item` | `critical` | No |
| `separ.book_consultation` | `outward` | No |
| `separ.cancel_consultation` | `outward` | No |
| `separ.confirm_consultation` | `outward` | No |
| `separ.decline_consultation` | `outward` | No |
| `separ.send_letter` | `outward` | No |
| `separ.share_case_with_lawyer` | `outward` | No |
| `separ.stop_sharing_case` | `outward` | No |
| `separ.ask_labor_law` | `read` | No |
| `separ.calculate_rights` | `read` | No |
| `separ.compare_offers` | `read` | No |
| `separ.find_lawyers` | `read` | No |
| `separ.get_case` | `read` | No |
| `separ.get_lawyer` | `read` | No |
| `separ.get_letter` | `read` | No |
| `separ.get_negotiation_plan` | `read` | No |
| `separ.get_next_steps` | `read` | No |
| `separ.get_offer_priorities` | `read` | No |
| `separ.get_usage` | `read` | No |
| `separ.list_case_shares` | `read` | No |
| `separ.list_consultation_requests` | `read` | No |
| `separ.list_consultations` | `read` | No |
| `separ.list_letter_kinds` | `read` | No |
| `separ.list_letters` | `read` | No |
| `separ.list_my_cases` | `read` | No |
| `separ.list_negotiation_drafts` | `read` | No |
| `separ.list_questions` | `read` | No |
| `separ.list_reminders` | `read` | No |
| `separ.list_saved_calculations` | `read` | No |
| `separ.open_separ_page` | `read` | No |
| `separ.review_contract` | `read` | No |
| `separ.search_records` | `read` | No |
| `separ.show_pay_tables` | `read` | No |
| `separ.suggest_dates` | `read` | No |
| `separ.add_offer` | `write` | No |
| `separ.add_reminder` | `write` | No |
| `separ.create_case` | `write` | No |
| `separ.create_negotiation_draft` | `write` | No |
| `separ.dismiss_suggestion` | `write` | No |
| `separ.draft_letter` | `write` | No |
| `separ.edit_letter` | `write` | No |
| `separ.edit_negotiation_draft` | `write` | No |
| `separ.edit_negotiation_message` | `write` | No |
| `separ.retry_question` | `write` | No |
| `separ.review_contract_again` | `write` | No |
| `separ.save_calculation` | `write` | No |
| `separ.save_negotiation_plan` | `write` | No |
| `separ.set_offer_priorities` | `write` | No |
| `separ.update_case` | `write` | No |
| `separ.update_offer_terms` | `write` | No |
| `separ.update_reminder` | `write` | No |
| `separ.update_review_finding` | `write` | No |
| `separ.write_negotiation_message` | `write` | No |

## Events

| Direction | Published contract names |
| --- | --- |
| Publishes | `separ.case.created`, `separ.review.completed`, `separ.case.deleted`, `separ.deadline.approaching` |
| Consumes | `core.dsr.requested`, `core.user.deleted`, `core.consent.revoked`, `core.entitlement.changed`, `core.application.status_changed`, `jooya.application.submitted`, `pazira.offer.accepted` |
| Webhooks | — |

Match the event identifier to the receiving record before replaying a delivery. Confirm the connection separately for this installation.

## HTTP operations

| Method | Path | Operation |
| --- | --- | --- |
| `GET` | `/livez` | Livez |
| `GET` | `/readyz` | Readyz |
| `GET` | `/v1/advice` | Next Steps |
| `POST` | `/v1/advice/dismissed` | Dismiss Step |
| `GET` | `/v1/calculations` | Saved Calculations |
| `POST` | `/v1/calculations` | Save Calculation |
| `POST` | `/v1/calculations/eidi` | Eidi |
| `POST` | `/v1/calculations/net-pay` | Net Pay |
| `POST` | `/v1/calculations/scenario` | Scenario |
| `POST` | `/v1/calculations/severance` | Severance |
| `DELETE` | `/v1/calculations/{calculation_id}` | Delete Calculation |
| `GET` | `/v1/calculations/{calculation_id}/report` | Calculation Report |
| `GET` | `/v1/cases` | List Cases |
| `POST` | `/v1/cases` | Create Case |
| `POST` | `/v1/cases/options` | Case Options |
| `DELETE` | `/v1/cases/{case_id}` | Delete Case |
| `GET` | `/v1/cases/{case_id}` | Get Case |
| `PATCH` | `/v1/cases/{case_id}` | Update Case |
| `GET` | `/v1/cases/{case_id}/changes` | Contract Changes |
| `POST` | `/v1/cases/{case_id}/changes/highlights` | Comparison Highlights |
| `GET` | `/v1/cases/{case_id}/clauses` | List Clauses |
| `GET` | `/v1/cases/{case_id}/date-suggestions` | Date Suggestions |
| `POST` | `/v1/cases/{case_id}/documents` | Upload Document |
| `GET` | `/v1/cases/{case_id}/documents/{document_id}/url` | Document Url |
| `DELETE` | `/v1/cases/{case_id}/negotiation` | Delete Negotiation Plan |
| `GET` | `/v1/cases/{case_id}/negotiation` | Negotiation Plan |
| `PUT` | `/v1/cases/{case_id}/negotiation` | Save Negotiation Plan |
| `POST` | `/v1/cases/{case_id}/negotiation/message` | Write Negotiation Message |
| `PUT` | `/v1/cases/{case_id}/negotiation/message` | Edit Negotiation Message |
| `GET` | `/v1/cases/{case_id}/report` | Case Report |
| `GET` | `/v1/cases/{case_id}/review` | Latest Review |
| `POST` | `/v1/cases/{case_id}/reviews` | Review Again |
| `GET` | `/v1/cases/{case_id}/shares` | List Shares |
| `POST` | `/v1/cases/{case_id}/shares` | Share Case |
| `DELETE` | `/v1/cases/{case_id}/terms` | Delete Terms |
| `PUT` | `/v1/cases/{case_id}/terms` | Save Terms |
| `GET` | `/v1/cases/{case_id}/terms/found` | Terms In The File |
| `GET` | `/v1/console/lawyers` | Lawyer Applications |
| `POST` | `/v1/console/lawyers/{lawyer_id}/reject` | Reject Lawyer |
| `POST` | `/v1/console/lawyers/{lawyer_id}/sign-off` | Verify Lawyer |
| `POST` | `/v1/console/lawyers/{lawyer_id}/suspend` | Suspend Lawyer |
| `GET` | `/v1/console/provisions` | Provisions |
| `POST` | `/v1/console/provisions` | Create Provision |
| `PUT` | `/v1/console/provisions/{provision_id}` | Change Provision |
| `POST` | `/v1/console/provisions/{provision_id}/sign-off` | Sign Off Provision |
| `POST` | `/v1/console/provisions/{provision_id}/withdraw` | Withdraw Provision |
| `GET` | `/v1/console/rule-sets` | All Rule Sets |
| `POST` | `/v1/console/rule-sets/import` | Import Rule Sets |
| `POST` | `/v1/console/rule-sets/{rule_set_id}/sign-off` | Sign Off Rule Set |
| `POST` | `/v1/console/rule-sets/{rule_set_id}/withdraw` | Withdraw Rule Set |
| `GET` | `/v1/consultations` | My Consultations |
| `POST` | `/v1/consultations` | Request Consultation |
| `POST` | `/v1/consultations/search` | Search Consultations |
| `POST` | `/v1/consultations/{consultation_id}/cancel` | Cancel Consultation |
| `POST` | `/v1/consultations/{consultation_id}/confirm` | Confirm Consultation |
| `POST` | `/v1/consultations/{consultation_id}/decline` | Decline Consultation |
| `GET` | `/v1/lawyers` | List Lawyers |
| `GET` | `/v1/lawyers/me` | My Lawyer Profile |
| `PUT` | `/v1/lawyers/me` | Save Lawyer Profile |
| `GET` | `/v1/lawyers/me/consultations` | Lawyer Calendar |
| `GET` | `/v1/lawyers/{lawyer_id}` | Get Lawyer |
| `GET` | `/v1/letters` | List Letters |
| `POST` | `/v1/letters` | Write Letter |
| `POST` | `/v1/letters/search` | Search Letters |
| `GET` | `/v1/letters/templates` | Templates |
| `DELETE` | `/v1/letters/{letter_id}` | Delete Letter |
| `GET` | `/v1/letters/{letter_id}` | Get Letter |
| `PUT` | `/v1/letters/{letter_id}` | Edit Letter |
| `GET` | `/v1/letters/{letter_id}/docx` | Letter Docx |
| `GET` | `/v1/letters/{letter_id}/report` | Letter Pdf |
| `POST` | `/v1/letters/{letter_id}/send` | Send Letter |
| `GET` | `/v1/me` | Me |
| `DELETE` | `/v1/me/data` | Delete Data |
| `GET` | `/v1/me/export` | Export |
| `DELETE` | `/v1/negotiation-drafts/{draft_id}` | Delete Draft |
| `PUT` | `/v1/negotiation-drafts/{draft_id}` | Edit Draft |
| `GET` | `/v1/neighbours` | Neighbours |
| `POST` | `/v1/offers` | Add Offer |
| `GET` | `/v1/offers/compare` | Compare Offers |
| `POST` | `/v1/offers/handover` | Read Handover |
| `POST` | `/v1/offers/search` | Search Offers |
| `GET` | `/v1/offers/weights` | Offer Weights |
| `PUT` | `/v1/offers/weights` | Save Offer Weights |
| `GET` | `/v1/questions` | Question History |
| `POST` | `/v1/questions` | Ask |
| `POST` | `/v1/questions/search` | Search Question History |
| `DELETE` | `/v1/questions/{question_id}` | Delete Question |
| `POST` | `/v1/questions/{question_id}/retry` | Retry Question |
| `GET` | `/v1/reminders` | List Reminders |
| `POST` | `/v1/reminders` | Add Reminder |
| `GET` | `/v1/reminders/calendar` | Calendar File |
| `POST` | `/v1/reminders/search` | Search Reminders |
| `DELETE` | `/v1/reminders/{reminder_id}` | Delete Reminder |
| `PATCH` | `/v1/reminders/{reminder_id}` | Update Reminder |
| `POST` | `/v1/reminders/{reminder_id}/reschedule` | Reschedule |
| `PATCH` | `/v1/reviews/{review_id}/flags/{flag_id}` | Update Flag |
| `GET` | `/v1/reviews/{review_id}/negotiation-drafts` | List Drafts |
| `POST` | `/v1/reviews/{review_id}/negotiation-drafts` | Create Draft |
| `GET` | `/v1/rule-sets` | Rule Sets |
| `GET` | `/v1/shared-cases` | Shared With Me |
| `GET` | `/v1/shared-cases/{share_id}` | Shared Case |
| `POST` | `/v1/shared-cases/{share_id}/declaration` | Declare |
| `GET` | `/v1/shared-cases/{share_id}/documents/{document_id}` | Shared Document |
| `DELETE` | `/v1/shared-cases/{share_id}/flags/{flag_id}/opinion` | Withdraw Opinion |
| `PUT` | `/v1/shared-cases/{share_id}/flags/{flag_id}/opinion` | Give Opinion |
| `DELETE` | `/v1/shares/{share_id}` | Revoke Share |
| `GET` | `/v1/usage` | Usage |

[Introduction](index.md) · [Features](features.md) · [AI agents](agents.md) · **Interfaces** · [Deployment](deployment.md)
