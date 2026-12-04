# Zaryglowani: odświeżona strona

Statyczna wersja strony escape roomu Zaryglowani (Szczecin). Treść pochodzi z https://zaryglowani.erstech.eu, rezerwacje prowadzą do tamtejszego kalendarza.

- `python3 build.py fetch` pobiera teksty i zdjęcia z działającej strony do `content/` i `assets/img/`
- `python3 build.py` składa stronę do `dist/`
- `python3 scripts/slots.py dist/slots.json` pobiera wolne godziny

GitHub Actions składa i publikuje stronę po każdym pushu i co 15 minut (świeże wolne terminy).
