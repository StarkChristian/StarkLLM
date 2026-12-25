---
title: Instruções e modelos de prompt
summary: Diga ao StarkLLM quem você é e como ele deve responder, dê a um espaço de trabalho uma função própria e reutilize prompts com modelos de prompt.
keywords: instruções personalizadas, perfil, persona, prompt de sistema, instruções do espaço de trabalho, função, tom, estilo, modelo de prompt, templates, variáveis, reutilizar prompt
---

As instruções mudam a forma como o StarkLLM responde, sem que você precise repetir a mesma coisa em cada mensagem. As instruções personalizadas valem em todos os lugares; as instruções do espaço de trabalho valem apenas em um espaço de trabalho.

## Instruções personalizadas {#instructions}

Abra **Configurações** > **Respostas e modelo de IA** > **Sobre você e como responder**. Há dois campos:

- **Sobre você**: o que o StarkLLM deve saber sobre você, por exemplo sua profissão ou a cidade onde mora.
- **Como o StarkLLM deve responder**: por exemplo “Seja sempre conciso”, “Use tópicos” ou “Use um tom formal”.

Escolha **Salvar instruções**. Elas são usadas nas respostas da sua conta em todos os espaços de trabalho.

## Instruções para um espaço de trabalho {#workspace}

Um espaço de trabalho pode ter uma função própria, por exemplo assistente de programação, analista jurídico ou professor de idiomas.

1. Mude para o espaço de trabalho que deseja alterar. A página sempre atua no espaço de trabalho ativo e mostra o nome dele.
2. Abra **Configurações** > **Respostas e modelo de IA** > **Instruções para este espaço de trabalho**.
3. Escreva as instruções em **Prompt de sistema do espaço de trabalho**.
4. Escolha **Salvar instruções**.

As instruções valem para todas as novas mensagens neste espaço de trabalho. Suas instruções personalizadas continuam valendo também. Para voltar ao comportamento normal do StarkLLM, esvazie o campo e escolha **Salvar instruções** de novo.

Se nenhum espaço de trabalho estiver ativo, a página pede que você mude para um primeiro.

## Minhas palavras {#glossary}

Suas próprias traduções de palavras das suas cartas, por exemplo “Nebenkosten” = “despesas extras”. O StarkLLM as usa quando essa palavra está na sua pergunta ou no documento, também ao traduzir.

**Configurações** > **Respostas e modelo de IA** > **Minhas palavras**: **Palavra na carta**, **Sua tradução**, **Adicionar**. **Carregar de arquivo** / **Salvar como arquivo**.

Você também pode dizer no chat: “Traduza sempre Nebenkosten como despesas extras”. O StarkLLM pergunta antes de salvar.

Armazenado somente neste PC e criptografado quando a proteção está ativada (Configurações, Proteção).

## Modelos de prompt {#templates}

Um modelo de prompt é um texto que você usa com frequência, salvo para ser inserido com dois cliques.

1. No chat, escolha o botão **+** ao lado da caixa de mensagem e depois **Adicionar um modelo de prompt**.
2. Em **Modelos de prompt**, escolha **Criar**.
3. Digite um **Título**, o **Conteúdo do prompt** e, se quiser, **Tags (opcional)** separadas por vírgulas.
4. Escolha **Salvar modelo de prompt**.

Para usar um modelo de prompt, clique nele na lista. O texto dele é adicionado à caixa de mensagem, depois do que você já digitou. Você ainda pode alterá-lo antes de enviar.

Os modelos de prompt podem conter lacunas entre chaves duplas, por exemplo `{{customer}}` ou `{{date}}`. Quando você escolhe um modelo de prompt assim, o StarkLLM pede que você preencha cada lacuna (**Preencher variáveis do modelo de prompt**); escolha **Inserir prompt** para adicionar o texto pronto.

Use **Pesquisar modelos de prompt...** para encontrar um modelo de prompt pelo título ou pelas tags. **Editar** altera um modelo de prompt; **Excluir** o remove depois que você confirmar.
