# Mouse Jiggler für Omarchy

[English](README.md)

![Einstellungen des Mouse Jigglers in der Omarchy-Leiste](docs/overview.png)

Ein Plugin für die Omarchy-Statusleiste. Nach einer einstellbaren Zeit ohne Maus- und Tastatureingabe fährt der Zeiger ein Quadrat ab. Eine Runde dauert etwa vier Sekunden und endet am Ausgangspunkt. Die Standardwerte sind eine Minute und 200 × 200 px.

## Bedienung

Das Maussymbol in der Statusleiste öffnet die Einstellungen. **Start** speichert die Werte und aktiviert den Jiggler. **Stopp** beendet auch eine laufende Runde. Ein Rechtsklick auf das Symbol stoppt ebenfalls. **Probelauf / Test once** fährt nach drei Sekunden Vorlauf genau eine Runde. Während der anschließenden vier Sekunden Maus und Tastatur kurz ruhen lassen. **Speichern** übernimmt die Einstellungen.

Bei Fernzugriff kann der Linux-Zeiger ausgeblendet sein. Dann zeigt das Plugin während der Bewegung einen Ring an seinen tatsächlich erreichten Positionen. Der Ring lässt alle Eingaben durch und verschwindet am Ende oder beim Abbruch. Der lokale Mauszeiger des Fernzugriffsclients wird vom Linux-Plugin nicht bewegt. Eine VNC-Sitzung mit lokal gezeichnetem Mauszeiger kann deshalb einen stillstehenden Zeiger und den bewegten Ring zeigen.

Die Wartezeit lässt sich von 0,1 bis 240 Minuten einstellen, die Seitenlänge von 10 bis 2000 px. Bei eigener Mausbewegung oder Tastatureingabe bricht die Runde ab. Der Zeiger wird dabei nicht zurückgesetzt. An den Bildschirmrändern wechselt die Fahrtrichtung. Passt die gewählte Größe von der aktuellen Position aus nicht auf den Monitor, meldet das Panel den fehlenden Platz.

Bei gesperrtem Bildschirm pausiert der Jiggler. Nach dem Entsperren beginnt die Wartezeit neu. Mehrere Statusleisten teilen sich denselben Dienst. Nach einer neuen Anmeldung oder einem Neuladen des Plugins muss **Start** erneut betätigt werden. Die Einstellungen bleiben gespeichert. Die Sprache folgt Omarchy, Deutsch und Englisch sind enthalten.

## Installation und Aktualisierung

Voraussetzungen sind Omarchy mit Quickshell-Plugins, Hyprland mit Lua-Schnittstelle und Python 3. Geprüfte Umgebung: Hyprland 0.56.2. Zusätzliche Python-Pakete oder Systemrechte sind nicht erforderlich.

Im Projektordner ausführen:

```bash
python3 install.py
```

Das Skript validiert das Plugin und kopiert es nach `~/.config/omarchy/plugins/mbinder.mouse-jiggler`. Danach aktiviert es den Eintrag rechts in der Statusleiste. Die Quelldateien bleiben im Projektordner. Vorhandene Plugin-Dateien und `shell.json` werden vor der Installation unter `~/.local/state/mouse-jiggler/backups/` gesichert. Für ein Update denselben Befehl erneut ausführen.

Bei einem Update lädt das Skript die Omarchy-Shell neu, damit der bisherige QML-Code vollständig ersetzt wird. Dabei werden Statusleiste und Panels kurz neu gestartet. Während einer aktiven Bildschirmsperre verweigert Omarchy diesen Neustart. Nach dem Entsperren lässt sich die Installation erneut ausführen.

Entfernen:

```bash
python3 install.py --remove
```

## Technische Funktionsweise

`Service.qml` steuert Wartezeit, Start und Stopp zentral. Quickshells `IdleMonitor` erkennt Maus- und Tastaturaktivität. `BarWidget.qml` und `JigglerPanel.qml` verwenden die vorhandenen Omarchy-Komponenten und Theme-Werte. Die Einstellungen liegen im eigenen Eintrag der `~/.config/omarchy/shell.json`. Version 1.0.4 unterstützt Statusleisten wie die Island Bar über einen gemeinsamen lokalen IPC-Client.

Für jede Runde startet der Dienst `bin/jiggle.py`. Seit Version 1.0.3 erzeugt der Helfer relative Mausbewegungen über Waylands virtuelles Mausgerät. Dadurch gelangen sie durch Hyprlands Eingabeverarbeitung und setzen dessen Leerlauferkennung zurück. Die vorherige reine Zeigerversetzung hatte das nicht getan. `bin/wayland_pointer.py` verwendet dafür den lokalen Wayland-Socket, ohne zusätzliche Pakete, Root-Rechte oder Zugriff auf `/dev/uinput`.

Die verwendeten Bewegungsereignisse sind im [Wayland-Protokoll für virtuelle Zeiger](https://github.com/swaywm/wlr-protocols/blob/master/unstable/wlr-virtual-pointer-unstable-v1.xml) beschrieben.

Über den Hyprland-Socket prüft der Helfer vor jedem Schritt, ob der Zeiger noch an der erwarteten Position steht. Nach dem Eingabeereignis prüft er die erreichte Position erneut. Die Bewegung ist relativ, damit eine gleichzeitige eigene Mausbewegung nicht durch einen Sprung zu alten Koordinaten überschrieben wird. Ein kurzlebiger Lua-Ereignisempfänger setzt bei Tastatureingabe nur ein Abbruchflag. Er speichert keine Tasten oder Texte und wird nach der Runde entfernt. Der Sperrzustand wird auch während der Bewegung geprüft. Eine lokale Dateisperre verhindert parallele Helfer. Das virtuelle Gerät verschwindet beim Schließen des Helfers.

Die Seitenlänge bezeichnet logische Desktop-Pixel. Bei Skalierung 1 entspricht das physischen Pixeln. Der Helfer berücksichtigt Monitorpositionen, Skalierung und Drehung. Die Mausbewegung kann den Fensterfokus ändern, wenn Hyprland den Fokus dem Zeiger folgen lässt.

Der Jiggler ändert keine Sperr- oder Bildschirmschonereinstellungen. Bestätigt ist die Eingabeaktivität innerhalb der Linux-Sitzung. Der Windows-Host erhält dadurch keine Mausereignisse. Dafür wäre ein eigener Helfer auf Windows erforderlich.

Eine erfolgreiche Leerlaufprüfung garantiert keinen Teams-Präsenzstatus. Für Teams im Browser gibt es unter **Einstellungen → Benachrichtigungen und Aktivität → Anwesenheit** eine Option zur Aktivität außerhalb von Teams. Dafür muss die Aktivitätserkennung im Browser erlaubt sein. [Microsoft beschreibt diese Einstellung hier](https://support.microsoft.com/en-us/teams/notifications-settings/change-your-status-in-microsoft-teams). Das Plugin ändert weder Teams-Einstellungen noch Browserberechtigungen.

## Prüfungen und Diagnose

```bash
python3 -m unittest discover -s tests -v
node tests/test_safety.js
node tests/test_status.js
omarchy plugin validate plugin
omarchy-shell mbinder.mouse-jiggler status
```

Die Tests prüfen Geometrie, Skalierung, gedrehte Monitore, ungültige Einstellungen, Abbruch ohne Rücksprung und sichere Textausgabe. Node.js wird nur für den Test der QML-Hilfsfunktionen gebraucht.

Zur lokalen Diagnose stehen außerdem folgende Befehle bereit:

```bash
omarchy-shell mbinder.mouse-jiggler start
omarchy-shell mbinder.mouse-jiggler stop
omarchy-shell mbinder.mouse-jiggler test
omarchy-shell mbinder.mouse-jiggler configure 1 200
omarchy-shell shell summon mbinder.mouse-jiggler
```

`status` enthält den aktuellen Zustand und das Ergebnis der letzten Runde, einschließlich der gemessenen Eckpunkte. `pointer` bezeichnet einen Abbruch durch eine zwischenzeitlich veränderte Mausposition, `keyboard` einen Abbruch durch Tastatureingabe. Bei Abbruch enthält das Ergebnis auch die letzte bestätigte Position und die Laufzeit. `marker` meldet die Sichtbarkeit und die Position der Markierung relativ zum angegebenen Monitor. Diese Angaben werden nicht als Bewegungsverlauf auf der Festplatte gespeichert.
