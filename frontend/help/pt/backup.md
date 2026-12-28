---
title: Backup e restauração
summary: Faça um backup criptografado de todos os seus documentos, chats e configurações, faça backup automático toda semana e restaure um backup.
keywords: backup, cópia de segurança, restaurar, restauração, backup criptografado, backup automático, frase secreta, pen drive, NAS, pasta na nuvem, starkbackup, zip, cópia, recuperar dados
---

Um backup é um único arquivo com todos os seus documentos, chats e configurações. Guarde-o em um pen drive, em um NAS ou em uma pasta na nuvem, longe deste computador. Os backups são feitos em **Configurações** > **Proteção e backup** > **Backup e restauração**. Só o administrador deste StarkLLM pode fazer ou restaurar backups.

## Fazer e restaurar backups {#backup}

### Fazer um backup criptografado

1. Em **Backup criptografado**, digite duas vezes uma frase secreta de pelo menos 12 caracteres.
2. Clique em **Fazer backup**. O StarkLLM faz o backup e o testa na hora, restaurando-o em uma pasta temporária e comparando-o com seus dados.
3. Quando o teste for aprovado, clique em **Salvar o arquivo de backup…** e escolha onde guardá-lo.

Anote a frase secreta. Se você a perder, ninguém consegue abrir o backup, nem mesmo nós.

É possível fazer um backup enquanto o StarkLLM ainda está lendo documentos. Se o índice de pesquisa estiver em uso nesse momento, a página informa que nenhum backup foi feito: tente de novo um pouco mais tarde. Se ela disser que o índice de pesquisa parece estar danificado, feche o StarkLLM completamente e abra-o de novo: ele então verifica o índice de pesquisa e tenta repará-lo. Se isso falhar, o backup criptografado é feito sem o índice de pesquisa, e a página informa isso: documentos, chats e configurações estão nele, as memórias salvas não. Para ter de novo um índice de pesquisa funcionando, restaure esse backup: o StarkLLM então lê todos os documentos de novo, o que pode demorar. Uma cópia sem o índice de pesquisa tem “-no-index” no nome do arquivo, e o backup automático sempre mantém a cópia completa mais recente.

### Fazer backup automaticamente

No aplicativo para desktop, o **Backup automático** faz um backup criptografado uma vez por semana em uma pasta que você escolhe, e o testa.

1. Em **Ativar o backup automático**, clique em **Escolher pasta…** e selecione a pasta, por exemplo em um pen drive ou em uma pasta de rede.
2. Escolha quantas **Cópias a manter**. Quando houver mais, os arquivos de backup mais antigos do próprio StarkLLM são substituídos. Nada mais na pasta é alterado.
3. Digite uma frase secreta duas vezes e clique em **Ativar o backup automático**.

A frase secreta fica trancada no repositório de chaves do Windows da sua conta, para que o StarkLLM possa fazer backups sem perguntar. Anote-a também: depois de reinstalar o Windows ou em outro computador, você precisará dela para abrir os backups. Uma pasta na nuvem serve, porque o arquivo de backup é criptografado.

A página mostra o último e o próximo backup. **Fazer backup agora** faz um na hora, **Desativar** interrompe os backups semanais. Se um backup falhar, por exemplo porque o pen drive não está conectado, a página informa o motivo e o StarkLLM tenta de novo mais tarde.

### Testar um arquivo de backup

Em **Testar um arquivo de backup**, escolha um arquivo de backup, digite a frase secreta dele e clique em **Testar o backup**. O StarkLLM o descompacta em uma pasta temporária e o verifica. Seus dados não são alterados.

### Restaurar de um backup

> **Observação:** A restauração substitui todos os seus documentos, chats e configurações atuais pelos do backup.

1. Em **Restaurar de um backup**, escolha o arquivo de backup e digite a frase secreta dele.
2. Marque **Entendo que isso substitui meus dados atuais** e clique em **Restaurar**.
3. O StarkLLM testa o arquivo primeiro. Um arquivo danificado, um arquivo alterado ou uma frase secreta errada são recusados, e nada muda.
4. Se o StarkLLM pedir, feche-o completamente e abra-o de novo para concluir a restauração.

Seus dados de antes da restauração ficam guardados à parte neste computador. Depois de verificar os dados restaurados, clique em **Excluir os dados antigos**. Se a proteção estiver ativada, o StarkLLM pode mostrar uma **Nova chave de recuperação para este computador**: anote-a, ela é mostrada uma única vez.

### Backups antigos (.zip)

**Backup antigo (.zip)** faz e restaura o tipo anterior de backup, sem frase secreta, com **Baixar backup** e **Selecionar arquivo .zip de backup**. Restaurar um arquivo assim substitui todos os seus dados atuais e não pode ser desfeito. Prefira o backup criptografado. Guarde um arquivo assim com o mesmo cuidado que seus documentos.
