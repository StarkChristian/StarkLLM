---
title: Base de conhecimento
summary: Deixe o StarkLLM ler pastas inteiras de documentos neste computador, mantê-las pesquisáveis e usá-las nas suas respostas.
keywords: base de conhecimento, pasta, pastas, índice, indexação, sincronizar, documentos, arquivos, pesquisar meus arquivos, adicionar pasta, tipos de arquivo, kb
---

A Base de conhecimento é um conjunto de pastas neste computador que o StarkLLM lê e mantém pesquisáveis. Quando você a ativa no chat, as respostas podem usar o que está escrito nesses documentos.

## Adicionar e gerenciar pastas {#kb}

Abra **Base de conhecimento** na navegação principal.

No topo, o quadro **Sua pasta da base de conhecimento** mostra a pasta que o StarkLLM criou para você. Coloque documentos nela: o StarkLLM lê sozinho os arquivos novos e alterados. **Copiar caminho** copia a localização dela e, no aplicativo para desktop, **Abrir pasta** a abre. O StarkLLM adiciona essa pasta à lista por conta própria na primeira vez; se você a removeu, **Adicionar esta pasta** a adiciona de novo.

> **Observação:** Se essa pasta estiver sincronizada com um serviço de nuvem, o StarkLLM avisa você: os arquivos que você colocar nela também são enviados para esse serviço.

Para adicionar uma subpasta dela como uma entrada própria:

1. Escolha **Adicionar pasta**.
2. Escolha a pasta na lista (um clique duplo abre uma pasta, **Subir um nível** volta), ou escolha **Digitar o caminho manualmente** e digite o caminho. No aplicativo para desktop, você pode usar **Escolher pasta…**.
3. Se quiser, digite um **Nome da pasta** e escolha **Adicionar pasta**.

Aqui só é possível adicionar pastas que ficam dentro da sua pasta da base de conhecimento. Para cartas em outras pastas, use [Cartas de uma pasta](help:letters-in#folder).

Abra uma pasta da lista para ver os documentos dela. Ao abri-la, o StarkLLM verifica discretamente se houve alterações no disco. Os botões de uma pasta:

- **Sincronizar agora**: procura arquivos adicionados, alterados e excluídos.
- **Indexar tudo**: lê todos os documentos que ainda estão aguardando.
- **Excluir pasta**: remove a pasta da Base de conhecimento. Os arquivos no seu computador não são excluídos.

Cada documento mostra seu estado (**Indexado**, **Pendente**, **Indexando** ou **Falhou**). **Prévia** mostra o texto dele, **Indexar** lê esse documento de novo. Use **Filtrar documentos…** para encontrar um arquivo e **Pesquisar pastas…** no topo para encontrar uma pasta.

## Usar no chat {#use}

1. No chat, ative **Base de conhecimento** na caixa de mensagem.
2. Ao lado, uma pequena engrenagem mostra quais pastas são pesquisadas, por exemplo **Pesquisando em todas as pastas da Base de conhecimento**. Escolha-a para definir as pastas que este espaço de trabalho usa e depois **Salvar configurações**.

Os documentos que você adicionou a um espaço de trabalho pertencem a ele de qualquer forma; essa escolha se refere apenas às pastas da Base de conhecimento.

## Configurações da Base de conhecimento {#settings}

Abra **Configurações** > **Documentos e cartas** > **Base de conhecimento**. A página lista os **Tipos de arquivo compatíveis**: PDF, TXT, MD, MARKDOWN, CSV, DOCX, XLSX, EPUB, PPTX, HTML, JSON, XML, LOG, PNG, JPG, JPEG, WEBP, TIF e TIFF. Outros formatos não são indexados.

A forma como os documentos são pesquisados é definida em outra página: veja [Pesquisa em documentos](help:document-search#rag).
