---
title: Clavier, lecteur d'écran et couleurs
summary: Utiliser StarkLLM uniquement au clavier, avec un lecteur d'écran et en contraste élevé : ce que l'application fait pour vous.
keywords: accessibilité, clavier, lecteur d'écran, NVDA, Narrateur, VoiceOver, tabulation, focus, contraste élevé, contraste, taille du texte
---

StarkLLM peut s'utiliser sans souris et avec un lecteur d'écran. Cette page dit à quoi vous attendre. Les touches sont listées dans [Recherche et raccourcis clavier](help:search#shortcuts). Tous les lecteurs d'écran et toutes les configurations n'ont pas été essayés : si quelque chose vous est difficile, dites-le-nous ([Envoyer une question ou une suggestion](help:support#support)).

## Uniquement au clavier {#keyboard}

- `Tab` et `Shift+Tab` parcourent les boutons et les champs. Celui qui a le focus est entouré.
- Une fenêtre reste au premier plan tant qu'elle est ouverte : `Tab` n'en sort pas. `Esc` ferme seulement la fenêtre du dessus, et le focus revient au bouton que vous avez utilisé.
- Pendant l'enregistrement d'une réunion, `Esc` ne fait rien : l'enregistrement continue, et l'enregistreur ainsi que la fenêtre Documents en dessous restent ouverts. Mettez en pause ou arrêtez avec les boutons de l'enregistreur.
- Dans **Tout rechercher** (`Ctrl+K`), `Enter` sur un résultat atteint avec `Tab` ouvre ce résultat.
- Après avoir renommé, déplacé, marqué comme fait ou jeté une conversation ou un courrier, le focus passe à cette ligne ou à la suivante, pour que vous puissiez continuer à partir de là.
- Quand une tâche web vous pose une question, la question reçoit le focus (pas l'un de ses boutons, pour qu'un `Enter` destiné à la zone de message n'y réponde pas par erreur). Après votre réponse, le focus passe à la zone de message. `Esc` annule la modification d'un message envoyé.
- Dans une fenêtre étroite, le menu latéral s'ouvre depuis le bouton de menu ; quand vous choisissez une page ou une conversation, le focus revient à ce bouton.
- Pour parler au clavier, appuyez sur `Ctrl+Shift+Space` pour ouvrir **Parler** (voir [Parler](help:talk#start)) ; maintenez la barre d’espace sur **Maintenir pour parler**, appuyez une fois sur `Enter` pour commencer et une seconde fois pour envoyer, ou activez **Toucher pour commencer et arrêter**. `Esc` arrête, et un deuxième `Esc` ferme le panneau. Avec **Toujours confirmer avant d’envoyer**, le focus va sur **Envoyer** : `Enter` envoie, `Esc` annule.

## Avec un lecteur d'écran {#screen-reader}

- Une nouvelle réponse est lue une fois, quand elle est terminée, et non mot à mot pendant qu'elle s'écrit. Un démarrage lent (le modèle se charge, d'anciens messages sont résumés) est annoncé une fois.
- Une réponse porte sa propre langue et sa propre direction : une réponse en persan dans une fenêtre en français est lue en persan. Les noms des listes de langues sont lus dans leur propre langue.
- Pendant que vous enregistrez votre voix, le lecteur d'écran est prévenu une fois que StarkLLM écoute ; l'horloge qui compte les secondes est seulement affichée, pas lue.
- Les boutons des listes de conversations, de courriers et d'échéances sont décrits par le titre de leur ligne, de sorte que vous entendez à laquelle un bouton appartient.
- Chaque champ a une étiquette, y compris le champ du mot de passe quand vous ajoutez un compte de messagerie. Dans **Demander à Lucy**, la zone de réponse reste silencieuse pendant que la réponse s'écrit, et la réponse terminée est lue une fois.

## Couleurs, contraste et taille {#contrast}

- Les champs de texte, les listes et les zones de recherche ont un bord qui se détache de la page dans tous les thèmes, et les mots d'avertissement en ambre sont assez foncés pour être lus sur toutes les surfaces.
- Dans une fenêtre étroite, les panneaux s'adaptent à la largeur. Un tableau large dans une réponse défile dans son propre cadre, pas la page.
- La taille du texte et le thème sont expliqués dans [Thèmes et taille du texte](help:appearance#themes). Une ligne en persan ou en arabe garde son ordre, y compris avec des dates.
- En contraste élevé de Windows, les interrupteurs gardent leurs propres couleurs, de sorte que le bouton et l'état « activé » restent visibles.
