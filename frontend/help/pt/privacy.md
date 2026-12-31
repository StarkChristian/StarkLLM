---
title: Modo de privacidade e rede
summary: Escolha Conectado, Offline ou Confidencial, veja o que cada modo bloqueia e confira cada conexão que o StarkLLM faz.
keywords: privacidade, offline, totalmente offline, confidencial, conectado, internet, rede, conexões, telemetria, cookies, regras de sites, ferramentas locais, registro de rede, exportar
---

O StarkLLM não envia nada a menos que você ative um recurso online. As poucas exceções estão aqui: os downloads de modelos na primeira inicialização, a verificação de atualizações (se você permitir), as tarefas na web que você inicia e a conexão com o celular fora de casa pelo relay do StarkLLM. O modo de privacidade na barra superior permite cortar todas as conexões de uma vez, e **Configurações** > **Privacidade e permissões** mostra cada conexão que o aplicativo fez.

## Os três modos de privacidade {#levels}

O interruptor fica no final da barra superior, em todas as páginas. Ele tem três posições:

- **Conectado**: os recursos de internet que você ativou são permitidos, por exemplo pesquisa na web, tarefas na web, atualizações, downloads de modelos, provedores de IA online e a conexão com o celular.
- **Offline**: o StarkLLM não envia nada para a internet. Pesquisa na web, tarefas na web, atualizações, downloads, provedores de IA online, servidores de ferramentas e a conexão com o celular ficam desativados. Tudo o que está neste computador continua funcionando: chat, documentos, pesquisa e o modelo de IA.
- **Confidencial**: como o Offline e, além disso, o StarkLLM não executa tarefas em uma pasta de projeto e os botões de copiar dele não colocam nada na área de transferência. O StarkLLM nunca envia seus documentos para fora deste computador.

Passe o cursor sobre uma posição para ler o que ela permite. Um modo mais privado é aplicado na hora. Um modo menos privado pergunta antes: escolha **Mudar para Conectado** (ou **Mudar para Offline**) para confirmar, ou **Manter privado** para manter o modo atual. Offline e Confidencial também encerram o que estiver em andamento naquele momento: downloads e respostas online param na hora. Há duas exceções: uma pesquisa na web que já está em andamento pode levar mais alguns segundos e, com o Docker, um download do próprio mecanismo que já começou vai até o fim. A chave é também um emblema: a palavra dela mostra a qualquer momento em que modo o StarkLLM está, **Conectado**, **Offline** ou **Confidencial**. O texto que aparece ao passar o ponteiro diz: “Conectado: as funções de internet que você ativou são permitidas (pesquisa na web, tarefas na web, atualizações, downloads de modelos, provedores de IA online, conexão com o celular). Cada conexão aparece em Configurações > Privacidade e permissões.” “Offline: nada vai para a internet. Sem pesquisa na web, tarefas na web, atualizações, downloads, provedores de IA online, servidores de ferramentas nem conexão com o celular. Tudo neste PC continua funcionando.” “Confidencial: como o Offline, e além disso o StarkLLM não executa tarefas em uma pasta de projeto e não copia nada para a área de transferência. Seus documentos nunca saem deste PC.”

O modo é mantido depois de reiniciar e é imposto pelo aplicativo e pelo mecanismo dele, não só pela página. Enquanto você estiver em Offline ou Confidencial, o interruptor **Pesquisa na web** e o modo **Tarefa na web** aparecem desativados no chat; o que você tinha ativado volta quando você retorna para Conectado.

> **Observação:** A primeira inicialização precisa da internet uma vez, para baixar o mecanismo e um modelo de IA. Faça isso antes de mudar para Offline.

No aplicativo para desktop, o menu da área de notificação também mostra o modo atual.

## A página Privacidade e permissões {#settings}

Abra **Configurações** > **Privacidade e permissões**. Lá você encontra:

- **Modo de privacidade**: o mesmo interruptor da barra superior, com uma breve explicação.
- **O que cada modo bloqueia**: uma tabela que mostra, recurso por recurso, o que é **Permitido** e o que fica **Desativado** em cada modo.
- No aplicativo para desktop, a seção do **Lucy by StarkLLM**, a janela de navegador usada nas tarefas na web: **Excluir os cookies e logins dele**, sua escolha para **Avisos de cookies nas tarefas na web** (**Aceitar**, **Somente os necessários** ou ainda não decidido), as regras de sites que você definiu (“sempre permitido” ou “nunca”, cada uma com **Remover**), **Ferramentas locais neste computador** e **Tarefas na web agendadas**. Veja [Tarefas na web](help:web-tasks).
- **Conexões**: a lista de todas as conexões de saída do aplicativo e do mecanismo dele, com horário, destino, finalidade, tamanho e resultado.

Acima da lista, você pode mostrar **Todas** as conexões, só as que **Saíram deste computador** ou só as que foram **Bloqueadas**. Desmarque **Ao vivo** para a lista parar de se atualizar, use **Atualizar** para atualizá-la manualmente, exporte-a como **CSV** ou **JSON**, ou apague-a com **Limpar lista**.

A lista mostra o host e o tamanho, nunca o endereço de uma página, um termo de pesquisa ou um nome de arquivo. Ela fica guardada somente neste computador. O StarkLLM não envia dados de uso (telemetria) em nenhum modo.

Programas que o StarkLLM não controla, como o próprio Ollama, o Docker ou o seu navegador, não aparecem nesta lista.

O registro do motor do StarkLLM identifica um documento só por um número, não pelo nome nem pela pasta. O registro do motor sem Docker guarda só as três últimas inicializações.
