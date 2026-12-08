# 3. Import Cloud Run Job

**Cél:** a GCS-be feltöltött Excelből a kiválasztott havi adatokat két típusos Parquet-fájlba írni. A [Python-program](main.py) egyszer elindul és a feldolgozás végén kilép. A hónapot a job futtatásakor adod meg.

## 1. Építés és telepítés

A repo gyökerében, az [előkészítés](../01-setup/README.md) változóival:

```bash
docker build --platform linux/amd64 -t "$IMAGE_ROOT/import:vol4" 03-import
docker push "$IMAGE_ROOT/import:vol4"
gcloud run jobs deploy "$IMPORT_JOB" --region="$REGION" \
  --image="$IMAGE_ROOT/import:vol4" --service-account="$IMPORT_SA" \
  --tasks=1 --max-retries=0 --task-timeout=600s --cpu=1 --memory=1Gi \
  --set-env-vars="BUCKET=$BUCKET"

gcloud run jobs add-iam-policy-binding "$IMPORT_JOB" --region="$REGION" \
  --member="serviceAccount:$WF_SA" --role=roles/run.jobsExecutorWithOverrides
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `docker build … -t "$IMAGE_ROOT/import:vol4" 03-import` | A `03-import` könyvtár Dockerfile-ja és Python-forrása alapján felépíti az import image-et. A `--platform linux/amd64` a célplatform, a `-t` az Artifact Registry-címet és a `vol4` taget rendeli hozzá. |
| `docker push "$IMAGE_ROOT/import:vol4"` | Feltölti a helyben felépített image-et az Artifact Registrybe. A Cloud Run innen tölti majd be. |
| `gcloud run jobs deploy "$IMPORT_JOB" …` | Létrehozza vagy frissíti a job definícióját. Az `--image` a programot, a `--service-account` a futtatóazonosságot, a `--set-env-vars` a bucketet adja meg. Egy végrehajtásban egy task fut, 1 CPU-val, `1Gi` memóriával, legfeljebb 600 másodpercig; hiba esetén nincs automatikus újrapróbálás. |
| `gcloud run jobs add-iam-policy-binding "$IMPORT_JOB" …` | A Workflows futtatófiókja ezen a jobon `roles/run.jobsExecutorWithOverrides` jogot kap. Így indításkor átadhatja a hónapot és az inputverziót is. |

## Ha a Docker push megáll

A hiba utolsó sora segít kiválasztani a következő lépést. A `You do not currently have an active account selected` a Docker által használt gcloud-fiókra utal. A `dial tcp …:443: connect: connection refused` azt jelenti, hogy a Docker a registryvel való HTTPS-kapcsolat felépítéséig sem jutott el.

```bash
gcloud auth list
gcloud artifacts repositories list --project="$PROJECT_ID" --location=all
printf 'Image: %s/import:vol4\n' "$IMAGE_ROOT"
REGISTRY_HOST=${IMAGE_ROOT%%/*}
curl -sS -o /dev/null --connect-timeout 5 --max-time 10 -w 'HTTP %{http_code}\n' "https://$REGISTRY_HOST/v2/"
```

| Parancs | Mit nézz meg? |
|---|---|
| `gcloud auth list` | Az aktív fióknál csillag látszik. Ha a saját fiókod már szerepel, de nincs kiválasztva, a `gcloud config set account SAJAT_EMAIL` paranccsal jelöld ki (a helyőrző helyére a listában látható címed kerül). |
| `gcloud artifacts repositories list …` és `printf …` | A saját Docker-repód **LOCATION** oszlopa egyezzen az image címének elején álló régióval. A létrehozott repó helye a mérvadó. |
| `REGISTRY_HOST=…` és `curl … /v2/` | A változó az image címéből veszi ki a hostnevet. A próba hitelesítés nélkül, közvetlenül a shellből hívja a registryt. A `401` szokásos válasz: a végpont elérhető. A `000` mellé kiírt hiba mutatja, hol szakadt meg a kapcsolat. |

Ha eltér a régió, őrizd meg az eredeti image-nevet, javítsd a registry-címet, majd a meglévő image-nek adj új taget a `docker tag` paranccsal. A megfelelő hosthoz a `gcloud auth configure-docker "$REGISTRY_HOST" --quiet` állítja be a hitelesítést. Ha a shell HTTP-választ kap, de a Docker továbbra is TCP-hibát ad, a következő vizsgálandó pont a Docker daemon hálózati elérése. A sikeres push végén megjelenő `digest: sha256:…` után folytasd a job telepítésével.

### Feltöltés crane használatával

Ha a registry a shellből HTTP-választ ad, de a Docker daemon ismételten `connect: connection refused` hibával áll le, a már elkészült image feltölthető közvetlenül a Cloud Shellből. Ez a módszer a tréningprojektben az import image-nél sikerült. Ha a szokásos push sikeres volt, folytasd a job telepítésével.

```bash
export PATH="$HOME/.local/bin:$PATH"
if ! command -v crane >/dev/null; then
  mkdir -p "$HOME/.local/bin"
  GOBIN="$HOME/.local/bin" go install github.com/google/go-containerregistry/cmd/crane@v0.20.3
fi
crane version
```

| Parancs | Mit csinál? |
|---|---|
| `export PATH=…` | Elérhetővé teszi a saját bin könyvtáradba telepített eszközöket ebben a shellben. |
| `if ! command -v crane …` | Ha még hiányzik a crane, létrehozza a célmappát és oda telepíti a megadott verziót. |
| `crane version` | Ellenőrzi, hogy a parancs futtatható. |

```bash
COMPONENT=import
IMAGE="$IMAGE_ROOT/$COMPONENT:vol4"
gcloud auth configure-docker "${IMAGE_ROOT%%/*}" --quiet
docker image save "$IMAGE" -o "/tmp/vol4-$COMPONENT.tar" &&
  crane push "/tmp/vol4-$COMPONENT.tar" "$IMAGE" &&
  crane digest "$IMAGE"
```

| Parancs | Mit csinál? |
|---|---|
| `COMPONENT`, `IMAGE` | Kiválasztja az import image-et. Az export gyakorlatban a komponens értéke `export`. |
| `gcloud auth configure-docker …` | A csomag címéből kinyert registry-hosthoz beállítja a gcloud hitelesítést. Az „already registered correctly” üzenet rendben van. |
| `docker image save …` | A már felépített helyi image-et tar archívumba menti. |
| `crane push …` és `crane digest …` | Feltölti az archívumot a megadott taggel, majd visszaolvassa a távoli digestet. A két SHA-256 érték egyezése után a fenti telepítési blokk `gcloud run jobs deploy` sorától folytasd. |

## 2. Önálló próbafutás

Ha még nincs a beérkezési útvonalon v1, töltsd fel. Várd meg a job végét:

```bash
gcloud storage cp 02-input/samples/v1.xlsx "gs://$BUCKET/input/2026_Sales_Data.xlsx"
gcloud run jobs execute "$IMPORT_JOB" --region="$REGION" \
  --update-env-vars="REPORT_MONTH=$MONTH" --wait
V1=$(sha256sum 02-input/samples/v1.xlsx | cut -d' ' -f1)
gcloud storage ls "gs://$BUCKET/raw/total_sales/$MONTH/$V1/"
gcloud storage ls "gs://$BUCKET/raw/eligible_sales/$MONTH/$V1/"
gcloud storage ls "gs://$BUCKET/input/processed/$V1/"
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud storage cp 02-input/samples/v1.xlsx …` | A beérkezési útvonalra másolja a v1-et. Ha az előző fejezet végén már feltöltötted és azóta nem futott import, ez a sor kihagyható. |
| `gcloud run jobs execute "$IMPORT_JOB" … --wait` | Most ténylegesen elindítja a jobot. A `--update-env-vars` ehhez az egy futáshoz adja át a `REPORT_MONTH` értékét. A `--wait` miatt a terminál megvárja a befejezést. |
| `V1=$(sha256sum …)` | A `sha256sum` az Excel bájtjaiból lenyomatot képez. A `cut -d' ' -f1` az első mezőt, a lenyomatot választja ki. Ugyanezt számolja az importer is, ezért `$V1` pontosan a létrejött verziókönyvtárra mutat. |
| `gcloud storage ls …/raw/total_sales/… és …/raw/eligible_sales/…` | Külön ellenőrzi a két munkalap havi Parquet-kimenetét. Mindkét listában ugyanaz a hónap és inputverzió szerepeljen. |
| `gcloud storage ls …/input/processed/…` | Ellenőrzi, hogy az eredeti Excel is megvan a `$V1` archívumában. Ezt a példányt használja a következő parancs. |

A Cloud Run → Jobs → saját import job → Executions → Logs nézetben a `rows` mezőben 743 és 742 szerepel. A futás átvételi eredménye a bucket `runs/<execution-id>/import.json` objektuma. A Workflows ebből olvassa ki a verziót; a Cloud Run Jobhoz nem kell HTTP-végpont.

## 3. Mi történik az inputtal?

A job az objektum egy konkrét GCS-generációját olvassa, SHA-256 alapján archiválja a fájlt, ellenőrzi a lapokat és a fejlécet, kiválasztja a hónapot, majd mindkét Parquet után írja ki az átvételi eredményt. Egyidejű új feltöltés esetén a generációellenőrzés megvédi az új beérkező fájlt a törléstől. A már archivált fájl és az azonos útvonalú Parquet újrafuttatáskor újrahasználható. Formai hibánál a job hibával kilép. Az adatkulcs duplikációját a Dataform kezeli.

Ha a beérkezési hely már üres, újrafeltöltés helyett:

```bash
gcloud run jobs execute "$IMPORT_JOB" --region="$REGION" \
  --update-env-vars="REPORT_MONTH=$MONTH,INPUT_VERSION=$V1" --wait
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `gcloud run jobs execute … INPUT_VERSION=$V1 …` | Azonos hónappal újraindítja az importot, de a megadott SHA-256 alapján az archivált Excelt olvassa. Így üres beérkezési mappával is megismételhető a feldolgozás. A `--wait` után ellenőrizd a job végállapotát. |

**Ellenőrzés:** a két Parquet fájlnév suffixe `2026-01`, ugyanaz a verzió szerepel mindkét útvonalban. A további komponensekhez elegendő ez az első import. Folytatás: [Dataform](../04-dataform/README.md).
