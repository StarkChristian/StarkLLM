---
title: Caixa de entrada e prazos
summary: Veja o que o StarkLLM leu nas suas cartas, marque-as como resolvidas, acompanhe prazos com lembretes e arquivos de calendário e escreva cartas de resposta.
keywords: caixa de entrada, cartas, correspondência, prazos, vencimento, pagamento, lembrete, calendário, ics, casos, golpe, carta de resposta, contador, exportar, zip
---

A **Caixa de entrada** mostra o que o StarkLLM leu em cada nova carta ou documento: remetente, tipo, data, números de referência, valores e datas. Tudo é lido neste computador por regras fixas, palavra por palavra a partir dos seus documentos. Confira a carta antes de agir com base nela.

## Trabalhar na caixa de entrada {#inbox}

Abra a **Caixa de entrada** na barra lateral. Ela tem quatro abas: **Novas**, **Casos**, **Prazos** e **Todos os documentos**.

1. Em **Novas**, cada carta mostra o que o StarkLLM encontrou nela. Clique em um valor para vê-lo destacado na página da carta.
2. Quando tiver resolvido uma carta, clique em **Concluído**. Para trazê-la de volta, clique em **Novas** nessa carta. Com mais de uma carta nova, você pode usar **Marcar todas como resolvidas**.
3. Para dar à carta um título seu, clique no lápis (**Renomear**), digite o título e salve.

**Casos** agrupa cartas do mesmo remetente, com os números de referência e a próxima data. Clique em um caso para abrir as cartas dele.

Algumas cartas trazem uma etiqueta de alerta, por exemplo **Possível golpe: não pague antes de confirmar com o remetente**. Entre em contato com esse remetente apenas por um endereço ou número de telefone que você já conhece.

### Escrever uma carta de resposta

Para muitas cartas aparece o botão **Carta de resposta**. Escolha o que a carta deve fazer, por exemplo **Rescindir um contrato ou uma assinatura** ou **Pedir mais prazo para pagar ou um parcelamento**. O modelo de IA local escreve um rascunho com os fatos da carta e os seus dados de **Seus dados para cartas**. Preencha as partes entre colchetes, confira os prazos mostrados ao lado e depois use **Copiar**, **Word** ou **PDF**. O StarkLLM nunca envia cartas: imprima ou salve a carta, assine-a e envie-a você mesmo. O rascunho não é aconselhamento jurídico.

### Exportar para o seu contador

**Exportar para o meu contador** coloca as cartas financeiras e os comprovantes de um ano em um arquivo ZIP, renomeados e organizados em pastas, com uma tabela de visão geral. Escolha o ano e os espaços de trabalho, confira a lista e depois clique em **Salvar ZIP…**. Você pode definir uma senha opcional para o ZIP. Nada é enviado a lugar nenhum.

## Prazos e lembretes {#deadlines}

A aba **Prazos** lista todos os prazos, datas de pagamento, datas de aviso prévio e compromissos encontrados nas suas cartas, com a frase, o arquivo, a página e a linha de onde vieram. Ela acompanha o espaço de trabalho que está aberto. As tarefas de reuniões também aparecem aqui.

- **Criar lembrete**: escolha **7 dias antes**, **3 dias antes**, **1 dia antes** ou **No dia**. Lembretes que chegaram à data e prazos vencidos aparecem em **Prazos a verificar** no **Painel**, onde você pode clicar em **Concluído** ou **Entendi**.
- **Concluído** marca um prazo como resolvido; a carta continua na caixa de entrada. **Não resolvido** desfaz isso. Marque **Mostrar resolvidos** para vê-los de novo.
- **Adicionar ao calendário** (o ícone de calendário) salva um prazo como arquivo de calendário. Marque vários e use **Adicionar selecionados ao calendário**, ou use **Adicionar todos ao calendário** para todos os prazos de hoje em diante. Abra o arquivo com o Outlook, o Google Agenda ou o celular.

Você também pode perguntar no chat até quando pode rescindir um contrato. Quando o contrato indica um término claro e um prazo de aviso prévio claro, a resposta mostra o término, o prazo e o último dia, para que você possa conferi-los. Quando o contrato deixa margem para dúvida, o StarkLLM não indica nenhum dia e aponta a cláusula do contrato. A lista de prazos não mostra o término de um contrato como o último dia para a rescisão. A resposta pode estar errada, então confira um prazo importante com o contrato.

Lembretes e arquivos de calendário ficam neste computador até que você mesmo os abra ou compartilhe.

Acima dos prazos, escolha **Lista** ou **Calendário**. O calendário mostra um mês: use **Mês anterior**, **Próximo mês** e **Hoje**, e clique em um dia para ver os prazos dele. Ele pode voltar até dois meses. Marcas indicam um **Prazo**, um **Último dia para a rescisão** e um prazo **Concluído**. No calendário, **Concluído**, **Não resolvido** e **Adicionar ao calendário** funcionam como na lista. O calendário segue o calendário que você escolheu em **Aparência e idioma**; para o persa, é o calendário persa (hegírico solar).

## Avisos antes dos prazos {#hints}

Quando um prazo se aproxima, o StarkLLM mostra um aviso com o arquivo, a página e a linha de onde ele vem, por exemplo “O último dia para cancelar com … é … (em 12 dias).”, “Um pagamento para … vence em … (…).”, “Você tem um compromisso com … em … (…).” ou “Um prazo da carta de … já passou: … (…).”. Os avisos vêm das datas encontradas por regras fixas nas suas cartas, não do modelo de IA, então confira a carta antes de agir. A última etapa antes de um prazo conta dias úteis.

- No **Painel**, em **Avisos antes dos prazos**, cada prazo tem seu próprio cartão. No máximo três aparecem de cada vez, e uma linha diz quantos outros há.
- **Abrir a carta** mostra a carta. **Concluído** marca o prazo como resolvido; a carta continua na caixa de entrada.
- **Agora não** oculta o aviso até a data ficar mais próxima. **Não para esta carta** desativa os avisos para este prazo.
- Quando uma carta permite um cancelamento ou um recurso, o cartão também oferece **Preparar carta de cancelamento** ou **Preparar recurso**. O rascunho é seu para conferir e alterar.
- Na aba **Prazos**, **Mostrar avisos antes dos prazos** desativa e ativa todos os avisos. Um prazo com os avisos desativados diz “Os avisos estão desativados para esta carta.” com **Ativar de novo**.

## Verificar minha carta {#check-letter}

**Verificar minha carta** revisa uma carta que você escreve ou cola, antes de enviá-la. Ela só aponta lugares para olhar de novo: nunca altera sua carta e nunca diz que uma carta está certa.

1. Na caixa de entrada, clique em **Verificar minha carta**.
2. Cole ou escreva sua carta na caixa.
3. Se sua carta responde a uma da sua caixa de entrada, escolha essa em **A carta à qual você responde**. Com **Nenhuma: só os dias da semana são verificados**, o StarkLLM só vê se cada dia da semana combina com a sua data.
4. Clique em **Verificar a carta**. Nada é verificado antes do clique.

O painel **Segunda verificação** lista os lugares para olhar: uma data, um valor, um IBAN ou um número que não está na carta à qual você responde, ou um dia da semana que não combina com a sua data. Cada lugar tem dois botões. **Mostrar** seleciona as palavras dele na sua carta. **Já verifiquei** só oculta a dica; o StarkLLM nunca confirma que um texto está certo. Se nada for encontrado, o painel diz que isso não quer dizer que esteja tudo certo.

**Ler outra vez** acrescenta uma segunda leitura por um modelo de IA deste computador. O que ele nota é marcado com "Uma segunda leitura notou isso; verifique, por favor." Se a carta for longa demais, o computador lento demais ou nenhum modelo puder fazer isso, o painel avisa e mantém a verificação rápida.

As mesmas dicas também aparecem abaixo do rascunho de uma [carta de resposta](help:inbox-deadlines#inbox).
