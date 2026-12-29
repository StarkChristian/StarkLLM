---
title: Sauvegarde et restauration
summary: Faites une sauvegarde chiffrée de tous vos documents, conversations et paramètres, sauvegardez automatiquement chaque semaine et restaurez une sauvegarde.
keywords: sauvegarde, sauvegarder, restaurer, restauration, sauvegarde chiffrée, sauvegarde automatique, phrase secrète, clé USB, NAS, dossier cloud, starkbackup, zip, copie, récupérer des données
---

Une sauvegarde est un fichier unique qui contient tous vos documents, conversations et paramètres. Conservez-la sur une clé USB, un NAS ou dans un dossier cloud, ailleurs que sur cet ordinateur. Les sauvegardes se font dans **Paramètres** > **Protection et sauvegarde** > **Sauvegarde et restauration**. Seul l'administrateur de ce StarkLLM peut créer ou restaurer des sauvegardes.

## Créer et restaurer des sauvegardes {#backup}

### Créer une sauvegarde chiffrée

1. Sous **Sauvegarde chiffrée**, saisissez deux fois une phrase secrète d'au moins 12 caractères.
2. Cliquez sur **Créer la sauvegarde**. StarkLLM crée la sauvegarde et la teste aussitôt en la restaurant dans un dossier temporaire et en la comparant à vos données.
3. Une fois le test réussi, cliquez sur **Enregistrer le fichier de sauvegarde…** et choisissez où la conserver.

Notez la phrase secrète. Si vous la perdez, personne ne pourra ouvrir la sauvegarde, pas même nous.

Vous pouvez faire une sauvegarde pendant que StarkLLM lit encore des documents. Si l'index de recherche est utilisé à ce moment-là, la page indique qu'aucune sauvegarde n'a été créée : réessayez un peu plus tard. Si elle indique que l'index de recherche semble endommagé, fermez complètement StarkLLM et ouvrez-le de nouveau : il vérifie alors l'index de recherche et essaie de le réparer. En cas d'échec, la sauvegarde chiffrée est faite sans l'index de recherche et la page le signale : les documents, conversations et paramètres y sont, les souvenirs enregistrés n'y sont pas. Pour retrouver un index de recherche qui fonctionne, restaurez cette sauvegarde : StarkLLM relit alors tous les documents, ce qui peut prendre un certain temps. Une sauvegarde sans l'index de recherche porte « -no-index » dans le nom du fichier, et la sauvegarde automatique conserve toujours la copie complète la plus récente.

### Sauvegarder automatiquement

Dans l'application de bureau, la **Sauvegarde automatique** crée une sauvegarde chiffrée une fois par semaine dans un dossier de votre choix, et la teste.

1. Sous **Activer la sauvegarde automatique**, cliquez sur **Choisir un dossier…** et sélectionnez le dossier, par exemple sur une clé USB ou dans un dossier réseau.
2. Choisissez le nombre de **Copies à conserver**. S'il y en a davantage, les plus anciens fichiers de sauvegarde de StarkLLM sont remplacés. Rien d'autre dans le dossier n'est touché.
3. Saisissez deux fois une phrase secrète et cliquez sur **Activer la sauvegarde automatique**.

La phrase secrète est conservée verrouillée dans le magasin de clés Windows de votre compte : StarkLLM peut ainsi faire les sauvegardes sans vous la demander. Notez-la quand même : après une réinstallation de Windows ou sur un autre ordinateur, vous en aurez besoin pour ouvrir les sauvegardes. Un dossier cloud convient, car le fichier de sauvegarde est chiffré.

La page indique la dernière et la prochaine sauvegarde. **Sauvegarder maintenant** en crée une immédiatement, **Désactiver** arrête les sauvegardes hebdomadaires. Si une sauvegarde échoue, par exemple parce que la clé USB n'est pas branchée, la page en indique la raison et StarkLLM réessaie plus tard.

### Tester un fichier de sauvegarde

Sous **Tester un fichier de sauvegarde**, choisissez un fichier de sauvegarde, saisissez sa phrase secrète et cliquez sur **Tester la sauvegarde**. StarkLLM le décompresse dans un dossier temporaire et le vérifie. Vos données ne sont pas modifiées.

### Restaurer à partir d'une sauvegarde

> **Note :** La restauration remplace tous vos documents, conversations et paramètres actuels par ceux de la sauvegarde.

1. Sous **Restaurer à partir d'une sauvegarde**, choisissez le fichier de sauvegarde et saisissez sa phrase secrète.
2. Cochez **Je comprends que cela remplace mes données actuelles.** et cliquez sur **Restaurer**.
3. StarkLLM teste d'abord le fichier. Un fichier endommagé ou modifié, ou une phrase secrète erronée, est refusé, et rien ne change.
4. Si StarkLLM vous le demande, fermez-le complètement et rouvrez-le pour terminer la restauration.

Vos données d'avant la restauration sont mises de côté sur cet ordinateur. Une fois les données restaurées vérifiées, cliquez sur **Supprimer les anciennes données**. Si la protection est activée, StarkLLM peut afficher une **Nouvelle clé de récupération pour cet ordinateur** : notez-la, elle ne s'affiche qu'une seule fois.

### Anciennes sauvegardes (.zip)

**Ancienne sauvegarde (.zip)** crée et restaure l'ancien type de sauvegarde, sans phrase secrète, avec **Télécharger la sauvegarde** et **Sélectionner le zip de sauvegarde**. La restauration d'un tel fichier écrase toutes vos données actuelles et ne peut pas être annulée. Préférez la sauvegarde chiffrée. Gardez un tel fichier aussi confidentiel que vos documents.
