---
title: Web-Aufgaben und das Terminal
summary: Lassen Sie StarkLLM in seinem eigenen Browser eine Aufgabe auf Websites erledigen, sie nach Zeitplan wiederholen oder in einem Projektordner arbeiten, immer mit Rückfrage vor riskanten Schritten.
keywords: Web-Aufgabe, Browser, Lucy by StarkLLM, Website, Flüge, Bahn, Preise, Preisvergleich, übernehmen, stoppen, Zeitplan, planen, wiederholen, Terminal, Projektordner, Befehle, Dateien, Cookie-Banner
---

Mit einer Web-Aufgabe arbeitet StarkLLM für Sie auf Websites, zum Beispiel um Preise zu vergleichen. Es verwendet dafür sein eigenes Browserfenster, **Lucy by StarkLLM**, nie Ihren eigenen Browser. Web-Aufgaben und das Terminal funktionieren nur in der Desktop-App unter Windows, noch nicht auf dem Mac. Für Web-Aufgaben muss der Datenschutz-Schalter auf **Verbunden** stehen.

## Eine Web-Aufgabe starten {#start}

1. Öffnen Sie im Chat das Menü **+** und wählen Sie unter **Modi** die **Web-Aufgabe**. Im Eingabefeld erscheint ein blaues Kärtchen **Web-Aufgabe**.
2. Tippen Sie die Aufgabe ein, zum Beispiel „Finde den günstigsten Zug von Berlin nach Hamburg am nächsten Freitag“, und senden Sie sie.
3. StarkLLM öffnet sein Browserfenster. Eine Karte im Chat listet die Schritte auf.

Während die KI arbeitet, umgibt ein violetter Rahmen die Seite, und Ihre Klicks kommen dort nicht an. Um selbst etwas zu tun, wählen Sie **Selbst übernehmen**; wenn Sie fertig sind, wählen Sie **An StarkLLM zurückgeben**. **Stoppen** im Browserfenster beendet die Aufgabe, ebenso das Schließen des Fensters.

StarkLLM fragt, bevor es handelt:

- Vor einem Klick, der etwas buchen, senden oder löschen kann, bittet die Karte Sie, **Diesen Klick erlauben** oder **Nicht erlauben** zu wählen.
- Bezahlen, Kaufen, Überweisungen und Anmelden sind immer Ihre eigenen Schritte. StarkLLM klickt nicht auf eine Schaltfläche, die es als Bezahlen, Kaufen oder Geldbewegung erkennt, auch nicht nach einem Ja: Die Aufgabe hält davor an und sagt Ihnen, welchen Schritt Sie selbst erledigen. Ist es unsicher, fragt es Sie vorher.
- StarkLLM sieht sich auch die Seite selbst an und fragt im Zweifel lieber nach, statt anzuhalten. Kommen mehrere Zeichen für eine Zahlung zusammen (zum Beispiel eine Kassenseite mit einem Feld für eine Karte oder ein Formular für eine Kontonummer und einen Betrag), drückt es keine Schaltfläche, die etwas auslöst, und sendet nichts aus dem Formular ab, egal wie die Schaltfläche beschriftet ist; die Aufgabe hält dort an und sagt Ihnen, welchen Schritt Sie selbst erledigen. Gibt es nur ein Zeichen (zum Beispiel eine gespeicherte Karte oder einen Gesamtbetrag samt Zahlungsmöglichkeit), fragt es Sie zuerst. Wählen Sie **Diesen Klick erlauben** nur, wenn der Klick nichts bezahlt, nichts kauft und Sie nicht anmeldet; sonst wählen Sie **Nicht erlauben** und erledigen das selbst. Eine Schaltfläche, deren ganzer Name ein Zahlungswort ist, etwa „Jetzt kaufen“, hält die Aufgabe weiterhin an.
- StarkLLM gibt nie Passwörter, Zahlungsdaten oder Codes ein, beantwortet nie eine Prüfung, ob Sie ein Mensch sind, und setzt nie ein Häkchen, mit dem Bedingungen akzeptiert werden. Erledigen Sie diese Schritte selbst im Fenster und drücken Sie dann auf **Weiter** (oder **Überspringen**).
- Bevor es auf einer Website einer Bank, eines Zahlungsdienstes, des Gesundheitswesens oder einer Behörde arbeitet, fragt es: **Für diese Aufgabe erlauben**, **Diese Website immer erlauben**, **Jetzt nicht** oder **Nie auf dieser Website**. Websites für Erwachsene sind gesperrt.
- Beim ersten Cookie-Banner fragt es einmal, ob Sie Cookies **Annehmen** oder **Nur notwendige** möchten, und merkt sich Ihre Antwort für alle Websites.

Ist die Aufgabe erledigt, bleibt die Antwort im Chat. Mit **Diese Seite im Arbeitsbereich speichern** können Sie die Seite aufheben und später Fragen dazu stellen. **Lucy by StarkLLM öffnen** öffnet den Browser für Ihre eigene Nutzung. Web-Aufgaben funktionieren mit einem größeren lokalen Modell (14B oder mehr) deutlich besser.

## Der Browser für Sie selbst {#browser}

Die große Schaltfläche **Browser öffnen** über dem Menü öffnet das Browserfenster jederzeit. Sie sagt auch, wenn Lucy Sie braucht; ihre Frage steht im Chat.

- Schreiben Sie oben eine Webadresse oder einen Suchbegriff. Gesucht wird mit DuckDuckGo, und erst, wenn Sie `Enter` drücken.
- Sie können mehrere Tabs öffnen, Seiten unter **Favoriten** aufheben und besuchte Seiten unter **Verlauf** finden. Beides bleibt verschlüsselt und nur auf diesem Computer.
- Die Startseite zeigt **Oft benutzt** und **Dort weitermachen, wo Sie waren**. **Verlauf löschen** leert beides.

Im Modus **Offline** und **Vertraulich** ist der Browser aus.

## Geplante Web-Aufgaben {#scheduled}

Wählen Sie nach einer abgeschlossenen Web-Aufgabe **Diese Aufgabe wiederholen**, dann **täglich** oder **wöchentlich**, einen Tag und eine Uhrzeit, und klicken Sie auf **Planen**. Eine geplante Aufgabe läuft von selbst, solange StarkLLM läuft und online ist. Sie schaut nur: Jede Rückfrage wird mit „Nein“ beantwortet, sodass sie nie etwas kauft, bucht oder sendet. Ihre Anmeldungen verwendet sie nur, wenn Sie das Häkchen bei **Darf Ihre Anmeldungen in Lucy by StarkLLM verwenden** setzen. Eine Benachrichtigung erscheint, wenn sich eine Antwort geändert hat. Hält ein Durchlauf vor einem Schritt an, den Sie selbst erledigen, gilt er nicht als abgeschlossen: Die letzte Antwort bleibt, wie sie war.

Verwalten Sie sie unter **Einstellungen** > **Datenschutz und Erlaubnisse**, im Abschnitt **Geplante Web-Aufgaben**: **Jetzt ausführen**, **Pausieren**, **Entfernen** und **Letzte Antwort**.

## In einem Projektordner arbeiten {#project-folder}

Schalten Sie zuerst **Das Terminal im +-Menü zeigen** unter **Einstellungen** > **Datenschutz und Erlaubnisse** ein. Öffnen Sie dann im Chat das Menü **+**, wählen Sie unter **Modi** das **Terminal** und wählen Sie einen Projektordner (kein ganzes Laufwerk, nicht Ihren Benutzerordner und keinen Systemordner). StarkLLM kann dann seine Dateien lesen und ändern und dort Befehle ausführen. Das funktioniert auch im Modus Offline, aber nicht im Modus Vertraulich.

- Jede Dateiänderung wird zuerst angezeigt: **Diese Änderung übernehmen**, **Alle Änderungen dieser Aufgabe übernehmen** oder **Nicht ändern**.
- Jeder Befehl fragt nach: **Einmal ausführen** oder **Nicht ausführen**. Nur bei `git status`, `git diff`, `git log`, `git show` und `git branch` gibt es auch **Diesen Befehl für die Aufgabe erlauben**. Tests, Skripte, Befehle, die das Internet nutzen, und verkettete Befehle (mehrere Befehle in einer Zeile) fragen jedes Mal nach. Die Frage zeigt den Befehl genau so, wie er ausgeführt wird: Unsichtbare Zeichen stehen als `⟨U+200B⟩`, und jeder Teil eines verketteten Befehls steht in einer eigenen Zeile. Einige wenige Befehle, die nur nachschauen, laufen ohne Rückfrage.
- StarkLLM fragt möglicherweise noch einmal in einem eigenen Fenster. Wenn Sie es nicht sehen, klicken Sie in der Taskleiste auf StarkLLM.
- Nach der Aufgabe stellt **Dateiänderungen rückgängig machen** die Dateien wieder her. Änderungen durch Befehle, etwa installierte Pakete, werden nicht rückgängig gemacht.

Um den Ordner nicht mehr zu verwenden, klicken Sie auf dem Kärtchen **Terminal** im Eingabefeld auf das **x** (**Diesen Ordner nicht mehr verwenden**).
