# Notice for people who use StarkLLM with Docker (2.7.1)

[Deutsch](#hinweis-für-alle-die-starkllm-mit-docker-nutzen-271)

**Who this concerns.** Only StarkLLM with the Docker engine: you chose "Use Docker Desktop for the engine (advanced)"
in the tray menu, or you start the engine with Docker yourself.

**Short.** The Docker images contain the open library onnxruntime (search, reading aloud, speech recognition). In the
images we checked, the library can report about itself to its maker, Microsoft, and we had not switched that off.
2.7.1 corrects it. Please update.

## Which images

- Checked by looking into their files, and concerned: the engine (backend) images 2.0.7 to 2.0.15 and 2.1.0 to 2.7.0.
- Windows app with its normal engine (without Docker): in the files of that engine in 2.7.0 we did not find this
  sending part or its address. Windows has its own event logging, and the maker's document says that official Windows
  builds can send; we therefore do not say "never" here.

## What we know

- The library in these images has the sending part. The images and the compose file did not switch it off.
- Only 2.7.0 was also measured in use, in a network without internet. Soon after its start, also when nobody used it,
  the engine asked for the address mobile.events.data.microsoft.com. When that name led to our own recorder, the engine
  began an encrypted connection to it.
- The "Fully offline" setting of StarkLLM did not stop this, and the app's list of connections did not show it.
- We read the two records that the library had left on the disk after a test with invented text. They hold: operating
  system, kind of processor, number of processors, amount of memory, that it runs in Docker, version of the library,
  the path of the program (python), a session number and a scrambled form of an identifier. The invented text of the
  test was not in them.
- The images 2.0.11 to 2.0.15, 2.4.0 and 2.7.0 already contain an identifier file of the library, written when the image
  was built; every copy of the same image holds the same file. In 2.0.8, 2.0.9 and 2.0.10 we did not find it in the
  places we searched; about the other images we say nothing here. That the library uses this file when it runs is our
  conclusion, we did not observe it. The 2.7.0 image also holds one waiting record of the build computer.

## What we do not know

- Whether and what reached the maker from a particular computer. That depends on the network and on how long the engine
  ran.
- Whether there are other kinds of records. We read only two, in one test. We have seen no sign that text of documents
  is sent, but we have not proven it either.
- What the maker stores and for how long.
- How the versions other than 2.7.0 behave in use.

## What 2.7.1 changes

- The image uses onnxruntime 1.28.0. The sending part and its address are not in its files.
- The library's own off switch is set as well (`ORT_DISABLE_TELEMETRY=1` and a call in the program), for the day the
  version changes.
- Documents, chats and the search index stay as they are.

## How to update

**Installed app with Docker Desktop.** Update the app: Settings → About → "Check for updates" → "Download and install".
At its next start the app downloads the 2.7.1 images and replaces the engine itself, with the same data folder and the
same key. You do not run any Docker command. If you use "Fully offline": the new images are not on your PC yet, so turn
it off once, start StarkLLM, let it download, and turn it on again. Please do not run Docker commands in the folder of
the app: without the settings of the app the engine would start with another key and another data folder.

**Started from the source files.** Update the files to 2.7.1 and build the images again. Use the settings (key, data
folder) and the command you always use, with `--build` added.

**`docker run`.** Pull the image 2.7.1 and start it with the same options (data folder, key) as before.

**To check.** `docker exec starkllm-backend printenv ORT_DISABLE_TELEMETRY` prints `1`, and
`docker exec starkllm-backend pip show onnxruntime` says version 1.28.0.

The old images stay on your PC until you delete them in Docker Desktop. They do nothing as long as no container runs
from them.

---

# Hinweis für alle, die StarkLLM mit Docker nutzen (2.7.1)

**Wen es betrifft.** Nur StarkLLM mit der Docker-Engine: Sie haben im Menü des Symbols im Infobereich „Docker Desktop
für die Engine verwenden (für Fortgeschrittene)“ gewählt oder starten die Engine selbst mit Docker.

**Kurz.** Die Docker-Images enthalten die offene Bibliothek onnxruntime (Suche, Vorlesen, Spracherkennung). In den
Images, die wir geprüft haben, kann sie ihrem Hersteller Microsoft über sich selbst berichten, und wir hatten das nicht
abgeschaltet. 2.7.1 korrigiert das. Bitte aktualisieren Sie.

## Welche Images

- An ihren Dateien geprüft und betroffen: die Engine-Images (Backend) 2.0.7 bis 2.0.15 und 2.1.0 bis 2.7.0.
- Windows-App mit ihrer normalen Engine (ohne Docker): In den Dateien dieser Engine in 2.7.0 haben wir den sendenden
  Teil und seine Adresse nicht gefunden. Windows hat eine eigene Ereignisprotokollierung, und laut dem Dokument des
  Herstellers können offizielle Windows-Ausgaben senden; deshalb sagen wir hier nicht „nie“.

## Was wir wissen

- Die Bibliothek in diesen Images hat den sendenden Teil. Die Images und die Compose-Datei haben ihn nicht abgeschaltet.
- Nur 2.7.0 haben wir auch im Betrieb gemessen, in einem Netz ohne Internet. Kurz nach dem Start, auch ohne Benutzung,
  fragte die Engine nach der Adresse mobile.events.data.microsoft.com. Führte dieser Name zu unserem eigenen
  Aufzeichner, begann die Engine eine verschlüsselte Verbindung dorthin.
- Die Einstellung „Vollständig offline“ von StarkLLM hat das nicht verhindert, und die Verbindungsliste der App zeigte
  es nicht.
- Wir haben die zwei Einträge gelesen, die die Bibliothek nach einem Test mit erfundenem Text auf der Platte hinterließ.
  Sie enthalten: Betriebssystem, Art des Prozessors, Zahl der Prozessoren, Größe des Arbeitsspeichers, dass es in Docker
  läuft, Version der Bibliothek, den Pfad des Programms (python), eine Sitzungsnummer und eine unkenntlich gemachte Form
  einer Kennung. Der erfundene Text des Tests stand nicht darin.
- Die Images 2.0.11 bis 2.0.15, 2.4.0 und 2.7.0 enthalten bereits eine Kennungsdatei der Bibliothek, geschrieben beim Bau
  des Images; jede Kopie desselben Images enthält dieselbe Datei. In 2.0.8, 2.0.9 und 2.0.10 haben wir sie an den
  durchsuchten Stellen nicht gefunden; zu den anderen Images sagen wir hier nichts. Dass die Bibliothek diese
  Datei im Betrieb nutzt, ist unser Schluss, beobachtet haben wir es nicht. Das Image 2.7.0 enthält außerdem einen
  wartenden Eintrag des Bau-Rechners.

## Was wir nicht wissen

- Ob und was von einem bestimmten Rechner beim Hersteller ankam. Das hängt vom Netz und von der Laufzeit der Engine ab.
- Ob es weitere Arten von Einträgen gibt. Wir haben nur zwei gelesen, in einem Test. Wir haben kein Zeichen gesehen,
  dass Text aus Dokumenten gesendet wird, haben es aber auch nicht bewiesen.
- Was der Hersteller speichert und wie lange.
- Wie sich die anderen Versionen als 2.7.0 im Betrieb verhalten.

## Was 2.7.1 ändert

- Das Image nutzt onnxruntime 1.28.0. Der sendende Teil und seine Adresse sind in dessen Dateien nicht vorhanden.
- Zusätzlich ist der Ausschalter der Bibliothek gesetzt (`ORT_DISABLE_TELEMETRY=1` und ein Aufruf im Programm), falls
  sich die Version einmal ändert.
- Dokumente, Chats und Suchindex bleiben, wie sie sind.

## So aktualisieren Sie

**Installierte App mit Docker Desktop.** Aktualisieren Sie die App: „Einstellungen“ → „Über StarkLLM“, dort nach Updates
suchen, herunterladen und installieren. Beim nächsten Start lädt die App die Images 2.7.1 und ersetzt die Engine selbst,
mit demselben Datenordner und demselben Schlüssel. Sie führen keinen Docker-Befehl aus. Wenn Sie „Vollständig offline“
nutzen: Die neuen Images sind noch nicht auf Ihrem PC. Schalten Sie es einmal aus, starten Sie StarkLLM, lassen Sie es
laden, und schalten Sie es wieder ein. Bitte führen Sie im Ordner der App keine Docker-Befehle aus: Ohne die
Einstellungen der App würde die Engine mit einem anderen Schlüssel und einem anderen Datenordner starten.

**Aus den Quelldateien gestartet.** Bringen Sie die Dateien auf 2.7.1 und bauen Sie die Images neu. Nutzen Sie die
Einstellungen (Schlüssel, Datenordner) und den Befehl wie immer, ergänzt um `--build`.

**`docker run`.** Laden Sie das Image 2.7.1 und starten Sie es mit denselben Optionen (Datenordner, Schlüssel) wie
bisher.

**Zur Kontrolle.** `docker exec starkllm-backend printenv ORT_DISABLE_TELEMETRY` gibt `1` aus, und
`docker exec starkllm-backend pip show onnxruntime` nennt die Version 1.28.0.

Die alten Images bleiben auf Ihrem PC, bis Sie sie in Docker Desktop löschen. Sie tun nichts, solange kein Container
daraus läuft.
