---
title: Boîte de réception et échéances
summary: Voyez ce que StarkLLM a lu dans vos courriers, marquez-les comme traités, suivez les échéances avec des rappels et des fichiers de calendrier, et rédigez des lettres de réponse.
keywords: boîte de réception, courriers, lettres, courrier, échéances, date limite, paiement, rappel, calendrier, ics, dossiers, arnaque, lettre de réponse, conseiller fiscal, comptable, exporter, zip
---

La **Boîte de réception** montre ce que StarkLLM a lu dans chaque nouveau courrier ou document : expéditeur, type, date, références, montants et dates. Tout est lu sur cet ordinateur selon des règles fixes, mot pour mot depuis vos documents. Vérifiez le courrier avant d'agir.

## Traiter votre boîte de réception {#inbox}

Ouvrez **Boîte de réception** dans la barre latérale. Elle comporte quatre onglets : **Nouveau**, **Dossiers**, **Échéances** et **Tous les documents**.

1. Dans **Nouveau**, chaque courrier affiche ce que StarkLLM y a trouvé. Cliquez sur une valeur pour la voir mise en évidence sur la page du courrier.
2. Une fois un courrier traité, cliquez sur **Terminé**. Pour le faire revenir, cliquez sur **Nouveau** sur ce courrier. S'il y a plusieurs nouveaux courriers, vous pouvez utiliser **Tout marquer comme traité**.
3. Pour donner votre propre titre à un courrier, cliquez sur le crayon (**Renommer**), tapez le titre et enregistrez.

**Dossiers** regroupe les courriers d'un même expéditeur, avec leurs références et la prochaine date. Cliquez sur un dossier pour ouvrir ses courriers.

Certains courriers portent une étiquette d'avertissement, par exemple **Arnaque possible : ne payez pas avant d'avoir vérifié auprès de l'expéditeur**. Ne contactez un tel expéditeur qu'au moyen d'une adresse ou d'un numéro de téléphone que vous connaissez déjà.

### Rédiger un courrier de réponse

Pour de nombreux courriers, le bouton **Courrier de réponse** apparaît. Choisissez ce que le courrier doit faire, par exemple **Résilier un contrat ou un abonnement** ou **Demander un délai de paiement ou un échéancier**. Le modèle d'IA local rédige un brouillon à partir des faits du courrier et de vos informations saisies dans **Vos coordonnées pour les courriers**. Complétez les parties entre crochets, vérifiez les échéances affichées à côté, puis utilisez **Copier**, **Word** ou **PDF**. StarkLLM n'envoie jamais de courriers : imprimez-la ou enregistrez-la, signez-la et envoyez-la vous-même. Le brouillon ne constitue pas un conseil juridique.

### Exporter pour votre conseiller fiscal

**Exporter pour mon conseiller fiscal** réunit dans un fichier ZIP les courriers financiers et les justificatifs d'une année, renommés et classés dans des dossiers, avec un tableau récapitulatif. Choisissez l'année et les espaces de travail, vérifiez la liste, puis **Enregistrer le ZIP…**. Vous pouvez définir un mot de passe facultatif pour le ZIP. Rien n'est envoyé nulle part.

## Échéances et rappels {#deadlines}

L'onglet **Échéances** liste chaque échéance, date de paiement, date de préavis et rendez-vous trouvés dans vos courriers, avec la phrase, le fichier, la page et la ligne d'où ils proviennent. Il suit l'espace de travail ouvert. Les tâches issues des réunions y figurent aussi.

- **Me le rappeler** : choisissez **7 jours avant**, **3 jours avant**, **1 jour avant** ou **Le jour même**. Les rappels arrivés à échéance et les échéances dépassées apparaissent sous **Échéances à examiner** dans le **Tableau de bord**, où vous pouvez cliquer sur **Terminé** ou **Compris**.
- **Terminé** marque une échéance comme traitée ; le courrier reste dans la boîte de réception. **Non terminé** l'annule. Cochez **Afficher les terminées** pour les revoir.
- **Ajouter au calendrier** (l'icône de calendrier) enregistre une échéance dans un fichier de calendrier. Cochez-en plusieurs et utilisez **Ajouter la sélection au calendrier**, ou utilisez **Tout ajouter au calendrier** pour toutes les échéances à partir d'aujourd'hui. Ouvrez le fichier avec Outlook, Google Agenda ou votre téléphone.

Vous pouvez aussi demander dans le chat jusqu'à quand vous pouvez résilier un contrat. Si le contrat indique une fin claire et un délai de préavis clair, la réponse affiche la fin, le délai et le dernier jour, afin que vous puissiez les vérifier. Si le contrat laisse place au doute, StarkLLM n'indique aucun jour et renvoie à la clause du contrat. La liste des échéances n'affiche pas la fin d'un contrat comme dernier jour pour donner le préavis. La réponse peut être fausse : vérifiez un délai important dans le contrat.

Les rappels et les fichiers de calendrier restent sur cet ordinateur jusqu'à ce que vous les ouvriez ou les partagiez vous-même.

Au-dessus des échéances, choisissez **Liste** ou **Calendrier**. Le calendrier affiche un mois : utilisez **Mois précédent**, **Mois suivant** et **Aujourd'hui**, et cliquez sur un jour pour voir ses échéances. Il peut remonter jusqu'à deux mois en arrière. Des marques signalent une **Échéance**, un **Dernier jour pour donner le préavis** et une échéance marquée **Terminé**. Dans le calendrier, **Terminé**, **Non terminé** et **Ajouter au calendrier** fonctionnent comme dans la liste. Le calendrier suit celui que vous avez choisi sous **Apparence et langue** ; pour le persan, c'est le calendrier hégirien solaire.

## Rappels avant les échéances {#hints}

Quand une échéance approche, StarkLLM affiche un rappel avec le fichier, la page et la ligne d'où elle provient, par exemple « Le dernier jour pour résilier auprès de … est le … (dans 12 jours). », « Un paiement à … est dû le … (…). », « Vous avez un rendez-vous avec … le … (…). » ou « Une échéance du courrier de … est dépassée : … (…). ». Les rappels viennent des dates trouvées selon des règles fixes dans vos courriers, pas du modèle d'IA : vérifiez donc le courrier avant d'agir. La dernière étape avant une échéance compte les jours ouvrés.

- Dans le **Tableau de bord**, sous **Rappels avant les échéances**, chaque échéance a sa propre carte. Trois au plus s'affichent à la fois, et une ligne indique combien il en reste.
- **Ouvrir le courrier** l'affiche. **Terminé** marque l'échéance comme traitée ; le courrier reste dans la boîte de réception.
- **Pas maintenant** masque le rappel jusqu'à ce que la date approche. **Pas pour ce courrier** arrête les rappels pour cette échéance.
- Quand un courrier permet une résiliation ou une contestation, la carte propose aussi **Préparer la lettre de résiliation** ou **Préparer la lettre de contestation**. C'est à vous de vérifier et de modifier le brouillon.
- Dans l'onglet **Échéances**, **Afficher des rappels avant les échéances** désactive et réactive tous les rappels. Une échéance dont les rappels sont désactivés indique « Les rappels sont désactivés pour ce courrier. » avec **Les réactiver**.

## Vérifier mon courrier {#check-letter}

**Vérifier mon courrier** relit un courrier que vous écrivez ou collez vous-même, avant que vous l'envoyiez. Il indique seulement des endroits à regarder de nouveau : il ne modifie jamais votre courrier et ne dit jamais qu'un courrier est juste.

1. Dans la boîte de réception, cliquez sur **Vérifier mon courrier**.
2. Collez ou écrivez votre courrier dans la zone.
3. Si votre courrier répond à un courrier de votre boîte de réception, choisissez celui-ci sous **Le courrier auquel vous répondez**. Avec **Aucun : seuls les jours de la semaine sont vérifiés**, StarkLLM regarde seulement si chaque jour de la semaine correspond à sa date.
4. Cliquez sur **Vérifier le courrier**. Rien n'est vérifié avant votre clic.

Le panneau **Seconde vérification** liste les endroits à regarder : une date, un montant, un IBAN ou un numéro qui ne figure pas dans le courrier auquel vous répondez, ou un jour de la semaine qui ne correspond pas à sa date. Chaque endroit a deux boutons. **Afficher** sélectionne ses mots dans votre courrier. **J’ai vérifié** masque seulement l'indication ; StarkLLM ne confirme jamais qu'un texte est juste. Si rien n'est trouvé, le panneau dit que cela ne veut pas dire que tout est juste.

**Relire une fois** ajoute une seconde lecture par un modèle d'IA de cet ordinateur. Ce qu'il remarque est signalé par « Une seconde lecture a relevé ceci ; veuillez vérifier. » Si le courrier est trop long, l'ordinateur trop lent ou si aucun modèle ne peut le faire, le panneau le dit et garde la vérification rapide.

Les mêmes indications apparaissent aussi sous le brouillon d'une [lettre de réponse](help:inbox-deadlines#inbox).
