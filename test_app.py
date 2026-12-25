"""Local regression checks. Run with python test_app.py (requires httpx)."""
import os
import sys
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import main,core
import numpy as np

def check(response,status=200):
    assert response.status_code==status,(response.status_code,response.text[:300])
    return response.json()

with patch.dict(os.environ,{"BALLDONTLIE_ENABLED":"false","SPORTRADAR_PUBLIC_DISPLAY_AUTHORIZED":"false"}):
    with TestClient(main.app) as c:
        meta=check(c.get("/api/meta"))
        assert meta["players"]==582 and len(meta["teams"])==30 and meta["history_through"]=="2026-12-21"
        assert not meta["directory_enabled"]
        h=1610612747;a=1610612746
        home=check(c.get(f"/api/roster/{h}"))["players"]
        away=check(c.get(f"/api/roster/{a}"))["players"]
        assert home[0]["PLAYER"]=="Luka Dončić" and away[0]["PLAYER"]=="Kawhi Leonard"
        p=check(c.get(f"/api/player/{home[0]['PLAYER_ID']}"))
        assert len(p["radar"])==6
        check(c.get("/api/player/0"),404)
        for model in ["random-forest","best"]:
            v=check(c.post("/api/predict",json={"home":h,"away":a,"date":"2027-02-01","model":model}))
            expected=core.calculate_matchup(main.MODEL,main.project()["bundles"][model],main.teams(),str(h),str(a),"2027-02-01")
            assert np.allclose([v["home_probability"],v["away_probability"]],expected)
            print(model,v["home_probability"],v["away_probability"])
        check(c.post("/api/predict",json={"home":h,"away":h,"date":"2027-02-01"}),400)
        check(c.post("/api/predict",json={"home":h,"away":a,"date":"2026-12-21"}),400)
        body={"home":h,"away":a,"home_players":[p["PLAYER_ID"] for p in home[:5]],"away_players":[p["PLAYER_ID"] for p in away[:5]]}
        lineup=check(c.post("/api/lineup",json=body)); assert len(lineup["counts"])==5 and len(lineup["shooting"])==3
        body["home_players"]=[home[0]["PLAYER_ID"]]*5
        check(c.post("/api/lineup",json=body),400)
        m=check(c.get("/api/model-performance"));assert m["held_out_games"]==6947 and m["selected"]=="Logistic Regression"
        s=check(c.get("/api/strategy/meta"));assert s["records"]==1000 and s["shots"]==200
        samples=check(c.get("/api/strategy/samples?player=101"))["samples"];assert len(samples)==97
        k=check(c.get("/api/strategy/comparison"));assert sum(r["Shots"] for r in k["strategies"])==200
        check(c.get("/api/strategy/comparison?team=1"));check(c.get("/api/strategy/comparison?team=2"));check(c.get("/api/strategy/comparison?team=3"),422)
        ev=check(c.get("/api/strategy/action?player=101&sample="+str(samples[0]["sample"])))
        assert round(ev["accuracy"],3)==0.153 and round(ev["baseline"],3)==0.180
        check(c.get("/api/strategy/action?player=999&sample=0"),404)
        check(c.get("/api/directory/players?q=Curry"),503)
        check(c.get("/api/directory/games?start=2026-12-25"),503)
        assert check(c.get(f"/api/current/{h}"))["live"] is False
        # Simulated provider payloads; no real credentials and no network calls.
        with patch.object(main,"bdl_request",return_value=({"data":[{"id":1,"first_name":"Test","last_name":"Player","team":{"full_name":"Demo"}}]},"test")):
            assert check(c.get("/api/directory/players?q=Test"))["players"][0]["name"]=="Test Player"
        with patch.object(main,"bdl_request",return_value=({"data":[{"id":1,"date":"2026-12-25","status":"Final","home_team":{"full_name":"Home"},"visitor_team":{"full_name":"Away"},"home_team_score":100,"visitor_team_score":98}]},"test")):
            assert check(c.get("/api/directory/games?start=2026-12-25"))["games"][0]["score"]=="98 – 100"
        for path in ["/","/static/style.css","/static/app.js","/static/arena.webp","/static/icon.svg"]:
            r=c.get(path);assert r.status_code==200 and r.content
            assert "content-security-policy" in r.headers
        print("Strategy model evaluation:",ev["accuracy"],ev["baseline"])
print("PASS: standalone API, original predictions, lineup validation, player data, strategy, disabled live feed, mocked provider results and static assets.")
