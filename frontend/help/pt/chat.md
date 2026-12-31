---
title: Chat
summary: Faça perguntas sobre suas cartas e documentos, use as opções da caixa de mensagem e faça perguntas à parte.
keywords: chat, perguntar, pergunta, resposta, mensagem, enviar, voz, microfone, imagem, fontes, exportar, resumir, comparar modelos, pesquisa na web, pergunta à parte, lembrar
---

Pergunte ao StarkLLM sobre seus documentos com suas próprias palavras. Cada chat pertence a um espaço de trabalho e usa os documentos dele.

## Fazer uma pergunta {#ask}

1. Clique em **Chat** na barra lateral. Um chat novo mostra sugestões como **O que esta carta quer de mim?**. Clique em uma ou digite sua própria pergunta.
2. Digite na caixa **Envie uma mensagem ao StarkLLM ou solte um arquivo aqui...** e pressione `Enter` para enviar. `Shift+Enter` ou `Ctrl+Enter` começa uma nova linha.
3. Para falar em vez de digitar, clique no microfone (**Gravar mensagem de voz**), fale e depois clique em **Parar**. Suas palavras são escritas na caixa, neste computador.
4. Enquanto uma resposta está sendo escrita, clique em **Parar geração** para interrompê-la.

Se uma resposta demorar demais neste computador, ela não se perde: o que já foi escrito fica, e o StarkLLM diz no seu idioma que o computador foi lento demais. Faça então uma pergunta mais curta ou mais simples, ou clique em **Abrir a Central de modelos do StarkLLM** e escolha um modelo mais rápido.

Abaixo de uma resposta, **Documentos** ou **Base de conhecimento** indica os arquivos que ela usou. Clique ali para ver os trechos e abrir a página. Use os botões abaixo de uma mensagem para **Copiar para a área de transferência**, **Editar mensagem**, **Gerar resposta novamente**, **Lembrar isto**, **Reproduzir áudio** ou **Salvar esta resposta como Word ou PDF**.

**Reproduzir áudio** lê a resposta no idioma em que ela foi escrita. Se este computador não tiver uma voz para esse idioma, o StarkLLM avisa abaixo da resposta e, se houver uma, oferece-a com o tamanho. Todas as vozes ficam em **Configurações** > **Aparência e idioma** > **Idiomas**; ali também é possível removê-las.

Datas e dias da semana em uma resposta são verificados: se o modelo de IA indicar uma data de prazo ou um dia da semana errado, o StarkLLM acrescenta uma linha com o correto. Quando você pergunta se deve pagar uma carta ou uma mensagem de texto colada que mostra sinais de golpe, a resposta começa com o alerta, e o número da conta e o beneficiário que constam nela não são repetidos. Quando você pergunta sobre um documento com sinais de golpe, por exemplo se deve digitar os dados do seu cartão na página dele, a resposta não aconselha você a fazer o que o documento pede: o StarkLLM coloca um alerta no lugar desse conselho.

Há um contrato entre seus documentos? Então você pode perguntar “Até quando posso rescindir?”. Se o contrato exigir aviso prévio com certa antecedência do término, o StarkLLM conta para trás a partir da data de término do contrato, não a partir de hoje. Se o contrato não trouxer uma data de término clara, o StarkLLM não calcula um dia: confira o contrato você mesmo.

Se uma resposta escrever um dia no calendário persa e no gregoriano, os dois são o mesmo dia. Quando o dia gregoriano vem dos seus documentos, da sua mensagem ou de uma data que o StarkLLM calculou para esta pergunta, ao lado fica o dia persa que corresponde a ele; a data gregoriana continua como está. Quando o dia persa vem das suas mensagens ou documentos e o dia gregoriano ao lado é outro, o StarkLLM omite a data gregoriana.

O StarkLLM calcula as datas ele mesmo e não deixa isso para o modelo de IA: os dias entre duas datas, os dias que faltam até uma data, um prazo como “em até 14 dias após o recebimento”, os dias úteis e as datas do calendário persa. Ele não conhece os feriados, por isso eles contam como dias úteis. Confira uma data importante na carta.

Acima da conversa ficam **Perguntas à parte**, **Resumir este chat** e **Exportar chat**. Aponte para um desses botões, ou chegue até ele com `Tab`, para ler o que ele faz. Para renomear, fixar, mover ou excluir um chat, aponte para ele na barra lateral.

Os botões da caixa de mensagem também se explicam: aponte para um deles, chegue até ele com `Tab` ou, em uma tela sensível ao toque, mantenha o dedo sobre ele, e um texto curto diz o que ele faz.

Abaixo da caixa de mensagem, uma linha sempre lembra que as respostas vêm de uma IA e podem conter erros.

A partir de três perguntas, pequenos pontos aparecem ao lado da conversa, um para cada pergunta. Aponte para um ponto para ver a pergunta e o início da resposta, e clique nele para ir até lá. O botão acima dos pontos, **Perguntas neste chat**, abre uma lista de todas as perguntas com pesquisa. Em uma janela estreita, só esse botão é mostrado.

## Ditar {#dictation}

Na primeira vez, o StarkLLM baixa um modelo de fala uma única vez (cerca de 150 MB) e mostra o progresso. Depois disso, suas palavras ficam neste computador e não é preciso internet. O modelo começa a trabalhar enquanto você ainda está falando.

- Antes do seu primeiro ditado, o StarkLLM pergunta uma vez quais idiomas você fala. Os idiomas do aplicativo, deste computador com seus teclados e dos seus chats recentes já vêm marcados; basta um clique. É possível mudar isso em **Configurações** > **Aparência e idioma** > **Idiomas**, em **Idiomas que falo**. Com vários idiomas, botões após cada ditado oferecem a mesma gravação nos outros.
- Os nomes do seu espaço de trabalho aberto e dos documentos dele ajudam a escrever nomes corretamente. Eles ficam neste computador.
- Em um computador rápido o bastante, o StarkLLM pode oferecer um modelo de fala maior, que comete menos erros. Ele só é baixado se você disser sim; o tamanho é mostrado. Também é possível escolher o modelo nas mesmas configurações.
- Persa, árabe e híndi: o modelo de fala padrão comete muitos erros nesses idiomas. O StarkLLM avisa isso antes do seu primeiro ditado e oferece um melhor. Em um computador potente, é o modelo grande: ele comete menos erros, mas a transcrição demora mais. Com o modelo médio, o persa ainda tem muitos erros.

## Encontrar algo em um chat {#find}

Pressione `Ctrl+F` e digite uma palavra em **Localizar neste chat**. A pesquisa abrange suas perguntas e as respostas; as setas levam ao **Próximo resultado** e ao **Resultado anterior**, e `Esc` fecha a pesquisa.

Quando você tiver rolado para cima, **Ir para a mais recente** leva você de volta ao final.

Não é preciso esperar por uma resposta longa: no aplicativo para desktop, um breve aviso do computador informa quando uma resposta que levou mais de 10 segundos está pronta e o StarkLLM não está em primeiro plano. Ele não mostra nem a sua pergunta nem a resposta. É possível desativá-lo com **Avisar quando uma resposta estiver pronta** em **Configurações** > **Respostas e modelo de IA**.

## Opções para sua pergunta {#options}

O botão **+** na caixa de mensagem oferece **Adicionar um arquivo**, **Adicionar uma imagem** e **Adicionar um modelo de prompt**. Também é possível soltar arquivos na janela ou colar uma captura de tela na caixa. Uma imagem vai para um modelo de visão neste computador.

Dois pequenos interruptores na caixa de mensagem escolhem de onde vem a resposta:

- **Base de conhecimento**: pesquisa também nas pastas da sua base de conhecimento. Quando está ativado, uma pequena engrenagem ao lado mostra quais pastas são pesquisadas e permite escolhê-las. Veja [Espaços de trabalho](help:workspaces#folders).
- **Pesquisa na web**: sua pergunta é enviada ao DuckDuckGo (ou, se ele não responder, ao Startpage, ao Mojeek ou à Wikipédia). A pesquisa na web e as tarefas na web ficam desativadas enquanto o modo de privacidade estiver em **Offline** ou **Confidencial**. Veja [Modo de privacidade](help:privacy#levels). Usuários experientes podem usar [sua própria chave de um serviço de pesquisa](help:models#web-search-key).

Em **Modos**, o menu **+** também oferece formas de trabalhar. Um modo ativado aparece como uma etiqueta colorida na caixa de mensagem; o **x** dela o desativa:

- **Tarefa na web** e **Terminal**: no aplicativo para desktop no Windows, o StarkLLM trabalha em sites no próprio navegador ou em uma pasta de projeto que você escolher. Ele pergunta antes de reservar ou enviar qualquer coisa, e antes de cada comando ou alteração de arquivo. Pagar, comprar, fazer transferências e entrar na conta são sempre passos seus. O **Terminal** só aparece no menu depois que você ativa **Mostrar o terminal no menu +** em **Configurações** > **Privacidade e permissões**. Veja [Tarefas na web](help:web-tasks#start).
- **Comparar modelos**: faça a mesma pergunta a um segundo modelo neste computador. Depois você escolhe **Manter a primeira resposta** ou **Manter a segunda resposta**.

Se um provedor de nuvem estiver escolhido nas Configurações, um aviso informa qual serviço recebe sua pergunta.

## Abrir ou ler uma página da web {#open-page}

Escreva, por exemplo, “Abra starkllm.com” ou “O que diz starkllm.com?”, também por voz (“stark l l m ponto com”).

1. O chat mostra o endereço e o botão **Abrir starkllm.com**. Para uma pergunta sobre a página, há também **Ler starkllm.com e responder**.
2. Nada é aberto, lido ou enviado antes do seu clique. No Windows, a página abre na janela de navegador do próprio StarkLLM; no Mac, no seu navegador habitual.
3. Quando a página está aberta na janela do próprio StarkLLM, **Usar esta página para a resposta** responde à sua pergunta com base no que a janela mostra.

Se uma pesquisa na web não trouxer nada, **Pesquisar no navegador** abre a pesquisa com a sua pergunta. Se o serviço de pesquisa perguntar se você é humano, responda ali.

O StarkLLM não oferece um endereço que esteja em uma carta que pareça golpe. Nos modos **Offline** e **Confidencial**, nenhuma página é aberta.

## Perguntas à parte {#side-question}

Uma pergunta à parte permite perguntar sobre um trecho sem alterar o chat.

1. Selecione um texto em uma resposta ou em um documento aberto.
2. Clique em **Perguntar sobre isto**, que aparece abaixo da seleção. Também é possível clicar no botão **Perguntas à parte** acima do chat.
3. Digite uma pergunta curta e pressione `Enter`.

Ela é respondida neste computador a partir do texto selecionado e do chat na tela; seus documentos não são pesquisados de novo. As perguntas à parte ficam guardadas com o chat, e o StarkLLM fica sabendo delas na sua próxima mensagem. Pressione `Esc` para fechar o painel.

## Chat temporário {#temporary}

Para uma pergunta que nada deve guardar, por exemplo sobre dívidas ou saúde, use um chat temporário.

1. Abra um chat novo ainda vazio. A página inicial vazia de um espaço de trabalho também serve: ela cria um chat temporário novo.
2. Ative **Chat temporário**. A dica dele diz: “Ativar para um chat que não é salvo e desaparece ao ser fechado.”
3. Faça suas perguntas. Uma nota acima do chat diz: “Chat temporário: não é salvo nem lembrado. Desaparece ao ser fechado.”

Escolha antes da primeira pergunta: depois que você perguntou, o chat continua sendo o que é. Um chat temporário não aparece na lista de chats, na busca, no painel nem em **Consultar chats anteriores**. Ele não lê nem escreve a memória, e **Lembrar isto** não é oferecido.

Quando você o fecha (abrir outro chat, tocar em **+**, trocar de espaço de trabalho, ou fechar ou recarregar a janela), o chat, suas mensagens e suas perguntas à parte são removidos para sempre, e também o texto que você digitou e não enviou. Ele não vai para a **Lixeira**. Se a janela foi fechada à força, o chat é removido na próxima vez que o StarkLLM iniciar.

Enquanto o chat está aberto, suas mensagens ficam neste computador só para que o StarkLLM possa responder; os backups nunca contêm um chat temporário. Uma tarefa web iniciada de um chat temporário não deixa nenhuma página no histórico da janela do navegador, e fechar o chat encerra a tarefa.

## Voltar atrás em um chat {#rewind}

Sob cada pergunta e cada resposta inteira há um menu, “Voltar ou começar um novo chat a partir daqui”, com duas opções.

- **Voltar até aqui**: as mensagens seguintes saem do chat. Numa pergunta, a pergunta também sai e o texto dela volta para a caixa de mensagem, para você poder alterá-lo. Nada se perde: as mensagens removidas vão, como um chat à parte, para a **Lixeira**.
- **Novo chat a partir daqui**: um chat novo no mesmo espaço de trabalho e pasta, com cópias das mensagens até aqui, com suas fontes, e das perguntas à parte e das mensagens fixadas entre elas. O título dele é “… (cópia)”. O chat antigo fica como está.

Depois de voltar atrás, o chat mostra a nota “Algumas mensagens foram removidas aqui. Elas estão na Lixeira.” com o botão **Trazer de volta**. Quando você já perguntou algo novo, a nota diz “O chat continuou desde então. As mensagens removidas estão na Lixeira.” Aí você pode restaurá-las da **Lixeira** como um chat à parte ou apagá-las para sempre.

O que pertencia às mensagens removidas (perguntas à parte, mensagens fixadas, sugestões para a memória) vai com elas e volta com elas. **Consultar chats anteriores** nunca encontra a parte removida.

## Senhas e números de cartão {#secrets}

Antes de uma mensagem ser enviada, o StarkLLM olha o que você digitou. Se parecer uma senha, um PIN, um código ou um número de cartão, uma janela diz “Isto parece uma senha, um PIN ou um código”. O StarkLLM não precisa disso no chat: o que você envia aqui vai para o modelo de IA e é salvo com o chat. Se um site pedir isso, digite somente na janela do site. Clique em **Alterar a mensagem** para voltar à caixa, ou em **Enviar mesmo assim** para enviá-la.

Um número de conta bancária (IBAN) não impede o envio de uma mensagem, porque as pessoas perguntam sobre o número impresso em uma fatura, mas o StarkLLM nunca o guarda na memória. A verificação não consegue encontrar todos os segredos, então confira sua mensagem antes de enviá-la.

Abaixo da caixa de mensagem, uma linha diz: “Você está falando com uma IA, não com uma pessoa. As respostas podem conter erros.”

> **Observação:** As respostas são geradas por IA e podem conter erros. Confira detalhes importantes no documento original.
