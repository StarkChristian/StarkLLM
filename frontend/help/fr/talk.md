---
title: Parler
summary: Parlez à StarkLLM et écoutez la réponse. La voix est une voix d'ordinateur et fonctionne sur votre ordinateur.
keywords: parler, voix, micro, lire à voix haute, réponse à voix haute, voix d'ordinateur, interrompre, toucher, barre d'espace, envoyer quand j'arrête de parler, mains libres, lire la suite
---

Avec **Parler**, vous parlez à StarkLLM et vous écoutez la réponse. Vous dites ce que vous voulez, StarkLLM l'écrit, répond dans la conversation et lit la réponse à voix haute pendant qu'elle s'écrit. La conversation est enregistrée comme un chat tapé.

## Avoir une conversation {#start}

1. Ouvrez une conversation et cliquez sur **Parler** (l'icône d'ondes sonores sous la zone de message). Le panneau Parler s'ouvre au-dessus de la zone de message.
2. Maintenez **Maintenir pour parler**, ou la barre d'espace tant que le bouton est sélectionné, et parlez. Le panneau indique qu'il écoute. Relâchez quand vous avez fini ; un appui beaucoup trop court est ignoré. Appuyer sur `Enter` sur le bouton, ou cliquer dessus avec un lecteur d’écran, revient à toucher : le premier appui commence, le second envoie. Tant que le micro est ouvert, le lecteur d’écran reste silencieux, afin que le micro ne l’entende pas.
3. StarkLLM écrit ce que vous avez dit, l'envoie et répond. La réponse s'affiche dans la conversation et est lue à voix haute.

Vous pouvez aussi ouvrir Parler avec `Ctrl+Shift+Space`. Sur Mac, utilisez `Cmd` au lieu de `Ctrl`. Si Parler est déjà ouvert, la touche remet le focus sur **Maintenir pour parler**. La touche figure dans [Recherche et raccourcis clavier](help:search#shortcuts) sous « Parler avec StarkLLM ».

Avant l’envoi, StarkLLM vous montre ce qu’il a écrit : « Envoi dans un instant : … » avec **Annuler**. Après environ une seconde et demie, le texte est envoyé. Appuyez sur **Annuler** ou sur `Esc` pour l’arrêter : rien n’est envoyé et le panneau indique « Non envoyé. » Si vous appuyez de nouveau sur le bouton pour parler, le texte est aussi abandonné. Si une réponse est encore en cours d’écriture, rien n’est envoyé non plus : reposez la question quand elle est terminée.

Un tour peut durer jusqu'à deux minutes. Avec **Afficher les mots pendant que je parle**, vous voyez vos mots pendant que vous parlez ; quand vous vous arrêtez, tout l'enregistrement est écrit une fois de plus, et c'est ce texte qui est envoyé. Au bout de 120 secondes, le tour se termine tout seul, comme si vous aviez relâché (ou touché), et ce que vous avez dit est envoyé. Si l'écriture est plus lente que votre parole, le panneau affiche « La transcription est plus lente que votre parole… ».

## Choisir le fonctionnement {#options}

Les options se trouvent derrière la roue dentée **Paramètres de la conversation vocale** de la barre Parler, et aussi dans **Paramètres** > **Apparence et langue** > **Langues** :

- **Toucher pour commencer et arrêter** : touchez une fois pour commencer et une fois pour envoyer, au lieu de maintenir. C'est utile si vous ne pouvez pas maintenir une touche.
- **Envoyer quand j’arrête de parler** : désactivée par défaut, et utilisable seulement avec **Toucher pour commencer et arrêter**. Quand elle est activée, StarkLLM envoie votre message dès qu'il entend que vous avez fini, sans second toucher. StarkLLM attend environ 1,2 seconde de silence avant d'envoyer, si bien qu'une courte respiration ne termine pas votre tour. Laissez-la désactivée si vous aimez faire des pauses en réfléchissant : vous décidez alors du moment de l'envoi. Si vous maintenez le bouton, le relâcher termine toujours votre tour.
- **Lire les réponses à voix haute** : activée par défaut. Désactivez-la pour recevoir les réponses seulement en texte.
- **Interrompre en parlant** : permet d'arrêter la voix en parlant. Utilisez un casque : sans casque, la voix peut s'interrompre elle-même. Elle n'est activée par défaut que là où l'ordinateur peut empêcher la voix de s'entendre elle-même. Pendant que la voix parle, StarkLLM garde le micro ouvert pour entendre que vous commencez à parler, et le panneau affiche « Micro activé ». Quand vous parlez pendant que la voix parle, votre tour se termine tout seul après environ 1,2 seconde de silence, car il n'y a pas de bouton à relâcher. Seul le volume est mesuré, et les 3 dernières secondes de son sont gardées en mémoire pour que vos premiers mots ne soient pas perdus quand vous interrompez. Elles ne sont gardées que pendant que Parler écoute, ne sont jamais enregistrées et sont effacées après chaque tour. Rien n'est écrit tant que vous ne parlez pas.
- **Toujours confirmer avant d’envoyer** : désactivé par défaut. Quand il est activé, le texte n’est pas envoyé après un instant. Le panneau demande « Est-ce correct ? … » et attend que vous appuyiez sur **Envoyer** ; le focus est déjà sur **Envoyer**, donc `Enter` l’envoie. **Annuler** ou `Esc` l’abandonne.
- **Afficher les mots pendant que je parle** : le même réglage que pour [dicter](help:chat#dictation).

## Vous savez toujours que c'est un ordinateur {#computer-voice}

La voix de StarkLLM est une voix d'ordinateur, et Parler le dit :

- Quand une session commence, la voix dit : « Bonjour, ici StarkLLM. Je suis une voix d’IA, pas une personne. Je fonctionne sur votre ordinateur. »
- Le panneau écrit pendant toute la session : « Vous parlez à un programme informatique (IA), pas à une personne. Votre voix reste sur cet ordinateur. » Si un service d'IA sur Internet peut produire les réponses (celui que vous avez choisi dans les Paramètres, un modèle cloud ou un modèle pour lequel StarkLLM ne peut pas savoir où il tourne), la voix dit au début que les réponses viennent d'un service d'IA en ligne. Chaque fois que vos paroles peuvent atteindre un endroit sur Internet, le panneau ajoute « Vos paroles sont envoyées à : … Les réponses viennent de là. » et nomme chacun de ces endroits : le service en ligne, « un service de recherche web » quand la **Recherche web** est activée, « les sites de la tâche web », « les outils que vous avez connectés » ou « un service d’IA qui peut être en ligne » là où StarkLLM ne peut pas le savoir.
- **Voix d'ordinateur** s'affiche chaque fois que la voix de StarkLLM parle.
- Après une pause d'environ dix minutes, ou après un passage de la fenêtre en arrière-plan, StarkLLM dit et écrit « C'est toujours StarkLLM, un programme informatique. » avant de reparler.
- Si vous demandez si vous parlez à une personne, StarkLLM est réglé pour répondre sincèrement : c'est un programme informatique.

Ces avis ne peuvent pas être désactivés.

## Arrêter {#stop}

- Appuyez sur `Échap` pour arrêter ce qui se passe : écouter, réfléchir ou parler. Appuyez de nouveau sur `Échap`, ou cliquez sur le **x**, pour fermer le panneau.
- Pendant que la voix parle, appuyez sur le bouton (**Interrompre et parler**) pour l'arrêter et parler aussitôt. Avec **Interrompre en parlant**, il suffit aussi de parler.
- En mode toucher, **Arrêter et envoyer** termine votre tour.
- Passer à une autre conversation arrête aussi Parler.

## Ce qui reste sur votre ordinateur {#privacy}

- Votre voix est transcrite sur cet ordinateur et n'est pas conservée. Le modèle vocal et la voix fonctionnent sur cet ordinateur.
- Les mots que vous avez dits sont du texte dans la conversation, comme un message tapé. Ils vont là où irait un message tapé : au modèle que vous avez choisi et, si vous avez choisi un fournisseur cloud dans les Paramètres, à ce service. Un avis indique lequel. Quand la **Recherche web** est activée, la question va au service de recherche ; avec une tâche web ou des outils connectés, elle peut aussi atteindre leurs sites et leurs outils. Le panneau nomme chacun de ces endroits.
- Si le modèle vocal fait beaucoup d'erreurs dans votre langue, le panneau le dit avant que vous parliez pour la première fois et propose un meilleur modèle : appuyez sur **Télécharger**. Il n'est téléchargé que si vous êtes d'accord, et le panneau montre où en est le téléchargement. La section [Dicter](help:chat#dictation) en dit plus. S'il n'y a pas encore de voix pour votre langue, la réponse est seulement écrite.
- Le modèle de reconnaissance vocale et la voix ne sont téléchargés que si vous êtes d’accord, et chaque fichier est vérifié avant d’être utilisé.

## Comment la réponse est lue {#reading}

StarkLLM lit la même réponse que celle écrite dans le chat. Il ne la raccourcit pas et ne la fait pas reformuler par le modèle d’IA. La réponse que vous entendez contient donc les mêmes informations que celle que vous voyez.

- Les montants, les dates, les références et les numéros de téléphone sont lus exactement comme ils sont écrits dans la réponse.
- Un numéro de compte (IBAN) est lu par groupes de quatre, pour que vous puissiez le noter.
- Un tableau est lu ligne par ligne : d’abord la première colonne, puis chaque valeur avec le nom de sa colonne.
- Les listes sont lues comme des phrases, sans les signes de mise en forme.
- Les liens et le code informatique ne sont pas lus. Ils restent dans le chat.

Une longue réponse est lue jusqu’à un bon endroit pour s’arrêter. StarkLLM demande alors **Voulez-vous que je lise la suite ?**, et le panneau affiche **Lire la suite**. Appuyez dessus pour entendre la suite de la réponse. Pour poser une autre question, maintenez plutôt le bouton. La réponse entière est toujours écrite dans le chat.

StarkLLM utilise sa propre voix pour la langue de la réponse quand elle se trouve sur cet ordinateur, sinon la voix de l’ordinateur. S’il n’y a pas de voix pour cette langue, la réponse reste écrite et le panneau le dit. Vous pouvez ajouter des voix dans **Paramètres** > **Apparence et langue** > **Langues**.

## Si quelque chose ne marche pas {#problems}

- Le panneau dit que StarkLLM n’a pas le droit d’utiliser le microphone : autorisez le microphone pour StarkLLM dans les paramètres de Windows (Confidentialité > Microphone) ou dans les Réglages Système du Mac (Confidentialité et sécurité > Microphone).
- Aucun microphone n’a été trouvé : branchez un microphone, puis réessayez.
- Rien n’a été entendu : parlez un peu plus près du microphone.
- Le micro n'a pas pu démarrer : un autre programme l'utilise peut-être. Fermez ce programme, puis réessayez. Si vous relâchez le bouton trop tôt, le panneau le signale : maintenez le bouton enfoncé pendant que vous parlez.
- Le modèle vocal n’est pas encore sur cet ordinateur : il est téléchargé une fois, la première fois que vous parlez alors que StarkLLM peut aller en ligne.
- Une réponse est encore en cours d’écriture : attendez qu’elle soit terminée, puis posez de nouveau votre question.
- Aucune réponse n’est venue : veuillez réessayer.
