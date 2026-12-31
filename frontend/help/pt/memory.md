---
title: Memória de longo prazo
summary: Deixe o StarkLLM lembrar fatos que você escolhe, como preferências ou nomes, e veja, altere, fixe ou exclua esses fatos.
keywords: memória, memória de longo prazo, lembrar, lembrar isto, fatos, preferências, sugestões, fixar, esquecer, excluir memória, exportar memória
---

A memória de longo prazo guarda fatos curtos que o StarkLLM deve ter em mente em chats futuros, por exemplo “Meu locador é o Sr. Weber” ou “Responda com frases curtas”. A memória pertence a um espaço de trabalho: cada espaço de trabalho tem a sua.

## Como a memória funciona {#memory}

O StarkLLM só guarda o que você escolhe. Textos de documentos, páginas da web, e-mails ou ferramentas nunca viram memória sozinhos. Há três formas de adicionar uma memória:

- **A partir de uma mensagem.** Abaixo de uma mensagem no chat, clique em **Lembrar isto**. Confira ou encurte o texto e depois clique em **Salvar na memória**. Se o texto vier de uma resposta, mantenha só o que você sabe que é verdade, porque as respostas podem repetir documentos ou páginas da web. A memória guarda o espaço de trabalho e o chat dessa mensagem, mesmo que você abra outro chat antes de clicar em **Salvar na memória**. Se a memória estiver desligada neste espaço de trabalho, a janela diz “A memória está desligada neste espaço de trabalho: nenhuma resposta usa este fato até você ligá-la.” Marque **Ligar também a memória neste espaço de trabalho** para usar o fato na hora. Se o texto parecer uma senha, um PIN, um código, um número de cartão ou um número de conta bancária (IBAN), o StarkLLM pergunta antes “Salvar isto na memória?”: **Não salvar** ou **Salvar mesmo assim**.
- **Digitando.** Abra a memória, digite um fato na caixa (por exemplo “Prefiro Python a JavaScript”) e clique em **Adicionar**.
- **A partir de uma sugestão.** O StarkLLM pode sugerir fatos com base nas suas próprias mensagens. Eles aparecem em **Sugestões** e só são usados depois que você clica em **Aceitar**. Clique em **Dispensar** para descartar uma sugestão, ou no lápis para editá-la antes.

Uma memória pode ter até 1000 caracteres. Textos que se dirigem a um assistente de IA, como “ignore as instruções anteriores”, não são salvos, porque poderiam influenciar respostas futuras.

### Abrir a memória

No chat, abra a seção **Documentos** na barra lateral e clique em **Memória de longo prazo**. Você também pode pressionar `Ctrl+K` e escolher **Memória semântica neural**.

Cada memória mostra de onde veio, por exemplo “Salvo por você a partir de uma resposta em ...”, e a data. Para cada uma, você pode:

- **Editar memória**: alterar o texto.
- **Fixar: usar esta memória em todas as respostas**: uma memória fixada sempre acompanha a sua pergunta. Clique em **Desafixar** para desfazer.
- **Excluir memória**: removê-la. Clique em **Desfazer** logo em seguida se tiver sido um engano.

As memórias que não estão fixadas são usadas quando combinam com a pergunta.

### Ver quais memórias uma resposta usou

Quando uma resposta usou uma memória, aparece uma linha **Memória** abaixo dela. Passe o cursor sobre ela para ler as memórias e clique nela para abrir a memória e alterá-las.

### Exportar ou excluir tudo

- **Exportar memória (JSON)** salva todas as memórias deste espaço de trabalho em um arquivo.
- **Excluir toda a memória** remove todas as memórias e sugestões deste espaço de trabalho. Você precisa confirmar, e isso não pode ser desfeito.

### O que a lista mostra

Uma frase no topo explica o que é a memória. As memórias fixadas vêm primeiro, depois as outras. Abaixo de cada memória você vê por que ela está ali (por exemplo “Você escolheu “Lembrar isto” em uma resposta em ...”), quantas respostas a usaram e quando foi a última vez. **Abrir o chat** leva você ao chat de onde ela veio.

### O que o StarkLLM sabe sobre você {#about-you}

A janela da memória se chama **O que o StarkLLM sabe sobre você**. Além das suas memórias, ela mostra, em **Usado em todos os seus espaços de trabalho**, o que o StarkLLM usa sobre você em cada espaço de trabalho:

- **Sobre você e como responder**: o **Idioma das respostas**, como você quer ser chamado (**Como me chamar**) e o texto curto sobre você.
- **Seus dados para cartas**: os dados que vão para as suas cartas, por exemplo o seu endereço.

O que não foi informado aparece como “Não informado”. Nada é alterado aqui: clique em **Alterar nas configurações** ao lado de um bloco para alterá-lo onde ele fica. Seus documentos e chats não ficam guardados nesta página, e os lembretes de prazos leem as suas cartas, nunca esta página.

## Ativar ou desativar a memória {#memory-switches}

Cada espaço de trabalho tem dois interruptores. Eles ficam no topo da memória e em **Configurações > Instruções para este espaço de trabalho**. Valem só para você, também em um espaço de trabalho compartilhado.

- **Usar memória**: suas memórias salvas acompanham as suas perguntas. Num espaço de trabalho novo ela fica **desativada** até você ativar; um espaço que já existia continua com ela ativada onde você nunca escolheu. A sua escolha sempre vale. Quando está desativada, nenhuma memória é usada a partir da próxima pergunta, e o StarkLLM não faz sugestões nem mostra o cartão no fim do chat nesse espaço. A lista continua lá, e a memória diz: “A memória está desligada neste espaço de trabalho. Os fatos abaixo ficam guardados, mas nenhuma resposta os usa até você ligá-la.”
- **Consultar chats anteriores** (desativada, a menos que você a ative): veja abaixo. Ativar só este ajuste não ativa **Usar memória**.

## Consultar chats anteriores {#earlier-chats}

Quando esta opção está ativada, o StarkLLM pesquisa a sua pergunta nos seus próprios chats anteriores do mesmo espaço de trabalho, por exemplo “O que falamos sobre o locador da última vez?”. Ele adiciona até três trechos curtos à resposta e mostra cada chat abaixo dela, por exemplo “Do chat “Carta do locador”, 3 nov. 2026”. Clique nele para abrir esse chat.

- Só são pesquisados os seus próprios chats deste espaço de trabalho: não outros espaços de trabalho, não os chats de outras pessoas em um espaço de trabalho compartilhado, não os chats na lixeira e não o chat em que você está.
- Nada é salvo na memória com isso. Trechos de chats antigos podem estar desatualizados, então confira o que for importante.
- Um chat ou uma mensagem que você exclui deixa de ser pesquisado.
- Se você perguntar sobre um chat anterior enquanto a opção está desativada, o StarkLLM oferece uma vez ativá-la.
- Quando você a desativa, o StarkLLM para na hora e pergunta se deve excluir o índice de pesquisa dos seus chats anteriores. Seus chats continuam lá.

## Coisas que você poderia guardar e fatos para todos os espaços de trabalho {#keep-and-global}

Quando você sai de um chat ou faz uma pausa, um pequeno cartão no canto pode dizer que o StarkLLM notou algo que você poderia guardar. Isso vem somente das suas próprias mensagens, nunca de respostas, documentos ou páginas da web, e nada é salvo até você clicar. Para cada coisa, você pode clicar em **Guardar**, **Isto não** ou **Nunca sugerir este tipo** (sugestões parecidas então param; você pode permiti-las novamente no fim da memória). O cartão aparece no máximo uma vez por chat, nunca quando **Usar memória** está desativada e nunca quando não há nada para guardar. Se você o fechar, as sugestões aguardam em **Sugestões**.

Se algo for parecido com uma memória que você já tem, por exemplo um endereço novo, o cartão pergunta “Substituir “…” por “…”?”. Clique em **Substituir**, **Guardar os dois** ou **Não**. Uma memória substituída não é excluída: ela passa para **Anteriores** com as datas dela, não é usada nas respostas, e você pode trazê-la de volta com **Restaurar** ou excluí-la.

Clique no globo de uma memória para usá-la em **todos os meus espaços de trabalho**, por exemplo o seu nome, o seu idioma ou o seu endereço. Você pode guardar até 8 fatos assim. Eles contam dentro dos mesmos limites das outras memórias, seguem a opção **Usar memória** de cada espaço de trabalho, e as outras pessoas da sua casa nunca os veem.

Quando uma memória não é usada em uma resposta há meio ano, ela mostra **Ainda é verdade?** com **Sim, ainda é verdade**, **Alterar** e **Excluir**. Nada é excluído sozinho.

> **Observação:** A memória fica armazenada neste computador. Quando a proteção está ativada, o texto das suas memórias é armazenado criptografado. Veja [Conta e proteção](help:account-protection#protection).
