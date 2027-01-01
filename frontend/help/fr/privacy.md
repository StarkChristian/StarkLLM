---
title: Sélecteur de confidentialité et réseau
summary: Choisissez Connecté, Hors ligne ou Confidentiel, voyez ce que bloque chaque mode et vérifiez chaque connexion établie par StarkLLM.
keywords: confidentialité, vie privée, hors ligne, entièrement hors ligne, confidentiel, connecté, internet, réseau, connexions, télémétrie, cookies, règles des sites, outils locaux, journal réseau, exporter
---

StarkLLM n'envoie rien tant que vous n'activez pas une fonction en ligne. Les rares exceptions sont nommées ici : les téléchargements de modèles au premier démarrage, la recherche de mises à jour (si vous l'autorisez), les tâches web que vous lancez et la liaison avec le téléphone hors de chez vous via le relais StarkLLM. Le sélecteur de confidentialité de la barre supérieure vous permet de couper toutes les connexions d'un coup, et **Paramètres** > **Confidentialité et autorisations** affiche chaque connexion établie par l'application.

## Les trois modes de confidentialité {#levels}

Le sélecteur se trouve au bout de la barre supérieure, sur chaque page. Il a trois positions :

- **Connecté** : les fonctions Internet que vous avez activées sont autorisées, par exemple la recherche web, les tâches web, les mises à jour, les téléchargements de modèles, les fournisseurs d'IA en ligne et la liaison avec le téléphone.
- **Hors ligne** : StarkLLM n'envoie rien vers Internet. La recherche web, les tâches web, les mises à jour, les téléchargements, les fournisseurs d'IA en ligne, les serveurs d'outils et la liaison avec le téléphone sont désactivés. Tout ce qui se trouve sur cet ordinateur continue de fonctionner : la conversation, les documents, la recherche et le modèle d'IA.
- **Confidentiel** : comme Hors ligne, et en plus StarkLLM n'exécute aucune tâche dans un dossier de projet et ses boutons de copie ne mettent rien dans le presse-papiers. StarkLLM n'envoie jamais vos documents hors de cet ordinateur.

Maintenez le pointeur sur une position pour lire ce qu'elle autorise. Un mode plus privé s'applique immédiatement. Un mode moins privé demande d'abord confirmation : choisissez **Passer à « Connecté »** (ou **Passer à « Hors ligne »**) pour confirmer, ou **Rester privé** pour garder le mode actuel. Hors ligne et Confidentiel arrêtent aussi ce qui est en cours à ce moment-là : les téléchargements et les réponses en ligne s'arrêtent aussitôt. Deux exceptions : une recherche web déjà lancée peut durer encore quelques secondes et, avec Docker, un téléchargement déjà commencé du moteur lui-même va jusqu'au bout. Le commutateur est aussi un badge : son mot indique à tout moment dans quel mode se trouve StarkLLM, **Connecté**, **Hors ligne** ou **Confidentiel**. Son texte au survol dit : « Connecté : les fonctions Internet que vous avez activées sont autorisées (recherche web, tâches web, mises à jour, téléchargements de modèles, fournisseurs d'IA en ligne, liaison avec le téléphone). Chaque connexion figure dans Paramètres > Confidentialité et autorisations. » « Hors ligne : rien ne part vers Internet. Pas de recherche web, de tâches web, de mises à jour, de téléchargements, de fournisseurs d'IA en ligne, de serveurs d'outils ni de liaison avec le téléphone. Tout ce qui se trouve sur ce PC continue de fonctionner. » « Confidentiel : comme Hors ligne, et en plus StarkLLM n'exécute aucune tâche dans un dossier de projet et ne copie rien dans le presse-papiers. Vos documents ne quittent jamais ce PC. »

Le mode est conservé après un redémarrage et il est appliqué par l'application et son moteur, pas seulement par la page. Tant que vous êtes en mode Hors ligne ou Confidentiel, l'interrupteur **Recherche web** et le mode **Tâche web** de la conversation apparaissent désactivés ; ce que vous aviez activé revient lorsque vous repassez en mode Connecté.

> **Note :** Le premier démarrage nécessite Internet une fois, pour télécharger le moteur et un modèle d'IA. Faites-le avant de passer en mode Hors ligne.

Dans l'application de bureau, le menu de la zone de notification affiche aussi le mode actuel.

## La page Confidentialité et autorisations {#settings}

Ouvrez **Paramètres** > **Confidentialité et autorisations**. Vous y trouverez :

- **Mode de confidentialité** : le même sélecteur que dans la barre supérieure, avec une courte explication.
- **Ce que chaque mode bloque** : un tableau qui montre, fonction par fonction, ce qui est **Autorisé** et ce qui est **Désactivé** dans chaque mode.
- Dans l'application de bureau, la section consacrée à **Lucy by StarkLLM**, la fenêtre de navigateur utilisée pour les tâches web : **Supprimer ses cookies et connexions**, votre choix pour les **Bandeaux de cookies dans les tâches web** (**Accepter**, **Uniquement les nécessaires**, ou pas encore décidé), les règles de sites que vous avez définies (« toujours autorisé » ou « jamais », chacune avec **Retirer**), **Outils locaux de cet ordinateur** et **Tâches web planifiées**. Voir [Tâches web](help:web-tasks).
- **Connexions** : la liste de toutes les connexions sortantes de l'application et de son moteur, avec l'heure, la destination, le motif, la taille et le résultat.

Au-dessus de la liste, vous pouvez afficher **Toutes** les connexions, uniquement celles qui **Ont quitté l'ordinateur**, ou uniquement celles qui ont été **Bloquées**. Décochez **En direct** pour que la liste cesse de se mettre à jour, utilisez **Actualiser** pour la mettre à jour vous-même, exportez-la en **CSV** ou **JSON**, ou effacez-la avec **Vider la liste**.

La liste affiche l'hôte et la taille, jamais une adresse de page, un terme de recherche ou un nom de fichier. Elle est conservée uniquement sur cet ordinateur. StarkLLM n'envoie aucune donnée d'utilisation (télémétrie), quel que soit le mode.

Les programmes que StarkLLM ne contrôle pas, comme Ollama lui-même, Docker ou votre propre navigateur, ne figurent pas dans cette liste.

Le journal du moteur de StarkLLM désigne un document seulement par un numéro, pas par son nom ni par son dossier. Le journal du moteur sans Docker ne garde que ses trois derniers démarrages.
