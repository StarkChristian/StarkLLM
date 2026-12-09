---
title: Paramètres de recherche dans les documents
summary: Réglez la façon dont StarkLLM trouve les bons passages dans vos documents, et ajoutez le reranker facultatif pour de meilleurs résultats.
keywords: recherche de documents, paramètres de recherche, récupération, RAG, recherche hybride, recherche par mots-clés, réécriture de la requête, compression du contexte, découpage sémantique, reranker, passages, meilleures réponses
---

Avant de répondre à une question sur vos documents, StarkLLM y cherche les passages les plus pertinents et les transmet au modèle d'IA. Cette page vous permet de régler cette recherche. Les réglages standard conviennent à la plupart des gens.

## Paramètres de recherche {#rag}

Ouvrez **Paramètres** > **Documents et lettres** > **Recherche de documents**. Tous les interrupteurs sont activés tant que vous ne les modifiez pas :

- **Découpage sémantique** : découpe les documents aux limites de sens plutôt qu'après un nombre fixe de caractères.
- **Recherche hybride (vecteurs + TF-IDF)** : combine une recherche par le sens et une recherche de vos mots exacts. Cela aide pour les noms, les nombres et les mots rares.
- **Réécriture de la requête** : le modèle d'IA rédige quelques autres versions de votre question, afin de trouver aussi des passages formulés différemment. Cela prend un peu plus de temps. Elle n'est pas utilisée lorsque la recherche web est activée.
- **Compression du contexte** : supprime les phrases qui apparaissent plusieurs fois dans les passages trouvés, avant qu'ils ne soient transmis au modèle d'IA.

Choisissez **Enregistrer** après une modification. Ces paramètres sont enregistrés sur ce PC et s'appliquent à vos prochaines questions.

Si les réponses sont lentes sur un PC ancien, essayez de désactiver **Réécriture de la requête**. Si les réponses passent à côté de faits qui figurent dans vos documents, vérifiez que **Recherche hybride** est activée.

## Le reranker {#reranker}

Plus bas sur la page se trouve **Meilleure recherche avec un reranker (facultatif)**. Un reranker est une seconde étape de recherche sur ce PC : un petit modèle qui comprend de nombreuses langues lit les meilleurs passages avec votre question et place les plus pertinents en premier.

1. Choisissez **Télécharger** (le bouton indique la taille). Ce n'est nécessaire qu'une fois, et cela ne fonctionne que lorsque le [sélecteur de confidentialité](help:privacy#levels) est sur Connecté.
2. Une fois prêt, la page indique **Installé et utilisé.** et affiche la durée de la dernière recherche.

Après le téléchargement, le reranker fonctionne entièrement hors ligne, et rien sur vous ni sur vos documents n'est envoyé. Sans lui, la recherche fonctionne exactement comme avant.

Si le PC est momentanément trop lent pour le reranker, StarkLLM cherche sans lui et réessaie plus tard. S'il ne peut pas être démarré, la page l'indique : choisissez **Retirer** et téléchargez-le à nouveau. **Retirer** le supprime aussi si vous n'en voulez plus.

> **Note :** Le reranker est partagé par tous les comptes de ce PC. Seul le propriétaire du PC (un compte administrateur) peut le télécharger ou le retirer.

Pour les dossiers parcourus, voir [Base de connaissances](help:knowledge-base#kb).
