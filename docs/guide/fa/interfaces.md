# سپر · رابط‌ها

[معرفی](index.md) · [امکانات](features.md) · [دستیار و عامل‌ها](agents.md) · **رابط‌ها** · [راه‌اندازی](deployment.md) · [English](../en/interfaces.md)

رقم‌ها را در شفاف بسنجید و متن توافق را در سپر نگه دارید. برای اشتراک پرونده با بازبین، رضایت جداگانه ثبت کنید.

<p align="center"><img src="../figures/connections.svg" alt="اتصال و تبادل رویداد" width="496"></p>

برای هر درخواست از نشانی سرویس همان محیط و توکن مختص مخاطب آن استفاده کنید. الگوی مسیر را با شناسهٔ پروندهٔ مجاز پر کنید. روش، پارامترها و پاسخ را در مرجع تعاملی بخوانید.

[مرجع تعاملی](../../../apps/web/public/reference/index.html) · [اتصال‌ها](../../explore.html?lang=fa#connections) · [فیلتر ابزارها](../../explore.html?lang=fa#tools)

## دامنه‌های دسترسی

خط تیره یعنی این ویژگی در شرح عمومی آن دامنه ثبت نشده است. مجوز مؤثر را در نشست جاری بررسی کنید.

| دامنه | کاربرد | دستیار | فقط کارکنان |
| --- | --- | --- | --- |
| `separ.cases:read` | دیدن پرونده‌های شما | بله | — |
| `separ.cases:write` | ساخت و حذف پرونده | بله | — |
| `separ.reviews:read` | دیدن نتیجهٔ بررسی قرارداد | بله | — |
| `separ.reviews:write` | بررسی آفر یا قرارداد | بله | — |
| `separ.calculations:write` | محاسبهٔ حقوق، سنوات و عیدی | بله | — |
| `separ.questions:read` | دیدن سؤال‌های حقوق کار | بله | — |
| `separ.questions:write` | پرسیدن سؤال حقوق کار | بله | — |
| `separ.letters:write` | نوشتن پیام مذاکره | بله | — |
| `separ.lawyers:read` | پیدا کردن وکیل تأییدشده | بله | — |
| `separ.shares:write` | اشتراک پرونده با وکیل | بله | — |
| `separ.consultations:write` | رزرو مشاوره | بله | — |
| `separ.console:read` | دیدن پنل تیم رسانا | — | بله |
| `separ.console:write` | بررسی جدول‌ها و وکلا | — | بله |

## ابزارهای MCP

<p align="center"><img src="../figures/tools.svg" alt="گردش کار و ابزارها" width="496"></p>

ردیف‌ها کلاس هر ابزار را نشان می‌دهند. برای هر تغییر ابتدا سیاست همان ابزار و مراحل تأیید را بخوانید.

| ابزار | نوع | نیاز به فعال‌سازی در مرجع |
| --- | --- | --- |
| `separ.answer_offer` | `critical` | خیر |
| `separ.delete_saved_item` | `critical` | خیر |
| `separ.book_consultation` | `outward` | خیر |
| `separ.cancel_consultation` | `outward` | خیر |
| `separ.confirm_consultation` | `outward` | خیر |
| `separ.decline_consultation` | `outward` | خیر |
| `separ.send_letter` | `outward` | خیر |
| `separ.share_case_with_lawyer` | `outward` | خیر |
| `separ.stop_sharing_case` | `outward` | خیر |
| `separ.ask_labor_law` | `read` | خیر |
| `separ.calculate_rights` | `read` | خیر |
| `separ.compare_offers` | `read` | خیر |
| `separ.find_lawyers` | `read` | خیر |
| `separ.get_case` | `read` | خیر |
| `separ.get_lawyer` | `read` | خیر |
| `separ.get_letter` | `read` | خیر |
| `separ.get_negotiation_plan` | `read` | خیر |
| `separ.get_next_steps` | `read` | خیر |
| `separ.get_offer_priorities` | `read` | خیر |
| `separ.get_usage` | `read` | خیر |
| `separ.list_case_shares` | `read` | خیر |
| `separ.list_consultation_requests` | `read` | خیر |
| `separ.list_consultations` | `read` | خیر |
| `separ.list_letter_kinds` | `read` | خیر |
| `separ.list_letters` | `read` | خیر |
| `separ.list_my_cases` | `read` | خیر |
| `separ.list_negotiation_drafts` | `read` | خیر |
| `separ.list_questions` | `read` | خیر |
| `separ.list_reminders` | `read` | خیر |
| `separ.list_saved_calculations` | `read` | خیر |
| `separ.open_separ_page` | `read` | خیر |
| `separ.review_contract` | `read` | خیر |
| `separ.search_records` | `read` | خیر |
| `separ.show_pay_tables` | `read` | خیر |
| `separ.suggest_dates` | `read` | خیر |
| `separ.add_offer` | `write` | خیر |
| `separ.add_reminder` | `write` | خیر |
| `separ.create_case` | `write` | خیر |
| `separ.create_negotiation_draft` | `write` | خیر |
| `separ.dismiss_suggestion` | `write` | خیر |
| `separ.draft_letter` | `write` | خیر |
| `separ.edit_letter` | `write` | خیر |
| `separ.edit_negotiation_draft` | `write` | خیر |
| `separ.edit_negotiation_message` | `write` | خیر |
| `separ.retry_question` | `write` | خیر |
| `separ.review_contract_again` | `write` | خیر |
| `separ.save_calculation` | `write` | خیر |
| `separ.save_negotiation_plan` | `write` | خیر |
| `separ.set_offer_priorities` | `write` | خیر |
| `separ.update_case` | `write` | خیر |
| `separ.update_offer_terms` | `write` | خیر |
| `separ.update_reminder` | `write` | خیر |
| `separ.update_review_finding` | `write` | خیر |
| `separ.write_negotiation_message` | `write` | خیر |

## رویدادها

| مسیر | نام‌های ثبت‌شده |
| --- | --- |
| انتشار | `separ.case.created`, `separ.review.completed`, `separ.case.deleted`, `separ.deadline.approaching` |
| مصرف | `core.dsr.requested`, `core.user.deleted`, `core.consent.revoked`, `core.entitlement.changed`, `core.application.status_changed`, `jooya.application.submitted`, `pazira.offer.accepted` |
| وب‌هوک | — |

پیش از تکرار تحویل، شناسهٔ رویداد و وضعیت مقصد را با هم ببینید. مشخصات یک رویداد به معنای وجود اتصال فعال در محیط شما نیست.

## عملیات HTTP

| روش | مسیر | عنوان در قرارداد |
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

[معرفی](index.md) · [امکانات](features.md) · [دستیار و عامل‌ها](agents.md) · **رابط‌ها** · [راه‌اندازی](deployment.md)
