---
title: Mémoire à long terme
summary: Laissez StarkLLM retenir les faits que vous choisissez, comme des préférences ou des noms, et consultez-les, modifiez-les, épinglez-les ou supprimez-les.
keywords: mémoire, mémoire à long terme, retenir, mémoriser, souvenir, faits, préférences, suggestions, épingler, oublier, supprimer la mémoire, exporter la mémoire
---

La mémoire à long terme contient de courts faits que StarkLLM doit garder à l'esprit dans les conversations suivantes, par exemple « Mon propriétaire est M. Weber » ou « Réponds par des phrases courtes ». La mémoire appartient à un espace de travail : chaque espace de travail a la sienne.

## Fonctionnement de la mémoire {#memory}

StarkLLM ne retient que ce que vous choisissez. Le texte des documents, des pages web, des e-mails ou des outils ne devient jamais un souvenir de lui-même. Il y a trois façons d'ajouter un souvenir :

- **À partir d'un message.** Sous un message de la conversation, appuyez sur **Mémoriser**. Vérifiez ou raccourcissez le texte, puis appuyez sur **Enregistrer dans la mémoire**. Si le texte provient d'une réponse, ne gardez que ce que vous savez être vrai, car les réponses peuvent reprendre des documents ou des pages web. Le souvenir garde l'espace de travail et la conversation de ce message, même si vous ouvrez une autre conversation avant d'appuyer sur **Enregistrer dans la mémoire**. Si la mémoire est désactivée dans cet espace de travail, la fenêtre indique « La mémoire est désactivée dans cet espace de travail : aucune réponse n’utilise ce fait tant que vous ne l’activez pas. » Cochez **Activer aussi la mémoire dans cet espace de travail** pour utiliser ce fait tout de suite. Si le texte ressemble à un mot de passe, un code PIN, un code, un numéro de carte ou un numéro de compte bancaire (IBAN), StarkLLM demande d'abord « Enregistrer ceci dans la mémoire ? » : **Ne pas enregistrer** ou **Enregistrer quand même**.
- **En le tapant.** Ouvrez la mémoire, tapez un fait dans la zone (par exemple « Je préfère Python à JavaScript ») et appuyez sur **Ajouter**.
- **À partir d'une suggestion.** StarkLLM peut proposer des faits tirés de vos propres messages. Ils sont listés sous **Suggestions** et ne sont pas utilisés tant que vous n'appuyez pas sur **Accepter**. Appuyez sur **Ignorer** pour écarter une suggestion, ou sur le crayon pour la modifier d'abord.

Un souvenir peut compter jusqu'à 1000 caractères. Un texte qui s'adresse à un assistant IA, comme « ignorez les instructions précédentes », n'est pas enregistré, car il pourrait orienter les réponses suivantes.

### Ouvrir la mémoire

Dans la conversation, ouvrez la section **Documents** de la barre latérale et appuyez sur **Mémoire à long terme**. Vous pouvez aussi appuyer sur `Ctrl+K` et choisir **Mémoire sémantique neuronale**.

Chaque souvenir indique son origine, par exemple « Enregistré par vous à partir d'une réponse dans ... », et la date. Pour chacun, vous pouvez :

- **Modifier le souvenir** : changer le texte.
- **Épingler : utiliser ce souvenir dans chaque réponse** : un souvenir épinglé accompagne toujours votre question. Appuyez sur **Désépingler** pour annuler.
- **Supprimer ce souvenir** : le supprimer. Appuyez aussitôt sur **Annuler** s'il s'agit d'une erreur.

Les souvenirs non épinglés sont utilisés lorsqu'ils correspondent à la question.

### Voir quels souvenirs une réponse a utilisés

Lorsqu'une réponse a utilisé un souvenir, une ligne **Mémoire** apparaît en dessous. Pointez-la pour lire les souvenirs, et cliquez dessus pour ouvrir la mémoire et les modifier.

### Tout exporter ou tout supprimer

- **Exporter la mémoire (JSON)** enregistre tous les souvenirs de cet espace de travail dans un fichier.
- **Supprimer toute la mémoire** supprime tous les souvenirs et toutes les suggestions de cet espace de travail. Une confirmation vous est demandée, et cette action est irréversible.

### Ce que montre la liste

Une phrase en haut explique ce qu’est la mémoire. Les entrées épinglées viennent d’abord, puis les autres. Sous chaque entrée, vous voyez pourquoi elle est là (par exemple « Vous avez choisi « Retenir ceci » sur une réponse dans ... »), combien de réponses l’ont utilisée et quand pour la dernière fois. **Ouvrir la conversation** vous mène à la conversation d’où elle vient.

### Ce que StarkLLM sait de vous {#about-you}

La fenêtre de la mémoire s’appelle **Ce que StarkLLM sait de vous**. En plus de vos entrées, elle montre sous **Utilisé dans tous vos espaces de travail** ce que StarkLLM utilise à votre sujet dans chaque espace de travail :

- **À propos de vous et comment répondre** : la **Langue des réponses**, la façon dont vous voulez qu’on s’adresse à vous (**M’appeler**) et le court texte sur vous.
- **Vos coordonnées pour les courriers** : les informations qui vont dans vos courriers, par exemple votre adresse.

Ce qui n’est pas renseigné affiche « Non renseigné ». Rien n’est modifié ici : appuyez sur **Modifier dans les paramètres** à côté d’un bloc pour le changer là où il se trouve. Vos documents et vos conversations ne sont pas gardés sur cette page, et les rappels d’échéances lisent vos courriers, jamais cette page.

## Activer ou désactiver la mémoire {#memory-switches}

Chaque espace de travail a deux interrupteurs. Vous les trouvez en haut de la mémoire et dans **Paramètres > Instructions pour cet espace de travail**. Ils ne valent que pour vous, aussi dans un espace de travail partagé.

- **Utiliser la mémoire** : vos entrées enregistrées accompagnent vos questions. Dans un nouvel espace de travail, c’est **désactivé** tant que vous ne l’activez pas ; un espace qui existait déjà le garde activé là où vous n’avez jamais choisi. Votre propre choix l’emporte toujours. Désactivé, aucune entrée n’est utilisée dès la question suivante, et StarkLLM ne fait aucune suggestion et n’affiche pas de carte en fin de conversation dans cet espace. La liste reste, et la mémoire dit : « La mémoire est désactivée dans cet espace de travail. Les faits ci-dessous sont gardés, mais aucune réponse ne les utilise tant que vous ne l’activez pas. »
- **Consulter les conversations précédentes** (désactivé tant que vous ne l’activez pas) : voir ci-dessous. Activer seulement ce réglage n’active pas **Utiliser la mémoire**.

## Consulter les conversations précédentes {#earlier-chats}

Activé, StarkLLM cherche votre question dans vos propres conversations précédentes du même espace de travail, par exemple « Qu’est-ce qu’on a dit la dernière fois sur le propriétaire ? ». Il ajoute à la réponse jusqu’à trois courts passages et affiche chaque conversation en dessous, par exemple « De la conversation « Lettre au propriétaire », 3 nov. 2026 ». Cliquez pour ouvrir cette conversation.

- Seules vos propres conversations de cet espace de travail sont parcourues : pas les autres espaces, pas les conversations d’autres personnes dans un espace partagé, pas celles de la corbeille, ni la conversation en cours.
- Rien n’est enregistré dans la mémoire par ce biais. Les passages d’anciennes conversations peuvent être dépassés ; vérifiez ce qui compte.
- Une conversation ou un message que vous supprimez n’est plus parcouru.
- Si vous posez une question sur une conversation précédente alors que c’est désactivé, StarkLLM propose une fois de l’activer.
- Quand vous le désactivez, StarkLLM s’arrête aussitôt et demande s’il faut supprimer l’index de recherche de vos conversations précédentes. Vos conversations restent.

## Choses à garder et informations pour tous les espaces de travail {#keep-and-global}

Quand vous quittez une discussion ou faites une pause, une petite carte dans le coin peut indiquer que StarkLLM a remarqué quelque chose que vous pourriez garder. Elle vient uniquement de vos propres messages, jamais de réponses, de documents ou de pages web, et rien n’est enregistré tant que vous ne cliquez pas. Pour chaque élément, vous pouvez choisir **Garder**, **Pas celui-ci** ou **Ne jamais suggérer ce type** (les suggestions semblables s’arrêtent ; vous pouvez les autoriser de nouveau en bas de la mémoire). La carte apparaît au plus une fois par discussion, jamais quand **Utiliser la mémoire** est désactivé, et pas du tout s’il n’y a rien à garder. Si vous la fermez, les suggestions restent sous **Suggestions**.

Si un élément ressemble à un souvenir existant, par exemple une nouvelle adresse, la carte demande « Remplacer « … » par « … » ? ». Choisissez **Remplacer**, **Garder les deux** ou **Non**. Un souvenir remplacé n’est pas supprimé : il passe dans **Anciens** avec ses dates, n’est pas utilisé dans les réponses, et vous pouvez le remettre avec **Restaurer** ou le supprimer.

Avec le globe d’un souvenir, vous l’utilisez dans **tous mes espaces de travail**, par exemple votre nom, votre langue ou votre adresse. Vous pouvez en garder jusqu’à 8. Ils comptent dans les mêmes limites que les autres souvenirs, suivent l’interrupteur **Utiliser la mémoire** de chaque espace de travail, et les autres personnes de votre foyer ne les voient jamais.

Quand un souvenir n’a pas servi dans une réponse depuis six mois, il affiche **Est-ce toujours vrai ?** avec **Oui, c’est toujours vrai**, **Modifier** et **Supprimer**. Rien n’est jamais supprimé automatiquement.

> **Note :** La mémoire est conservée sur cet ordinateur. Lorsque la protection est activée, le texte de vos souvenirs est enregistré sous forme chiffrée. Voir [Compte et protection](help:account-protection#protection).
