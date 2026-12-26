---
title: Conversation
summary: Posez des questions sur vos courriers et documents, utilisez les options de la zone de message et posez des questions en marge.
keywords: conversation, chat, demander, question, réponse, message, envoyer, voix, microphone, image, sources, exporter, résumer, comparer des modèles, recherche web, question en marge, mémoriser
---

Interrogez StarkLLM sur vos documents avec vos propres mots. Chaque conversation appartient à un espace de travail et utilise ses documents.

## Poser une question {#ask}

1. Cliquez sur **Conversation** dans la barre latérale. Une nouvelle conversation propose des suggestions comme **Que veut de moi ce courrier ?**. Cliquez sur l'une d'elles ou tapez votre propre question.
2. Tapez dans la zone **Écrivez à StarkLLM ou déposez un fichier ici…** et appuyez sur `Enter` pour envoyer. `Shift+Enter` ou `Ctrl+Enter` crée une nouvelle ligne.
3. Pour parler plutôt qu'écrire, appuyez sur le microphone (**Enregistrer un message vocal**), parlez, puis appuyez sur **Arrêter**. Vos paroles sont transcrites dans la zone, sur ce PC.
4. Pendant la rédaction d'une réponse, appuyez sur **Arrêter la génération** pour l'interrompre.

Si une réponse prend trop de temps sur ce PC, elle n'est pas perdue : ce qui était déjà écrit reste, et StarkLLM dit dans votre langue que l'ordinateur était trop lent. Posez alors une question plus courte ou plus simple, ou appuyez sur **Ouvrir le hub de modèles StarkLLM** et choisissez un modèle plus rapide.

Sous une réponse, **Documents** ou **Base de connaissances** indique les fichiers utilisés. Cliquez dessus pour voir les passages et ouvrir la page. Les boutons sous un message permettent de **Copier dans le presse-papiers**, **Modifier le message**, **Régénérer la réponse**, **Mémoriser**, **Lire l'audio** ou **Enregistrer cette réponse en Word ou PDF**.

**Lire l'audio** lit la réponse dans la langue où elle est écrite. Si ce PC n'a pas de voix pour cette langue, StarkLLM l'indique sous la réponse et propose la voix avec sa taille, s'il en existe une. Toutes les voix se trouvent sous **Paramètres** > **Apparence et langue** > **Langues** ; vous pouvez aussi les y supprimer.

Les dates et les jours de la semaine d'une réponse sont vérifiés : si le modèle d'IA indique une date limite ou un jour de la semaine erroné, StarkLLM ajoute une ligne avec la bonne valeur. Lorsque vous demandez si vous devez payer un courrier ou un SMS collé qui présente des signes d'arnaque, la réponse commence par l'avertissement et ne reprend pas le numéro de compte ni le bénéficiaire qui y figurent.

Un contrat se trouve parmi vos documents ? Vous pouvez alors demander : « Jusqu'à quand puis-je résilier ? » Si le contrat exige un préavis avant sa fin, StarkLLM compte à rebours à partir de la date de fin écrite dans le contrat, et non à partir d'aujourd'hui. Si le contrat n'indique pas de date de fin claire, StarkLLM ne calcule aucun jour : veuillez alors consulter vous-même le contrat.

Si une réponse écrit un jour dans le calendrier persan et dans le calendrier grégorien et que les deux ne correspondent pas, StarkLLM omet la date grégorienne lorsque la date persane figure dans vos messages ou vos documents. Il ne modifie jamais la date persane.

StarkLLM calcule lui-même les dates et ne laisse pas ce travail au modèle d'IA : les jours entre deux dates, les jours restants jusqu'à une date, un délai comme « dans les 14 jours suivant la réception », les jours ouvrés et les dates du calendrier persan. Il ne connaît pas les jours fériés : ils comptent donc comme des jours ouvrés. Vérifiez une date importante dans le courrier.

Au-dessus de la conversation se trouvent **Questions en marge**, **Résumer cette conversation** et **Exporter la conversation**. Pointez l’un de ces boutons, ou atteignez-le avec `Tab`, pour lire ce qu’il fait. Pour renommer, épingler, déplacer ou supprimer une conversation, pointez-la dans la barre latérale.

Les boutons de la zone de message s'expliquent aussi eux-mêmes : pointez-en un, atteignez-le avec `Tab` ou, sur un écran tactile, appuyez longuement dessus, et un court texte dit ce qu'il fait.

Sous la zone de message, une ligne rappelle toujours que les réponses viennent d'une IA et peuvent contenir des erreurs.

À partir de trois questions, de petits points apparaissent à côté de la conversation, un par question. Placez le pointeur sur un point pour voir la question et le début de la réponse, et cliquez dessus pour y aller. Le bouton au-dessus des points, **Questions de cette discussion**, ouvre la liste de toutes les questions avec une recherche. Dans une fenêtre étroite, seul ce bouton est affiché.

## Dicter {#dictation}

La première fois, StarkLLM télécharge un modèle vocal, une seule fois (environ 150 Mo), et affiche la progression. Ensuite, vos paroles restent sur ce PC et Internet n'est plus nécessaire. Le modèle démarre pendant que vous parlez encore.

- Avant la première dictée, StarkLLM vous demande une seule fois quelles langues vous parlez. Les langues de l'application, de cet ordinateur avec ses claviers et de vos dernières conversations sont déjà cochées ; un clic suffit. Vous pouvez modifier ce choix dans **Paramètres** > **Apparence et langue** > **Langues**, sous **Langues que je parle**. S'il y en a plusieurs, des boutons proposent après chaque dictée le même enregistrement dans les autres.
- Les noms de l'espace de travail ouvert et de ses documents aident à bien écrire les noms. Ils restent sur ce PC.
- Sur un PC assez rapide, StarkLLM peut proposer un modèle vocal plus grand qui fait moins d'erreurs. Il n'est téléchargé que si vous acceptez ; sa taille est indiquée. Vous pouvez aussi choisir le modèle dans ces mêmes paramètres.
- Persan et arabe : le modèle vocal standard fait beaucoup d'erreurs dans ces langues. StarkLLM le dit avant la première dictée et en propose un meilleur. Sur un PC puissant, c'est le grand modèle : il fait le moins d'erreurs, mais la transcription prend plus de temps. Avec le modèle moyen, il reste beaucoup d'erreurs en persan.

## Retrouver quelque chose dans une conversation {#find}

Appuyez sur `Ctrl+F` et écrivez un mot dans **Rechercher dans cette conversation**. La recherche porte sur vos questions et sur les réponses ; les flèches mènent au **Résultat suivant** et au **Résultat précédent**, et `Esc` ferme la recherche.

Si vous êtes remonté dans la conversation, **Aller au plus récent** vous ramène à la fin.

Inutile d'attendre une longue réponse : dans l'application de bureau, une courte notification de votre ordinateur vous prévient quand une réponse qui a pris plus de 10 secondes est prête et que StarkLLM n'est pas au premier plan. Elle ne montre ni votre question ni la réponse. Vous pouvez la désactiver avec **Me prévenir quand une réponse est prête** dans **Paramètres** > **Réponses et modèle d'IA**.

## Options pour votre question {#options}

Le bouton **+** de la zone de message propose **Ajouter un fichier**, **Ajouter une image** et **Ajouter un modèle de prompt**. Vous pouvez aussi déposer des fichiers sur la fenêtre ou coller une capture d'écran dans la zone. Une image est transmise à un modèle de vision sur ce PC.

Deux petits interrupteurs dans la zone de message choisissent d'où vient la réponse :

- **Base de connaissances** : cherche aussi dans les dossiers de votre base de connaissances. Lorsqu'elle est activée, une petite roue dentée à côté indique les dossiers parcourus et vous permet de les choisir. Voir [Espaces de travail](help:workspaces#folders).
- **Recherche web** : votre question est envoyée à DuckDuckGo (ou, s'il ne répond pas, à Startpage, Mojeek ou Wikipédia). La recherche web et les tâches web sont désactivées tant que le sélecteur de confidentialité est sur **Hors ligne** ou **Confidentiel**. Voir [Sélecteur de confidentialité](help:privacy#levels). Les utilisateurs expérimentés peuvent employer [leur propre clé d'un service de recherche](help:models#web-search-key).

Sous **Modes**, le menu **+** propose aussi des façons de travailler. Un mode activé s'affiche comme une pastille de couleur dans la zone de message ; son **x** le désactive :

- **Tâche web** et **Terminal** : dans l'application de bureau sous Windows, StarkLLM travaille sur des sites web dans son propre navigateur, ou dans un dossier de projet que vous choisissez. Il vous demande avant d'acheter, de réserver ou d'envoyer quoi que ce soit, et avant chaque commande ou modification de fichier. Le **Terminal** n'apparaît dans le menu qu'après avoir activé **Afficher le terminal dans le menu +** dans **Paramètres** > **Confidentialité et autorisations**. Voir [Tâches web](help:web-tasks#start).
- **Comparer des modèles** : posez la même question à un second modèle sur ce PC. Vous choisissez ensuite **Garder la première réponse** ou **Garder la deuxième réponse**.

Si un fournisseur cloud est choisi dans les Paramètres, un avis indique quel service reçoit votre question.

## Ouvrir ou lire une page web {#open-page}

Écrivez par exemple « Ouvre starkllm.com » ou « Que dit starkllm.com ? », aussi à la voix (« stark l l m point com »).

1. La conversation affiche l'adresse et le bouton **Ouvrir starkllm.com**. Pour une question sur le contenu, il y a aussi **Lire starkllm.com et répondre**.
2. Rien n'est ouvert, lu ou envoyé avant votre clic. Sous Windows, la page s'ouvre dans la fenêtre de navigateur de StarkLLM ; sur un Mac, dans votre navigateur habituel.
3. Quand la page est ouverte dans la fenêtre de StarkLLM, **Utiliser cette page pour la réponse** répond à votre question à partir de ce que montre la fenêtre.

Si une recherche web ne donne rien, **Rechercher dans le navigateur** ouvre la recherche avec votre question. Si le service de recherche demande si vous êtes un humain, répondez-y dans cette fenêtre.

StarkLLM ne propose pas une adresse qui figure dans une lettre ressemblant à une arnaque. En mode **Hors ligne** et **Confidentiel**, aucune page n'est ouverte.

## Questions en marge {#side-question}

Une question en marge vous permet de poser une question sur un passage sans modifier la conversation.

1. Sélectionnez du texte dans une réponse ou dans un document ouvert.
2. Appuyez sur **Poser une question à ce sujet**, qui apparaît sous la sélection. Vous pouvez aussi appuyer sur le bouton **Questions en marge** au-dessus de la conversation.
3. Tapez une courte question et appuyez sur `Enter`.

La réponse est produite sur ce PC à partir du texte sélectionné et de la conversation affichée ; vos documents ne sont pas parcourus à nouveau. Les questions en marge sont conservées avec la conversation, et StarkLLM en prend connaissance avec votre message suivant. Appuyez sur `Esc` pour fermer le panneau.

> **Note :** Les réponses sont générées par une IA et peuvent contenir des erreurs. Vérifiez les détails importants dans le document original.

## Conversation temporaire {#temporary-chat}

StarkLLM ne garde une conversation temporaire que tant qu’elle est ouverte. Utilisez-la pour une question qui ne doit rien laisser dans votre liste de conversations ni dans votre mémoire.

1. Ouvrez une conversation nouvelle et vide. Sur la page d’accueil, activez **Conversation temporaire**. Une conversation qui contient déjà des messages ne peut pas être changée.
2. Posez votre question comme d’habitude. Une note au-dessus de la conversation indique : « Conversation temporaire : ni enregistrée, ni mémorisée. Elle disparaît à sa fermeture. »

Tant qu’elle est ouverte, la conversation n’apparaît ni dans la liste des conversations, ni dans la recherche, ni dans le tableau de bord, ni dans **Consulter les conversations précédentes**. Elle n’utilise pas votre mémoire, et rien d’elle ne devient une entrée de la mémoire ni une suggestion. Elle ne fait pas non plus partie d’une sauvegarde. Si une tâche web de cette conversation ouvre des pages web, elles ne sont pas inscrites dans l’historique du navigateur de StarkLLM.

La conversation se ferme quand vous ouvrez une autre conversation, en commencez une nouvelle, changez d’espace de travail ou fermez la fenêtre. StarkLLM supprime alors définitivement la conversation, avec ses messages et ses questions en marge. Elle ne va pas à la corbeille et ne peut pas être récupérée ; le texte que vous avez tapé sans l’envoyer n’est pas gardé non plus. Sa tâche web, s’il y en a une, s’arrête. Si StarkLLM a été fermé brutalement, la conversation est supprimée au prochain démarrage de StarkLLM. Une conversation temporaire ne peut pas être poursuivie dans une nouvelle conversation.

> **Note :** « Temporaire » ne concerne que ce que StarkLLM garde de cette conversation sur cet ordinateur. La question reçoit une réponse comme dans toute autre conversation : si vous avez choisi un service en ligne dans les paramètres, votre question lui est envoyée. Copiez ce que vous voulez garder avant de fermer la conversation.
