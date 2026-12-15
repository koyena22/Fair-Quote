from enum import Enum

from pydantic import BaseModel, Field


class Category(str, Enum):
    saas = "Enterprise SaaS"
    database = "Database software"
    network = "Network hardware"
    servers = "Servers and storage"
    cloud = "Cloud commit"
    productivity = "Productivity suite"
    security = "Security software"
    services = "IT services"


class DealType(str, Enum):
    new = "New purchase"
    renewal = "Renewal"
    expansion = "Expansion"


class Region(str, Enum):
    na = "North America"
    emea = "EMEA"
    apac = "APAC"


class QuoteIn(BaseModel):
    category: Category
    annual_list_price: float = Field(ge=20_000, le=50_000_000)
    quoted_discount_pct: float = Field(ge=0, le=80)
    term_years: int = Field(ge=1, le=5)
    deal_type: DealType
    region: Region
    quarter_end: bool = False
    competitive: bool = False


class Band(BaseModel):
    p25: float
    mid: float
    p75: float


class ScoreOut(BaseModel):
    verdict: str                      # overpriced | fair | better_than_fair
    fair_discount_pct: Band
    annual_overspend_usd: float
    model_version: str
    request_id: str
