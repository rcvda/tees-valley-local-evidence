#!/usr/bin/env python3
"""Local Evidence Dashboard - reproducible data build.
Rebuilds every v1 figure from open sources (OGL) and emits the tidy CSV + dashboard JSON.
  Deprivation: MHCLG IoD2025 File_7 (LSOA 2021 -> LAD 2024 -> IMD decile)
  Population:  ONS mid-2025 LA + countries/regions (Nomis)
  Business:    ONS Business Demography 2025 (active Tbl 3.1c; births Tbl 1.1c), year 2025
  VCSE:        RCVDA State of the Sector aggregates (active based-in orgs by borough)
Comparators: North East statistical region (E12000001) and England (E92000001).
"""
import csv, json, argparse
from pathlib import Path
import openpyxl

TV = {"E06000005":"Darlington","E06000001":"Hartlepool","E06000002":"Middlesbrough",
      "E06000003":"Redcar & Cleveland","E06000004":"Stockton-on-Tees"}
VCSE_KEY = {"E06000005":"Darlington","E06000001":"Hartlepool","E06000002":"Middlesbrough",
            "E06000003":"Redcar-and-Cleveland","E06000004":"Stockton-on-Tees"}
NE_REGION="E12000001"
NE_LADS=["E06000005","E06000001","E06000002","E06000003","E06000004",
         "E06000047","E06000057","E08000037","E08000021","E08000022","E08000023","E08000024"]
ENGLAND="E92000001"; DATA_YEAR="2025"

def imd(store):
    f=store/"Ministry of Housing, Communities & Local Government (MHCLG)"/"Indices of Multiple Deprivation (IMD)"/"2025"/"File_7_IoD2025_All_Ranks_Scores_Deciles_Population_Denominators.csv"
    per={c:{"lsoa":0,"d13":0} for c in TV}; eng={"lsoa":0,"d13":0}; ne={"lsoa":0,"d13":0}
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
            if c in NE_LADS:
                ne["lsoa"]+=1
                if d<=3: ne["d13"]+=1
    return per,eng,ne

def pop_from(f):
    out={}
    with open(f,encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            code=(row.get("GEOGRAPHY_CODE") or "").strip(); val=(row.get("OBS_VALUE") or "").strip().replace(",","")
            if not code or not val: continue
            try: out[code]=int(float(val))
            except ValueError: continue
    return out

def population(store):
    base=store/"Office for National Statistics (ONS)"/"Population estimates (mid-year, Nomis)"
    p=pop_from(base/"ONS-mid2025-population-by-local-authority.csv")
    p.update(pop_from(base/"nomis-NM_2002_1-countries-regions-2025.csv"))
    return p

def _col(ws,year):
    for row in ws.iter_rows(min_row=1,max_row=6,values_only=True):
        for i,v in enumerate(row):
            if v is not None and str(v).strip()==year: return i
    return None
def _counts(ws,year,wanted):
    col=_col(ws,year); out={}
    for row in ws.iter_rows(values_only=True):
        code=row[0]
        if code is None: continue
        code=str(code).strip()
        if code in wanted and col is not None and row[col] is not None:
            try: out[code]=int(float(str(row[col]).replace(",","")))
            except ValueError: pass
    return out
def business(store,year):
    f=store/"Office for National Statistics (ONS)"/"Business Demography"/"businessdemographyexceltables2025.xlsx"
    wb=openpyxl.load_workbook(f,read_only=True,data_only=True)
    wanted=set(TV)|{NE_REGION,ENGLAND,"K02000001"}
    return _counts(wb["Table 3.1c"],year,wanted),_counts(wb["Table 1.1c"],year,wanted)

def dens(num,pop): return round(10000*num/pop,1) if (num and pop) else None

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--store",required=True); ap.add_argument("--vcse",required=True); ap.add_argument("--out",default=".")
    a=ap.parse_args(); store=Path(a.store); outdir=Path(a.out)
    per,eng,ne=imd(store); pop=population(store); active,births=business(store,DATA_YEAR)
    vj=json.load(open(a.vcse)); vlatest=vj["latest"]; vs=vj["snapshots"]; vsnap=vs[vlatest] if isinstance(vs,dict) else vs[-1]
    vcse={c:vsnap.get(VCSE_KEY[c],{}).get("active") for c in TV}; vcse_tv=vsnap.get("Tees Valley",{}).get("active")
    bylsoa=vsnap.get("by_lsoa",{})
    tv_lsoa=sum(per[c]["lsoa"] for c in TV); tv_d13=sum(per[c]["d13"] for c in TV)
    tv_pop=sum(pop[c] for c in TV); tv_active=sum(active[c] for c in TV); tv_births=sum(births[c] for c in TV)

    def block(name,level,lsoa,d13,p,act,bir,vc):
        b={"name":name,"level":level,"population_mid2025":p,"measures":{}}
        if lsoa:
            pct=round(100*d13/lsoa,1)
            b["measures"]["deprivation_imd2025"]={"lsoas":lsoa,"lsoas_deciles_1_3":d13,"percent":pct,
              "sentence":f"{d13} of {name}'s {lsoa} neighbourhoods ({pct}%) are among the most deprived 30% in England (IMD deciles 1-3) (MHCLG, Indices of Deprivation 2025)."}
        if act:
            bd=dens(act,p); b["measures"]["business_density"]={"active_businesses":act,"per_10k":bd,
              "sentence":f"{name} has {bd} active businesses per 10,000 people ({act:,} businesses) (ONS Business Demography, {DATA_YEAR})."}
        if bir:
            sd=dens(bir,p); b["measures"]["startups_per_head"]={"business_births":bir,"per_10k":sd,
              "sentence":f"{name} had {sd} new businesses (business births) per 10,000 people in {DATA_YEAR} ({bir:,} births) (ONS Business Demography, {DATA_YEAR})."}
        if vc:
            vd=dens(vc,p); b["measures"]["vcse_density"]={"active_orgs":vc,"per_10k":vd,
              "sentence":f"{name} has {vd} active voluntary and community organisations per 10,000 people ({vc:,} organisations) (RCVDA State of the Sector, {vlatest})."}
        return b

    areas={}
    for c,name in TV.items():
        areas[c]=block(name,"borough",per[c]["lsoa"],per[c]["d13"],pop[c],active.get(c),births.get(c),vcse.get(c))
    areas["tv"]=block("Tees Valley","combined area",tv_lsoa,tv_d13,tv_pop,tv_active,tv_births,vcse_tv)
    areas["ne"]=block("North East",  "region",ne["lsoa"],ne["d13"],pop[NE_REGION],active.get(NE_REGION),births.get(NE_REGION),None)
    areas[ENGLAND]=block("England","country",eng["lsoa"],eng["d13"],pop[ENGLAND],active.get(ENGLAND),births.get(ENGLAND),None)

    payload={"generated":__import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
             "data_year_business":DATA_YEAR,"vcse_feed_date":vlatest,
             "benchmarks":["ne","E92000001"],
             "sources":{"deprivation":{"name":"MHCLG, English Indices of Deprivation 2025"},
               "business":{"name":"ONS Business Demography 2025","note":"Counts control-rounded to base 5"},
               "population":{"name":"ONS mid-2025 population estimates (Nomis)"},
               "vcse":{"name":"RCVDA State of the Sector","feed_date":vlatest}},
             "areas":areas}
    (outdir/"local-evidence-dashboard-data.json").write_text(json.dumps(payload,indent=1))
    def lsoa_lookup():
        f=store/"Ministry of Housing, Communities & Local Government (MHCLG)"/"Indices of Multiple Deprivation (IMD)"/"2025"/"File_7_IoD2025_All_Ranks_Scores_Deciles_Population_Denominators.csv"
        out={}
        with open(f,encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                c=row["Local Authority District code (2024)"]
                if c in TV:
                    l=row["LSOA code (2021)"]; lp=int(row["Total population: mid 2022"])
                    a=bylsoa.get(l,{}).get("active",0)
                    out[l]={"name":row["LSOA name (2021)"],"borough":c,
                            "decile":int(row["Index of Multiple Deprivation (IMD) Decile (where 1 is most deprived 10% of LSOAs)"]),
                            "pop":lp,"vcse_active":a,"vcse_per10k":dens(a,lp)}
        return out
    (outdir/"local-evidence-lsoa-lookup.json").write_text(json.dumps({"generated":payload["generated"],"vcse_feed_date":vlatest,"note":"Tees Valley LSOAs (2021): IMD 2025 decile + borough; VCFSE active orgs and density per 10,000 people (LSOA pop mid-2022), counted by each organisation's registered address (RCVDA State of the Sector).","lsoas":lsoa_lookup()}))
    rows=[]
    for code,b in areas.items():
        for mk,m in b["measures"].items():
            for field,val in m.items():
                if field=="sentence": continue
                rows.append([b["level"],code,b["name"],mk,field,val])
    with open(outdir/"local-evidence-dashboard-tidy.csv","w",newline="") as fh:
        w=csv.writer(fh); w.writerow(["area_level","area_code","area_name","measure","field","value"]); w.writerows(rows)
    print("=== KPI + comparators (per 10k / %) ===")
    for c,name in list(TV.items())+[("tv","Tees Valley"),("ne","North East"),(ENGLAND,"England")]:
        m=areas[c]["measures"]
        print(f"  {name:20} dep {m.get('deprivation_imd2025',{}).get('percent')}% | bus {m.get('business_density',{}).get('per_10k')} | start {m.get('startups_per_head',{}).get('per_10k')} | vcse {m.get('vcse_density',{}).get('per_10k')}")
    assert (tv_lsoa,tv_d13)==(425,209), "TV IMD mismatch"
    print("Outputs written. TV IMD check OK.")

if __name__=="__main__": main()
