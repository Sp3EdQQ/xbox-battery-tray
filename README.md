# Xbox Battery Tray

Mała aplikacja dla Windows, która wyświetla poziom baterii kontrolera Xbox jako ikonka w zasobniku systemowym (tray).

![Tray icon](https://i.imgur.com/placeholder.png)

## Funkcje

- Ikona w trayu zmieniająca kolor w zależności od poziomu baterii:
  - 🟢 Zielony — powyżej 50%
  - 🟠 Pomarańczowy — 21–50%
  - 🔴 Czerwony — do 20%
  - ⚪ Szary — brak kontrolera
- Podpowiedź (tooltip) z dokładnym procentem i szacowanym czasem pracy
- Opcja **"Uruchamiaj z Windows"** w menu — dodaje do autostartu
- Obsługa kontrolerów przewodowych i bezprzewodowych

## Pobieranie

➡️ **[Pobierz XboxBattery.exe](../../releases/latest)** — nie wymaga instalacji, po prostu uruchom.

## Wymagania

- Windows 10 / 11
- Kontroler Xbox (Bluetooth, bezprzewodowy lub kabel)

## Uruchomienie ze źródła

```bash
pip install pystray pillow
pythonw xbox_battery_tray.py
```

## Budowanie exe

```bash
pip install pyinstaller
pyinstaller XboxBattery.spec --clean
```

Gotowy plik znajdziesz w `dist/XboxBattery.exe`.
