---
title: Falar
summary: Pergunte com a sua voz e ouça a resposta, com cada valor, data e número de conta lidos como estão escritos.
keywords: falar, voz, microfone, ouvir, escutar, ler em voz alta, conversa, fones de ouvido, mãos livres, ler o resto
---

No modo Falar você pergunta com a sua voz e o StarkLLM lê a resposta para você. É a mesma resposta que você receberia digitando, e ela é salva no chat como uma pergunta digitada.

## Começar a falar {#start}

1. Abra um chat e pressione **Falar** na caixa de mensagem, ou pressione `Ctrl+Shift+Espaço` (no Mac `Cmd+Shift+Espaço`) em qualquer lugar da janela.
2. Segure **Segure para falar** (ou a barra de espaço) e diga a sua pergunta. O botão mostra então **Solte para enviar**.
3. Solte. As suas palavras são escritas neste computador e mostradas por um momento antes de serem enviadas. Pressione **Cancelar** ou `Esc` se não forem o que você quis dizer.
4. O StarkLLM responde no chat e lê a resposta para você.

Para a próxima pergunta, segure o botão de novo. Se você o segurar enquanto a resposta é lida, a voz para: o botão mostra então **Interromper e falar**. `Esc` interrompe o que está acontecendo. Quando nada está acontecendo, `Esc` ou **Fechar** encerra o modo Falar.

## Opções do painel {#options}

- **Tocar para começar e parar**: pressione uma vez para começar e mais uma vez para enviar, em vez de segurar o botão.
- **Enviar quando eu parar de falar**: só com **Tocar para começar e parar**. A sua pergunta é enviada quando você faz uma pausa.
- **Sempre confirmar antes de enviar**: as suas palavras esperam no painel até você pressionar **Enviar**.
- **Ler as respostas em voz alta**: desative para receber as respostas só como texto.
- **Interromper falando**: falar enquanto a resposta é lida faz a voz parar. Use fones de ouvido para isso. Sem eles, o microfone pode ouvir a própria voz e parar a resposta.
- **Mostrar as palavras enquanto falo**: as suas palavras aparecem no painel enquanto você ainda está falando.

## Como a resposta é lida {#reading}

O StarkLLM lê a mesma resposta que está escrita no chat. Ele não a encurta e não deixa o modelo de IA dizê-la de novo com outras palavras. Assim, a resposta que você ouve tem os mesmos dados que a resposta que você vê.

- Valores, datas, números de referência e números de telefone são lidos exatamente como estão escritos na resposta.
- Um número de conta (IBAN) é lido em grupos de quatro, para você poder anotá-lo.
- Uma tabela é lida linha por linha: primeiro a primeira coluna, depois cada valor com o nome da sua coluna.
- As listas são lidas como frases, sem os sinais de formatação.
- Links e código de programa não são lidos. Eles ficam no chat.

Uma resposta longa é lida até um bom ponto de parada. Então o StarkLLM pergunta **Quer que eu leia o resto?**, e o painel mostra **Ler o resto**. Pressione para ouvir o resto da resposta. Para perguntar outra coisa, segure o botão. A resposta inteira está sempre escrita no chat.

O StarkLLM usa a própria voz para o idioma da resposta quando essa voz está neste computador; caso contrário, usa a voz do computador. Se não houver voz para esse idioma, a resposta fica escrita e o painel avisa. Você pode adicionar vozes em **Configurações** > **Aparência e idioma** > **Idiomas**.

## A sua voz e o aviso de IA {#privacy}

A sua voz é escrita neste computador e não é guardada. A conversa é salva como um chat digitado. Quando você começa a falar, o StarkLLM diz que você está falando com uma IA e não com uma pessoa. Quando as suas palavras podem sair deste computador, por exemplo para um serviço de IA on-line, um serviço de busca na web ou ferramentas que você conectou, o painel avisa.

## Quando algo não funciona {#problems}

- O painel diz que o StarkLLM não tem permissão para usar o microfone: permita o microfone para o StarkLLM nas configurações do Windows (Privacidade > Microfone) ou nos Ajustes do Sistema do Mac (Privacidade e Segurança > Microfone).
- Nenhum microfone foi encontrado: conecte um microfone e tente de novo.
- Nada foi ouvido: fale um pouco mais perto do microfone.
- O modelo de fala ainda não está neste computador: ele é baixado uma vez, na primeira vez que você fala enquanto o StarkLLM pode ficar on-line.
- Uma resposta ainda está sendo escrita: espere até ela terminar e pergunte de novo.
- Nenhuma resposta chegou: tente de novo.
