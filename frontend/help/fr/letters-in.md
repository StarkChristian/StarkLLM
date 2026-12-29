---
title: Courriers, scans et e-mail
summary: Faites lire des photos et des scans dans votre langue, importez des courriers depuis un dossier de scanner ou depuis vos e-mails, et saisissez vos coordonnées pour les courriers de réponse.
keywords: OCR, scan, numérisation, scanner, photo, image, reconnaissance de texte, langue de lecture, dossier surveillé, dossier du scanner, e-mail, courriel, IMAP, Gmail, mot de passe d'application, pièces jointes, courriers, lettre de réponse, adresse, expéditeur
---

StarkLLM peut lire les courriers que vous photographiez ou numérisez, et il peut récupérer de lui-même les nouveaux courriers dans un dossier ou dans vos e-mails. Toutes ces pages se trouvent dans **Paramètres** > **Documents et lettres**.

## Lecture des photos et des scans {#ocr}

Ouvrez **Lecture des photos et des scans**. StarkLLM lit les photos et les scans sur cet ordinateur. Dix langues sont fournies avec le programme : l'anglais, le chinois, l'espagnol, l'arabe, le français, l'allemand, le japonais, le turc, le persan et l'italien. Tant que vous n'avez rien choisi, l'anglais, l'allemand et la langue de l'application sont cochés.

1. Cochez les langues de vos courriers, quatre au plus à la fois. Plus il y en a, plus la lecture est lente et incertaine.
2. Si une langue n'est pas installée, choisissez d'abord **Télécharger** à côté d'elle. Seul ce téléchargement utilise Internet, et rien sur vous ni sur vos documents n'est envoyé.
3. Choisissez **Enregistrer les langues**.

Un document déjà lu n'est relu qu'après **Réindexer**. Si un courrier semble rédigé dans une langue qui n'est pas activée, le document affiche un bouton comme **Activer : espagnol** ou **Télécharger : polonais**.

Une photo nette, droite et bien éclairée se lit le mieux. Les courriers en arabe et en persan sont lus moins sûrement que ceux en anglais et en allemand : veuillez comparer les noms, les montants et les dates avec le courrier.

Si le texte ne peut pas être reconnu, un modèle d'IA lit l'image, et StarkLLM n'en tire alors ni dates, ni montants, ni échéances.

Quand les chiffres d'une réponse peuvent venir d'une photo ou d'un scan, une ligne figure sous la première réponse à ce sujet et dans la fenêtre des sources : « Lu dans une image : veuillez vérifier les montants, les dates et les numéros sur l'original. » Faites-le pour tout ce qui compte : un chiffre mal lu ne se distingue pas d'un chiffre juste.

> **Note :** Seul l'administrateur de ce StarkLLM (son premier compte) peut ajouter des langues ou choisir celles qui sont lues.

## Courriers depuis un dossier {#folder}

Ouvrez **Courriers depuis un dossier** pour surveiller un dossier, par exemple celui dans lequel votre scanner enregistre.

1. Saisissez le **Dossier** ou, dans l'application de bureau, utilisez **Choisir un dossier…**.
2. Choisissez l'**Espace de travail** dont la boîte de réception reçoit les courriers.
3. Si vous le souhaitez, cochez **Importer aussi les fichiers déjà présents dans le dossier** et **Déplacer les fichiers importés dans un sous-dossier « imported »**. Sans la seconde option, vos fichiers restent où ils sont.
4. Choisissez **Ajouter le dossier**.

Les PDF, images et fichiers Word placés directement dans ce dossier sont importés (sauf les fichiers de plus de 100 Mo). Les courriers arrivés pendant que StarkLLM était fermé sont importés au démarrage suivant. **Historique des importations** liste chaque fichier (**Réessayer** relance un fichier en échec) ; **Ne plus surveiller** retire un dossier.

## Courriers reçus par e-mail {#mail}

Ouvrez **Courriers reçus par e-mail**. StarkLLM prend les pièces jointes (PDF, images, Word) des nouveaux e-mails et les ajoute à un espace de travail. Il se contente de lire : il ne déplace, ne supprime et n'envoie jamais d'e-mail, et le texte de l'e-mail n'est pas conservé. Les comptes ne peuvent être ajoutés que dans l'application de bureau, qui conserve le mot de passe dans le magasin de clés Windows.

1. Choisissez **Ajouter un compte e-mail**.
2. Saisissez le **Serveur de messagerie (IMAP)**, le **Chiffrement**, le **Port**, le **Nom d'utilisateur**, le **Mot de passe ou mot de passe d'application** et l'**Espace de travail**. Pour Gmail, utilisez un mot de passe d'application. Outlook.com et Microsoft 365 ne sont pas encore pris en charge.
3. Si vous le souhaitez, modifiez les **Dossiers à surveiller** (**Afficher les dossiers** les liste), les filtres d'expéditeur et d'objet, et **Vérifier toutes les (minutes)**.
4. Choisissez **Enregistrer le compte**.

Seuls les e-mails arrivés après l'ajout du compte sont importés. **Importer des messages plus anciens** récupère les précédents à partir d'un jour de votre choix. **Vérifier maintenant** lance une vérification immédiate. **Marquer les e-mails importés comme lus** est désactivé par défaut : rien ne change donc dans votre boîte aux lettres. Lorsque le mode entièrement hors ligne est activé, aucun e-mail n'est vérifié.

## Vos coordonnées pour les courriers {#details}

Ouvrez **Vos coordonnées pour les courriers** et renseignez **Nom et prénom**, **Rue et numéro**, **Code postal**, **Ville** et, si vous le souhaitez, **Pays (facultatif)**. Choisissez **Enregistrer**. Les courriers de réponse de la [boîte de réception](help:inbox-deadlines#inbox) les utilisent comme expéditeur. Elles sont conservées uniquement sur cet ordinateur, chiffrées lorsque la protection est activée. StarkLLM n'envoie jamais de courriers.
