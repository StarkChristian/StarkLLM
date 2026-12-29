---
title: Paramètres de recherche dans les documents
summary: Réglez la façon dont StarkLLM trouve les bons passages dans vos documents, et ajoutez le reranker facultatif pour de meilleurs résultats.
keywords: recherche de documents, paramètres de recherche, récupération, RAG, recherche hybride, recherche par mots-clés, réécriture de la requête, compression du contexte, reranker, passages, meilleures réponses
---

Avant de répondre à une question sur vos documents, StarkLLM y cherche les passages les plus pertinents et les transmet au modèle d'IA. Cette page vous permet de régler cette recherche. Les réglages standard conviennent à la plupart des gens.

## Paramètres de recherche {#rag}

Ouvrez **Paramètres** > **Documents et lettres** > **Recherche de documents**. Dépliez la partie **Pour les experts**. Tous les interrupteurs sont activés tant que vous ne les modifiez pas :

- **Chercher par mots et par sens** : combine une recherche par le sens et une recherche de vos mots exacts. Cela aide pour les noms, les nombres et les mots rares.
- **Reformuler la question** : le modèle d'IA rédige quelques autres versions de votre question, afin de trouver aussi des passages formulés différemment. Cela prend un peu plus de temps. Elle n'est pas utilisée lorsque la recherche web est activée.
- **Laisser de côté les phrases répétées** : supprime les phrases qui apparaissent plusieurs fois dans les passages trouvés, avant qu'ils ne soient transmis au modèle d'IA.

Une modification s'applique aussitôt. Ces paramètres sont enregistrés sur cet ordinateur et s'appliquent à vos prochaines questions.

Si les réponses sont lentes sur un ordinateur ancien, essayez de désactiver **Reformuler la question**. Si les réponses passent à côté de faits qui figurent dans vos documents, vérifiez que **Chercher par mots et par sens** est activée.

## Le reranker {#reranker}

En haut de la page se trouve **Meilleure recherche avec un reranker (facultatif)**. Un reranker est une seconde étape de recherche sur cet ordinateur : un petit modèle qui comprend de nombreuses langues lit les meilleurs passages avec votre question et place les plus pertinents en premier.

1. Choisissez **Télécharger** (le bouton indique la taille). Ce n'est nécessaire qu'une fois, et cela ne fonctionne que lorsque le [sélecteur de confidentialité](help:privacy#levels) est sur Connecté.
2. Une fois prêt, la page indique **Installé et utilisé.** et affiche la durée de la dernière recherche.

Après le téléchargement, le reranker fonctionne entièrement hors ligne, et rien sur vous ni sur vos documents n'est envoyé. Sans lui, la recherche fonctionne exactement comme avant.

Si l'ordinateur est momentanément trop lent pour le reranker, StarkLLM cherche sans lui et réessaie plus tard. S'il ne peut pas être démarré, la page l'indique : choisissez **Retirer** et téléchargez-le à nouveau. **Retirer** le supprime aussi si vous n'en voulez plus.

> **Note :** Le reranker est partagé par tous les comptes de cet ordinateur. Seul le propriétaire de l'ordinateur (un compte administrateur) peut le télécharger ou le retirer.

Pour les dossiers parcourus, voir [Base de connaissances](help:knowledge-base#kb).
