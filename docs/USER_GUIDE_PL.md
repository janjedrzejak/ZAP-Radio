# ZAP Radio · podgląd rozwojowy

ZAP Radio jest przygotowywane dla Zespołu Szkół Technicznych w Ostrowie
Wielkopolskim. Wersja 0.1.0-dev pokazuje układ aplikacji i zachowuje blokadę
awaryjną na komputerze.

## Pulpit

Na pasku z lewej strony można przejść do harmonogramu, biblioteki, ustawień
dźwięku, historii i ustawień systemu. Aplikacja domyślnie uruchamia się
w ciemnym motywie. Na dole paska znajdziesz przełącznik **Ciemny motyw**.
Po uruchomieniu od razu otwiera się pulpit. Przycisk **Automatyzacja**
otwiera sugestie dotyczące konfiguracji emisji.
Zegar emisyjny pokazuje czas warszawski i aktualne oznaczenie CET albo CEST.
Pulpit odlicza czas do następnej przerwy zapisanej w planie lub do końca
bieżącego zezwolenia na emisję albo próbę. Zaplanowana przerwa może być
widoczna również przy wyłączonej automatyzacji. Stan **Na antenie** oznacza,
że aplikacja odtwarza w granicach zezwolenia i podaje sygnał na wyjście.

Pod tytułem utworu zobaczysz przebieg amplitudy, znacznik pozycji oraz czas
od początku, całkowity i pozostały. Bursztynowa linia wskazuje przewidywany
koniec zezwolenia, jeśli wypadnie przed końcem bieżącego utworu. Pasek u dołu
pokazuje stan wyjścia, gotowe utwory i zapisane ustawienia normalizacji.
Między elementami przechodź klawiszem Tab lub Shift+Tab. Przycisk uruchomisz
Spacją, a STOP możesz wywołać skrótem **Ctrl+Shift+S**.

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

## Automatyzacja

Panel **Automatyzacja** pokazuje sugestie dotyczące brakujących ustawień.
Otwórz dowolne ustawienie bezpośrednio z panelu lub z menu po lewej. Panel
można zwinąć w każdej chwili i nadal korzystać z aplikacji. Jeśli przejdziesz
z panelu do ustawień, przycisk **Wróć do automatyzacji** prowadzi na pulpit.

Do emisji według planu potrzebne są dostępne wyjście, zapisany limit
głośności, zaliczona próba STOP i co najmniej jedna aktywna przerwa.
Każda aktywna przerwa musi mieć playlistę z gotowym utworem. Po spełnieniu
warunków zaznacz zgodę i wybierz **Włącz automatyzację**. Jeśli przerwa już
trwa, muzyka może zacząć grać od razu.

**Sprawdź STOP (10 s)** jest dostępne po zapisaniu limitu i wyłączeniu MUTE
przy zwolnionej blokadzie. Gdy pojawi się komunikat **Próba trwa** i usłyszysz
sygnał, naciśnij **STOP awaryjny**. Sprawdź, czy sygnał ucichł i pojawił się
komunikat **Próba STOP zaliczona**. Wybierz **Zwolnij blokadę**. Jeśli STOP
został naciśnięty poza próbą, uruchom ją ponownie.

Po zwykłym zamknięciu i ponownym uruchomieniu aplikacja odczytuje zapisany
limit głośności, zaliczoną próbę STOP i zgodę na emisję. Jeśli konfiguracja
nadal jest ważna, automatyzacja wraca do zapisanego stanu bez udziału operatora.
Po STOP lub użyciu **Wstrzymaj automatyzację** wróć do panelu, aby ponownie
udzielić zgody. Kalibrację powtórz po zmianie urządzenia. Próbę STOP powtórz
po zmianie urządzenia lub limitu, nieoczekiwanym zamknięciu lub przywróceniu
kopii.

## Wybór wyjścia dźwięku

W **Ustawieniach dźwięku** rozwiń pole **Wybierz wyjście** i wskaż urządzenie,
którego ma używać ZAP Radio. Wybór zapisuje się po wybraniu pozycji.
Komunikat **Wybrane wyjście jest dostępne** potwierdza rozpoznanie urządzenia.

Po odłączeniu aplikacja pokazuje niedostępność wybranego wyjścia. Możesz
podłączyć je ponownie albo wskazać inne z listy. Zmiana domyślnego wyjścia
w Windows nie zmienia zapisanego wyboru. Po wybraniu innego urządzenia
wykonaj dla niego kalibrację od początku.

## Kalibracja głośności i próba ręczna

1. W **Ustawieniach dźwięku** wybierz wyjście, wyłącz **MUTE** i ustaw niski **Poziom próbny**.
2. Wybierz **Odtwórz sygnał (5 s)**. Aplikacja pokaże odliczanie. Możesz
   w każdej chwili kliknąć **Zakończ próbę** lub **STOP awaryjny**.
3. Gdy próba się zakończy i poziom jest odpowiedni, wybierz **Zapisz limit**.
   Jeśli chcesz zmienić poziom, odtwórz sygnał ponownie przed zapisem.
4. Wybierz **Próba ręczna (10 s)**, aby ponownie sprawdzić to samo wyjście
   przy zapisanym limicie.

Zakres 1–10% dotyczy wzmocnienia w aplikacji. Głośność na sali zależy także
od ustawień Windows i wzmacniacza. Próba ręczna w tej wersji odtwarza sygnał
testowy.

## MASTER i MUTE

Suwak **MASTER** na pulpicie i w ustawieniach dźwięku steruje tym samym
wyjściem. Przeciągnij uchwyt lub przejdź do niego klawiszem Tab i użyj
strzałek. Uchwyt podąża za kursorem od miejsca chwycenia. Odczyt w dB
i procentach aktualizuje się po zatwierdzeniu ustawienia przez aplikację.
100% amplitudy (0 dB) odpowiada zapisanemu limitowi dla urządzenia.
0% (−∞ dB) wycisza zwykłą emisję. Kalibracja i próba ręczna używają własnego
poziomu i wymagają wcześniejszego wyłączenia MUTE.

**MUTE** natychmiast wycisza aplikację i zachowuje położenie suwaka. Muzyka
w bieżącej emisji przesuwa się dalej do końca zezwolenia. Wyłączenie MUTE
może przywrócić sygnał trwającej, nadal dozwolonej emisji. Włączenie MUTE
podczas próby kończy próbę. Po pierwszym uruchomieniu, aktualizacji z M5
lub przywróceniu kopii MUTE jest włączone. Aby zatrzymać odtwarzanie
i zapisać blokadę, użyj **STOP awaryjny**.

## Harmonogram

1. Otwórz **Harmonogram** i wybierz **Plan tygodniowy** oraz dzień tygodnia.
   Kolumny tygodnia pokazują zapisane przerwy i ich godziny. Wybierz nagłówek
   dnia, aby zobaczyć pełny plan, playlisty i przyciski edycji.
2. Wybierz **Dodaj przerwę** lub **Edytuj**. Wpisz nazwę i godziny w formacie
   `GG:MM`, wybierz playlistę i zapisz. Godzina `24:00` może być końcem
   przerwy. Przerwy w jednym dniu przypadają na rozłączne przedziały.
3. Aby skopiować zapisany plan, wskaż dzień źródłowy i dzień w polu
   **Kopiuj do**. Zaznacz **Zastąp cały plan dnia docelowego** i wybierz
   **Kopiuj plan**.
4. Wybierz **Wyjątki według daty**. Wpisz datę w formacie `RRRR-MM-DD`,
   wskaż kategorię i wybierz **Zapisz wyjątek**. Wyjątek bez przerw zamyka
   dzień dla emisji. Dodaj przerwy zastępcze, jeśli muzyka ma grać w innych
   godzinach. Użyj **Usuń wyjątek i przywróć plan tygodniowy**, aby w tej
   dacie znów obowiązywał plan tygodnia.

## Biblioteka muzyki i playlisty

1. W **Bibliotece muzyki** wybierz **Importuj pliki**. Przytrzymaj **Ctrl** i klikaj
   wybrane pliki MP3 lub WAV. Aby zaznaczyć zakres, kliknij pierwszy plik,
   a następnie ostatni z wciśniętym **Shift**. Kliknij **Dodaj**, aby przesłać
   zaznaczone pliki do jednego importu w tle. Po wybraniu **Importuj folder**
   kliknij dysk na liście po lewej (np. **C:** lub **D:**), przejdź do katalogu
   i kliknij **Dodaj**. Import obejmuje podfoldery. Niedostępne katalogi są
   pomijane, a wynik importu pojawia się w bibliotece.
   **Anuluj** pozostawia bibliotekę bez zmian. Przy otwartym oknie wyboru
   możesz wrócić do głównego okna i nacisnąć **STOP awaryjny**.
2. Po pomiarze gotowe pozycje otrzymają stan **Gotowy**. Jeśli plik został
   odrzucony albo przeniesiony, sprawdź komunikat. Wybierz **Sprawdź ponownie**,
   aby powtórzyć sprawdzenie lub odbudować brakujące wyniki.
   Pasek u góry okna pokazuje ukończone zadania i aktualnie przetwarzany utwór.
   Licznik uwzględnia również zadania zakończone błędem. Podczas normalizacji,
   także w przerwie przed ponowieniem zadania, edycja playlist jest wstrzymana.
   Odblokuje się automatycznie po zakończeniu kolejki.
3. Wpisz nazwę playlisty i wybierz **Utwórz**, a potem wskaż playlistę z listy.
   Etykieta **Wybrana playlista** pokazuje, którą listę edytujesz. Przy utworze
   wybierz **Dodaj do playlisty** albo **Usuń z playlisty**. Pod tytułem
   zobaczysz tagi z nazwami playlist. Po wskazaniu kursorem przewijanej
   lub skróconej listy pojawią się pełne nazwy.
4. W widoku **Wszystkie utwory** możesz wyszukiwać po tytule, wykonawcy
   i nazwie pliku oraz sortować według tytułu, długości lub wykonawcy.
   Przyciskiem **Rosnąco** lub **Malejąco** zmienisz kierunek sortowania.
   **Usuń z biblioteki** usuwa pozycję z katalogu programu bez usuwania
   pliku muzycznego z dysku.
5. Wybierz **Utwory w playliście** i przeciągnij uchwyt obok utworu.
   Możesz też zaznaczyć uchwyt klawiszem Tab i użyć strzałki w górę lub w dół.
   Zapisana kolejność decyduje o emisji sekwencyjnej.
6. Wybierz **Kolejność losowa** lub **Kolejność sekwencyjna**. Opcja
   **Kontynuuj kolejkę przy następnej przerwie** jest włączona dla nowych i
   zaktualizowanych playlist. Jeśli przerwa skończy się w połowie utworu A,
   następna przerwa z tą samą playlistą zacznie się od utworu B, również po
   ponownym uruchomieniu programu. Każda playlista pamięta własne miejsce.
   Wyłącz tę opcję dla playlist, które mają zaczynać od początku przy każdej
   przerwie.

Program pomija utwory niedostępne i po dojściu do końca kolejki zaczyna nowy
cykl. Po zmianie kolejności sekwencyjnej wybiera kolejny utwór za ostatnim
odtworzonym. Jeśli usuniesz ostatnio odtworzony utwór, zacznie od początku
listy. W trybie losowym program kończy zapisaną kolejność bieżącego cyklu,
pomija usunięte utwory, a nowe pozycje uwzględnia w kolejnym losowaniu.

Aby zmienić nazwę wybranej playlisty, kliknij **Zmień nazwę**, wpisz nową
nazwę i wybierz **Zapisz nazwę**. Utwory, kolejność i przypisania w harmonogramie
zostaną zachowane. Aby usunąć playlistę, kliknij **Usuń playlistę** i potwierdź.
Utwory pozostaną w bibliotece. Przerwy używające usuniętej playlisty będą
wyciszone do czasu zmiany przypisania.

W **Ustawieniach systemu**, w sekcji **Normalizacja głośności**, wybierz
**Wyłącz normalizację**, by skrócić przygotowanie nagrań. Program zachowa
poziom z pliku i sprawdzi limit szczytowy gotowego nagrania. Pozycje
przekraczające limit zostaną pominięte. Różnice głośności między nagraniami
będą słyszalne. Przycisk **Włącz normalizację** przywraca wyrównywanie poziomów.
Nagrane komunikaty przechodzą normalizację, nawet jeśli muzyka gra z
oryginalnym poziomem.

Zmiana trybu przerywa bieżące przeliczanie i wstrzymuje automatyzację.
Po przygotowaniu biblioteki włącz automatyzację ponownie. W **Ustawieniach
zaawansowanych** możesz ustawić poziom docelowy i limit szczytowy.
Domyślne wartości to −18 LUFS i −2 dBTP. Limit szczytowy obowiązuje w obu trybach.

## Pauza i lista emisyjna

Na **Pulpicie emisyjnym** wybierz **Pauza**, aby wyciszyć muzykę i zachować
miejsce w utworze. **Wznów** wraca do zapamiętanego miejsca po sprawdzeniu
przerwy, wyjścia i nagrania. Odliczanie przerwy biegnie podczas pauzy.
Gdy zacznie się końcowe wyciszanie, wznowienie nie będzie już dostępne.
Kolejna przerwa zacznie się zgodnie z kolejką playlisty. **Wstrzymaj
automatyzację** wyłącza kolejne zaplanowane emisje. **STOP awaryjny**
przerywa także komunikat i anuluje oczekujące wznowienie.

Przewijana **Lista emisyjna** grupuje utwory od bieżącej przerwy do końca dnia.
Godziny są podane w czasie warszawskim. Bieżący utwór pokazuje rzeczywisty
start. Następne wejścia to prognozy. Podczas pauzy ich godziny zależą od chwili
wznowienia. Zapis **1:20 z 3:45** oznacza, że w zaplanowanym czasie zmieści się
minuta i 20 sekund utworu trwającego 3 minuty i 45 sekund.

## Nagrane komunikaty i USB MIDI

1. W **Ustawieniach systemu** odszukaj **Nagrane komunikaty**. Wpisz nazwę i wybierz
   **Dodaj z MP3 lub WAV**. Przy pustej nazwie program użyje tytułu z biblioteki.
   Możesz dodać kilka nagrań. Wybierz nagranie z listy, by sprawdzić jego stan,
   zmienić nazwę lub ustawić je jako szybki komunikat na pulpicie.
2. Na pulpicie wybierz **Nadaj komunikat** albo wybierz inne nagranie z listy
   w ustawieniach i kliknij **Nadaj wybrany**. Gotowy komunikat może wejść
   przed rozpoczęciem końcowego wyciszania, jeśli mieści się w czasie przerwy.
   Muzyka ustąpi na tym samym wyjściu i wróci od zapisanego miejsca, jeśli nadal
   trwa uprawniona przerwa. Utwór wcześniej wstrzymany pozostanie w pauzie.
3. W **Przypisaniach MIDI** wybierz urządzenie i jedną z akcji
   **Nadaj wybrany komunikat**, **Pauza muzyki** lub **Wznów muzykę**.
   Dla nadawania wybierz nazwane nagranie lub szybki komunikat z pulpitu.
   Kliknij **Naucz sygnału i zapisz**, naciśnij i zwolnij fizyczny przycisk.
   Nauka zapisuje sygnał bez emisji. Możesz też wpisać kanał 1–16 oraz numer
   nuty lub CC od 0 do 127 i kliknąć **Zapisz przypisanie**.
4. Zapisane przypisanie ma własne urządzenie, kanał, sygnał i akcję.
   Wybierz **Edytuj** albo **Usuń** w odpowiednim wierszu. Ten sam sygnał
   urządzenia można zapisać tylko raz. Usunięcie nagrania usuwa przypisania
   wskazujące to nagranie. Szybki komunikat i dawne przypisanie są przenoszone
   podczas aktualizacji.

Przycisk CC powinien wysyłać 127 przy naciśnięciu i 0 przy zwolnieniu.
Po uruchomieniu programu lub ponownym podłączeniu kontrolera pierwsze
zwolnienie przygotowuje funkcję do użycia. **Wznów muzykę** wraca wyłącznie
do zapamiętanego miejsca w tej samej nadal uprawnionej przerwie.
Ekran działa też bez kontrolera. Komunikaty zawsze przechodzą normalizację
i podlegają temu samemu MUTE, STOP oraz limitowi głośności co muzyka.
Priorytet dzwonka i mikrofonu zależy od szkolnej instalacji nagłośnieniowej.

## Historia emisji

**Historia emisji** pokazuje ostatnie 100 zapisanych zdarzeń w czasie
warszawskim. Przebieg nadawania nagrania znajdziesz pod etykietą **Komunikat**.
Wyszukaj nazwę utworu lub playlisty i wybierz rodzaj zdarzenia,
aby zawęzić listę. Filtr dotyczy widocznej historii.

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

## Instalacja w systemie Windows

Uruchom sprawdzony instalator na koncie, z którego będzie korzystać ZAP
Radio. Instalator zawiera środowisko aplikacji i narzędzia audio. Skrót
**ZAP Radio** znajdziesz w menu Start. Przed aktualizacją utwórz kopię
konfiguracji i zakończ aplikację z zasobnika. Harmonogram, biblioteka
i historia pozostają na koncie także po odinstalowaniu.

Aby wrócić do wcześniejszej wersji, odinstaluj bieżącą i użyj zachowanego
instalatora zgodnego z wersją bazy. Przed ponowną emisją sprawdź konfigurację
i próbę STOP.

## Zasobnik i start po zalogowaniu

- Zminimalizuj okno lub wybierz **Ukryj okno w zasobniku** przy zamykaniu.
  Ukryte ZAP Radio nadal wykonuje zapisany harmonogram.
- Kliknij ikonę ZAP Radio obok zegara, aby przywrócić okno. W menu ikony
  są także **STOP awaryjny** i **Zakończ ZAP Radio**. Zakończenie aplikacji
  zatrzymuje jej dźwięk.
- W **Ustawieniach systemu** możesz włączyć albo wyłączyć **start po
  zalogowaniu** dla bieżącego konta Windows. Start po zalogowaniu korzysta
  z zapisanej konfiguracji emisji i stanu STOP.
- W tej samej sekcji wybierz **Otwórz folder dziennika**, aby znaleźć ostatnie
  zdarzenia techniczne. Dziennik przechowuje stan aplikacji i zdarzenia
  uruchomienia, zatrzymania oraz zmian wyjścia.

## Przygotowanie komputera do pilotażu

Z administratorem wybierz analogowe wyjście prowadzące do wzmacniacza. Ustal
z obsługą szkoły ustawienia zasilania, uśpienia, zamykania pokrywy i dźwięków
powiadomień. Przed pilotażem sprawdźcie uruchomienie po ponownym zalogowaniu,
poziom głośności i pierwszeństwo mikrofonu oraz komunikatów na wzmacniaczu.
Podłączenie podglądu do szkolnego nagłośnienia wymaga zgody właściciela produktu.
