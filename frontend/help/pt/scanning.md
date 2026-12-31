---
title: Digitalizar cartas
summary: Digitalize uma carta com um scanner da sua rede doméstica, deixe o scanner salvar em uma pasta ou fotografe-a com o celular, e obtenha páginas que se leem bem.
keywords: digitalizar, digitalização, scanner, escanear, digitalizar uma carta, scanner de rede, impressora, multifuncional, alimentador, vidro, frente e verso, dois lados, páginas, PDF, foto, celular, câmera, dpi, endereço, endereço IP
---

Há três maneiras de levar uma carta de papel para o StarkLLM. Todas terminam na **Caixa de entrada**, onde a carta é lida como qualquer outro documento.

1. **Escanear uma carta** na **Caixa de entrada**: um scanner da sua rede doméstica digitaliza direto no StarkLLM, sem instalar nenhum driver.
2. **Cartas de uma pasta**: o seu scanner, ou o aplicativo dele, salva em uma pasta, e o StarkLLM recolhe as cartas de lá.
3. **Uma foto com o celular**: o aplicativo StarkLLM para Android envia a foto para este computador.

## Digitalizar com o botão de escanear {#scan}

Muitos scanners de rede e impressoras multifuncionais dos últimos dez anos conseguem digitalizar direto no StarkLLM. O scanner e este computador precisam estar na mesma rede doméstica, e o modo de privacidade precisa estar em **Conectado**.

1. Abra a **Caixa de entrada** e escolha **Escanear uma carta**.
2. O StarkLLM procura scanners na sua rede doméstica por alguns segundos. Escolha o seu na lista. Na primeira vez, um scanner encontrado na rede é adicionado à lista para as próximas vezes.
3. Em **Onde está a carta?** escolha **No vidro** ou **No alimentador**. Com o alimentador, você pode marcar **Frente e verso** se o seu scanner conseguir digitalizar os dois lados. Escolha **Cinza (melhor para ler)** ou **Colorido** e o **Espaço de trabalho** que vai receber a carta.
4. Coloque a carta como a janela indica e escolha **Escanear**. As páginas aparecem como imagens pequenas.
5. Confira as páginas. **Girar** gira uma página, **Mover para antes** e **Mover para depois** mudam a ordem, **Remover** tira uma página. **Escanear mais páginas** acrescenta as páginas seguintes à mesma carta.
6. Escolha **Adicionar à caixa de entrada**. Todas as páginas viram um único PDF, e o StarkLLM começa a lê-lo.

Se você fechar a janela antes de **Adicionar à caixa de entrada**, as páginas são descartadas. Nada é guardado de uma digitalização não concluída.

### Se nenhum scanner for encontrado {#find}

Alguns scanners não respondem à busca, ou a rede doméstica não a repassa. Nesse caso, digite o endereço do scanner em **Endereço do scanner, por exemplo 192.168.1.40** e escolha **Adicionar scanner**. O endereço aparece no visor do scanner ou na página de rede dele, ou na lista de dispositivos do roteador da sua casa. Se o seu scanner usar outra porta, acrescente-a depois de dois-pontos, por exemplo `192.168.1.40:8080`.

Confira também se o scanner está ligado e conectado à mesma rede que este computador, e se não é uma rede de convidados. Se o seu scanner não consegue digitalizar pela rede, use [Cartas de uma pasta](help:letters-in#folder).

Somente o administrador deste StarkLLM (a primeira conta) pode adicionar um scanner ou removê-lo da lista com **Remover scanner** (a lixeira ao lado do nome). Todos podem digitalizar com um scanner que está na lista.

### Mensagens do scanner {#messages}

- **O alimentador está vazio**: coloque as páginas no alimentador e escolha **Escanear** novamente.
- **Papel atolado no scanner** ou **A tampa ou o alimentador do scanner está aberto**: desfaça o atolamento ou feche a tampa no próprio scanner e digitalize novamente.
- **O scanner está ocupado**: outra pessoa está digitalizando ou imprimindo. Espere um pouco.
- **O scanner não responde**: ele pode estar desligado, em repouso ou em outra rede. Ative-o e tente novamente.
- **O scanner se identifica de forma diferente de antes**: se você trocou o scanner ou o restaurou, remova-o da lista e adicione-o novamente. Se não fez isso, pergunte a quem cuida da sua rede antes de continuar.

> **Observação:** O botão de escanear fala somente com o scanner da sua rede doméstica. As suas páginas vão do scanner para este computador e para mais nenhum lugar. O StarkLLM recusa endereços da internet. Em **Offline** e **Confidencial**, o botão de escanear fica desligado; mude para **Conectado** para usá-lo.

## Digitalizar para uma pasta {#folder}

Quase todo scanner consegue salvar em uma pasta, pelos próprios botões (“digitalizar para pasta” ou “digitalizar para PC”) ou com o programa ou aplicativo que acompanha o aparelho. Configure-o para salvar arquivos PDF em uma pasta deste computador, depois abra **Configurações** > **Documentos e cartas** > **Cartas de uma pasta** e adicione essa pasta. Cada nova digitalização nela aparece sozinha na **Caixa de entrada**. Veja [Cartas de uma pasta](help:letters-in#folder).

## Fotografar uma carta com o celular {#phone}

Com o aplicativo StarkLLM para Android pareado com este computador, você pode fotografar uma carta e enviá-la. O computador lê a foto; veja [Enviar uma foto ou um documento](help:phone#phone).

## Páginas que se leem bem {#tips}

O StarkLLM lê cada palavra neste computador. Quanto melhor a página, menos erros em nomes, valores e datas.

- Digitalize em cinza a 300 dpi. A cor só é necessária para formulários coloridos; ela deixa o arquivo maior sem melhorar a leitura.
- Digitalize a página inteira com uma pequena margem branca, bem esticada, sem dobra sobre o texto.
- Uma carta por digitalização. Uma carta com várias páginas não é problema: digitalize todas as páginas juntas.
- Para uma foto: luz do dia vinda de lado, sem flash, o celular segurado reto acima da página e a página sobre uma mesa escura, para que as bordas fiquem nítidas.

Cartas em árabe e persa são lidas com menos precisão do que as em inglês e alemão. Compare nomes, valores e datas com a carta de papel, como explica [Leitura de fotos e documentos digitalizados](help:letters-in#ocr).
