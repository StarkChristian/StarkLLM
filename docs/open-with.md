# "Open with" in Windows

StarkLLM is in the list of **Open with** in Explorer, under the name **StarkLLM**, for: pdf, docx, txt, md, png, jpg, jpeg, webp, tif, tiff.

## What happens

1. Windows starts StarkLLM with the path of the file. When StarkLLM already runs, the second start hands the path to the running one.
2. A window shows the name of the file and asks. Nothing has been read or added yet.
   - **Add and ask**: a copy goes to the chosen workspace, like any upload, and that workspace opens.
   - **Only ask**: the local model answers questions about the file. Neither the file nor the answers are kept, and nothing goes to an online provider.
   - **Cancel**: nothing happens.

A long file does not fit into one question. With **Only ask** the model gets its beginning and the parts that share the most words with the question; the window says so.

## What is taken

Only an existing, regular file of one of the types above, up to 100 MB, on a drive of this PC. Web addresses, network paths, shortcuts, folders and programs are not opened. The page gets the name of the file and a token, never its path.

## What the installer writes

Per type one value with our own name (`StarkLLM.OpenFile` in `OpenWithProgids`), and our own key `Software\Classes\StarkLLM.OpenFile`. The default program of a type and the entries of other programs are not touched. Uninstalling removes both.

## Where it is in the code

| Part | File |
| --- | --- |
| Entries in Windows | `desktop/build/installer.nsh` |
| Taking and checking the file | `desktop/open-with.js` |
| The window | `frontend/src/components/OpenWith.jsx`, `frontend/src/utils/openWith.js` |
| Answers without keeping the file | `backend/app/api/file_questions.py`, `backend/app/services/file_question.py` |

The list of types is in three places (installer, `open-with.js`, `file_question.py`); tests compare them.

To try by hand: install, right-click a PDF, **Open with**, **StarkLLM**; once with StarkLLM closed and once while it runs.
