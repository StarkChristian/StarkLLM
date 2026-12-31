---
title: Connexions, outils locaux et autres applications
summary: Connectez StarkLLM à des applications sur cet ordinateur, ajoutez vos propres serveurs d'outils (MCP) et permettez à d'autres programmes d'utiliser StarkLLM avec une clé.
keywords: connexions, applications, MCP, serveur d'outils, outils, outils locaux, mcpb, paquet, installer, Obsidian, Zotero, Blender, autres applications, API, VS Code, Cursor, clé, intégration, n8n
---

StarkLLM peut travailler avec d'autres programmes sur cet ordinateur. Trois pages y sont consacrées dans **Paramètres** > **Applications et outils** : **Connexions**, **Outils locaux** et **Autres applications**. Les connexions et les serveurs d'outils nécessitent l'application de bureau, et ils sont arrêtés tant que le sélecteur de confidentialité est sur Hors ligne ou Confidentiel.

## Connecter une application {#connections}

**Connexions** liste des connexions prêtes à l'emploi vers des applications courantes. StarkLLM installe lui-même ce qui est nécessaire. Chaque entrée indique les systèmes sur lesquels elle fonctionne, et la liste comprend par exemple Paperless-ngx, Nextcloud, Time, MarkItDown et Docling. Une connexion qui lit des fichiers n'obtient que les fichiers des dossiers que vous avez choisis. Un Nextcloud sur Internet n'est autorisé qu'en https.

1. Ouvrez **Paramètres** > **Applications et outils** > **Connexions**.
2. Trouvez l'application et cliquez sur **Installer**. Lisez **Avant de commencer** : certaines applications demandent d'abord une étape de leur côté.
3. Remplissez le formulaire, par exemple choisissez un dossier avec **Choisir un dossier…**, puis cliquez sur **Installer et connecter**.
4. Après l'installation, tous les outils de la connexion sont désactivés. N'activez que les outils que vous souhaitez.

Lorsque l'IA veut utiliser un outil dans la conversation, elle vous le demande d'abord. Les outils qui se contentent de lire peuvent être autorisés pour une session. Les outils qui modifient, exécutent, envoient ou suppriment demandent à chaque fois et affichent tout ce qu'ils enverraient. Les mots de passe et les clés sont conservés dans le Gestionnaire d'identification de Windows.

Si une réponse d'une conversation a utilisé vos documents, une page web ou une recherche web, StarkLLM demande plus soigneusement dans cette conversation : un outil qui modifie, exécute, envoie ou supprime quelque chose demande en plus que vous cochiez **J'ai vérifié les arguments et je veux que cela s'exécute.**, et un outil qui se contente de lire redemande, même si vous l'avez autorisé pour la session. Depuis la version 2.9.1, cela vaut aussi pour une réponse que vous venez de recevoir, et pas seulement pour les conversations que vous rouvrez plus tard.

Vous pouvez aussi installer une connexion sous forme de paquet (un fichier .mcpb) avec **Choisir un fichier .mcpb…** ou en le déposant sur la page. StarkLLM affiche d'abord son contenu ; ne l'installez que si vous faites confiance à sa provenance.

**Afficher le journal des appels** liste chaque appel d'outil. **Arrêter toutes les connexions** met fin d'un coup à toutes les connexions en cours et oublie les outils que vous avez autorisés pour cette session.

## Outils locaux {#local-tools}

**Paramètres** > **Applications et outils** > **Outils locaux** sert aux serveurs d'outils (MCP) que vous ajoutez vous-même.

- **L'IA peut demander des outils** permet à l'IA de demander les outils propres à StarkLLM, en lecture seule, comme lister les fichiers d'un espace de travail ou chercher dans la base de connaissances. Chaque appel nécessite votre confirmation.
- Sous **Serveurs d’outils (MCP) sur cet ordinateur**, cliquez sur **Ajouter un serveur d’outils**. Donnez-lui un **Nom** et choisissez **Un programme que StarkLLM lance** ou **Un serveur qui fonctionne déjà sur cet ordinateur (adresse)**. Cliquez sur **Ajouter et démarrer**.

Un serveur d'outils est un programme à part entière : il s'exécute avec vos droits et peut utiliser Internet. N'ajoutez que des serveurs de confiance. Chaque serveur peut être arrêté avec **Arrêter**, démarré avec **Démarrer** et supprimé avec **Retirer**. Si les outils d'un serveur changent, ils sont désactivés jusqu'à ce que vous cliquiez sur **J'ai vérifié les modifications**.

## Permettre à d'autres applications d'utiliser StarkLLM {#other-apps}

**Paramètres** > **Applications et outils** > **Autres applications** permet à des programmes sur cet ordinateur, comme VS Code, Cursor, des assistants IA compatibles MCP ou vos propres scripts, de chercher dans vos documents et de poser des questions à leur sujet. Ils ne peuvent rien modifier ni supprimer.

1. Activez **Autoriser d'autres applications**. Seul l'administrateur peut modifier ce réglage.
2. Sous **Clés**, tapez un nom comme « VS Code » et cliquez sur **Créer une clé**. Copiez la clé tout de suite : StarkLLM ne pourra plus l'afficher.
3. Sous **Configurer un programme**, copiez le réglage tout prêt pour votre programme.

> **Note :** Ce qu'un programme lit quitte StarkLLM. Un assistant cloud envoie les passages qu'il lit à son éditeur. Ne connectez que des programmes de confiance.

Pour couper l'accès d'un programme, supprimez sa clé (**Supprimer la clé**) ou désactivez **Autoriser d'autres applications**.

## Votre propre n8n {#n8n}

**Paramètres** > **Applications et outils** > **Outils locaux** > **Votre propre n8n** relie StarkLLM à votre propre n8n par l'accès MCP de n8n. L'assistant travaille alors pour vous dans n8n, sans cliquer dans la page de n8n.

1. Dans n8n, ouvrez **Settings › AI › Instance level MCP** et cliquez sur **Enable**. Sous **Connect a client**, choisissez le jeton d'accès (API key), pas OAuth, et copiez-le. n8n ne l'affiche qu'une fois.
2. Dans chaque workflow que l'assistant peut voir, activez **Available in MCP** dans les paramètres du workflow. Les nouveaux workflows créés par l'assistant l'ont. Si l'assistant ne trouve aucun workflow, aucun n'est encore disponible dans MCP ; rien n'est cassé.
3. Dans StarkLLM, saisissez l'adresse de n8n (en général http://127.0.0.1:5678) et le jeton, puis cliquez sur **Se connecter**. Vous pouvez aussi coller dans le champ d'adresse tout le JSON que n8n affiche sous **Connect a client** ; StarkLLM en reprend l'adresse et le jeton.

Dans la conversation, vous pouvez maintenant demander à l'assistant de lister, expliquer, créer, modifier, exécuter et tester des workflows. Lister, expliquer, créer et modifier se font sans question. Exécuter un workflow, l'exécuter en test, l'activer et le supprimer attendent toujours votre **Confirmer et exécuter** dans la conversation. La carte indique le nom du workflow et ce qui va se passer : une exécution utilise vos vrais services et peut envoyer, publier, payer ou modifier des données ; une exécution de test utilise des données de test pour les déclencheurs, les connexions et les requêtes web, et ses autres étapes s'exécutent pour de vrai.

- **Sauvegardes :** avant chaque modification, suppression ou restauration, StarkLLM enregistre le workflow dans un fichier de son dossier de données (les 20 dernières versions de chaque workflow). Sous le résultat dans la conversation, **Restaurer la version d'avant cette modification** le remet en place. La page liste les sauvegardes de chaque workflow avec leur heure ; **Restaurer** en remet une en place après votre confirmation. Un workflow supprimé revient comme nouveau workflow, désactivé ; l'ancien reste dans les archives de n8n.
- **Vérifié :** après chaque modification, StarkLLM relit le workflow dans n8n et ne rapporte que ce qu'il a relu.
- **Connexion :** à l'ouverture de cette page, StarkLLM vérifie que n8n répond ; **Se reconnecter** vérifie à nouveau. Si n8n ne tournait pas, la connexion revient d'elle-même en quelques minutes. Si n8n refuse le jeton enregistré (cela arrive quand n8n redémarre), StarkLLM le supprime : créez un nouveau jeton dans n8n et collez-le ici.
- **Où :** seulement une adresse sur cet ordinateur ou dans votre réseau domestique, ou un hôte que vous ajoutez sous **Autres hôtes** (https uniquement). Le jeton est conservé dans le Gestionnaire d'identification de Windows.

> **Remarque :** n8n est un programme distinct de ses propres éditeurs. StarkLLM ne l'inclut pas et ne l'installe pas ; vous utilisez votre propre n8n. Utilisez une version récente de n8n (2.50.19 ou plus récente, 3.7.5 ou plus récente, ou 3.8.1 ou plus récente) et tenez-la à jour : ses éditeurs publient régulièrement des correctifs.
