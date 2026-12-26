---
title: Teclado, leitor de tela e cores
summary: Use o StarkLLM só com o teclado, com um leitor de tela e em alto contraste: o que o aplicativo faz por você.
keywords: acessibilidade, teclado, leitor de tela, NVDA, Narrador, VoiceOver, tab, foco, alto contraste, contraste, tamanho do texto
---

O StarkLLM pode ser usado sem mouse e com um leitor de tela. Esta página diz o que esperar. As teclas estão em [Pesquisa e atalhos de teclado](help:search#shortcuts). Nem todos os leitores de tela e nem todas as configurações foram testados: se algo for difícil para você, conte para nós ([Enviar uma pergunta ou uma sugestão](help:support#support)).

## Só com o teclado {#keyboard}

- `Tab` e `Shift+Tab` percorrem os botões e os campos. O que tem o foco fica contornado.
- Uma janela fica na frente enquanto está aberta: `Tab` não sai dela. `Esc` fecha só a janela de cima, e o foco volta ao botão que você usou.
- Enquanto uma reunião é gravada, `Esc` não faz nada: a gravação continua, e o gravador e a janela Documentos embaixo dele continuam abertos. Pause ou pare com os botões do gravador.
- Em **Pesquisar tudo** (`Ctrl+K`), `Enter` em um resultado alcançado com `Tab` abre esse resultado.
- Depois de renomear, mover, marcar como concluído ou jogar fora um chat ou uma carta, o foco vai para essa linha ou para a vizinha, para você continuar dali.
- Quando uma tarefa na web faz uma pergunta a você, a pergunta recebe o foco (não um dos botões dela, para que um `Enter` destinado à caixa de mensagem não a responda por engano). Depois da sua resposta, o foco segue para a caixa de mensagem. `Esc` cancela a edição de uma mensagem enviada.
- Em uma janela estreita, o menu lateral abre pelo botão de menu; quando você escolhe uma página ou um chat, o foco volta a esse botão.
- Para falar pelo teclado, pressione `Ctrl+Shift+Space` para abrir **Falar** (veja [Falar](help:talk#start)); segure a barra de espaço em **Segure para falar**, pressione `Enter` uma vez para começar e outra para enviar, ou ative **Tocar para começar e parar**. `Esc` para, e um segundo `Esc` fecha o painel. Com **Sempre confirmar antes de enviar**, o foco vai para **Enviar**: `Enter` envia, `Esc` cancela.

## Com um leitor de tela {#screen-reader}

- Uma resposta nova é lida uma vez, quando está pronta, e não palavra por palavra enquanto é escrita. Um início lento (o modelo é carregado, mensagens antigas são resumidas) é anunciado uma vez.
- Uma resposta leva o seu próprio idioma e a sua direção: uma resposta em persa em uma janela em português é lida em persa. Os nomes nas listas de idiomas são lidos no próprio idioma.
- Enquanto você grava a sua voz, o leitor de tela é avisado uma vez de que o StarkLLM está ouvindo; o relógio que conta os segundos só é mostrado, não é lido.
- Os botões nas listas de chats, cartas e prazos são descritos pelo título da linha, de modo que você ouve a qual linha um botão pertence.
- Todo campo tem um rótulo, inclusive o da senha quando você adiciona uma conta de e-mail. Em **Pergunte à Lucy**, a caixa da resposta fica em silêncio enquanto a resposta é escrita, e a resposta pronta é lida uma vez.

## Cores, contraste e tamanho {#contrast}

- Os campos de texto, as listas e as caixas de pesquisa têm uma borda que se destaca da página em todos os temas, e as palavras de aviso em âmbar são escuras o bastante para serem lidas em qualquer superfície.
- Em uma janela estreita, os painéis se ajustam à largura. Uma tabela larga em uma resposta rola dentro da própria caixa, não a página.
- O tamanho do texto e o tema são explicados em [Temas e tamanho do texto](help:appearance#themes). Uma linha em persa ou árabe mantém a sua ordem, também com datas.
- No alto contraste do Windows, os interruptores mantêm as próprias cores, de modo que o botão e o estado “ligado” continuam visíveis.
