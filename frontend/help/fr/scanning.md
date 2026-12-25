---
title: Numériser des courriers
summary: Numérisez un courrier avec un scanner de votre réseau domestique, faites enregistrer votre scanner dans un dossier ou photographiez le courrier avec votre téléphone, et obtenez des pages bien lisibles.
keywords: numérisation, numériser, scanner, numériser un courrier, scanner réseau, imprimante, multifonction, chargeur, vitre, recto verso, pages, PDF, photo, téléphone, appareil photo, dpi, adresse, adresse IP
---

Il y a trois façons d'amener un courrier papier dans StarkLLM. Chacune se termine dans la **Boîte de réception**, où le courrier est lu comme n'importe quel autre document.

1. **Numériser un courrier** dans la **Boîte de réception** : un scanner de votre réseau domestique numérise directement dans StarkLLM, sans pilote à installer.
2. **Courriers depuis un dossier** : votre scanner, ou sa propre application, enregistre dans un dossier, et StarkLLM y récupère les courriers.
3. **Une photo avec votre téléphone** : l'application StarkLLM pour Android envoie la photo à cet ordinateur.

## Numériser avec le bouton de numérisation {#scan}

Beaucoup de scanners réseau et d'imprimantes multifonctions des dix dernières années peuvent numériser directement dans StarkLLM. Le scanner et cet ordinateur doivent être sur le même réseau domestique, et le sélecteur de confidentialité doit être sur **Connecté**.

1. Ouvrez la **Boîte de réception** et choisissez **Numériser un courrier**.
2. StarkLLM cherche pendant quelques secondes les scanners de votre réseau domestique. Choisissez le vôtre dans la liste. La première fois, un scanner trouvé sur le réseau est ajouté à la liste pour la prochaine fois.
3. Sous **Où se trouve le courrier ?**, choisissez **Sur la vitre** ou **Dans le chargeur**. Avec le chargeur, vous pouvez cocher **Recto verso** si votre scanner peut numériser les deux faces. Choisissez **Gris (idéal pour la lecture)** ou **Couleur**, puis l'**Espace de travail** qui reçoit le courrier.
4. Placez le courrier comme l'indique la fenêtre et choisissez **Numériser**. Les pages apparaissent sous forme de petites images.
5. Vérifiez les pages. **Pivoter** fait tourner une page, **Avancer** et **Reculer** changent l'ordre, **Retirer** enlève une page. **Numériser d'autres pages** ajoute les pages suivantes au même courrier.
6. Choisissez **Ajouter à la boîte de réception**. Toutes les pages deviennent un seul PDF, et StarkLLM commence à le lire.

Si vous fermez la fenêtre avant **Ajouter à la boîte de réception**, les pages sont supprimées. Rien n'est conservé d'une numérisation inachevée.

### Si aucun scanner n'est trouvé {#find}

Certains scanners ne répondent pas à la recherche, ou votre réseau domestique ne la transmet pas. Saisissez alors l'adresse du scanner dans **Adresse du scanner, par exemple 192.168.1.40** et choisissez **Ajouter un scanner**. L'adresse est indiquée sur l'écran du scanner ou sur sa page réseau, ou dans la liste des appareils de votre box. Si votre scanner utilise un autre port, ajoutez-le après deux-points, par exemple `192.168.1.40:8080`.

Vérifiez aussi que le scanner est allumé et connecté au même réseau que cet ordinateur, et qu'il ne s'agit pas d'un réseau invité. Si votre scanner ne peut pas numériser par le réseau, utilisez plutôt [Courriers depuis un dossier](help:letters-in#folder).

Seul l'administrateur de ce StarkLLM (son premier compte) peut ajouter un scanner ou le retirer de la liste avec **Retirer le scanner** (la corbeille à côté de son nom). Tout le monde peut numériser avec un scanner qui figure dans la liste.

### Messages du scanner {#messages}

- **Le chargeur est vide** : placez les pages dans le chargeur et choisissez de nouveau **Numériser**.
- **Bourrage papier dans le scanner** ou **Le capot ou le chargeur du scanner est ouvert** : dégagez le papier ou fermez le capot sur le scanner lui-même, puis numérisez à nouveau.
- **Le scanner est occupé** : quelqu'un d'autre numérise ou imprime. Attendez un instant.
- **Le scanner ne répond pas** : il est peut-être éteint, en veille ou sur un autre réseau. Réveillez-le et réessayez.
- **Le scanner se présente autrement qu'avant** : si vous avez remplacé ou réinitialisé le scanner, retirez-le de la liste et ajoutez-le à nouveau. Sinon, demandez à la personne qui s'occupe de votre réseau avant de continuer.

> **Remarque :** le bouton de numérisation ne communique qu'avec le scanner de votre réseau domestique. Vos pages vont du scanner à cet ordinateur et nulle part ailleurs. StarkLLM refuse les adresses sur internet. En mode **Hors ligne** et **Confidentiel**, le bouton de numérisation est désactivé ; passez à **Connecté** pour l'utiliser.

## Numériser dans un dossier {#folder}

Presque tous les scanners peuvent enregistrer dans un dossier, soit avec leurs propres boutons (« numériser vers un dossier » ou « numériser vers le PC »), soit avec le programme ou l'application fournis. Réglez-le pour enregistrer des fichiers PDF dans un dossier de cet ordinateur, puis ouvrez **Paramètres** > **Documents et lettres** > **Courriers depuis un dossier** et ajoutez ce dossier. Chaque nouvelle numérisation qui s'y trouve apparaît d'elle-même dans la **Boîte de réception**. Voir [Courriers depuis un dossier](help:letters-in#folder).

## Photographier un courrier avec votre téléphone {#phone}

Avec l'application StarkLLM pour Android associée à cet ordinateur, vous pouvez photographier un courrier et l'envoyer. L'ordinateur lit la photo ; voir [Envoyer une photo ou un document](help:phone#phone).

## Des pages bien lisibles {#tips}

StarkLLM lit chaque mot sur cet ordinateur. Plus la page est bonne, moins il y a d'erreurs dans les noms, les montants et les dates.

- Numérisez en gris à 300 dpi. La couleur n'est utile que pour les formulaires en couleur ; elle alourdit le fichier sans améliorer la lecture.
- Numérisez la page entière avec une petite marge blanche, à plat, sans pli sur le texte.
- Un courrier par numérisation. Un courrier de plusieurs pages ne pose pas de problème : numérisez toutes ses pages ensemble.
- Pour une photo : lumière du jour de côté, pas de flash, le téléphone tenu bien droit au-dessus de la page, et la page posée sur une table sombre pour que ses bords soient nets.

Les courriers en arabe et en persan sont lus de façon moins fiable que ceux en anglais et en allemand. Veuillez comparer les noms, les montants et les dates avec le courrier papier, comme l'explique [Lecture des photos et des scans](help:letters-in#ocr).
