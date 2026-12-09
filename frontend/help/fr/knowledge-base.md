---
title: Base de connaissances
summary: Laissez StarkLLM lire des dossiers entiers de documents sur ce PC, gardez-les consultables et utilisez-les dans vos réponses.
keywords: base de connaissances, dossier, dossiers, index, indexation, synchronisation, documents, fichiers, chercher dans mes fichiers, ajouter un dossier, types de fichiers, kb
---

La Base de connaissances est un ensemble de dossiers sur ce PC que StarkLLM lit et garde consultables. Lorsque vous l'activez dans la conversation, les réponses peuvent s'appuyer sur le contenu de ces documents.

## Ajouter et gérer des dossiers {#kb}

Ouvrez **Base de connaissances** dans la navigation principale.

En haut, l'encadré **Votre dossier de base de connaissances** indique le dossier que StarkLLM a créé pour vous. Placez-y des documents : StarkLLM lit de lui-même les fichiers nouveaux et modifiés. **Copier le chemin** copie son emplacement et, dans l'application de bureau, **Ouvrir le dossier** l'ouvre. StarkLLM ajoute ce dossier à la liste de lui-même la première fois ; si vous l'avez retiré, **Ajouter ce dossier** l'ajoute à nouveau.

> **Note :** Si ce dossier est synchronisé avec un service cloud, StarkLLM vous avertit : les fichiers que vous y placez sont aussi envoyés vers ce service.

Pour ajouter l'un de ses sous-dossiers comme entrée à part :

1. Choisissez **Ajouter un dossier**.
2. Sélectionnez le dossier dans la liste (un double-clic ouvre un dossier, **Remonter** revient en arrière), ou choisissez **Saisir le chemin manuellement** et tapez le chemin. Dans l'application de bureau, vous pouvez utiliser **Choisir un dossier…**.
3. Si vous le souhaitez, tapez un **Nom du dossier**, puis choisissez **Ajouter un dossier**.

Seuls les dossiers situés dans votre dossier de base de connaissances peuvent être ajoutés ici. Pour les courriers d'autres dossiers, utilisez [Courriers depuis un dossier](help:letters-in#folder).

Ouvrez un dossier de la liste pour voir ses documents. L'ouverture vérifie discrètement les modifications sur le disque. Les boutons d'un dossier :

- **Synchroniser maintenant** : recherche les fichiers ajoutés, modifiés et supprimés.
- **Tout indexer** : lit tous les documents encore en attente.
- **Supprimer le dossier** : retire le dossier de la Base de connaissances. Les fichiers de votre ordinateur ne sont pas supprimés.

Chaque document affiche son état (**Indexé**, **En attente**, **Indexation** ou **Échec**). **Aperçu** affiche son texte, **Index** relit ce seul document. Utilisez **Filtrer les documents…** pour trouver un fichier, et **Rechercher des dossiers…** en haut pour trouver un dossier.

## L'utiliser dans la conversation {#use}

1. Dans la conversation, choisissez **Base de connaissances** au-dessus de la zone de message. Le bouton devient **Base de connaissances activée**.
2. À côté, un second bouton indique les dossiers parcourus, par exemple **Recherche dans tous les dossiers de la base de connaissances**. Choisissez-le pour sélectionner les dossiers qu'utilise cet espace de travail, puis **Enregistrer les paramètres**.

Les documents que vous avez ajoutés à un espace de travail lui appartiennent de toute façon ; ce choix ne concerne que les dossiers de la Base de connaissances.

## Paramètres de la Base de connaissances {#settings}

Ouvrez **Paramètres** > **Documents et lettres** > **Base de connaissances**. La page liste les **Types de fichiers pris en charge** : PDF, TXT, MD, MARKDOWN, CSV, DOCX, XLSX, EPUB, PPTX, HTML, JSON, XML, LOG, PNG, JPG, JPEG, WEBP, TIF et TIFF. Les autres formats ne sont pas indexés. La page comporte aussi l'interrupteur **Indexation automatique à l'import** ; choisissez **Enregistrer les paramètres de la base de connaissances** après une modification.

La façon dont les documents sont parcourus se règle sur une page à part : voir [Recherche de documents](help:document-search#rag).
