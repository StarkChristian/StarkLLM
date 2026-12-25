---
title: Instructions et modèles de prompts
summary: Dites à StarkLLM qui vous êtes et comment il doit répondre, donnez un rôle propre à un espace de travail et réutilisez des prompts grâce aux modèles.
keywords: instructions personnalisées, profil, persona, prompt système, instructions de l'espace de travail, rôle, ton, style, modèle de prompt, modèles, variables, réutiliser un prompt
---

Les instructions changent la façon dont StarkLLM répond, sans que vous ayez à vous répéter dans chaque message. Les instructions personnalisées s'appliquent partout ; les instructions d'un espace de travail ne s'appliquent que dans cet espace.

## Instructions personnalisées {#instructions}

Ouvrez **Paramètres** > **Réponses et modèle d'IA** > **À propos de vous et comment répondre**. Il y a deux champs :

- **À propos de vous** : ce que StarkLLM doit savoir de vous, par exemple votre métier ou la ville où vous habitez.
- **Comment StarkLLM doit répondre** : par exemple « Sois toujours concis », « Utilise des listes à puces » ou « Adopte un ton formel ».

Choisissez **Enregistrer les instructions**. Elles s'appliquent aux réponses de votre compte dans tous les espaces de travail.

## Instructions pour un espace de travail {#workspace}

Un espace de travail peut avoir son propre rôle, par exemple assistant de programmation, analyste juridique ou professeur de langue.

1. Passez dans l'espace de travail que vous voulez modifier. La page agit toujours sur l'espace de travail actif et affiche son nom.
2. Ouvrez **Paramètres** > **Réponses et modèle d'IA** > **Instructions pour cet espace de travail**.
3. Rédigez les instructions dans **Prompt système de l'espace de travail**.
4. Choisissez **Enregistrer les instructions**.

Les instructions s'appliquent à tous les nouveaux messages de cet espace de travail. Vos instructions personnalisées continuent aussi de s'appliquer. Pour revenir au comportement normal de StarkLLM, videz le champ et choisissez à nouveau **Enregistrer les instructions**.

Si aucun espace de travail n'est actif, la page vous demande d'abord d'en choisir un.

## Mes mots {#glossary}

Vos propres traductions de mots de vos courriers, par exemple « Nebenkosten » = « charges locatives ». StarkLLM les utilise quand un tel mot figure dans votre question ou dans le document, aussi quand il traduit.

**Paramètres** > **Réponses et modèle d'IA** > **Mes mots**: **Mot du courrier**, **Votre traduction**, **Ajouter**. **Charger depuis un fichier** / **Enregistrer dans un fichier**.

Vous pouvez aussi le dire dans la discussion : « Traduis toujours Nebenkosten par charges locatives ». StarkLLM demande avant d'enregistrer.

Enregistré uniquement sur ce PC, et chiffré lorsque la protection est activée (Paramètres, Protection).

## Modèles de prompts {#templates}

Un modèle de prompt est un texte que vous utilisez souvent, enregistré pour pouvoir l'insérer en deux clics.

1. Dans la conversation, choisissez le bouton **+** à côté de la zone de message, puis **Ajouter un modèle de prompt**.
2. Dans **Modèles de prompts**, choisissez **Créer**.
3. Saisissez un **Titre**, le **Contenu du prompt** et, si vous le souhaitez, des **Tags (optionnel)** séparés par des virgules.
4. Choisissez **Enregistrer le modèle**.

Pour utiliser un modèle, cliquez dessus dans la liste. Son texte est ajouté à la zone de message, après ce que vous avez déjà tapé. Vous pouvez encore le modifier avant de l'envoyer.

Les modèles peuvent contenir des blancs entre doubles accolades, par exemple `{{customer}}` ou `{{date}}`. Lorsque vous choisissez un tel modèle, StarkLLM vous demande de remplir chaque blanc (**Renseigner les variables du modèle**) ; choisissez **Insérer un modèle** pour ajouter le texte complété.

Utilisez **Rechercher des modèles…** pour trouver un modèle par son titre ou ses tags. **Modifier** change un modèle ; **Supprimer** le retire après confirmation.
