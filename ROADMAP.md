# Roadmapa

Nápady na ďalší vývoj. Nič z toho zatiaľ nie je hotové a poradie nie je záväzné.

## Plánované

### Import bankových výpisov

Transakcie sa načítajú z CSV, napríklad z Tatra banky alebo Revolutu, namiesto ručného zapisovania.

- [ ] Nahratie súboru, výber účtu a náhľad pred uložením
- [ ] Rozpoznanie formátu banky
- [ ] Už zapísané transakcie sa neuložia druhýkrát, ani opakované platby a úroky potvrdené v aplikácii
- [ ] Prevody medzi vlastnými účtami sa spoja do jednej transakcie
- [ ] Návrh kategórie podľa predošlých transakcií

Pred začiatkom treba: zoznam bánk a vzorový export z každej, s vymyslenými údajmi.

### Upozornenia

- [ ] Blížiace sa splnenie časového testu pri nákupoch akcií
- [ ] Blížiaca sa STK a PZP
- [ ] Opakované platby a úroky, ktoré čakajú na potvrdenie

Pred začiatkom treba rozhodnúť, kam majú chodiť (v aplikácii, e-mail, telefón) a koľko dní vopred. Auto má dnes len náklady, termíny STK a PZP bude treba doplniť.

### Automatická záloha databázy

- [ ] Záloha v Dockeri raz denne, bez zastavenia aplikácie
- [ ] Uloženie mimo volume s databázou, aby prežila aj jeho zmazanie
- [ ] Mazanie starých záloh
- [ ] Vyskúšaný postup obnovenia v README

Pred začiatkom treba rozhodnúť, kam sa majú zálohy ukladať a koľko ich nechávať.

## Voliteľné

- [ ] **Rozpočty po kategóriách:** mesačný limit a upozornenie, keď sa k nemu blížiš
- [ ] **Dividendy a daňový prehľad z IBKR:** prijaté dividendy, zrazená daň a podklady k daňovému priznaniu
- [ ] **Alokácia portfólia:** graf podľa typu, meny a sektora
