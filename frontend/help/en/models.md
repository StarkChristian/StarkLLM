---
title: AI models
summary: Choose, download and remove AI models in the Model Hub, see which ones fit this computer, and adjust how answers are generated.
keywords: model, models, AI model, model hub, download model, install, delete model, switch model, ollama, cloud, API key, temperature, graphics card, GPU, memory, recommended
---

StarkLLM answers with an AI model that runs on this computer. At the first start, the desktop app picks a model that suits your hardware, and the dashboard explains that choice once. You can change the model at any time.

## The Model Hub {#hub}

Open the Model Hub with the **AI Model** button near the bottom of the sidebar (it shows the model in use), or press `Ctrl+K` and choose **Model Hub & Switcher**.

At the top, the hub shows **This computer** (memory, graphics card, free disk space) and which model StarkLLM recommends for it, and why. It may also name a model **For questions about images**.

On a computer with little memory, the recommended model also depends on your language, because some small models write some languages better than others.

The hub has two tabs:

- **Recommended Models**: models you can download. Filter them by category (for example **Coding**, **Images** or **Compact**). Each card shows its download size and whether it fits this computer: **Fits well**, **Tight (slower)** or **Will not fit**, with the reason in one line. The best ones carry **Recommended for this computer**.
- **Installed Local Models**: the models already on this computer. The one in use is marked **Active**.

To download a model, choose **Install Model** on its card. A bar shows the progress and, after a few seconds, the time left. You can also type the name of any Ollama model in the box at the top and choose **Pull Model**.

To switch, choose **Select as Active** (first tab) or **Use This Model** (second tab). To free disk space, choose **Delete** on an installed model and confirm.

In the desktop app, installed models also show how well they suit web tasks.

> **Note:** Downloading needs the privacy switch on **Connected**. Models that are already on this computer work in every mode. Only the administrator of this StarkLLM can install or delete models; other accounts choose among the installed ones.

## Model Settings {#settings}

Open **Settings** > **Answers and AI model**.

Pick the model under **AI model**; the list shows how well each model fits this computer.

Everything else is in the part **For experts**, which is closed at first. Under **AI provider** choose:

- **On this computer**: the model runs on this computer.
- **Online or other**: an online service or another program that speaks the same language. Enter the **Address**, the **Key** and the **Model**, or start from one of the **Quick Presets**. If the address is not on this computer, StarkLLM warns that your questions and the document passages found for them are sent to that service, and the chat shows this while it is active. Online services do not work while the [privacy switch](help:privacy#levels) is on Offline or Confidential. The desktop app keeps the key in the protected key store of this computer and never shows it again; it is not part of a backup. Nothing changes before you choose **Save and use this AI**.

Below that you can fine-tune the answers:

- **Creativity**: higher values make answers more creative, lower values more predictable.
- **Variety of words**: controls how varied the word choice is.
- **Longest answer**: the longest answer allowed. Leave it empty to use the model's own limit.

A change of these values is saved at once. **Reset** goes back to the usual values.

## Web search with your own key {#web-search-key}

For experienced users, also in the part **For experts** and only in the desktop app. You can let an official search service answer your [web searches](help:chat#options): **Brave Search** or **Mojeek**. You need a key from that service; the link to its page is in the settings.

- When **Web Search** is on, StarkLLM asks this service first. If the key is wrong or used up, or the service does not answer, the chat says so and StarkLLM searches the web without your key, as before.
- The service receives your question and your key, but no documents and nothing else of the chat. It may charge you for it. StarkLLM earns nothing from it.
- The pages found stand under the answer. The services do not allow keeping them: when you open the chat again later, only the answer is there. An export of the chat does not contain them either.
- The key is kept in the protected key store of this computer. It is never shown again and is not part of a backup. **Remove key** deletes it.
- **Test the key** makes one search for the word “test”. Nothing is sent while the [privacy switch](help:privacy#levels) is on Offline or Confidential.
