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

## Modelos na nuvem {#cloud}

Ao lado do nome de alguns modelos você vê a marca **Nuvem**. Passe o ponteiro sobre ela para ler: “Funciona nos servidores do Ollama, não neste PC”. Um modelo assim não responde no seu PC: o que você pergunta, junto com o texto que o acompanha, é enviado aos servidores da Ollama. Um modelo sem a marca roda neste PC. A marca aparece na Central de modelos, nas configurações, na barra lateral e no status do sistema. Veja também [os três modos de privacidade](help:privacy#levels).

## Modelos sem censura {#uncensored}

No fim da Central de modelos há uma entrada fechada, **Modelos sem censura**: “Modelos sem recusas. As observações e os modelos ficam em uma página própria.” Nada se abre sozinho. Clique nela para abrir a página **Sem censura** (“Sem filtro. Sob sua responsabilidade.”). Ela traz estas observações:

- **O que são**: São modelos cujas recusas foram removidas por outras pessoas. Eles respondem a quase tudo, inclusive coisas erradas, prejudiciais ou ilegais.
- **Quem os fez**: Não foi o StarkLLM. O StarkLLM é apenas o programa em que eles rodam. O autor é indicado em cada cartão. Nem nós nem o autor original verificamos estes modelos.
- **A lei**: Estes modelos são publicados abertamente, por exemplo no Ollama e no Hugging Face, sob uma licença aberta. Isso não torna qualquer uso legal. A lei do seu país decide o que você pode fazer com as respostas.
- **Sua responsabilidade**: Você decide o que pergunta e o que faz com as respostas.
- **Somente para adultos**: Estes modelos são para adultos. Não são para casas onde crianças usam este PC.
- **O que continua ativo**: As perguntas do próprio StarkLLM antes de enviar, pagar e excluir continuam ativadas. O modelo roda no seu PC.

Abaixo das observações, **Os modelos** lista os modelos que cabem neste PC, cada um com seu fabricante e o nosso teste. Em um PC sem placa de vídeo ou com menos de 8 GB de memória de vídeo, a página diz: “Aqui não há um modelo assim para PCs sem placa de vídeo ou com menos de 8 GB de memória de vídeo: o modelo pequeno que testamos deu respostas que podem colocar vidas em risco.”

O StarkLLM nunca escolhe nem recomenda um modelo assim por conta própria. Um modelo desse tipo leva a marca **sem censura**. Para instalar um, clique em **Instalar modelo**. O StarkLLM então pergunta mais uma vez (“Instalar um modelo sem censura?”), mostra o aviso “Não use para perguntas sobre saúde, medicina ou direção: em nosso teste, um modelo assim deu conselhos perigosos.” e só instala o modelo depois que você marcar “Sou maior de idade, li isto e sou responsável pelo que faço com isso.” Depois, você mesmo escolhe o modelo.

## Configurações do modelo {#settings}

Abra **Configurações** > **Respostas e modelo de IA**.

Escolha o modelo em **Modelo de IA**; a lista mostra o quanto cada modelo é adequado para este computador.

O interruptor **Escolher o modelo pelo idioma da minha mensagem** vem ativado por padrão. Assim, o StarkLLM responde com o modelo de IA deste computador que escreve melhor o idioma da sua mensagem. Ele só escolhe entre modelos que já estão aqui, não baixa nada, e um modelo que você mesmo escolheu é mantido. Quando o seu modelo comete muitos erros no idioma do chat, uma linha discreta acima do chat avisa isso e indica um modelo melhor.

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
