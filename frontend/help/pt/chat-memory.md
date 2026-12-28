---
title: Chats longos e a memória do chat
summary: Veja quanto da memória da IA um chat ocupa, resuma um chat longo e defina quando o StarkLLM faz isso sozinho.
keywords: tokens, contexto, tamanho do contexto, memória do chat, chat longo, resumo, resumir, compactar, esquecer, medidor, configurações do chat
---

Um modelo de IA só consegue ler uma quantidade limitada de texto de uma vez: o tamanho do contexto, contado em tokens (cerca de três quartos de uma palavra cada). Sua pergunta, as instruções, os trechos dos seus documentos e o chat até agora precisam caber nele.

## O medidor de memória {#meter}

Abaixo do modelo de IA na barra lateral, uma pequena barra mostra quanto do tamanho do contexto do modelo atual o chat ocupou na última resposta, por exemplo “6.2k / 16k · 38 %”. Aponte para ela para ver o que a ocupa: histórico do chat, documentos, o resumo do chat e instruções. Clique nela para abrir o resumo do chat.

## O resumo de um chat longo {#summary}

Quando a memória fica cheia, o StarkLLM escreve para a IA um resumo curto da parte mais antiga do chat: o que você pediu que ela seguisse, fatos que você informou, objetivos, decisões, documentos e perguntas em aberto. Suas mensagens continuam no chat; só muda o que a IA lê. Uma linha no chat mostra onde o resumo termina.

- Abaixo de uma resposta, escolha **Resumir tudo até aqui** para fazer isso você mesmo.
- Na janela do resumo, você pode ler e corrigir o resumo, desfazê-lo com **Desfazer resumo** ou escolher **Iniciar um novo chat com este resumo**.

O StarkLLM compara os números e as datas do resumo com suas mensagens. “(?)” depois de um número significa que ele não foi encontrado nelas: confira-o. Se uma mensagem do chat parecia golpe, o resumo registra isso em **Avisos**. Mesmo assim, um resumo pode deixar algo de fora, por isso fixe o que for importante.

Está trabalhando em um discurso ou em uma carta em um chat longo? Peça “Mostre o discurso inteiro como está agora”. O StarkLLM então mostra a versão mais recente palavra por palavra, como ela está no chat; a IA não a escreve de novo. As alterações que você pediu e que ainda faltam são listadas abaixo dela. Isso funciona quando o chat contém pelo menos duas versões do texto, o espaço de trabalho não tem documentos e você não pede mais nada. Caso contrário, a IA responde, e a redação dela pode ser diferente: compare-a com a versão anterior.

## Fixe o que precisa ficar {#pins}

Algumas coisas precisam chegar à IA palavra por palavra, como uma cláusula de contrato ou um endereço exato. Escolha o alfinete abaixo de uma mensagem: ela então fica inteira no que a IA lê, mesmo em um chat muito longo. Na janela do resumo, você pode ver as mensagens fixadas, desafixá-las e fixar um documento do espaço de trabalho: a IA é informada sobre ele em cada pergunta, e os trechos dele têm preferência quando o StarkLLM pesquisa. É possível fixar até 10 mensagens e 5 documentos em um chat.

## Configurações dos chats {#settings}

Abra **Configurações** > **Respostas e modelo de IA**. Ali você escolhe se quer **Resumir chats longos automaticamente**. As outras opções ficam na parte **Para especialistas**:

- **Quando um chat longo é resumido**: o quanto a memória precisa estar cheia (75 % por padrão).
- **Perguntas mais recentes guardadas palavra por palavra**: essa quantidade de perguntas, com as respostas, nunca é resumida (3 por padrão).
- **Quanto a IA lê de uma só vez**: o tamanho do contexto do modelo atual. O StarkLLM nunca passa do que este computador permite para ele. Um valor maior significa que a IA lê mais texto de uma só vez, mas precisa de mais memória e responde mais devagar.
