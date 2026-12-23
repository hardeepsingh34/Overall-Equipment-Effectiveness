"""What a screen layout may contain. Everything the editor sends is checked here."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.plc.protocols import parse_any

Ratio = Literal["oee", "availability", "performance", "quality"]
Figure = Literal["oee", "availability", "performance", "quality", "total", "good", "rejected",
                 "target", "expected", "ahead",
                 "run_sec", "idle_sec", "stopped_sec", "breakdown_sec", "shutdown_sec", "no_data_sec"]
ComponentType = Literal["name", "text", "clock", "shift", "status", "value", "meter", "reasons",
                        "timeline", "hourly", "line", "pie", "breakdowns", "tag", "image",
                        "target", "part"]
Hourly = Literal["oee", "availability", "performance", "quality", "total", "good", "rejected"]
Hex = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Colour = Literal["red", "yellow", "green"] | Hex
Number = Annotated[float, Field(allow_inf_nan=False, ge=-1e12, le=1e12)]
Short = Annotated[str, Field(max_length=80)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Style(Strict):
    text: Hex | None = None
    background: Hex | None = None
    border: Hex | None = None
    align: Literal["left", "center", "right"] | None = None
    size: float | None = Field(None, ge=0.3, le=1)  # share of the largest text that fits


class ColourRules(Strict):
    """The first limit above the value gives the colour, "above" is used otherwise."""
    limits: list[tuple[Number, Colour]] = Field(max_length=6)
    above: Colour
    fill: bool = False  # colour the whole component instead of its edge

    @model_validator(mode="after")
    def in_order(self):
        self.limits.sort(key=lambda limit: limit[0])
        return self


class Props(Strict):
    machine: int | None = None  # None: the machine this screen belongs to
    label: Short | None = None
    style: Style | None = None
    colours: ColourRules | None = None
    field: Figure | None = None
    text: Annotated[str, Field(max_length=200)] | None = None
    kind: Literal["reject", "breakdown", "loss", "category", "time", "parts"] | None = None
    colour: Hex | None = None  # of the line in a line graph
    image: int | None = None
    # A value read straight from the PLC. An empty address means it is not set yet.
    address: Annotated[str, Field(max_length=40)] | None = None
    data_type: Annotated[str, Field(max_length=10)] | None = None
    scale: Number | None = None
    offset: Number | None = None
    decimals: int | None = Field(None, ge=0, le=6)
    unit: Annotated[str, Field(max_length=20)] | None = None
    on: Short | None = None
    off: Short | None = None


class LayoutComponent(Strict):
    id: Annotated[str, Field(min_length=1, max_length=40)]
    type: ComponentType
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    w: int = Field(ge=1)
    h: int = Field(ge=1)
    props: Props

    @model_validator(mode="after")
    def complete(self):
        p = self.props
        if self.type == "value" and p.field is None:
            raise ValueError("Choose what this number shows.")
        if self.type == "meter" and p.field not in Ratio.__args__:
            raise ValueError("A bar can only show OEE, availability, performance or quality.")
        if self.type == "line" and p.field not in Hourly.__args__:
            raise ValueError("Choose what this line graph shows.")
        if self.type == "pie" and p.kind is None:
            raise ValueError("Choose what this pie chart shows.")
        if self.type == "reasons" and p.kind not in ("reject", "breakdown", "loss", "category"):
            raise ValueError("Choose which reasons to show.")
        if self.type == "tag" and p.address:
            # Saved in one spelling, because the live values are looked up by it.
            p.address = str(parse_any(p.address, p.data_type or ""))
        return self


class Layout(Strict):
    columns: int = Field(ge=1, le=240)
    rows: int = Field(ge=1, le=800)
    components: list[LayoutComponent] = Field(max_length=100)

    @model_validator(mode="after")
    def fits(self):
        if len({c.id for c in self.components}) != len(self.components):
            raise ValueError("Two components have the same id.")
        if any(c.x + c.w > self.columns or c.y + c.h > self.rows for c in self.components):
            raise ValueError("A component is outside the screen.")
        return self

    def as_json(self) -> dict:
        return self.model_dump(mode="json", exclude_none=True)
