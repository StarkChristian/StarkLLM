---
title: Falar
summary: Fale com o StarkLLM e ouça a resposta. A voz é uma voz de computador e funciona no seu computador.
keywords: falar, voz, microfone, ler em voz alta, resposta em voz alta, voz de computador, interromper, tocar, barra de espaço, enviar quando eu parar de falar, mãos livres, ler o resto
---

Com **Falar** você fala com o StarkLLM e ouve a resposta. Você diz o que quer, o StarkLLM escreve, responde no chat e lê a resposta em voz alta enquanto ela é escrita. A conversa é salva como um chat digitado.

## Ter uma conversa {#start}

1. Abra um chat e clique em **Falar** (o ícone de ondas sonoras abaixo da caixa de mensagem). O painel Falar abre acima da caixa de mensagem.
2. Mantenha pressionado **Segure para falar**, ou a barra de espaço enquanto o botão está selecionado, e fale. O painel informa que está ouvindo. Solte quando terminar; um toque curto demais é ignorado. Pressionar `Enter` no botão, ou clicar nele com um leitor de tela, funciona como um toque: a primeira vez começa e a segunda envia. Enquanto o microfone está aberto, o leitor de tela fica em silêncio, para que o microfone não o ouça.
3. O StarkLLM escreve o que você disse, envia e responde. A resposta aparece no chat e é lida em voz alta.

Você também pode abrir Falar com `Ctrl+Shift+Space`. No Mac, use `Cmd` em vez de `Ctrl`. Se Falar já estiver aberto, a tecla devolve o foco para **Segure para falar**. A tecla aparece em [Pesquisa e atalhos de teclado](help:search#shortcuts) como “Falar com o StarkLLM”.

Antes de enviar, o StarkLLM mostra o que escreveu: “Será enviado em instantes: …” com **Cancelar**. Depois de cerca de um segundo e meio, o texto é enviado. Pressione **Cancelar** ou `Esc` para impedir: nada é enviado e o painel diz “Não enviado.” Se você pressionar o botão para falar de novo, o texto também é descartado. Se uma resposta ainda estiver sendo escrita, também não é enviado nada: pergunte de novo quando ela terminar.

Cada fala pode durar até dois minutos. Com **Mostrar as palavras enquanto falo** você vê suas palavras enquanto fala; quando você para, toda a gravação é escrita mais uma vez, e esse texto é enviado. Depois de 120 segundos a fala termina sozinha, como se você tivesse soltado (ou tocado), e o que você disse é enviado. Se a escrita for mais lenta que a sua fala, o painel diz “A escrita está mais lenta do que a sua fala…”.

## Escolher como funciona {#options}

As opções estão atrás da engrenagem **Configurações da conversa por voz**, na barra de Falar, e também em **Configurações** > **Aparência e idioma** > **Idiomas**:

- **Tocar para começar e parar**: toque uma vez para começar e outra para enviar, em vez de segurar. Ajuda quando você não consegue manter uma tecla pressionada.
- **Enviar quando eu parar de falar**: desativada por padrão, e funciona só junto com **Tocar para começar e parar**. Quando está ativada, o StarkLLM envia sua mensagem assim que percebe que você terminou, sem um segundo toque. O StarkLLM espera cerca de 1,2 segundo de silêncio antes de enviar, então uma respiração curta não encerra sua vez. Deixe desativada se você gosta de fazer pausas enquanto pensa: assim você decide quando enviar. Se você segura o botão, soltá-lo sempre encerra sua vez.
- **Ler as respostas em voz alta**: ativada por padrão. Desative para receber as respostas só como texto.
- **Interromper falando**: permite parar a voz falando. Use fones de ouvido: sem eles, a própria voz pode interromper. Ela só vem ativada por padrão onde o computador consegue evitar que a voz se ouça. Enquanto a voz fala, o StarkLLM mantém o microfone aberto para ouvir que você começa a falar, e o painel mostra “Microfone ligado”. Quando você fala por cima da voz, sua vez termina sozinha depois de cerca de 1,2 segundo de silêncio, porque não há botão para soltar. Só o volume é medido, e os últimos 3 segundos de som ficam na memória para que suas primeiras palavras não se percam quando você interrompe. Eles ficam guardados só enquanto o Falar escuta, nunca são salvos e são descartados depois de cada vez. Nada é escrito até você falar.
- **Sempre confirmar antes de enviar**: desativada por padrão. Quando está ativada, o texto não é enviado depois de um instante. O painel pergunta “Está correto? …” e espera até você pressionar **Enviar**; o foco já está em **Enviar**, então `Enter` envia. **Cancelar** ou `Esc` descarta o texto.
- **Mostrar as palavras enquanto falo**: a mesma configuração de quando você [dita](help:chat#dictation).

## Você sempre sabe que é um computador {#computer-voice}

A voz do StarkLLM é uma voz de computador, e o Falar diz isso:

- Quando uma sessão começa, a voz diz: "Olá, aqui é o StarkLLM. Sou uma voz de IA, não uma pessoa. Funciono no seu computador."
- O painel escreve durante toda a sessão: "Você está falando com um programa de computador (IA), não com uma pessoa. Sua voz fica neste computador." Se um serviço de IA na internet pode produzir as respostas (o que você escolheu nas Configurações, um modelo na nuvem ou um modelo cujo local de execução o StarkLLM não consegue saber), a voz diz ao começar que as respostas vêm de um serviço de IA online. Sempre que suas palavras puderem chegar a um lugar na internet, o painel acrescenta “Suas palavras vão para … e as respostas vêm de lá.” e cita cada um desses lugares: o serviço online, “um serviço de pesquisa na web” quando a **Pesquisa na web** está ligada, “os sites da tarefa na web”, “as ferramentas que você conectou” ou “um serviço de IA que pode estar online” onde o StarkLLM não consegue saber.
- **Voz de computador** aparece sempre que a voz do StarkLLM fala.
- Depois de uma pausa de cerca de dez minutos, ou depois de a janela ter ficado em segundo plano, o StarkLLM diz e escreve "Quem fala ainda é o StarkLLM, um programa de computador." antes de falar de novo.
- Se você perguntar se está falando com uma pessoa, o StarkLLM está configurado para responder com a verdade: é um programa de computador.

Esses avisos não podem ser desativados.

## Parar {#stop}

- Pressione `Esc` para parar o que está acontecendo: ouvir, pensar ou falar. Pressione `Esc` de novo, ou clique no **x**, para fechar o painel.
- Enquanto a voz fala, pressione o botão (**Interromper e falar**) para pará-la e falar na hora. Com **Interromper falando**, também basta falar.
- No modo de toque, **Parar e enviar** encerra sua vez.
- Mudar para outro chat também interrompe o Falar.

## O que fica no seu computador {#privacy}

- Sua voz é escrita neste computador e não é guardada. O modelo de fala e a voz funcionam neste computador.
- As palavras que você disse viram texto no chat, como uma mensagem digitada. Elas vão para onde iria uma mensagem digitada: para o modelo que você escolheu e, se você escolheu um provedor na nuvem nas Configurações, para esse serviço. Um aviso diz qual. Com a **Pesquisa na web** ligada, a pergunta vai para o serviço de pesquisa; com uma tarefa na web ou ferramentas conectadas, ela também pode chegar aos sites e às ferramentas deles. O painel nomeia cada um desses lugares.
- Se o modelo de fala comete muitos erros no seu idioma, o painel avisa antes de você falar pela primeira vez e oferece um modelo melhor: clique em **Baixar**. Ele só é baixado se você concordar, e o painel mostra o andamento. Em [Ditar](help:chat#dictation) você encontra mais detalhes. Se ainda não há voz para o seu idioma, a resposta só é escrita.
- O modelo de fala e a voz só são baixados se você concordar, e cada arquivo é verificado antes de ser usado.

## Como a resposta é lida {#reading}

O StarkLLM lê a mesma resposta que está escrita no chat. Ele não a encurta e não deixa o modelo de IA dizê-la de novo com outras palavras. Assim, a resposta que você ouve tem os mesmos dados que a resposta que você vê.

- Valores, datas, números de referência e números de telefone são lidos exatamente como estão escritos na resposta.
- Um número de conta (IBAN) é lido em grupos de quatro, para você poder anotá-lo.
- Uma tabela é lida linha por linha: primeiro a primeira coluna, depois cada valor com o nome da sua coluna.
- As listas são lidas como frases, sem os sinais de formatação.
- Links e código de programa não são lidos. Eles ficam no chat.

Uma resposta longa é lida até um bom ponto de parada. Então o StarkLLM pergunta **Quer que eu leia o resto?**, e o painel mostra **Ler o resto**. Pressione para ouvir o resto da resposta. Para perguntar outra coisa, segure o botão. A resposta inteira está sempre escrita no chat.

O StarkLLM usa a própria voz para o idioma da resposta quando essa voz está neste computador; caso contrário, usa a voz do computador. Se não houver voz para esse idioma, a resposta fica escrita e o painel avisa. Você pode adicionar vozes em **Configurações** > **Aparência e idioma** > **Idiomas**.

## Quando algo não funciona {#problems}

- O painel diz que o StarkLLM não tem permissão para usar o microfone: permita o microfone para o StarkLLM nas configurações do Windows (Privacidade > Microfone) ou nos Ajustes do Sistema do Mac (Privacidade e Segurança > Microfone).
- Nenhum microfone foi encontrado: conecte um microfone e tente de novo.
- Nada foi ouvido: fale um pouco mais perto do microfone.
- Não foi possível iniciar o microfone: talvez outro programa o esteja usando. Feche esse programa e tente de novo. Se você soltar o botão cedo demais, o painel avisa: mantenha o botão pressionado enquanto fala.
- O modelo de fala ainda não está neste computador: ele é baixado uma vez, na primeira vez que você fala enquanto o StarkLLM pode ficar on-line.
- Uma resposta ainda está sendo escrita: espere até ela terminar e pergunte de novo.
- Nenhuma resposta chegou: tente de novo.
