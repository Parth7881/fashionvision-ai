from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)
]
Tags = Annotated[list[Name], Field(min_length=1, max_length=100)]
Revision = Annotated[int, Field(strict=True, ge=1, le=2147483647)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=512)


class Empty(Model):
    pass


class StoreDevice(Model):
    device_id: UUID
    state: Literal["active", "expired", "revoked"]
    expires_at: datetime
    revoked_at: datetime | None


class DeviceDirectory(Model):
    devices: list[StoreDevice]


class Problem(Model):
    code: str
    retryable: bool = False


class Receipt(Model):
    variant_id: UUID
    piece_tag: Name


class Received(Model):
    piece_id: UUID
    status: Literal["available"] = "available"
    stock_revision: int


class Sale(Model):
    piece_tags: Tags
    fitting_id: UUID | None = None


class Sold(Model):
    sale_id: UUID
    sold_pieces: Tags
    stock_revision: int


class Return(Model):
    sale_id: UUID
    piece_tags: Tags


class Restocked(Model):
    return_id: UUID
    restocked_pieces: Tags
    stock_revision: int


class Selection(Model):
    collection: Literal["men", "women"]
    category: Name
    requested_type: Name


class Fitting(Model):
    fitting_id: UUID
    revision: Revision


class Current(Model):
    revision: Revision


class Change(Current, Selection):
    pass


class Manual(Model):
    dimension: Literal["chest", "waist"]
    source: Literal["manual"]
    amount: Decimal = Field(gt=0, max_digits=9, decimal_places=3, allow_inf_nan=False)
    unit: Literal["cm", "in"]


class Label(Model):
    dimension: Literal["waist"]
    source: Literal["label"]
    size_label: Name
    size_system: Name


class Analysis(Current):
    observations: list[Annotated[Manual | Label, Field(discriminator="source")]] = (
        Field(default_factory=list, max_length=2)
    )

    @model_validator(mode="after")
    def unique_dimensions(self):
        if len({x.dimension for x in self.observations}) != len(self.observations):
            raise ValueError("One manual observation per dimension")
        return self


class Product(Model):
    variant_id: UUID
    revision: int
    brand: str
    garment_type: str
    colour: str
    size_label: str
    size_system: str
    display_code: str | None


class StockItem(Product):
    quantity: int
    collection: str
    category: str


class Catalogue(Model):
    items: list[StockItem]
    stock_revision: int


class LookItem(Product):
    role: Literal["requested", "suggested", "set"]
    fit_status: Literal["chart_match", "label_match", "fit_unconfirmed"]
    recommended_size: str | None
    reason: str
    caption: str | None
    available: bool


class Look(Model):
    rank: int = Field(ge=1, le=10)
    look_id: UUID
    items: list[LookItem]
    preview_status: Literal["unavailable"] = "unavailable"


class Ranked(Model):
    shortlist_id: UUID
    rules_version: str
    stock_revision: int
    catalogue_revision: str


class Shortlist(Ranked):
    looks: list[Look] = Field(max_length=10)
    reason: str | None = None
    current_stock_revision: int
