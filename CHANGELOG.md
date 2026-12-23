# Wijzigingen

Nieuwe functies en verbeteringen per versie. Installatiepakketten staan bij de
[releases](https://github.com/rene-timmermans/PixelPickle/releases).

## [1.13.4](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.13.4) (23 december 2026)

De keuzelijst met papiersoorten toont nu leesbare namen.

- **Papiersoorten met hun echte naam.** Bij **Geavanceerde instellingen** in de afdrukweergave zie je onder Linux de papiernamen van de printer zelf, waar mogelijk in de gekozen taal: bijvoorbeeld "Foto Glans Papier" in plaats van een code.
- **Afdrukkwaliteit in je eigen taal.** Conceptkwaliteit, Normaal en Hoog zijn nu ook vertaald bij printers die zonder eigen driver werken.

## [1.13.3](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.13.3) (23 december 2026)

PixelPickle waarschuwt nu voordat er iets uit je bestand verloren gaat, en een reeks kleinere fouten is opgelost.

- **Animaties en pagina's.** Sla je op over een geanimeerde GIF of WebP of een TIFF met meer pagina's, dan vraagt PixelPickle eerst of dat mag, want alleen het getoonde beeld wordt bewaard.
- **Lagen.** Sla je een afbeelding met lagen op als bijvoorbeeld PNG of JPEG, dan vraagt PixelPickle bij het sluiten of je ook een versie met lagen wilt bewaren.
- **Batchverwerking.** Originelen met lagen of meer pagina's gaan pas naar de prullenbak als je dat bevestigt.
- **Eigen penselen, vormen en lijsten** worden niet meer zonder vraag vervangen.
- **Gereedschappen.** De airbrush stopt als je van gereedschap wisselt, een bijsnijkader blijft bij zijn eigen afbeelding, en ongedaan maken werkt goed terwijl je met de Pen of tekst bezig bent.
- **Mooier resultaat.** Klonen langs de rand maakt geen gaten meer en verzachten geeft geen donkere randen.
- **Minder geheugen nodig** voor pixelvorming en vullen. Een te grote nieuwe afbeelding wordt vooraf gemeld.
- **.pspimage** bewaart de resolutie. Nieuwe tekst en de afdrukgrootte volgen de resolutie van het bestand.
- **Bewaren zonder locatie** laat nu ook de fabrikantgegevens van de camera weg, omdat de locatie daar soms nog in staat.

## [1.13.2](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.13.2) (23 december 2026)

Beveiligingsupdate, aangeraden voor iedereen, met ook betere bescherming tegen verlies van werk.

- **Veiliger omgaan met bestanden van anderen.** Een foto of project uit onbekende bron kan geen andere code of programma's meer laten starten, geen verbinding met een andere computer uitlokken en PixelPickle niet laten vastlopen. EPS-bestanden openen daarom niet meer.
- **Lettertypen gecontroleerd.** De Microsoft-kernlettertypen worden alleen geïnstalleerd als de download echt het origineel is.
- **Geen werk meer kwijt.** Dit gaat nu goed bij **Alles sluiten** met twee vensters van één afbeelding, opslaan tijdens het bewerken met de Pen, afsluiten en toch annuleren, en exporteren als de schijf vol is. Geplakte afbeeldingen, schermopnamen en duplicaten vragen bij sluiten of je ze wilt opslaan.
- **Batchverwerking en hernoemen.** Een omgezet bestand op een geheugenkaart gaat niet meer per ongeluk naar de prullenbak. Mislukt **Namen in batch wijzigen**, dan krijgen alle bestanden hun oude naam terug.
- **Herstelkopieën blijven bewaard** tot je ze herstelt of zelf verwijdert.
- **Voorinstellingen van effecten werken in elke taal.** **Standaardwaarden** en **Laatst gebruikt** deden buiten het Nederlands niets.
- **Minder geheugen nodig** bij grote foto's, onder meer voor mediaan, verwringen en het selecteren van gelijke kleuren. Een lasso met weinig punten werkt nu ook met **Vloeiend**.
- **Downloads controleren.** Bij elke release staat voortaan een bestand `SHA256SUMS`.

## [1.13.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.13.1) (22 december 2026)

HEIC en AVIF werken nu altijd op Debian en Ubuntu, en een duidelijkere melding als er een codec ontbreekt.

- **HEIC en AVIF op Debian 13 en Ubuntu 26.04.** Het benodigde pakket `kimageformat6-plugins` wordt nu altijd mee geïnstalleerd. Eerder kon het ontbreken en gaf PixelPickle alleen de melding dat het bestand niet geopend kon worden.
- **Duidelijke melding.** Kan je systeem een HEIC-, AVIF- of JPEG XL-bestand niet openen, dan zegt PixelPickle dat en noemt het waar mogelijk het pakket dat je nodig hebt.

## [1.13.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.13.0) (22 december 2026)

HEIC en AVIF als volwaardige formaten, behoud van fotogegevens en een prettigere batchverwerking.

- **HEIC en AVIF openen en opslaan.** Ze staan nu ook bij **Opslaan als** en in **Batchverwerking**, met kwaliteitskeuze en transparantie, en je kunt ze gebruiken als patroon, masker, selectie en penseel. JPEG XL kun je openen. PixelPickle toont alleen de formaten die je systeem ondersteunt; op Windows en Arch zitten HEIC en AVIF erbij.
- **Fotogegevens (EXIF) en kleurprofiel blijven bewaard.** Datum, camera en locatie gaan mee bij opslaan en exporteren. Bij **Voorkeuren bestandsindelingen** kies je of je ze bewaart, zonder locatie bewaart of weglaat. TIFF bewaart alleen de basisgegevens. Op Debian, Ubuntu en Fedora blijft bij HEIC alleen het kleurprofiel bewaard.
- **Staande HEIC-foto’s openen nu altijd rechtop.** Op sommige systemen, waaronder Arch, lagen ze op hun kant.
- **Originelen verwijderen in Batchverwerking.** Met deze nieuwe optie gaan de originelen naar de prullenbak, elk pas nadat het nieuwe bestand is gecontroleerd. Kan de datum of locatie van een foto niet mee, dan krijg je eerst een waarschuwing en kies je zelf.
- **Voortgang in Batchverwerking.** Je ziet direct welk bestand aan de beurt is en kunt tussentijds annuleren.
- **Gelijke namen in één batch overschrijven elkaar niet meer**, ook niet met **Bestaande bestanden overschrijven** aan.

## [1.12.2](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.12.2) (22 december 2026)

Bestandsvensters verschijnen nu in de gekozen taal.

- **Titels en bestandstypen zijn vertaald.** Bij openen, opslaan, exporteren en het kiezen van een map stonden sommige teksten nog in het Nederlands, zoals “Alle afbeeldingen”. Ze volgen nu de taal van PixelPickle, ook in **Batchverwerking**.

## [1.12.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.12.1) (22 december 2026)

HEIC-foto’s zijn direct zichtbaar bij het openen.

- **HEIC en HEIF staan nu onder Alle afbeeldingen.** Je ziet deze foto’s standaard bij **Openen** en bij het toevoegen van bestanden in **Batchverwerking**, en je kunt ze ook naar het venster slepen. Dit werkt op systemen die HEIC kunnen lezen.

## [1.12.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.12.0) (20 december 2026)

Afdrukken met maatvoering en snellere ruisverwijdering.

- **Linialen in de afdrukweergave.** Boven en links van het vel staan linialen in centimeters, met een streepje per centimeter en een getal om de 5 cm. Tijdens het slepen en schalen lichten de randen van de afbeelding daarop op in de accentkleur, zodat je direct ziet waar ze uitkomt.
- **Grofkorreligheid van digitale camera verwijderen en Eénstaps-grofkorreligheid verwijderen rekenen bijna drie keer zo snel**, met hetzelfde fraaie resultaat.
- **Vervagen gaat een kwart sneller** in alle effecten en penselen die het gebruiken.

## [1.11.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.11.1) (20 december 2026)

Plakken, fotocorrectie en afdrukken werken nog prettiger.

- **Grotere afbeeldingen plakken blijft helemaal bewaard.** Plak een afbeelding die groter is dan je doek als nieuwe laag: **Selecteren** toont het volledige kader met alle hoekgrepen, ook buiten het doek, zodat je meteen kunt schalen en verschuiven. Dat geldt ook voor slepen met Ctrl.
- **Slimme fotocorrectie en Eénstaps-fotocorrectie rekenen vele malen sneller**, ook op grote foto’s en met **Voorbeeld op afbeelding**.
- **De afdrukweergave neemt het actuele formaat over** na bijsnijden of formaat wijzigen.
- **Klik met Verplaatsen op een object en die laag wordt meteen actief**, net als met **Selecteren**. Dat werkt met beide gereedschappen ook als de achtergrondlaag actief is; gekoppelde lagen bewegen samen mee.

## [1.11.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.11.0) (14 december 2026)

Sneller en zuiniger werken met lagen.

- **Ongedaan maken bewaart per stap alleen wat er veranderd is.** Ook grote foto’s met veel lagen blijven daardoor licht, en de geschiedenis houdt zelf een vaste geheugengrens aan.
- **Lagen worden alleen verrekend waar ze inhoud hebben.** Mengmodi als **Kleurtoon**, **Kleur** en **Luminantie**, maskers en lagengroepen verversen daardoor vele malen sneller.
- **Selecteren en Verplaatsen rekenen elke keer vanaf de oorspronkelijke pixels van de laag.** Schaal in stappen zonder dat de afbeelding zachter wordt. Wat je buiten het doek schuift, komt volledig terug als je het weer binnen haalt.

## [1.10.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.10.0) (10 december 2026)

Papiersoort en afdrukkwaliteit kiezen, en beeldaanpassingen die direct zichtbaar zijn in de afdrukweergave.

- **Papiersoort en afdrukkwaliteit kiezen.** Via **Bestand → Afdrukken → Geavanceerde instellingen** kies je de papiersoort en afdrukkwaliteit voor je foto; op Linux toont PixelPickle de opties van de geselecteerde printer. Bij drivers die papier en kwaliteit combineren, past de lijst met kwaliteitsstanden zich aan het gekozen papier aan, en biedt de driver meerdere afdrukresoluties aan, dan kun je ook de DPI kiezen.
- **Printereigenschappen op Windows.** Op Windows kun je bij het afdrukken de printereigenschappen openen.
- **Grijswaarden, helderheid, contrast en verzadiging zijn direct zichtbaar in de afdrukweergave** en gelden ook bij opslaan als PDF. De plaats en afmetingen van de afbeelding op het vel blijven behouden.

## [1.9.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.9.1) (10 december 2026)

Preciezer werken met het raster.

- **Punten springen alleen nog naar het raster als het raster zichtbaar is.** Voorheen kon uitlijnen op raster aan staan terwijl het raster verborgen was, waardoor selecties en andere gereedschappen naar onzichtbare lijnen sprongen. Houd Alt ingedrukt om een punt zonder uitlijnen te plaatsen.
- **Het raster geldt nu voor alle afbeeldingen en wordt onthouden.**

## [1.9.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.9.0) (10 december 2026)

Afdrukken in een venster waarin je ziet wat je krijgt.

- **Plaats de afbeelding op het papier.** Versleep en vergroot de afbeelding op het papier, typ positie en afmeting in mm of maak hem **Papiervullend**. Ontgrendel de verhouding om breedte en hoogte los in te stellen.
- **Papier en uitvoer.** Kies papier van A3 tot Legal, staand of liggend, **Randloos afdrukken** op printers die het kunnen, of **Opslaan als PDF**.
- **Afdrukken en het oude Afdrukweergave zijn samengegaan** in dit venster.
- **Met documenten in tabbladen verschijnt na het sluiten van een afbeelding de volgende niet meer als los venster.**

## [1.8.2](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.8.2) (8 december 2026)

Het menu-item en de pakketomschrijvingen zijn in het Engels, met een Nederlandse vertaling in het menu.

## [1.8.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.8.1) (8 december 2026)

Minder geheugengebruik bij lang werken: gesloten vensters (zoals effectvensters met hun voorbeeld) en de instellingen van eerder gekozen gereedschappen bleven tot het afsluiten in het geheugen staan.

## [1.8.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.8.0) (8 december 2026)

PixelPickle is er nu ook voor Windows 10 en 11.

- **Installer of zip.** Een installer die zonder beheerdersrechten installeert, en een zip om zonder installatie te gebruiken.
- **Tekst gebruikt op Windows standaard een echt vectorlettertype**, zodat tekst, tekst in curven en patronen in tekst goed werken.
- **De augurk in Over PixelPickle heeft zijn ogen, wenkbrauwen en mond terug**; bij een licht thema vielen die weg.

## [1.7.2](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.7.2) (2 december 2026)

**Selecties → Vanuit vectorobject** werkt nu ook bij vectorobjecten met een lijn; voorheen gebeurde er dan niets.

## [1.7.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.7.1) (18 november 2026)

Het exacte voorbeeld in effectvensters werkt op elke Python-versie, ook op Fedora met Python 3.15.

## [1.7.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.7.0) (17 november 2026)

Afbeeldingen openen of als laag toevoegen door ze te slepen.

- **Afbeeldingen openen door ze te slepen.** Sleep afbeeldingsbestanden vanuit je bestandsbeheerder, een schermafdruk of een browser ergens op het venster en ze gaan meteen open. Alle formaten die PixelPickle kan openen, werken zo: PNG, JPEG, WebP, OpenRaster, .pspimage en meer.
- **Als nieuwe laag met Ctrl.** Houd Ctrl ingedrukt bij het loslaten boven een geopende afbeelding, en de afbeelding komt daarin als nieuwe laag, met het midden precies op de plek waar je loslaat. De laag krijgt de naam van het bestand; meerdere bestanden worden elk een eigen laag.
- **De handleiding (F1) beschrijft het in alle negen talen.**

## [1.6.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.6.0) (15 november 2026)

Een rustigere standaardwerkbalk met alleen iconen, met een nieuwe knop voor **Bewerking op volledig scherm**. **Foto verbeteren** staat nu als submenu bovenaan in **Aanpassen**; in **Beeld** staan de werkbalken en de paletten elk in een eigen submenu, met vinkjes.

## [1.5.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.5.0) (15 november 2026)

**Voorbeeld op afbeelding** toont de echte kleuren, ook terwijl een effectvenster open is. Het Na-voorbeeld in effectvensters wordt op volle resolutie berekend en is daardoor precies gelijk aan het eindresultaat, en de afbeelding volgt altijd de laatste instellingen.

## [1.4.3](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.4.3) (15 november 2026)

**Ongedaan maken** en **Opnieuw** worden grijs als er niets meer ongedaan te maken of opnieuw uit te voeren is.

## [1.4.2](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.4.2) (15 november 2026)

Kleurvakjes in effectvensters (zoals bij **Als knop**) tonen de gekozen kleur egaal en exact, en de kleurkiezer opent altijd in de vertrouwde kleuren van je thema.

## [1.4.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.4.1) (15 november 2026)

De gebruikershandleiding is een zelfstandig venster: het kan ook achter het hoofdvenster, heeft een eigen plek op de taakbalk en sluit mee met PixelPickle.

## [1.4.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.4.0) (15 november 2026)

Vernieuwde gebruikershandleiding (F1): genummerde hoofdstukken met een klikbare inhoudsopgave, een zoekbalk die alle treffers markeert en de knoppen **Inhoud**, **Vorige** en **Volgende**. Het venster kan naast je werk open blijven staan.

## [1.3.2](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.3.2) (12 november 2026)

Klikken op een stap in het palet **Geschiedenis** gaat nu meteen, ook bij grote afbeeldingen met veel stappen.

## [1.3.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.3.1) (12 november 2026)

Lagengroepen spiegelen als geheel en een beter leesbaar lagenpalet.

- **Spiegelen en omdraaien van een lagengroep gebeurt als geheel**, op dezelfde plek.
- **Het oogje en het uitklappijltje in het lagenpalet zijn altijd goed te zien**, ook op de geselecteerde rij en in elk thema.

## [1.3.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.3.0) (12 november 2026)

Aanpassingen en effecten op lagengroepen, en een kader dat de gekozen laag volgt.

- **Aanpassingen en effecten werken op lagengroepen.** Is een groep de actieve laag, dan wordt elke rasterlaag erin bewerkt en toont het voorbeeldvenster de hele groep.
- **Het kader van Selecteren volgt de gekozen laag.** Kies je in het lagenpalet een andere laag, dan staat het kader meteen om die laag.

## [1.2.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.2.0) (12 november 2026)

Het gereedschap **Selecteren** werkt op lagengroepen.

- **Verplaatsen, schalen en roteren doen de hele groep als één geheel.**
- **Uitlijnen, Verdelen en Even groot maken werken ook op de lagen in een groep.**
- **Klik je met Selecteren op iets van een andere laag, dan wordt die laag meteen actief** en kun je haar direct slepen.

## [1.1.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.1.0) (12 november 2026)

Kleur kiezen met Ctrl en een reeks kleinere verbeteringen.

- **Kleur kiezen met Ctrl.** Met Ctrl ingedrukt kies je bij het **Penseel**, **Kleur vervangen** en **Naar doel overgaan** meteen een kleur met de pipet.
- **Spiegelen zonder selectie spiegelt een laag op haar eigen plek.**
- **Naar doel overgaan wordt niet sterker** als je twee keer over dezelfde plek gaat.
- **Selecties van 1 pixel breed of hoog lukken nu altijd.**
- **Kleine verfijningen.** Een schuifbalk bij de laagdekking, smallere tabbladen boven de kleurkiezer en de augurk in het infovenster.

## [1.0.4](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.0.4) (8 november 2026)

De rechterkolom met **Materialen** en **Lagen** is veel smaller te slepen (van ongeveer 311 naar 203 pixels). De dekkingsschuif en de mengmodus in het lagenpalet kunnen nu krimpen en de tabbalk van het materialenpalet is compacter.

## [1.0.3](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.0.3) (8 november 2026)

De kleurvakken in het materialenpalet zijn precies uitgelijnd met het kleurenspectrum ernaast: de bovenkant van het voorgrondvak op de bovenkant van het spectrum, de onderste knopjes op de onderkant. Dat blijft kloppen bij een ander thema, bij het verbreden van het palet en op het tabblad **Stalen**.

## [1.0.2](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.0.2) (8 november 2026)

Strakker materialenpalet: de knopjes onder de kleurvakken (kleur, verloop, patroon, transparant) staan tegen elkaar aan, het kleurvak is even breed als die rij, en het vinkje **Alle gereedschappen** staat op een eigen regel. Daardoor kan het palet smaller.

## [1.0.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.0.1) (8 november 2026)

Een eigen lettertoets voor elk gereedschap en meer keuze in de algemene programmavoorkeuren.

- **Elk gereedschap heeft een eigen lettertoets**, zoals B voor **Penseel** en S voor **Selectie**. Ook Ctrl+F4 (**Sluiten**) en Ctrl+W (**Aanpassen aan afbeelding**) staan voor je klaar.
- **Algemene programmavoorkeuren heeft drie onderwerpen:** **Taal**, **Transparantie en arcering** en **Lettertypen**. Bij **Transparantie en arcering** stel je de grootte en kleuren van het ruitjespatroon achter doorzichtige delen in, en de arcering en zwevende balk bij bijsnijden.
- **Microsoft-kernlettertypen met één klik.** Onder **Lettertypen** download en installeer je de Microsoft-kernlettertypen (Arial, Times New Roman, Verdana en meer); ze worden bij de oorspronkelijke bron opgehaald, in je eigen lettertypemap gezet en zijn meteen te gebruiken. Hiervoor gebruikt PixelPickle het programma cabextract of 7z.
- **Schuifbalken rond een afbeelding die groter is dan het venster.**

## [1.0.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.0.0) (8 november 2026)

PixelPickle is compleet: alle gereedschappen en menu-opdrachten zijn er, in negen talen en met een uitgebreide handleiding.

- **Tekst met opmaak per woord** (vet, cursief, onderstreept, kleur, lettertype, grootte). Ook een verloop of patroon in de letters, tekst langs een pad en tekst omzetten in curven.
- **Menu Objecten.** Vectorobjecten kiezen, uitlijnen, verdelen, even groot maken, schikken, groeperen en eigenschappen.
- **De pen kan meer met knooppunten.** Selecteren, verbinden, samenvoegen, onderbreken, van type veranderen en transformeren.
- **Het hele menu Selecties.** Kleurbereik, alles met dezelfde kleur, doezelen naar binnen of buiten, anti-alias, stippen en gaten verwijderen, selectieranden, zwevend, laden en opslaan op schijf, en **Selectie bewerken** (schilder de selectie zelf).
- **Alfakanalen voor selecties en maskers**, en **Lagen → Beeld** om snel lagen te tonen of te verbergen.
- **Kleurdiepte verminderen, kanalen splitsen en combineren** (RGB, HSL, CMYK), berekeningen en fotolijsten.
- **Linialen, hulplijnen, uitlijnen op raster en hulplijnen**, vergrootglas en schermvullend voorbeeld.
- **Paletten Histogram, Overzicht en Penseelvariantie**, en de werkbalken **Effecten** en **Foto**.
- **Snelmenu’s** op de afbeelding, het lege werkvlak, de pen en vectorobjecten.
- **Afdrukken met voorbeeld**, schermopname, PNG-optimalisatie, afbeelding met hyperlinks, batchverwerking en namen in batch wijzigen.
- **Eigen penselen, vormen, fotolijsten en verlopen** (met de verloopbewerker), in mappen die je zelf kiest.
- **Naar vorige versie**, voorkeuren voor bestandsindelingen en voorkeuren herstellen.
- **Textuur en Sculptuur kunnen alle patronen gebruiken**; **Rode ogen verwijderen** herkent ogen.
- **De handleiding is in alle negen talen bijgewerkt.**

## [0.10.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.10.0) (8 november 2026)

Alle gereedschappen zijn er.

- **Makeover voor portretten.** Vlekken verwijderen, tanden witter, oogwit helderder, zonnebruin en slanker maken.
- **Object verwijderen.** Trek een lijn om een object, schuif het bronkader naar passende achtergrond en klik op **Toepassen**. Kleur en helderheid sluiten vanzelf aan op de omgeving.
- **Markering en Paletmes.** **Markering** geeft doorschijnende stiftinkt waarbij overlappende streken donkerder worden; **Paletmes** geeft dikke, dekkende verf met fijne ribbels die meesmeert met de verf die er al ligt.
- **De Kleurwisselaar verandert alle gelijkende kleuren in de laag** met behoud van licht en schaduw, met de nieuwe optie **Randzachtheid**.
- **Sneller invoeren en verschuiven.** Elk invoerveld in de optiebalk heeft een schuifbalk: klik of sleep om snel grote stappen te maken. Pijltoetsen gaan steeds sneller als je ze vasthoudt, werken ook direct na het aanklikken van een laag en houden tekst- en vectorlagen bewerkbaar; een selectie verschuiven gaat nu net zo soepel als een laag.
- **Kleinere verbeteringen.** Spiegelen en omdraaien met een selectie gebeurt op dezelfde plek, en **Penseel Verwringen** loopt altijd vloeiend af naar de rand, ook bij hardheid 100. Het menu **Paletten** kan ook de gereedschapsbalk tonen of verbergen, **Help → Op updates controleren** opent de projectpagina en de handleiding is in alle negen talen bijgewerkt.

## [0.9.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.9.0) (8 november 2026)

Negen talen, een uitgebreide handleiding en meer gemak bij selecteren en klonen.

- **Negen talen.** Engels, Nederlands, Duits, Frans, Spaans, Italiaans, Russisch, Chinees en Arabisch (van rechts naar links). Kies de taal via **File → Preferences → General Program Preferences**; Engels blijft de standaard bij de eerste start.
- **Uitgebreide gebruikershandleiding in alle talen** (**Help**). Een hoofdstuk per gereedschap met elke optie, alle menu-opdrachten, en alle 142 effecten en aanpassingen met hun instellingen, met een klikbare inhoudsopgave.
- **Selectie verschuiven met de pijltoetsen.** 1 pixel per keer, met Shift 10 pixels, met Ctrl alleen het selectiekader.
- **Klonen toont de bron.** Bij de bron loopt een cirkel mee, zodat je ziet wat er gekloond wordt. Klonen gaf soms een foutmelding als je tijdens een streek een nieuwe bron koos; dat is opgelost.
- **Opslaan met lagen gebeurt standaard in .ora** (OpenRaster, een open standaard); .pspimage-bestanden openen blijft gewoon mogelijk.
- **Elk effect een eigen resultaat.** **Vervagen** en **Verzachten**, en **Gemiddelde** en **Gaussiaanse vervaging**, geven nu elk een eigen resultaat. Bij **Filmkorrel** werkt de keuze tussen willekeurige en gelijkmatige korrel.

## [0.8.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.8.0) (7 november 2026)

Een vernieuwde optiebalk die er bij elk gereedschap rustig en hetzelfde uitziet.

- **Even hoog bij elk gereedschap.** Labels, invoervelden en vinkjes staan op vaste lijnen, dus er verspringt niets meer als je van gereedschap wisselt.
- **Groot icoon vooraan** in plaats van de naam. De opties beginnen daardoor altijd op dezelfde plek; de naam zie je in de tooltip en in de statusbalk.
- **Voorinstellingen staat op één lijn met de andere opties**, en de knop is even hoog als de keuzelijsten.
- **Vinkjes in dezelfde kleine letter als de labels**, met een kleiner vakje; klikken op de tekst werkt nog steeds.
- **Smallere balk:** 47 in plaats van 52 pixels hoog.

## [0.7.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.7.0) (7 november 2026)

Vectorlagen: lijnen en vormen blijven bewerkbaar zolang je met de afbeelding bezig bent.

- **Op vector maken bij de pen en alle vormen** (standaard aan). Wat je tekent wordt een bewerkbaar object op een vectorlaag; staat er een gewone laag actief, dan komt er vanzelf een vectorlaag bij. Je kunt er ook zelf een maken via **Lagen → Nieuwe vectorlaag**.
- **Later aanpassen.** Kies de pen in de modus **Bewerken** en klik op een lijn of vorm om de knooppunten en handvatten te verslepen en kleur, breedte en lijnstijl aan te passen. Enter of ✓ zet het terug, Esc laat het ongewijzigd en Delete verwijdert het object.
- **Vectorlagen blijven vector** bij verplaatsen, spiegelen, roteren en formaat wijzigen.
- **Schilderen of een effect op een vectorlaag.** PixelPickle zet de laag dan eerst (na een vraag) om in een rasterlaag.
- **In .ora blijven de vectoren bewaard en bewerkbaar**; in .pspimage en de gewone formaten worden ze pixels.
- **De pen-modus voor krommen heet nu Punt tot punt (Bézier-krommen)**, zodat duidelijk is waar je krommen tekent.

## [0.6.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.6.1) (7 november 2026)

Een vernieuwde pen met vier modi, Bézier-krommen en een lijn die bewerkbaar blijft tot je hem toepast.

- **Vier modi.** **Lijnen en polylijnen** (klik of sleep voor rechte lijnen, Shift voor stappen van 45°), **Punt tot punt** (klik voor een hoekpunt, sleep voor een vloeiende Bézier-kromme, klik op het eerste punt om te sluiten), **Uit de vrije hand** (met **Tracking** voor een gladde lijn) en **Bewerken** (knooppunten en handvatten verslepen).
- **Blijft bewerkbaar tot Toepassen.** Je ziet de lijn zoals hij op de laag komt, maar kunt hem nog aanpassen. Toepassen met ✓, Enter, het snelmenu of door een ander gereedschap te kiezen; Esc gooit weg.
- **Achteraf een kromme maken.** Ctrl + slepen vanaf een knooppunt trekt handvatten tevoorschijn; via het snelmenu maak je een knooppunt vloeiend of weer een hoekpunt.
- **Opties.** Lijnstijl (effen, streepjes, puntjes en combinaties), breedte, anti-alias, verbinding (verstek, rond, schuin), verstek, **Segmenten verbinden** en **Knooppunten tonen**.
- **Rand en vulling uit je materialen.** De rand gebruikt het voorgrondmateriaal en gesloten paden worden gevuld met het achtergrondmateriaal, dus ook verlopen en patronen werken.

## [0.6.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.6.0) (7 november 2026)

Nieuwe gereedschappen voor perspectief, krasjes, verwringen en kunstmedia, en retoucheerpenselen die één keer per streek werken.

- **Perspectiefcorrectie** (bij **Rechtzetten**). Sleep de vier hoeken van het kader langs randen die recht horen te zijn, zoals een gebouw of een schuin gefotografeerd document, en trek het recht. Met hulplijnen en de keuze om bij te snijden.
- **Krasjes verwijderen** (bij **Klonen**). Trek een smal kader over een kras, haar of stofje; het wordt naadloos opgevuld vanuit de pixels ernaast. Met rechte of puntige uiteinden.
- **Penseel Verwringen.** Duwen, uitzetten, samentrekken, rechtsom en linksom draaien, ruis, en gladstrijken om alles weer terug te zetten.
- **Maasvormig verwringen.** Een raster over de afbeelding waarvan je de knooppunten versleept (met Shift een hele rij, met Ctrl een hele kolom); de afbeelding buigt vloeiend mee.
- **Kunstmedia, elk met een eigen streek.** **Olieverfpenseel** geeft dikke verf met haarsporen, die mengt met wat er al ligt en in de loop van een streek opraakt. **Krijt**, **Pastel** en **Kleurkrijt** zijn korrelig, zacht of wasachtig, met papierkorrel; **Kleurpotlood** geeft fijne lijnen met korrel en arcering.
- **Retoucheerpenselen werken één keer per streek.** Dat geldt voor penselen zoals **Verscherpen**, **Bosseleren**, **Verzachten**, **Lichter/donkerder**, **Tegenhouden**, **Doordrukken**, **Verzadiging** en **Kleurtoon**: heen en weer gaan blaast het effect niet meer op. Met de nieuwe optie **Doorlopend** bouw je het effect juist geleidelijk op.

## [0.5.5](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.5.5) (7 november 2026)

Kleine verbeteringen bij selecteren, in het kleurenpalet en in het menu Paletten.

- **Meeschuiven bij de rand precies waar het helpt.** Tijdens puntsgewijs selecteren (**Uit de vrije hand** met **Punt tot punt**, **Slimme rand** of **Rand zoeken**) schuift het beeld vanzelf mee als je bij de rand van het venster komt. Bij het penseel en andere gereedschappen blijft het beeld rustig staan.
- **Het kleurvlak en de grijsbalk in het kleurenpalet sluiten strak op elkaar aan**, ook als je de paletten groter of kleiner maakt.
- **Paletten → Opties voor gereedschap heeft een vinkje**, net als de andere paletten.

## [0.5.4](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.5.4) (6 november 2026)

Selecties uitbreiden of verkleinen werkt nu ook binnen de bestaande selectie.

- **Selecties uitbreiden of verkleinen met de optiebalk.** Met de modus **Toevoegen** of **Verwijderen** kun je nu ook binnen de bestaande selectie klikken om een nieuw stuk te tekenen; voorheen werd zo’n klik gezien als het verplaatsen van de geselecteerde pixels, waardoor er niets uit de selectie verdween. In de modus **Vervangen** verplaatst slepen binnen de selectie de pixels, zoals altijd; dit geldt voor alle selectiegereedschappen.

## [0.5.3](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.5.3) (6 november 2026)

Iedereen krijgt nu een ruime eigen set verlopen en patronen, direct in het programma en zonder dat er iets anders geïnstalleerd hoeft te zijn.

- **45 verlopen (was 14).** Duotonen, landschappen (ochtend, woestijn, nacht, zomerlucht), metalen (chroom, staal, messing, brons, rosé goud), neon, seizoenen en natuur (herfst, lente, ijs, lava, aurora) en verlopen naar transparant.
- **43 naadloos herhalende patronen (was 15).** Dierenprints (luipaard, zebra, tijger, giraf, slangenhuid), stoffen (spijkerstof, schotse ruit, ruitpatroon, linnen), papier en karton, steen (graniet, beton, terrazzo, mozaïek, craquelé, roest), hout, leer, gras en vrolijke patronen zoals bubbels, confetti, sterrenhemel en hartjes.

## [0.5.2](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.5.2) (6 november 2026)

Onderhoudsversie zonder wijzigingen in het programma zelf. De pakketten (Arch, Debian, Fedora), het menu-item en de README hebben een nieuwe omschrijving: “Fotobewerker voor Linux met een begrijpelijke en vertrouwde indeling van de gereedschappen.”

## [0.5.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.5.1) (6 november 2026)

Kleine verbetering bovenop 0.5.0.

- **Het effectvenster meldt een actieve selectie.** Met een selectie werkt een aanpassing of effect alleen binnen dat gebied en toont het voorbeeld ook alleen dat gebied; viel de selectie (bijna) buiten de inhoud van de laag, dan leek het voorbeeld leeg of vreemd. Het venster zegt nu wat er aan de hand is, met de sneltoets om niets te selecteren (Ctrl+D).

## [0.5.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.5.0) (6 november 2026)

Een strak en consistent uiterlijk, en één nieuwe functie: mengbereiken.

- **Eigen lijniconen voor alle gereedschappen, de standaardwerkbalk en de paletten Lagen en Materialen.** Eén stijl, één raster, getekend in de accentkleur van je thema; ze hangen niet meer af van emoji uit het lettertype en passen bij licht en donker.
- **Muisaanwijzers met hetzelfde icoon als op de gereedschapsbalk**, zwart met een witte rand zodat ze op elke afbeelding zichtbaar zijn.
- **Optiebalk netjes uitgelijnd.** Gereedschapsnaam, invoervelden, vinkjes (per twee onder elkaar) en knoppen staan op één lijn. Zonder geopende afbeelding toont de balk grijs de instellingen van het laatste gereedschap in plaats van een lege balk; bij de eerste start is dat **Pannen**.
- **Duidelijker icoon voor Nieuw**, een vel papier met omgevouwen hoek.
- **Mengbereiken in Laageigenschappen.** Bepaal per kanaal (grijs, rood, groen, blauw) op basis van de helderheid van deze laag en van de onderliggende lagen waar de laag zichtbaar is, met zachte overgangen. Werkt ook in groepen en bij **Omlaag samenvoegen**, en wordt bewaard in .ora en .pspimage.

## [0.4.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.4.0) (6 november 2026)

Bijsnijden, verlopen en patronen, automatisch opslaan en een beknopte handleiding.

- **Bijsnijden.** Een kader met grepen op hoeken en zijden en een zwevende balk met toepassen, kantelen en vaste verhoudingen (1×1, 4×3, 16×9, A4 en meer). Je kunt maten intypen en uitlijnen op laag of afbeelding; dubbelklik in het kader of druk Enter om bij te snijden.
- **Verloop en patroon in Materiaaleigenschappen.** De tabbladen **Verloop** (lineair, rechthoekig, zonnestraal, radiaal) en **Patroon** werken, met een eigen set verlopen en patronen (vanaf 0.5.3 flink uitgebreid). Te gebruiken met de vulemmer, penselen en vormen.
- **Automatisch opslaan** (**Bestand → Voorkeuren**). Bewaart gewijzigde afbeeldingen in een herstelmap en biedt na een onverwachte afsluiting aan ze terug te halen.
- **Help** met een beknopte gebruikershandleiding, een nieuw venster **Info** en een schuifbare en vergrootbare toetsenbordlayout.
- **Het laatst gebruikte gereedschap komt terug, ook na herstarten.** Zonder geopende afbeelding is geen gereedschap actief, en de pen scrolt niet meer mee bij de rand van het venster.
- **Compacter materialenpalet en veiliger afsluiten.** Het materialenpalet heeft icoontjes op de tabbladen. Bij een harde crash wordt de oorzaak vastgelegd in `~/.cache/PixelPickle/crash.log`.

## [0.3.2](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.3.2) (5 november 2026)

Een betrouwbare eerste start in het Engels en een nette lijst met recente bestanden.

- **PixelPickle start direct in het Engels**, de standaardtaal bij de eerste start, ook op systemen met PySide6 6.11 zoals Arch.
- **De lijst Recente bestanden toont netjes je laatst geopende bestanden.**

## [0.3.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.3.1) (5 november 2026)

Een eigen programma-icoon en een reeks verbeteringen in menu’s, gereedschapsbalk en effectvensters.

- **Eigen programma-icoon.** Een augurk van pixels in de titel- en taakbalk.
- **Algemene programmavoorkeuren (taal) werkt ook zonder geopende afbeelding.**
- **Menu’s en gereedschapsbalk tonen precies wat je kunt gebruiken.**
- **De gereedschapsbalk past zich aan de vensterhoogte aan.** Past hij niet, dan valt de pijlknop op in de accentkleur van je thema.
- **Zoom, Passend en schuiven in het Vóór/Na-voorbeeld van effectvensters.** Het venster opent op 100%, gecentreerd op de inhoud.
- **Automatisch scrollen bij de rand** tijdens selecteren (ook punt tot punt), slepen en bijsnijden.

## [0.3.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.3.0) (5 november 2026)

Engels is nu beschikbaar als taal en is de standaard bij de eerste start. Nederlands kies je via **File → Preferences → General Program Preferences**.

## [0.2.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v0.2.0) (5 november 2026)

Eerste versie onder de naam PixelPickle, vrije software onder GPL-3.0-or-later.

- **Elk gereedschap heeft zijn eigen muisaanwijzer.** Een draadkruis met het icoon van het gereedschap.
