# 4. A négy BigQuery-réteg és a beépített Dataform-repo

## 1. RAW külső táblák

Az [importer](../03-import/README.md) első kézi futása után a Parquet-fájlok léteznek. A következő DDL-eket egyszer futtasd, a repo gyökeréből. Mindkét táblához egyetlen GCS wildcard tartozik, az a forrás összes hónapját és verzióját lefedi.

```bash
for source in total eligible; do
  bq --location="$REGION" query --use_legacy_sql=false \
    "CREATE EXTERNAL TABLE IF NOT EXISTS \`$PROJECT_ID.vol4_raw_$TRAINING_USER.vol4_${source}_raw_$TRAINING_USER\`
     OPTIONS (format='PARQUET', uris=['gs://$BUCKET/raw/${source}_sales/*'])"
done
V1=$(sha256sum 02-input/samples/v1.xlsx | cut -d' ' -f1)
bq --location="$REGION" query --use_legacy_sql=false \
  "SELECT COUNT(*) AS row_count FROM \`$PROJECT_ID.vol4_raw_$TRAINING_USER.vol4_total_raw_$TRAINING_USER\`
   WHERE report_month=DATE '$MONTH-01' AND input_version='$V1'"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `for source in total eligible; do … done` | Kétszer futtatja a benne lévő BigQuery-parancsot. A `$source` értéke határozza meg a RAW tábla nevét és a hozzá tartozó GCS-útvonalat. |
| `bq … query … "CREATE EXTERNAL TABLE IF NOT EXISTS …"` | A RAW datasetben külső táblát definiál. Az `OPTIONS` a Parquet-formátumot és a GCS-objektumokat adja meg. A fájlok a bucketben maradnak. Az `IF NOT EXISTS` a már létező táblát érintetlenül hagyja. |
| `V1=$(sha256sum …)` | Az eredeti Excel SHA-256 lenyomatát tárolja. Erre szűrünk, mert a RAW-tábla később több fájlverziót is láthat. |
| `bq … query … "SELECT COUNT(*) AS row_count …"` | Megszámolja a választott hónaphoz és a v1 verzióhoz tartozó Total sorokat. A `DATE` összehasonlításhoz a hónap első napját használjuk. A januári eredmény `743`. |

Várt érték: **743**. Mindkét external table a Parquet sémáját használja.

## 2. Beépített repository és workspace

1. Google Cloud Console → **Dataform / Repositories → Create repository**. Projekt és régió az [env.sh](../01-setup/env.sh) szerinti. Repository ID: `vol4-dataform-janos` (saját névvel). Válaszd a saját `vol4-df-janos` futtatófiókot, és hagyd a repót beépített verziókövetésen.
2. A Workflows futtatófiókjának adj **Dataform Editor** szerepet kizárólag ezen a repón. A Google ehhez a Dataform API-t dokumentálja. A Cloud Shellben, az előkészítés változóival futtasd az alábbi blokkot. [Google Cloud útmutató](https://docs.cloud.google.com/dataform/docs/access-control#control_access_to_an_individual_repository)

   ```bash
   (
     set -euo pipefail
     REPO_URL="https://dataform.googleapis.com/v1/projects/$PROJECT_ID/locations/$REGION/repositories/$DF_REPO"
     ROLE="roles/dataform.editor"
     MEMBER="serviceAccount:$WF_SA"
     AUTH="Authorization: Bearer $(gcloud auth print-access-token)"

     curl -fsS -H "$AUTH" "$REPO_URL:getIamPolicy?options.requestedPolicyVersion=3" |
       jq --arg role "$ROLE" --arg member "$MEMBER" '
         def editor: .role == $role and .condition == null;
         .bindings |= ((. // []) |
           if any(.[]; editor) then
             map(if editor then .members |= (. + [$member] | unique) else . end)
           else . + [{role: $role, members: [$member]}] end)
         | {policy: .}' |
       curl -fsS -H "$AUTH" -H 'Content-Type: application/json' \
         --data-binary @- "$REPO_URL:setIamPolicy" |
       jq -er --arg role "$ROLE" --arg member "$MEMBER" '
         .bindings[] | select(.role == $role and .condition == null)
         | .members[] | select(. == $member)'
   )
   ```

   | Parancs | Mit csinál? |
   |---|---|
   | `REPO_URL`, `ROLE`, `MEMBER`, `AUTH` | A saját repót és a Workflows fiókját választja ki, az API-hívásokhoz az aktív gcloud-fiókot használja. Az `AUTH=…` értéket ad a shellváltozónak, a `"$AUTH"` ezt az értéket illeszti mindkét kérés fejlécébe. |
   | `getIamPolicy` és az első `jq` | Beolvassa a jelenlegi szabályzatot az esetleges feltételekkel együtt. A feltétel nélküli Editor szerep tagjai közé felveszi a fiókot, és megőrzi a többi kötést és az `etag` értéket. |
   | `setIamPolicy` és az utolsó `jq` | Visszaírja a szabályzatot, majd a szerver válaszából kiírja a hozzáadott fiókot. A tréner példájában a várt sor `serviceAccount:vol4-wf-janos@ford-training-430008.iam.gserviceaccount.com`. |

   Ha 403-at kapsz, a bejelentkezett felhasználódnak a repón `dataform.repositories.getIamPolicy` és `dataform.repositories.setIamPolicy` jogra van szüksége. A workspace-t a következő lépésben a repó megnyitása után hozod létre.

3. **Development workspaces → Create development workspace**. A név legyen pontosan `vol4-workspace-janos`, a saját változatodban a saját névvel. Üres workspace-ből indulj; a teljes inicializálást a lenti forrásfeltöltés adja. Ha a felület mintákat generált, csak ebben az új demó-workspace-ben távolítsd el a generált example SQLX-eket. A feltöltött workflow_settings.yaml tartalmazza a Dataform core verzióját; ne tegyél mellé package.json-t.
4. Cloud Shellben, a repo gyökeréből töltsd fel a forrásfájlokat. A segéd a meglévő workspace pontosan megnevezett fájljait írja, a beállításokba a saját projektedet, régiódat és usernevedet illeszti. Nem hoz létre erőforrást és nem készít commitot.

```bash
python3 04-dataform/upload_workspace.py
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `python3 04-dataform/upload_workspace.py` | A Cloud Shellben, az aktív `gcloud`-fiókoddal feltölti a helyi SQLX- és konfigurációs fájlokat a már létrehozott Dataform workspace-be. A projektet, régiót és felhasználónevet a shellváltozóidból veszi át. A feltöltött fájlokat a workspace fájllistájában ellenőrizheted. |

Alternatívaként kézzel is átmásolhatod a `definitions/`, `includes/` és a `workflow_settings.yaml` tartalmát a workspace-be. Ilyenkor a YAML-ban cseréld a projektet, régiót és felhasználónevet. A **Compiled graph** nézetben ellenőrizd a modellt. A Workflows mindig ezt a workspace-t fordítja az adott hónap/verzió paramétereivel; az alapértelmezett nullákból álló verzió kizárólag fordítási alapérték.

## 3. A lefordított Dataform-gráf

A januári v1-es Excel paramétereivel készült fordítás 10 csomópontot és 16 közvetlen függőséget tartalmaz. A dobozokban a fájl neve és feladata látszik. A folytonos nyíl a lekérdezett forrástól az olvasó lépéshez vezet. A szaggatott nyíl olyan ellenőrzést jelöl, amelynek sikerülnie kell a következő lépés indulásához. [A Dataform Core 3.0.30 teljes fordítói kimenete](compiled-graph-v1.json)

```mermaid
flowchart TD
  subgraph RAW["RAW · vol4_raw_janos"]
    total_raw["total_raw.sqlx<br/>Total Sales forrás"]
    eligible_raw["eligible_raw.sqlx<br/>Eligible Sales forrás"]
  end
  subgraph STAGE["STAGE · vol4_stage_janos"]
    total_stage["total_stage.sqlx<br/>Total sorok tisztítása"]
    eligible_stage["eligible_stage.sqlx<br/>Eligible sorok tisztítása"]
    assert_total_unique["assert_total_unique.sqlx<br/>Total kulcsok egyedisége"]
    assert_eligible_unique["assert_eligible_unique.sqlx<br/>Eligible kulcsok egyedisége"]
    assert_stage_valid["assert_stage_valid.sqlx<br/>Mezők és források ellenőrzése"]
  end
  subgraph INTER["INTER · vol4_inter_janos"]
    dealer_detail["dealer_detail.sqlx<br/>A két forrás párosítása"]
    assert_reconcile["assert_reconcile.sqlx<br/>Darabszámok és összegek egyeztetése"]
  end
  subgraph GOLD["GOLD · vol4_gold_janos"]
    monthly_summary["monthly_summary.sqlx<br/>A havi összesítés cseréje"]
  end
  assert_total_unique -.-> dealer_detail
  assert_eligible_unique -.-> dealer_detail
  assert_stage_valid -.-> dealer_detail
  total_stage --> dealer_detail
  eligible_stage --> dealer_detail
  eligible_raw --> eligible_stage
  total_raw --> total_stage
  eligible_stage --> assert_eligible_unique
  dealer_detail --> assert_reconcile
  total_stage --> assert_reconcile
  eligible_stage --> assert_reconcile
  total_stage --> assert_stage_valid
  eligible_stage --> assert_stage_valid
  total_stage --> assert_total_unique
  assert_reconcile -.-> monthly_summary
  dealer_detail --> monthly_summary
  classDef check fill:#fff4d6,stroke:#9b6917,color:#382908
  class assert_total_unique,assert_eligible_unique,assert_stage_valid,assert_reconcile check
```

### Melyik fájlt nyissam meg a demóban?

A konzol a lefordított BigQuery-neveket mutatja. Az alábbi nevek a `janos` felhasználóhoz tartoznak. Egy assertion akkor sikeres, ha a lekérdezése nulla hibás sort ad vissza.

| Gráfbeli név | Forrásfájl | Mit csinál? |
|---|---|---|
| `vol4_total_raw_janos` | [total_raw.sqlx](definitions/total_raw.sqlx) | A Total Sales Parquet-fájljaira mutató, korábban létrehozott külső táblát regisztrálja a gráfban. |
| `vol4_eligible_raw_janos` | [eligible_raw.sqlx](definitions/eligible_raw.sqlx) | Az Eligible Sales külső táblát teszi elérhetővé a többi lépés számára. A két RAW deklarációhoz nem tartozik végrehajtandó SQL. |
| `vol4_total_stage_janos` | [total_stage.sqlx](definitions/total_stage.sqlx) | A kiválasztott hónap és inputverzió Total sorait natív munkatáblába írja. Levágja a kódok szélső szóközeit, a járműtípust nagybetűsíti. |
| `vol4_eligible_stage_janos` | [eligible_stage.sqlx](definitions/eligible_stage.sqlx) | Ugyanezt a szűrést és kódtisztítást végzi az Eligible forráson, külön natív munkatáblába. |
| `vol4_assert_total_unique_dealer_vehicle_month_janos` | [assert_total_unique.sqlx](definitions/assert_total_unique.sqlx) | Kiadja az ismétlődő hónap–verzió–kereskedő–járműtípus kulcsokat a Total táblából, a hozzájuk tartozó darabszámmal. |
| `vol4_assert_eligible_unique_dealer_vehicle_month_janos` | [assert_eligible_unique.sqlx](definitions/assert_eligible_unique.sqlx) | Ugyanezen a kulcson keres ismétlődést az Eligible táblában. |
| `vol4_assert_stage_valid_janos` | [assert_stage_valid.sqlx](definitions/assert_stage_valid.sqlx) | Mindkét forrásban ellenőrzi a kereskedőkódot, a PC/CV járműtípust és a kedvezményérték meglétét. Az adott hónaphoz és verzióhoz mindkét forrásból kell legalább egy sor. |
| `vol4_dealer_detail_janos` | [dealer_detail.sqlx](definitions/dealer_detail.sqlx) | A három STAGE-ellenőrzés után FULL OUTER JOIN-nal párosítja a két munkatáblát a közös kulcson. Megtartja a két kedvezményértéket és jelzi a találatot (`Both`, `Total only`, `Eligible only`). |
| `vol4_assert_reconcile_janos` | [assert_reconcile.sqlx](definitions/assert_reconcile.sqlx) | Az INTER eredményét mindkét STAGE forráshoz visszaméri. Forrásonként egyeznie kell a sorok számának és a kedvezmények összegének. |
| `vol4_monthly_summary_janos` | [monthly_summary.sqlx](definitions/monthly_summary.sqlx) | Járműtípusonként összegzi a két kedvezményt, számolja a kereskedőket és a pár nélküli kulcsokat. Üres eredménynél leáll. Sikeres egyeztetés után egy tranzakcióban törli és újratölti a kiválasztott hónapot. |

A v2-es próbán az `assert_total_unique.sqlx` ad vissza egy hibás sort: a `92539` kereskedő `CV` kulcsa kétszer szerepel. A gráfban innen szaggatott nyíl vezet a `dealer_detail.sqlx` lépéshez. Emiatt az INTER újraépítése és a GOLD havi cseréje is kimarad. [A hibás sor megtekintése a demóban](../07-demo/README.md)

### A fordítást és a feltöltést segítő fájlok

| Fájl | Feladat |
|---|---|
| [workflow_settings.yaml](workflow_settings.yaml) | A projektet, a régiót, az alapértelmezett dataseteket, a Dataform Core verzióját és a futási változók alapértékeit adja meg. |
| [includes/vol.js](includes/vol.js) | Fordításkor ellenőrzi a felhasználónevet, a hónapot és a fájlverzió formátumát. Előállítja a közös névmintát és az SQL-be illesztett szűrőértékeket. |
| [upload_workspace.py](upload_workspace.py) | A helyi forrásokat felmásolja a beépített Dataform workspace-be, a beállításokat a saját projektedhez igazítva. |

A RAW minden verziót lát, ezért az összes verzió összeadása dupla számlálást okozna. A STAGE és az INTER felhasználónként az aktuális futás munkatáblái. A Workflows felhasználónként egyszerre egy futást enged. A GOLD hónapokra gyűjt és a frissítés az adott hónapot cseréli. Sikertelen validációnál a korábbi Gold és a már publikált riportok elérhetők maradnak.

## 4. Első végrehajtás

A teljes futást a [Workflows](../06-workflows/README.md) fogja indítani. Ha már előtte külön Dataform-próbát szeretnél: állítsd a workspace `workflow_settings.yaml` fájljában a `report_month` és az `input_version` értékét a tényleges hónapra és a `V1` 64 karakteres értékére. A workspace-ben **Start execution → All actions**, majd figyeld a futási naplót. Egyszerre egy futást indíts. Siker után a Gold 2 sort tartalmaz erre a hónapra. A Workflows saját futási értékei felülírják a workspace alapértékeit. [Dataform assertions](https://docs.cloud.google.com/dataform/docs/test-data) · [BigQuery tranzakciók](https://docs.cloud.google.com/bigquery/docs/transactions)

### Ha a konzol RAW Data Editor szerepet javasol

A kézi futtatáshoz válaszd a saját Dataform-fiókodat (a példában `vol4-df-janos`). A fenti két `CREATE EXTERNAL TABLE` parancsot az oktató vagy a résztvevő futtatja egyszer a saját fiókjával. A Dataform ezután a két RAW táblát csak olvassa. Az [előkészítés](../01-setup/README.md) ennek megfelelően osztja ki a szerepeket.

| Hatókör | A Dataform-fiók szerepe | Mire használja? |
|---|---|---|
| RAW dataset | `roles/bigquery.dataViewer` | A két külső tábla olvasására a STAGE építésekor. |
| A Parquet-fájlokat tároló bucket | `roles/storage.objectViewer` | A wildcardhoz tartozó objektumok listázására és olvasására. |
| STAGE, INTER és GOLD dataset | `roles/bigquery.dataEditor` | A munkatáblák és az assertion-nézetek létrehozására, valamint a havi összesítő frissítésére. |
| Projekt | `roles/bigquery.jobUser` | A BigQuery-jobok indítására. |

Ha a fiók kiválasztásakor a konzol `roles/bigquery.dataEditor` szerepet javasol a RAW-ra, hagyd meg a Viewer szerepet. Ha a **Start execution** aktív, indítsd a próbát a v1 tényleges lenyomatával. A januári v1 várt eredménye 743 Total és 742 Eligible STAGE-sor, 743 INTER-sor és 2 GOLD-sor (PC és CV). Ha a futás jogosultsági hibával leáll, a futás részleteinél nyisd meg az első hibás lépést. A hibaüzenetben a hiányzó jogosultság és az érintett tábla vagy GCS-objektum mutatja meg, melyik hozzáférést kell ellenőrizni. [Dataform IAM](https://docs.cloud.google.com/dataform/docs/access-control) · [Külső táblák lekérdezése](https://docs.cloud.google.com/bigquery/docs/query-cloud-storage-data)
