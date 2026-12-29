---
title: Tâches web et terminal
summary: Laissez StarkLLM effectuer une tâche sur des sites web dans son propre navigateur, la répéter selon un planning ou travailler dans un dossier de projet, en demandant toujours avant les étapes risquées.
keywords: tâche web, navigateur, Lucy by StarkLLM, site web, vols, prix, reprendre la main, arrêter, planifier, répéter, terminal, dossier de projet, commandes, fichiers, bandeau de cookies
---

Avec une tâche web, StarkLLM travaille pour vous sur des sites web, par exemple pour comparer des prix. Il utilise sa propre fenêtre de navigateur, **Lucy by StarkLLM**, jamais votre propre navigateur. Les tâches web et le terminal ne fonctionnent que dans l'application de bureau sous Windows, pas encore sur Mac. Les tâches web nécessitent que le sélecteur de confidentialité soit sur **Connecté**.

## Lancer une tâche web {#start}

1. Dans la conversation, ouvrez le menu **+** et choisissez **Tâche web** sous **Modes**. Une pastille bleue **Tâche web** apparaît dans la zone de message.
2. Tapez la tâche, par exemple « Trouve le train le moins cher de Berlin à Hambourg vendredi prochain », et envoyez-la.
3. StarkLLM ouvre sa fenêtre de navigateur. Une carte dans la conversation liste les étapes.

Pendant que l'IA travaille, un cadre violet entoure la page et vos clics ne l'atteignent pas. Pour faire quelque chose vous-même, choisissez **Reprendre la main** ; quand vous avez terminé, choisissez **Rendre la main à StarkLLM**. **Arrêter** dans la fenêtre du navigateur met fin à la tâche, tout comme la fermeture de la fenêtre.

StarkLLM vous demande avant d'agir :

- Avant un clic qui peut réserver, envoyer ou supprimer, la carte vous demande de choisir **Autoriser ce clic** ou **Ne pas autoriser**.
- Payer, acheter, faire des virements et se connecter sont toujours vos propres étapes. StarkLLM ne clique pas sur un bouton qu'il reconnaît comme un paiement, un achat ou un transfert d'argent, même après un oui : la tâche s'arrête avant et vous indique l'étape qui vous reste. S'il n'est pas sûr, il vous demande d'abord.
- StarkLLM regarde aussi la page elle-même et, en cas de doute, il demande au lieu de s'arrêter. Quand plusieurs signes de paiement se rejoignent (par exemple une page de paiement avec un champ pour une carte, ou un formulaire pour un numéro de compte et un montant), il n'appuie sur aucun bouton qui déclenche une action et n'envoie rien du formulaire, quel que soit le texte du bouton ; la tâche s'arrête là et vous indique l'étape qui vous reste. Quand il n'y a qu'un seul signe (par exemple une carte enregistrée, ou un total avec un moyen de payer), il vous demande d'abord. Choisissez **Autoriser ce clic** seulement si le clic ne paie pas, n'achète pas et ne vous connecte pas ; sinon choisissez **Ne pas autoriser** et faites-le vous-même. Un bouton dont le nom entier est un mot de paiement, comme « Acheter maintenant », arrête toujours la tâche.
- StarkLLM ne saisit jamais de mots de passe, de données de paiement ni de codes, ne répond jamais à une vérification destinée à prouver que vous êtes une personne et ne coche jamais une case qui accepte des conditions. Faites ces étapes vous-même dans la fenêtre, puis appuyez sur **Continuer** (ou **Passer**).
- Avant de travailler sur un site de banque, de paiement, de santé ou d'administration, il demande : **Autoriser pour cette tâche**, **Toujours autoriser ce site**, **Pas maintenant** ou **Jamais sur ce site**. Les sites pour adultes sont bloqués.
- Au premier bandeau de cookies, il vous demande une seule fois si vous voulez **Accepter** les cookies ou **Uniquement les nécessaires**, et retient votre réponse pour tous les sites web.

Une fois la tâche terminée, la réponse reste dans la conversation. Vous pouvez choisir **Enregistrer cette page dans l’espace de travail** et poser des questions à son sujet plus tard. **Ouvrir Lucy by StarkLLM** ouvre le navigateur pour votre propre usage. Les tâches web fonctionnent bien mieux avec un modèle local plus grand (14B ou plus).

## Le navigateur pour vous-même {#browser}

Le grand bouton **Ouvrir le navigateur**, au-dessus du menu, ouvre la fenêtre du navigateur à tout moment. Il indique aussi quand Lucy a besoin de vous ; sa question se trouve dans la conversation.

- Écrivez en haut une adresse web ou une recherche. Les recherches vont à DuckDuckGo, et seulement quand vous appuyez sur `Enter`.
- Vous pouvez ouvrir plusieurs onglets, garder des pages dans **Favoris** et retrouver les pages visitées dans **Historique**. Les deux restent chiffrés, uniquement sur cet ordinateur.
- La page de démarrage montre **Souvent utilisés** et **Reprendre où vous en étiez**. **Effacer l’historique** vide les deux.

Le navigateur est désactivé en mode **Hors ligne** et **Confidentiel**.

## Tâches web planifiées {#scheduled}

Après une tâche web terminée, choisissez **Répéter cette tâche**, sélectionnez **tous les jours** ou **chaque semaine**, un jour et une heure, et cliquez sur **Planifier**. Une tâche planifiée s'exécute d'elle-même tant que StarkLLM fonctionne et est en ligne. Elle se contente de regarder : chaque question reçoit la réponse « non », elle n'achète, ne réserve et n'envoie donc jamais rien. Elle n'utilise vos connexions que si vous cochez **Peut utiliser vos connexions de Lucy by StarkLLM**. Une notification vous prévient quand une réponse a changé. Si une exécution s'arrête avant une étape qui vous revient, elle ne compte pas comme terminée : la dernière réponse reste telle qu'elle était.

Gérez-les dans **Paramètres** > **Confidentialité et autorisations**, sous **Tâches web planifiées** : **Exécuter maintenant**, **Mettre en pause**, **Retirer** et **Dernière réponse**.

## Travailler dans un dossier de projet {#project-folder}

Activez d'abord **Afficher le terminal dans le menu +** dans **Paramètres** > **Confidentialité et autorisations**. Ouvrez ensuite le menu **+** dans la conversation, choisissez **Terminal** sous **Modes** et choisissez un dossier de projet (pas un lecteur entier, ni votre dossier utilisateur, ni un dossier système). StarkLLM peut alors lire et modifier ses fichiers et y exécuter des commandes. Cela fonctionne aussi en mode Hors ligne, mais pas en mode Confidentiel.

- Chaque modification de fichier est d'abord présentée : **Appliquer cette modification**, **Appliquer toutes les modifications de cette tâche** ou **Ne pas modifier**.
- Chaque commande demande : **Exécuter une fois** ou **Ne pas exécuter**. Seules les commandes `git status`, `git diff`, `git log`, `git show` et `git branch` proposent aussi **Autoriser cette commande pour la tâche**. Les tests, les scripts, les commandes qui utilisent internet et les commandes enchaînées (plusieurs commandes sur une ligne) demandent à chaque fois. La question montre la commande exactement comme elle s'exécute : les caractères invisibles sont écrits sous la forme `⟨U+200B⟩`, et chaque partie d'une commande enchaînée est listée sur une ligne à part. Quelques commandes qui se contentent de consulter s'exécutent sans demander.
- StarkLLM peut redemander une confirmation dans une fenêtre à part. Si vous ne la voyez pas, cliquez sur StarkLLM dans la barre des tâches.
- Après la tâche, **Annuler les modifications des fichiers** remet les fichiers dans leur état d'origine. Les changements effectués par des commandes, comme des paquets installés, ne sont pas annulés.

Pour ne plus utiliser le dossier, cliquez sur le **x** (**Ne plus utiliser ce dossier**) de la pastille **Terminal** dans la zone de message.
