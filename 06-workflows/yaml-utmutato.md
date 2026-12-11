# Hogyan olvasd a monthly.yaml fájlt?

A [monthly.yaml](monthly.yaml) azt írja le, milyen sorrendben hívja meg a Workflows az importert, a Dataformot és az exportert. A **deploy** telepíti ezt a leírást. Az **Execute** egy konkrét futást indít belőle, saját bemenettel és futásazonosítóval.

[A januári Workflows-futás ábrája](workflows-januari-futas.svg) együtt mutatja a vezérlőhívásokat, a fájlokat és az átadott értékeket.

## Első olvasás: kövesd a januárt

A konzolban ezt adod meg indításkor:

```json
{"report_month":"2026-01"}
```

A fájl első négy sora:

```yaml
main:
  params: [input]
  steps:
    - setup:
```

- A `main` a belépési pont. Minden indítás itt kezdődik.
- A `params: [input]` egyetlen paramétert nevez el. Az `input` maga a teljes beküldött JSON-objektum, a `report_month` annak egyik mezője.
- A `steps` a lépések listája. A kötőjel új listaelemet kezd, a behúzás mutatja, mi tartozik egy lépéshez. A lista első elemének a fejlesztő a `setup` nevet adta. Ezt a nevet látod a konzolon is.

A `setup` az `assign` alatt változóknak ad értéket. Keresd meg ezt a két sort:

```yaml
- month: ${default(map.get(input, "report_month"), previous_month)}
- requested: ${default(map.get(input, "input_version"), "")}
```

A `${…}` belsejét a Workflows futás közben értékeli ki. A `map.get` kiolvassa a megnevezett mezőt, a `default` pedig megadja, mi kerüljön a változóba, ha a mező hiányzik vagy az értéke `null`.

| Mit adsz át? | Mit kap a `month`? | Mit kap a `requested`? |
|---|---|---|
| Csak a fenti januári hónapot | `2026-01` | Üres szöveget. Az importer a beérkezési helyen keresi az Excelt. |
| A hónapot és az `input_version` mezőben a teljes lenyomatot | A megadott hónapot | A lenyomatot. Az importer a hozzá tartozó archivált Excelt olvassa. |
| Üres objektumot, ahogy a példában a Scheduler teszi | Az előző lezárt UTC-naptári hónapot | Üres szöveget. A beérkezési helyen kell lennie az Excelnek. |

## Második olvasás: hol indul el a Python?

1. A `parameters` ellenőrzi a hónap és a kért verzió formátumát. Az `acquire_lock` megpróbálja lefoglalni a felhasználó munkatábláit védő zárat.
2. Az `execute_import` lépésben a `call: run_job` a fájl alján definiált saját alfolyamatot hívja. Az `args` sorai átadják neki a job nevét, a hónapot és a többi értéket. A `run_job` belsejében a `googleapis.run.v2.projects.locations.jobs.run` hívás indítja el a Cloud Run jobot. A Python az indításkor kapott `REPORT_MONTH` környezeti változóban találja meg a januárt.
3. Amikor a job sikeresen befejeződött, a `receipt` kiolvassa a bucketből az ehhez a futáshoz tartozó `import.json` fájlt. A `result: imported` a HTTP-választ menti el. Ezért a következő lépésben az `imported.body.input_version` már a **ténylegesen feldolgozott** Excel lenyomata, akkor is, ha indításkor csak a hónapot adtad meg.

## Harmadik olvasás: melyik lépés következik?

Alapesetben a végrehajtás a lista következő elemére lép. A `decide` lépésnél érdemes megnézni, hogyan változtat ezen a `switch` és a `next`.

| Hol jársz? | Mi történik ezután? |
|---|---|
| `compile`, majd `invoke` | A Dataform először lefordítja a workspace kódját a hónappal és a fájlverzióval. A második hívás elindítja a lefordított műveleteket. |
| `check_dataform`, majd `decide` | A workflow lekéri a futás állapotát. A `switch` megvizsgálja a feltételeket. Siker esetén a `next: execute_export` közvetlenül az exportra ugrik. Folyamatban lévő futásnál a `wait` 10 másodpercet vár, majd visszaugrik a lekérdezéshez. |
| `failure_actions` | Hibás Dataform-futásnál a `failed_action` alfolyamat megkeresi a hibás műveletet. A workflow feloldja a zárat, a `raise` pedig hibaüzenettel zárja a futást. A v2-es próbán itt láthatod az egyediségi ellenőrzés hibáját. |
| `execute_export`, majd `release_success` | Ugyanaz a `run_job` alfolyamat indul, most az export job nevével. A sikeres export után az `unlock` feloldja a zárat. |
| `finished` | A `return` visszaadja a konzolban látható végeredményt, benne a sorszámokkal, a fájlverzióval és a két riport GCS-útvonalának közös előtagjával. |

A fájl végén álló `run_job`, `unlock` és `failed_action` hívható alfolyamatok. Akkor kerül rájuk a sor, amikor valamelyik lépés név szerint meghívja őket.
