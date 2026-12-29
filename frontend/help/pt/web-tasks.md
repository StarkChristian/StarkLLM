---
title: Tarefas na web e o terminal
summary: Deixe o StarkLLM fazer uma tarefa em sites no próprio navegador dele, repeti-la em horários definidos ou trabalhar em uma pasta de projeto, sempre perguntando antes de etapas arriscadas.
keywords: tarefa na web, navegador, Lucy by StarkLLM, site, voos, preços, assumir, parar, agendar, repetir, terminal, pasta de projeto, comandos, arquivos, aviso de cookies
---

Com uma tarefa na web, o StarkLLM trabalha em sites para você, por exemplo para comparar preços. Ele usa a própria janela de navegador, **Lucy by StarkLLM**, e nunca o seu navegador. As tarefas na web e o terminal funcionam somente no aplicativo para desktop no Windows, ainda não no Mac. As tarefas na web precisam do modo de privacidade em **Conectado**.

## Iniciar uma tarefa na web {#start}

1. No chat, abra o menu **+** e escolha **Tarefa na web** em **Modos**. Um marcador azul **Tarefa na web** aparece na caixa de mensagem.
2. Digite a tarefa, por exemplo “Encontre o trem mais barato de Berlim para Hamburgo na próxima sexta-feira”, e envie.
3. O StarkLLM abre a janela do navegador dele. Um cartão no chat lista as etapas.

Enquanto a IA trabalha, uma moldura violeta cerca a página e os seus cliques não chegam até ela. Para fazer algo você mesmo, escolha **Assumir**; quando terminar, escolha **Devolver ao StarkLLM**. **Parar**, na janela do navegador, encerra a tarefa, e fechar a janela também.

O StarkLLM pergunta antes de agir:

- Antes de um clique que possa reservar, enviar ou excluir algo, o cartão pede que você escolha **Permitir este clique** ou **Não permitir**.
- Pagar, comprar, fazer transferências e entrar na conta são sempre passos seus. O StarkLLM não clica em um botão que reconhece como pagamento, compra ou movimentação de dinheiro, nem depois de um sim: a tarefa para antes e diz qual passo fica com você. Quando não tem certeza, ele pergunta antes.
- O StarkLLM também olha a própria página e, na dúvida, pergunta em vez de parar. Quando vários sinais de pagamento aparecem juntos (por exemplo, uma página de pagamento com um campo para um cartão, ou um formulário com um número de conta e um valor), ele não clica em nenhum botão que execute algo e não envia nada do formulário, seja qual for o texto do botão; a tarefa para ali e diz qual passo fica com você. Quando há só um sinal (por exemplo, um cartão salvo ou um total com uma forma de pagar), ele pergunta primeiro. Escolha **Permitir este clique** só se o clique não pagar, não comprar e não entrar na conta; senão, escolha **Não permitir** e faça isso você mesmo. Um botão cujo nome inteiro é uma palavra de pagamento, como “Comprar agora”, continua parando a tarefa.
- O StarkLLM nunca digita senhas, dados de pagamento ou códigos, nunca responde a uma verificação de que você é uma pessoa e nunca marca uma caixa que aceita termos. Faça essas etapas você mesmo na janela e depois clique em **Continuar** (ou **Pular**).
- Antes de trabalhar em um site de banco, de pagamento, de saúde ou do governo, ele pergunta: **Permitir para esta tarefa**, **Sempre permitir este site**, **Agora não** ou **Nunca neste site**. Sites adultos são bloqueados.
- No primeiro aviso de cookies, ele pergunta uma vez se você quer **Aceitar** os cookies ou prefere **Somente os necessários**, e lembra a sua resposta para todos os sites.

Quando a tarefa termina, a resposta fica no chat. Você pode usar **Salvar esta página no espaço de trabalho** e fazer perguntas sobre ela depois. **Abrir o Lucy by StarkLLM** abre o navegador para o seu próprio uso. As tarefas na web funcionam muito melhor com um modelo local maior (14B ou mais).

## O navegador para você {#browser}

O botão grande **Abrir o navegador**, acima do menu, abre a janela do navegador a qualquer momento. Ele também avisa quando a Lucy precisa de você; a pergunta dela está no chat.

- Digite um endereço da web ou uma pesquisa no topo. As pesquisas vão para o DuckDuckGo, e só quando você pressiona `Enter`.
- Você pode abrir várias abas, guardar páginas em **Favoritos** e encontrar as páginas visitadas em **Histórico**. Os dois ficam guardados de forma criptografada somente neste computador.
- A página inicial mostra **Usados com frequência** e **Continue de onde parou**. **Limpar histórico** esvazia os dois.

O navegador fica desativado nos modos **Offline** e **Confidencial**.

## Tarefas na web agendadas {#scheduled}

Depois de uma tarefa na web concluída, escolha **Repetir esta tarefa**, selecione **diariamente** ou **semanalmente**, um dia e um horário, e clique em **Agendar**. Uma tarefa agendada roda sozinha enquanto o StarkLLM estiver em execução e online. Ela só olha: toda pergunta é respondida com “não”, por isso ela nunca compra, reserva ou envia nada. Ela só usa os seus logins se você marcar **Pode usar os seus logins do Lucy by StarkLLM**. Uma notificação avisa quando uma resposta mudou. Se uma execução parar antes de um passo que fica com você, ela não conta como concluída: a última resposta fica como estava.

Gerencie as tarefas em **Configurações** > **Privacidade e permissões**, em **Tarefas na web agendadas**: **Executar agora**, **Pausar**, **Remover** e **Última resposta**.

## Trabalhar em uma pasta de projeto {#project-folder}

Primeiro, ative **Mostrar o terminal no menu +** em **Configurações** > **Privacidade e permissões**. Depois, abra o menu **+** no chat, escolha **Terminal** em **Modos** e escolha uma pasta de projeto (não uma unidade inteira, sua pasta de usuário ou uma pasta do sistema). O StarkLLM pode então ler e alterar os arquivos dela e executar comandos ali. Isso também funciona no modo Offline, mas não no modo Confidencial.

- Cada alteração em um arquivo mostra a alteração antes: **Aplicar esta alteração**, **Aplicar todas as alterações desta tarefa** ou **Não alterar**.
- Cada comando pergunta: **Executar uma vez** ou **Não executar**. Só para `git status`, `git diff`, `git log`, `git show` e `git branch` aparece também **Permitir este comando para a tarefa**. Testes, scripts, comandos que usam a internet e comandos encadeados (vários comandos em uma linha) perguntam sempre. A pergunta mostra o comando exatamente como ele roda: os caracteres invisíveis aparecem como `⟨U+200B⟩`, e cada parte de um comando encadeado aparece em uma linha própria. Alguns comandos que só consultam rodam sem perguntar.
- O StarkLLM pode perguntar mais uma vez em uma janela própria. Se você não a vir, clique no StarkLLM na barra de tarefas.
- Depois da tarefa, **Desfazer as alterações nos arquivos** devolve os arquivos ao estado anterior. Alterações feitas por comandos, como pacotes instalados, não são desfeitas.

Para parar de usar a pasta, clique no **x** (**Parar de usar esta pasta**) no marcador **Terminal** da caixa de mensagem.
