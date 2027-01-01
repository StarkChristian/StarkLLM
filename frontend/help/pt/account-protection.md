---
title: Conta e proteção
summary: Altere sua senha e tranque seus documentos e chats neste computador com a Proteção, uma chave de recuperação e uma frase secreta opcional.
keywords: conta, senha, alterar senha, nome de usuário, proteção, criptografia, trancar, destrancar, bloquear, chave de recuperação, frase secreta, BitLocker, segurança, notebook perdido
---

Sua conta é o meio pelo qual você entra no StarkLLM. A **Proteção** tranca seus documentos e o texto que o StarkLLM guarda sobre eles, para que alguém que copie os arquivos deste computador veja apenas dados embaralhados.

## Sua conta {#account}

Abra **Configurações** > **Conta**.

- **Nome de usuário** mostra o nome com que você entrou. Ele não pode ser alterado depois do cadastro.
- Para alterar a senha, digite a **Senha atual**, depois a **Nova senha** duas vezes, e clique em **Alterar senha**. A nova senha precisa ter pelo menos 6 caracteres.

## Proteja seus dados {#protection}

Abra **Configurações** > **Proteção e backup** > **Proteção**. A proteção precisa do aplicativo para desktop, e só o administrador deste StarkLLM pode alterá-la. A chave fica guardada no repositório de chaves do Windows da sua conta, então você não precisa digitar uma senha todos os dias.

### Ativar a proteção

1. Clique em **Ativar a proteção**.
2. O StarkLLM mostra **Sua chave de recuperação** uma única vez. Anote-a ou copie-a e guarde-a longe deste computador. Ela é a única forma de voltar a ter acesso se você reinstalar o Windows ou mudar para um computador novo.
3. Marque **Anotei a chave de recuperação e vou guardá-la em um lugar seguro** e clique em **Continuar**.
4. Em **Verificar antes de ativar**, o StarkLLM informa quantos documentos e textos serão trancados. Clique em **Trancar tudo agora**.
5. Mantenha o StarkLLM aberto enquanto ele trabalha. Se ele parar, inicie-o de novo: nada se perde, e você pode continuar.

Antes de trancar, o StarkLLM guarda uma **Cópia de segurança** dos dados. Depois de verificar que seus chats e documentos abrem, clique em **Excluir a cópia de segurança**.

A seção **O que isso significa para você** lista o que está protegido e o que não está. Os arquivos da pasta da sua Base de conhecimento, por exemplo, são seus próprios arquivos e ficam como estão.

### Mais opções

- **Frase secreta de inicialização**: o StarkLLM pode pedir uma frase secreta (pelo menos 12 caracteres) toda vez que é iniciado. Assim, alguém que use sua conta do Windows aberta também precisa da frase secreta. Ela nunca é salva; se você a esquecer, sua chave de recuperação abre o StarkLLM.
- **Índice de pesquisa trancado**: **Trancar o índice de pesquisa** também oculta os dados de pesquisa e os nomes de arquivos guardados com eles. Isso exige mais memória enquanto o StarkLLM está em execução.
- **Criptografia de unidade do Windows (também recomendada)**: ative o BitLocker ou a Criptografia do dispositivo nas Configurações do Windows. Ela cobre o que o StarkLLM não consegue cobrir, como nomes de arquivos e os próprios programas.

### Destrancar o StarkLLM

Se **Proteção** mostrar **Trancado**, clique em **Destrancar com o repositório de chaves do Windows**. Se você definiu uma frase secreta de inicialização, digite-a e clique em **Destrancar com a frase secreta**. Em um computador novo ou em uma nova conta do Windows, digite sua chave de recuperação e clique em **Destrancar com a chave de recuperação**.

> **Observação:** Sem a chave de recuperação e sem sua conta do Windows, ninguém consegue abrir os documentos protegidos.

**Desativar a proteção** grava seus documentos e chats de volta como arquivos e texto comuns.

## Trancar o StarkLLM com Windows Hello {#app-lock}

No aplicativo para computador você pode trancar o próprio StarkLLM, para que seus chats e documentos fiquem ocultos quando outra pessoa se sentar ao seu computador. Vem desativado.

1. Abra **Configurações** > **Proteção e backup** > **Proteção**.
2. Ative **Bloquear o StarkLLM com o Windows Hello**. O Windows Hello abre e pede que você confirme. Para desativar também é preciso confirmar.
3. Em **Bloquear de novo depois de** escolha **1 minuto**, **5 minutos**, **15 minutos** ou **1 hora**.

O StarkLLM pede o Windows Hello ao iniciar e depois que você esteve ausente: quando você não usou o computador pelo tempo escolhido ou a janela estava minimizada ou fechada. Quando o computador é bloqueado ou entra em suspensão, o StarkLLM tranca na hora. Até você confirmar, o StarkLLM fica trancado; o botão da página de bloqueio pede de novo.

Enquanto o StarkLLM está trancado, uma página com o título “O StarkLLM está bloqueado” cobre a janela inteira: “Suas conversas e documentos ficam ocultos até você desbloquear.” Toque em **Desbloquear com Windows Hello** para continuar. O aplicativo continua funcionando sob a página e nada do que você digitou se perde. O celular pareado não pode usar o StarkLLM nesse tempo: ele avisa que o StarkLLM no computador está trancado e que você o destranca lá, e guarda uma pergunta que está esperando.

O StarkLLM nunca guarda seu PIN, sua senha ou sua impressão digital; quem pergunta é o Windows Hello. Se o Windows Hello não está configurado neste computador, o ajuste diz como configurar e fica desativado. Este bloqueio oculta o StarkLLM e deixa o celular de fora; ele não criptografa nada. A criptografia dos seus dados é a **Proteção** descrita acima. Se o Windows Hello parar de funcionar enquanto o StarkLLM está bloqueado, bloqueie o computador (tecla Windows + L) e entre no Windows novamente: o StarkLLM abre.
