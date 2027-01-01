---
title: Documentos
summary: Adicione cartas, digitalizações, fotos e gravações a um espaço de trabalho, gerencie-os e grave uma reunião neste computador.
keywords: documentos, enviar, upload, adicionar arquivo, carta, digitalização, foto, PDF, Word, gravação, áudio, reunião, transcrição, reindexar, saúde do documento, excluir, página da web, YouTube, nota
---

Documentos são as cartas, digitalizações, fotos e arquivos que o StarkLLM lê para você. Cada documento pertence a um espaço de trabalho. O StarkLLM o lê neste computador e depois pode responder a perguntas sobre ele.

## Adicionar um documento {#add}

Você pode adicionar arquivos de várias formas:

- No **Painel**, clique em **Adicionar uma carta ou documento**.
- No chat, clique em **+** e depois em **Adicionar um arquivo**.
- Solte arquivos em qualquer lugar da janela do StarkLLM.
- Em **Gerenciar documentos**, clique em **Enviar arquivos**.
- Clique com o botão direito em um arquivo no Windows, escolha **Abrir com** e depois **StarkLLM**. Veja [Abrir com o StarkLLM](help:documents#open-with).

Os arquivos vão para o espaço de trabalho aberto.

O StarkLLM lê arquivos PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), EPUB, texto, Markdown, CSV, HTML, JSON, XML e de log, além de imagens (PNG, JPEG, WebP, TIFF). Um arquivo pode ter até 100 MB.

Um e-mail salvo (arquivo .eml) pode ser adicionado como qualquer outro arquivo. Os anexos dele também são lidos e aparecem como documentos próprios.

Gravações como MP3, M4A, WAV, OGG, FLAC, MP4, MOV ou WebM são transcritas neste computador, com os horários. Uma gravação pode ter até 500 MB e quatro horas de duração.

Enquanto um arquivo está sendo lido, você pode continuar usando o chat.

## Gerenciar seus documentos {#manage}

No chat, abra a seção **Documentos** na barra lateral e clique em **Gerenciar documentos**. A janela **Documentos do espaço de trabalho** lista todos os documentos deste espaço de trabalho.

- Digite em **Pesquisar documentos pelo nome...** ou use as abas (**Arquivos**, **Web**, **YouTube**, **GitHub**, **Notas**) para encontrar um documento.
- Cada documento mostra seu estado, por exemplo **Indexado** (pronto), **Falhou** ou **Ausente**.
- Selecione um documento para ver os detalhes e o texto que o StarkLLM leu.

Para o documento selecionado, você pode:

- **Abrir**: vê-lo página por página, pesquisar nele ou clicar em **Baixar arquivo original**.
- **Saúde do documento**: ver o que o StarkLLM conseguiu ler e o que pode estar faltando.
- **Reindexar**: ler o arquivo de novo e atualizar a pesquisa.
- **Mover para a Lixeira** ou **Excluir definitivamente**: veja [Lixeira](help:documents#trash).

Também é possível adicionar **+ URL da web**, **+ Vídeo do YouTube**, **+ Repositório do GitHub** e **+ Nova nota**. Os três primeiros precisam de internet, então só funcionam quando o modo de privacidade está em **Conectado**.

## Tabelas em um PDF {#tables}

Quando um PDF tem uma tabela com linhas, o StarkLLM pode mostrá-la como tabela e salvá-la como arquivo.

1. Em **Gerenciar documentos**, selecione o PDF e clique em **Abrir**.
2. Clique em **Tabelas** no topo. O número ao lado diz quantas tabelas foram encontradas. **Texto** mostra a página de novo.
3. As colunas têm letras e as linhas têm números, como em uma planilha. **Baixar como CSV** ou **Baixar como Excel (XLSX)** salva uma tabela; **Todas as tabelas como Excel (XLSX)** salva todas em um único arquivo.

Uma resposta sobre um valor de uma tabela indica a célula, por exemplo “Tabela 1, B2”: coluna B, linha 2. Assim você encontra o valor na tabela e pode conferi-lo.

Para um PDF adicionado antes da versão 2.9.0, clique uma vez em **Reindexar**, para que as respostas possam indicar as células. Uma tabela sem linhas é lida como texto simples.

## Abrir com o StarkLLM {#open-with}

No aplicativo para desktop no Windows, você pode abrir um arquivo direto da pasta dele: clique com o botão direito, escolha **Abrir com** e depois **StarkLLM**. Isso funciona com PDF, Word (.docx), texto, Markdown e imagens de até 100 MB. O StarkLLM mostra o nome do arquivo e pergunta; antes disso, nada é lido nem adicionado.

- **Adicionar e perguntar**: uma cópia vai para o espaço de trabalho que você escolher. Você a encontra lá de novo e nas respostas futuras.
- **Só perguntar**: você pergunta sobre o arquivo nesta janela. Nem o arquivo nem as respostas são guardados, e ele é lido apenas neste computador. De um arquivo longo, o StarkLLM usa o início e as partes que se encaixam na sua pergunta; para pesquisar no arquivo inteiro, adicione-o.

Copie primeiro para este computador um arquivo que esteja em outro computador ou em uma pasta compartilhada na rede.

## Lixeira {#trash}

Chats e documentos que você exclui vão primeiro para a Lixeira. Você pode excluir um documento em **Gerenciar documentos**, na linha dele na caixa de entrada ou na visualização dele, e um chat na barra lateral. Clique em **Desfazer** na hora se foi um engano.

O botão **Lixeira** na parte de baixo da barra lateral mostra o que está lá e desde quando. O que está na Lixeira continua neste computador, mas o StarkLLM não o usa: nem em listas, pesquisas ou respostas, nem para prazos, nem no seu celular.

- **Restaurar** traz de volta um chat ou documento com tudo o que você decidiu sobre ele.
- **Excluir definitivamente** e **Esvaziar a Lixeira** removem o item deste computador, e o que o StarkLLM guardou dele é sobrescrito. O StarkLLM pergunta antes; isso não pode ser desfeito. Backups feitos antes ainda podem contê-lo.
- Nada é excluído da Lixeira automaticamente: só você a esvazia.

Se você salvou fatos de um chat na memória de longo prazo, o StarkLLM pergunta antes de excluir o chat definitivamente: **Manter na memória** ou **Esquecer também**. Cada conta vê apenas a própria Lixeira. Um chat que você exclui no celular vai para a Lixeira do computador. Em um espaço de trabalho compartilhado, a lista de atividades mostra “um documento excluído” no lugar do nome de um documento excluído definitivamente. A primeira inicialização depois de uma atualização pode levar alguns minutos: o StarkLLM reescreve seus dados uma vez, depois de fazer uma cópia deles, e a tela inicial avisa.

## Gravar uma reunião {#meeting}

1. Em **Gerenciar documentos**, clique em **Gravar uma reunião**.
2. Escolha o **Espaço de trabalho do documento**.
3. No aplicativo para desktop no Windows, você pode marcar **Gravar também o som deste computador (uma chamada online neste computador)**.
4. Avise a todos que você está gravando e depois marque **Confirmo que todos nesta reunião concordaram em ser gravados.**
5. Clique em **Iniciar gravação**. Use **Pausar** e **Continuar** conforme necessário e depois **Parar e transcrever**.

A gravação é salva a cada 15 segundos. Se ela foi interrompida, a janela oferece **Transcrever** na próxima vez. A reunião transcrita aparece então como um documento no espaço de trabalho.

Selecione a reunião em **Gerenciar documentos** e clique em **Resumir a reunião** para obter **Decisões**, **Pontos em aberto** e **Tarefas**. Confira cada tarefa e clique em **Adicionar à lista** para colocá-la na lista de prazos da caixa de entrada, ou em **Pular**. **Excluir áudio, manter texto** remove a gravação, mas mantém o texto.

> **Observação:** Tudo fica neste computador: a gravação, o texto e o resumo.

## Traduzir uma carta {#translate}

Para ler uma carta inteira no seu idioma, abra-a na pré-visualização e toque em **Traduzir**. O original e uma tradução em palavras simples, no idioma do StarkLLM, ficam lado a lado, parágrafo por parágrafo. Em persa e árabe, a tradução corre da direita para a esquerda.

- Um texto longo vai ao modelo em partes. Uma barra mostra quantas estão prontas, por exemplo “Traduzindo: 3 de 8 partes”. **Parar**, ou fechar a visualização, encerra; o que já foi traduzido fica.
- Depois de cada parte, o StarkLLM confere cada parágrafo: valores, datas, horas, IBANs, números de referência, nomes depois de um título, nomes de empresas com a forma jurídica, endereços de e-mail e web precisam estar na tradução como no original. Um parágrafo que falha, ou que o modelo deixou de fora, é pedido mais uma vez, sozinho. Se ainda estiver errado, uma linha embaixo diz “Confira no original: …” e mostra os valores. Nada é adivinhado.
- Uma linha sem palavras, como um número de conta, é copiada sem o modelo.

**Copiar a tradução** copia a tradução; você também pode salvá-la como Word ou PDF. Ela leva a nota “Tradução automática em palavras simples. Vale o original.” **Traduzir de novo** recomeça.

Só um modelo que roda neste computador traduz, nunca um modelo na nuvem. Sem um, você lê “Para traduzir é preciso um modelo que funcione neste computador.” Nada da tradução é guardado.

## Preencher um formulário PDF {#forms}

Abra um formulário PDF no visualizador: os campos dele aparecem em **Campos deste formulário**. Escolha um campo e clique em **O que coloco aqui?** para que ele seja explicado em palavras simples. Em caso de dúvida, pergunte à repartição que lhe enviou o formulário.

Clique em **Preencher** para o StarkLLM propor valores. Ele só propõe um valor quando o encontra na sua própria memória, e diz de onde vem, por exemplo “Da sua memória: …”. Onde não sabe nada, o campo diz “Desconhecido: digite aqui”. Números de imposto, de seguro, de documento de identidade e bancários nunca são colocados por ele: aparecem como “Verifique: …”, e você clica em **Usar** para aceitar um. Um campo sobre outra pessoa diz “Sobre outra pessoa: digite aqui”. Você pode mudar cada valor. Nada é escrito no original, e assinaturas nunca são preenchidas. **Salvar cópia preenchida** salva o resultado como um novo documento, e **Abrir a cópia preenchida** o mostra. Preencher um formulário fica neste computador: a explicação vem do modelo de IA deste computador, mesmo que um serviço online esteja escolhido nas Configurações, e as demais etapas não usam nenhum modelo de IA.

### Lembrar para o próximo formulário {#form-memory}

Depois de **Salvar cópia preenchida**, o formulário lista o que você digitou sobre si mesmo, em **Lembrar para o próximo formulário?**. Cada linha é curta e usa as palavras do formulário, por exemplo “Data de nascimento: 12/08/1964”.

- Todas as linhas vêm marcadas. Desmarque o que não quer manter. Nada é salvo até você clicar em **Lembrar os marcados**.
- Documentos de identidade, números de imposto e de seguro, dados bancários (IBAN), campos sobre outras pessoas e valores que vieram da sua memória nunca são oferecidos.
- Se a memória estiver desativada (**Usar memória**), nada é oferecido.
- Uma linha lembrada é uma memória comum. Você a vê em **Memória de longo prazo** (veja [Memória de longo prazo](help:memory#memory)) e pode removê-la ali com **Excluir memória**. O próximo formulário a propõe.

### Imprimir o formulário {#form-print}

Clique em **Imprimir** para imprimir o formulário com os valores que você vê nos campos, mesmo antes de salvar uma cópia. O StarkLLM prepara as páginas neste computador e abre a janela de impressão do seu sistema. As páginas ficam na memória da janela enquanto você imprime e são descartadas depois; nenhum arquivo é criado para elas. No máximo as primeiras 50 páginas são impressas. Se o formulário tiver mais, aparece “Apenas as primeiras 50 páginas são impressas.”
