---
title: Premiers pas
summary: Ce qui se passe au premier démarrage, comment fonctionne la visite guidée, où trouver de l'aide et qui est Lucy.
keywords: démarrer, premier démarrage, installation, configuration, bienvenue, visite, visite guidée, guide, aide, centre d'aide, F1, Lucy, robot, introduction, débutant
---

StarkLLM est un assistant privé pour vos courriers et vos documents. Il fonctionne sur cet ordinateur : vos fichiers, vos conversations et les réponses restent ici.

## Le premier démarrage {#first-start}

Lorsque StarkLLM s'ouvre pour la première fois, la page **Bienvenue dans StarkLLM** vérifie que tout ce dont il a besoin est prêt : le **Serveur API du backend**, le **Moteur Ollama**, un modèle de texte et un modèle d'embedding. Au premier lancement, le moteur peut mettre une ou deux minutes à démarrer. La page patiente et ouvre l'application d'elle-même dès que tout est prêt.

- **Revérifier l'état** relance la vérification.
- **Passer / Continuer quand même** ouvre l'application même si un élément n'est pas encore prêt.

StarkLLM crée ensuite votre premier espace de travail, appelé « Mes documents », pour que vous puissiez ajouter un courrier tout de suite. Une petite carte, **Modèle d'IA choisi pour cet ordinateur**, explique une seule fois quel modèle d'IA a été choisi pour votre ordinateur. Vous pourrez en choisir un autre plus tard dans le Hub de modèles.

## La visite guidée {#tour}

La visite vous montre les endroits les plus importants en huit courtes étapes : la conversation, l'ajout de documents, les espaces de travail, le sélecteur de confidentialité, les échéances et la boîte de réception, les tâches web, votre téléphone, et les paramètres et thèmes.

1. Lisez l'étape et regardez la partie de la fenêtre qu'elle désigne.
2. Appuyez sur **Suivant** pour continuer, ou sur **Retour** pour revoir l'étape précédente.
3. Appuyez sur **Passer** pour fermer la visite. Elle ne s'ouvre plus d'elle-même ensuite ; vous pouvez la relancer dans le Centre d'aide.
4. Appuyez sur **Ne plus afficher** si vous ne voulez pas que la visite s'ouvre d'elle-même.

Vous pouvez revoir la visite à tout moment : ouvrez le Centre d'aide et appuyez sur **Relancer la visite**.

## StarkLLM sur Mac {#mac}

À partir de la version 2.9.0, StarkLLM existe pour Mac. C'est la première version pour Mac.

- **Il vous faut** : un Mac avec puce Apple (M1 ou plus récent), macOS 15 ou plus récent, 8 Go de mémoire (16 Go ou plus, c'est mieux), 15 Go d'espace libre et Ollama, qui fait fonctionner les modèles d'IA. Les Mac Intel ne sont pas pris en charge.
- **Installer** : ouvrez le fichier .dmg et faites glisser StarkLLM dans le dossier Applications.
- **Le premier démarrage** : macOS peut indiquer que StarkLLM est une app téléchargée sur Internet et demander si vous voulez l'ouvrir. Il ajoute qu'Apple a vérifié l'app à la recherche de logiciels malveillants et n'en a trouvé aucun. Cliquez sur **Ouvrir**. macOS ne le demande que la première fois. StarkLLM est signée et vérifiée par Apple ; vous n'avez aucun réglage de macOS à modifier.
- **Le trousseau** : macOS peut demander si StarkLLM peut utiliser sa clé dans le trousseau (« StarkLLM Safe Storage »). StarkLLM s'ouvre sans attendre votre réponse. Tant que vous n'avez pas choisi « Autoriser », il ne peut ni ouvrir ni enregistrer les mots de passe et les clés, et il vous le dit.
- **Pas encore disponible sur Mac** : les tâches web dans la fenêtre de navigateur propre à StarkLLM, le terminal, les connexions qui démarrent un programme, l'enregistrement du son du Mac lui-même pendant une réunion et l'installation automatique des mises à jour. StarkLLM vous signale une nouvelle version et propose d'ouvrir la page de téléchargement.

## Obtenir de l'aide {#help}

Le Centre d'aide explique chaque partie de StarkLLM. Il y a trois façons de l'ouvrir :

- le bouton **?** en bas de la barre latérale,
- le bouton **?** sur une page ou dans une boîte de dialogue, qui ouvre l'aide de cet endroit précis,
- la touche `F1`.

La page d'accueil du Centre d'aide comporte aussi une carte **Que puis-je faire d'autre ?** : en plus de vos documents, StarkLLM peut effectuer des tâches sur des sites web, travailler avec votre n8n et répondre sur votre téléphone. Chaque titre ouvre son article d'aide. Le Centre d'aide fait partie de l'application et fonctionne sans connexion Internet. Utilisez son champ de recherche pour trouver un article : tapez quelques mots, par exemple « échéance » ou « sauvegarde ».

Vous pouvez aussi [demander à Lucy](help:support#ask-lucy) « Comment faire… ? » ou [envoyer une question à l'assistance](help:support#support).

## Lucy, le robot assistant {#lucy}

Lucy est le petit robot bleu de StarkLLM. Lorsque la visite guidée se termine pour la première fois, elle vous accueille une seule fois sur le **Tableau de bord** avec un petit conseil : les questions comme « Comment faire… ? » trouvent leur réponse dans l'aide, avec le bouton **?** ou `F1`. Cliquez sur **Compris** pour fermer son message ; il ne revient pas. Ensuite, elle n'apparaît plus que sur les pages vides, par exemple quand vous n'avez pas encore de documents, avec un petit conseil sur ce qu'il faut y faire.

Lucy ne cache jamais de boutons et n'apparaît jamais dans les messages d'erreur. Pour la masquer, appuyez sur **Masquer Lucy** dans sa bulle. Pour la faire revenir, allez dans **Paramètres** > **Apparence et langue** et activez **Afficher Lucy, le robot assistant**.

> **Note :** StarkLLM est un assistant IA. Ses réponses peuvent contenir des erreurs : vérifiez les informations importantes dans le document original.

Étapes suivantes : [Posez votre première question](help:chat#ask) ou [ajoutez un document](help:documents#add).
