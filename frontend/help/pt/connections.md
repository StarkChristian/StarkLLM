---
title: Conexões, ferramentas locais e outros aplicativos
summary: Conecte o StarkLLM a aplicativos deste computador, adicione seus próprios servidores de ferramentas (MCP) e deixe outros programas usarem o StarkLLM com uma chave.
keywords: conexões, aplicativos, aplicativos, MCP, servidor de ferramentas, ferramentas, ferramentas locais, mcpb, pacote, instalar, Obsidian, Zotero, Blender, outros aplicativos, API, VS Code, Cursor, chave, integração, n8n
---

O StarkLLM pode trabalhar junto com outros programas neste computador. Há três páginas para isso em **Configurações** > **Aplicativos e ferramentas**: **Conexões**, **Ferramentas locais** e **Outros aplicativos**. As conexões e os servidores de ferramentas precisam do aplicativo para desktop e ficam parados enquanto o modo de privacidade estiver em Offline ou Confidencial.

## Conectar um aplicativo {#connections}

**Conexões** lista conexões prontas para aplicativos populares. O StarkLLM instala sozinho o que for necessário. Cada item mostra os sistemas em que funciona, e a lista inclui, por exemplo, Paperless-ngx, Nextcloud, Time, MarkItDown e Docling. Uma conexão que lê arquivos recebe apenas os arquivos das pastas que você escolheu. Um Nextcloud na internet só é permitido com https.

1. Abra **Configurações** > **Aplicativos e ferramentas** > **Conexões**.
2. Encontre o aplicativo e clique em **Instalar**. Leia **Antes de começar**: alguns aplicativos precisam primeiro de uma etapa do lado deles.
3. Preencha o formulário, por exemplo escolha uma pasta com **Escolher pasta…**, e depois clique em **Instalar e conectar**.
4. Após a instalação, todas as ferramentas da conexão ficam desativadas. Ative só as ferramentas que quiser.

Quando a IA quer usar uma ferramenta no chat, ela pergunta a você antes. Ferramentas que apenas leem podem ser permitidas por uma sessão. Ferramentas que alteram, executam, enviam ou excluem perguntam toda vez e mostram tudo o que enviariam. Senhas e chaves ficam guardadas no Gerenciador de Credenciais do Windows.

Se uma resposta de um chat usou seus documentos, uma página da web ou uma pesquisa na web, o StarkLLM pergunta com mais cuidado nesse chat: uma ferramenta que altera, executa, envia ou exclui algo exige também que você marque **Verifiquei os argumentos e quero que isto seja executado.**, e uma ferramenta que apenas lê pergunta de novo, mesmo que você a tenha permitido para a sessão. Desde a versão 2.9.1, isso vale também para uma resposta que você acabou de receber, não só para chats que você abre de novo mais tarde.

Também é possível instalar uma conexão empacotada (um arquivo .mcpb) com **Escolher um arquivo .mcpb…** ou soltando-a na página. O StarkLLM mostra primeiro o que ela contém; instale-a somente se você confiar na origem dela.

**Mostrar o registro de chamadas** lista todas as chamadas de ferramentas. **Interromper todas as conexões** encerra de uma vez todas as conexões em execução e esquece as ferramentas que você permitiu nesta sessão.

## Ferramentas locais {#local-tools}

**Configurações** > **Aplicativos e ferramentas** > **Ferramentas locais** é para servidores de ferramentas (MCP) que você mesmo adiciona.

- **A IA pode pedir ferramentas** permite que a IA solicite as ferramentas somente leitura do próprio StarkLLM, como listar os arquivos de um espaço de trabalho ou pesquisar na base de conhecimento. Cada chamada precisa da sua confirmação.
- Em **Servidores de ferramentas (MCP) neste computador**, clique em **Adicionar um servidor de ferramentas**. Dê a ele um **Nome** e escolha **Um programa que o StarkLLM inicia** ou **Um servidor que já está em execução neste computador (endereço)**. Clique em **Adicionar e iniciar**.

Um servidor de ferramentas é um programa independente: ele é executado com as suas permissões e pode usar a internet. Adicione só servidores em que você confia. Cada servidor pode ser parado com **Parar**, iniciado com **Iniciar** e excluído com **Remover**. Se as ferramentas de um servidor mudarem, elas ficam desativadas até você clicar em **Revisei as alterações**.

## Permitir que outros aplicativos usem o StarkLLM {#other-apps}

**Configurações** > **Aplicativos e ferramentas** > **Outros aplicativos** permite que programas deste computador, como VS Code, Cursor, assistentes de IA compatíveis com MCP ou seus próprios scripts, pesquisem seus documentos e façam perguntas sobre eles. Eles não podem alterar nem excluir nada.

1. Ative **Permitir outros aplicativos**. Só o administrador pode alterar isso.
2. Em **Chaves**, digite um nome como “VS Code” e clique em **Criar chave**. Copie a chave agora: o StarkLLM não consegue mostrá-la de novo.
3. Em **Configurar um programa**, copie a configuração pronta para o seu programa.

> **Observação:** O que um programa lê sai do StarkLLM. Um assistente na nuvem envia os trechos que lê para a empresa dele. Conecte só programas em que você confia.

Para cortar o acesso de um programa, exclua a chave dele (**Excluir chave**) ou desative **Permitir outros aplicativos**.

## Seu próprio n8n {#n8n}

**Configurações** > **Aplicativos e ferramentas** > **Ferramentas locais** > **Seu próprio n8n** conecta o StarkLLM ao seu próprio n8n por meio do acesso MCP do n8n. O assistente então trabalha no n8n por você, sem cliques na página do n8n.

1. No n8n, abra **Settings › AI › Instance level MCP** e clique em **Enable**. Em **Connect a client**, escolha o token de acesso (API key), não OAuth, e copie-o. O n8n o mostra uma única vez.
2. Em cada workflow que o assistente pode ver, ative **Available in MCP** nas configurações do workflow. Os novos workflows que o assistente cria já vêm com isso ativado. Se o assistente não encontrar workflows, nenhum está disponível no MCP ainda; nada está com defeito.
3. No StarkLLM, digite o endereço do n8n (normalmente http://127.0.0.1:5678) e o token, e clique em **Conectar**. Também é possível colar no campo de endereço o JSON inteiro que o n8n mostra em **Connect a client**; o StarkLLM extrai dele o endereço e o token.

No chat, agora você pode pedir ao assistente que liste, explique, crie, altere, execute e teste workflows. Listar, explicar, criar e alterar acontecem sem perguntas. Executar um workflow, executá-lo em teste, ativá-lo e excluí-lo sempre aguardam o seu **Confirmar e executar** no chat. O cartão mostra o nome do workflow e diz o que vai acontecer: uma execução usa os seus serviços reais e pode enviar, publicar, pagar ou alterar dados; uma execução de teste usa dados de teste para gatilhos, logins e solicitações web, e as outras etapas são executadas de verdade.

- **Backups:** antes de cada alteração, exclusão ou restauração, o StarkLLM salva o workflow como arquivo na pasta de dados dele (as últimas 20 versões de cada workflow). Abaixo do resultado no chat, **Restaurar a versão anterior a esta alteração** o traz de volta. A página lista os backups de cada workflow com o horário; **Restaurar** traz um de volta depois da sua confirmação. Um workflow excluído volta como um novo workflow, desativado; o antigo fica arquivado no n8n.
- **Verificado:** após cada alteração, o StarkLLM lê o workflow de volta do n8n e informa apenas o que leu de volta.
- **Conexão:** abrir esta página verifica se o n8n responde; **Reconectar** verifica de novo. Quando o n8n não estava em execução, a conexão volta sozinha em poucos minutos. Quando o n8n recusa o token salvo (isso acontece depois que o n8n reinicia), o StarkLLM o remove: crie um novo token no n8n e cole-o aqui.
- **Onde:** apenas um endereço neste computador ou na sua rede doméstica, ou um host que você adicionar em **Outros hosts** (somente https). O token fica guardado no Gerenciador de Credenciais do Windows.

> **Observação:** O n8n é um programa separado, de outros criadores. O StarkLLM não o inclui nem o instala; você usa o seu próprio n8n. Use uma versão atual do n8n (2.50.19 ou mais recente, 3.7.5 ou mais recente, ou 3.8.1 ou mais recente) e mantenha-a atualizada: os criadores publicam correções regularmente.
