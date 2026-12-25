---
title: Compte et protection
summary: Changez votre mot de passe et verrouillez vos documents et conversations sur cet ordinateur avec la Protection, une clé de récupération et une phrase secrète facultative.
keywords: compte, mot de passe, changer le mot de passe, nom d'utilisateur, protection, chiffrement, verrouiller, déverrouiller, clé de récupération, phrase secrète, BitLocker, sécurité, ordinateur portable perdu
---

Votre compte vous permet de vous connecter à StarkLLM. La **Protection** verrouille vos documents et les textes que StarkLLM conserve à leur sujet : une personne qui copie les fichiers de cet ordinateur ne voit que des données illisibles.

## Votre compte {#account}

Ouvrez **Paramètres** > **Compte**.

- **Nom d'utilisateur** affiche le nom avec lequel vous vous êtes connecté. Il ne peut plus être modifié après l'inscription.
- Pour changer votre mot de passe, saisissez votre **Mot de passe actuel**, puis deux fois le **Nouveau mot de passe**, et cliquez sur **Changer le mot de passe**. Le nouveau mot de passe doit comporter au moins 6 caractères.

## Protéger vos données {#protection}

Ouvrez **Paramètres** > **Protection et sauvegarde** > **Protection**. La protection nécessite l'application de bureau, et seul l'administrateur de ce StarkLLM peut la modifier. La clé est conservée dans le magasin de clés Windows de votre compte : vous n'avez donc pas de mot de passe à saisir chaque jour.

### Activer la protection

1. Cliquez sur **Activer la protection**.
2. StarkLLM affiche **Votre clé de récupération** une seule fois. Notez-la ou copiez-la, et conservez-la ailleurs que sur cet ordinateur. C'est le seul moyen de retrouver l'accès si vous réinstallez Windows ou passez à un nouvel ordinateur.
3. Cochez **J'ai noté la clé de récupération et je la conserve en lieu sûr.** et cliquez sur **Continuer**.
4. Sous **Vérification avant l'activation**, StarkLLM indique combien de documents et de textes seront verrouillés. Cliquez sur **Tout verrouiller maintenant**.
5. Laissez StarkLLM ouvert pendant l'opération. S'il s'arrête, relancez-le : rien n'est perdu et vous pouvez reprendre.

Avant le verrouillage, StarkLLM conserve une **Copie de sécurité** de ses données. Une fois que vous avez vérifié que vos conversations et vos documents s'ouvrent, cliquez sur **Supprimer la copie de sécurité**.

La section **Ce que cela signifie pour vous** liste ce qui est protégé et ce qui ne l'est pas. Les fichiers de votre dossier de base de connaissances, par exemple, sont vos propres fichiers et restent tels quels.

### Autres options

- **Phrase secrète au démarrage** : StarkLLM peut demander une phrase secrète (au moins 12 caractères) à chaque démarrage. Une personne qui utilise votre session Windows ouverte a alors aussi besoin de la phrase secrète. Elle n'est jamais enregistrée ; si vous l'oubliez, votre clé de récupération ouvre StarkLLM.
- **Index de recherche verrouillé** : **Verrouiller l'index de recherche** masque aussi les données de recherche et les noms de fichiers enregistrés avec elles. Cela demande davantage de mémoire pendant que StarkLLM fonctionne.
- **Chiffrement du lecteur Windows (également recommandé)** : activez BitLocker ou le chiffrement de l'appareil dans les paramètres de Windows. Il couvre ce que StarkLLM ne peut pas protéger, comme les noms de fichiers et les programmes eux-mêmes.

### Déverrouiller StarkLLM

Si **Protection** affiche **Verrouillé**, cliquez sur **Déverrouiller avec le magasin de clés Windows**. Si vous avez défini une phrase secrète au démarrage, saisissez-la et cliquez sur **Déverrouiller avec la phrase secrète**. Sur un nouvel ordinateur ou un nouveau compte Windows, saisissez votre clé de récupération et cliquez sur **Déverrouiller avec la clé de récupération**.

> **Note :** Sans la clé de récupération et sans votre compte Windows, personne ne peut ouvrir les documents protégés.

**Désactiver la protection** réenregistre vos documents et vos conversations sous forme de fichiers et de textes ordinaires.
