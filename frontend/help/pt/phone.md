---
title: Usar o StarkLLM pelo celular
summary: Pareie o aplicativo StarkLLM para Android com este computador para fazer perguntas sobre seus documentos e enviar fotos de cartas, em casa ou fora.
keywords: celular, telefone, android, smartphone, aplicativo, parear, código QR, rede doméstica, wifi, fora de casa, relay, foto, câmera, companheiro
---

Com o aplicativo StarkLLM para Android, você pode fazer perguntas sobre seus documentos e enviar fotos de cartas pelo celular. Seus documentos e o modelo de IA ficam neste computador: o celular se conecta a ele, de forma criptografada, e só depois de pareado. A conexão com o celular é configurada no aplicativo para desktop, em **Configurações** > **Celular**.

## Parear o celular {#phone}

1. Instale o aplicativo StarkLLM no seu celular Android. Por enquanto, o aplicativo está em um teste fechado no Google Play; a página **Celular** explica como participar.
2. Conecte o celular à mesma rede Wi-Fi deste computador.
3. No computador, abra **Configurações** > **Celular**. Ao lado de **Permitir um celular na rede doméstica**, clique em **Ativar**. Se o Windows perguntar se o StarkLLM pode ser acessado pela rede, permita somente para redes privadas (a da sua casa).
4. Em **Parear um celular**, clique em **Mostrar código QR** e leia o código com o aplicativo StarkLLM. O código funciona uma única vez e só por pouco tempo; se tiver expirado, mostre um novo.
5. O celular e o computador agora mostram os mesmos seis dígitos. Se forem iguais, clique em **Permitir** no computador. Um celular só é pareado depois que você permite, e **Não permitir** o recusa. Se você não fizer nada por dois minutos, o pareamento é interrompido.

Mostre o código QR somente para o seu próprio celular: quem o ler pode usar o StarkLLM a partir da sua rede doméstica. É possível parear até dez celulares.

### Se o celular não lê o código {#qr-tips}

- Segure o celular parado, com o código inteiro na imagem, nem perto nem longe demais.
- Uma tela muito clara pode apagar o código. Diminua um pouco o brilho da tela do computador.
- O código no computador é grande e tem uma borda branca. Deixe a borda livre: não a cubra e não deixe a janela tão estreita que o código fique pequeno.
- Depois de uns dez segundos sem resultado, o app também sugere isso. Você também pode fechar a câmera e tocar em **Colar link**. No computador, **Copiar link** embaixo do código dá o mesmo link que o código. Ele funciona uma vez só, como o código, então use-o só para o seu próprio celular.
- Se o computador não aceitou o celular, o app avisa. Toque em **Ler de novo** para abrir a câmera outra vez. Se o código expirou, mostre um novo no computador.
- A câmera só abre quando você toca no botão para ler o código, não sozinha.

### O que um celular pode fazer

Cada celular pareado aparece em **Celulares pareados**. Em **Este celular pode:**, escolha:

- **Só perguntar**: lê espaços de trabalho, chats, a caixa de entrada e os prazos, e faz perguntas. Não altera nada.
- **Perguntar e enviar documentos**: também envia fotos e documentos, exclui chats e marca prazos como concluídos.
- **Perguntar, enviar e gerenciar este computador**: também inicia um backup e pode deixar o StarkLLM totalmente offline. Antes, o celular pede a sua impressão digital.

**Remover** desconecta um celular na hora. Ele não consegue mais acessar o StarkLLM até que você o pareie de novo.

### Enviar uma foto ou um documento

O celular envia um documento ou uma foto para este computador, e o computador faz a leitura. O aplicativo informa como foi:

- Quando o computador conseguiu ler: “O computador leu o arquivo. Agora você pode fazer perguntas sobre ele.”
- Quando o computador não consegue ler: “O computador não consegue ler este arquivo.” Essa mensagem fica na tela até você fechá-la, porque nenhuma pergunta vai encontrar esse documento.
- Um arquivo com mais de 100 MB não é enviado. O aplicativo avisa na hora: “Este arquivo tem mais de 100 MB, por isso o computador não o aceita.”
- Em um chat, um documento que você anexa aparece como uma pequena etiqueta com o nome dele acima da caixa de mensagem, até chegar a resposta à sua próxima pergunta. O documento vai junto com essa pergunta, então o computador olha para ele primeiro.

As fotos são lidas no computador, nos idiomas definidos em [Leitura de fotos e documentos digitalizados](help:letters-in#ocr). Quando os números de uma resposta podem vir de uma foto ou de um documento digitalizado, o aplicativo mostra uma linha sob a primeira resposta sobre ele e na página com as fontes: “Lido de uma imagem: confira valores, datas e números com o original.”

### Prazos e lembretes no celular

O celular mostra os prazos que o computador encontrou. Ele também guarda os prazos dos próximos 30 dias, para que os lembretes cheguem mesmo com o computador desligado. **Resolvido** no celular marca o prazo como resolvido também no computador, para um celular que pode enviar documentos. No aplicativo, em **Lembretes de prazos**, você pode ativar os lembretes. Quando o celular está em casa, ele consulta o computador a cada poucas horas. Quando o computador está desligado, os lembretes chegam assim mesmo, a partir da lista que o celular leu por último. Nenhuma conta na nuvem é usada.

### Fora de casa

Quando a conexão com o celular está ativada, você também pode ativar **Celulares fora de casa**. Depois, marque **Também fora de casa (diretamente ou pelo relay)** para cada celular que puder usar esse recurso. O celular passa então a acessar este computador a partir de outras redes: diretamente, quando as redes permitem, ou, caso contrário, pelo relay do StarkLLM. A conexão continua criptografada do celular até este computador; o relay só repassa dados criptografados e nunca vê uma pergunta, uma resposta ou um documento.

Aparecem mais duas opções: **Tentar primeiro uma conexão direta (mais rápida; o relay continua como alternativa)** e **Abrir uma porta no roteador para conexões diretas (UPnP / NAT-PMP)**, que fica desativada a menos que você a ative.

### Quando o celular não consegue se conectar

- O celular só acessa o StarkLLM enquanto este computador está ligado e o StarkLLM está em execução.
- Nos modos de privacidade Offline e Confidencial, a conexão com o celular fica fechada. Volte para **Conectado** para usá-la de novo. Veja [Modo de privacidade](help:privacy).
- Clique em **Desativar** ao lado de **Permitir um celular na rede doméstica** para fechar a conexão para todos os celulares.
- Um aplicativo aberto percebe em cerca de 15 segundos quando o computador sumiu, quando voltou ou quando removeu o celular. Se o computador removeu o celular, o aplicativo avisa que ele não está mais pareado, e você o pareia de novo.
