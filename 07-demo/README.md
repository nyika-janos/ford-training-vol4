# 7. A négy havi futás

**Kezdőállapot:** a [telepítési sorrend](../README.md) minden komponense kész, a saját változóid be vannak töltve. Az alábbi parancsokat a repo gyökeréből futtasd, mindig várd meg az előző végállapotát. A példák januárra szólnak. Nem kell GCP-erőforrást újra létrehozni a futások között.

```bash
V1=$(sha256sum 02-input/samples/v1.xlsx | cut -d' ' -f1)
V2=$(sha256sum 02-input/samples/v2.xlsx | cut -d' ' -f1)
V3=$(sha256sum 02-input/samples/v3.xlsx | cut -d' ' -f1)
GOLD="$PROJECT_ID.vol4_gold_$TRAINING_USER.vol4_monthly_summary_$TRAINING_USER"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `V1=…, V2=…, V3=…` | A három `sha256sum` parancs külön lenyomatot számít a három helyi munkafüzethez. A `cut` választja ki a lenyomatot a fájlnév elől. Ezekkel a változókkal ugyanazokat az archívum- és riportútvonalakat találod meg, amelyeket az importer és az exporter használt. |
| `GOLD=…` | A havi összesítő teljes BigQuery-táblanevét rakja össze a projektből és a saját nevedből. A következő SQL-lekérdezések ide mutatnak. |

## 1. Eredeti januári riport

```bash
gcloud storage cp 02-input/samples/v1.xlsx "gs://$BUCKET/input/2026_Sales_Data.xlsx"
gcloud workflows run "$WORKFLOW" --location="$REGION" --data='{"report_month":"2026-01"}'
gcloud storage ls "gs://$BUCKET/reports/$MONTH/$V1/"
bq --location="$REGION" query --use_legacy_sql=false \
  "SELECT * FROM \`$GOLD\` WHERE report_month=DATE '$MONTH-01' ORDER BY vehicle_type"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud storage cp …/v1.xlsx …` | Az eredeti Excelt az importer által figyelt beérkezési névre másolja. A másolás és a workflow indítása két külön lépés. |
| `gcloud workflows run … --data=…` | Elindítja a teljes workflow-t `2026-01` hónapra, és megvárja a végállapotát. Mivel csak hónapot adtál át, az importer a beérkezési helyen lévő fájlt olvassa. |
| `gcloud storage ls …/$V1/` | Megmutatja a v1 verzióhoz publikált Excel- és HTML-riportot. |
| `bq … query … "SELECT * FROM …"` | Lekéri a januári Gold sorokat, járműtípus szerint rendezve. A `CV` és `PC` összegeket vesd össze az alábbi táblázattal; ezek lesznek a javított futás összehasonlítási alapjai. |

Várt: 743 Total + 742 Eligible → 743 kereskedő–járműtípus kombináció → 2 Gold sor. Az Excel **Summary** és a HTML ugyanazokat az összegeket mutatja. A **Dealer detail** lapon 742 `Both` és 1 `Total only` van.

| Vehicle Type | Total Base Discount | Eligible Base Discount |
|---|---:|---:|
| CV | 4,452,311.26 | 2,957,797.31 |
| PC | 5,709,835.69 | 4,128,454.83 |

## 2. Szándékosan hibás januári input

```bash
gcloud storage cp 02-input/samples/v2.xlsx "gs://$BUCKET/input/2026_Sales_Data.xlsx"
gcloud workflows run "$WORKFLOW" --location="$REGION" --data='{"report_month":"2026-01"}'
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud storage cp …/v2.xlsx …` | Ugyanarra a beérkezési névre feltölti a szándékosan hibás munkafüzetet. Az első fájl archivált példánya a saját verziója alatt megmarad. |
| `gcloud workflows run … --data=…` | Ismét januárt dolgozza fel, most a v2-ből. A `FAILED` itt a várt eredmény. Jegyezd meg az assertion nevét, és az alábbi ellenőrzésekkel folytasd, mielőtt másik futást indítanál. |

**Itt a FAILED a helyes eredmény.** Nyisd meg az executiont és a `message` lépés hibaüzenetét, majd a Dataform-repó futási naplójában a piros egyediségi assertiont. A hiba vizsgálata még a következő futás előtt:

```bash
bq --location="$REGION" query --use_legacy_sql=false \
  "SELECT report_month,dealer_code,vehicle_type,row_count,input_version
   FROM \`$PROJECT_ID.vol4_stage_$TRAINING_USER.vol4_assert_total_unique_dealer_vehicle_month_$TRAINING_USER\`"
bq --location="$REGION" query --use_legacy_sql=false \
  "SELECT DISTINCT input_version FROM \`$GOLD\` WHERE report_month=DATE '$MONTH-01'"
gcloud storage ls "gs://$BUCKET/input/processed/$V2/"
gcloud storage ls "gs://$BUCKET/reports/$MONTH/"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `bq … SELECT … FROM …assert_total_unique_dealer_vehicle_month…` | Az assertion-nézetből kiolvassa a hibás kulcsot, az előfordulások számát és a feldolgozott verziót. A `row_count = 2` mutatja, hogy melyik kereskedő–járműtípus pár szerepel kétszer. |
| `bq … SELECT DISTINCT input_version FROM …` | A januári Gold sorokból minden verziót csak egyszer ír ki. Itt továbbra is `$V1` értékét kell kapnod: a hibás futás nem cserélte le az összesítést. |
| `gcloud storage ls …/input/processed/$V2/` | Megmutatja, hogy az importer sikeresen átvette és archiválta a hibás Excelt is. |
| `gcloud storage ls …/reports/$MONTH/` | Felsorolja a havi riportverziókat. A v1 látható, a hibás v2-höz nem készül riportkönyvtár. |

Egy hibás kulcs: `2026-01-01 / 92539 / CV`, `row_count = 2`. A v2 Excel archiválva van. A januári Gold még v1-es; a reports alatt a v2 verzióhoz nincs riport. Az assertion-nézet az aktuális Stage adatait mutatja, az eredeti hibás bemenet az archívumban később is megvan.

## 3. Javított és bővített havi riport

```bash
gcloud storage cp 02-input/samples/v3.xlsx "gs://$BUCKET/input/2026_Sales_Data.xlsx"
gcloud workflows run "$WORKFLOW" --location="$REGION" --data='{"report_month":"2026-01"}'
gcloud storage ls "gs://$BUCKET/reports/$MONTH/$V3/"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud storage cp …/v3.xlsx …` | A tiszta alapfájl két új sorral bővített változatát tölti fel a beérkezési helyre. |
| `gcloud workflows run … --data=…` | Újraszámolja januárt a v3-ból. A sikeres egyeztetés után a Gold januári sorait egy tranzakcióban cseréli le, majd elindítja az exportot. |
| `gcloud storage ls …/$V3/` | A bővített inputhoz tartozó külön útvonalat listázza. Innen nyisd meg a v3 HTML-t a v1 mellé az összegek összehasonlításához. |

A két munkalapon megjelent a `VOL4-DEMO-001` kód. Várt: **744 / 743 → 744 → 2** sor. PC Total: **5,710,835.69**; PC Eligible: **4,129,054.83**. Mindkét CV összeg az első futáséval egyezik. Nyisd meg egymás mellett a v1 és a v3 HTML-t a két külön GCS-útvonalról. Az Excel részletezőjén az új PC sor visszakereshető.

## 4. Újrafuttatás ugyanazzal a verzióval

Ezúttal hagyd üresen a beérkezési helyet. A teljes folyamat az archív v3-ból indul:

```bash
gcloud workflows run "$WORKFLOW" --location="$REGION" \
  --data="{\"report_month\":\"$MONTH\",\"input_version\":\"$V3\"}"
bq --location="$REGION" query --use_legacy_sql=false \
  "SELECT vehicle_type, total_base_discount, eligible_base_discount, input_version
   FROM \`$GOLD\` WHERE report_month=DATE '$MONTH-01' ORDER BY vehicle_type"
gcloud storage ls "gs://$BUCKET/reports/$MONTH/$V3/"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud workflows run … --data=…` | Itt már a hónapot **és a teljes `$V3` lenyomatot** átadod. A workflow az archivált munkafüzetből ismétli meg a futást; a beérkezési hely üres maradhat. |
| `bq … SELECT vehicle_type, …, input_version …` | Járműtípusonként megmutatja a két összeget és a forrásverziót. A harmadik futás két sorát és összegeit keresd, mindkettőn `$V3` verzióval. |
| `gcloud storage ls …/$V3/` | Ellenőrzi, hogy az ismétlés után is ugyanazon a verziózott útvonalon található az Excel és a HTML. |

Várt: két januári Gold sor a v3 összegeivel és ugyanaz a két riportútvonal. A havi csere nem duplázott. A riportfájlok újragenerálódhatnak, az üzleti értékeknek kell egyezniük.

## A bemutató után

Az opcionális időzítést ellenőrizd először. Ha a környezetre többé nincs szükség, a konzolban a saját `vol4` és saját usernevet tartalmazó objektumokat válaszd ki. A bucket a verziózott oktatási adatokat és a riportokat is tárolja; törlése előtt töltsd le, amit meg szeretnél őrizni. A Docker image-ek tárolása és a Scheduler időzítés a futások után is számíthat a keretbe. A projekt megosztott API-jait és más résztvevők erőforrásait tartsd meg.
