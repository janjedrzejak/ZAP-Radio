# ZAP Radio · podgląd rozwojowy

ZAP Radio jest przygotowywane dla Zespołu Szkół Technicznych w Ostrowie
Wielkopolskim. Wersja 0.1.0-dev pokazuje układ aplikacji i zachowuje blokadę
awaryjną na komputerze.

## Pulpit

Na pasku z lewej strony można przejść do harmonogramu, biblioteki, ustawień
dźwięku, historii i ustawień systemu. Na dole tego paska znajduje się
przełącznik **Ciemny motyw**. Pulpit pokazuje dostępność lokalnej bazy i stan
blokady.

## STOP awaryjny

Przycisk **STOP awaryjny** jest widoczny na każdej stronie. Komunikat
**Blokada awaryjna aktywna** potwierdza zapis STOP. Blokada pozostanie aktywna
po ponownym uruchomieniu programu.

Jeśli pulpit pokazuje **Błąd danych bezpieczeństwa**, aplikacja pozostaje
wyciszona, a zapis blokady nie jest potwierdzony. Komunikat **Wymagana kontrola
po restarcie** pojawia się po przywróceniu kopii lub nieoczekiwanym zamknięciu
programu.
Po zapisanym STOP lub przywróceniu kopii sprawdź ustawienia i wybierz
**Zwolnij blokadę**, jeśli można bezpiecznie wznowić próby dźwięku.
Automatyzacja pozostanie wyłączona. Błąd danych bezpieczeństwa zgłoś
osobie odpowiedzialnej za konfigurację.

## Wybór wyjścia dźwięku

W **Ustawieniach dźwięku** rozwiń pole **Wybierz wyjście** i wskaż urządzenie,
którego ma używać ZAP Radio. Wybór zapisuje się po wybraniu pozycji.
Komunikat **Wybrane wyjście jest dostępne** potwierdza rozpoznanie urządzenia.

Po odłączeniu aplikacja pokazuje niedostępność wybranego wyjścia. Możesz
podłączyć je ponownie albo wskazać inne z listy. Zmiana domyślnego wyjścia
w Windows nie zmienia zapisanego wyboru. Po wybraniu innego urządzenia
wykonaj dla niego kalibrację od początku.

## Kalibracja głośności i próba ręczna

1. W **Ustawieniach dźwięku** wybierz wyjście i ustaw niski **Poziom próbny**.
2. Wybierz **Odtwórz sygnał (5 s)**. Aplikacja pokaże odliczanie. Możesz
   w każdej chwili kliknąć **Zakończ próbę** lub **STOP awaryjny**.
3. Gdy próba się zakończy i poziom jest odpowiedni, wybierz **Zapisz limit**.
   Jeśli chcesz zmienić poziom, odtwórz sygnał ponownie przed zapisem.
4. Wybierz **Próba ręczna (10 s)**, aby ponownie sprawdzić to samo wyjście
   przy zapisanym limicie.

Zakres 1–10% dotyczy wzmocnienia w aplikacji. Głośność na sali zależy także
od ustawień Windows i wzmacniacza. Próba ręczna w tej wersji odtwarza sygnał
testowy. Automatyczna emisja muzyki i normalizacja są w przygotowaniu.

## Kopia zapasowa konfiguracji

1. Otwórz **Ustawienia systemu** i wybierz **Utwórz kopię**.
2. Wskaż folder, w którym chcesz zachować kopię. Poczekaj na komunikat
   **Zapisano kopię konfiguracji** i sprawdź podaną ścieżkę pliku `.sqlite3`.

Selektor domyślnie otwiera folder **Dokumenty**, jeśli jest dostępny. Gdy
pojawi się komunikat **Nie można zapisać kopii w wybranym folderze**, wybierz
**Utwórz kopię** ponownie i wskaż folder, w którym możesz zapisywać pliki.

Kopia obejmuje harmonogram, wyjątki kalendarza, wybór wyjścia, jego zapisany limit i stan blokady. Pliki
muzyczne przechowuj osobno. STOP działa także podczas tworzenia kopii.

## Przywracanie konfiguracji

1. W **Ustawieniach systemu** wybierz **Przywróć z kopii** i wskaż plik kopii.
2. Sprawdź jego ścieżkę i wybierz **Przywróć i zamknij**. Aplikacja kończy
   pracę przed wymianą konfiguracji. Przeczytaj komunikat o wyniku.
3. Uruchom ZAP Radio ponownie i sprawdź ustawienia. Automatyzacja pozostaje
   wyłączona, a zapisana blokada STOP nadal obowiązuje.

Po udanym przywróceniu komunikat podaje ścieżkę pliku ratunkowego, jeśli
wcześniej istniała lokalna baza. ZAP Radio zachowuje jeden taki plik z danymi
sprzed ostatniej wymiany. Aby wskazać plik ratunkowy do przywrócenia,
najpierw skopiuj go do osobnego folderu. W razie błędu sprawdź komunikat
i przekaż go osobie odpowiedzialnej za konfigurację.

## Przygotowanie komputera do pilotażu

Z administratorem wybierz analogowe wyjście prowadzące do wzmacniacza. Ustal
z obsługą szkoły ustawienia zasilania, uśpienia, zamykania pokrywy i dźwięków
powiadomień. Przed pilotażem sprawdźcie uruchomienie po ponownym zalogowaniu,
poziom głośności i pierwszeństwo mikrofonu oraz komunikatów na wzmacniaczu.
Podłączenie podglądu do szkolnego nagłośnienia wymaga zgody właściciela produktu.
