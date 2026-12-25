---
title: Cartas, documentos digitalizados e e-mail
summary: Leia fotos e documentos digitalizados no seu idioma, importe cartas de uma pasta do scanner ou do e-mail e informe seus dados para cartas de resposta.
keywords: OCR, digitalização, scanner, foto, imagem, reconhecimento de texto, idioma de leitura, pasta monitorada, pasta do scanner, e-mail, email, IMAP, Gmail, senha de app, anexos, cartas, carta de resposta, endereço, remetente
---

O StarkLLM consegue ler cartas que você fotografa ou digitaliza, e pode buscar sozinho novas cartas em uma pasta ou no e-mail. Todas essas páginas ficam em **Configurações** > **Documentos e cartas**.

## Leitura de fotos e documentos digitalizados {#ocr}

Abra **Leitura de fotos e documentos digitalizados**. O StarkLLM lê fotos e documentos digitalizados neste computador. Dez idiomas já vêm com o programa: inglês, chinês, espanhol, árabe, francês, alemão, japonês, turco, persa e italiano. Até que você escolha, ficam marcados o inglês, o alemão e o idioma do aplicativo.

1. Marque os idiomas das suas cartas, até quatro de uma vez. Mais idiomas deixam a leitura mais lenta e menos confiável.
2. Se um idioma não estiver instalado, escolha primeiro **Baixar** ao lado dele. Só esse download usa a internet, e nada sobre você ou seus documentos é enviado.
3. Escolha **Salvar idiomas**.

Um documento que já foi lido só é lido de novo depois de **Reindexar**. Se uma carta parecer estar em um idioma que não está ativado, o documento mostra um botão como **Ativar espanhol** ou **Baixar polonês**.

Uma foto nítida, reta e com boa iluminação é lida melhor. Cartas em árabe e persa são lidas com menos precisão do que as em inglês e alemão: compare nomes, valores e datas com a carta.

Se o texto não puder ser reconhecido, um modelo de IA lê a imagem, e o StarkLLM não extrai dela datas, valores nem prazos.

Quando os números de uma resposta podem vir de uma foto ou de um documento digitalizado, aparece uma linha sob a primeira resposta sobre ele e na janela com as fontes: “Lido de uma imagem: confira valores, datas e números com o original.” Faça isso com tudo o que for importante: um número lido errado tem a mesma aparência de um número correto.

> **Observação:** Somente o administrador deste StarkLLM (a primeira conta) pode adicionar idiomas ou escolher quais são lidos.

## Cartas de uma pasta {#folder}

Abra **Cartas de uma pasta** para monitorar uma pasta, por exemplo aquela em que o seu scanner salva os arquivos.

1. Informe a **Pasta** ou, no aplicativo para desktop, use **Escolher pasta…**.
2. Escolha o **Espaço de trabalho** cuja caixa de entrada recebe as cartas.
3. Se quiser, marque **Importar também os arquivos que já estão na pasta** e **Mover os arquivos importados para uma subpasta 'imported'**. Sem a segunda opção, seus arquivos ficam onde estão.
4. Escolha **Adicionar pasta**.

São importados PDFs, imagens e arquivos do Word que estão diretamente nessa pasta (arquivos com mais de 100 MB não são). As cartas que chegam enquanto o StarkLLM está fechado são importadas na próxima inicialização. **Histórico de importação** lista todos os arquivos (**Tentar novamente** repete um que falhou); **Parar de monitorar** remove uma pasta.

## Cartas do e-mail {#mail}

Abra **Cartas do e-mail**. O StarkLLM pega os anexos (PDF, imagens, Word) dos novos e-mails e os adiciona a um espaço de trabalho. Ele só lê: nunca move, exclui ou envia um e-mail, e o texto do e-mail não é armazenado. Só é possível adicionar contas no aplicativo para desktop, que guarda a senha no repositório de chaves do Windows.

1. Escolha **Adicionar uma conta de e-mail**.
2. Informe o **Servidor de e-mail (IMAP)**, a **Criptografia**, a **Porta**, o **Nome de usuário**, a **Senha ou senha de app** e o **Espaço de trabalho**. No Gmail, use uma senha de app. Outlook.com e Microsoft 365 ainda não podem ser usados.
3. Se quiser, altere **Pastas a monitorar** (**Mostrar pastas** as lista), os filtros de remetente e de assunto e **Verificar a cada (minutos)**.
4. Escolha **Salvar conta**.

Só são importados os e-mails que chegam depois que você adiciona a conta. **Importar mensagens mais antigas** busca as anteriores a partir de um dia que você escolhe. **Verificar agora** verifica na hora. **Marcar os e-mails importados como lidos** vem desativado, para que nada mude na sua caixa de correio. Quando o modo totalmente offline está ativado, nenhum e-mail é verificado.

## Seus dados para cartas {#details}

Abra **Seus dados para cartas** e preencha **Nome completo**, **Rua e número**, **Código postal**, **Cidade** e, se quiser, **País (opcional)**. Escolha **Salvar**. As cartas de resposta da [caixa de entrada](help:inbox-deadlines#inbox) usam esses dados como remetente. Eles ficam armazenados somente neste computador, criptografados quando a proteção está ativada. O StarkLLM nunca envia cartas.
