---
title: Primeiros passos
summary: O que acontece na primeira inicialização, como funciona o tour guiado, onde encontrar ajuda e quem é a Lucy.
keywords: início, começar, primeira inicialização, configuração, boas-vindas, tour, guia, ajuda, central de ajuda, F1, Lucy, robô, introdução, iniciante
---

O StarkLLM é um assistente privado para suas cartas e documentos. Ele funciona neste computador: seus arquivos, chats e respostas ficam aqui.

## A primeira inicialização {#first-start}

Quando o StarkLLM é aberto pela primeira vez, a página **Bem-vindo ao StarkLLM** verifica se tudo de que ele precisa está pronto: o **Servidor da API de back-end**, o **Mecanismo Ollama**, um modelo de texto e um modelo de embedding. Na primeira execução, o mecanismo pode levar um ou dois minutos para iniciar. A página aguarda e abre o aplicativo sozinha assim que tudo estiver pronto.

- **Verificar status novamente** executa a verificação de novo.
- **Pular / Continuar mesmo assim** abre o aplicativo mesmo que alguma parte ainda não esteja pronta.

Em seguida, o StarkLLM cria seu primeiro espaço de trabalho, chamado “Meus documentos”, para que você possa adicionar uma carta logo de cara. Um pequeno cartão, **Modelo de IA escolhido para este computador**, explica uma única vez qual modelo de IA foi escolhido para o seu computador. Você pode escolher outro mais tarde na Central de modelos.

## O tour guiado {#tour}

O tour mostra os lugares mais importantes em oito passos curtos: conversar no chat, adicionar documentos, espaços de trabalho, o modo de privacidade, prazos e a caixa de entrada, tarefas na web, seu celular, e configurações e temas.

1. Leia o passo e observe a parte da janela para a qual ele aponta.
2. Clique em **Avançar** para seguir ou em **Voltar** para ver o passo anterior de novo.
3. Clique em **Pular** para fechar o tour. Depois disso ele não abre mais sozinho; você pode iniciá-lo de novo na Central de ajuda.
4. Clique em **Não mostrar novamente** se não quiser que o tour abra sozinho.

Você pode ver o tour de novo a qualquer momento: abra a Central de ajuda e clique em **Iniciar o tour novamente**.

## StarkLLM no Mac {#mac}

A partir da versão 2.9.0 existe o StarkLLM para Mac. Esta é a primeira versão para Mac.

- **Você precisa de**: um Mac com chip da Apple (M1 ou mais recente), macOS 15 ou mais recente, 8 GB de memória (16 GB ou mais é melhor), 15 GB de espaço livre e o Ollama, que roda os modelos de IA. Macs com Intel não são compatíveis.
- **Instalar**: abra o arquivo .dmg e arraste o StarkLLM para a pasta Aplicativos.
- **A primeira abertura**: o macOS pode avisar que o StarkLLM é um app baixado da internet e perguntar se você quer abri-lo. Ele acrescenta que a Apple verificou o app em busca de software malicioso e não encontrou nada. Clique em **Abrir**. O macOS pergunta só na primeira vez. O StarkLLM é assinado e verificado pela Apple; você não precisa mudar nenhum ajuste do macOS.
- **As Chaves**: o macOS pode perguntar se o StarkLLM pode usar a chave dele nas Chaves (“StarkLLM Safe Storage”). O StarkLLM abre sem esperar a sua resposta. Até você escolher “Permitir”, ele não consegue abrir nem salvar senhas e chaves, e avisa você disso.
- **Ainda não disponível no Mac**: tarefas na web na janela de navegador do próprio StarkLLM, o terminal, conexões que iniciam um programa, gravar o som do próprio Mac em uma reunião e instalar atualizações sozinho. O StarkLLM avisa você de uma nova versão e oferece abrir a página de download.

## Como obter ajuda {#help}

A Central de ajuda explica cada parte do StarkLLM. Há três formas de abri-la:

- o botão **?** na parte de baixo da barra lateral,
- o botão **?** em uma página ou em uma caixa de diálogo, que abre a ajuda exatamente daquele lugar,
- a tecla `F1`.

A página inicial da Central de ajuda também tem um cartão **O que mais posso fazer?**: além dos seus documentos, o StarkLLM pode fazer tarefas em sites, trabalhar com o seu n8n e responder no seu celular. Cada título abre o artigo de ajuda correspondente. A Central de ajuda faz parte do aplicativo e funciona sem conexão com a internet. Use a caixa de pesquisa dela para encontrar um artigo: digite algumas palavras, por exemplo “prazo” ou “backup”.

Você também pode [perguntar à Lucy](help:support#ask-lucy) algo como “Como faço…?” ou [enviar uma pergunta ao suporte](help:support#support).

## Lucy, a robô ajudante {#lucy}

A Lucy é a pequena robô azul do StarkLLM. Quando o tour guiado termina pela primeira vez, ela cumprimenta você uma vez no **Painel** com uma dica curta: perguntas como “Como faço…?” são respondidas na ajuda, com o botão **?** ou `F1`. Clique em **Entendi** para fechar a mensagem dela; ela não volta. Depois disso, ela só aparece em páginas vazias, por exemplo quando você ainda não tem documentos, com uma dica curta sobre o que fazer ali.

A Lucy nunca cobre botões e nunca aparece em mensagens de erro. Para ocultá-la, clique em **Ocultar a Lucy** no balão de fala dela. Para trazê-la de volta, vá a **Configurações** > **Aparência e idioma** e ative **Mostrar a Lucy, a robô ajudante**.

> **Observação:** O StarkLLM é um assistente de IA. As respostas dele podem conter erros, então confira informações importantes no documento original.

Próximos passos: [Faça sua primeira pergunta](help:chat#ask) ou [adicione um documento](help:documents#add).
