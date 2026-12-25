"""Red Court 6.0 — independent FastAPI web app, no Streamlit runtime."""
import os
# Keep one small worker suitable for hobby hosting.
for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
from datetime import date, timedelta, datetime, timezone
from functools import lru_cache
from collections import deque, OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from time import monotonic
from types import SimpleNamespace
from typing import Literal
from urllib.parse import urlencode
import urllib.request
import urllib.error
import json
import math
import logging

import pandas as pd
import numpy as np
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import core

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
MODEL = SimpleNamespace(lookup_team=core.lookup_team, make_features=core.make_features)
PLAYER_FIELDS = ["PLAYER_ID","PLAYER","TEAM_ID","TEAM","GP","PPG","APG","RPG","SPG","BPG","MPG",
                 "EFF_PG","FG_PERCENT","THREE_POINT_PERCENT","FT_PERCENT"]
MODEL_KEYS = ("random-forest","best")
log = logging.getLogger("redcourt")

@lru_cache(maxsize=1)
def project():
    return core.public_project()

@lru_cache(maxsize=1)
def players():
    return core.load_players()

@lru_cache(maxsize=1)
def strategies():
    return core.load_strategy_data()

def teams():
    return core.active_teams(project()["bundles"]["best"])

def clean(value):
    """Convert NumPy/pandas values, including missing data, into JSON-safe primitives."""
    if isinstance(value, dict): return {str(k):clean(v) for k,v in value.items()}
    if isinstance(value, (tuple,list,np.ndarray)): return [clean(v) for v in value]
    if isinstance(value, (np.integer,)): return int(value)
    if isinstance(value, (np.floating,float)): return float(value) if math.isfinite(value) else None
    if isinstance(value, (np.bool_,)): return bool(value)
    if isinstance(value, (pd.Timestamp,date,datetime)): return value.isoformat()
    if value is pd.NA or value is pd.NaT: return None
    return value

def records(frame):
    return json.loads(frame.to_json(orient="records",date_format="iso"))

def team_info(tid):
    if tid not in teams(): raise HTTPException(404,"Unknown team ID.")
    code = core.team_code(players(),tid)
    return {"id":int(tid),"name":teams()[tid],"code":code,"logo":core.team_logo_url(code)}

def player_records(frame):
    rows = records(frame[PLAYER_FIELDS])
    for row in rows:
        row["photo"] = "https://cdn.nba.com/headshots/nba/latest/1040x760/"+str(int(row["PLAYER_ID"]))+".png"
    return rows

def roster(tid):
    team_info(tid)
    return core.select_roster(players(),tid)

def profile(pid):
    x = players()[players().PLAYER_ID==pid]
    if x.empty: raise HTTPException(404,"Unknown saved player.")
    row=player_records(x)[0]
    row["radar"] = clean(core.radar_percentiles(x.iloc[0],players()))
    return row

def bdl_key():
    k=os.environ.get("BALLDONTLIE_API_KEY","").strip()
    return k if os.environ.get("BALLDONTLIE_ENABLED","").lower()=="true" and k and k!="YOUR_API_KEY" else None

def sr_key():
    k=os.environ.get("SPORTRADAR_API_KEY","").strip()
    return k if os.environ.get("SPORTRADAR_PUBLIC_DISPLAY_AUTHORIZED","").lower()=="true" and k and k!="YOUR_API_KEY" else None

@asynccontextmanager
async def lifespan(app):
    project();players();strategies()
    yield

app = FastAPI(title="Red Court API",version="6.0",lifespan=lifespan,docs_url=None,redoc_url=None)
app.mount("/static",StaticFiles(directory=STATIC),name="static")

@app.middleware("http")
async def security_headers(request:Request, call_next):
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://cdn.nba.com https://a.espncdn.com; connect-src 'self'; font-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; form-action 'self'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"]="no-store"
    return response

@app.get("/",include_in_schema=False)
def home():
    return FileResponse(STATIC/"index.html",headers={"Cache-Control":"no-cache"})

@app.get("/health")
def health():
    return {"status":"ok","version":"6.0","teams":len(teams())}

@app.get("/api/meta")
def meta():
    p=project()
    return clean({"version":"6.0","teams":[team_info(i) for i in sorted(teams(),key=teams().get)],
       "history_through":p["bundles"]["best"]["last_date"].date().isoformat(),
       "players":len(players()),"games":73786,"strategy_records":len(strategies()),
       "test_games":p["test_games"],"best_model":p["selection"],
       "today":date.today().isoformat(),"directory_enabled":bool(bdl_key()),"current_enabled":bool(sr_key())})

@app.get("/api/roster/{team_id}")
def roster_endpoint(team_id:int):
    return {"team":team_info(team_id),"players":player_records(roster(team_id))}
@app.get("/api/player/{player_id}")
def player_endpoint(player_id:int):
    return profile(player_id)

class MatchRequest(BaseModel):
    home:int
    away:int
    date:date
    model:Literal["random-forest","best"]="random-forest"

@app.post("/api/predict")
def predict(req:MatchRequest):
    h=team_info(req.home); a=team_info(req.away)
    if req.home==req.away: raise HTTPException(400,"Choose different home and away teams.")
    bundle=project()["bundles"][req.model]
    if req.date<=bundle["last_date"].date(): raise HTTPException(400,"Choose a date after 21 Dec 2026.")
    if req.date>date.today()+timedelta(days=730): raise HTTPException(400,"Select a date within two years.")
    hp,ap=core.calculate_matchup(MODEL,bundle,teams(),str(req.home),str(req.away),req.date)
    return {"home":h,"away":a,"date":req.date.isoformat(),"home_probability":hp,"away_probability":ap,
            "winner":h["name"] if hp>ap else a["name"] if ap>hp else "Even matchup",
            "model":bundle["selected_model"],"history_through":bundle["last_date"].date().isoformat()}

class LineupRequest(BaseModel):
    home:int
    away:int
    home_players:list[int]=Field(min_length=5,max_length=5)
    away_players:list[int]=Field(min_length=5,max_length=5)

@app.post("/api/lineup")
def lineup(req:LineupRequest):
    h=team_info(req.home);a=team_info(req.away)
    if req.home==req.away:raise HTTPException(400,"Choose two different teams.")
    try:
        hr=core.select_lineup(roster(req.home),req.home_players)
        ar=core.select_lineup(roster(req.away),req.away_players)
        counts,shoots,attempts=core.lineup_comparison(hr,ar,h["name"],a["name"])
    except ValueError as exc: raise HTTPException(400,str(exc)) from None
    def pairs(df):
        return [{"metric":str(i),"home":clean(row.iloc[0]),"away":clean(row.iloc[1])} for i,row in df.iterrows()]
    return {"counts":pairs(counts),"shooting":pairs(shoots),"attempts":pairs(attempts)}

@app.get("/api/model-performance")
def metrics():
    p=project()
    return clean({"metrics":records(p["metrics"]),"matrix":p["matrix"],"selected":p["selection"],"held_out_games":p["test_games"]})

# Fixed-source provider clients. No caller-controlled URL or API credentials.
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None

provider_lock=Lock()
provider_cache=OrderedDict()
provider_calls={"bdl":deque(),"sr":deque()}
def provider_cached(kind,cache_key,ttl,fetch):
    with provider_lock:
        now=monotonic()
        if cache_key in provider_cache:
            stored,result=provider_cache[cache_key]
            if now-stored<ttl:
                provider_cache.move_to_end(cache_key)
                return result
            del provider_cache[cache_key]
        queue=provider_calls[kind]
        while queue and now-queue[0]>=60:queue.popleft()
        if len(queue)>=4:raise HTTPException(429,"Shared provider request limit reached. Wait one minute and retry.")
        queue.append(now)
        # Serialize inbound provider calls, preventing a concurrent quota burst.
        result=fetch()
        provider_cache[cache_key]=(monotonic(),result)
        if len(provider_cache)>100:provider_cache.popitem(last=False)
        return result

def bdl_request(endpoint,params):
    key=bdl_key()
    if not key: raise HTTPException(503,"The owner has not enabled the free NBA directory connection.")
    if endpoint not in ("players","games"): raise HTTPException(400,"Invalid provider endpoint.")
    def fetch():
        request=urllib.request.Request("https://api.balldontlie.io/v1/"+endpoint+"?"+urlencode(params),
                    headers={"Authorization":key,"Accept":"application/json","User-Agent":"RedCourt/6.0"})
        try:
            with urllib.request.build_opener(NoRedirect()).open(request,timeout=9) as res:
                raw=res.read(4*1024*1024+1)
                if len(raw)>4*1024*1024:raise ValueError("response too large")
                obj=json.loads(raw)
            if not isinstance(obj,dict) or not isinstance(obj.get("data"),list):raise ValueError("invalid response")
            return obj,datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        except urllib.error.HTTPError as exc:
            if exc.code in (401,403):raise HTTPException(503,"Provider denied access; owner must verify the API key and plan.") from None
            if exc.code==429:raise HTTPException(429,"Provider rate limit reached. Try again later.") from None
            raise HTTPException(502,"NBA directory provider could not complete the request.") from None
        except (OSError,ValueError,TypeError):raise HTTPException(502,"Provider connection failed or returned invalid data.") from None
    return provider_cached("bdl",("bdl",endpoint,tuple(params)),14400 if endpoint=="players" else 900,fetch)

@app.get("/api/directory/players")
def directory_players(q:str=Query(min_length=2,max_length=50)):
    query=" ".join(q.split())
    if len(query)<2:raise HTTPException(400,"Enter two or more letters.")
    payload,stamp=bdl_request("players",[("search",query),("per_page","100")])
    data=[]
    for row in core.nba_list(payload.get("data"))[:100]:
        data.append({"id":row.get("id"),"name":core.bdl_name(row),"team":core.bdl_team_name(row.get("team")),
                     **{k:row.get(k) for k in ["position","jersey_number","height","weight","college","country","draft_year","draft_round","draft_number"]}})
    return clean({"source":"BALLDONTLIE","retrieved":stamp,"players":data})

@app.get("/api/directory/games")
def directory_games(start:date):
    if abs((start-date.today()).days)>365:raise HTTPException(400,"Choose a date within one year.")
    end=start+timedelta(days=6)
    payload,stamp=bdl_request("games",[("start_date",start.isoformat()),("end_date",end.isoformat()),("per_page","100")])
    rows=[]
    for g in core.nba_list(payload.get("data"))[:100]:
        state=str(g.get("status_state") or "")
        status=str(g.get("status") or "Unknown")
        final=state=="final" or (not state and status.casefold().startswith("final"))
        rows.append({"date":g.get("date"),"start":g.get("datetime"),"visitor":core.bdl_team_name(g.get("visitor_team")),
                     "home":core.bdl_team_name(g.get("home_team")),"status":"Postponed" if g.get("postponed") else status,
                     "score":f"{g.get('visitor_team_score')} – {g.get('home_team_score')}" if final and g.get("visitor_team_score") is not None and g.get("home_team_score") is not None else None})
    return clean({"source":"BALLDONTLIE","retrieved":stamp,"start":start,"end":end,"games":sorted(rows,key=lambda r:str(r["date"]))})

def sr_fetch(path,key):
    return provider_cached("sr",("sr",path),14400,lambda:core.nba_fetch_json(path,key))

@app.get("/api/current/{team_id}")
def current(team_id:int):
    t=team_info(team_id); historical=player_records(roster(team_id)); key=sr_key()
    fallback={"source":"Saved player snapshot","team":t,"players":historical,"live":False,
              "note":"Licensed production roster feed is not enabled. Saved records are not a verified active roster."}
    if not key:return fallback
    try:
        year=int(os.environ.get("SPORTRADAR_SEASON_YEAR","2026"))
        if not 1946<=year<=2100:raise ValueError()
    except ValueError:return {**fallback,"note":"The owner must configure a valid season year."}
    try:
        hier,_,err=sr_fetch("league/hierarchy.json",key)
        guid=core.nba_team_guid(hier,team_id) if hier else None
        if err or not guid:return {**fallback,"note":"Provider hierarchy unavailable; showing saved records."}
        prof,pt,err=sr_fetch(f"teams/{guid}/profile.json",key)
        if err or not prof or str(prof.get("id"))!=guid:return {**fallback,"note":"Provider roster unavailable; showing saved records."}
        seasonal,st,err=sr_fetch(f"seasons/{year}/REG/teams/{guid}/statistics.json",key)
        info=seasonal.get("season",{}) if isinstance(seasonal,dict) else {}
        if err or not seasonal or str(seasonal.get("id"))!=guid or not isinstance(info,dict) or info.get("year")!=year or info.get("type")!="REG":
            seasonal,st={},None
        rows=core.nba_join_roster(prof,seasonal)
        if not rows:return fallback
        return clean({"source":"Sportradar authorized production feed","team":t,"players":rows,"live":True,"season":year,"roster_retrieved":pt,"stats_retrieved":st,
                     "note":"Roster retrieved on request. Statistics may be incomplete; no change to winner predictions."})
    except HTTPException as e:return {**fallback,"note":str(e.detail)+" Showing saved records."}

@app.get("/api/strategy/meta")
def strategy_meta():
    d=strategies()
    return clean({"records":len(d),"players":sorted(d.player_id.unique()),"teams":{str(k):sorted(g.player_id.unique()) for k,g in d.groupby("team_id")},
                  "strategies":core.STRATEGY_NAMES,"guide":core.STRATEGY_GUIDE,"shots":int((d.action_type=="shoot").sum()),"match_ids":d.match_id.nunique(),"possession":int(d.is_in_possession.sum())})

@app.get("/api/strategy/samples")
def samples(player:int, strategy:Literal["all","pick_and_roll","isolation","fast_break","post_up"]="all"):
    d=strategies()
    if player not in set(d.player_id):raise HTTPException(404,"Unknown tracking player ID.")
    d=d[d.player_id==player]
    if strategy!="all":d=d[d.offensive_strategy==strategy]
    return {"samples":records(d.sort_values("timestamp").reset_index())}

@app.get("/api/strategy/comparison")
def comparison(team:int=Query(0,ge=0,le=2)):
    d=strategies()
    if team:d=d[d.team_id==team]
    summary=core.strategy_summary(d)
    shots=d[d.action_type=="shoot"]
    pressure=shots.groupby("defenders_nearby").shot_successful.agg(["count","sum"]).reindex(range(4),fill_value=0)
    return clean({"strategies":records(summary),"defense":[{"defenders":int(i),"made":int(r["sum"]),"shots":int(r["count"]),
            "rate":round(100*r["sum"]/r["count"],1) if r["count"] else None} for i,r in pressure.iterrows()]})

_model_lock=Lock()
@lru_cache(maxsize=1)
def evaluation():return core.strategy_evaluate()

@app.get("/api/strategy/action")
def action(player:int, sample:int=Query(ge=0,le=1000)):
    d=strategies()
    if sample not in d.index or int(d.loc[sample,"player_id"])!=player:raise HTTPException(404,"Unknown sample for this player.")
    with _model_lock:ev=evaluation()
    r=d.loc[sample]
    return clean({"accuracy":ev["accuracy"],"baseline":ev["baseline"],"macro_f1":ev["macro_f1"],"folds":ev["folds"],
                  "predicted":ev["pred"][sample],"observed":r.best_action,"scores":{a:float(v) for a,v in zip(core.STRATEGY_ACTIONS,ev["scores"][sample])}})

@app.exception_handler(Exception)
async def safe_error(request:Request,exc:Exception):
    # Do not return environment values, raw upstream responses or stack traces to visitors.
    log.error("Internal error for path %s: %s",request.url.path,type(exc).__name__)
    return JSONResponse(status_code=500,content={"detail":"Red Court could not complete that request. Please retry."})
