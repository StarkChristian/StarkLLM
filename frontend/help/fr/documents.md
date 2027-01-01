---
title: Documents
summary: Ajoutez des courriers, des scans, des photos et des enregistrements à un espace de travail, gérez-les et enregistrez une réunion sur cet ordinateur.
keywords: documents, envoyer, importer, ajouter un fichier, courrier, lettre, scan, photo, PDF, Word, enregistrement, audio, réunion, transcription, réindexer, état du document, supprimer, page web, YouTube, note
---

Les documents sont les courriers, scans, photos et fichiers que StarkLLM lit pour vous. Chaque document appartient à un espace de travail. StarkLLM le lit sur cet ordinateur et peut ensuite répondre à des questions à son sujet.

## Ajouter un document {#add}

Vous pouvez ajouter des fichiers de plusieurs façons :

- Dans le **Tableau de bord**, appuyez sur **Ajouter un courrier ou un document**.
- Dans la conversation, appuyez sur **+** puis sur **Ajouter un fichier**.
- Déposez des fichiers n'importe où sur la fenêtre de StarkLLM.
- Dans **Gérer les documents**, appuyez sur **Envoyer des fichiers**.
- Dans Windows, faites un clic droit sur un fichier, choisissez **Ouvrir avec** puis **StarkLLM**. Voir [Ouvrir avec StarkLLM](help:documents#open-with).

Les fichiers sont ajoutés à l'espace de travail ouvert.

StarkLLM lit les fichiers PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), EPUB, texte, Markdown, CSV, HTML, JSON, XML et journaux (log), ainsi que les images (PNG, JPEG, WebP, TIFF). Un fichier peut faire jusqu'à 100 Mo.

Un e-mail enregistré (fichier .eml) s'ajoute comme n'importe quel autre fichier. Ses pièces jointes sont lues aussi et apparaissent comme des documents à part.

Les enregistrements comme MP3, M4A, WAV, OGG, FLAC, MP4, MOV ou WebM sont transcrits sur cet ordinateur, avec les horodatages. Un enregistrement peut faire jusqu'à 500 Mo et durer jusqu'à quatre heures.

Pendant la lecture d'un fichier, vous pouvez continuer à converser.

## Gérer vos documents {#manage}

Dans la conversation, ouvrez la section **Documents** de la barre latérale et appuyez sur **Gérer les documents**. La fenêtre **Documents de l'espace de travail** liste tous les documents de cet espace de travail.

- Tapez dans **Rechercher des documents par nom…** ou utilisez les onglets (**Fichiers**, **Web**, **YouTube**, **GitHub**, **Notes**) pour trouver un document.
- Chaque document affiche son état, par exemple **Indexé** (prêt), **Échec** ou **Manquant**.
- Sélectionnez un document pour voir ses détails et le texte lu par StarkLLM.

Pour le document sélectionné, vous pouvez :

- **Ouvrir** : l'afficher page par page, y faire une recherche, ou appuyer sur **Télécharger le fichier d'origine**.
- **État du document** : voir ce que StarkLLM a pu lire et ce qui manque peut-être.
- **Réindexer** : relire le fichier et mettre à jour la recherche.
- **Mettre à la corbeille** ou **Supprimer définitivement** : voir [Corbeille](help:documents#trash).

Vous pouvez aussi ajouter **+ URL web**, **+ Vidéo YouTube**, **+ Dépôt GitHub** et **+ Nouvelle note**. Les trois premiers nécessitent Internet : ils ne fonctionnent donc que si le sélecteur de confidentialité est sur **Connecté**.

## Tableaux dans un PDF {#tables}

Quand un PDF contient un tableau avec des traits, StarkLLM peut l'afficher comme un tableau et l'enregistrer dans un fichier.

1. Dans **Gérer les documents**, sélectionnez le PDF et appuyez sur **Ouvrir**.
2. Appuyez sur **Tableaux** en haut. Le nombre à côté indique combien de tableaux ont été trouvés. **Texte** affiche de nouveau la page.
3. Les colonnes portent des lettres et les lignes des numéros, comme dans un tableur. **Télécharger en CSV** ou **Télécharger en Excel (XLSX)** enregistre un tableau ; **Tous les tableaux en Excel (XLSX)** les enregistre tous dans un seul fichier.

Une réponse sur une valeur d'un tableau indique sa cellule, par exemple « Tableau 1, B2 » : colonne B, ligne 2. Vous pouvez ainsi retrouver la valeur dans le tableau et la vérifier.

Pour un PDF ajouté avant la version 2.9.0, appuyez une fois sur **Réindexer** pour que les réponses puissent indiquer les cellules. Un tableau sans traits est lu comme du texte simple.

## Ouvrir avec StarkLLM {#open-with}

Dans l'application de bureau sous Windows, vous pouvez ouvrir un fichier directement depuis son dossier : faites un clic droit dessus, choisissez **Ouvrir avec** puis **StarkLLM**. Cela marche pour les fichiers PDF, Word (.docx), texte, Markdown et les images jusqu'à 100 Mo. StarkLLM montre le nom du fichier et vous demande quoi faire ; avant cela, rien n'est lu ni ajouté.

- **Ajouter et demander** : une copie va dans l'espace de travail que vous choisissez. Vous la retrouvez là et dans les réponses suivantes.
- **Demander seulement** : vous posez vos questions sur le fichier dans cette fenêtre. Ni le fichier ni les réponses ne sont conservés, et il est lu uniquement sur cet ordinateur. D'un long fichier, StarkLLM utilise le début et les parties qui correspondent à votre question ; pour chercher dans tout le fichier, ajoutez-le.

Copiez d'abord sur cet ordinateur un fichier qui se trouve sur un autre ordinateur ou sur le réseau.

## Corbeille {#trash}

Les conversations et les documents que vous supprimez vont d'abord dans la corbeille. Vous supprimez un document dans **Gérer les documents**, sur sa ligne dans la boîte de réception ou dans son aperçu, et une conversation dans la barre latérale. En cas d'erreur, appuyez tout de suite sur **Annuler**.

Le bouton **Corbeille**, en bas de la barre latérale, montre ce qui s'y trouve et depuis quand. Ce qui est dans la corbeille est encore sur cet ordinateur, mais StarkLLM ne l'utilise pas : ni dans les listes, la recherche ou les réponses, ni pour les échéances, ni sur votre téléphone.

- **Restaurer** ramène une conversation ou un document avec tout ce que vous avez décidé à son sujet.
- **Supprimer définitivement** et **Vider la corbeille** le retirent de cet ordinateur, et ce que StarkLLM en avait stocké est écrasé. StarkLLM demande d'abord ; cette action est définitive. Vos sauvegardes précédentes peuvent encore le contenir.
- Rien n'est supprimé tout seul de la corbeille : vous seul la videz.

Si vous avez enregistré des informations d'une conversation dans la mémoire à long terme, StarkLLM demande avant de la supprimer définitivement : **Les garder dans la mémoire** ou **Les oublier aussi**. Chaque compte ne voit que sa propre corbeille. Une conversation supprimée sur le téléphone va dans la corbeille de l'ordinateur. Dans un espace de travail partagé, la liste d'activité affiche « un document supprimé » au lieu du nom d'un document supprimé définitivement. Le premier démarrage après une mise à jour peut prendre quelques minutes : StarkLLM réécrit ses données une fois, après en avoir fait une copie, et l'écran de démarrage l'indique.

## Enregistrer une réunion {#meeting}

1. Dans **Gérer les documents**, appuyez sur **Enregistrer une réunion**.
2. Choisissez l'**Espace de travail pour le document**.
3. Dans l'application de bureau sous Windows, vous pouvez cocher **Enregistrer aussi le son de cet ordinateur (un appel en ligne sur cet ordinateur)**.
4. Prévenez tout le monde que vous enregistrez, puis cochez **Je confirme que toutes les personnes présentes à cette réunion ont accepté d'être enregistrées.**
5. Appuyez sur **Démarrer l'enregistrement**. Utilisez **Mettre en pause** et **Continuer** selon vos besoins, puis **Arrêter et transcrire**.

L'enregistrement est sauvegardé toutes les 15 secondes. S'il a été interrompu, la fenêtre propose **Transcrire** la fois suivante. La réunion transcrite apparaît ensuite comme document dans l'espace de travail.

Sélectionnez la réunion dans **Gérer les documents** et appuyez sur **Résumer la réunion** pour obtenir les **Décisions**, les **Points en suspens** et les **Tâches**. Vérifiez chaque tâche et appuyez sur **Ajouter à la liste** pour l'ajouter à la liste des échéances de la boîte de réception, ou sur **Passer**. **Supprimer l'audio, garder le texte** supprime l'enregistrement mais conserve le texte.

> **Note :** Tout reste sur cet ordinateur : l'enregistrement, le texte et le résumé.

## Traduire une lettre {#translate}

Pour lire toute une lettre dans votre langue, ouvrez-la dans l’aperçu et appuyez sur **Traduire**. L’original et une traduction en mots simples, dans la langue de StarkLLM, se trouvent côte à côte, paragraphe par paragraphe. Pour le persan et l’arabe, la traduction va de droite à gauche.

- Un long texte part au modèle par parties. Une barre montre combien sont faites, par exemple « Traduction : 3 sur 8 parties ». **Arrêter**, ou la fermeture de l’affichage, y met fin ; ce qui est traduit reste.
- Après chaque partie, StarkLLM vérifie chaque paragraphe : montants, dates, heures, IBAN, numéros de référence, noms après un titre, noms d’entreprise avec leur forme juridique, adresses e-mail et web doivent figurer dans la traduction comme dans l’original. Un paragraphe qui échoue, ou que le modèle a omis, est redemandé une fois, seul. S’il est encore faux, une ligne dessous dit « Vérifiez dans l’original : … » et montre les valeurs. Rien n’est deviné.
- Une ligne sans mots, comme un numéro de compte, est copiée sans le modèle.

**Copier la traduction** copie la traduction ; vous pouvez aussi l’enregistrer en Word ou en PDF. Elle porte la note « Traduction automatique en mots simples. C’est l’original qui compte. » **Traduire à nouveau** recommence.

Seul un modèle qui tourne sur cet ordinateur traduit, jamais un modèle dans le cloud. Sans un tel modèle, vous lisez « Pour traduire, il faut un modèle qui fonctionne sur cet ordinateur. » Rien de la traduction n’est conservé.

## Remplir un formulaire PDF {#forms}

Ouvrez un formulaire PDF dans la visionneuse : ses cases sont listées sous **Cases de ce formulaire**. Choisissez une case et appuyez sur **Que dois-je mettre ici ?** pour qu'elle vous soit expliquée en mots simples. En cas de doute, demandez à l'administration qui vous a envoyé le formulaire.

Appuyez sur **Remplir** pour que StarkLLM propose des valeurs. Il ne propose une valeur que s'il l'a dans votre propre mémoire, et il dit d'où elle vient, par exemple « De votre mémoire : … ». Là où il ne sait rien, la case indique « Inconnu : veuillez le saisir ». Les numéros fiscaux, d'assurance, de pièce d'identité et bancaires ne sont jamais saisis d'eux-mêmes : ils apparaissent comme « À vérifier : … », et vous appuyez sur **Utiliser** pour en reprendre un. Une case qui concerne une autre personne indique « Concerne une autre personne : veuillez le saisir ». Vous pouvez modifier chaque valeur. Rien n'est écrit dans l'original, et les signatures ne sont jamais remplies. **Enregistrer la copie remplie** enregistre le résultat comme un nouveau document, et **Ouvrir la copie remplie** l'affiche. Le remplissage d'un formulaire reste sur cet ordinateur : l'explication vient du modèle d'IA de cet ordinateur, même si un service en ligne est choisi dans les Paramètres, et les autres étapes n'utilisent aucun modèle d'IA.

### Retenir pour le prochain formulaire {#form-memory}

Après **Enregistrer la copie remplie**, le formulaire liste ce que vous avez saisi sur vous-même, sous **Retenir pour le prochain formulaire ?**. Chaque ligne est courte et reprend les mots du formulaire, par exemple « Date de naissance : 12/08/1964 ».

- Toutes les lignes sont cochées. Décochez ce que vous ne voulez pas garder. Rien n'est enregistré tant que vous n'appuyez pas sur **Retenir ceux qui sont cochés**.
- Les numéros de pièce d'identité, les numéros fiscaux et d'assurance, les coordonnées bancaires (IBAN), les cases sur d'autres personnes et les valeurs venues de votre mémoire ne sont jamais proposés.
- Si la mémoire est désactivée (**Utiliser la mémoire**), rien n'est proposé.
- Une ligne retenue est un souvenir ordinaire. Vous la voyez sous **Mémoire à long terme** (voir [Mémoire à long terme](help:memory#memory)) et pouvez l'y supprimer avec **Supprimer ce souvenir**. Le formulaire suivant la propose.

### Imprimer le formulaire {#form-print}

Appuyez sur **Imprimer** pour imprimer le formulaire avec les valeurs que vous voyez dans ses cases, même avant d’enregistrer une copie. StarkLLM prépare les pages sur cet ordinateur et ouvre la fenêtre d’impression de votre système. Les pages restent dans la mémoire de la fenêtre pendant l’impression, puis sont abandonnées ; aucun fichier n’est créé pour elles. StarkLLM imprime au plus les 50 premières pages. Si le formulaire en a davantage, il affiche « Seules les 50 premières pages sont imprimées. »
