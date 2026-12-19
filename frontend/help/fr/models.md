---
title: Modèles d'IA
summary: Choisissez, téléchargez et supprimez des modèles d'IA dans le Hub de modèles, voyez lesquels conviennent à ce PC et réglez la façon dont les réponses sont générées.
keywords: modèle, modèles, modèle d'IA, hub de modèles, télécharger un modèle, installer, supprimer un modèle, changer de modèle, ollama, cloud, clé API, température, carte graphique, GPU, mémoire, recommandé
---

StarkLLM répond avec un modèle d'IA qui fonctionne sur ce PC. Au premier démarrage, l'application de bureau choisit un modèle adapté à votre matériel, et le tableau de bord explique ce choix une seule fois. Vous pouvez changer de modèle à tout moment.

## Le Hub de modèles {#hub}

Ouvrez le Hub de modèles avec le bouton **Modèle d'IA** près du bas de la barre latérale (il affiche le modèle utilisé), ou appuyez sur `Ctrl+K` et choisissez **Hub de modèles et sélecteur**.

En haut, le hub affiche **Ce PC** (mémoire, carte graphique, espace disque libre) ainsi que le modèle que StarkLLM recommande pour lui, et pourquoi. Il peut aussi indiquer un modèle **Pour les questions sur des images**.

Le hub comporte deux onglets :

- **Modèles recommandés** : les modèles que vous pouvez télécharger. Filtrez-les par catégorie (par exemple **Programmation**, **Images** ou **Compacts**). Chaque carte indique la taille du téléchargement et si le modèle convient à ce PC : **Convient bien**, **Juste (plus lent)** ou **Ne convient pas**, avec la raison en une ligne. Les meilleurs portent la mention **Recommandé pour ce PC**.
- **Modèles locaux installés** : les modèles déjà présents sur ce PC. Celui qui est utilisé est marqué **Actif**.

Pour télécharger un modèle, choisissez **Installer le modèle** sur sa carte. Une barre indique la progression et, après quelques secondes, le temps restant. Vous pouvez aussi taper le nom de n'importe quel modèle Ollama dans la zone en haut et choisir **Télécharger le modèle**.

Pour changer de modèle, choisissez **Choisir comme actif** (premier onglet) ou **Utiliser ce modèle** (second onglet). Pour libérer de l'espace disque, choisissez **Supprimer** sur un modèle installé et confirmez.

Dans l'application de bureau, les modèles installés indiquent aussi dans quelle mesure ils conviennent aux tâches web.

> **Note :** Le téléchargement nécessite que le sélecteur de confidentialité soit sur **Connecté**. Les modèles déjà présents sur ce PC fonctionnent dans tous les modes. Seul l'administrateur de ce StarkLLM peut installer ou supprimer des modèles ; les autres comptes choisissent parmi les modèles installés.

## Paramètres du modèle {#settings}

Ouvrez **Paramètres** > **Réponses et modèle d'IA** > **Paramètres du modèle**.

Sous **Fournisseur d'inférence IA**, choisissez :

- **Ollama local** : le modèle fonctionne sur ce PC. Choisissez-le sous **Modèle Ollama local** ; la liste indique dans quelle mesure chaque modèle convient à ce PC.
- **API personnalisée / cloud** : un service en ligne ou un autre programme qui parle le même langage. Saisissez l'**URL de base**, la **Clé API** et l'**ID du modèle**, ou partez de l'un des **Préréglages rapides**. Si l'adresse n'est pas sur ce PC, StarkLLM vous avertit que vos questions et les passages de documents trouvés pour y répondre sont envoyés à ce service, et la conversation l'indique tant qu'il est actif. Les services en ligne ne fonctionnent pas tant que le [sélecteur de confidentialité](help:privacy#levels) est sur Hors ligne ou Confidentiel. L'application de bureau garde la clé dans le magasin de clés protégé de cet ordinateur et ne l'affiche plus ; elle ne fait pas partie d'une sauvegarde.

En dessous, vous pouvez affiner les réponses :

- **Température** : des valeurs plus élevées rendent les réponses plus créatives, des valeurs plus basses plus prévisibles.
- **Top P** : contrôle la variété du choix des mots.
- **Tokens max.** : la longueur maximale d'une réponse. Laissez le champ vide pour utiliser la limite propre au modèle.

Choisissez **Enregistrer les paramètres** pour conserver vos modifications, ou **Rétablir les valeurs par défaut** pour revenir aux valeurs standard.
