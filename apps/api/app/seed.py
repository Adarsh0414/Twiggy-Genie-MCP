"""Idempotent catalog import: python -m app.seed"""
import json
from pathlib import Path
from statistics import fmean
from sqlalchemy.orm import Session
from .database import make_engine
from .models import CityCentroid, Dish, Restaurant

SRC = Path(__file__).parents[3] / "data/source/twiggy_genie_v1"

def seed(engine):
    restaurants = json.loads((SRC / "restaurants.json").read_text())
    dishes = json.loads((SRC / "dishes.json").read_text())
    with Session(engine) as s, s.begin():
        for r in restaurants:
            s.merge(Restaurant(**r))
        s.flush()
        for d in dishes:
            s.merge(Dish(**d))
        for city in {r["city"] for r in restaurants}:
            rows = [r for r in restaurants if r["city"] == city]
            s.merge(CityCentroid(city=city, lat=round(fmean(r["lat"] for r in rows), 5),
                                 lng=round(fmean(r["lng"] for r in rows), 5)))
    return len(restaurants), len(dishes)

if __name__ == "__main__":
    print("seeded restaurants=%d dishes=%d" % seed(make_engine()))
