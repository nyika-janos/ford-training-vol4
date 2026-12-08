# 5. Excel és vezetői HTML egy Gold eredményből

A [Python-job](main.py) ugyanazon hónap és inputverzió szerint paraméterezett BigQuery-lekérdezésekkel olvas. Az Excel **Summary** lapja és a HTML ugyanazt a memóriában lévő Gold eredményt használja. Az Excel **Dealer detail** lapja az INTER részleteit tartalmazza. A null érték üres cella; az összegként jelentett nulla numerikus nulla marad. A HTML önálló fájl, nincs külső CSS, script vagy betűkészlet.

## 1. Telepítsük a jobot

### Az export image felépítése

A repo gyökeréből futtasd. Ha a build már sikerült és a `docker push` adott `connect: connection refused` hibát, ugorj közvetlenül a **Feltöltés Cloud Shellből** részhez.

```bash
docker build --platform linux/amd64 -t "$IMAGE_ROOT/export:vol4" 05-export
```

| Parancs | Mit csinál? |
|---|---|
| `docker build …` | A `05-export` könyvtárból felépíti a Linux AMD64 export image-et. A `-t` kapcsolóval azt a címet és taget kapja, amelyre a Cloud Run job hivatkozik. |

### Feltöltés Cloud Shellből

Az importnál bevált `crane` a helyi image-et közvetlenül a Cloud Shellből tölti fel. A blokk önállóan futtatható egy már felépített export image-hez, az [előkészítés](../01-setup/README.md) változóival.

```bash
export PATH="$HOME/.local/bin:$PATH"
if ! command -v crane >/dev/null; then
  mkdir -p "$HOME/.local/bin"
  GOBIN="$HOME/.local/bin" go install github.com/google/go-containerregistry/cmd/crane@v0.20.3
fi

IMAGE="$IMAGE_ROOT/export:vol4"
gcloud auth configure-docker "${IMAGE_ROOT%%/*}" --quiet &&
  docker image save "$IMAGE" -o /tmp/vol4-export.tar &&
  crane push /tmp/vol4-export.tar "$IMAGE" &&
  crane digest "$IMAGE"
```

| Parancs | Mit csinál? |
|---|---|
| `export PATH=…` és `if ! command -v crane …` | Elérhetővé teszi az importnál telepített eszközt. Ha hiányzik, a `mkdir -p` létrehozza a saját bin könyvtáradat, a `go install` pedig oda telepíti a megadott verziót. |
| `IMAGE=…` és `gcloud auth configure-docker …` | Kiválasztja az export image-et. A gcloud beállítja a hitelesítést az image címéből kiolvasott registry-hosthoz, a tréningen ez az `europe-west4-docker.pkg.dev`. |
| `docker image save …` | A már felépített helyi image-et a `/tmp/vol4-export.tar` archívumba menti. |
| `crane push …` és `crane digest …` | Feltölti az archívumot az export tagre, majd visszaolvassa a távoli image SHA-256 azonosítóját. A `&&` miatt a következő parancs csak az előző sikere után indul. |

### Az export job telepítése

Ha a blokk utolsó sora `sha256:…` azonosítót adott vissza, folytasd innen.

```bash
gcloud run jobs deploy "$EXPORT_JOB" --region="$REGION" \
  --image="$IMAGE_ROOT/export:vol4" --service-account="$EXPORT_SA" \
  --tasks=1 --max-retries=0 --task-timeout=600s --cpu=1 --memory=512Mi \
  --set-env-vars="PROJECT_ID=$PROJECT_ID,REGION=$REGION,TRAINING_USER=$TRAINING_USER,BUCKET=$BUCKET"

gcloud run jobs add-iam-policy-binding "$EXPORT_JOB" --region="$REGION" \
  --member="serviceAccount:$WF_SA" --role=roles/run.jobsExecutorWithOverrides
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud run jobs deploy "$EXPORT_JOB" …` | Létrehozza vagy frissíti az export jobot a feltöltött image-dzsel és az exporter fiókjával. A négy környezeti változó alapján találja meg a program a felhasználó BigQuery-tábláit és GCS-bucketjét. Egy task fut, 1 CPU-val, `512Mi` memóriával, 600 másodperces időkorláttal, automatikus újrapróbálás nélkül. |
| `gcloud run jobs add-iam-policy-binding "$EXPORT_JOB" …` | A Workflows futtatófiókja ezen az export jobon kap indítási jogot futásonként változó paraméterekkel. Így ugyanazt a hónapot és verziót adhatja át, amellyel a Dataform sikeresen befejeződött. |

## 2. Önálló próba már elkészült Gold esetén

Ha csak lefordítottad a Dataform-projektet, most menj tovább a [Workflows telepítésére](../06-workflows/README.md). Az első teljes futás elkészíti a Goldot és elindítja ezt az exportot is. Kézi indítás csak a hozzá tartozó sikeres Dataform-futás után:

```bash
V1=$(sha256sum 02-input/samples/v1.xlsx | cut -d' ' -f1)
gcloud run jobs execute "$EXPORT_JOB" --region="$REGION" \
  --update-env-vars="REPORT_MONTH=$MONTH,INPUT_VERSION=$V1" --wait
gcloud storage ls "gs://$BUCKET/reports/$MONTH/$V1/"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `V1=$(sha256sum …)` | Kiolvassa az eredeti Excel SHA-256 lenyomatát, hogy a kézi export pontosan az első sikeres Dataform-futás verzióját kérje. |
| `gcloud run jobs execute "$EXPORT_JOB" … --wait` | Az adott hónap és verzió GOLD és INTER adataiból elkészíti a két riportot. A terminál megvárja a job végét. Ezt a kézi próbát akkor futtasd, amikor az INTER munkatáblában még ehhez a verzióhoz tartoznak a részletek. |
| `gcloud storage ls "gs://$BUCKET/reports/$MONTH/$V1/"` | A riportkönyvtárban egy `.xlsx` és egy `.html` fájlnak kell látszania, a választott hónappal a fájlnévben. |

A konzolon a bucketből töltsd le a két fájlt. Az XLSX megnyitható Excelben, a HTML helyileg a böngészőben. A bucket privát maradhat. Januárban két járműtípus jelenik meg és egy pár nélküli kulcs. A [demótáblázat](../07-demo/README.md) az ellenőrizhető összegeket is tartalmazza.

Külön inputverzió külön riportútvonalat kap. Ugyanazon verzió ismétlése ugyanazokat az objektumneveket használja. Egy export csak mindkét feltöltés befejeztével sikeres; félbeszakadt exportnál azonos verzióval indítsd újra a workflow-t.
