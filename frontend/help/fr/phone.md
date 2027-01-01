---
title: Utiliser StarkLLM depuis votre téléphone
summary: Associez l'application StarkLLM pour Android à cet ordinateur pour poser des questions sur vos documents et envoyer des photos de courriers, chez vous ou en déplacement.
keywords: téléphone, smartphone, android, mobile, application, associer, code QR, réseau domestique, wifi, hors de chez vous, en déplacement, relais, photo, appareil photo, compagnon
---

Avec l'application StarkLLM pour Android, vous pouvez poser des questions sur vos documents et envoyer des photos de courriers depuis votre téléphone. Vos documents et le modèle d'IA restent sur cet ordinateur : le téléphone s'y connecte, de façon chiffrée, et seulement après que vous l'avez associé. La liaison avec le téléphone se configure dans l'application de bureau, sous **Paramètres** > **Téléphone**.

## Associer votre téléphone {#phone}

1. Installez l'application StarkLLM sur votre téléphone Android. L'application est pour l'instant en test fermé sur Google Play ; la page **Téléphone** explique comment y participer.
2. Connectez le téléphone au même réseau Wi-Fi que cet ordinateur.
3. Sur l'ordinateur, ouvrez **Paramètres** > **Téléphone**. À côté de **Autoriser un téléphone sur le réseau domestique**, cliquez sur **Activer**. Si Windows demande si StarkLLM peut être joint sur les réseaux, autorisez-le uniquement pour les réseaux privés (votre domicile).
4. Sous **Associer un téléphone**, cliquez sur **Afficher le code QR** et scannez-le avec l'application StarkLLM. Le code ne fonctionne qu'une fois et pendant peu de temps ; s'il a expiré, affichez-en un nouveau.
5. Le téléphone et l'ordinateur affichent maintenant les mêmes six chiffres. S'ils correspondent, appuyez sur **Autoriser** sur l'ordinateur. Un téléphone n'est associé qu'après votre autorisation, et **Ne pas autoriser** le refuse. Si vous ne faites rien pendant deux minutes, l'association s'arrête.

Ne montrez le code QR qu'à votre propre téléphone : quiconque le scanne peut utiliser StarkLLM depuis votre réseau domestique. Vous pouvez associer jusqu'à dix téléphones.

### Si le téléphone ne lit pas le code {#qr-tips}

- Tenez le téléphone immobile, avec tout le code dans l'image, ni trop près ni trop loin.
- Un écran très lumineux peut effacer le code. Baissez un peu la luminosité de l'écran de l'ordinateur.
- Le code sur l'ordinateur est grand et entouré d'une bordure blanche. Laissez la bordure libre : ne la couvrez pas et ne rendez pas la fenêtre si étroite que le code devient petit.
- Après une dizaine de secondes sans résultat, l'application le propose aussi. Vous pouvez aussi fermer l'appareil photo et appuyer sur **Coller le lien**. Sur l'ordinateur, **Copier le lien** sous le code donne le même lien que le code. Il ne fonctionne qu'une fois, comme le code : utilisez-le seulement pour votre propre téléphone.
- Si l'ordinateur n'a pas accepté le téléphone, l'application le dit. Appuyez sur **Scanner à nouveau** pour rouvrir l'appareil photo. Si le code a expiré, affichez-en un nouveau sur l'ordinateur.
- L'appareil photo s'ouvre seulement quand vous appuyez sur le bouton pour scanner, pas tout seul.

### Ce qu'un téléphone peut faire

Chaque téléphone associé figure sous **Téléphones associés**. Sous **Ce téléphone peut :**, choisissez :

- **Seulement poser des questions** : consulte les espaces de travail, les conversations, la boîte de réception et les échéances, et pose des questions. Il ne modifie rien.
- **Poser des questions et envoyer des documents** : envoie aussi des photos et des documents, supprime des conversations et marque des échéances comme traitées.
- **Poser des questions, envoyer et gérer cet ordinateur** : lance aussi une sauvegarde et peut passer StarkLLM entièrement hors ligne. Le téléphone demande d'abord votre empreinte digitale.

**Retirer** déconnecte immédiatement un téléphone. Il ne peut plus joindre StarkLLM tant que vous ne l'avez pas associé à nouveau.

### Envoyer une photo ou un document

Le téléphone envoie un document ou une photo à cet ordinateur, et l'ordinateur le lit. L'application vous dit comment cela s'est passé :

- Quand l'ordinateur l'a lu : « L'ordinateur l'a lu. Vous pouvez maintenant poser des questions à ce sujet. »
- Quand l'ordinateur ne peut pas le lire : « L'ordinateur ne peut pas lire ce fichier. » Ce message reste affiché jusqu'à ce que vous le fermiez, car aucune question ne trouvera ce document.
- Un fichier de plus de 100 Mo n'est pas envoyé. L'application le dit tout de suite : « Ce fichier dépasse 100 Mo ; l'ordinateur ne l'accepte pas. »
- Dans une conversation, un document que vous joignez apparaît comme une petite étiquette avec son nom au-dessus de la zone de message, jusqu'à ce que la réponse à votre question suivante soit arrivée. Le document accompagne cette question, donc l'ordinateur le regarde en premier.

Les photos sont lues sur l'ordinateur, dans les langues réglées sous [Lecture des photos et des scans](help:letters-in#ocr). Quand les chiffres d'une réponse peuvent venir d'une photo ou d'un scan, l'application affiche une ligne sous la première réponse à ce sujet et sur la page de ses sources : « Lu dans une image : veuillez vérifier les montants, les dates et les numéros sur l'original. »

### Échéances et rappels sur le téléphone

Le téléphone affiche les échéances que l'ordinateur a trouvées. Il garde aussi les échéances des 30 prochains jours, pour que les rappels arrivent même quand l'ordinateur est éteint. **Fait** sur le téléphone marque aussi l'échéance comme traitée sur l'ordinateur, pour un téléphone autorisé à envoyer des documents. Dans l'application, sous **Rappels d'échéances**, vous pouvez activer les rappels. Quand le téléphone est à la maison, il interroge l'ordinateur toutes les quelques heures. Quand l'ordinateur est éteint, les rappels arrivent quand même, à partir de la dernière liste lue par le téléphone. Aucun compte cloud n'est utilisé.

### Hors de chez vous

Lorsque la liaison avec le téléphone est activée, vous pouvez aussi activer **Téléphones hors de chez vous**. Cochez ensuite **Aussi hors de chez vous (directement ou via le relais)** pour chaque téléphone autorisé à l'utiliser. Le téléphone joint alors cet ordinateur depuis d'autres réseaux : directement lorsque les réseaux le permettent, sinon via le relais StarkLLM. La connexion reste chiffrée du téléphone jusqu'à cet ordinateur ; le relais ne transmet que des données chiffrées et ne voit jamais ni question, ni réponse, ni document.

Deux autres options apparaissent : **Essayer d’abord une connexion directe (plus rapide ; le relais reste la solution de repli)**, et **Ouvrir un port sur le routeur pour les connexions directes (UPnP / NAT-PMP)**, qui reste désactivée tant que vous ne l'activez pas.

### Quand le téléphone ne parvient pas à se connecter

- Le téléphone ne peut joindre StarkLLM que si cet ordinateur est allumé et que StarkLLM est en cours d'exécution.
- Dans les modes de confidentialité Hors ligne et Confidentiel, la liaison avec le téléphone est fermée. Repassez en mode **Connecté** pour l'utiliser à nouveau. Voir [Sélecteur de confidentialité](help:privacy).
- Cliquez sur **Désactiver** à côté de **Autoriser un téléphone sur le réseau domestique** pour fermer la liaison pour tous les téléphones.
- Une application ouverte remarque en 15 secondes environ quand l'ordinateur n'est plus là, quand il est revenu ou quand il a retiré le téléphone. Si l'ordinateur a retiré le téléphone, l'application dit qu'il n'est plus associé, et vous l'associez à nouveau.
