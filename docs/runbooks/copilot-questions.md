# Workplace questions in Career Copilot

Choose **Ask about pay or workplace rights** (پرسش دربارهٔ دستمزد یا حقوق کار).
Describe the problem using 3–1,000 characters. Leave out names and contact details.
The workflow does one `separ.ask_labor_law` lookup with the person's scope
`separ.questions:read`. It cannot create a case. Any later request is a new run.

| Response | What the person sees | Next step |
|---|---|---|
| Working | The answer is pending. | Ask the same question shortly. |
| Refused | No answer was available in approved sources. | Consider asking a labour lawyer. No answered-question allowance is consumed. |
| Answered | Source names and full approved texts. | Review all sources. One answer counts toward the monthly allowance. |
| Incomplete evidence | No generated legal claim is displayed. | Review the original question in Separ. |

The model receives a summary-only request with additional tools disabled.
Its output may prioritize a source. Core displays the verified source text,
never an invented amount or rule. When a source set is missing or truncated,
the report cannot finish.

For an identical question from the same person within ten minutes, Separ checks
the prior MCP requests before creating another one. Repeating a pending request
does not create another worker job. When a newly approved source could answer a
previously refused question, Separ rechecks the question.

Before enabling the feature, synchronize the Separ manifest with Core, configure
the encryption key and the question worker, confirm that the model route is
available, and have reviewers publish appropriate provisions. Verify the
refusal case with an empty private corpus. Never publish test provisions to
the production legal library.
