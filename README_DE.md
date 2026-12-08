# Ferienwohnungs-App – Kurzüberblick

Dies ist eine selbst gehostete Kalender-App für die Belegung einer einzelnen Ferienwohnung. Sie kann unter verschiedenen Namen betrieben werden: `APP_NAME` legt den Anzeigenamen fest, das Docker-Image bleibt identisch.

- **Öffentliche Ansicht:** nur die belegten Zeiträume, ohne Gastnamen oder Kontoinformationen.
- **Mit Login und MFA:** Reservationen erstellen, Details ansehen, Reinigung angeben und Berechtigungen verwalten.
- **Technik:** Python/Flask, Gunicorn, PostgreSQL, PWA und optional Web Push.

## Einrichtung

1. PostgreSQL-Datenbank separat einrichten und ein Backup-Konzept festlegen.
2. `examples/compose.example.yml` als Ausgangspunkt nutzen, als **eigene** `compose.yaml` speichern und alle erforderlichen Zugangsdaten einsetzen. Die Beispiel-Datei enthält bewusst keine echten Secrets.
3. Das offizielle, nach Prüfung veröffentlichte Image verwenden oder selbst bauen: `docker build -t ferienwohnung:local .`.
4. Hinter HTTPS-Reverse-Proxy bereitstellen. Anmeldung über reines HTTP ist wegen Secure Cookies nicht vorgesehen.
5. Erstes Adminkonto mit `ADMIN_USERNAME` / `ADMIN_PASSWORD` anlegen und TOTP-MFA einrichten.

**Wichtig:** Ein ZIP-Update überschreibt keine `compose.yaml`: Die Datei wird absichtlich nicht mitgeliefert. Für jede Wohnung eine eigene Datenbank und eigene Konfiguration einsetzen. Die öffentliche Veröffentlichung steht unter Vorbehalt der [Release-Prüfliste](docs/RELEASE_CHECKLIST.md).

Ausführliche Dokumentation (Englisch): [README.md](README.md), [Deployment](docs/DEPLOYMENT.md), [Sicherheit](SECURITY.md). Lizenz: [MIT](LICENSE).
