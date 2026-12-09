# Ford GCP tréning · 4. alkalom

Egy havi riport útja Excelből két angol kimenetig. A közös tanulóprojektben minden résztvevő saját névvel dolgozhat. Az oktatói példákban ez `janos`. A teljes anyagot a repo gyökeréből, egy Bash / Cloud Shell munkamenetben lehet követni.

![A havi riport útja a GCS-be érkező Exceltől a Dataform-rétegeken át az Excel- és HTML-riportig, Workflows-vezérléssel](01-setup/vol4-architektura.svg)

A Workflows átadja a hónapot és megvárja az importot, a Dataform-futást és az exportot. A Scheduler opcionális havi indító. A beépített Dataform repository egy workspace-éből történik a fordítás. A GitHub-repó tartalmazza a bemásolható forrásokat.

## Technikai GCP-architektúra

![A havi riport GCP-architektúrája. A folytonos nyilak az adatok útját, a szaggatott nyilak a vezérlőhívásokat mutatják.](08-prezentacio/vol4-gcp-architektura.svg)

## Végigjárás

| Sorrend | Gyakorlat | Ellenőrzési pont |
|---|---|---|
| 1 | [Kézi GCP-előkészítés és IAM](01-setup/README.md) | Saját bucket, négy dataset, Artifact Registry-repó és futtatóazonosságok. |
| 2 | [A három Excel-változat](02-input/README.md) | A v1 ugyanaz a munkafüzet, amit a Ford adott. |
| 3 | [Import job](03-import/README.md) | Kézi indítás után 743 és 742 januári sor, két Parquet és az eredeti Excel az archívumban. |
| 4 | [BigQuery és Dataform](04-dataform/README.md) | Külső táblák, beépített repo, fordítás és a modellfüggőségek. |
| 5 | [Export job](05-export/README.md) | Telepített job; a teljes próba a Gold elkészülése után következik. |
| 6 | [Workflows az első futástól az ütemezésig](06-workflows/README.md) | A konzolban látszik, melyik komponens fut és mi a futás eredménye. |
| 7 | [A négy demófutás és a várt eredmények](07-demo/README.md) | Siker, szándékos hiba, javított összesítés és biztonságos ismétlés. |

Az első három réteg aktuális állapota: a RAW az összes archivált importot eléri, a STAGE és az INTER az adott felhasználó legutolsó feldolgozásának munkatáblái. A GOLD az összes sikeresen betöltött hónapot megőrzi. Az eredeti Excel és a verziózott kimenetek a bucketben visszakereshetők.

A `Total Sales` és az `Eligible Sales` értéke a két külön kiválasztási szabály szerint számolt **Base Discount**. A kapott brit SOR-lekérdezés eltérő MLI-kódlistákat használ, az Eligible három tételkódot is kizár. A két összeget külön mutatjuk. A hiányzó párokat üres összeg, a valódi nullát szám jelöli. A DACH IBIS-példa külön adatforrás; ebben a brit riportban a két Excel-lapot dolgozzuk fel.

## Önálló gyakorlás a tréning után

Első alkalommal kövesd a fenti sorrendet. A közös projektben válassz saját `TRAINING_USER` értéket, így a tábláid, fájljaid és jobjaid elkülönülnek az oktatóétól. Ha a létrehozáshoz vagy az IAM-jogok kiosztásához nincs hozzáférésed, az [előkészítés](01-setup/README.md) adminisztrátori lépéseit egyeztesd az oktatóval.

Ha a saját környezeted már elkészült és néhány nap múlva folytatod, nyisd meg a Cloud Shellt, lépj a repo gyökerébe, és futtasd le újra a [projekt, régió és név beállítását](01-setup/README.md#1-projekt-régió-és-név) ugyanazokkal az értékekkel. Ez visszaállítja a shellváltozókat. Ha mindkét job, a Dataform workspace és a workflow is megvan, közvetlenül [a négy demófutással](07-demo/README.md) folytathatod.

## Hogyan kerüljön a kód Cloud Shellbe?

Amíg a változások helyiek, a laptopon a repo gyökerében készíts egy csomagot:

```bash
zip -qr /tmp/ford-training-vol4.zip README.md 0[1-7]-* -x '*/.DS_Store' '*/__pycache__/*'
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `zip -qr … README.md 0[1-7]-* -x …` | A laptopon futtasd. A `-r` az almappákkal együtt csomagolja be a fő README-t és a `01-`–`07-` kezdetű mappákat, köztük az ábrát és az Excel-mintákat. A `-q` elhagyja a fájlonkénti kiírást, a `-x` kihagyja a felsorolt rendszer- és gyorsítótárfájlokat. A feltöltendő ZIP a `/tmp/ford-training-vol4.zip`. |

Cloud Shell → **More → Upload**: töltsd fel a ZIP-et a saját home könyvtáradba. Utána:

```bash
mkdir -p ~/ford-training-vol4
cd ~/ford-training-vol4
unzip -o ~/ford-training-vol4.zip
```

| Parancs vagy részlet | Mit csinál a demóban? |
|---|---|
| `mkdir -p ~/ford-training-vol4` | A Cloud Shell saját könyvtárában létrehozza a demó mappáját. A `-p` miatt meglévő könyvtárnál is folytathatod. |
| `cd ~/ford-training-vol4` | Belép a munkakönyvtárba. A későbbi relatív útvonalak (például `01-setup/env.sh`) innen indulnak. |
| `unzip -o ~/ford-training-vol4.zip` | A feltöltött ZIP-et az aktuális mappába bontja ki. A `-o` kérdés nélkül felülírja az azonos nevű helyi fájlokat, ezért ezt frissítéskor a saját módosításaid figyelembevételével futtasd. |

Később, amikor az anyag elérhető a távoli repóban, a klónozott mappából is ugyanezek a lépések követhetők. A Google Cloud erőforrásait az útmutatók parancsaival egyenként te hozod létre. Az alapértelmezett régió `europe-west4`. Itt a GCS Standard tárolás díjköteles; a többi szolgáltatás díja a használattól és az elérhető keretektől függ. [Google Cloud Free Tier](https://cloud.google.com/free/docs/free-cloud-features)
