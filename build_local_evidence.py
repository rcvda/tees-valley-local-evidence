#!/usr/bin/env python3
"""
Local Evidence Dashboard — reproducible data build.
Rebuilds every v1 figure from open sources (all OGL) and emits the tidy CSV + dashboard JSON.
  - Deprivation: MHCLG IoD2025 File_7 (LSOA 2021 -> LAD 2024 -> IMD decile)
  - Population:  ONS mid-2025 LA + countries/regions estimates (Nomis)
  - Business:    ONS Business Demography 2025 (active enterprises Tbl 3.1c; births Tbl 1.1c), data year 2025
  - VCSE:        RCVDA State of the Sector aggregates (active based-in orgs by borough)
Run: python3 build_local_evidence.py --store "<Data store root>" --vcse "<tees-valley-vcse-aggregates.json>" --out .
"""
import csv, json, argparse
from pathlib import Path
import openpyxl

TV = {"E06000005":"Darlington","E06000001":"Hartlepool","E06000002":"Middlesbrough",
      "E06000003":"Redcar & Cleveland","E06000004":"Stockton-on-Tees"}
VCSE_KEY = {"E06000005":"Darlington","E06000001":"Hartlepool","E06000002":"Middlesbrough",
            "E06000003":"Redcar-and-Cleveland","E06000004":"Stockton-on-Tees"}
ENGLAND="E92000001"; DATA_YEAR="2025"

def imd(store):
    f=store/"Ministry of Housing, Communities & Local Government (MHCLG)"/"Indices of Multiple Deprivation (IMD)"/"2025"/"File_7_IoD2025_All_Ranks_Scores_Deciles_Population_Denominators.csv"
    per={c:{"lsoa":0,"d13":0} for c in TV}; eng={"lsoa":0,"d13":0}
    with open(f,encoding="utf-8-sig") as fh:
        r=csv.DictReader(fh)
        lad="Local Authority District code (2024)"
        dec="Index of Multiple Deprivation (IMD) Decile (where 1 is most deprived 10% of LSOAs)"
        for row in r:
            d=int(row[dec]); eng["lsoa"]+=1
            if d<=3: eng["d13"]+=1
            c=row[lad]
            if c in per:
                per[c]["lsoa"]+=1
                if d<=3: per[c]["d13"]+=1
    return per,eng

def pop_from(f):
    out={}
    with open(f,encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            code=(row.get("GEOGRAPHY_CODE") or "").strip()
            val=(row.get("OBS_VALUE") or "").strip().replace(",","")
            if not code or not val: continue
            try: out[code]=int(float(val))
            except ValueError: continue
    return out

def population(store):
    base=store/"Office for National Statistics (ONS)"/"Population estimates (mid-year, Nomis)"
    p=pop_from(base/"ONS-mid2025-population-by-local-authority.csv")
    p.update(pop_from(base/"nomis-NM_2002_1-countries-regions-2025.csv"))
    return p

def _year_col(ws, year):
    for row in ws.iter_rows(min_row=1, max_row=6, values_only=True):
        for i,v in enumerate(row):
            if v is not None and str(v).strip()==year: return i
    return None

def _read_counts(ws, year, wanted):
    col=_year_col(ws, year)
    out={}
    for row in ws.iter_rows(values_only=True):
        code=row[0]
        if code is None: continue
        code=str(code).strip()
        if code in wanted and col is not None and row[col] is not None:
            try: out[code]=int(float(str(row[col]).replace(",","")))
            except ValueError: pass
    return out

def business(store, year):
    f=store/"Office for National Statistics (ONS)"/"Business Demography"/"businessdemographyexceltables2025.xlsx"
    wb=openpyxl.load_workbook(f, read_only=True, data_only=True)
    wanted=set(TV)|{ENGLAND,"K02000001"}
    active=_read_counts(wb["Table 3.1c"], year, wanted)
    births=_read_counts(wb["Table 1.1c"], year, wanted)
    return active, births

def dens(num, pop): return round(10000*num/pop,1) if (num and pop) else None

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--store",required=True); ap.add_argument("--vcse",required=True)
    ap.add_argument("--out",default="."); a=ap.parse_args()
    store=Path(a.store); outdir=Path(a.out)
    per,eng=imd(store); pop=population(store)
    active,births=business(store, DATA_YEAR)
    vj=json.load(open(a.vcse)); vlatest=vj["latest"]; vs=vj["snapshots"]
    vsnap=vs[vlatest] if isinstance(vs,dict) else vs[-1]
    vcse={c: vsnap.get(VCSE_KEY[c],{}).get("active") for c in TV}
    vcse_tv=vsnap.get("Tees Valley",{}).get("active")

    tv_lsoa=sum(per[c]["lsoa"] for c in TV); tv_d13=sum(per[c]["d13"] for c in TV)
    tv_pop=sum(pop[c] for c in TV)
    tv_active=sum(active[c] for c in TV); tv_births=sum(births[c] for c in TV)

    def area_block(name, level, lsoa, d13, p, act, bir, vc):
        b={"name":name,"level":level,"population_mid2025":p,"measures":{}}
        if lsoa:
            pct=round(100*d13/lsoa,1)
            b["measures"]["deprivation_imd2025"]={"lsoas":lsoa,"lsoas_deciles_1_3":d13,"percent":pct,
                "sentence":f"{d13} of {name}'s {lsoa} neighbourhoods ({pct}%) are among the most deprived 30% in England (IMD deciles 1-3) (MHCLG, Indices of Deprivation 2025)."}
        if act:
            bd=dens(act,p)
            b["measures"]["business_density"]={"active_businesses":act,"per_10k":bd,
                "sentence":f"{name} has {bd} active businesses per 10,000 people ({act:,} businesses) (ONS Business Demography, {DATA_YEAR})."}
        if bir:
            sd=dens(bir,p)
            b["measures"]["startups_per_head"]={"business_births":bir,"per_10k":sd,
                "sentence":f"{name} had {sd} new businesses (business births) per 10,000 people in {DATA_YEAR} ({bir:,} births) (ONS Business Demography, {DATA_YEAR})."}
        if vc:
            vd=dens(vc,p)
            b["measures"]["vcse_density"]={"active_orgs":vc,"per_10k":vd,
                "sentence":f"{name} has {vd} active voluntary and community organisations per 10,000 people ({vc:,} organisations) (RCVDA State of the Sector, {vlatest})."}
        return b

    areas={}
    for c,name in TV.items():
        areas[c]=area_block(name,"borough",per[c]["lsoa"],per[c]["d13"],pop[c],active.get(c),births.get(c),vcse.get(c))
    areas["tv"]=area_block("Tees Valley","combined area",tv_lsoa,tv_d13,tv_pop,tv_active,tv_births,vcse_tv)
    areas[ENGLAND]=area_block("England","country",eng["lsoa"],eng["d13"],pop[ENGLAND],active.get(ENGLAND),births.get(ENGLAND),None)

    payload={"generated":__import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
             "data_year_business":DATA_YEAR,"vcse_feed_date":vlatest,
             "sources":{
               "deprivation":{"name":"MHCLG, English Indices of Deprivation 2025","file":"File_7_IoD2025_All_Ranks_Scores_Deciles_Population_Denominators.csv"},
               "business":{"name":"ONS Business Demography 2025","note":"Counts control-rounded to base 5","url":"https://www.ons.gov.uk/businessindustryandtrade/business/activitysizeandlocation/datasets/businessdemographyreferencetable"},
               "population":{"name":"ONS mid-2025 population estimates (Nomis)"},
               "vcse":{"name":"RCVDA State of the Sector","feed_date":vlatest}},
             "areas":areas}
    (outdir/"local-evidence-dashboard-data.json").write_text(json.dumps(payload,indent=1))

    # tidy long CSV
    rows=[]
    for code,b in areas.items():
        for mkey,m in b["measures"].items():
            for field,val in m.items():
                if field=="sentence": continue
                rows.append([b["level"],code,b["name"],mkey,field,val])
    with open(outdir/"local-evidence-dashboard-tidy.csv","w",newline="") as fh:
        w=csv.writer(fh); w.writerow(["area_level","area_code","area_name","measure","field","value"]); w.writerows(rows)

    # report
    print("=== IMD validation (vs brief) ===")
    exp={"E06000005":(66,26,39.4),"E06000001":(57,35,61.4),"E06000002":(90,56,62.2),"E06000003":(88,41,46.6),"E06000004":(124,51,41.1)}
    ok=True
    for c,name in TV.items():
        n,d=per[c]["lsoa"],per[c]["d13"]; pct=round(100*d/n,1); e=exp[c]
        f="OK" if (n,d,pct)==e else "MISMATCH"; ok=ok and f=="OK"
        print(f"  {name:20} {n:4} {d:4} {pct:5.1f}%  expect {e}  {f}")
    print(f"  {'Tees Valley':20} {tv_lsoa:4} {tv_d13:4} {round(100*tv_d13/tv_lsoa,1):5.1f}%  expect (425,209,49.2)")
    print("\n=== Business density & start-ups (2025), + VCSE density ===")
    for c,name in list(TV.items())+[("tv","Tees Valley"),(ENGLAND,"England")]:
        b=areas[c]; md=b["measures"]
        bd=md.get("business_density",{}).get("per_10k"); sd=md.get("startups_per_head",{}).get("per_10k"); vd=md.get("vcse_density",{}).get("per_10k")
        print(f"  {name:20} business {bd}/10k | births {sd}/10k | vcse {vd}/10k")
    print("\n=== Sanity vs brief (TV 2024: ~271.9 active, ~34.5 births per 10k) ===")
    a24,b24=business(store,"2024"); tv_a24=sum(a24[c] for c in TV); tv_b24=sum(b24[c] for c in TV)
    print(f"  TV 2024 active {round(10000*tv_a24/tv_pop,1)}/10k (brief 271.9) | births {round(10000*tv_b24/tv_pop,1)}/10k (brief 34.5)")
    print("\nIMD validation:", "PASS" if ok else "CHECK")
    print("Outputs: local-evidence-dashboard-data.json, local-evidence-dashboard-tidy.csv")

if __name__=="__main__": main()
