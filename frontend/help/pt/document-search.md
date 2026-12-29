---
title: Configurações da pesquisa nos documentos
summary: Ajuste como o StarkLLM encontra os trechos certos nos seus documentos e adicione o reordenador opcional para obter melhores resultados de pesquisa.
keywords: pesquisa nos documentos, configurações de pesquisa, recuperação, RAG, pesquisa híbrida, pesquisa por palavras-chave, reformulação da pergunta, compressão de contexto, reranker, trechos, respostas melhores, reordenador
---

Antes de o StarkLLM responder a uma pergunta sobre seus documentos, ele pesquisa neles os trechos que melhor se encaixam e os entrega ao modelo de IA. Esta página permite ajustar essa pesquisa. As configurações padrão servem para a maioria das pessoas.

## Configurações de pesquisa {#rag}

Abra **Configurações** > **Documentos e cartas** > **Pesquisa nos documentos**. Abra a parte **Para especialistas**. Todos os interruptores ficam ativados até você mudá-los:

- **Pesquisar por palavras e por significado**: combina uma pesquisa por significado com uma pesquisa pelas suas palavras exatas. Isso ajuda com nomes, números e palavras raras.
- **Reformular a pergunta com outras palavras**: o modelo de IA escreve algumas outras versões da sua pergunta, para que trechos com outra redação também sejam encontrados. Isso leva um pouco mais de tempo. Não é usado enquanto a pesquisa na web está ativada.
- **Omitir frases repetidas**: remove frases que aparecem mais de uma vez nos trechos encontrados, antes que eles sigam para o modelo de IA.

Uma alteração vale na hora. Essas configurações ficam guardadas neste computador e valem para as suas próximas perguntas.

Se as respostas demorarem em um computador mais antigo, experimente desativar **Reformular a pergunta com outras palavras**. Se as respostas deixarem de fora fatos que estão nos seus documentos, verifique se **Pesquisar por palavras e por significado** está ativado.

## O reordenador {#reranker}

No topo da página fica **Pesquisa melhor com um reordenador (opcional)**. Um reordenador é uma segunda etapa de pesquisa neste computador: um modelo pequeno que entende muitos idiomas lê os melhores trechos junto com sua pergunta e coloca os mais adequados em primeiro lugar.

1. Escolha **Baixar** (o botão mostra o tamanho). Isso é necessário uma única vez e só funciona enquanto o [modo de privacidade](help:privacy#levels) estiver em Conectado.
2. Quando estiver pronto, a página mostra **Instalado e em uso** e quanto tempo levou a última pesquisa.

Depois do download, o reordenador funciona totalmente offline, e nada sobre você ou seus documentos é enviado. Sem ele, a pesquisa funciona exatamente como antes.

Se no momento o computador estiver lento demais para o reordenador, o StarkLLM pesquisa sem ele e tenta de novo mais tarde. Se não for possível iniciá-lo, a página informa isso: escolha **Remover** e baixe-o de novo. **Remover** também o exclui se você não quiser mais usá-lo.

> **Observação:** O reordenador é compartilhado por todas as contas deste computador. Só o dono do computador (uma conta de administrador) pode baixá-lo ou removê-lo.

Para saber quais pastas são pesquisadas, veja [Base de conhecimento](help:knowledge-base#kb).
