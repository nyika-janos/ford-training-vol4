# Bemeneti fájlok

Az [eredeti munkafüzet](samples/v1.xlsx) két munkalapja a `Total Sales` és az `Eligible Sales`. Mindkettő oszlopai: `Year`, `Month`, `VehicleType`, `DealerCode`, `Base Discount`. A dealer kód szöveg; a negatív összeget is megőrizzük. A fájl több hónapot tartalmaz. Minden futás a kért hónapot választja.

| Feltöltendő fájl | Eltérés az eredetitől |
|---|---|
| [v1.xlsx](samples/v1.xlsx) | A kapott Excel bájtra azonos példánya. |
| [v2.xlsx](samples/v2.xlsx) | A Total lap végére hozzáadott egyetlen januári sor: `92539`, `CV`. Ennek a kulcsnak így két sora lesz. |
| [v3.xlsx](samples/v3.xlsx) | A tiszta v1-hez képest mindkét lapon egy új januári PC sor: `VOL4-DEMO-001`. Total +1 000,00 és Eligible +600,00. |

Minden változatot ugyanarra a beérkezési névre töltünk. A verzió a tartalom SHA-256 lenyomata; ugyanaz a fájl ugyanazt a verziót adja. Az első feltöltés:

```bash
gcloud storage cp 02-input/samples/v1.xlsx "gs://$BUCKET/input/2026_Sales_Data.xlsx"
gcloud storage ls "gs://$BUCKET/input/"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud storage cp 02-input/samples/v1.xlsx …` | Az eredeti mintát a saját bucketedbe másolja `input/2026_Sales_Data.xlsx` néven. Ez az importer állandó bemeneti útvonala; a következő demók eltérő fájlt töltenek ugyanerre a névre. |
| `gcloud storage ls "gs://$BUCKET/input/"` | Kilistázza a beérkezési helyet. Az import előtt a `2026_Sales_Data.xlsx` objektumot keresd. |

A második és harmadik fájlt csak a hozzá tartozó demó előtt töltsd fel. Az archívumhoz a kézi és az ütemezett futás is ugyanazt az útvonalat használja: `input/processed/<sha256>/2026_Sales_Data.xlsx`. A fájl oda kerülése az átvételt igazolja; a feldolgozás eredményét a Workflows állapota jelzi.
