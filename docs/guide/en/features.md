# Separ · Features

[Introduction](index.md) · **Features** · [AI agents](agents.md) · [Interfaces](interfaces.md) · [Deployment](deployment.md) · [فارسی](../fa/features.md)

Compare two offer versions. Highlight a changed notice period and the date it takes effect. Preserve the original wording, draft a clarification and choose exactly what to share with an adviser.

<p align="center"><img src="../figures/features.svg" alt="First task, feature index and AI assistant" width="496"></p>

| Guide | Before you start |
| --- | --- |
| [Review a contract](features.md#topic-review-contract) | Sign in and keep the contract or offer at hand as a PDF, Word file, text or photo under 15 MB. |
| [Write a negotiation message](features.md#topic-negotiate) | You need a finished review with at least one open finding. |
| [Compare two to four offers](features.md#topic-compare-offers) | Create one case for each offer. A file is not needed for comparing pay. |
| [Ask for better pay](features.md#topic-ask-for-more) | Save the offer's terms in its case first, so your goal can be compared with them. |
| [See what changed in a contract](features.md#topic-compare-versions) | Upload the new file in the same case. Both versions must be reviewed. |
| [Draft a letter](features.md#topic-letters) | Sign in. The letter is written in Persian. |
| [Keep deadlines](features.md#topic-reminders) | Sign in. A reminder can stand alone or belong to a case. |
| [Calculate pay, severance and the bonus](features.md#topic-calculate-pay) | No sign-in is needed. Net pay and the bonus need an approved table for the year. |
| [Ask a labour-law question](features.md#topic-ask-question) | Sign in. Leave names and personal details out of the question. |
| [Ask for a consultation](features.md#topic-book-lawyer) | Sign in and choose a verified lawyer. |
| [Share a case with a lawyer](features.md#topic-share-case) | The lawyer must have confirmed a consultation with you. |
| [Work as a lawyer](features.md#topic-lawyer-desk) | You need a lawyer’s licence. |
| [Approve tables, texts and lawyers](features.md#topic-approve-reference) | Staff only. Two different people must approve each item. |
| [Download or delete your data](features.md#topic-your-data) | Sign in with the account whose data you want. |

![Separ](../../images/workspace.png)

Separ keeps the original terms and review notes together. A review is a starting point for questions. Take unresolved contract terms to a qualified adviser.

<a id="topic-review-contract"></a>

## Review a contract

<p align="center"><img src="../figures/guide-review-contract.svg" alt="Review a contract" width="496"></p>

Sign in and keep the contract or offer at hand as a PDF, Word file, text or photo under 15 MB.

### Steps

1. Open Cases, create a case, choose the kind of work, then upload the file.
2. The review starts by itself.

### Worked example

Tara creates a case for her bakery contract and uploads the signed PDF. A finding mentions working hours, but the scan cuts off the last line of the clause.

Upload a complete scan. Open the working-hours finding in the new review and compare its quoted line with the document before relying on it.

### Check the result

Each finding shows the clause, the reason and the article of law. If a page could not be read, upload a clearer copy. Fixed rules make the review, and it is not legal advice.

> **Field note**
>
> If a finding cites text you can’t locate, compare that page with the original scan. Upload a clearer page before relying on the result.

### Related API operations and tools

- [`POST /v1/cases`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fcases)
- [`POST /v1/cases/{case_id}/documents`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fdocuments)
- [`GET /v1/cases/{case_id}/review`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Freview)
- [`separ.create_case`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=write+separ.create_case)
- [`separ.get_case`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.get_case)

[Interactive chapter](../../explore.html?lang=en#guide/review-contract) · [All features](features.md)

<a id="topic-negotiate"></a>

## Write a negotiation message

<p align="center"><img src="../figures/guide-negotiate.svg" alt="Write a negotiation message" width="496"></p>

You need a finished review with at least one open finding.

### Steps

1. In the result, mark what you accept or have settled.
2. Then choose “Write the message”.

### Worked example

An employer clarifies the work location but leaves the shift schedule unresolved. Arman marks the location finding settled and creates a message from the remaining findings.

Read the draft for a question about shifts. If it still asks about location, check the status of that finding and generate a fresh draft.

### Check the result

The text covers only open findings. Edit it before you use it; Separ sends it to no one.

> **Field note**
>
> If a point is missing from the negotiation draft, check its status in the review. Settled points are left out of the message.

### Related API operations and tools

- [`PATCH /v1/reviews/{review_id}/flags/{flag_id}`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=patch+%2Fv1%2Freviews%2F%7Breview_id%7D%2Fflags%2F%7Bflag_id%7D)
- [`POST /v1/reviews/{review_id}/negotiation-drafts`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Freviews%2F%7Breview_id%7D%2Fnegotiation-drafts)
- [`separ.update_review_finding`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=write+separ.update_review_finding)
- [`separ.create_negotiation_draft`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=write+separ.create_negotiation_draft)

[Interactive chapter](../../explore.html?lang=en#guide/negotiate) · [All features](features.md)

<a id="topic-compare-offers"></a>

## Compare two to four offers

<p align="center"><img src="../figures/guide-compare-offers.svg" alt="Compare two to four offers" width="496"></p>

Create one case for each offer. A file is not needed for comparing pay.

### Steps

1. In each case open Terms and pay and enter what the offer says.
2. In Compare offers, search by title.
3. Pick two to four offers across pages.

### Worked example

Leila compares two design offers. Northline allows four remote days per week and Fieldstone allows two. She enters each figure in its own case and selects both offers.

Check which column shows four remote days. If net pay is unavailable, compare the written gross amounts and hours without treating the missing result as zero.

### Check the result

The table shows gross and net pay, hours, terms, findings and the next date. Net pay needs an approved table for the year. Reported pay comes from Shafaf with its number of people and date.

> **Field note**
>
> If an offer is missing from the comparison, check its case title and saved terms. You can select offers from different result pages.

### Related API operations and tools

- [`PUT /v1/cases/{case_id}/terms`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=put+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fterms)
- [`POST /v1/offers/search`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Foffers%2Fsearch)
- [`GET /v1/offers/compare`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Foffers%2Fcompare)
- [`separ.update_offer_terms`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=write+separ.update_offer_terms)
- [`separ.compare_offers`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.compare_offers)

[Interactive chapter](../../explore.html?lang=en#guide/compare-offers) · [All features](features.md)

<a id="topic-ask-for-more"></a>

## Ask for better pay

<p align="center"><img src="../figures/guide-ask-for-more.svg" alt="Ask for better pay" width="496"></p>

Save the offer's terms in its case first, so your goal can be compared with them.

### Steps

1. Open Negotiate in the case.
2. Enter the pay you want, the least you would accept and your reasons, then write the message from the template or with AI.

### Worked example

Kian wants to ask for 65 million toman a month. He enters 60 million as his private minimum and explains that the proposed role includes weekend support.

Read the outgoing wording. It should ask for 65 million and mention weekend work. Keep the 60 million minimum out of any text you copy.

### Check the result

The least you would accept is never put in the message. A text from AI with a figure that is not yours is refused. Edit the message and send it yourself.

> **Field note**
>
> If a pay proposal is rejected, compare the amounts with the figures you entered. Keep your private minimum out of the message when editing it.

### Related API operations and tools

- [`PUT /v1/cases/{case_id}/negotiation`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=put+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fnegotiation)
- [`POST /v1/cases/{case_id}/negotiation/message`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fnegotiation%2Fmessage)
- [`separ.save_negotiation_plan`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=write+separ.save_negotiation_plan)
- [`separ.write_negotiation_message`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=write+separ.write_negotiation_message)

[Interactive chapter](../../explore.html?lang=en#guide/ask-for-more) · [All features](features.md)

<a id="topic-compare-versions"></a>

## See what changed in a contract

<p align="center"><img src="../figures/guide-compare-versions.svg" alt="See what changed in a contract" width="496"></p>

Upload the new file in the same case. Both versions must be reviewed.

### Steps

1. Open Files, choose two versions and inspect a finding to see the original clause.
2. With two or more findings, you can ask AI which two to review first.
3. Only public rule codes, risk levels and the direction of each change go to the model.
4. A verified selection uses one question.

### Worked example

A revised offer changes the trial period and the notice clause. Nika selects the first and revised files in the same case and asks which changes to read first.

Open each highlighted change and find its exact clause in both files. If a duration is unclear, carry that question to a lawyer before deciding.

### Check the result

Open either suggestion to read the exact clause and its version. Both versions remain visible if AI is unavailable. Choose a lawyer to review access before sharing. The rules await legal sign-off.

> **Field note**
>
> If a revised contract isn’t available for comparison, check that both files belong to the same case and both reviews have finished.

### Related API operations and tools

- [`GET /v1/cases/{case_id}/changes`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fchanges)
- [`POST /v1/cases/{case_id}/changes/highlights`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fchanges%2Fhighlights)
- [`GET /v1/cases/{case_id}/clauses`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fclauses)

[Interactive chapter](../../explore.html?lang=en#guide/compare-versions) · [All features](features.md)

<a id="topic-letters"></a>

## Draft a letter

<p align="center"><img src="../figures/guide-letters.svg" alt="Draft a letter" width="496"></p>

Sign in. The letter is written in Persian.

### Steps

1. Open Letters, choose a resignation, a request for a certificate or an objection, and fill in the fields.
2. Search saved letters by employer, kind or wording.

### Worked example

Mina drafts a request for an employment certificate. She notices she has changed her final working date in another tab while reviewing the email.

Reload the saved letter and check the corrected date before reviewing the message again. If an earlier attempt is queued, check its delivery status before sending another.

### Check the result

You get a draft with the article it rests on. A lawyer has not signed off the texts yet. Edit it, download the PDF or Word file, or check the recipient, reply address, subject and saved text before sending. If another tab changes the letter, reload and review it again. A queued message can still be awaiting delivery.

> **Field note**
>
> If a letter is still queued, check its status before sending another copy. Reopen the saved text if you edited it in a second tab.

### Related API operations and tools

- [`GET /v1/letters/{letter_id}`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fletters%2F%7Bletter_id%7D)
- [`PUT /v1/letters/{letter_id}`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=put+%2Fv1%2Fletters%2F%7Bletter_id%7D)
- [`POST /v1/letters/{letter_id}/send`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fletters%2F%7Bletter_id%7D%2Fsend)
- [`separ.get_letter`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.get_letter)
- [`separ.edit_letter`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=write+separ.edit_letter)

[Interactive chapter](../../explore.html?lang=en#guide/letters) · [All features](features.md)

<a id="topic-reminders"></a>

## Keep deadlines

<p align="center"><img src="../figures/guide-reminders.svg" alt="Keep deadlines" width="496"></p>

Sign in. A reminder can stand alone or belong to a case.

### Steps

1. Open Reminders, choose what it is for, the date and how many days before you want to be told.
2. Find any open case by title or browse the pages before saving.
3. Search reminders by topic, note, date or source.

### Worked example

Fieldstone extends the deadline for an offer from Tuesday to Thursday. Sam finds the open deadline under Fieldstone, selects Thursday and confirms the new date.

Filter for that week in Tehran time. Thursday should be the active deadline and the earlier Tuesday should appear in its history.

### Check the result

Select a due week (Saturday to Friday, Tehran time) to narrow the list. Open a case letter or reschedule an open deadline. Approve the new date to replace the reminder and preserve its prior dates in history. You get a notification in Resana. News from other Resana products, such as an application at the offer stage, is on the same page with its source and time.

> **Field note**
>
> If a Friday or Saturday deadline seems missing, clear the week filter and search by date. The displayed week starts on Saturday in Tehran.

### Related API operations and tools

- [`POST /v1/reminders/search`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Freminders%2Fsearch)
- [`POST /v1/reminders/{reminder_id}/reschedule`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Freminders%2F%7Breminder_id%7D%2Freschedule)
- [`GET /v1/reminders/calendar`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Freminders%2Fcalendar)
- [`separ.list_reminders`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.list_reminders)

[Interactive chapter](../../explore.html?lang=en#guide/reminders) · [All features](features.md)

<a id="topic-calculate-pay"></a>

## Calculate pay, severance and the bonus

<p align="center"><img src="../figures/guide-calculate-pay.svg" alt="Calculate pay, severance and the bonus" width="496"></p>

No sign-in is needed. Net pay and the bonus need an approved table for the year.

### Steps

1. Open Pay calculators, choose a calculation and enter the amount in toman.

### Worked example

Arman has an offer of 48 million toman a month. In the net pay calculator he enters 48,000,000 and checks the number of children used in the calculation.

Check the input unit and the year on the calculation table before saving. If no approved table covers the year, leave the net amount undecided.

### Check the result

The result shows every step and the table it used. Sign in to save it. If there is no approved table, Separ says so and does not guess.

> **Field note**
>
> If the result looks ten times too large, check whether you entered rials in the toman field. Confirm the year shown beside the calculation.

### Related API operations and tools

- [`GET /v1/rule-sets`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Frule-sets)
- [`POST /v1/calculations/net-pay`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fcalculations%2Fnet-pay)
- [`POST /v1/calculations`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fcalculations)
- [`separ.show_pay_tables`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.show_pay_tables)
- [`separ.calculate_rights`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.calculate_rights)

[Interactive chapter](../../explore.html?lang=en#guide/calculate-pay) · [All features](features.md)

<a id="topic-ask-question"></a>

## Ask a labour-law question

<p align="center"><img src="../figures/guide-ask-question.svg" alt="Ask a labour-law question" width="496"></p>

Sign in. Leave names and personal details out of the question.

### Steps

1. Open Questions, write one clear question and choose Ask.
2. Search all questions to find earlier questions, answers or citations.

### Worked example

Before a shift change, Tara asks one question about overtime for her employment arrangement. She leaves colleagues’ names and phone numbers out of the question.

Open the cited provision and compare its wording with Tara’s circumstances. If Separ cannot find an approved provision, take the question to a qualified adviser.

### Check the result

AI writes the answer from approved legal texts and shows them. When no approved text fits, Separ does not answer. It is not legal advice.

> **Field note**
>
> If no approved source fits, split a multi-part question into separate topics. Leave out names, contact details and case numbers.

### Related API operations and tools

- [`POST /v1/questions`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fquestions)
- [`GET /v1/questions`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fquestions)
- [`POST /v1/questions/search`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fquestions%2Fsearch)
- [`separ.ask_labor_law`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.ask_labor_law)
- [`separ.list_questions`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.list_questions)

[Interactive chapter](../../explore.html?lang=en#guide/ask-question) · [All features](features.md)

<a id="topic-book-lawyer"></a>

## Ask for a consultation

<p align="center"><img src="../figures/guide-book-lawyer.svg" alt="Ask for a consultation" width="496"></p>

Sign in and choose a verified lawyer.

### Steps

1. Open the lawyer’s page, choose a day and time, and add a case only if they should see all of it.

### Worked example

Leila wants an initial conversation about a work schedule. She requests a Tuesday appointment without attaching her full contract case.

Find the lawyer in Consultations and check the response. Wait for confirmation before treating Tuesday as booked, then agree on the fee directly.

### Check the result

The lawyer confirms or declines. In Consultations, search all bookings by lawyer name or date, filter the displayed page and cancel an upcoming visit. Payment is agreed with the lawyer.

> **Field note**
>
> If you want to discuss just one issue, leave the case unattached when booking. After confirmation you can choose what to share separately.

### Related API operations and tools

- [`GET /v1/lawyers/{lawyer_id}`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Flawyers%2F%7Blawyer_id%7D)
- [`POST /v1/consultations`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fconsultations)
- [`GET /v1/consultations`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fconsultations)
- [`separ.find_lawyers`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.find_lawyers)
- [`separ.list_consultations`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.list_consultations)

[Interactive chapter](../../explore.html?lang=en#guide/book-lawyer) · [All features](features.md)

<a id="topic-share-case"></a>

## Share a case with a lawyer

<p align="center"><img src="../figures/guide-share-case.svg" alt="Share a case with a lawyer" width="496"></p>

The lawyer must have confirmed a consultation with you.

### Steps

1. Open the case, choose “Share with a lawyer”, then what they see, until when, and whether they may download.

### Worked example

Sam wants a lawyer to review the findings in his warehouse case until Friday. He chooses the material the lawyer can see, sets the end date and leaves downloads off.

Check the lawyer, expiry and download setting in the case. If the review finishes on Wednesday, end access then and inspect the access log.

### Check the result

The access log shows each time the case was opened. End the access whenever you want.

> **Field note**
>
> If your lawyer can’t open a shared item, check the consultation status, access expiry and which documents you selected.

### Related API operations and tools

- [`POST /v1/cases/{case_id}/shares`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fshares)
- [`GET /v1/cases/{case_id}/shares`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fshares)
- [`DELETE /v1/shares/{share_id}`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=delete+%2Fv1%2Fshares%2F%7Bshare_id%7D)
- [`separ.list_case_shares`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.list_case_shares)
- [`separ.stop_sharing_case`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=outward+separ.stop_sharing_case)

[Interactive chapter](../../explore.html?lang=en#guide/share-case) · [All features](features.md)

<a id="topic-lawyer-desk"></a>

## Work as a lawyer

<p align="center"><img src="../figures/guide-lawyer-desk.svg" alt="Work as a lawyer" width="496"></p>

You need a lawyer’s licence.

### Steps

1. Open “Join as a lawyer” and send your details.
2. Two staff members check the licence.

### Worked example

A lawyer receives a consultation request and a shared case concerning the same employer. She remembers previously advising that employer.

Leave the case unopened and do not declare the absence of a conflict. Review the consultation request separately and decline it if necessary.

### Check the result

Requests and shared cases appear on your desk. Before a case opens, you declare no conflict of interest.

> **Field note**
>
> If a confirmed consultation has no visible case, check whether the client shared one. A booking alone doesn’t give document access.

### Related API operations and tools

- [`GET /v1/shared-cases`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fshared-cases)
- [`GET /v1/lawyers/me/consultations`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Flawyers%2Fme%2Fconsultations)
- [`POST /v1/consultations/{consultation_id}/decline`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fconsultations%2F%7Bconsultation_id%7D%2Fdecline)
- [`separ.list_consultation_requests`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.list_consultation_requests)
- [`separ.decline_consultation`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=outward+separ.decline_consultation)

[Interactive chapter](../../explore.html?lang=en#guide/lawyer-desk) · [All features](features.md)

<a id="topic-approve-reference"></a>

## Approve tables, texts and lawyers

<p align="center"><img src="../figures/guide-approve-reference.svg" alt="Approve tables, texts and lawyers" width="496"></p>

Staff only. Two different people must approve each item.

### Steps

1. Open the staff desk, compare the item with its official source, then approve, withdraw or reject it.

### Worked example

A reviewer spots a missing paragraph in a draft provision while comparing it with the official publication. The editor restores the paragraph in the draft.

Compare the corrected wording again. Keep the item in review until both required checks have been recorded for that version.

### Check the result

Nothing is used or listed before the second approval. Editing a text makes it a draft again.

> **Field note**
>
> If a corrected text returned to draft, compare the new wording with its source. Approvals for the previous wording don’t carry over.

### Related API operations and tools

- [`GET /v1/console/provisions`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fconsole%2Fprovisions)
- [`PUT /v1/console/provisions/{provision_id}`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=put+%2Fv1%2Fconsole%2Fprovisions%2F%7Bprovision_id%7D)
- [`POST /v1/console/provisions/{provision_id}/sign-off`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=post+%2Fv1%2Fconsole%2Fprovisions%2F%7Bprovision_id%7D%2Fsign-off)

[Interactive chapter](../../explore.html?lang=en#guide/approve-reference) · [All features](features.md)

<a id="topic-your-data"></a>

## Download or delete your data

<p align="center"><img src="../figures/guide-your-data.svg" alt="Download or delete your data" width="496"></p>

Sign in with the account whose data you want.

### Steps

1. Open Account, download the JSON file, or choose “Delete my data” and confirm.

### Worked example

After a settlement, Nika wants a copy of her cases and letters. She downloads the JSON export and looks for the settlement by the title she gave it.

Check that the file opens and contains the record she needs. If she only wanted a copy, stop there and leave the delete control untouched.

### Check the result

Deletion cannot be undone. Only this month’s usage count stays.

> **Field note**
>
> If the download lacks an expected case, verify which account you used before requesting deletion.

### Related API operations and tools

- [`GET /v1/me/export`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fme%2Fexport)
- [`GET /v1/cases`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=api&item=get+%2Fv1%2Fcases)
- [`separ.list_my_cases`](../../../apps/web/public/reference/index.html?lang=en&product=separ&section=tools&item=read+separ.list_my_cases)

[Interactive chapter](../../explore.html?lang=en#guide/your-data) · [All features](features.md)

[Introduction](index.md) · **Features** · [AI agents](agents.md) · [Interfaces](interfaces.md) · [Deployment](deployment.md)
