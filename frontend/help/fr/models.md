---
title: Modèles d'IA
summary: Choisissez, téléchargez et supprimez des modèles d'IA dans le Hub de modèles, voyez lesquels conviennent à cet ordinateur et réglez la façon dont les réponses sont générées.
keywords: modèle, modèles, modèle d'IA, hub de modèles, télécharger un modèle, installer, supprimer un modèle, changer de modèle, ollama, cloud, clé API, température, carte graphique, GPU, mémoire, recommandé
---

StarkLLM répond avec un modèle d'IA qui fonctionne sur cet ordinateur. Au premier démarrage, l'application de bureau choisit un modèle adapté à votre matériel, et le tableau de bord explique ce choix une seule fois. Vous pouvez changer de modèle à tout moment.

## Le Hub de modèles {#hub}

Ouvrez le Hub de modèles avec le bouton **Modèle d'IA** près du bas de la barre latérale (il affiche le modèle utilisé), ou appuyez sur `Ctrl+K` et choisissez **Hub de modèles et sélecteur**.

En haut, le hub affiche **Cet ordinateur** (mémoire, carte graphique, espace disque libre) ainsi que le modèle que StarkLLM recommande pour lui, et pourquoi. Il peut aussi indiquer un modèle **Pour les questions sur des images**.

Sur un ordinateur avec peu de mémoire, le modèle recommandé dépend aussi de votre langue, car certains petits modèles écrivent certaines langues mieux que d'autres.

Le hub comporte deux onglets :

- **Modèles recommandés** : les modèles que vous pouvez télécharger. Filtrez-les par catégorie (par exemple **Programmation**, **Images** ou **Compacts**). Chaque carte indique la taille du téléchargement et si le modèle convient à cet ordinateur : **Convient bien**, **Juste (plus lent)** ou **Ne convient pas**, avec la raison en une ligne. Les meilleurs portent la mention **Recommandé pour cet ordinateur**.
- **Modèles locaux installés** : les modèles déjà présents sur cet ordinateur. Celui qui est utilisé est marqué **Actif**.

Pour télécharger un modèle, choisissez **Installer le modèle** sur sa carte. Une barre indique la progression et, après quelques secondes, le temps restant. Vous pouvez aussi taper le nom de n'importe quel modèle Ollama dans la zone en haut et choisir **Télécharger le modèle**.

Pour changer de modèle, choisissez **Choisir comme actif** (premier onglet) ou **Utiliser ce modèle** (second onglet). Pour libérer de l'espace disque, choisissez **Supprimer** sur un modèle installé et confirmez.

Dans l'application de bureau, les modèles installés indiquent aussi dans quelle mesure ils conviennent aux tâches web.

> **Note :** Le téléchargement nécessite que le sélecteur de confidentialité soit sur **Connecté**. Les modèles déjà présents sur cet ordinateur fonctionnent dans tous les modes. Seul l'administrateur de ce StarkLLM peut installer ou supprimer des modèles ; les autres comptes choisissent parmi les modèles installés.

## Modèles dans le cloud {#cloud}

À côté du nom de certains modèles se trouve la marque **Cloud**. Pointez-la pour lire : « Fonctionne sur les serveurs d'Ollama, pas sur ce PC ». Un tel modèle ne répond pas sur votre PC : ce que vous demandez, avec le texte qui l'accompagne, est envoyé aux serveurs d'Ollama. Un modèle sans cette marque fonctionne sur ce PC. La marque apparaît dans le Hub de modèles, dans les paramètres, dans la barre latérale et dans l'état du système. Voir aussi [les trois modes de confidentialité](help:privacy#levels).

## Modèles sans censure {#uncensored}

À la fin du Hub de modèles se trouve une entrée fermée, **Modèles sans censure** : « Des modèles sans refus. Les remarques et les modèles se trouvent sur une page à part. » Rien ne s'ouvre tout seul. Cliquez dessus pour ouvrir la page **Sans censure** (« Sans filtre. Votre responsabilité. »). Elle contient ces remarques :

- **De quoi il s’agit**: Ce sont des modèles dont d'autres personnes ont retiré les refus. Ils répondent à presque tout, y compris à des choses fausses, nuisibles ou illégales.
- **Qui les a faits**: Pas StarkLLM. StarkLLM est seulement le programme dans lequel ils fonctionnent. L’auteur est indiqué sur chaque carte. Ni nous ni le fabricant d’origine ne vérifions ces modèles.
- **La loi**: Ces modèles sont publiés ouvertement, par exemple sur Ollama et Hugging Face, sous une licence ouverte. Cela ne rend pas tout usage légal. La loi de votre pays décide de ce que vous pouvez faire des réponses.
- **Votre responsabilité**: Vous décidez de ce que vous demandez et de ce que vous faites des réponses.
- **Réservé aux adultes**: Ces modèles sont réservés aux adultes. Ils ne conviennent pas aux foyers où des enfants utilisent ce PC.
- **Ce qui reste activé**: Les questions de StarkLLM avant d’envoyer, de payer et de supprimer restent activées. Le modèle fonctionne sur votre PC.

Sous les remarques, **Les modèles** liste les modèles adaptés à ce PC, chacun avec son fabricant et notre test. Sur un PC sans carte graphique ou avec moins de 8 Go de mémoire graphique, la page dit : « Il n'y a pas de tel modèle ici pour les PC sans carte graphique ou avec moins de 8 Go de mémoire graphique : le petit modèle que nous avons testé a donné des réponses qui peuvent mettre la vie en danger. »

StarkLLM ne choisit ni ne recommande jamais un tel modèle de lui-même. Un modèle de ce genre porte la marque **sans censure**. Pour en installer un, cliquez sur **Installer le modèle**. StarkLLM demande alors encore une fois (« Installer un modèle sans censure ? »), affiche l'avertissement « À ne pas utiliser pour des questions de santé, de médecine ou de conduite : lors de notre test, un tel modèle a donné des conseils dangereux. » et n'installe le modèle qu'une fois que vous avez coché « Je suis adulte, j’ai lu ceci et je suis responsable de ce que j’en fais. » Ensuite, vous choisissez le modèle vous-même.

## Paramètres du modèle {#settings}

Ouvrez **Paramètres** > **Réponses et modèle d'IA**.

Le modèle se choisit sous **Modèle d'IA** ; la liste indique dans quelle mesure chaque modèle convient à cet ordinateur.

L'option **Choisir le modèle selon la langue de mon message** est activée par défaut. StarkLLM répond alors avec le modèle d'IA de cet ordinateur qui écrit le mieux la langue de votre message. Il choisit seulement parmi les modèles déjà présents, ne télécharge rien, et un modèle que vous avez choisi vous-même est conservé. Quand votre modèle fait beaucoup d'erreurs dans la langue de la conversation, une ligne discrète au-dessus de la conversation le signale et en nomme un meilleur.

Le reste se trouve dans la partie **Pour les experts**, fermée au départ. Sous **Où l'IA fonctionne**, choisissez :

- **Sur cet ordinateur** : le modèle fonctionne sur cet ordinateur.
- **En ligne ou autre** : un service en ligne ou un autre programme qui parle le même langage. Saisissez l'**Adresse**, la **Clé** et le **Modèle**, ou partez de l'un des **Préréglages rapides**. Si l'adresse n'est pas sur cet ordinateur, StarkLLM vous avertit que vos questions et les passages de documents trouvés pour y répondre sont envoyés à ce service, et la conversation l'indique tant qu'il est actif. Les services en ligne ne fonctionnent pas tant que le [sélecteur de confidentialité](help:privacy#levels) est sur Hors ligne ou Confidentiel. L'application de bureau garde la clé dans le magasin de clés protégé de cet ordinateur et ne l'affiche plus ; elle ne fait pas partie d'une sauvegarde. Rien ne change avant que vous choisissiez **Enregistrer et utiliser cette IA**.

En dessous, vous pouvez affiner les réponses :

- **Créativité** : des valeurs plus élevées rendent les réponses plus créatives, des valeurs plus basses plus prévisibles.
- **Variété des mots** : contrôle la variété du choix des mots.
- **Réponse la plus longue** : la longueur maximale d'une réponse. Laissez le champ vide pour utiliser la limite propre au modèle.

Une modification de ces valeurs est enregistrée aussitôt. **Réinitialiser** rétablit les valeurs habituelles.

## Recherche web avec votre propre clé {#web-search-key}

Pour les utilisateurs expérimentés, également dans la partie **Pour les experts** et seulement dans l'application de bureau. Vous pouvez confier vos [recherches web](help:chat#options) à un service de recherche officiel : **Brave Search** ou **Mojeek**. Il vous faut une clé de ce service ; le lien vers sa page se trouve dans les paramètres.

- Quand la **Recherche web** est activée, StarkLLM interroge d'abord ce service. Si la clé est fausse ou épuisée, ou si le service ne répond pas, la conversation le dit et StarkLLM cherche sur le web sans votre clé, comme avant.
- Le service reçoit votre question et votre clé, mais aucun document ni rien d'autre de la conversation. Il peut vous la facturer. StarkLLM n'y gagne rien.
- Les pages trouvées figurent sous la réponse. Les services ne permettent pas de les conserver : quand vous rouvrirez la conversation plus tard, seule la réponse sera là. Un export de la conversation ne les contient pas non plus.
- La clé est conservée dans le magasin de clés protégé de cet ordinateur. Elle n'est plus jamais affichée et ne fait pas partie d'une sauvegarde. **Supprimer la clé** l'efface.
- **Tester la clé** fait une recherche du mot « test ». Rien n'est envoyé tant que le [commutateur de confidentialité](help:privacy#levels) est sur Hors ligne ou Confidentiel.
