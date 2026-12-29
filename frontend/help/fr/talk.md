---
title: Parler
summary: Posez votre question à voix haute et écoutez la réponse, avec chaque montant, chaque date et chaque numéro de compte lus tels qu’ils sont écrits.
keywords: parler, voix, microphone, écouter, entendre, lire à voix haute, conversation, casque, mains libres, lire la suite
---

En mode Parler, vous posez votre question avec votre voix et StarkLLM vous lit la réponse. C’est la même réponse que si vous l’aviez tapée, et elle est enregistrée dans le chat comme une question tapée.

## Commencer à parler {#start}

1. Ouvrez un chat et appuyez sur **Parler** dans la zone de message, ou appuyez sur `Ctrl+Maj+Espace` (sur Mac `Cmd+Maj+Espace`) depuis n’importe quel endroit de la fenêtre.
2. Maintenez **Maintenir pour parler** (ou la barre d’espace) et dites votre question. Le bouton indique alors **Relâcher pour envoyer**.
3. Relâchez. Vos mots sont écrits sur cet ordinateur et affichés un instant avant d’être envoyés. Appuyez sur **Annuler** ou `Échap` s’ils ne correspondent pas à ce que vous vouliez dire.
4. StarkLLM répond dans le chat et vous lit la réponse.

Pour la question suivante, maintenez de nouveau le bouton. Le maintenir pendant la lecture de la réponse arrête la voix : le bouton indique alors **Interrompre et parler**. `Échap` arrête ce qui est en cours. Quand rien n’est en cours, `Échap` ou **Fermer** quitte le mode Parler.

## Les choix dans le panneau {#options}

- **Toucher pour commencer et arrêter** : appuyez une fois pour commencer et une seconde fois pour envoyer, au lieu de maintenir le bouton.
- **Envoyer quand j’arrête de parler** : seulement avec **Toucher pour commencer et arrêter**. Votre question est envoyée quand vous faites une pause.
- **Toujours confirmer avant d’envoyer** : vos mots attendent dans le panneau jusqu’à ce que vous appuyiez sur **Envoyer**.
- **Lire les réponses à voix haute** : désactivez-le pour recevoir les réponses seulement en texte.
- **Interrompre en parlant** : parler pendant la lecture de la réponse arrête la voix. Utilisez un casque pour cela. Sans casque, le microphone peut entendre la voix elle-même et arrêter la réponse.
- **Afficher les mots pendant que je parle** : vos mots apparaissent dans le panneau pendant que vous parlez encore.

## Comment la réponse est lue {#reading}

StarkLLM lit la même réponse que celle écrite dans le chat. Il ne la raccourcit pas et ne la fait pas reformuler par le modèle d’IA. La réponse que vous entendez contient donc les mêmes informations que celle que vous voyez.

- Les montants, les dates, les références et les numéros de téléphone sont lus exactement comme ils sont écrits dans la réponse.
- Un numéro de compte (IBAN) est lu par groupes de quatre, pour que vous puissiez le noter.
- Un tableau est lu ligne par ligne : d’abord la première colonne, puis chaque valeur avec le nom de sa colonne.
- Les listes sont lues comme des phrases, sans les signes de mise en forme.
- Les liens et le code informatique ne sont pas lus. Ils restent dans le chat.

Une longue réponse est lue jusqu’à un bon endroit pour s’arrêter. StarkLLM demande alors **Voulez-vous que je lise la suite ?**, et le panneau affiche **Lire la suite**. Appuyez dessus pour entendre la suite de la réponse. Pour poser une autre question, maintenez plutôt le bouton. La réponse entière est toujours écrite dans le chat.

StarkLLM utilise sa propre voix pour la langue de la réponse quand elle se trouve sur cet ordinateur, sinon la voix de l’ordinateur. S’il n’y a pas de voix pour cette langue, la réponse reste écrite et le panneau le dit. Vous pouvez ajouter des voix dans **Paramètres** > **Apparence et langue** > **Langues**.

## Votre voix et l’avis sur l’IA {#privacy}

Votre voix est écrite sur cet ordinateur et n’est pas conservée. La conversation est enregistrée comme un chat tapé. Quand vous commencez à parler, StarkLLM dit que vous parlez à une IA et non à une personne. Quand vos mots peuvent quitter cet ordinateur, par exemple vers un service d’IA en ligne, un service de recherche sur le web ou des outils que vous avez connectés, le panneau le dit.

## Si quelque chose ne marche pas {#problems}

- Le panneau dit que StarkLLM n’a pas le droit d’utiliser le microphone : autorisez le microphone pour StarkLLM dans les paramètres de Windows (Confidentialité > Microphone) ou dans les Réglages Système du Mac (Confidentialité et sécurité > Microphone).
- Aucun microphone n’a été trouvé : branchez un microphone, puis réessayez.
- Rien n’a été entendu : parlez un peu plus près du microphone.
- Le modèle vocal n’est pas encore sur cet ordinateur : il est téléchargé une fois, la première fois que vous parlez alors que StarkLLM peut aller en ligne.
- Une réponse est encore en cours d’écriture : attendez qu’elle soit terminée, puis posez de nouveau votre question.
- Aucune réponse n’est venue : veuillez réessayer.
