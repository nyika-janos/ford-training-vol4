# 6. A havi Workflows vezérlés

**Mit kell tudni az első demóhoz?** A [monthly.yaml](monthly.yaml) egyetlen belépési pontja a `main`. A Workflows UI-ban egy futás egy **execution**, a YAML egy névvel ellátott művelete egy **step**. Egy hónappal indulsz. A workflow megvárja az egyes komponensek tényleges befejezését.

Első olvasáshoz kövesd végig a januári példát a [YAML értelmező útmutatójában](yaml-utmutato.md).

| YAML-lépés | Mit mutass meg? |
|---|---|
| `setup`, `parameters`, `acquire_lock` | Az indítási JSON és az aktív futás azonosítója. A userhez egyszerre egy teljes futás tartozhat, mert a STAGE és az INTER munkatáblák. |
| `execute_import`, `receipt` | A Cloud Run connector megvárja a job végét; a GCS-ben lévő `runs/<execution-id>/import.json` adja vissza a verziót és a sorszámokat. |
| `compile`, `invoke` | Az aktuális Dataform workspace fordítása a hónappal és verzióval, majd a fordítási eredmény végrehajtása a Dataform futtatófiókkal. |
| `check_dataform`, `decide`, `wait` | A Workflows 10 másodpercenként megnézi az invocation állapotát. A sikeres API-indítás után a SQL még futhat. |
| `failure_actions`, `message` | Hibánál a futás műveleteit olvassa ki. A demó duplikációjánál angol hibaüzenetet ad a hónappal, verzióval, assertion-névvel és a technikai okkal. |
| `execute_export`, `finished` | Csak sikeres Dataform után indul el. Az eredményben mindkét riportot tartalmazó GCS-prefix látható. |

## 1. Telepítés

Az előző részekből legyen kész a két job, a két RAW-tábla és a Dataform workspace. A `vol4-wf-<név>` futtatófiók a jobokon a Jobs Executor With Overrides szerepet kapta. A connector a régióhoz tartozó Cloud Run-műveletet is lekérdezi. Ehhez adj egy kis projektszintű szerepet:

```bash
OP_ROLE="vol4_run_poll_$TRAINING_USER"
gcloud iam roles create "$OP_ROLE" --project="$PROJECT_ID" \
  --title="Vol4 Run operation read $TRAINING_USER" \
  --permissions=run.operations.get --stage=GA
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$WF_SA" --role="projects/$PROJECT_ID/roles/$OP_ROLE" --condition=None

gcloud workflows deploy "$WORKFLOW" --location="$REGION" --source=06-workflows/monthly.yaml \
  --service-account="$WF_SA" --set-env-vars="TRAINING_USER=$TRAINING_USER,REGION=$REGION,BUCKET=$BUCKET"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `OP_ROLE="vol4_run_poll_$TRAINING_USER"` | Eltárolja a saját egyedi IAM-szerepköröd azonosítóját. A `poll` arra utal, hogy a workflow futás közben lekérdezi a job állapotát. |
| `gcloud iam roles create "$OP_ROLE" …` | Egyszer létrehozza a projektben a `run.operations.get` engedélyt tartalmazó szerepet; a `--stage=GA` a szerep kiadási állapota. Ha a saját, korábban létrehozott szereped még létezik, ezt a létrehozást kihagyhatod. |
| `gcloud projects add-iam-policy-binding …` | A Workflows fiókjának adja az előző sorban létrehozott szerepet. A jobon kapott indítási jog mellé így megkapja a futó Cloud Run-művelet állapotának lekérdezését is. |
| `gcloud workflows deploy "$WORKFLOW" …` | A `--source` alatti YAML-ból telepíti vagy frissíti a workflow-t. A `--service-account` adja meg a hívásokat végző fiókot, a `--set-env-vars` a környezet állandó értékeit. A konkrét riporthónapot majd az Execute indításkor adod meg. |

A kézi indításhoz a felhasználónak **Workflows Invoker**, a futások megtekintéséhez Workflows olvasási jogosultság kell. A Dataform assertion kiolvasásához a megfelelő BigQuery datasetekhez is kell olvasás.

## 2. Első végrehajtás és megfigyelés

A `report_month` azt adja meg, melyik hónap sorait dolgozza fel az importer. Ha csak ezt adod meg, a job az `input/2026_Sales_Data.xlsx` fájlt keresi. A 3. fejezet sikeres kézi próbája ezt a fájlt archiválta, majd törölte a beérkezési helyről.

**Először töltsd fel újra a v1-et.** Cloud Shellben, a repo gyökeréből futtasd:

```bash
gcloud storage cp 02-input/samples/v1.xlsx "gs://$BUCKET/input/2026_Sales_Data.xlsx"
```

| Parancs | Mit csinál a demóban? |
|---|---|
| `gcloud storage cp …` | Az eredeti v1-es munkafüzetet a saját bucketedbe másolja, pontosan az importer által várt néven. |

**A feltöltés után** nyisd meg a **Workflows → saját workflow → Execute** oldalt. Ezzel az inputtal indítsd a futást:

```json
{"report_month":"2026-01"}
```

Ha később egy már archivált fájllal ismételnéd meg a futást, add meg az `input_version` mezőben az Excel teljes SHA-256 lenyomatát is. Ilyenkor az importer az `input/processed/<input_version>/2026_Sales_Data.xlsx` objektumot olvassa. [A négy demófutás](../07-demo/README.md)

Kattints az executionre. A **Steps** nézetben kövesd az aktuális lépést. A Dataform → repo → **Workflow execution logs** nézetben a modellszintű futást, a Cloud Run → Jobs → Executions alatt a Python-kimenetet látod. A Workflows és a Cloud Run végrehajtási azonosítója eltér; az átvételi JSON útvonalában a Workflows execution ID van. Az első sikeres futás eredményéből másold ki az `input_version` és a `report_prefix` értéket.

## 3. Ha megállt egy futás

- **FAILED a v2 assertionnél:** ez a várt demó. A workflow feloldja a zárolást és hibaállapotban végződik. Vizsgáld meg a hibás kulcsot a következő útmutató BQ-lekérdezésével, mielőtt az új futás lecserélné a Stage munkatáblát.
- **403:** a hiba lépésénél nézd meg a hívó fiókot. Jobindítás és Dataform API: `WF_SA`. SQL és Parquet-olvasás: `DF_SA`. Input letöltése/archiválása: `IMPORT_SA`. Riportlekérdezés: `EXPORT_SA`. Az azonosító átadását az `iam.serviceAccounts.actAs` jog biztosítja.
- **A lock foglalt:** a `gcloud storage cat "gs://$BUCKET/runs/active.lock"` kiírja a tulajdonos execution ID-ját. Aktív futást várj meg. Megszakítás, időtúllépés vagy szolgáltatáshiba esetén a lock megmaradhat. Nézd meg a Workflows, Dataform és Cloud Run állapotát is. Ha egyik komponens sem fut már, és a lock továbbra is az adott executioné, az alábbi módon oldható fel:

```bash
LOCK_URI="gs://$BUCKET/runs/active.lock"
GEN=$(gcloud storage objects describe "$LOCK_URI" --format='value(generation)')
gcloud storage cat "$LOCK_URI#$GEN"
# Csak a fenti azonosító és a leállt komponensek ellenőrzése után:
gcloud storage rm "$LOCK_URI" --if-generation-match="$GEN"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `LOCK_URI="gs://$BUCKET/runs/active.lock"` | Eltárolja a saját workflow-d zárolófájljának címét. Ez a blokk csak megszakadt futás utáni helyreállításhoz kell. |
| `GEN=$(gcloud storage objects describe …)` | Az objektum metaadataiból kiolvassa az aktuális GCS-generációt. Ezzel azonosítod a zár pontos példányát. |
| `gcloud storage cat "$LOCK_URI#$GEN"` | Kiírja ennek a konkrét generációnak a tartalmát, vagyis a zárat birtokló execution ID-t. Ezzel keresd meg a futást a konzolon. |
| `gcloud storage rm "$LOCK_URI" --if-generation-match="$GEN"` | Az ellenőrzött generációt törli, ha az még mindig aktuális. Csak akkor futtasd, amikor a hozzá tartozó Workflows-, Dataform- és Cloud Run-futás már befejeződött. A feltétel megvédi az időközben létrejött új zárat. |

Ha az import már elfogyasztotta a beérkező fájlt, használd az archivált verziót. A külön komponensek kézi indítása nem veszi fel a workflow-zárat, ezért ezeket a teljes demófutások között használd.

## 4. Opcionális havi ütemezés

A négy demóhoz kézi indítás elég. Ha meg akarod mutatni a havi ütemezést is, előtte ellenőrizd a számlázási fiók Scheduler-keretét (a szüneteltetett job is számít). A példában a hónap első napján 08:00-kor indul, budapesti idő szerint. Üres argumentumnál a workflow az előző lezárt UTC-naptári hónapot számítja ki. Előzetesen töltsd fel az adott hónap adatait tartalmazó munkafüzetet. Kézi indítás explicit hónappal ezt felülírja.

```bash
gcloud services enable cloudscheduler.googleapis.com
SCHED="vol4-schedule-$TRAINING_USER"
SCHED_SA="$SCHED@$PROJECT_ID.iam.gserviceaccount.com"
gcloud iam service-accounts create "$SCHED"
gcloud iam service-accounts add-iam-policy-binding "$SCHED_SA" \
  --member="user:$(gcloud config get-value account)" --role=roles/iam.serviceAccountUser
gcloud projects add-iam-policy-binding "$PROJECT_ID" --condition=None \
  --member="serviceAccount:$SCHED_SA" --role=roles/workflows.invoker
gcloud scheduler jobs create http "$SCHED" --location="$REGION" \
  --schedule="0 8 1 * *" --time-zone="Europe/Budapest" --http-method=POST \
  --uri="https://workflowexecutions.googleapis.com/v1/projects/$PROJECT_ID/locations/$REGION/workflows/$WORKFLOW/executions" \
  --oauth-service-account-email="$SCHED_SA" --headers="Content-Type=application/json" \
  --message-body='{"argument":"{}"}'
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud services enable cloudscheduler.googleapis.com` | Engedélyezi a Scheduler API-t a projektben. A négy kézi demófutáshoz ezt az opcionális blokkot kihagyhatod. |
| `SCHED=… és SCHED_SA=…` | Összeállítja a Scheduler job nevét és a hozzá tartozó futtatófiók teljes címét. |
| `gcloud iam service-accounts create "$SCHED"` | Létrehozza az időzített híváshoz használt service accountot. |
| `gcloud iam service-accounts add-iam-policy-binding "$SCHED_SA" …` | A bejelentkezett felhasználódnak `iam.serviceAccountUser` jogot ad ezen a fiókon. Így hozzárendelheted a Scheduler jobhoz. |
| `gcloud projects add-iam-policy-binding "$PROJECT_ID" …` | A Scheduler fiókja `workflows.invoker` jogot kap **a projekten**, ezért workflow executiont indíthat. |
| `gcloud scheduler jobs create http "$SCHED" …` | Havi időzítést hoz létre. A `0 8 1 * *` és az `Europe/Budapest` együtt minden hónap első napjának 08:00 óráját jelenti. A cél a saját workflow-d executions API-ja; a Scheduler OAuth-hitelesített HTTP POST-ot küld. Az üres argumentum miatt a workflow az előző lezárt hónapot választja. |

A Scheduler-fiók a közös projektben workflow-kat indíthat; ezt a jogot csak akkor add meg, ha az ütemezést is bemutatod. A Scheduler API válasza a workflow indítását igazolja. A riport elkészültét a Workflows execution végállapota igazolja. Ha kizárólag bemutató célból hoztad létre, a Scheduler konzolban a saját időzítésedet a végén töröld. [Cloud Scheduler díjazása](https://cloud.google.com/scheduler/pricing) · [Cloud Run Job connector](https://docs.cloud.google.com/workflows/docs/reference/googleapis/run/v2/projects.locations.jobs/run)
