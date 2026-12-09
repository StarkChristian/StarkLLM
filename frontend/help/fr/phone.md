---
title: Utiliser StarkLLM depuis votre téléphone
summary: Associez l'application StarkLLM pour Android à ce PC pour poser des questions sur vos documents et envoyer des photos de courriers, chez vous ou en déplacement.
keywords: téléphone, smartphone, android, mobile, application, associer, code QR, réseau domestique, wifi, hors de chez vous, en déplacement, relais, photo, appareil photo, compagnon
---

Avec l'application StarkLLM pour Android, vous pouvez poser des questions sur vos documents et envoyer des photos de courriers depuis votre téléphone. Vos documents et le modèle d'IA restent sur ce PC : le téléphone s'y connecte, de façon chiffrée, et seulement après l'avoir associé. La liaison avec le téléphone se configure dans l'application de bureau, sous **Paramètres** > **Applications et connexions** > **Téléphone**.

## Associer votre téléphone {#phone}

1. Installez l'application StarkLLM sur votre téléphone Android. L'application est pour l'instant en test fermé sur Google Play ; la page **Téléphone** explique comment y participer.
2. Connectez le téléphone au même réseau Wi-Fi que ce PC.
3. Sur le PC, ouvrez **Paramètres** > **Applications et connexions** > **Téléphone**. À côté de **Autoriser un téléphone sur le réseau domestique**, cliquez sur **Activer**. Si Windows demande si StarkLLM peut être joint sur les réseaux, autorisez-le uniquement pour les réseaux privés (votre domicile).
4. Sous **Associer un téléphone**, cliquez sur **Afficher le code QR** et scannez-le avec l'application StarkLLM. Le code ne fonctionne qu'une fois et pendant peu de temps ; s'il a expiré, affichez-en un nouveau.

Ne montrez le code QR qu'à votre propre téléphone : quiconque le scanne peut utiliser StarkLLM depuis votre réseau domestique. Vous pouvez associer jusqu'à dix téléphones.

### Ce qu'un téléphone peut faire

Chaque téléphone associé figure sous **Téléphones associés**. Sous **Ce téléphone peut :**, choisissez :

- **Seulement poser des questions** : consulte les espaces de travail, les conversations, la boîte de réception et les échéances, et pose des questions. Il ne modifie rien.
- **Poser des questions et envoyer des documents** : envoie aussi des photos et des documents, supprime des conversations et marque des échéances comme traitées.
- **Poser des questions, envoyer et gérer ce PC** : lance aussi une sauvegarde et peut passer StarkLLM entièrement hors ligne. Le téléphone demande d'abord votre empreinte digitale.

**Retirer** déconnecte immédiatement un téléphone. Il ne peut plus joindre StarkLLM tant que vous ne l'avez pas associé à nouveau.

### Hors de chez vous

Lorsque la liaison avec le téléphone est activée, vous pouvez aussi activer **Téléphones hors de chez vous**. Cochez ensuite **Aussi hors de chez vous (directement ou via le relais)** pour chaque téléphone autorisé à l'utiliser. Le téléphone joint alors ce PC depuis d'autres réseaux : directement lorsque les réseaux le permettent, sinon via le relais StarkLLM. La connexion reste chiffrée du téléphone jusqu'à ce PC ; le relais ne transmet que des données chiffrées et ne voit jamais ni question, ni réponse, ni document.

Deux autres options apparaissent : **Essayer d’abord une connexion directe (plus rapide ; le relais reste la solution de repli)**, et **Ouvrir un port sur le routeur pour les connexions directes (UPnP / NAT-PMP)**, qui reste désactivée tant que vous ne l'activez pas.

### Quand le téléphone ne parvient pas à se connecter

- Le téléphone ne peut joindre StarkLLM que si ce PC est allumé et que StarkLLM est en cours d'exécution.
- Dans les modes de confidentialité Hors ligne et Confidentiel, la liaison avec le téléphone est fermée. Repassez en mode **Connecté** pour l'utiliser à nouveau. Voir [Sélecteur de confidentialité](help:privacy).
- Cliquez sur **Désactiver** à côté de **Autoriser un téléphone sur le réseau domestique** pour fermer la liaison pour tous les téléphones.
