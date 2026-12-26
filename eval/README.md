# Evals

Each folder is one eval with its own README (what it measures, how to run it, results).

## Turning single harness stages off (ablation)

To see whether a stage of the chat's harness still helps with a model, run the same eval twice: once as it is, once
with that stage off. The difference is what the stage is worth. A stage is off when its name stands in the environment
variable `STARKLLM_GUARDS_OFF` of the backend that answers the eval:

```
STARKLLM_GUARDS_OFF=sum_facts                # one stage off
STARKLLM_GUARDS_OFF=payment_check,date_check # several, comma or space separated
STARKLLM_GUARDS_OFF=all                      # every stage below off
```

The switch works only in an eval build: the backend runs from the source tree with `STARKLLM_EVAL_BUILD=1` (pytest
sets it). A package for users ignores it with one warning line, so every stage runs there. The same variable also
turns off the answer checks of `services/guard_registry.py` when that list is in the code; the names of both lists can
stand in one setting.

New stages are the other way round: they are off until measured and are turned on with their own switch, for
example `STARKLLM_ANSWER_VALUES=on` for the values of an answer checked against the text read
(`services/answer_values.py`); see docs/settings.md.

Restart the backend after changing it. An eval that calls the services in its own process can use
`harness_switches.switched_off("sum_facts")` as a `with` block instead. Write the stages that were off into the head
of the result (`harness_switches.describe()`), so results with and without a stage are never mixed up. The app never
sets the variable: for users every stage is on.

| Stage | What it does |
|---|---|
| `payment_check` | After a document answer: an IBAN or an amount with a currency that is not in the text read gets a note (`services/payment_check.py`). |
| `date_check` | After the answer: a wrong result date of the DATE FACTS, wrong weekdays, dates that do not exist (`services/date_check.py`). |
| `sum_facts` | After the answer: the total worked out by the program under a wrong or missing one (`services/sum_facts.py`). |
| `change_claims` | After the answer: a change the answer claims but no tool made (`services/change_claims.py`). |
| `answer_facts` | Before the answer: the facts worked out by the program, repeated behind the question (`services/answer_facts.py`). |
| `weekday_fix` | While the answer is written: a wrong weekday beside its date is put right (`services/weekday_fix.py`). |
| `source_quality` | Before the answer: the "no good source" notice when no passage answers the question well (`services/source_quality.py`). |
| `quote_check` | The sources: quotations of the answer whose words are not in the passages (`services/quote_check.py`). |

The list lives in `backend/app/services/harness_switches.py` (`STAGES`); a test checks that every stage there asks its
switch and is named here. A new stage gets its name in both places.

Leave one out: for a subset of the everyday kit, run once with nothing off and once per stage off, same model, same
seed. Count per stage: answers that got better or worse, notes that fired, and for the notes of `answer_values` and
`payment_check` the false notes on answers that were right (should be about 0).
