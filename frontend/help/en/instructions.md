---
title: Instructions and prompt templates
summary: Tell StarkLLM about yourself and how it should answer, give a workspace its own role, and reuse prompts with templates.
keywords: custom instructions, profile, persona, system prompt, workspace instructions, role, tone, style, prompt template, templates, variables, reuse prompt
---

Instructions change how StarkLLM answers without repeating yourself in every message. Custom instructions apply everywhere; workspace instructions apply in one workspace only.

## Custom instructions {#instructions}

Open **Settings** > **Answers and AI model** > **About you and how to answer**. There are two fields:

- **About you**: what StarkLLM should know about you, for example your job or the town you live in.
- **How StarkLLM should answer**: for example "Always be concise", "Use bullet points" or "Use a formal tone".

Choose **Save Instructions**. They are used for the answers of your account in every workspace.

## Instructions for one workspace {#workspace}

A workspace can have its own role, for example a coding assistant, a legal analyst or a language tutor.

1. Switch to the workspace you want to change. The page always works on the active workspace and shows its name.
2. Open **Settings** > **Answers and AI model** > **Instructions for this workspace**.
3. Write the instructions in **Workspace System Prompt**.
4. Choose **Save Instructions**.

The instructions apply to all new messages in this workspace. Your custom instructions still apply as well. To go back to StarkLLM's normal behaviour, empty the field and choose **Save Instructions** again.

If no workspace is active, the page asks you to switch to one first.

## My words {#glossary}

Your own translations of words in your letters, for example “Nebenkosten” = “service charges”. StarkLLM uses them when such a word is in your question or in the document, also when it translates.

**Settings** > **Answers and AI model** > **My words**: **Word in the letter**, **Your translation**, **Add**. **Load from file** / **Save as file**.

You can also say in the chat: “Always translate Nebenkosten as service charges”. StarkLLM then asks before it saves.

Stored only on this PC, and encrypted when protection is on (Settings, Protection).

## Prompt templates {#templates}

A prompt template is a text you use often, saved so you can insert it with two clicks.

1. In the chat, choose the **+** button next to the message box, then **Add a prompt template**.
2. In **Prompt Templates**, choose **Create**.
3. Enter a **Title**, the **Prompt Content** and, if you like, **Tags (optional)** separated by commas.
4. Choose **Save Template**.

To use a template, click it in the list. Its text is added to the message box, after anything you have already typed. You can still change it before you send it.

Templates can contain blanks in double curly brackets, for example `{{customer}}` or `{{date}}`. When you pick such a template, StarkLLM asks you to fill in each blank (**Fill Template Variables**); choose **Insert Prompt** to add the finished text.

Use **Search templates...** to find a template by its title or tags. **Edit** changes a template; **Delete** removes it after you confirm.
