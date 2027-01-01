---
title: Conversation
summary: Posez des questions sur vos courriers et documents, utilisez les options de la zone de message et posez des questions en marge.
keywords: conversation, chat, demander, question, réponse, message, envoyer, voix, microphone, image, sources, exporter, résumer, comparer des modèles, recherche web, question en marge, mémoriser
---

Interrogez StarkLLM sur vos documents avec vos propres mots. Chaque conversation appartient à un espace de travail et utilise ses documents.

## Poser une question {#ask}

1. Cliquez sur **Conversation** dans la barre latérale. Une nouvelle conversation propose des suggestions comme **Que veut de moi ce courrier ?**. Cliquez sur l'une d'elles ou tapez votre propre question.
2. Tapez dans la zone **Écrivez à StarkLLM ou déposez un fichier ici…** et appuyez sur `Enter` pour envoyer. `Shift+Enter` ou `Ctrl+Enter` crée une nouvelle ligne.
3. Pour parler plutôt qu'écrire, appuyez sur le microphone (**Enregistrer un message vocal**), parlez, puis appuyez sur **Arrêter**. Vos paroles sont transcrites dans la zone, sur cet ordinateur.
4. Pendant la rédaction d'une réponse, appuyez sur **Arrêter la génération** pour l'interrompre.

Si une réponse prend trop de temps sur cet ordinateur, elle n'est pas perdue : ce qui était déjà écrit reste, et StarkLLM dit dans votre langue que l'ordinateur était trop lent. Posez alors une question plus courte ou plus simple, ou appuyez sur **Ouvrir le hub de modèles StarkLLM** et choisissez un modèle plus rapide.

Sous une réponse, **Documents** ou **Base de connaissances** indique les fichiers utilisés. Cliquez dessus pour voir les passages et ouvrir la page. Les boutons sous un message permettent de **Copier dans le presse-papiers**, **Modifier le message**, **Régénérer la réponse**, **Mémoriser**, **Lire l'audio** ou **Enregistrer cette réponse en Word ou PDF**.

**Lire l'audio** lit la réponse dans la langue où elle est écrite. Si cet ordinateur n'a pas de voix pour cette langue, StarkLLM l'indique sous la réponse et propose la voix avec sa taille, s'il en existe une. Toutes les voix se trouvent sous **Paramètres** > **Apparence et langue** > **Langues** ; vous pouvez aussi les y supprimer.

Les dates et les jours de la semaine d'une réponse sont vérifiés : si le modèle d'IA indique une date limite ou un jour de la semaine erroné, StarkLLM ajoute une ligne avec la bonne valeur. Lorsque vous demandez si vous devez payer un courrier ou un SMS collé qui présente des signes d'arnaque, la réponse commence par l'avertissement et ne reprend pas le numéro de compte ni le bénéficiaire qui y figurent. Quand vous posez une question sur un document qui présente des signes d'arnaque, par exemple pour savoir s'il faut saisir les données de votre carte sur sa page, la réponse ne vous conseille pas de faire ce que demande le document : StarkLLM met une mise en garde à la place d'un tel conseil.

Un contrat se trouve parmi vos documents ? Vous pouvez alors demander : « Jusqu'à quand puis-je résilier ? » Si le contrat exige un préavis avant sa fin, StarkLLM compte à rebours à partir de la date de fin écrite dans le contrat, et non à partir d'aujourd'hui. Si le contrat n'indique pas de date de fin claire, StarkLLM ne calcule aucun jour : veuillez alors consulter vous-même le contrat.

Si une réponse écrit un jour dans le calendrier persan et dans le calendrier grégorien, les deux désignent le même jour. Lorsque le jour grégorien vient de vos documents, de votre message ou d'une date que StarkLLM a calculée pour cette question, le jour persan écrit à côté est celui qui lui correspond ; la date grégorienne reste telle quelle. Lorsque le jour persan vient de vos messages ou de vos documents et que le jour grégorien à côté est un autre jour, StarkLLM omet la date grégorienne.

StarkLLM calcule lui-même les dates et ne laisse pas ce travail au modèle d'IA : les jours entre deux dates, les jours restants jusqu'à une date, un délai comme « dans les 14 jours suivant la réception », les jours ouvrés et les dates du calendrier persan. Il ne connaît pas les jours fériés : ils comptent donc comme des jours ouvrés. Vérifiez une date importante dans le courrier.

Au-dessus de la conversation se trouvent **Questions en marge**, **Résumer cette conversation** et **Exporter la conversation**. Pointez l’un de ces boutons, ou atteignez-le avec `Tab`, pour lire ce qu’il fait. Pour renommer, épingler, déplacer ou supprimer une conversation, pointez-la dans la barre latérale.

Les boutons de la zone de message s'expliquent aussi eux-mêmes : pointez-en un, atteignez-le avec `Tab` ou, sur un écran tactile, appuyez longuement dessus, et un court texte dit ce qu'il fait.

Sous la zone de message, une ligne rappelle toujours que les réponses viennent d'une IA et peuvent contenir des erreurs.

À partir de trois questions, de petits points apparaissent à côté de la conversation, un par question. Placez le pointeur sur un point pour voir la question et le début de la réponse, et cliquez dessus pour y aller. Le bouton au-dessus des points, **Questions de cette discussion**, ouvre la liste de toutes les questions avec une recherche. Dans une fenêtre étroite, seul ce bouton est affiché.

## Dicter {#dictation}

La première fois, StarkLLM télécharge un modèle vocal, une seule fois (environ 150 Mo), et affiche la progression. Ensuite, vos paroles restent sur cet ordinateur et Internet n'est plus nécessaire. Le modèle démarre pendant que vous parlez encore.

- Avant la première dictée, StarkLLM vous demande une seule fois quelles langues vous parlez. Les langues de l'application, de cet ordinateur avec ses claviers et de vos dernières conversations sont déjà cochées ; un clic suffit. Vous pouvez modifier ce choix dans **Paramètres** > **Apparence et langue** > **Langues**, sous **Langues que je parle**. S'il y en a plusieurs, des boutons proposent après chaque dictée le même enregistrement dans les autres.
- Les noms de l'espace de travail ouvert et de ses documents aident à bien écrire les noms. Ils restent sur cet ordinateur.
- Sur un ordinateur assez rapide, StarkLLM peut proposer un modèle vocal plus grand qui fait moins d'erreurs. Il n'est téléchargé que si vous acceptez ; sa taille est indiquée. Vous pouvez aussi choisir le modèle dans ces mêmes paramètres.
- Persan, arabe et hindi : le modèle vocal standard fait beaucoup d'erreurs dans ces langues. StarkLLM le dit avant la première dictée et en propose un meilleur. Sur un ordinateur puissant, c'est le grand modèle : il fait le moins d'erreurs, mais la transcription prend plus de temps. Avec le modèle moyen, il reste beaucoup d'erreurs en persan.

## Retrouver quelque chose dans une conversation {#find}

Appuyez sur `Ctrl+F` et écrivez un mot dans **Rechercher dans cette conversation**. La recherche porte sur vos questions et sur les réponses ; les flèches mènent au **Résultat suivant** et au **Résultat précédent**, et `Esc` ferme la recherche.

Si vous êtes remonté dans la conversation, **Aller au plus récent** vous ramène à la fin.

Inutile d'attendre une longue réponse : dans l'application de bureau, une courte notification de votre ordinateur vous prévient quand une réponse qui a pris plus de 10 secondes est prête et que StarkLLM n'est pas au premier plan. Elle ne montre ni votre question ni la réponse. Vous pouvez la désactiver avec **Me prévenir quand une réponse est prête** dans **Paramètres** > **Réponses et modèle d'IA**.

## Options pour votre question {#options}

Le bouton **+** de la zone de message propose **Ajouter un fichier**, **Ajouter une image** et **Ajouter un modèle de prompt**. Vous pouvez aussi déposer des fichiers sur la fenêtre ou coller une capture d'écran dans la zone. Une image est transmise à un modèle de vision sur cet ordinateur.

Deux petits interrupteurs dans la zone de message choisissent d'où vient la réponse :

- **Base de connaissances** : cherche aussi dans les dossiers de votre base de connaissances. Lorsqu'elle est activée, une petite roue dentée à côté indique les dossiers parcourus et vous permet de les choisir. Voir [Espaces de travail](help:workspaces#folders).
- **Recherche web** : votre question est envoyée à DuckDuckGo (ou, s'il ne répond pas, à Startpage, Mojeek ou Wikipédia). La recherche web et les tâches web sont désactivées tant que le sélecteur de confidentialité est sur **Hors ligne** ou **Confidentiel**. Voir [Sélecteur de confidentialité](help:privacy#levels). Les utilisateurs expérimentés peuvent employer [leur propre clé d'un service de recherche](help:models#web-search-key).

Sous **Modes**, le menu **+** propose aussi des façons de travailler. Un mode activé s'affiche comme une pastille de couleur dans la zone de message ; son **x** le désactive :

- **Tâche web** et **Terminal** : dans l'application de bureau sous Windows, StarkLLM travaille sur des sites web dans son propre navigateur, ou dans un dossier de projet que vous choisissez. Il vous demande avant de réserver ou d'envoyer quoi que ce soit, et avant chaque commande ou modification de fichier. Payer, acheter, faire des virements et se connecter sont toujours vos propres étapes. Le **Terminal** n'apparaît dans le menu qu'après avoir activé **Afficher le terminal dans le menu +** dans **Paramètres** > **Confidentialité et autorisations**. Voir [Tâches web](help:web-tasks#start).
- **Comparer des modèles** : posez la même question à un second modèle sur cet ordinateur. Vous choisissez ensuite **Garder la première réponse** ou **Garder la deuxième réponse**.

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

La réponse est produite sur cet ordinateur à partir du texte sélectionné et de la conversation affichée ; vos documents ne sont pas parcourus à nouveau. Les questions en marge sont conservées avec la conversation, et StarkLLM en prend connaissance avec votre message suivant. Appuyez sur `Esc` pour fermer le panneau.

## Conversation temporaire {#temporary}

Pour une question que rien ne doit conserver, par exemple sur des dettes ou la santé, utilisez une conversation temporaire.

1. Ouvrez une nouvelle conversation encore vide. La page d’accueil vide d’un espace de travail convient aussi : elle crée une nouvelle conversation temporaire.
2. Activez **Conversation temporaire**. Son indication dit : « Activer pour une conversation qui n'est pas enregistrée et disparaît à sa fermeture. »
3. Posez vos questions. Une note au-dessus de la conversation dit : « Conversation temporaire : ni enregistrée, ni mémorisée. Elle disparaît à sa fermeture. »

Choisissez-la avant la première question : une fois que vous avez posé une question, la conversation reste ce qu’elle est. Une conversation temporaire n’apparaît ni dans la liste des conversations, ni dans la recherche, ni dans le tableau de bord, ni dans **Consulter les conversations précédentes**. Elle ne lit ni n’écrit la mémoire, et **Mémoriser** n’est pas proposé.

Quand vous la fermez (ouvrir une autre conversation, appuyer sur **+**, changer d’espace de travail, fermer ou recharger la fenêtre), la conversation, ses messages et ses questions en marge sont supprimés définitivement, de même que le texte saisi mais non envoyé. Elle ne va pas dans la **Corbeille**. Si la fenêtre a été fermée brutalement, la conversation est supprimée au prochain démarrage de StarkLLM.

Tant que la conversation est ouverte, ses messages ne restent sur cet ordinateur que pour que StarkLLM puisse répondre ; les sauvegardes ne contiennent jamais de conversation temporaire. Une tâche web lancée depuis une conversation temporaire ne laisse aucune page dans l’historique de la fenêtre du navigateur, et fermer la conversation met fin à la tâche.

## Revenir en arrière dans une conversation {#rewind}

Sous chaque question et chaque réponse entière, il y a un menu, « Revenir en arrière ou commencer un nouveau chat à partir d'ici », avec deux choix.

- **Revenir jusqu'ici** : les messages suivants quittent la conversation. Pour une question, la question part aussi et son texte revient dans la zone de saisie, pour que vous puissiez le modifier. Rien n’est perdu : les messages retirés vont, comme conversation à part, dans la **Corbeille**.
- **Nouveau chat à partir d'ici** : une nouvelle conversation dans le même espace de travail et le même dossier, avec des copies des messages jusqu’ici, avec leurs sources, ainsi que des questions en marge et des messages épinglés parmi eux. Son titre est « … (copie) ». L’ancienne conversation reste telle quelle.

Après un retour en arrière, la conversation affiche la note « Des messages ont été retirés ici. Ils sont dans la corbeille. » avec le bouton **Les récupérer**. Quand vous avez posé entre-temps une nouvelle question, la note dit « Le chat a continué depuis. Les messages retirés sont dans la corbeille. » Vous pouvez alors les restaurer depuis la **Corbeille** comme conversation à part, ou les supprimer définitivement.

Ce qui appartenait aux messages retirés (questions en marge, messages épinglés, suggestions pour la mémoire) part avec eux et revient avec eux. **Consulter les conversations précédentes** ne trouve jamais la partie retirée.

## Mots de passe et numéros de carte {#secrets}

Avant l'envoi d'un message, StarkLLM regarde ce que vous avez tapé. Si cela ressemble à un mot de passe, un code PIN, un code ou un numéro de carte, une fenêtre affiche « Cela ressemble à un mot de passe, un code PIN ou un code ». StarkLLM n'en a pas besoin dans la conversation : ce que vous envoyez ici va au modèle d'IA et est enregistré avec la conversation. Si un site web vous le demande, tapez-le uniquement dans la fenêtre du site web. Appuyez sur **Modifier le message** pour revenir à la zone de saisie, ou sur **Envoyer quand même** pour l'envoyer.

Un numéro de compte bancaire (IBAN) ne bloque pas un message, car on pose souvent des questions sur celui imprimé sur une facture, mais StarkLLM ne le garde jamais dans la mémoire. La vérification ne peut pas trouver tous les secrets : relisez donc votre message avant de l'envoyer.

Sous la zone de message, une ligne indique : « Vous parlez à une IA, pas à une personne. Les réponses peuvent contenir des erreurs. »

> **Note :** Les réponses sont générées par une IA et peuvent contenir des erreurs. Vérifiez les détails importants dans le document original.
