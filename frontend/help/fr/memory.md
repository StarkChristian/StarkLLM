---
title: Mémoire à long terme
summary: Laissez StarkLLM retenir les faits que vous choisissez, comme des préférences ou des noms, et consultez-les, modifiez-les, épinglez-les ou supprimez-les.
keywords: mémoire, mémoire à long terme, retenir, mémoriser, souvenir, faits, préférences, suggestions, épingler, oublier, supprimer la mémoire, exporter la mémoire
---

La mémoire à long terme contient de courts faits que StarkLLM doit garder à l'esprit dans les conversations suivantes, par exemple « Mon propriétaire est M. Weber » ou « Réponds par des phrases courtes ». La mémoire appartient à un espace de travail : chaque espace de travail a la sienne.

## Fonctionnement de la mémoire {#memory}

StarkLLM ne retient que ce que vous choisissez. Le texte des documents, des pages web, des e-mails ou des outils ne devient jamais un souvenir de lui-même. Il y a trois façons d'ajouter un souvenir :

- **À partir d'un message.** Sous un message de la conversation, appuyez sur **Mémoriser**. Vérifiez ou raccourcissez le texte, puis appuyez sur **Enregistrer dans la mémoire**. Si le texte provient d'une réponse, ne gardez que ce que vous savez être vrai, car les réponses peuvent reprendre des documents ou des pages web.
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

> **Note :** La mémoire est conservée sur ce PC. Lorsque la protection est activée, le texte de vos souvenirs est enregistré sous forme chiffrée. Voir [Compte et protection](help:account-protection#protection).
