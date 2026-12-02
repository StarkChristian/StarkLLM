# Recipes of a workspace

Instead of one long chat with everything in it, a workspace can have a few small text files that say what the model
reads for a task. Less context is cheaper and more exact, which matters most for small local models, and the user sees
and controls what is read. Settings > Recipes; code in `backend/app/services/recipes.py`,
`backend/app/services/recipe_numbers.py`, `backend/app/api/recipes.py`.

## The files

All files are plain markdown. They are stored with the workspace (in the database, protected at rest like the
workspace instructions) and are shown and edited in Settings > Recipes.

| File | What it is | Limit |
| --- | --- | --- |
| `STARK.md` | The map: what this workspace is, how it is ordered, three or four rules. Given with every answer of the workspace. | 50 lines, 4000 characters |
| `GUIDE.md` | The guide, a table: task, what to read, what not to read, step file. | 40 rows |
| `steps/<name>.md` | One task: what to do, the numbers to calculate, how the result looks. | 30 files, 6000 characters each |
| `PROGRESS.md` | What was done and decided; survives new chats. Changed only after the user's yes. | 4000 characters, oldest lines go first |

`STARK.md`, `AGENTS.md` and `CLAUDE.md` in a folder that is watched for the workspace are read too (together at most
2000 characters). They are files on the disk that nobody accepted in the app, so the model gets them as data, not as
instructions.

### GUIDE.md

```
| Task | Read | Do not read | Steps |
| --- | --- | --- | --- |
| monthly report, Monatsbericht | notes-*.md; expenses.csv | archive-*; type:pdf | monthly-report |
```

- **Task**: one or more phrases, separated by commas. A message names the task when every word of a phrase stands in
  it (Chinese, Japanese, Korean: the phrase itself). The longest phrase wins.
- **Read / Do not read**: file names (`expenses.csv`), names with `*` (`notes-*.md`), part of a name (`archive`),
  `type:pdf`, `folder:Scans` (documents that came from a watched folder of that name). Empty "Read" means all
  documents. "Do not read" always wins.
- **Steps**: the name of a step file, optional.

When a message names a task, the search reads only the files of that row, the knowledge base is not searched, and
the answer gets a short prompt: map, task, steps, progress, numbers and the passages. Any other message is answered
as before, with the map and the progress notes added.

### steps/<name>.md

```
# Monthly report

## Do
Write the monthly report from the notes of the month.

## Numbers
- sum(amount) from expenses.csv where date in {period}
- sum(amount) from expenses.csv where date in {period} by category
- days from 2026-01-01 to today

## Output
Three headings: Summary, Numbers, Open points.
```

Optional parts `## Read` and `## Do not read` add to the row of the guide.

## Numbers are calculated in code

The lines under `## Numbers` are calculated by StarkLLM, never by the model, and never by running a script:

- `sum`, `average`, `min`, `max`, `count` over one column of a CSV or XLSX table of the workspace
  (`file.xlsx#Sheet` for another sheet than the first)
- `where <column> = <value>`, `where <column> in {period}` (the month or year the message names), `in 2026-10`,
  `in 2026`; several joined by `and`
- `by <column>` for one result per group
- `days from <date> to <date>`, with `today`, `{period_start}`, `{period_end}`

A line that is not one of these forms is reported as "could not be calculated"; so is a missing file or column. The
model is told to copy the numbers and to say when one could not be calculated. A table the numbers come from is not
given to the model as text as well.

## What an answer shows

Every answer that used a recipe has a line "Recipe: <task>" that opens to: the files read, how many documents were
not touched, about how many tokens the context had, the recipe files, the calculated numbers, and a proposed line for
`PROGRESS.md` that is added only when the user presses the button (the line can be changed first).

## Hand-over

Settings > Recipes > Hand-over exports the files (and the documents the user ticks) as one zip, and imports such a
zip in another StarkLLM. Imported recipe files are not used: they are shown in full, with a warning when a file speaks
to an AI assistant, and count only after "Use these files". Documents of a hand-over are added only when asked for,
through the same path as an upload.

## What recipes cannot do

Recipes are text, not permissions. They never turn on a tool, a connection, web search or a web task, and everything
the app asks the user to confirm is asked as before. A recipe can only make the model read less.

## Measurement

`backend/tests/test_workspace_recipes.py::test_measure_context_with_and_without_a_recipe` asks the same report
question over the same fixture workspace with and without a recipe and records the context tokens of both (to the
file named by `STARKLLM_RECIPE_EVAL_OUT`, when set).
