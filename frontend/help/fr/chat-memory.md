---
title: Longues conversations et mémoire de la conversation
summary: Voir quelle part de la mémoire de l’IA une conversation occupe, résumer une longue conversation et choisir quand StarkLLM le fait de lui-même.
keywords: jetons, tokens, contexte, taille du contexte, mémoire de la conversation, longue conversation, résumé, résumer, compresser, oublier, jauge, réglages de la conversation
---

Un modèle d’IA ne peut lire qu’une quantité limitée de texte à la fois : sa taille de contexte, comptée en jetons (environ trois quarts de mot chacun). Votre question, les instructions, les passages de vos documents et la conversation jusqu’ici doivent y tenir.

## La jauge de mémoire {#meter}

Sous le modèle d’IA, dans la barre latérale, une petite barre montre quelle part de la taille de contexte du modèle actuel la conversation a occupée lors de la dernière réponse, par exemple « 6.2k / 16k · 38 % ». Survolez-la pour voir ce qui la remplit : historique de la conversation, documents, résumé de la conversation et instructions. Cliquez dessus pour ouvrir le résumé de la conversation.

## Le résumé d’une longue conversation {#summary}

Quand la mémoire se remplit, StarkLLM écrit pour l’IA un court résumé de la partie la plus ancienne : ce que vous lui avez demandé de respecter, les informations que vous avez données, les objectifs, les décisions, les documents et les questions ouvertes. Vos messages restent dans la conversation ; seul ce que lit l’IA change. Une ligne dans la conversation montre où le résumé s’arrête.

- Sous une réponse, choisissez **Tout résumer jusqu’ici** pour le faire vous-même.
- Dans la fenêtre du résumé, vous pouvez le lire et le corriger, revenir en arrière avec **Annuler le résumé** ou choisir **Commencer une nouvelle conversation avec ce résumé**.

StarkLLM compare les chiffres et les dates du résumé avec vos messages. « (?) » après un chiffre signifie qu'il n'y a pas été trouvé : veuillez le vérifier. Si un message de la conversation ressemblait à une arnaque, le résumé le garde sous **Avertissements**. Un résumé peut malgré tout oublier quelque chose : épinglez donc ce qui est important.

Vous travaillez à un discours ou à une lettre dans une longue conversation ? Écrivez : « Montre-moi le discours entier tel qu’il est ». StarkLLM affiche alors la version la plus récente mot pour mot, telle qu'elle figure dans la conversation ; l'IA ne la réécrit pas. Les modifications que vous avez demandées et qui manquent encore sont indiquées en dessous. Cela fonctionne si la conversation contient au moins deux versions du texte, si l'espace de travail ne contient aucun document et si vous ne demandez rien d'autre. Sinon, c'est l'IA qui répond, et le texte peut différer : comparez-le avec la version précédente.

## Épingler ce qui doit rester {#pins}

Certaines choses doivent parvenir mot pour mot à l’IA, comme une clause de contrat ou une adresse exacte. Choisissez l’épingle sous un message : il reste alors entier dans ce que lit l’IA, même dans une très longue conversation. Dans la fenêtre du résumé, vous voyez les messages épinglés, pouvez les détacher et épingler un document de l’espace de travail : l’IA en est informée à chaque question et ses passages sont privilégiés lors de la recherche. Une conversation peut compter jusqu’à 10 messages et 5 documents épinglés.

## Réglages des conversations {#settings}

Ouvrez **Paramètres** > **Réponses et modèle d'IA**. Vous y choisissez s'il faut **Résumer automatiquement les longues conversations**. Les autres choix se trouvent dans la partie **Pour les experts** :

- **Quand un long chat est résumé** : à quel point la mémoire doit être remplie (75 % par défaut).
- **Dernières questions gardées mot pour mot** : ce nombre de questions, avec leurs réponses, n'est jamais résumé (3 par défaut).
- **Combien l'IA lit à la fois** : la taille du contexte du modèle actuel. StarkLLM ne dépasse jamais ce que cet ordinateur permet pour lui. Plus grand : l'IA lit davantage en une fois, mais demande plus de mémoire et répond plus lentement.
