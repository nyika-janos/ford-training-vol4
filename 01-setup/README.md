# 1. Kézi projektbeállítás

**Cél:** saját névvel létrehozni egy kisméretű környezetet az oktatói projektben. A példák Cloud Shellben, Bash alatt, a repo gyökeréből futnak. A projekt IAM- és API-beállításait olyan oktató vagy admin végezze, aki kezeli a közös projektet. A résztvevők nézőként az oktatói futást is végigkövethetik.

## 1. Projekt, régió és név

```bash
export PROJECT_ID="ford-training-430008"   # ellenőrizd a saját projektazonosítót
export TRAINING_USER="janos"              # más résztvevő itt adja meg a saját nevét
export REGION="europe-west4"
gcloud config set project "$PROJECT_ID"
source 01-setup/env.sh
echo "$PROJECT_ID  $REGION  $BUCKET  $DF_REPO"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `export PROJECT_ID=…` | A projekt szöveges azonosítóját állítja be. Az `export` miatt a később indított programok is megkapják a változót. |
| `export TRAINING_USER=…` | A saját erőforrásaid névutótagját adja meg. A `janos` az oktatói példa; önálló gyakorláskor itt válassz saját azonosítót. |
| `export REGION=…` | Kiválasztja a tréning régióját. A későbbi parancsok a `--region` vagy `--location` kapcsolóval adják tovább. |
| `gcloud config set project "$PROJECT_ID"` | Az aktív `gcloud`-konfigurációban is beállítja a projektet. Ez határozza meg a célprojektet, ha egy parancsban elhagyod a `--project` kapcsolót. |
| `source 01-setup/env.sh` | Az aktuális Bashben futtatja a beállítófájlt. Ellenőrzi a nevedet és a projektet, összeállítja a bucket, a jobok, a futtatófiókok és a többi erőforrás nevét, a `MONTH` értékét pedig `2026-01`-re állítja. |
| `echo "$PROJECT_ID  $REGION  $BUCKET  $DF_REPO"` | Kiírja a célértékeket. Itt ellenőrizd a projektet és a saját névutótagodat, mielőtt bármit létrehoznál. |

Új terminálban ismét állítsd be a három változót és source-old a fájlt. Egy userhez egy önálló munkamenetet használj. A felhasználói név 1–16 karakter, kisbetűvel kezdődik, további kisbetűket és számokat tartalmazhat. Minden névben szerepel a `vol4` és a felhasználói azonosító. A bucket globálisan egyedi; névütközéskor adj meg egy másik `BUCKET` értéket a source előtt. A BigQuery datasetek, a GCS, a jobok és a Dataform azonos régióba kerüljenek.

## 2. Költség és adatrégió

A cél kevés futás, egy kisméretű Standard bucket és egy közös bemutató. Ellenőrizd a Billing → Reports alatt a közös billing account aktuális használatát, a szervezeti régiószabályt és azt, hogy az átadott oktatási fájlok ebbe a régióba tehetők. A választott `europe-west4` régióban a GCS Standard tárolás díjköteles. [Cloud Storage díjazás](https://cloud.google.com/storage/pricing) A Cloud Run Jobs, BigQuery, Workflows, Artifact Registry és Scheduler külön keretet használ; a budget alert értesítés, nem költési korlát. Az image-eket Cloud Shell Dockerrel építjük, így nincs külön Cloud Build futás. A GCP-n nulla díjat ez a leírás nem tud garantálni. [Ingyenes keretek](https://cloud.google.com/free/docs/free-cloud-features) · [Cloud Run](https://cloud.google.com/run/pricing) · [Workflows](https://cloud.google.com/workflows/pricing)

## 3. API-k, bucket, datasetek és az Artifact Registry-repó

```bash
gcloud services enable run.googleapis.com artifactregistry.googleapis.com \
  dataform.googleapis.com bigquery.googleapis.com storage.googleapis.com \
  workflows.googleapis.com workflowexecutions.googleapis.com iam.googleapis.com \
  iamcredentials.googleapis.com logging.googleapis.com

gcloud storage buckets create "gs://$BUCKET" --location="$REGION" \
  --uniform-bucket-level-access --public-access-prevention --soft-delete-duration=0

for layer in raw stage inter gold; do
  bq --location="$REGION" mk --dataset "$PROJECT_ID:vol4_${layer}_$TRAINING_USER"
done

gcloud artifacts repositories create "$AR" --repository-format=docker --location="$REGION"
gcloud auth configure-docker "$REGION-docker.pkg.dev" --quiet
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud services enable …` | Projektszinten engedélyezi a felsorolt API-kat. A `run` és `artifactregistry` a jobokhoz és az image-ekhez, a `dataform`, `bigquery` és `storage` az adatok feldolgozásához kell. A `workflows` a definíciót, a `workflowexecutions` a futásokat kezeli. Az `iam` és `iamcredentials` az identitásokhoz és a hitelesítéshez, a `logging` a naplókhoz kell. A sorvégi `\` ugyanazt a parancsot folytatja a következő sorban. |
| `gcloud storage buckets create …` | Létrehozza a bucketet a megadott régióban. A `--uniform-bucket-level-access` egységes IAM-jogosultságokat használ, a `--public-access-prevention` tiltja a nyilvános hozzáférést. A `--soft-delete-duration=0` kikapcsolja a törölt objektumok megőrzését. Az eredeti Excelt később az importer menti el az `input/processed/` alá. |
| `for layer in raw stage inter gold; do … done` | A `bq mk --dataset` parancsot rétegenként egyszer futtatja. Négy üres BigQuery dataset jön létre, például `vol4_raw_janos`. A táblák a későbbi gyakorlatokban kerülnek beléjük. |
| `gcloud artifacts repositories create "$AR" …` | Docker formátumú Artifact Registry-repót hoz létre a választott régióban. Ide töltöd majd fel az import és az export jobhoz épített image-eket. |
| `gcloud auth configure-docker … --quiet` | A Cloud Shell Docker-konfigurációjába bejegyzi a régió registryjéhez szükséges `gcloud` hitelesítést. A `--quiet` kihagyja a megerősítő kérdést. A későbbi `docker push` parancshoz a felhasználódnak írási joggal is rendelkeznie kell a repón. |

A soft delete kikapcsolása ennek az új, célzott archívumot használó tanulóbucketnek szól. A meglévő közös bucketek beállításait hagyd érintetlenül. A GCS prefixek az első feltöltéskor jelennek meg.

## 4. Futtatóazonosságok

```bash
for component in import export df wf; do
  gcloud iam service-accounts create "vol4-$component-$TRAINING_USER" \
    --display-name="Vol4 $component $TRAINING_USER"
done

# Az oktató a saját jobjaihoz és a Dataform-repóhoz csatolja ezeket a fiókokat.
OPERATOR=$(gcloud config get-value account)
for sa in "$IMPORT_SA" "$EXPORT_SA" "$DF_SA" "$WF_SA"; do
  gcloud iam service-accounts add-iam-policy-binding "$sa" \
    --member="user:$OPERATOR" --role=roles/iam.serviceAccountUser
done

# A DF és az exporter BigQuery-jobokat indít; az adatok elérése külön, dataset szinten jár.
for sa in "$DF_SA" "$EXPORT_SA"; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:$sa" --role=roles/bigquery.jobUser --condition=None
done

for sa in "$IMPORT_SA" "$EXPORT_SA" "$WF_SA"; do
  gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
    --member="serviceAccount:$sa" --role=roles/storage.objectUser
done
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member="serviceAccount:$DF_SA" --role=roles/storage.objectViewer

for layer in raw stage inter gold; do
  role=bigquery.dataEditor
  if [[ "$layer" == raw ]]; then role=bigquery.dataViewer; fi
  bq --location="$REGION" query --use_legacy_sql=false \
    "GRANT \`roles/$role\` ON SCHEMA \`$PROJECT_ID.vol4_${layer}_$TRAINING_USER\` TO 'serviceAccount:$DF_SA'"
done
for layer in inter gold; do
  bq --location="$REGION" query --use_legacy_sql=false \
    "GRANT \`roles/bigquery.dataViewer\` ON SCHEMA \`$PROJECT_ID.vol4_${layer}_$TRAINING_USER\` TO 'serviceAccount:$EXPORT_SA'"
done
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `for component in import export df wf; do … done` | A `gcloud iam service-accounts create` négy futtatófiókot hoz létre: az importernek, az exporternek, a Dataformnak és a Workflowsnak. A `--display-name` a konzolon megjelenő olvasható név. |
| `OPERATOR=$(gcloud config get-value account)` | Lekérdezi az aktív `gcloud`-fiókot. A `$()` a parancs kimenetét helyettesíti be, így az `OPERATOR` a bejelentkezett felhasználó címe lesz. |
| `for sa in "$IMPORT_SA" "$EXPORT_SA" "$DF_SA" "$WF_SA"` | A ciklus a négy service account mindegyikén **neked** (`user:$OPERATOR`) adja a `roles/iam.serviceAccountUser` szerepet. Az `actAs` joggal telepítéskor kijelölheted az adott fiókot futtatóazonosságként. |
| `for sa in "$DF_SA" "$EXPORT_SA"` | A `gcloud projects add-iam-policy-binding` a Dataformnak és az exporternek projektszintű `bigquery.jobUser` jogot ad: elindíthatnak BigQuery-lekérdezéseket. A `--condition=None` feltétel nélküli hozzárendelés. A táblákhoz való hozzáférést alább külön adjuk meg. |
| `for sa in "$IMPORT_SA" "$EXPORT_SA" "$WF_SA"` | A `gcloud storage buckets add-iam-policy-binding` mindhárom fióknak `storage.objectUser` jogot ad ezen a bucketen. Az importer archivál és ír, az exporter riportot ment, a Workflows zárolófájlt kezel és importeredményt olvas. A jogosultság a bucket összes objektumára vonatkozik. |
| `--member="serviceAccount:$DF_SA" --role=roles/storage.objectViewer` | A külön bucketparancs a Dataformnak olvasást ad. Ez teszi lehetővé, hogy a RAW külső táblák mögötti Parquet-fájlokat is elérje. |
| `for layer in raw stage inter gold` | A `role=bigquery.dataEditor` az alapérték, az `if` a RAW körben `bigquery.dataViewer` értékre vált. A `bq query --use_legacy_sql=false` GoogleSQL-t futtat: a `GRANT … ON SCHEMA` a kiválasztott datasetre ad jogot. A Dataform olvashatja a RAW-t, és építheti a STAGE, INTER és GOLD tábláit. |
| `for layer in inter gold` | Az utolsó két `GRANT` az exporternek olvasási jogot ad az INTER és GOLD datasetre. Az Excel részletezője az INTER-ből, az Excel összesítője és a HTML-riport a GOLD-ból készül. |

A Dataform szervizügynök és a Workflows futtató külön identitás. A következő kötések kizárólag a saját Dataform futtatófiókra vonatkoznak.

```bash
gcloud beta services identity create --service=dataform.googleapis.com --project="$PROJECT_ID"
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
DF_AGENT="service-$PROJECT_NUMBER@gcp-sa-dataform.iam.gserviceaccount.com"
for role in roles/iam.serviceAccountUser roles/iam.serviceAccountTokenCreator; do
  gcloud iam service-accounts add-iam-policy-binding "$DF_SA" \
    --member="serviceAccount:$DF_AGENT" --role="$role"
done
gcloud iam service-accounts add-iam-policy-binding "$DF_SA" \
  --member="serviceAccount:$WF_SA" --role=roles/iam.serviceAccountUser
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud beta services identity create …` | Létrehozza vagy elérhetővé teszi a Google által kezelt Dataform service agentet a projektben. Ez külön identitás a saját `vol4-df-…` futtatófiókod mellett. |
| `PROJECT_NUMBER=$(gcloud projects describe …)` | A `--format='value(projectNumber)'` csak a projekt numerikus azonosítóját adja vissza. Ez a szám szerepel a Google által kezelt fiók címében. |
| `DF_AGENT="service-$PROJECT_NUMBER@…"` | Összeállítja a Dataform service agent teljes címét a következő IAM-parancsokhoz. Ez a sor csak shellváltozót állít be. |
| `for role in roles/iam.serviceAccountUser roles/iam.serviceAccountTokenCreator` | A ciklus a **Dataform service agentnek** ad két szerepet a **saját Dataform-futtatófiókodon**. Az első a futtatóazonosság használatát, a második a nevében kért rövid életű hitelesítési adat előállítását engedélyezi. |
| `gcloud iam service-accounts add-iam-policy-binding "$DF_SA" … "$WF_SA"` | Az utolsó kötés kedvezményezettje a **Workflows**. Így a workflow a Dataform-futás indításakor kijelölheti a `$DF_SA` fiókot az SQL végrehajtására. A Dataform-repóhoz tartozó jogot a 4. gyakorlatban adod meg. |

A job- és repószintű jogot a komponens létrehozása után kötjük hozzá. Az oktató a saját fejlesztői fiókjával épít és tölt fel Docker image-et (Artifact Registry Writer), létrehozza a jobokat, Dataform-repót, workspace-t és a workflow-t. Aki csak az oktatói demót követi, annak elegendő a szükséges olvasási jogosultság. Az assertion-nézet lekérdezéséhez BigQuery Job User, továbbá olvasási jog kell a Stage adataihoz. [Dataform strict act-as](https://docs.cloud.google.com/dataform/docs/strict-act-as-mode)

**Ellenőrzés:** a Cloud Storage-ban a saját bucketed, BigQueryben négy `vol4_…_<név>` dataset, az Artifact Registryben egy Docker-repó jelenjen meg. Folytatás: [bemeneti fájlok](../02-input/README.md).
