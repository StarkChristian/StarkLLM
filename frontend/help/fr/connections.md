---
title: Connexions, outils locaux et autres applications
summary: Connectez StarkLLM à des applications sur ce PC, ajoutez vos propres serveurs d'outils (MCP) et permettez à d'autres programmes d'utiliser StarkLLM avec une clé.
keywords: connexions, applications, MCP, serveur d'outils, outils, outils locaux, mcpb, paquet, installer, Obsidian, Zotero, Blender, autres applications, API, VS Code, Cursor, clé, intégration, n8n
---

StarkLLM peut travailler avec d'autres programmes sur ce PC. Trois pages y sont consacrées dans **Paramètres** > **Applications et connexions** : **Connexions**, **Outils locaux** et **Autres applications**. Les connexions et les serveurs d'outils nécessitent l'application de bureau, et ils sont arrêtés tant que le sélecteur de confidentialité est sur Hors ligne ou Confidentiel.

## Connecter une application {#connections}

**Connexions** liste des connexions prêtes à l'emploi vers des applications courantes. StarkLLM installe lui-même ce qui est nécessaire.

1. Ouvrez **Paramètres** > **Applications et connexions** > **Connexions**.
2. Trouvez l'application et cliquez sur **Installer**. Lisez **Avant de commencer** : certaines applications demandent d'abord une étape de leur côté.
3. Remplissez le formulaire, par exemple choisissez un dossier avec **Choisir un dossier…**, puis cliquez sur **Installer et connecter**.
4. Après l'installation, tous les outils de la connexion sont désactivés. N'activez que les outils que vous souhaitez.

Lorsque l'IA veut utiliser un outil dans la conversation, elle vous le demande d'abord. Les outils qui se contentent de lire peuvent être autorisés pour une session. Les outils qui modifient, exécutent, envoient ou suppriment demandent à chaque fois et affichent tout ce qu'ils enverraient. Les mots de passe et les clés sont conservés dans le Gestionnaire d'identification de Windows.

Vous pouvez aussi installer une connexion sous forme de paquet (un fichier .mcpb) avec **Choisir un fichier .mcpb…** ou en le déposant sur la page. StarkLLM affiche d'abord son contenu ; ne l'installez que si vous faites confiance à sa provenance.

**Afficher le journal des appels** liste chaque appel d'outil. **Arrêter toutes les connexions** met fin d'un coup à toutes les connexions en cours et oublie les outils que vous avez autorisés pour cette session.

## Outils locaux {#local-tools}

**Paramètres** > **Applications et connexions** > **Outils locaux** sert aux serveurs d'outils (MCP) que vous ajoutez vous-même.

- **Activer l'hôte MCP local** permet à l'IA de demander les outils propres à StarkLLM, en lecture seule, comme lister les fichiers d'un espace de travail ou chercher dans la base de connaissances. Chaque appel nécessite votre confirmation.
- Sous **Serveurs d’outils (MCP) sur ce PC**, cliquez sur **Ajouter un serveur d’outils**. Donnez-lui un **Nom** et choisissez **Un programme que StarkLLM lance** ou **Un serveur qui fonctionne déjà sur ce PC (adresse)**. Cliquez sur **Ajouter et démarrer**.

Un serveur d'outils est un programme à part entière : il s'exécute avec vos droits et peut utiliser Internet. N'ajoutez que des serveurs de confiance. Chaque serveur peut être arrêté avec **Arrêter**, démarré avec **Démarrer** et supprimé avec **Retirer**. Si les outils d'un serveur changent, ils sont désactivés jusqu'à ce que vous cliquiez sur **J'ai vérifié les modifications**.

## Permettre à d'autres applications d'utiliser StarkLLM {#other-apps}

**Paramètres** > **Applications et connexions** > **Autres applications** permet à des programmes sur ce PC, comme VS Code, Cursor, des assistants IA compatibles MCP ou vos propres scripts, de chercher dans vos documents et de poser des questions à leur sujet. Ils ne peuvent rien modifier ni supprimer.

1. Activez **Autoriser d'autres applications**. Seul l'administrateur peut modifier ce réglage.
2. Sous **Clés**, tapez un nom comme « VS Code » et cliquez sur **Créer une clé**. Copiez la clé tout de suite : StarkLLM ne pourra plus l'afficher.
3. Sous **Configurer un programme**, copiez le réglage tout prêt pour votre programme.

> **Note :** Ce qu'un programme lit quitte StarkLLM. Un assistant cloud envoie les passages qu'il lit à son éditeur. Ne connectez que des programmes de confiance.

Pour couper l'accès d'un programme, supprimez sa clé (**Supprimer la clé**) ou désactivez **Autoriser d'autres applications**.

## Votre propre n8n {#n8n}

**Paramètres** > **Applications et connexions** > **Outils locaux** > **Votre propre n8n** relie StarkLLM à votre propre n8n par l'accès MCP de n8n. L'assistant travaille alors pour vous dans n8n, sans cliquer dans la page de n8n.

La liste **Premiers pas avec n8n**, en haut, montre ce qui est fait et ce qui vient ensuite : n8n est en marche, vous y avez un compte, son accès MCP est activé, StarkLLM est connecté et Lucy by StarkLLM peut l'ouvrir. Le bouton de chaque étape ouvre la bonne page. StarkLLM ne voit jamais votre mot de passe n8n.

Saisissez d'abord l'adresse, exactement comme la barre d'adresse de votre navigateur l'affiche quand n8n est ouvert. StarkLLM vérifie de lui-même si n8n s'y trouve ; la connexion n'apparaît qu'ensuite. **Chercher n8n sur ce PC** essaie les ports habituels 5678 à 5680 de ce PC, rien d'autre.

Sans la liste, avec un jeton d'accès :

1. Dans n8n, ouvrez **Settings › AI › Instance level MCP** et cliquez sur **Enable**. Sous **Connect a client**, choisissez le jeton d'accès (API key), pas OAuth, et copiez-le. n8n ne l'affiche qu'une fois.
2. Dans chaque workflow que l'assistant peut voir, activez **Available in MCP** dans les paramètres du workflow. Les nouveaux workflows créés par l'assistant l'ont. Si l'assistant ne trouve aucun workflow, aucun n'est encore disponible dans MCP ; rien n'est cassé.
3. Dans StarkLLM, saisissez l'adresse de n8n (en général http://127.0.0.1:5678) et le jeton, puis cliquez sur **Se connecter**. Vous pouvez aussi coller dans le champ d'adresse tout le JSON que n8n affiche sous **Connect a client** ; StarkLLM en reprend l'adresse et le jeton.

Dans le chat, vous pouvez maintenant demander à l'assistant de lister, expliquer, créer, modifier et tester des workflows. Cela se fait sans question. Activer un workflow et en supprimer un attendent toujours votre **Confirmer et exécuter** dans le chat. La carte affiche le nom du workflow.

- **Sauvegardes :** avant chaque modification, suppression ou restauration, StarkLLM enregistre le workflow dans un fichier de son dossier de données (les 20 dernières versions de chaque workflow). Sous le résultat dans le chat, **Restaurer la version d'avant cette modification** le remet en place. La page liste les sauvegardes de chaque workflow avec leur heure ; **Restaurer** en remet une en place après votre confirmation. Un workflow supprimé revient comme nouveau workflow, désactivé ; l'ancien reste dans les archives de n8n.
- **Vérifié :** après chaque modification, StarkLLM relit le workflow dans n8n et ne rapporte que ce qu'il a relu.
- **Connexion :** à l'ouverture de cette page, StarkLLM vérifie que n8n répond ; **Se reconnecter** vérifie à nouveau. Si n8n ne tournait pas, la connexion revient d'elle-même en quelques minutes. Si n8n refuse le jeton enregistré (cela arrive quand n8n redémarre), StarkLLM le supprime : créez un nouveau jeton dans n8n et collez-le ici.
- **Où :** seulement une adresse sur ce PC ou dans votre réseau domestique, ou un hôte que vous ajoutez sous **Autres hôtes** (https uniquement). Le jeton est conservé dans le Gestionnaire d'identification de Windows.

> **Remarque :** n8n est un programme distinct de ses propres éditeurs. StarkLLM ne l'inclut pas et ne l'installe pas ; vous utilisez votre propre n8n.
