---
title: Modelos de IA
summary: Escolha, baixe e remova modelos de IA na Central de modelos, veja quais funcionam bem neste computador e ajuste como as respostas são geradas.
keywords: modelo, modelos, modelo de IA, central de modelos, baixar modelo, instalar, excluir modelo, trocar modelo, ollama, nuvem, chave de API, temperatura, placa de vídeo, GPU, memória, recomendado
---

O StarkLLM responde com um modelo de IA que roda neste computador. Na primeira inicialização, o aplicativo para desktop escolhe um modelo adequado ao seu hardware, e o painel explica essa escolha uma vez. Você pode trocar de modelo a qualquer momento.

## A Central de modelos {#hub}

Abra a Central de modelos com o botão **Modelo de IA** perto da parte de baixo da barra lateral (ele mostra o modelo em uso), ou pressione `Ctrl+K` e escolha **Central de modelos e seletor**.

No topo, a central mostra **Este computador** (memória, placa de vídeo, espaço livre em disco) e qual modelo o StarkLLM recomenda para ele, e por quê. Ela também pode indicar um modelo **Para perguntas sobre imagens**.

Em um computador com pouca memória, o modelo recomendado depende também do seu idioma, porque alguns modelos pequenos escrevem certos idiomas melhor do que outros.

A central tem duas abas:

- **Modelos recomendados**: modelos que você pode baixar. Filtre-os por categoria (por exemplo **Programação**, **Imagens** ou **Compacto**). Cada cartão mostra o tamanho do download e se o modelo cabe neste computador: **Cabe bem**, **No limite (mais lento)** ou **Não cabe**, com o motivo em uma linha. Os melhores levam a indicação **Recomendado para este computador**.
- **Modelos locais instalados**: os modelos que já estão neste computador. O que está em uso aparece marcado como **Ativo**.

Para baixar um modelo, escolha **Instalar modelo** no cartão dele. Uma barra mostra o progresso e, depois de alguns segundos, o tempo restante. Você também pode digitar o nome de qualquer modelo do Ollama na caixa do topo e escolher **Baixar modelo**.

Para trocar, escolha **Selecionar como ativo** (primeira aba) ou **Usar este modelo** (segunda aba). Para liberar espaço em disco, escolha **Excluir** em um modelo instalado e confirme.

No aplicativo para desktop, os modelos instalados também mostram o quanto são adequados para tarefas na web.

> **Observação:** Para baixar, o modo de privacidade precisa estar em **Conectado**. Os modelos que já estão neste computador funcionam em todos os modos. Somente o administrador deste StarkLLM pode instalar ou excluir modelos; as outras contas escolhem entre os modelos instalados.

## Configurações do modelo {#settings}

Abra **Configurações** > **Respostas e modelo de IA**.

Escolha o modelo em **Modelo de IA**; a lista mostra o quanto cada modelo é adequado para este computador.

Todo o resto fica na parte **Para especialistas**, que começa fechada. Em **Provedor de IA**, escolha:

- **Neste computador**: o modelo roda neste computador.
- **Online ou outra**: um serviço online ou outro programa que fala a mesma linguagem. Informe o **Endereço**, a **Chave** e o **Modelo**, ou comece por uma das **Predefinições rápidas**. Se o endereço não estiver neste computador, o StarkLLM avisa que suas perguntas e os trechos de documentos encontrados para elas são enviados a esse serviço, e o chat mostra isso enquanto ele estiver ativo. Os serviços online não funcionam enquanto o [modo de privacidade](help:privacy#levels) estiver em Offline ou Confidencial. O aplicativo para desktop guarda a chave no repositório de chaves protegido deste computador e nunca mais a mostra; ela não faz parte de um backup. Nada muda antes de você escolher **Salvar e usar esta IA**.

Abaixo disso, você pode ajustar as respostas:

- **Criatividade**: valores mais altos deixam as respostas mais criativas; valores mais baixos, mais previsíveis.
- **Variedade de palavras**: controla o quanto a escolha de palavras é variada.
- **Resposta mais longa**: a resposta mais longa permitida. Deixe vazio para usar o limite do próprio modelo.

Uma alteração nesses valores é salva na hora. **Redefinir** volta aos valores padrão.

## Pesquisa na web com sua própria chave {#web-search-key}

Para usuários experientes, também na parte **Para especialistas** e somente no aplicativo para desktop. Você pode deixar um serviço de pesquisa oficial responder às suas [pesquisas na web](help:chat#options): **Brave Search** ou **Mojeek**. Você precisa de uma chave desse serviço; o link para a página dele está nas configurações.

- Quando **Pesquisa na web** está ativada, o StarkLLM consulta esse serviço primeiro. Se a chave estiver errada ou esgotada, ou se o serviço não responder, o chat avisa e o StarkLLM pesquisa na web sem a sua chave, como antes.
- O serviço recebe a sua pergunta e a sua chave, mas nenhum documento e nada mais do chat. Ele pode cobrar por isso. O StarkLLM não ganha nada com isso.
- As páginas encontradas aparecem abaixo da resposta. Os serviços não permitem guardá-las: quando você abrir o chat de novo mais tarde, só a resposta estará lá. Uma exportação do chat também não as contém.
- A chave fica guardada no repositório de chaves protegido deste computador. Ela nunca mais é mostrada e não faz parte de um backup. **Remover chave** a exclui.
- **Testar a chave** faz uma pesquisa pela palavra “test”. Nada é enviado enquanto o [modo de privacidade](help:privacy#levels) estiver em Offline ou Confidencial.
